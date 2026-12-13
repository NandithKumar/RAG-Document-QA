"""Separate a local Ollama run from a person's correctness and faithfulness labels."""

import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

from evaluation.run import seed
from src.generator import Generator, Provider, ProviderError
from src.library import Library
from src.retriever import Retriever


def cases():
    return json.loads(
        Path(__file__).with_name("cases.json").read_text(encoding="utf-8")
    )


def review(model: str):
    generator = Generator(Provider("ollama"), model)
    data = cases()
    rows = []
    with TemporaryDirectory() as root:
        db = Library(Path(root) / "review.db")
        seed(db, data)
        for question, name, pos in data["queries"]:
            start = perf_counter()
            passages = Retriever(db).search("local", question, k=5)
            claims = generator.generate(question, passages) if passages else []
            sources = {p["ref"]: p for p in passages}
            rows.append(
                {
                    "question": question,
                    "expected": data["documents"][name][pos - 1] if name else None,
                    "claims": [
                        {
                            **c,
                            "name": sources[c["ref"]]["name"],
                            "position": sources[c["ref"]]["position"],
                        }
                        for c in claims
                    ],
                    "elapsed_ms": round((perf_counter() - start) * 1000, 2),
                    "correct": None,
                    "faithful": None,
                }
            )
    return {"model": model, "retrieval": "BM25 + lexical gate", "rows": rows}


def score(report):
    data = cases()
    rows = report["rows"]
    if [r["question"] for r in rows] != [q[0] for q in data["queries"]]:
        raise ValueError("The review must include all questions in the original order.")
    citations = []
    positives = []
    negatives = []
    graded = []
    for row, (_, name, pos) in zip(rows, data["queries"]):
        claims = row["claims"]
        if name:
            positives.append(row)
        else:
            negatives.append(not claims)
        if claims:
            graded.append(row)
        for claim in claims:
            citations.append(
                bool(
                    name
                    and claim["name"] == name
                    and claim["position"] == pos
                    and claim["quote"]
                    and claim["quote"] in data["documents"][name][pos - 1]
                )
            )

    def ratio(flags):
        return round(sum(flags) / len(flags), 4) if flags else None

    marked = bool(graded) and all(
        isinstance(r[k], bool) for r in graded for k in ("correct", "faithful")
    )
    return {
        "answered": sum(bool(r["claims"]) for r in positives),
        "answerable": len(positives),
        "generated_claims": len(citations),
        "generated_citation_accuracy": ratio(citations),
        "unsupported_rejection": ratio(negatives),
        "answer_correctness": ratio(
            [bool(r["claims"]) and r["correct"] for r in positives]
        )
        if marked
        else None,
        "faithfulness": ratio([r["faithful"] for r in graded]) if marked else None,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    choice = parser.add_mutually_exclusive_group(required=True)
    choice.add_argument("--model", help="Installed local Ollama chat model")
    choice.add_argument("--score", type=Path, help="Human-labelled review file")
    parser.add_argument("--out", type=Path, default=Path("data/model-review.json"))
    args = parser.parse_args()
    if args.score:
        report = json.loads(args.score.read_text(encoding="utf-8-sig"))
    else:
        if args.out.exists():
            parser.error("Select a new --out path to preserve the earlier review.")
        try:
            report = review(args.model)
        except (ProviderError, ValueError) as err:
            parser.error(str(err))
        args.out.parent.mkdir(exist_ok=True, parents=True)
        with args.out.open("x", encoding="utf-8") as f:
            json.dump(report, f, indent=2)
        print(f"Review saved in {args.out}")
    print(json.dumps(score(report), indent=2))


if __name__ == "__main__":
    main()
