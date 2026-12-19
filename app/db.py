"""SQLite storage. The unique indexes are what finally stop duplicate payments."""
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS students (
    id INTEGER PRIMARY KEY, token_hash TEXT NOT NULL UNIQUE, profile TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS invoices (
    id INTEGER PRIMARY KEY, student_id INTEGER NOT NULL REFERENCES students ON DELETE CASCADE,
    filename TEXT NOT NULL, file BLOB, extraction TEXT, details TEXT, settings TEXT NOT NULL, summary TEXT);
CREATE TABLE IF NOT EXISTS quotes (
    invoice_id INTEGER PRIMARY KEY REFERENCES invoices ON DELETE CASCADE, rows TEXT NOT NULL, created TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS documents (
    invoice_id INTEGER NOT NULL REFERENCES invoices ON DELETE CASCADE, item TEXT NOT NULL,
    PRIMARY KEY (invoice_id, item));
CREATE TABLE IF NOT EXISTS uploads (
    invoice_id INTEGER NOT NULL REFERENCES invoices ON DELETE CASCADE, item TEXT NOT NULL, facts TEXT NOT NULL,
    PRIMARY KEY (invoice_id, item));
CREATE TABLE IF NOT EXISTS payments (
    id INTEGER PRIMARY KEY, reference TEXT NOT NULL UNIQUE,
    student_id INTEGER NOT NULL REFERENCES students ON DELETE CASCADE,
    invoice_id INTEGER NOT NULL REFERENCES invoices ON DELETE CASCADE,
    idempotency_key TEXT NOT NULL, request TEXT NOT NULL, fingerprint TEXT NOT NULL,
    status TEXT NOT NULL, snapshot TEXT NOT NULL, UNIQUE (student_id, idempotency_key));
DROP INDEX IF EXISTS one_live_payment;
CREATE UNIQUE INDEX one_live_payment ON payments (student_id, fingerprint) WHERE status NOT IN ('cancelled', 'rejected');
CREATE TABLE IF NOT EXISTS payment_events (
    id INTEGER PRIMARY KEY, payment_id INTEGER NOT NULL REFERENCES payments ON DELETE CASCADE,
    status TEXT NOT NULL, at TEXT NOT NULL, note TEXT NOT NULL DEFAULT '');
"""


def path() -> Path:
    return Path(os.getenv("DB_PATH") or Path(__file__).resolve().parent.parent / "data" / "eduforex.db")


@contextmanager
def transaction():
    """One write lock per request, so check-then-insert cannot race."""
    path().parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path(), timeout=15, isolation_level=None)
    con.row_factory = sqlite3.Row
    try:
        con.execute("PRAGMA foreign_keys = ON")
        con.execute("PRAGMA secure_delete = ON")
        con.execute("BEGIN IMMEDIATE")
        yield con
        con.execute("COMMIT")
    except BaseException:
        if con.in_transaction:
            con.execute("ROLLBACK")
        raise
    finally:
        con.close()


def init() -> None:
    path().parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path())
    con.executescript(SCHEMA)
    if "note" not in [r[1] for r in con.execute("PRAGMA table_info(payment_events)")]:  # older databases
        con.execute("ALTER TABLE payment_events ADD COLUMN note TEXT NOT NULL DEFAULT ''")
        con.commit()
    con.close()
