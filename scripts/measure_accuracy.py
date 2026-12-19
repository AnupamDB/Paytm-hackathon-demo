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


def run(verbose: bool = True) -> dict:
    files, right, total = [], 0, 0
    for name, expected in json.loads((ROOT / "samples/truth.json").read_text(encoding="utf-8")).items():
        total += len(expected)
        try:
            result = extract((ROOT / "samples" / name).read_bytes())
        except InvoiceError as e:
            files.append({"name": name, "right": 0, "total": len(expected), "engine": "failed"})
            if verbose:
                print(f"{name}: 0/{len(expected)}  {e}")
            continue
        got = {k: v["value"] for k, v in result["fields"].items()}
        wrong = [k for k, v in expected.items() if not same(k, got[k], v)]
        right += len(expected) - len(wrong)
        files.append({"name": name, "right": len(expected) - len(wrong), "total": len(expected), "engine": result["engine"]})
        if verbose:
            print(f"{name} [{result['engine']}]: {len(expected) - len(wrong)}/{len(expected)}")
            for k in wrong:
                print(f"    {k}: expected {expected[k]!r}, got {got[k]!r}")
    return {"right": right, "total": total, "files": files}


if __name__ == "__main__":
    out = run()
    print(f"\nOverall: {out['right']}/{out['total']} = {out['right'] / out['total']:.0%} (target 90%)")
