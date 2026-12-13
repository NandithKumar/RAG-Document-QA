"""Small transparent retrieval benchmark. No text generation is performed."""

import argparse
import json
import math
import platform
import statistics
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter


from src.document_loader import DocumentLoader
from src.embedder import Embedder
from src.library import Library
from src.retriever import Retriever


def seed(db: Library, data: dict):
    for name, texts in data["documents"].items():
        raw = "\n\n".join(texts).encode()
        db.store("local", name, raw, DocumentLoader().parse(name, raw))


def evaluate(model: str | None = None):
    data = json.loads(
        Path(__file__).with_name("cases.json").read_text(encoding="utf-8")
    )
    try:
        import psutil

        process = psutil.Process()
    except ImportError:
        # The browser needs no development dependencies.
        process = None

    def rss():
        return process.memory_info().rss / 1048576 if process else None

    samples = [rss()]
    with TemporaryDirectory() as root:
        db = Library(Path(root) / "trial.db")
        start = perf_counter()
        seed(db, data)
        seconds = perf_counter() - start
        samples.append(rss())
        retriever = Retriever(db)
        semantic = Embedder(model) if model else None
        durations = []
        ranks = []
        unknown = []
        misses = []
        valid = []
        precisions = []
        for q, file, pos in data["queries"]:
            start = perf_counter()
            results = retriever.search("local", q, k=5, semantic=semantic)
            durations.append((perf_counter() - start) * 1000)
            samples.append(rss())
            for s in results:
                valid.append(
                    data["documents"][s["name"]][s["position"] - 1] == s["body"]
                )
            if file:
                rank = next(
                    (
                        i
                        for i, p in enumerate(results, 1)
                        if (p["name"], p["position"]) == (file, pos)
                    ),
                    0,
                )
                ranks.append(rank)
                precisions.append(float(bool(rank)) / 5)
                if rank != 1:
                    misses.append([q, rank])
            else:
                unknown.append(not results)
                if results:
                    misses.append([q, "unexpected evidence"])
        return {
            "python": sys.version.split()[0],
            "system": platform.system(),
            "retrieval": model or "BM25 + lexical gate",
            "documents": len(data["documents"]),
            "passages": sum(len(r) for r in data["documents"].values()),
            "answerable": len(ranks),
            "unsupported": len(unknown),
            "recall_at_5": round(sum(bool(r) for r in ranks) / len(ranks), 4),
            "precision_at_5": round(statistics.mean(precisions), 4),
            "mrr": round(statistics.mean(1 / r if r else 0 for r in ranks), 4),
            "returned_source_count": len(valid),
            "passage_locator_accuracy": round(statistics.mean(valid), 4)
            if valid
            else None,
            "unsupported_no_results": round(statistics.mean(unknown), 4),
            "latency_ms_p50": round(statistics.median(durations), 3),
            "latency_ms_p95": round(
                sorted(durations)[math.ceil(0.95 * len(durations)) - 1], 3
            ),
            "sampled_process_rss_mib": round(max(samples), 2) if process else None,
            "index_seconds": round(seconds, 4),
            "documents_per_second": round(len(data["documents"]) / seconds, 2),
            "non_first_or_false_positive": misses,
            "generated_citation_accuracy": None,
            "answer_correctness": None,
            "faithfulness": None,
        }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--embedding", help="Optional installed Ollama embedding model")
    print(json.dumps(evaluate(parser.parse_args().embedding), indent=2))
