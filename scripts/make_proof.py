"""Measure what the Proof page shows and save it to samples/proof.json.
Reads the fictional sample invoices with the AI set in .env, then runs the automated tests."""
import json
import re
import subprocess
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import measure_accuracy  # noqa: E402

accuracy = measure_accuracy.run()
tests = subprocess.run([sys.executable, "-m", "unittest"], cwd=ROOT, capture_output=True, text=True)
ran = re.search(r"Ran (\d+) tests", tests.stderr)
proof = {"date": date.today().isoformat(), "accuracy": accuracy,
         "tests": {"ran": int(ran[1]) if ran else 0, "passed": tests.returncode == 0}}
(ROOT / "samples/proof.json").write_text(json.dumps(proof, indent=1), encoding="utf-8")
print(f"Accuracy {accuracy['right']}/{accuracy['total']}. Tests: {proof['tests']}")
