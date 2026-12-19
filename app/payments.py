"""Simulated payments: a state machine, idempotent creation and duplicate detection. No money moves."""
import json
import secrets
import sqlite3
from datetime import datetime, timezone

from .parsing import compact
from .plan import InvoiceDetails

TRANSITIONS = {
    "draft": {"ready_for_review", "cancelled"},
    "ready_for_review": {"submitted", "cancelled"},
    "submitted": {"approved", "changes_requested", "rejected"},  # the partner bank decides
    "approved": {"processing"},
    "changes_requested": {"cancelled"},
    "processing": {"completed"},
    "completed": set(),
    "cancelled": set(),
    "rejected": set(),
}


class PaymentError(Exception):
    def __init__(self, message: str, status: int = 409):
        super().__init__(message)
        self.status = status


def fingerprint(q: InvoiceDetails) -> str:
    """The same bill gives the same fingerprint even when the file is uploaded again."""
    bill = compact(q.invoice_number) or f"{compact(q.payment_reference)}/{q.due_date}"
    return "|".join([compact(q.iban) or compact(q.account_number), bill, q.currency, f"{q.amount:.2f}"])


def _record(con, payment_id: int, status: str, note: str = "") -> None:
    con.execute("INSERT INTO payment_events (payment_id, status, at, note) VALUES (?, ?, ?, ?)",
                (payment_id, status, datetime.now(timezone.utc).isoformat(timespec="seconds"), note))


def view(con, row: sqlite3.Row) -> dict:
    events = con.execute("SELECT status, at, note FROM payment_events WHERE payment_id = ? ORDER BY id", (row["id"],))
    return {"id": row["id"], "reference": row["reference"], "invoice_id": row["invoice_id"], "status": row["status"],
            "next": sorted(TRANSITIONS[row["status"]]), "simulated": True,
            **json.loads(row["snapshot"]), "events": [dict(e) for e in events]}


def get(con, student_id: int, payment_id: int) -> sqlite3.Row:
    row = con.execute("SELECT * FROM payments WHERE id = ? AND student_id = ?", (payment_id, student_id)).fetchone()
    if not row:
        raise PaymentError("This payment does not exist.", 404)
    return row


def live_for_invoice(con, invoice_id: int) -> sqlite3.Row | None:
    return con.execute("SELECT * FROM payments WHERE invoice_id = ? AND status NOT IN ('cancelled', 'rejected')", (invoice_id,)).fetchone()


def create(con, student_id: int, invoice_id: int, key: str, q: InvoiceDetails, plan: dict, provider: str) -> tuple[dict, bool]:
    """Return (payment, created). The caller holds the write lock."""
    request = f"{invoice_id}|{provider}"
    same_key = con.execute("SELECT * FROM payments WHERE student_id = ? AND idempotency_key = ?",
                           (student_id, key)).fetchone()
    if same_key:
        if same_key["request"] != request:
            raise PaymentError("This idempotency key was already used for a different payment.", 422)
        return view(con, same_key), False
    mark = fingerprint(q)
    duplicate = con.execute("SELECT reference FROM payments WHERE student_id = ? AND fingerprint = ? "
                            "AND status NOT IN ('cancelled', 'rejected')", (student_id, mark)).fetchone()
    if duplicate:
        raise PaymentError(f"Duplicate stopped. This invoice already has payment {duplicate['reference']}, "
                           "so no second payment was created.")
    if plan["status"] != "ready":
        raise PaymentError("This payment is not ready. First: " + plan["next_steps"][0])
    quote = plan["chosen"]
    snapshot = {"invoice_number": q.invoice_number, "amount": str(q.amount), "currency": q.currency,
                "provider": provider, "rate": str(quote["rate"]), "cost": str(quote["cost"]),
                "cash_needed": str(quote["cash_needed"])}
    reference = f"SIM-{datetime.now(timezone.utc):%Y%m%d}-{secrets.token_hex(3).upper()}"
    new_id = con.execute(
        "INSERT INTO payments (reference, student_id, invoice_id, idempotency_key, request, fingerprint, status, snapshot) "
        "VALUES (?, ?, ?, ?, ?, ?, 'draft', ?)",
        (reference, student_id, invoice_id, key, request, mark, json.dumps(snapshot))).lastrowid
    _record(con, new_id, "draft")
    return view(con, get(con, student_id, new_id)), True


def advance(con, row: sqlite3.Row, to: str, note: str = "") -> None:
    if to == row["status"]:
        return  # a repeated click changes nothing
    if to not in TRANSITIONS[row["status"]]:
        raise PaymentError(f"A payment cannot go from {row['status']} to {to}.".replace("_", " "))
    con.execute("UPDATE payments SET status = ? WHERE id = ?", (to, row["id"]))
    _record(con, row["id"], to, note.strip()[:200])
