"""Score extraction against samples/truth.json. The pilot target is 90%.
For a meaningful score, add real invoices (with permission) and their true values to samples/."""
import json
import sys
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv  # noqa: E402

from app.extract import InvoiceError, extract  # noqa: E402

load_dotenv(ROOT / ".env")


def same(field, got, want):
    return Decimal(got or 0) == Decimal(want) if field == "amount_due" else got == want


right = total = 0
for name, expected in json.loads((ROOT / "samples/truth.json").read_text(encoding="utf-8")).items():
    total += len(expected)
    try:
        result = extract((ROOT / "samples" / name).read_bytes())
    except InvoiceError as e:
        print(f"{name}: 0/{len(expected)}  {e}")
        continue
    got = {k: v["value"] for k, v in result["fields"].items()}
    wrong = [k for k, v in expected.items() if not same(k, got[k], v)]
    right += len(expected) - len(wrong)
    print(f"{name} [{result['engine']}]: {len(expected) - len(wrong)}/{len(expected)}")
    for k in wrong:
        print(f"    {k}: expected {expected[k]!r}, got {got[k]!r}")
print(f"\nOverall: {right}/{total} = {right / total:.0%} (target 90%)")
