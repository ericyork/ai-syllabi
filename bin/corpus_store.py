"""Local, rebuildable SQLite snapshots shared by the semester commands."""

from contextlib import closing
import json
from pathlib import Path
import sqlite3
from zlib import compress, decompress


DATABASE = Path(__file__).resolve().parents[1] / "data" / "corpus.sqlite3"


def read_snapshot(kind, fingerprint):
    if not DATABASE.is_file():
        return None
    with closing(sqlite3.connect(DATABASE)) as db:
        if not db.execute("SELECT 1 FROM sqlite_schema WHERE name = 'snapshots'").fetchone():
            return None
        row = db.execute("SELECT data FROM snapshots WHERE kind = ? AND fingerprint = ?",
                         (kind, fingerprint)).fetchone()
    return json.loads(decompress(row[0])) if row else None


def save_snapshot(kind, fingerprint, data, *, replace=False):
    DATABASE.parent.mkdir(parents=True, exist_ok=True)
    payload = compress(json.dumps(data, ensure_ascii=False).encode(), level=3)
    with closing(sqlite3.connect(DATABASE)) as db, db:
        db.execute("CREATE TABLE IF NOT EXISTS snapshots (kind TEXT, fingerprint TEXT, "
                   "data BLOB NOT NULL, PRIMARY KEY (kind, fingerprint)) WITHOUT ROWID")
        conflict = "DO UPDATE SET data = excluded.data" if replace else "DO NOTHING"
        db.execute("INSERT INTO snapshots VALUES (?, ?, ?) ON CONFLICT " + conflict,
                   (kind, fingerprint, payload))
        actual, = db.execute("SELECT data FROM snapshots WHERE kind = ? AND fingerprint = ?",
                             (kind, fingerprint)).fetchone()
        if actual != payload:
            raise OSError(f"SQLite read-back failed for {kind} snapshot {fingerprint}.")
