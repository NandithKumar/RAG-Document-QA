from fastapi.testclient import TestClient
from src.api import create_app
import pytest


@pytest.fixture()
def client(tmp_path):
    with TestClient(
        create_app(tmp_path / "test.sqlite"),
        base_url="http://127.0.0.1:8000/api/v1/",
        headers={"X-RAG-Client": "local"},
    ) as c:
        yield c


def test_local_guards(client):
    assert client.get("spaces", headers={"host": "not-local.test"}).status_code == 400
    assert (
        client.get("spaces", headers={"origin": "https://other.test"}).status_code
        == 403
    )
    assert client.get("spaces", headers={"X-RAG-Client": ""}).status_code == 403
    assert client.post("spaces", json={"name": " "}).status_code == 400
    assert (
        client.post("spaces", json={"name": "local", "key": "secret"}).status_code
        == 422
    )
    assert (
        "secret" not in client.post("spaces", json={"name": "x", "key": "secret"}).text
    )


def test_workflow(client):
    w = client.post("spaces", json={"name": "Policies"}).json()["id"]
    root = f"spaces/{w}"

    def upload(content):
        return client.post(
            root + "/documents", params={"name": "Travel.txt"}, content=content
        ).json()

    a = upload(b"Travel allowance is INR 230 per day.")
    assert upload(b"Travel allowance is INR 230 per day.")["duplicate"]
    b = upload(b"Travel allowance is INR 450 per day.")
    path = root + "/documents/" + b["id"]
    assert client.get(path).json()[0]["body"].endswith("450 per day.")
    assert client.get("spaces/local/documents/" + a["id"]).status_code == 404
    assert client.post(path + "/reindex").json()["count"] == 1
    q = client.post(
        root + "/ask", json={"question": "Travel allowance?", "k": 1}
    ).json()
    assert (
        q["status"] == "evidence"
        and len(q["sources"]) == 1
        and q["sources"][0]["doc"] == b["id"]
        and q["claims"] == []
    )
    assert (
        client.post(root + "/ask", json={"question": "Civil engineering"}).json()[
            "status"
        ]
        == "insufficient"
    )
    assert (
        client.post(
            root + "/ask",
            json={"question": "Travel", "provider": "groq", "model": "a", "key": "x"},
        ).status_code
        == 400
    )
    assert client.get(
        root + "/compare", params={"left": a["id"], "right": b["id"]}
    ).json()[0]["numbers_changed"]
    assert "INR 450" in client.post(path + "/extract?fmt=csv", json={}).text
    assert client.post(path + "/extract", json={}).json()[0]["value"] == "INR 450"
    assert client.delete(path).status_code == 200
    assert client.get(path).status_code == 404
    assert client.delete(root).status_code == 200
    assert client.get(root + "/documents").status_code == 404


def test_bad_upload_and_validation(client):
    assert (
        client.post("spaces/local/documents?name=bad.pdf", content=b"oops").status_code
        == 400
    )
    assert (
        client.post(
            "spaces/local/documents?name=../file.pdf", content=b"no"
        ).status_code
        == 400
    )
    assert (
        client.post("spaces/local/ask", json={"question": "why", "k": 50}).status_code
        == 422
    )
    assert (
        client.post(
            "spaces/local/documents?name=big.txt", content=b"x" * 8388609
        ).status_code
        == 413
    )


def test_provider_failure_and_invalid_citation_never_masquerade_as_answers(
    client, monkeypatch
):
    from src.generator import Provider, ProviderError
    import json

    root = "spaces/local"
    assert client.post(
        root + "/documents?name=terms.txt", content=b"Returns cost USD 25."
    ).is_success
    calls = []

    def stub(self, path, data=None):
        calls.append(path)
        if path == "/models":
            return {"data": [{"id": "test-chat"}]}
        if path == "/embed":
            raise ProviderError("Embedding service unavailable.")
        assert path == "/chat/completions"
        assert self.headers["Authorization"] == "Bearer temp"
        assert "temp" not in json.dumps(data["messages"])
        if len(calls) == 4:
            raise ProviderError("Service busy.")
        answer = {
            "claims": [
                {
                    "ref": "S1" if len(calls) == 3 else "S2",
                    "quote": "Returns cost USD 25.",
                    "claim": "Returns cost USD 25.",
                }
            ]
        }
        return {"choices": [{"message": {"content": json.dumps(answer)}}]}

    monkeypatch.setattr(Provider, "request", stub)
    provider = {"provider": "openai", "key": "temp"}
    assert client.post("models", json=provider).json() == ["test-chat"]
    ask = {
        **provider,
        "question": "Returns cost?",
        "model": "test-chat",
        "consent": True,
    }
    out = client.post(root + "/ask", json={**ask, "embedding": "example"}).json()
    assert "keyword search" in out["note"] and out["status"] == "generated"
    assert out["claims"][0]["ref"] == out["sources"][0]["ref"]
    fallback = client.post(root + "/ask", json=ask).json()
    assert (
        fallback["sources"]
        and fallback["status"] == "evidence"
        and not fallback["claims"]
    )
    unverified = client.post(root + "/ask", json=ask).json()
    assert unverified["status"] == "unverified" and not unverified["claims"]
    assert (
        client.post(root + "/ask", json={**ask, "question": "Mars?"}).json()["status"]
        == "insufficient"
    )
    assert len(calls) == 5


def test_builtin_evaluation_is_isolated_and_has_no_model_claim(client):
    assert client.get("spaces/local/documents").json() == []
    report = client.post("evaluation").json()
    assert report["answerable"] == 28 and report["unsupported"] == 10
    assert report["recall_at_5"] >= 25 / 28
    assert report["unsupported_no_results"] >= 0.9
    assert report["generated_citation_accuracy"] is None
    assert client.get("spaces/local/documents").json() == []
    assert client.get("spaces").json() == [{"id": "local", "name": "My library"}]
