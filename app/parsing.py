"""Turn text printed on an invoice into typed values. No AI here, so results are repeatable."""
import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

CURRENCIES = ("USD", "GBP", "EUR", "CAD", "AUD", "NZD", "SGD", "CHF", "SEK", "JPY")
SWIFT_RE = re.compile(r"^[A-Z]{6}[A-Z0-9]{2}([A-Z0-9]{3})?$")


def parse_amount(raw: str | None) -> tuple[Decimal | None, str | None]:
    """Return (amount, warning). Handles 12,500.00 / 12.500,00 / 12 500 styles."""
    if not raw:
        return None, None
    found = re.search(r"\d[\d.,'\s  ]*", raw)
    if not found:
        return None, "No number found in the amount."
    s = re.sub(r"['\s  ]", "", found.group()).rstrip(".,")
    warning = None
    if "," in s and "." in s:
        decimal_mark = max(",", ".", key=s.rfind)
        s = s.replace("." if decimal_mark == "," else ",", "").replace(decimal_mark, ".")
    elif "," in s or "." in s:
        mark = "," if "," in s else "."
        head, _, tail = s.rpartition(mark)
        if s.count(mark) > 1 or (mark == "," and len(tail) == 3):
            s = s.replace(mark, "")
        elif len(tail) == 3:  # 12.500 is 12500 in Germany and 12.5 elsewhere
            s = s.replace(mark, "")
            warning = f"'{raw.strip()}' could be read two ways. Check the amount."
        else:
            s = f"{head}.{tail}"
    try:
        value = Decimal(s)
    except InvalidOperation:
        return None, "The amount could not be read."
    return (value, warning) if value > 0 else (None, "The amount must be more than zero.")


def parse_currency(*texts: str | None) -> str | None:
    for text in texts:
        if not text:
            continue
        upper = text.upper()
        for code in CURRENCIES:
            if re.search(rf"(?<![A-Z]){code}(?![A-Z])", upper):
                return code
        for symbol, code in (("CA$", "CAD"), ("C$", "CAD"), ("AU$", "AUD"), ("A$", "AUD"),
                             ("NZ$", "NZD"), ("S$", "SGD"), ("US$", "USD"), ("£", "GBP"), ("€", "EUR")):
            if symbol in upper:
                return code
    return None  # a bare "$" is used by five of these currencies, so never guess


def parse_date(raw: str | None) -> tuple[date | None, str | None]:
    if not raw:
        return None, None
    s = re.sub(r"(?<=\d)(st|nd|rd|th)\b", "", raw.strip(), flags=re.I)
    s = re.sub(r"^(mon|tues?|wed(nes)?|thu(rs)?|fri|sat(ur)?|sun)(day)?,?\s+", "", s, flags=re.I)
    s = re.sub(r"\s+", " ", s.replace(",", " ")).strip()
    for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%d %B %Y", "%d %b %Y", "%B %d %Y", "%b %d %Y", "%d-%b-%Y"):
        try:
            return datetime.strptime(s, fmt).date(), None
        except ValueError:
            pass
    m = re.fullmatch(r"(\d{1,2})([/.-])(\d{1,2})\2(\d{4})", s)
    if m:
        a, b, year = int(m[1]), int(m[3]), int(m[4])
        if a <= 12 and b <= 12 and a != b and m[2] != ".":
            return None, f"'{raw.strip()}' could be day/month or month/day. Pick the right date."
        day, month = (b, a) if b > 12 else (a, b)
        try:
            return date(year, month, day), None
        except ValueError:
            pass
    return None, f"'{raw.strip()}' could not be read as a date."


def compact(value: str | None) -> str:
    return re.sub(r"[^A-Z0-9]", "", (value or "").upper())


def iban_ok(value: str) -> bool:
    s = compact(value)
    if not re.fullmatch(r"[A-Z]{2}\d{2}[A-Z0-9]{11,30}", s):
        return False
    return int("".join(str(int(c, 36)) for c in s[4:] + s[:4])) % 97 == 1


def swift_ok(value: str) -> bool:
    return bool(SWIFT_RE.match(compact(value)))
