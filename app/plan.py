"""Payment readiness: invoice problems, checklist, dates and next steps. Rules only, no AI."""
from datetime import date, datetime, timedelta
from decimal import Decimal as D
from typing import Literal
from zoneinfo import ZoneInfo

from pydantic import BaseModel, Field

from . import calc, documents, rates
from .parsing import compact, iban_ok, swift_ok

IST = ZoneInfo("Asia/Kolkata")
Currency = Literal["USD", "GBP", "EUR", "CAD", "AUD", "NZD", "SGD", "CHF", "SEK", "JPY"]
Country = Literal["US", "GB", "CA", "AU", "NZ", "IE", "DE", "FR", "NL", "IT", "ES", "SG", "CH", "SE", "JP"]
Amount = Field(gt=0, le=100_000_000, max_digits=12, decimal_places=2)
Short = Field(default="", max_length=300)


class Profile(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    city: str = Field(default="", max_length=120)
    destination: Country
    university: str = Field(min_length=1, max_length=200)
    course: str = Field(default="", max_length=200)
    expected_fee: D | None = Field(default=None, gt=0, le=100_000_000, max_digits=12, decimal_places=2)
    fee_currency: Currency
    expected_date: date | None = None


class InvoiceDetails(BaseModel):
    amount: D = Amount
    currency: Currency
    due_date: date | None = None
    invoice_number: str = Short
    university_name: str = Short
    student_name: str = Short
    beneficiary_name: str = Short
    swift_bic: str = Short
    iban: str = Short
    account_number: str = Short
    routing_code: str = Short
    payment_reference: str = Short


class Settings(BaseModel):
    already_sent_inr: D = Field(default=D(0), ge=0, le=1_000_000_000)
    funding: Literal["own", "loan"] = "own"
    payer: Literal["student", "family"] = "family"
    provider: str = Field(default="", max_length=100)


def today() -> date:
    return datetime.now(IST).date()


def working_days_before(day: date, n: int) -> date:
    while n:
        day -= timedelta(days=1)
        if day.weekday() < 5:
            n -= 1
    return day


def _words(text: str) -> set[str]:
    return set("".join(c if c.isalnum() else " " for c in text.lower()).split())


def _same_name(a: str, b: str) -> bool:
    a, b = _words(a), _words(b)
    return not a or not b or a <= b or b <= a


def find_issues(p: Profile, q: InvoiceDetails, now: date) -> list[dict]:
    """'fix' blocks the payment; 'check' is a warning. Texts never repeat names or account details."""
    issues = []

    def add(level, text):
        issues.append({"level": level, "text": text})

    if not q.beneficiary_name.strip():
        add("fix", "The receiving account name is missing. Ask the university for it.")
    if not q.swift_bic.strip():
        add("fix", "The SWIFT/BIC code is missing. Banks need it to send money abroad.")
    elif not swift_ok(q.swift_bic):
        add("fix", "The SWIFT/BIC code has the wrong format. It should be 8 or 11 characters.")
    elif compact(q.swift_bic)[4:6] != p.destination:
        add("check", f"The receiving bank is in {compact(q.swift_bic)[4:6]}, but you are going to {p.destination}. "
                     "This can be a sign of a fake invoice, so confirm it with the university.")
    if not q.iban.strip() and not q.account_number.strip():
        add("fix", "There is no IBAN or account number.")
    if q.iban.strip() and not iban_ok(q.iban):
        add("fix", "The IBAN fails its built-in check, so at least one character is wrong. "
                   "Do not pay until it is corrected.")
    elif q.iban.strip() and swift_ok(q.swift_bic) and compact(q.iban)[:2] != compact(q.swift_bic)[4:6]:
        add("check", "The IBAN and the SWIFT code are from different countries. Confirm both with the university.")
    if not _same_name(p.name, q.student_name):
        add("check", "The student name on the invoice is different from your profile.")
    if not _same_name(p.university, q.university_name):
        add("check", "The university on the invoice is different from your profile.")
    if q.currency != p.fee_currency:
        add("check", f"The invoice is in {q.currency}, but you expected {p.fee_currency}.")
    elif p.expected_fee and abs(q.amount - p.expected_fee) > p.expected_fee / 10:
        add("check", "The amount is more than 10% away from the fee you expected.")
    if not q.payment_reference.strip():
        add("check", "There is no payment reference. Without one, the university may not match "
                     "the payment to the student.")
    if not q.due_date:
        add("check", "There is no due date, so the dates cannot be planned.")
    elif q.due_date < now:
        add("fix", "The due date has passed. Ask the university about late fees and a new deadline.")
    return issues


def checklist(p: Profile, s: Settings, ticked: list[str], uploads: dict, now: date) -> list[dict]:
    """PAN and Form A2 come from RBI's FAQ. Other documents are commonly requested by banks.
    An item is ready when its upload passed, or when it was ticked and its upload has no 'fix' problem."""
    rows = [
        ("beneficiary", "Receiving bank details verified",
         "Compare them with the university's official website or call the fee office. Do not rely on an email.", "Safety"),
        ("pan", "PAN card of the person paying", "Mandatory for every LRS payment.", "RBI"),
        ("a2", "Form A2 with the purpose of payment", "Your bank supplies it. The payer signs it.", "RBI"),
        ("invoice", "University fee invoice", "Shows the amount and the receiving account.", "Bank"),
        ("offer", "Offer or admission letter", "Shows the payment is for education abroad.", "Bank"),
        ("passport", "Student's passport", "The name should match the invoice.", "Bank"),
    ]
    if s.funding == "loan":
        rows.append(("loan", "Education loan sanction letter", "Needed for the bank to apply nil TCS.", "Bank"))
    else:
        rows.append(("funds", "Bank statement of the payer", "Shows where the money comes from.", "Bank"))
    if s.payer == "family":
        rows.append(("relation", "Proof of relationship to the student", "Often asked for when family pays.", "Bank"))
    uploads, out = {i: uploads[i] for i, *_ in rows if i in uploads}, []
    for i, name, why, source in rows:
        check = documents.review(i, uploads, p, s.payer, now) if i in uploads else None
        result = check["status"] if check else None
        out.append({"id": i, "name": name, "why": why, "source": source, "ticked": i in ticked, "check": check,
                    "ready": result == "passed" or (i in ticked and result != "fix")})
    return out


def timeline(due: date | None, now: date) -> list[dict]:
    if not due or due < now:
        return []
    steps = (("Have every document ready", 10), ("Choose a provider and confirm the live rate", 7),
             ("Send the payment", 5), ("Check the university has received it", 1))
    rows = []
    for name, days in steps:
        planned = working_days_before(due, days)
        rows.append({"name": name, "date": max(planned, now), "late": planned < now})
    return rows + [{"name": "University deadline", "date": due, "late": False}]


def next_steps(issues: list, items: list, provider: str) -> list[str]:
    steps = [i["text"] for i in issues]
    for d in items:
        if d["check"] and not d["ready"]:
            steps += [f"{d['name']}: {pt['text']}" for pt in d["check"]["points"] if pt["level"] != "ok"]
    pending = {d["id"]: d["name"] for d in items if not d["ready"] and not d["check"]}
    if pending.pop("beneficiary", None):
        steps.append("Verify the receiving bank details with the university.")
    if not provider:
        steps.append("Compare the quotes and choose a provider.")
    if pending:
        steps.append("Collect: " + ", ".join(n[0].lower() + n[1:] if not n[:3].isupper() else n
                                             for n in pending.values()) + ".")
    return steps or ["Take this plan and your documents to your bank or forex partner."]


def build(p: Profile, q: InvoiceDetails, s: Settings, ready: list[str], now: date | None = None,
          uploads: dict | None = None) -> dict:
    now = now or today()
    fx = rates.get_rates()
    mid, usd = fx["inr"][q.currency], fx["inr"]["USD"]
    issues, items = find_issues(p, q, now), checklist(p, s, ready, uploads or {}, now)
    lrs = calc.lrs_usage(q.amount, mid, usd, s.already_sent_inr)
    if lrs["over_limit"]:
        issues.append({"level": "fix", "text": "This goes over the US$250,000 yearly LRS limit for one person. "
                                               "Speak to your bank first."})
    quotes = calc.all_quotes(q.amount, mid, s.already_sent_inr, s.funding == "loan")
    missing = [d["name"] for d in items if not d["ready"]]
    if any(i["level"] == "fix" for i in issues):
        status = "fix"
    elif missing or not s.provider:
        status = "pending"
    else:
        status = "ready"
    return {
        "amount": q.amount, "currency": q.currency, "due_date": q.due_date, "funding": s.funding,
        "mid_rate": mid, "rate_date": fx["date"], "rate_live": fx["live"], "quotes": quotes,
        "chosen": next((r for r in quotes if r["provider"] == s.provider), None),
        "lrs": lrs, "issues": issues, "checklist": items, "missing": missing,
        "next_steps": next_steps(issues, items, s.provider), "timeline": timeline(q.due_date, now), "status": status,
    }


def calendar(plan: dict, stamp: datetime) -> str:
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//BytePair//EduForex AI//EN"]
    for n, step in enumerate(plan["timeline"]):
        lines += ["BEGIN:VEVENT", f"UID:{stamp:%Y%m%d%H%M%S%f}-{n}@eduforex", f"DTSTAMP:{stamp:%Y%m%dT%H%M%SZ}",
                  f"DTSTART;VALUE=DATE:{step['date']:%Y%m%d}", f"SUMMARY:Fee payment: {step['name']}",
                  "BEGIN:VALARM", "ACTION:DISPLAY", "DESCRIPTION:Fee payment reminder", "TRIGGER:-PT15H",
                  "END:VALARM", "END:VEVENT"]
    return "\r\n".join([*lines, "END:VCALENDAR", ""])
