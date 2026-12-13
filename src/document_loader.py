"""Read untrusted bytes without writing client-supplied names to disk."""

from dataclasses import dataclass
import csv, re
from pathlib import Path
from io import BytesIO, StringIO
from zipfile import ZipFile, BadZipFile
from defusedxml.ElementTree import fromstring
from defusedxml.common import DefusedXmlException
from xml.etree.ElementTree import ParseError

MAX_BYTES = 8 * 1024**2
MAX_TEXT = 1_200_000
MAX_CHUNKS = 5000
EXTENSIONS = {".pdf", ".txt", ".md", ".csv", ".xlsx", ".docx", ".pptx"}


@dataclass(frozen=True)
class Document:
    page_content: str
    metadata: dict


def valid_name(name: str) -> str:
    if (
        not re.fullmatch(r"[^/\\:\x00-\x1f]{1,160}", name)
        or name.strip() != name
        or Path(name).suffix.lower() not in EXTENSIONS
    ):
        raise ValueError("Use a plain file name and a supported extension.")
    return name


def _xml(z, path):
    root = fromstring(z.read(path))
    for element in root.iter():
        element.tag = element.tag.split("}")[-1]
    return root


def _office(data, ext):
    with ZipFile(BytesIO(data)) as z:
        files = z.infolist()
        if (
            len(files) > 1200
            or sum(f.file_size for f in files) > 24 * 1024**2
            or any(
                f.flag_bits & 1 or f.filename.lower().endswith("vbaproject.bin")
                for f in files
            )
        ):
            raise ValueError("Oversized, encrypted or macro-enabled Office archive.")
        names = z.namelist()
        if len(set(names)) != len(names):
            raise ValueError("Ambiguous Office archive.")
        if ext == ".docx":
            for i, p in enumerate(_xml(z, "word/document.xml").iter("p"), 1):
                yield f"Paragraph {i}", "".join(t.text or "" for t in p.iter("t"))
        elif ext == ".pptx":
            slides = sorted(
                (int(m[1]), n)
                for n in names
                if (m := re.fullmatch(r"ppt/slides/slide(\d+)\.xml", n))
            )
            for i, n in slides:
                yield f"Slide {i}", " ".join(t.text or "" for t in _xml(z, n).iter("t"))
        else:
            strings = []
            if "xl/sharedStrings.xml" in names:
                strings = [
                    "".join(t.text or "" for t in s.iter("t"))
                    for s in _xml(z, "xl/sharedStrings.xml").iter("si")
                ]
            for n in sorted(names):
                if not re.fullmatch(r"xl/worksheets/sheet\d+\.xml", n):
                    continue
                for i, row in enumerate(_xml(z, n).iter("row"), 1):
                    cells = []
                    for c in row.iter("c"):
                        value = c.findtext("v") or "".join(
                            t.text or "" for t in c.iter("t")
                        )
                        if c.get("t") == "s":
                            if not value.isdecimal():
                                raise ValueError("Invalid shared string index.")
                            value = strings[int(value)]
                        if value:
                            cells.append(
                                (c.get("r", "") + ": " if c.get("r") else "") + value
                            )
                    yield f"{Path(n).stem} · row {row.get('r', i)}", " | ".join(cells)


def _pdf(data):
    from pypdf import PdfReader
    from pypdf.errors import PyPdfError

    if not data.startswith(b"%PDF-"):
        raise ValueError("Invalid PDF header.")
    try:
        reader = PdfReader(BytesIO(data))
        if reader.is_encrypted or len(reader.pages) > 150:
            raise ValueError("Use an unlocked PDF of at most 150 pages.")
        for n, page in enumerate(reader.pages, 1):
            yield f"Page {n}", page.extract_text() or ""
    except PyPdfError as exc:
        raise ValueError("Could not parse the PDF.") from exc


def _blocks(data, ext):
    if ext == ".pdf":
        yield from _pdf(data)
    elif ext in {".docx", ".pptx", ".xlsx"}:
        yield from _office(data, ext)
    else:
        text = data.decode("utf-8-sig")
        if "\x00" in text:
            raise ValueError("Binary input is not text.")
        if ext == ".csv":
            rows = csv.reader(StringIO(text, newline=""), strict=True)
            header = next(rows, [])
            if len(header) > 128:
                raise ValueError("CSV exceeds 128 columns.")
            for i, row in enumerate(rows, 2):
                if not row:
                    continue
                if len(row) != len(header):
                    raise ValueError(f"Check column count in row {i}.")
                yield f"Row {i}", " | ".join(f"{k}: {v}" for k, v in zip(header, row))
        else:
            section = "Text"
            for part in re.split(r"\n\s*\n|(?m:(?=^#{1,6} ))", text):
                if m := re.match(r"^#{1,6}\s+([^\n]+)", part):
                    section = m[1].strip()[:120]
                elif m := re.match(r"^(Section \d+:[^\n]+)", part):
                    section = m[1][:120]
                yield section, part


class DocumentLoader:
    def __init__(self, chunk_size: int = 800, chunk_overlap: int = 80):
        if not 0 <= chunk_overlap < chunk_size <= 4000:
            raise ValueError("Overlap must be smaller than chunk size.")
        self.size, self.overlap = chunk_size, chunk_overlap
        self.skipped_pages = []

    def load(self, path: str) -> list[Document]:
        file = Path(path)
        valid_name(file.name)
        if not file.is_file():
            raise ValueError("Document does not exist.")
        with file.open("rb") as source:
            return self.parse(file.name, source.read(MAX_BYTES + 1))

    def parse(self, name: str, data: bytes) -> list[Document]:
        ext = Path(valid_name(name)).suffix.lower()
        if not 0 < len(data) <= MAX_BYTES:
            raise ValueError("Upload a nonempty document up to 8 MiB.")
        chunks = []
        total = 0
        self.skipped_pages = []
        try:
            for block, (where, source) in enumerate(_blocks(data, ext), 1):
                text = source.strip()
                total += len(text)
                if total > MAX_TEXT:
                    raise ValueError("Document text is too long.")
                page = int(where.split()[1]) if ext == ".pdf" else None
                if page and not text:
                    self.skipped_pages.append(page)
                start = 0
                while start < len(text):
                    end = min(start + self.size, len(text))
                    if end < len(text):
                        cut = text.rfind(
                            " ", start + max(self.size // 2, self.overlap + 1), end
                        )
                        if cut > start:
                            end = cut
                    piece = text[start:end].strip()
                    if piece:
                        chunks.append(
                            Document(
                                piece,
                                dict(
                                    source=name,
                                    location=where,
                                    section=where,
                                    page=page,
                                    block=block,
                                    start=start,
                                ),
                            )
                        )
                    if len(chunks) > MAX_CHUNKS:
                        raise ValueError("Too many passages. Split this document.")
                    if end == len(text):
                        break
                    start = end - self.overlap
        except (
            KeyError,
            IndexError,
            BadZipFile,
            ParseError,
            DefusedXmlException,
            UnicodeError,
            csv.Error,
            RuntimeError,
            NotImplementedError,
        ) as exc:
            raise ValueError(
                "Invalid, unsupported or encrypted document. Text files must use UTF-8."
            ) from exc
        if not chunks:
            raise ValueError("No readable text. Run OCR on scanned pages first.")
        return chunks
