"""REST API. Every change returns the whole journey, so the screen always matches the server."""
import hashlib
import json
import secrets
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from threading import Thread
from typing import Annotated, Literal

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, Request, Response, UploadFile
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import assistant, db, documents, extract, llm, payments, plan, rates, report
from .plan import InvoiceDetails, Profile, Settings

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")
MAX_UPLOAD = 8 * 1024 * 1024
Language = Literal["English", "Hindi", "Hinglish"]


@asynccontextmanager
async def lifespan(_):
    db.init()
    Thread(target=rates.get_rates, daemon=True).start()  # so the first student does not wait
    Thread(target=llm.check, daemon=True).start()
    yield


app = FastAPI(title="EduForex AI", lifespan=lifespan)


@app.exception_handler(payments.PaymentError)
def payment_error(_: Request, e: payments.PaymentError):
    return JSONResponse({"detail": str(e)}, e.status)


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def student_id(authorization: Annotated[str, Header()] = "") -> int:
    with db.transaction() as con:
        row = con.execute("SELECT id FROM students WHERE token_hash = ?",
                          (_hash(authorization.removeprefix("Bearer ")),)).fetchone()
    if not row:
        raise HTTPException(401, "Start by creating a student profile.")
    return row["id"]


Student = Annotated[int, Depends(student_id)]


# ---------- Reading and changing the journey ----------

def get_invoice(con, sid: int, invoice_id: int):
    row = con.execute("SELECT * FROM invoices WHERE id = ? AND student_id = ?", (invoice_id, sid)).fetchone()
    if not row:
        raise HTTPException(404, "This invoice does not exist.")
    return row


def editable_invoice(con, sid: int, invoice_id: int, confirmed: bool = True):
    row = get_invoice(con, sid, invoice_id)
    if payments.live_for_invoice(con, invoice_id):
        raise HTTPException(409, "This invoice has a simulated payment, so its plan is locked.")
    if confirmed and not row["details"]:
        raise HTTPException(409, "Confirm the invoice details first.")
    con.execute("UPDATE invoices SET summary = NULL WHERE id = ?", (invoice_id,))
    return row


def load_plan(con, sid: int, row) -> tuple[InvoiceDetails, dict]:
    if not row["details"]:
        raise HTTPException(409, "Confirm the invoice details first.")
    profile = con.execute("SELECT profile FROM students WHERE id = ?", (sid,)).fetchone()["profile"]
    ready = [r["item"] for r in con.execute("SELECT item FROM documents WHERE invoice_id = ?", (row["id"],))]
    uploads = {r["item"]: json.loads(r["facts"]) for r in
               con.execute("SELECT item, facts FROM uploads WHERE invoice_id = ?", (row["id"],))}
    details = InvoiceDetails.model_validate_json(row["details"])
    return details, plan.build(Profile.model_validate_json(profile), details,
                               Settings.model_validate_json(row["settings"]), ready, uploads=uploads)


def journey(con, sid: int) -> dict:
    student = con.execute("SELECT profile FROM students WHERE id = ?", (sid,)).fetchone()
    out = {"student": json.loads(student["profile"]), "invoice": None, "plan": None, "payment": None,
           "payments": [payments.view(con, r) for r in
                        con.execute("SELECT * FROM payments WHERE student_id = ? ORDER BY id DESC", (sid,))]}
    row = con.execute("SELECT * FROM invoices WHERE student_id = ? ORDER BY id DESC LIMIT 1", (sid,)).fetchone()
    if row:
        out["invoice"] = {"id": row["id"], "filename": row["filename"], "settings": json.loads(row["settings"]),
                          "summary": json.loads(row["summary"]) if row["summary"] else None,
                          "extraction": json.loads(row["extraction"]) if row["extraction"] else None,
                          "details": json.loads(row["details"]) if row["details"] else None}
        out["payment"] = next((p for p in out["payments"]
                               if p["invoice_id"] == row["id"] and p["status"] not in ("cancelled", "rejected")), None)
        if row["details"]:
            out["plan"] = load_plan(con, sid, row)[1]
    return out


@app.get("/api/status")
def status():
    return {"ai": llm.available() and not llm.problem(), "service": "Groq" if llm.on_groq() else "a local model",
            "problem": llm.problem()}


@app.post("/api/students", status_code=201)
def create_student(body: Profile):
    token = secrets.token_urlsafe(32)
    with db.transaction() as con:
        sid = con.execute("INSERT INTO students (token_hash, profile) VALUES (?, ?)",
                          (_hash(token), body.model_dump_json())).lastrowid
        return {"token": token, "journey": journey(con, sid)}


@app.get("/api/students/me")
def read_journey(sid: Student):
    with db.transaction() as con:
        return journey(con, sid)


@app.put("/api/students/me")
def update_student(sid: Student, body: Profile):
    with db.transaction() as con:
        con.execute("UPDATE students SET profile = ? WHERE id = ?", (body.model_dump_json(), sid))
        con.execute("UPDATE invoices SET summary = NULL WHERE student_id = ?", (sid,))
        return journey(con, sid)


@app.delete("/api/students/me", status_code=204)
def delete_student(sid: Student):
    with db.transaction() as con:
        con.execute("DELETE FROM students WHERE id = ?", (sid,))


# ---------- Document intelligence ----------

@app.post("/api/invoices/upload", status_code=201)
def upload_invoice(sid: Student, file: UploadFile = File()):
    data = file.file.read(MAX_UPLOAD + 1)
    if len(data) > MAX_UPLOAD:
        raise HTTPException(413, "The file is larger than 8 MB.")
    with db.transaction() as con:
        con.execute("INSERT INTO invoices (student_id, filename, file, settings) VALUES (?, ?, ?, ?)",
                    (sid, (file.filename or "invoice")[:200], data, Settings().model_dump_json()))
        return journey(con, sid)


@app.post("/api/invoices/{invoice_id}/extract")
def extract_invoice(sid: Student, invoice_id: int):
    with db.transaction() as con:
        row = editable_invoice(con, sid, invoice_id, confirmed=False)
        if row["file"] is None:
            raise HTTPException(409, "This file was already read and deleted. Upload it again.")
        # The file is deleted before reading, so a copy of it never stays behind.
        con.execute("UPDATE invoices SET file = NULL WHERE id = ?", (invoice_id,))
    try:
        result = extract.extract(row["file"])  # slow, so no database lock is held here
    except extract.InvoiceError as e:
        raise HTTPException(422, str(e)) from e
    with db.transaction() as con:
        con.execute("UPDATE invoices SET extraction = ? WHERE id = ?", (json.dumps(result), invoice_id))
        con.execute("INSERT OR IGNORE INTO documents VALUES (?, 'invoice')", (invoice_id,))
        return journey(con, sid)


@app.put("/api/invoices/{invoice_id}")
def confirm_details(sid: Student, invoice_id: int, body: InvoiceDetails):
    """The student reviewed the extracted details. Verification of the bank account starts again."""
    with db.transaction() as con:
        editable_invoice(con, sid, invoice_id, confirmed=False)
        con.execute("UPDATE invoices SET details = ? WHERE id = ?", (body.model_dump_json(), invoice_id))
        con.execute("DELETE FROM documents WHERE invoice_id = ? AND item = 'beneficiary'", (invoice_id,))
        return journey(con, sid)


# ---------- Forex, documents and plan ----------

class ForexRequest(BaseModel):
    invoice_id: int
    already_sent_inr: Annotated[plan.D, Field(ge=0, le=1_000_000_000)] = plan.D(0)
    funding: Literal["own", "loan"] = "own"
    provider: str = Field(default="", max_length=100)


@app.post("/api/forex/compare")
def compare(sid: Student, body: ForexRequest):
    with db.transaction() as con:
        row = editable_invoice(con, sid, body.invoice_id)
        settings = Settings.model_validate_json(row["settings"]).model_copy(update=body.model_dump(exclude={"invoice_id"}))
        con.execute("UPDATE invoices SET settings = ? WHERE id = ?", (settings.model_dump_json(), body.invoice_id))
        out = journey(con, sid)
        if body.provider and not out["plan"]["chosen"]:
            raise HTTPException(422, "Choose one of the listed providers.")
        con.execute("INSERT OR REPLACE INTO quotes VALUES (?, ?, ?)",
                    (body.invoice_id, json.dumps(jsonable_encoder(out["plan"]["quotes"])),
                     datetime.now(timezone.utc).isoformat()))
        return out


class DocumentsRequest(BaseModel):
    invoice_id: int
    payer: Literal["student", "family"] = "family"
    ready: list[Annotated[str, Field(max_length=30)]] = Field(default=[], max_length=20)


@app.post("/api/documents/check")
def check_documents(sid: Student, body: DocumentsRequest):
    with db.transaction() as con:
        row = editable_invoice(con, sid, body.invoice_id)
        settings = Settings.model_validate_json(row["settings"]).model_copy(update={"payer": body.payer})
        con.execute("UPDATE invoices SET settings = ? WHERE id = ?", (settings.model_dump_json(), body.invoice_id))
        con.execute("DELETE FROM documents WHERE invoice_id = ?", (body.invoice_id,))
        con.executemany("INSERT INTO documents VALUES (?, ?)", [(body.invoice_id, i) for i in set(body.ready)])
        return journey(con, sid)


@app.post("/api/documents/upload")
def upload_document(sid: Student, invoice_id: int = Form(), file: UploadFile = File()):
    """Read one made-up document and attach the result to the checklist item it belongs to."""
    with db.transaction() as con:
        editable_invoice(con, sid, invoice_id)
    data = file.file.read(MAX_UPLOAD + 1)
    if len(data) > MAX_UPLOAD:
        raise HTTPException(413, "The file is larger than 8 MB.")
    try:
        item, facts = documents.read(data)  # slow, so no database lock is held here
    except documents.DocumentError as e:
        raise HTTPException(422, str(e)) from e
    with db.transaction() as con:
        row = editable_invoice(con, sid, invoice_id)
        if item == "invoice":
            raise HTTPException(422, "This is an invoice. Add it in the Invoice step.")
        if item not in {d["id"] for d in load_plan(con, sid, row)[1]["checklist"]}:
            raise HTTPException(422, f"This is a document your list does not need: {documents.TYPES[item]}.")
        con.execute("INSERT OR REPLACE INTO uploads VALUES (?, ?, ?)", (invoice_id, item, json.dumps(facts)))
        con.execute("DELETE FROM documents WHERE invoice_id = ? AND item = ?", (invoice_id, item))
        return journey(con, sid)


@app.delete("/api/documents/{invoice_id}/{item}")
def remove_document(sid: Student, invoice_id: int, item: str):
    with db.transaction() as con:
        editable_invoice(con, sid, invoice_id)
        con.execute("DELETE FROM uploads WHERE invoice_id = ? AND item = ?", (invoice_id, item))
        return journey(con, sid)


class PlanRequest(BaseModel):
    invoice_id: int
    language: Language = "English"


@app.post("/api/payment-plan/generate")
def generate_plan(sid: Student, body: PlanRequest):
    with db.transaction() as con:
        current = load_plan(con, sid, get_invoice(con, sid, body.invoice_id))[1]
    summary = {**assistant.summarise(current, body.language), "language": body.language}
    with db.transaction() as con:
        # Skip saving if the plan changed while the AI was writing.
        if load_plan(con, sid, get_invoice(con, sid, body.invoice_id))[1] == current:
            con.execute("UPDATE invoices SET summary = ? WHERE id = ?", (json.dumps(summary), body.invoice_id))
        return journey(con, sid)


@app.get("/api/payment-plan/{invoice_id}/report")
def plan_report(sid: Student, invoice_id: int):
    with db.transaction() as con:
        details, current = load_plan(con, sid, get_invoice(con, sid, invoice_id))
    return Response(report.build(details, current), media_type="application/pdf")


@app.get("/api/payment-plan/{invoice_id}/calendar")
def plan_calendar(sid: Student, invoice_id: int):
    with db.transaction() as con:
        current = load_plan(con, sid, get_invoice(con, sid, invoice_id))[1]
    if not current["timeline"]:
        raise HTTPException(422, "Add a due date that has not passed.")
    return Response(plan.calendar(current, datetime.now(timezone.utc)), media_type="text/calendar")


# ---------- Simulated payments ----------

class SimulateRequest(BaseModel):
    invoice_id: int


@app.post("/api/payments/simulate")
def simulate(sid: Student, body: SimulateRequest, response: Response,
             idempotency_key: Annotated[str, Header(min_length=8, max_length=100)]):
    with db.transaction() as con:
        row = get_invoice(con, sid, body.invoice_id)
        details, current = load_plan(con, sid, row)
        provider = json.loads(row["settings"])["provider"]
        _, created = payments.create(con, sid, body.invoice_id, idempotency_key, details, current, provider)
        response.status_code = 201 if created else 200
        return {"created": created, "journey": journey(con, sid)}


@app.get("/api/payments/{payment_id}")
def read_payment(sid: Student, payment_id: int):
    with db.transaction() as con:
        return payments.view(con, payments.get(con, sid, payment_id))


class AdvanceRequest(BaseModel):
    to: Literal["ready_for_review", "submitted", "approved", "changes_requested", "rejected", "processing", "completed", "cancelled"]
    note: str = Field(default="", max_length=200)


@app.post("/api/payments/{payment_id}/advance")
def advance(sid: Student, payment_id: int, body: AdvanceRequest):
    with db.transaction() as con:
        row = payments.get(con, sid, payment_id)
        if body.to == "submitted" and row["status"] == "ready_for_review":
            current = load_plan(con, sid, get_invoice(con, sid, row["invoice_id"]))[1]
            if current["status"] != "ready":
                raise HTTPException(409, "This payment is no longer ready. First: " + current["next_steps"][0])
        payments.advance(con, row, body.to, body.note)
        return journey(con, sid)


# ---------- Assistant ----------

class Turn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(max_length=6000)


class Question(BaseModel):
    question: str = Field(min_length=1, max_length=1000)
    history: list[Turn] = Field(default=[], max_length=10)
    language: Language = "English"


@app.post("/api/ask")
def ask(sid: Student, body: Question):
    with db.transaction() as con:
        out = journey(con, sid)
    settings = out["invoice"]["settings"] if out["invoice"] else None
    return assistant.ask(body.question, [t.model_dump() for t in body.history], out["plan"], body.language, settings)


app.mount("/samples", StaticFiles(directory=ROOT / "samples"), name="samples")
if (ROOT / "frontend/dist").is_dir():
    app.mount("/", StaticFiles(directory=ROOT / "frontend/dist", html=True), name="frontend")
