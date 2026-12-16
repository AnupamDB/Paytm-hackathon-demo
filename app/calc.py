"""All money maths, using Decimal. The AI never produces a figure shown as a cost."""
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal as D

GST_RATE = D("0.18")
TCS_RATE = D("0.02")             # education under LRS, from 1 April 2026
TCS_THRESHOLD = D("1000000")     # per remitter, per financial year
LRS_LIMIT_USD = D("250000")      # per resident individual, per financial year


@dataclass(frozen=True)
class Provider:
    name: str
    margin: D        # added to the mid-market rate
    fee: D           # flat fee in INR, before GST
    speed: str


# Made-up providers for the demo. Replace with partner API quotes.
DEMO_PROVIDERS = (
    Provider("Demo Bank A", D("0.0200"), D("500"), "2-4 working days"),
    Provider("Demo Bank B", D("0.0110"), D("1500"), "2-4 working days"),
    Provider("Demo Forex Partner C", D("0.0065"), D("750"), "1-3 working days"),
)


def money(x: D) -> D:
    return x.quantize(D("0.01"), ROUND_HALF_UP)


def conversion_gst(inr: D) -> D:
    """GST on currency conversion using the slab method, CGST Rule 32(2)(b)."""
    if inr <= 100000:
        taxable = max(D(250), inr * D("0.01"))
    elif inr <= 1000000:
        taxable = D(1000) + (inr - 100000) * D("0.005")
    else:
        taxable = min(D(60000), D(5500) + (inr - 1000000) * D("0.001"))
    return money(taxable * GST_RATE)


def education_tcs(inr: D, already_sent_inr: D, loan: bool) -> D:
    """2% of only the part that goes above Rs 10 lakh this year. Nil if loan funded."""
    if loan:
        return D("0.00")
    above = max(D(0), already_sent_inr + inr - TCS_THRESHOLD)
    above_before = max(D(0), already_sent_inr - TCS_THRESHOLD)
    return money((above - above_before) * TCS_RATE)


def quote(amount: D, mid: D, p: Provider, already_sent_inr: D, loan: bool) -> dict:
    rate = (mid * (1 + p.margin)).quantize(D("0.0001"), ROUND_HALF_UP)
    at_mid = money(amount * mid)
    converted = money(amount * rate)
    fee_gst = money(p.fee * GST_RATE)
    fx_gst = conversion_gst(converted)
    tcs = education_tcs(converted, already_sent_inr, loan)
    cost = converted + p.fee + fee_gst + fx_gst
    return {
        "provider": p.name, "speed": p.speed, "rate": rate, "margin_percent": p.margin * 100,
        "at_mid_market": at_mid, "margin_cost": converted - at_mid, "converted": converted,
        "fee": money(p.fee), "gst": fee_gst + fx_gst, "cost": cost,
        "above_mid_market": cost - at_mid, "tcs": tcs, "cash_needed": cost + tcs,
    }


def all_quotes(amount: D, mid: D, already_sent_inr: D, loan: bool) -> list[dict]:
    rows = [quote(amount, mid, p, already_sent_inr, loan) for p in DEMO_PROVIDERS]
    return sorted(rows, key=lambda r: r["cost"])


def lrs_usage(amount: D, mid: D, usd_mid: D, already_sent_inr: D) -> dict:
    this_usd = money(amount * mid / usd_mid)
    before_usd = money(already_sent_inr / usd_mid)
    total = this_usd + before_usd
    return {"limit_usd": LRS_LIMIT_USD, "this_payment_usd": this_usd, "already_used_usd": before_usd,
            "total_usd": total, "over_limit": total > LRS_LIMIT_USD}
