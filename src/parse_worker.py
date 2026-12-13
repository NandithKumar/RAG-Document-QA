"""A short-lived parser. The parent enforces the deadline on Windows and Linux."""

import json, sys
from .document_loader import DocumentLoader, MAX_BYTES


def main():
    if sys.platform.startswith("linux"):
        import resource

        limit = 512 * 1024**2
        resource.setrlimit(resource.RLIMIT_AS, (limit, limit))
    try:
        reader = DocumentLoader()
        passages = reader.parse(sys.argv[1], sys.stdin.buffer.read(MAX_BYTES + 1))
        output = dict(
            passages=[vars(c) for c in passages], skipped=reader.skipped_pages
        )
    except (Exception, MemoryError):
        output = {
            "error": "Cannot read this file. Check its format, size, encoding and whether it requires OCR."
        }
    sys.stdout.buffer.write(json.dumps(output, ensure_ascii=False).encode("utf-8"))


if __name__ == "__main__":
    main()
