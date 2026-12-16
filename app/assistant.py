"""Forex and readiness explanations in plain words. It may quote figures from the plan; any other figure gets flagged."""
import re
from decimal import Decimal as D

from . import llm

FACTS = """\
- LRS lets each resident individual send up to US$250,000 abroad per financial year (April to March). Studies abroad is covered. PAN is mandatory. (RBI FAQ)
- TCS on education payments is 2% of only the part above Rs 10 lakh per payer per financial year, from 1 April 2026. It is nil when the money comes from an education loan from a specified financial institution.
- TCS is not a fee. It is tax collected in advance, and the payer claims it as credit or refund in their income tax return.
- GST is 18% of a small taxable value set by slabs, not 18% of the amount sent. GST also applies to the bank's fee.
- Forex margin is the gap between the mid-market rate and the rate the provider gives. It is a real cost even when the fee is zero.
- Overseas correspondent banks can deduct charges on the way. Ask the provider for the "OUR" charge option so the university gets the full amount.
- Only PAN and Form A2 are required under RBI rules. Banks commonly ask for the other documents on the checklist, so never call those mandatory.
- Fraudsters send fake invoices with changed bank details. Confirm account details on the university's official portal before paying.
- EduForex AI plans payments only. It does not hold or send money. The provider quotes are made-up demo quotes."""

SYSTEM = """You help Indian students and parents understand an overseas education payment.
Use only the FACTS and PLAN below. If they do not answer the question, say so and suggest asking the bank or university.
Never calculate or estimate a figure. Quote figures exactly as they appear below; if a new figure is needed, tell the user to change the plan's inputs.
Never say a payment is approved, compliant or safe: only the bank decides. Do not advise ways to avoid tax or limits.
Answer in {language}, in plain words, in at most 120 words. Plain text only: no markdown, no tables.

FACTS
{facts}

PLAN
{plan}"""


def inr(x) -> str:
    whole, paise = f"{D(x):.2f}".split(".")
    head, tail = whole[:-3], whole[-3:]
    while head:
        tail, head = f"{head[-2:]},{tail}", head[:-2]
    return f"Rs {tail}" + (f".{paise}" if paise != "00" else "")


def describe(plan: dict | None) -> str:
    """The plan in words. Names and account details are left out, so they are not sent with questions."""
    if not plan:
        return "No plan yet. The user has not entered an invoice amount."
    status = {"fix": "NOT READY, there are problems to fix", "pending": "NOT READY, steps are pending",
              "ready": "preparation complete, the bank decides next"}[plan["status"]]
    rows = [f"Preparation status: {status}.", f"Invoice: {plan['currency']} {plan['amount']:,}. Funding: {plan['funding']}.",
            f"Mid-market rate: 1 {plan['currency']} = Rs {plan['mid_rate']} on {plan['rate_date']}."]
    for q in plan["quotes"]:
        rows.append(f"{q['provider']}: rate {q['rate']}, total cost {inr(q['cost'])} (converted {inr(q['converted'])}, "
                    f"of which margin {inr(q['margin_cost'])}; fee {inr(q['fee'])}; GST {inr(q['gst'])}). "
                    f"TCS {inr(q['tcs'])}. Cash needed on the day {inr(q['cash_needed'])}.")
    rows.append(f"Cheapest by total cost: {plan['quotes'][0]['provider']}.")
    rows.append(f"LRS use this year including this payment: US${plan['lrs']['total_usd']:,}.")
    rows.append("Problems: " + ("; ".join(i["text"] for i in plan["issues"]) or "none found"))
    rows.append(f"Chosen provider: {plan['chosen']['provider'] if plan['chosen'] else 'none yet'}.")
    rows.append("Checklist items pending: " + (", ".join(plan["missing"]) or "none"))
    rows.append("Next steps in order: " + " ".join(f"({n}) {s}" for n, s in enumerate(plan["next_steps"], 1)))
    rows += [f"{s['name']}: {s['date']}" + (" (already late)" if s["late"] else "") for s in plan["timeline"]]
    return "\n".join(rows)


def figures(text: str) -> set[int]:
    """Whole-number values of 1,000 or more, reading '10 lakh' as 1000000."""
    found = set()
    for number, unit in re.findall(r"(\d[\d,]*(?:\.\d+)?)\s*(lakh|crore|लाख|करोड़)?", text, re.I):
        scale = {"l": 100000, "ल": 100000, "c": 10000000, "क": 10000000}.get(unit[:1].lower(), 1)
        value = int(D(number.replace(",", "")) * scale)
        if value >= 1000:
            found.add(value)
    return found


TOPICS = (
    (("tcs", "tax collected", "refund"),
     "TCS on education payments is 2% of only the part above Rs 10 lakh that one payer sends in a financial year. "
     "It is nil for money from an education loan. It is not a fee: the payer claims it in their income tax return."),
    (("gst",), "GST is 18% of a small taxable value set by slabs, not 18% of the amount you send. "
               "It also applies to the provider's fee."),
    (("document", "paper", "form a2"),
     "RBI requires PAN and a purpose declaration in Form A2. Banks also commonly ask for the invoice, offer letter "
     "and passport. Your checklist has the full list."),
    (("fraud", "scam", "safe", "fake"),
     "Confirm the account details on the university's official portal before paying. Be suspicious if an email says "
     "the bank details have changed."),
    (("limit", "lrs", "250"), "Under LRS, each resident individual can send up to US$250,000 abroad per financial "
                              "year. PAN is mandatory."),
    (("margin", "mid-market", "hidden", "rate", "cheap", "quote", "cost"),
     "Forex margin is the gap between the mid-market rate and the rate you are given. It is a real cost even when "
     "the fee is zero, so compare total cost, not fees."),
)


def offline_answer(question: str, plan: dict | None) -> str:
    q = question.lower()
    if plan and "next" in q:
        return "Your next step: " + plan["next_steps"][0]
    for words, answer in TOPICS:
        if any(w in q for w in words):
            return answer
    return ("While the AI is unavailable I can only answer common questions on TCS, GST, forex margin, "
            "the LRS limit, documents and fraud.")


def unverified(answer: str, *sources: str) -> list[int]:
    return sorted(figures(answer) - figures("\n".join(sources)) - set(range(2020, 2036)))


def plain_summary(plan: dict) -> str:
    due = f" It is due on {plan['due_date']:%d %B %Y}." if plan["due_date"] else ""
    start = f"Your invoice is for {plan['currency']} {plan['amount']:,.2f}.{due} "
    if plan["status"] == "ready":
        return start + "Your preparation is complete. Your bank makes the final checks and decision."
    return start + f"Your preparation is not complete yet. Start with this: {plan['next_steps'][0]}"


def summarise(plan: dict, language: str) -> dict:
    """A short personal summary. If the AI adds its own figures, the rule-based text is used instead."""
    context = describe(plan)
    prompt = ("In 2 to 4 sentences, tell me where my payment preparation stands, "
              "what to do first, and by which date. Do not explain why a document is needed or call it mandatory.")
    try:
        text = llm.chat([{"role": "system", "content": SYSTEM.format(language=language, facts=FACTS, plan=context)},
                         {"role": "user", "content": prompt}])
        if not unverified(text, context, FACTS):
            return {"text": text, "ai": True}
    except llm.LLMError:
        pass
    return {"text": plain_summary(plan), "ai": False}


def ask(question: str, history: list[dict], plan: dict | None, language: str) -> dict:
    context = describe(plan)
    system = SYSTEM.format(language=language, facts=FACTS, plan=context)
    try:
        answer = llm.chat([{"role": "system", "content": system}, *history, {"role": "user", "content": question}])
    except llm.LLMError as e:
        return {"answer": offline_answer(question, plan), "notice": f"{e} This is a saved answer.", "unverified": []}
    return {"answer": answer, "notice": None, "unverified": unverified(answer, context, FACTS, question)}
