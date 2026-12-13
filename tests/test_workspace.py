import pytest
from src.library import Library
from src.document_loader import DocumentLoader
from src.retriever import Retriever
from src.review import compare, extract, csv_bytes


@pytest.fixture
def db(tmp_path):
    return Library(tmp_path / "local.sqlite")


def add(db, s, name="rules.txt", ws="local"):
    raw = s.encode()
    return db.store(ws, name, raw, DocumentLoader().parse(name, raw))


def test_isolation_duplicate_persistence_delete(db):
    first = add(db, "Seats can be credited within 30 days.")
    assert add(db, "Seats can be credited within 30 days.", "copy.txt")["duplicate"]
    doc = first["id"]
    other = db.create("other")
    with pytest.raises(LookupError):
        db.preview(other, doc)
    with pytest.raises(LookupError):
        db.delete(other, doc)
    assert not Retriever(db).search(other, "credited")
    assert len(Library(db.path).list("local")) == 1
    db.delete("local", doc)
    assert not Retriever(db).search("local", "credited")


def test_revision_history_and_compare(db):
    a = add(db, "Refund window is 14 days.\n\nBasic service.")
    b = add(db, "Refund window is 30 days.\n\nBasic service.")
    assert b["version"] == 2
    assert [p["doc"] for p in Retriever(db).search("local", "refund window")] == [
        b["id"]
    ]
    old, new = (db.preview("local", x["id"]) for x in (a, b))
    diff = compare(old, new)
    assert (
        len(diff) == 1
        and diff[0]["numbers_changed"]
        and diff[0]["before"][0]["doc"] == a["id"]
    )
    db.delete("local", b["id"])
    assert Retriever(db).search("local", "refund window")[0]["doc"] == a["id"]


def test_topk_no_match_and_filters(db):
    a = add(
        db, "Delivery on Friday.\n\nDelivery fee is 100.\n\nDelivery time is 14 days."
    )
    add(db, "Article 22 details delivery.", "contract.txt")
    search = Retriever(db).search
    assert len(search("local", "delivery", k=1)) == 1
    assert len(search("local", "delivery", k=4)) == 4
    assert len(search("local", "delivery", doc=a["id"])) == 3
    assert not search("local", "How are meteorites formed?")
    assert not search("local", ' " OR * --')
    assert not search("local", "What is the solar eclipse delivery schedule on Mars?")
    assert len(search("local", "What is the delivery fee?")) == 1


def test_export_quotes_and_formula(db):
    add(db, "Invoice: USD 1,200.00\nOwner: Alice\nDue: 2026-12-12", "=file.txt")
    p = db.preview("local", db.list("local")[0]["id"])
    fields = extract(p, ["Owner"])
    assert {x["value"] for x in fields} == {"USD 1,200.00", "Alice", "2026-12-12"}
    assert all(x["value"] in x["quote"] for x in fields)
    assert "'=file" in csv_bytes(fields).decode("utf-8-sig")


def test_inflections_but_preserve_specific_constraints(db):
    add(
        db,
        "Store paint in the shed.\n\nService hours are on Saturday.\n\nModel A217 requires a license.",
    )
    search = Retriever(db).search
    assert search("local", "Where should paint be stored?")
    assert search("local", "Service hours on Saturdays?")
    assert not search("local", "Service hours on Sundays?")
    assert not search("local", "Service hours email?")
    assert not search("local", "Model A218 requires a license?")


def test_semantic_candidates_also_need_requested_contact(db):
    add(db, "Help desk opens today.\n\nHelp desk contact is team@example.org.")

    class Always:
        def rank(self, library, ws, doc, query):
            return library.candidates(ws, doc)

    matches = Retriever(db).search("local", "Help desk email", semantic=Always())
    assert len(matches) == 1 and "@example.org" in matches[0]["body"]


def test_compare_adjacent_heading_changes_separately(db):
    a = add(db, "# Budget\nUSD 12\n\n# Contacts\nOwner: Jack", "rules.md")
    b = add(db, "# Budget\nUSD 15\n\n# Contacts\nOwner: Alice", "rules.md")
    changes = compare(*[db.preview("local", d["id"]) for d in (a, b)])
    assert [x["numbers_changed"] for x in changes] == [True, False]
    assert changes[1]["after"][0]["location"] == "Contacts"


def test_parallel_import_is_idempotent(db):
    from concurrent.futures import ThreadPoolExecutor

    with ThreadPoolExecutor(max_workers=4) as pool:
        futures = [pool.submit(add, db, "Identical content") for _ in range(4)]
        results = [f.result() for f in futures]
    assert sum(not r["duplicate"] for r in results) == 1
    assert len({r["id"] for r in results}) == 1
    assert len(db.list("local")) == 1
