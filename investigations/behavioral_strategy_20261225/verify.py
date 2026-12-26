"""Verify the frozen audit's outputs and selected headline counts."""
import hashlib
import json
import sys
from pathlib import Path
import pandas as pd

base = Path(__file__).resolve().parent
output = Path(sys.argv[1])
manifest = json.loads((base / "outputs.json").read_text())
for name, data in manifest.items():
    raw = (output / name).read_bytes()
    if len(raw) != data["bytes"] or hashlib.sha256(raw).hexdigest() != data["sha256"]:
        raise ValueError(f"{name}: digest or length differs")
signal = pd.read_csv(output / "signal.csv")
assert len(signal) == 1657 and signal.signal.sum() == 569
covered = signal[signal.covered & (signal["first"] > 0)]
assert len(covered) == 26 and (covered.lead > 0).sum() == 24
train = covered[covered.split == "train"]
val = covered[covered.split == "val"]
assert len(train) == 18 and (train.lead > 0).sum() == 16
assert len(val) == 8 and (val.lead > 0).sum() == 8
returns = signal[signal.signal & (signal.split == "val")].net2k1
assert returns.count() == 244 and abs(returns.mean() - (-0.031316249722215035)) < 1e-12
tests = pd.read_csv(output / "tests.csv")
x2 = tests[tests.x2.notna()]
assert len(tests) == 148 and len(x2) == 32
assert (x2["first"] < x2.x2 - 1).sum() == 31
assert (pd.read_csv(output / "priority.csv").ratio >= 1).sum() == 27
sales = pd.read_csv(output / "sales.csv")
assert len(sales) == 6049 and sales.sig.is_unique
assert len(pd.read_csv(output / "lots.csv")) == 1457
print(f"Verified {len(manifest)} output digests and headline counts.")
