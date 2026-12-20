"""The assistant's way to reach EduForex's tools: through the MCP protocol, not by calling functions directly.

Which tool to call is decided by fixed rules on the question, and the arguments come from the student's plan.
The AI model never chooses a tool, its arguments, or a figure. Every question uses a tool: money and document
questions use the plan tools, and anything else uses rules_and_facts."""
import asyncio
import json
import re

from mcp import Client

from .mcp_server import mcp as server

ROUTES = (
    ("compare_forex_quotes", ("cheap", "cost", "quote", "rate", "margin", "provider", "cash", "tcs", "gst", "fee", "much", "lrs", "limit")),
    ("document_checklist", ("document", "paper", "checklist", "pan", "form a2", "passport", "need to bring", "need to submit")),
)


def pick(question: str, has_plan: bool = True) -> str:
    q = question.lower()
    wanted = next((name for name, words in ROUTES if any(re.search(rf"\b{re.escape(w)}", q) for w in words)), None)
    return wanted if wanted and has_plan else "rules_and_facts"


def arguments(name: str, question: str, plan: dict | None, settings: dict) -> dict:
    if name == "compare_forex_quotes":
        return {"amount": str(plan["amount"]), "currency": plan["currency"],
                "already_sent_inr": str(settings.get("already_sent_inr", 0)), "loan_funded": plan["funding"] == "loan"}
    if name == "rules_and_facts":
        return {"question": question}
    return {"payer": settings.get("payer", "family"), "funding": plan["funding"]}


async def _call(name: str, args: dict) -> str:
    async with Client(server) as client:
        result = await client.call_tool(name, args)
        if result.is_error:
            raise RuntimeError(result.content[0].text)
        return result.content[0].text


def use(question: str, plan: dict | None, settings: dict | None) -> dict:
    """{'tool', 'args', 'result'}, or {'tool', 'args', 'error'} if the tool failed."""
    name = pick(question, bool(plan))
    args = arguments(name, question, plan, settings or {})
    try:
        return {"tool": name, "args": args, "result": json.loads(asyncio.run(_call(name, args)))}
    except Exception as e:  # reported to the student, never hidden
        return {"tool": name, "args": args, "error": str(e) or type(e).__name__}


def describe(call: dict) -> str:
    """The tool's answer as text for the AI to explain."""
    r = call["result"]
    if call["tool"] == "rules_and_facts":
        return r["facts"]
    if call["tool"] == "document_checklist":
        return "Documents for this student: " + "; ".join(f"{d['name']} ({d['source']})" for d in r["documents"])
    return "\n".join(f"{q['provider']}: rate {q['rate']}, total cost Rs {q['cost']}, TCS Rs {q['tcs']}, cash needed Rs {q['cash_needed']}"
                     for q in r["quotes"]) + f"\nCheapest: {r['cheapest']}. {r['notice']}"
