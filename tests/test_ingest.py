from io import BytesIO
from zipfile import ZipFile
import pytest
from reportlab.pdfgen import canvas
from src.document_loader import DocumentLoader, MAX_BYTES
from src.conversation import ConversationHistory


def test_page_boundaries():
    buf = BytesIO()
    pdf = canvas.Canvas(buf)
    for s in ("First policy", "Second policy"):
        pdf.drawString(22, 700, s)
        pdf.showPage()
    pdf.save()
    passages = DocumentLoader().parse("manual.pdf", buf.getvalue())
    assert [p.metadata["page"] for p in passages] == [1, 2]
    assert "Second" not in passages[0].page_content


def test_bounds_and_metadata():
    with pytest.raises(ValueError):
        DocumentLoader(100, 100)
    chunks = DocumentLoader(50, 8).parse(
        "notes.md", b"# Billing\n\nPayment due within 14 days. " * 6
    )
    assert all(
        c.metadata["section"] == "Billing" and len(c.page_content) <= 50 for c in chunks
    )
    with pytest.raises(ValueError):
        DocumentLoader().parse("notes.txt", b"x" * (MAX_BYTES + 1))


@pytest.mark.parametrize(
    "name,body",
    [
        ("../doc.txt", b"a"),
        ("binary.txt", b"\0"),
        ("a.pdf", b"fake"),
        ("a.txt", b"\xff"),
        ("bad.csv", b""),
        ("a.docx", b"no"),
        ("a.txt", b"  "),
        ("file.exe", b"x"),
    ],
)
def test_bad_inputs(name, body):
    with pytest.raises(ValueError):
        DocumentLoader().parse(name, body)


def archive(path, xml):
    data = BytesIO()
    with ZipFile(data, "w") as z:
        z.writestr(path, xml)
    return data.getvalue()


@pytest.mark.parametrize(
    "name,path,xml,location",
    [
        (
            "a.docx",
            "word/document.xml",
            "<body><p><r><t>Refund</t></r></p></body>",
            "Paragraph 1",
        ),
        (
            "a.pptx",
            "ppt/slides/slide2.xml",
            "<sld><p><r><t>Refund</t></r></p></sld>",
            "Slide 2",
        ),
        (
            "a.xlsx",
            "xl/worksheets/sheet1.xml",
            '<worksheet><row r="4"><c t="inlineStr"><is><t>Refund</t></is></c></row></worksheet>',
            "sheet1 · row 4",
        ),
    ],
)
def test_office_text(name, path, xml, location):
    p = DocumentLoader().parse(name, archive(path, xml))[0]
    assert p.metadata["location"] == location and "Refund" in p.page_content


def test_csv_preserves_table():
    p = DocumentLoader().parse("a.csv", b"Name,Due\nSouth,2026-12-31")[0]
    assert p.metadata["location"] == "Row 2" and "Due: 2026-12-31" in p.page_content


def test_actual_storage_bound():
    h = ConversationHistory(max_turns=2)
    for i in range(100):
        h.add("user", "note")
    assert len(h.messages) == 4
