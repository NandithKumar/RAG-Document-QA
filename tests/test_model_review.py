import pytest

from evaluation.model_review import review, score
from src.generator import Provider


def test_review_never_auto_grades_meaning(monkeypatch):
    import json

    def quote(self, path, data):
        assert self.local and path == "/chat"
        body = json.loads(data["messages"][1]["content"])["evidence"]["S1"]
        return {
            "message": {
                "content": json.dumps(
                    {"claims": [{"claim": body, "quote": body, "ref": "S1"}]}
                )
            }
        }

    monkeypatch.setattr(Provider, "request", quote)
    report = review("example")
    metrics = score(report)
    assert metrics["answer_correctness"] is None and metrics["faithfulness"] is None
    assert metrics["generated_citation_accuracy"] == 1.0
    assert 0 < metrics["answered"] < 28
    assert metrics["unsupported_rejection"] == 1
    for row in report["rows"]:
        if row["claims"]:
            row.update(correct=True, faithful=True)
    completed = score(report)
    assert completed["answer_correctness"] == round(completed["answered"] / 28, 4)
    assert completed["faithfulness"] == 1.0
    report["rows"][0]["claims"][0]["quote"] = "Invented"
    assert score(report)["generated_citation_accuracy"] < 1


def test_hosted_review_model_refused():
    with pytest.raises(ValueError, match="cloud"):
        review("example:cloud")
