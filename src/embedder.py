"""Optional Ollama-only embeddings. SQLite stores numeric arrays, never Python objects."""

import struct, math, time
from .generator import Provider, ProviderError, local_model


def normalized(values):
    if (
        not isinstance(values, list)
        or not 1 <= len(values) <= 4096
        or not all(isinstance(v, (float, int)) and abs(v) < 1e12 for v in values)
    ):
        raise ProviderError("Invalid embedding.")
    norm = math.sqrt(sum(x * x for x in values))
    if norm <= 0:
        raise ProviderError("Empty embedding.")
    return [x / norm for x in values]


class Embedder:
    def __init__(self, model_name, *, transport=None, threshold=0.60):
        self.model = local_model(model_name)
        self.client = Provider("ollama", transport=transport)
        self.threshold = threshold

    def embed(self, texts):
        response = self.client.request(
            "/embed", {"model": self.model, "input": texts, "truncate": False}
        )
        output = response.get("embeddings")
        if not isinstance(output, list) or len(output) != len(texts):
            raise ProviderError("Incomplete embedding response.")
        return [normalized(v) for v in output]

    def rank(self, library, ws, doc, query):
        start = time.monotonic()
        rows = library.candidates(ws, doc, limit=1501)
        if not rows:
            return []
        if len(rows) > 1500:
            raise ProviderError(
                "Limit hybrid search to a smaller collection or document."
            )
        q = self.embed([query])[0]
        codec = struct.Struct("<" + "f" * len(q))
        ranked = []
        for offset in range(0, len(rows), 24):
            if time.monotonic() - start > 90:
                raise ProviderError("Indexing paused. Retry to reuse saved batches.")
            batch = rows[offset : offset + 24]
            ids = [p["id"] for p in batch]
            params = ",".join("?" for _ in ids)
            with library.connection() as db:
                cached = dict(
                    db.execute(
                        f"SELECT id,vector FROM vectors WHERE model=? AND id IN ({params})",
                        [self.model, *ids],
                    )
                )
            missing = [
                p
                for p in batch
                if p["id"] not in cached or len(cached[p["id"]]) != codec.size
            ]
            if missing:
                vectors = self.embed([p["body"] for p in missing])
                if any(len(v) != len(q) for v in vectors):
                    raise ProviderError("Inconsistent embedding dimensions.")
                with library.connection() as db:
                    for p, v in zip(missing, vectors):
                        packed = codec.pack(*v)
                        cached[p["id"]] = packed
                        db.execute(
                            "INSERT OR REPLACE INTO vectors SELECT id,?,? FROM passages WHERE id=?",
                            (self.model, packed, p["id"]),
                        )
            for p in batch:
                score = sum(a * b for a, b in zip(q, codec.unpack(cached[p["id"]])))
                if score >= self.threshold:
                    ranked.append((score, p))
        return [p for score, p in sorted(ranked, key=lambda pair: -pair[0])[:60]]
