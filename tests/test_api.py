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
