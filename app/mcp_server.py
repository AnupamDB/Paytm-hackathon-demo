"""EduForex AI as an MCP server, so any MCP client can use the same checked code the web app uses.

Design rules, the same as the web app:
  * Read-only and stateless. No database, no student records, nothing is saved.
  * The AI model on the client side can ask questions, but every number comes from this code.
  * There is deliberately no tool to approve, reject or send a payment, or to declare compliance.
    That decision belongs to the authorised partner bank.

Run:  python -m app.mcp_server            (stdio, for desktop clients and the MCP Inspector)
      python -m app.mcp_server --http     (streamable HTTP on 127.0.0.1:8765/mcp)
"""
import json
import sys
from datetime import date
from decimal import Decimal as D
from pathlib import Path

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

from . import calc, documents, facts, plan, rates

SAMPLES = (Path(__file__).resolve().parent.parent / "samples").resolve()
SIMULATED = ("Simulated: the providers are made-up demo providers, not real quotes. "
             "Rates are mid-market (European Central Bank), not what a bank would offer.")
NOTICE = ("Information only. This server cannot approve a payment or declare compliance. "
          "An authorised dealer bank decides that.")

mcp = MCPServer("eduforex-ai", instructions=(
    "EduForex AI helps Indian students prepare to pay overseas university fees. Use these tools for every figure and "
    "every document check. Never calculate money yourself. Quotes are simulated and checks are not compliance advice."))


def plain(value):
    """Decimals and dates as text, so no figure is rounded through a float."""
    return json.loads(json.dumps(value, default=str))


@mcp.tool()
def compare_forex_quotes(amount: D, currency: plan.Currency = "USD", already_sent_inr: D = D(0),
                         loan_funded: bool = False) -> dict:
    """Compare the all-in INR cost of paying a university fee abroad through three simulated providers.

    Includes the margin over the mid-market rate, fees, GST, the TCS on education payments and the LRS limit check.
    amount is in the invoice currency. already_sent_inr is what the payer has already remitted this financial year.
    """
    if not D("0") < amount <= D("100000000") or not D(0) <= already_sent_inr <= D("1000000000"):
        raise ToolError("Amount must be above zero, and already_sent_inr must not be negative.")
    fx = rates.get_rates()
    mid, usd = fx["inr"][currency], fx["inr"]["USD"]
    quotes = calc.all_quotes(amount, mid, already_sent_inr, loan_funded)
    return plain({
        "notice": SIMULATED, "mid_market_rate_inr": mid, "rate_date": fx["date"],
        "rate_is_live": fx["live"], "cheapest": quotes[0]["provider"], "quotes": quotes,
        "lrs": calc.lrs_usage(amount, mid, usd, already_sent_inr),
    })


@mcp.tool()
def document_checklist(payer: str = "family", funding: str = "own") -> dict:
    """List the documents a student usually needs before paying, and why.

    payer is 'student' or 'family'. funding is 'own' or 'loan'. Only PAN and Form A2 are required by RBI's FAQ.
    The rest are commonly requested by banks, and the bank decides what it needs.
    """
    if payer not in ("student", "family") or funding not in ("own", "loan"):
        raise ToolError("payer must be 'student' or 'family'; funding must be 'own' or 'loan'.")
    nobody = plan.Profile(name="-", destination="US", university="-", fee_currency="USD")
    items = plan.checklist(nobody, plan.Settings(payer=payer, funding=funding), [], {}, date.today())
    return {"notice": NOTICE, "documents": [{k: i[k] for k in ("id", "name", "why", "source")} for i in items]}


@mcp.tool()
def list_sample_documents() -> list[str]:
    """Names of the made-up sample PDFs that check_sample_document can read."""
    return sorted(str(p.relative_to(SAMPLES)).replace("\\", "/") for p in SAMPLES.rglob("*.pdf"))


@mcp.tool()
def check_sample_document(name: str) -> dict:
    """Read one made-up sample PDF (see list_sample_documents) and say what it is and what is printed on it.

    Only PDFs containing the words 'MADE-UP DEMO DOCUMENT' are read, and only from the samples folder.
    A result means the details were read, not that a document is genuine.
    """
    path = (SAMPLES / name).resolve()
    if SAMPLES not in path.parents or path.suffix.lower() != ".pdf" or not path.is_file():
        raise ToolError("Unknown sample. Use a name from list_sample_documents.")
    try:
        item, facts = documents.read(path.read_bytes())
    except documents.DocumentError as e:
        raise ToolError(str(e)) from e
    return {"notice": NOTICE, "type": documents.TYPES[item], "item": item,
            "printed_details": {k: v for k, v in facts.items() if v}}


@mcp.tool()
def rules_and_facts(question: str) -> dict:
    """Plain-words rules on LRS, TCS, GST, forex margin, documents and invoice fraud, matched to the question.

    Returns general rules only, never a figure about a particular student. Not legal or tax advice.
    """
    topic, text = facts.lookup(question[:500])
    return {"notice": NOTICE, "topic": topic, "facts": text}


@mcp.resource("eduforex://guardrails")
def guardrails() -> str:
    """What this server will and will not do."""
    return ("AI reads. Code calculates and checks. The student confirms. The bank decides.\n"
            "This server never approves or sends a payment, never says a payment is compliant, and never stores files.\n"
            "Quotes are simulated. Real payments go only through an authorised dealer bank (AD Category-I).")


if __name__ == "__main__":
    mcp.run("streamable-http", host="127.0.0.1", port=8765) if "--http" in sys.argv else mcp.run()
