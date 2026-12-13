"""Single-user SQLite catalogue. Workspace IDs are scopes, not identities."""
from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path
import hashlib, sqlite3, uuid
from .document_loader import Document

SCHEMA = """
BEGIN IMMEDIATE;
CREATE TABLE IF NOT EXISTS workspaces(id TEXT PRIMARY KEY,name TEXT UNIQUE NOT NULL);
INSERT OR IGNORE INTO workspaces VALUES ('local','My library');
CREATE TABLE IF NOT EXISTS documents(
 id TEXT PRIMARY KEY,ws TEXT NOT NULL REFERENCES workspaces ON DELETE CASCADE,
 name TEXT NOT NULL,version INTEGER NOT NULL,digest TEXT NOT NULL,
 bytes INTEGER NOT NULL,count INTEGER NOT NULL,created TEXT DEFAULT CURRENT_TIMESTAMP,
 UNIQUE(ws,digest), UNIQUE(ws,name,version));
CREATE INDEX IF NOT EXISTS versions ON documents(ws,name,version DESC);
CREATE TABLE IF NOT EXISTS passages(
 id INTEGER PRIMARY KEY AUTOINCREMENT,doc TEXT NOT NULL REFERENCES documents ON DELETE CASCADE,
 position INTEGER NOT NULL,location TEXT NOT NULL,page INTEGER,body TEXT NOT NULL,UNIQUE(doc,position));
CREATE VIRTUAL TABLE IF NOT EXISTS terms USING fts5(body,tokenize='unicode61 remove_diacritics 2');
CREATE TRIGGER IF NOT EXISTS add_fts AFTER INSERT ON passages BEGIN
 INSERT INTO terms(rowid,body) VALUES(new.id,new.body); END;
CREATE TRIGGER IF NOT EXISTS del_fts AFTER DELETE ON passages BEGIN
 DELETE FROM terms WHERE rowid=old.id; END;
CREATE TABLE IF NOT EXISTS vectors(
 id INTEGER REFERENCES passages ON DELETE CASCADE,model TEXT,vector BLOB NOT NULL,PRIMARY KEY(id,model));
PRAGMA user_version=1;
COMMIT;
"""
COLUMNS = "p.id,p.doc,p.position,p.location,p.page,p.body,d.name,d.version"
ACTIVE = "d.version=(SELECT max(v.version) FROM documents v WHERE v.ws=d.ws AND v.name=d.name)"


class Library:
    def __init__(self, path: Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connection() as conn:
            version = conn.execute("PRAGMA user_version").fetchone()[0]
            if version > 1:
                raise RuntimeError("This library needs a newer app version.")
            if version == 0:
                conn.executescript(SCHEMA)

    @contextmanager
    def connection(self):
        db = sqlite3.connect(self.path, timeout=8)
        db.row_factory = sqlite3.Row
        try:
            with db:
                db.execute("PRAGMA foreign_keys=ON")
                db.execute("PRAGMA secure_delete=ON")
                yield db
        finally:
            db.close()

    def spaces(self):
        with self.connection() as db:
            return [
                dict(r) for r in db.execute("SELECT * FROM workspaces ORDER BY rowid")
            ]

    def create(self, name: str):
        name = name.strip()
        if not 1 <= len(name) <= 60:
            raise ValueError("Choose a workspace name, up to 60 characters.")
        ident = uuid.uuid4().hex
        with self.connection() as db:
            try:
                db.execute("INSERT INTO workspaces VALUES(?,?)", (ident, name))
            except sqlite3.IntegrityError as e:
                raise ValueError("Workspace name already exists.") from e
        return ident

    @staticmethod
    def require(db, ws):
        if not db.execute("SELECT 1 FROM workspaces WHERE id=?", (ws,)).fetchone():
            raise LookupError

    def list(self, ws: str):
        with self.connection() as db:
            self.require(db, ws)
            return [
                dict(r)
                for r in db.execute(
                    f"SELECT d.*,({ACTIVE}) active FROM documents d WHERE d.ws=? ORDER BY d.rowid DESC",
                    (ws,),
                )
            ]

    def store(self, ws: str, name: str, raw: bytes, chunks: list[Document]):
        digest = hashlib.sha256(raw).hexdigest()
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            self.require(db, ws)
            existing = db.execute(
                "SELECT * FROM documents WHERE ws=? AND digest=?", (ws, digest)
            ).fetchone()
            if existing:
                return {**dict(existing), "duplicate": True}
            n, volume = db.execute(
                "SELECT count(*),coalesce(sum(count),0) FROM documents WHERE ws=?",
                (ws,),
            ).fetchone()
            if n >= 200 or volume + len(chunks) > 25000:
                raise ValueError(
                    "Workspace limit reached (200 versions or 25,000 passages)."
                )
            version = db.execute(
                "SELECT coalesce(max(version),0)+1 FROM documents WHERE ws=? AND name=?",
                (ws, name),
            ).fetchone()[0]
            doc = uuid.uuid4().hex
            db.execute(
                "INSERT INTO documents(id,ws,name,version,digest,bytes,count) VALUES (?,?,?,?,?,?,?)",
                (doc, ws, name, version, digest, len(raw), len(chunks)),
            )
            db.executemany(
                "INSERT INTO passages(doc,position,location,page,body) VALUES (?,?,?,?,?)",
                (
                    (doc, i, c.metadata["location"], c.metadata["page"], c.page_content)
                    for i, c in enumerate(chunks, 1)
                ),
            )
            return {
                "id": doc,
                "version": version,
                "duplicate": False,
                "count": len(chunks),
            }

    def preview(self, ws, doc):
        with self.connection() as db:
            rows = db.execute(
                f"SELECT {COLUMNS} FROM passages p JOIN documents d ON p.doc=d.id WHERE d.ws=? AND d.id=? ORDER BY p.position",
                (ws, doc),
            ).fetchall()
            if not rows:
                raise LookupError
            return [dict(r) for r in rows]

    def delete(self, ws, doc):
        with self.connection() as db:
            if not db.execute(
                "DELETE FROM documents WHERE ws=? AND id=?", (ws, doc)
            ).rowcount:
                raise LookupError

    def remove_space(self, ws):
        if ws == "local":
            raise ValueError("The default workspace cannot be removed.")
        with self.connection() as db:
            if not db.execute("DELETE FROM workspaces WHERE id=?", (ws,)).rowcount:
                raise LookupError

    def rebuild(self, ws, doc):
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            items = [
                r
                for r in db.execute(
                    "SELECT p.id,p.body FROM passages p JOIN documents d ON d.id=p.doc WHERE d.ws=? AND d.id=?",
                    (ws, doc),
                )
            ]
            if not items:
                raise LookupError
            db.executemany("DELETE FROM terms WHERE rowid=?", [(r[0],) for r in items])
            db.executemany("DELETE FROM vectors WHERE id=?", [(r[0],) for r in items])
            db.executemany("INSERT INTO terms(rowid,body) VALUES (?,?)", items)
            return len(items)

    def candidates(self, ws, doc, match=None, limit=40):
        # Unfiltered queries only consider the latest surviving version per name.
        scope = ACTIVE if not doc else "d.id=?"
        args = [ws] + ([doc] if doc else [])
        query = f"SELECT {COLUMNS} FROM passages p JOIN documents d ON d.id=p.doc "
        if match:
            query += "JOIN terms ON terms.rowid=p.id "
        query += "WHERE d.ws=? AND " + scope
        if match:
            query += " AND terms MATCH ? ORDER BY bm25(terms),p.id"
            args.append(match)
        else:
            query += " ORDER BY p.id"
        with self.connection() as db:
            self.require(db, ws)
            return [dict(r) for r in db.execute(query + " LIMIT ?", [*args, limit])]
