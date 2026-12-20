"""Rules of thumb the assistant and the MCP server both quote. Plain statements, no figures about a student."""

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


def lookup(question: str) -> tuple[str, str]:
    """(topic, text) for the first matching topic, else everything we know."""
    q = question.lower()
    for words, answer in TOPICS:
        if any(w in q for w in words):
            return words[0], answer
    return "general", FACTS
