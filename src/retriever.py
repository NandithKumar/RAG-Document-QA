"""Scoped evidence retrieval with an explicit lexical-support gate."""

import re, math, unicodedata
from .library import Library

STOP = set(
    "a an does do did is are i in of what which how why when who where much many long often quickly be on within it you tell me us please could would to from can should the was they this that there and or as all for have has will at by any about with your document documents".split()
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


DAYS = set("monday tuesday wednesday thursday friday saturday sunday".split())


def root(word: str) -> str:
    """Conservative English inflection matching only for the relevance filter."""
    if len(word) < 5 or not word.isascii() or not word.isalpha():
        return word
    if word.endswith("ies") and len(word) >= 6:
        return word[:-3] + "y"
    if word.endswith("s") and not word.endswith(("ss", "us", "is")):
        word = word[:-1]
    for suffix in ("ment", "ing", "ed"):
        if word.endswith(suffix) and len(word) >= len(suffix) + 4:
            word = word[: -len(suffix)]
            break
    return word[:-1] if len(word) > 4 and word.endswith("e") else word


def constrained(words: list[str], body: str) -> bool:
    # Exact identifiers and weekdays also apply to semantic-only matches.
    tokens = set(terms(body))
    for word in words:
        if any(c.isdigit() for c in word) and word not in tokens:
            return False
        day = word.removesuffix("s")
        if day in DAYS and day not in tokens and day + "s" not in tokens:
            return False
    if "email" in words and not re.search(r"[^\s@]+@[^\s@]+\.[^\s@]+", body):
        return False
    return True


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
        roots = {root(w) for w in words}
        required = math.ceil(0.6 * len(roots))
        lexical = [
            p
            for p in candidates
            if len(roots.intersection(map(root, terms(p["body"])))) >= required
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
            if identity in seen or not constrained(words, p["body"]):
                continue
            seen.add(identity)
            result.append({**p, "ref": "S" + str(len(result) + 1)})
            if len(result) == limit:
                break
        return result
