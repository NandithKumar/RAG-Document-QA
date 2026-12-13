"""Literal document review. A changed number is a review flag, not a contradiction."""

import csv, io, re
from difflib import SequenceMatcher


def compare(before, after):
    if len(before) * len(after) > 2_000_000:
        raise ValueError("Compare smaller documents.")
    diff = SequenceMatcher(
        None, [p["body"] for p in before], [p["body"] for p in after], autojunk=False
    )

    def numbers(rows):
        return re.findall(r"\d+(?:[.,]\d+)*", " ".join(p["body"] for p in rows))

    changes = []
    for tag, i, j, x, y in diff.get_opcodes():
        if tag == "equal":
            continue
        old, new = before[i:j], after[x:y]
        # Only align adjacent edits when headings make the pairing unambiguous.
        locations = [p["location"] for p in old]
        paired = (
            tag == "replace"
            and len(old) > 1
            and len(set(locations)) == len(old)
            and locations == [p["location"] for p in new]
        )
        groups = [([a], [b]) for a, b in zip(old, new)] if paired else [(old, new)]
        for left, right in groups:
            changes.append(
                dict(
                    kind=tag,
                    before=left,
                    after=right,
                    numbers_changed=tag == "replace"
                    and numbers(left) != numbers(right),
                )
            )
    return changes


PATTERNS = {
    "Date": r"\b(?:\d{4}-\d\d-\d\d|\d{1,2}/\d{1,2}/\d{4})\b",
    "Amount": r"(?:[$€£₹]|\b(?:USD|EUR|INR|GBP)\b)\s?\d[\d,]*(?:\.\d{1,2})?",
}


def extract(passages, labels):
    patterns = dict(PATTERNS)
    for label in labels:
        key = label.strip()
        if key and key not in patterns:
            if not re.fullmatch(r"[\w .-]{1,48}", key):
                raise ValueError("Use simple field labels.")
            patterns[key] = (
                r"(?:^|[|;\n])[^\S\n]*"
                + re.escape(key)
                + r"[^\S\n]*[:=][^\S\n]*([^|;\n]{1,160})"
            )
    rows = []
    for p in passages:
        for key, pattern in patterns.items():
            for found in re.finditer(pattern, p["body"], re.I):
                if len(rows) >= 2000:
                    raise ValueError("More than 2,000 results. Use a smaller source.")
                value = found.group(1 if found.lastindex else 0).strip()
                if value:
                    rows.append(
                        dict(
                            field=key,
                            value=value,
                            source=p["name"],
                            version=p["version"],
                            location=p["location"],
                            doc=p["doc"],
                            id=p["id"],
                            quote=p["body"],
                        )
                    )
    return rows


def csv_bytes(rows):
    buf = io.StringIO(newline="")
    writer = csv.writer(buf)

    def cell(v):
        s = str(v)
        return "'" + s if s.lstrip().startswith(("=", "+", "-", "@")) else s

    if rows:
        writer.writerow(rows[0].keys())
        for r in rows:
            writer.writerow([cell(v) for v in r.values()])
    return buf.getvalue().encode("utf-8-sig")
