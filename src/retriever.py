"""Scoped evidence retrieval with an explicit lexical-support gate."""

import re, math, unicodedata
from .library import Library

STOP = set(
    "a an does do did is are i in of what which how why when who on within it you tell me us please could would to from can should the was they this that there and or as all for have has will at by any about with your document documents".split()
)


def terms(text):
    normalized = unicodedata.normalize("NFKD", text.casefold())
    return list(
        dict.fromkeys(
            t
            for t in re.findall(
                r"[^\W_]+",
                "".join(c for c in normalized if not unicodedata.combining(c)),
            )
            if t not in STOP and len(t) <= 64
        )
    )[:256]


class Retriever:
    def __init__(self, library: Library, k: int = 4):
        self.library = library
        self.k = k

    def search(self, ws: str, query: str, k=None, doc=None, *, semantic=None):
        limit = self.k if k is None else k
        if not 1 <= limit <= 10:
            raise ValueError("Use a result limit of 1–10.")
        words = terms(query)[:24]
        if not words:
            return []
        match = " OR ".join('"' + word + '"' for word in words)
        candidates = self.library.candidates(ws, doc, match, max(60, limit * 10))
        required = math.ceil(0.6 * len(words))
        lexical = [
            p
            for p in candidates
            if len(set(words).intersection(terms(p["body"]))) >= required
        ]
        streams = [lexical]
        if semantic:
            streams.append(semantic.rank(self.library, ws, doc, query))
        scores = {}
        pool = {}
        for stream in streams:
            for rank, p in enumerate(stream, 1):
                key = p["id"]
                scores[key] = scores.get(key, 0) + 1 / (60 + rank)
                pool[key] = p
        result = []
        seen = set()
        for key in sorted(scores, key=scores.get, reverse=True):
            p = pool[key]
            identity = (p["doc"], " ".join(p["body"].split()))
            if identity in seen:
                continue
            seen.add(identity)
            result.append({**p, "ref": "S" + str(len(result) + 1)})
            if len(result) == limit:
                break
        return result
