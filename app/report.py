"""Payment preparation report as a PDF. Contains only details the student confirmed and computed figures."""
import io
from html import escape

import pymupdf

from .assistant import inr
from .plan import InvoiceDetails, today

STATUS = {"fix": "Not ready: problems to fix", "pending": "Not ready: steps still pending",
          "ready": "Ready to take to your bank"}
CSS = """body{font-family:sans-serif;font-size:10.5px;line-height:1.4} h1{font-size:20px;margin-bottom:2px}
h2{font-size:13px;margin:14px 0 4px} p{margin:2px 0} td{padding:2px 10px 2px 0} .note{font-size:9px;color:#555}"""


def _table(rows) -> str:
    cells = "".join(f"<tr><td>{escape(str(a))}</td><td>{escape(str(b))}</td></tr>" for a, b in rows if b)
    return f"<table>{cells}</table>"


def build(q: InvoiceDetails, plan: dict) -> bytes:
    quote = plan["chosen"]
    cost = _table([
        ("Provider (made-up demo quote)", quote["provider"]), ("Rate", f"Rs {quote['rate']} for 1 {q.currency}"),
        ("Converted amount", inr(quote["converted"])), ("Provider's fee", inr(quote["fee"])), ("GST", inr(quote["gst"])),
        ("Total cost", inr(quote["cost"])), ("TCS, claimable in the payer's tax return", inr(quote["tcs"])),
        ("Money needed on the day", inr(quote["cash_needed"])),
    ]) if quote else "<p>No provider chosen yet.</p>"
    details = _table([
        ("University", q.university_name), ("Student", q.student_name), ("Invoice number", q.invoice_number),
        ("Amount", f"{q.currency} {q.amount:,.2f}"), ("Due date", f"{q.due_date:%d %B %Y}" if q.due_date else ""),
        ("Receiving account name", q.beneficiary_name), ("SWIFT/BIC", q.swift_bic), ("IBAN", q.iban),
        ("Account number", q.account_number), ("Sort, routing or BSB code", q.routing_code),
        ("Payment reference", q.payment_reference)])
    html = f"""<h1>Payment preparation report</h1><p>{today():%d %B %Y}. <b>{STATUS[plan['status']]}</b></p>
<h2>Next steps</h2>{''.join(f'<p>{n}. {escape(s)}</p>' for n, s in enumerate(plan['next_steps'], 1))}
<h2>Invoice details confirmed by the student</h2>{details}
<h2>Estimated cost</h2>{cost}
<h2>Checklist</h2>{_table([(c['name'], 'Done' if c['ready'] else 'Pending') for c in plan['checklist']])}
<h2>Dates</h2>{_table([(f"{s['date']:%d %B %Y}", s['name']) for s in plan['timeline']]) or '<p>No due date.</p>'}
<p class="note">Prepared by EduForex AI, a hackathon prototype. This is not a quote, a payment or a compliance approval.
Your bank makes the final checks and decision.</p>"""
    out = io.BytesIO()
    writer = pymupdf.DocumentWriter(out)
    page = pymupdf.paper_rect("a4")
    story, more = pymupdf.Story(html, user_css=CSS), 1
    while more:
        device = writer.begin_page(page)
        more, _ = story.place(page + (48, 44, -48, -44))
        story.draw(device)
        writer.end_page()
    writer.close()
    return out.getvalue()
