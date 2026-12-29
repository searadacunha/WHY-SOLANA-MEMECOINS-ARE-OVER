"""What this branch promises about the rest of the repository and about publication."""
import json
import re
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
BASE = "6565245e3f5d48b0e6a987ebe6f2aa5954fb00be"
KEY_SHAPE = re.compile(rb"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}")


def _git(*args):
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=True).stdout


def _tracked():
    return [ROOT / p for p in _git("ls-files", "forensics_v2").split("\n") if p]


def test_publication_snapshot_matches_accepted_main():
    """The imported engine must not alter the accepted root README or policy anchor."""
    # Original root README restored at the owner's request, 30 Nov 2026.
    assert _git("rev-parse", "HEAD:README.md").strip() == "9c825117966e5e29961ab4485779ee6507f448b9"
    policy = json.loads((ROOT / "forensics_v2" / "publication_policy.json").read_text())
    # 30 Nov 2026 restoration authorization. Every README at this anchor stays frozen.
    assert policy["branches"]["main"]["baseline"] == "33ab436edf1fd8fc4e17f2d89c6a6699acb42419"


def test_no_api_key_shape_in_tracked_files():
    for p in _tracked():
        if p.is_file():
            assert not KEY_SHAPE.findall(p.read_bytes()), p


def test_private_outputs_are_ignored():
    for rel in ("forensics_v2/private_trades/TRADES_2024_2025.csv", "forensics_v2/private_trades/WALLET_ATTRIBUTION.json"):
        assert subprocess.run(["git", "check-ignore", "-q", rel], cwd=ROOT).returncode == 0
    assert not [p for p in _tracked() if "private_trades" in str(p)]


def test_no_private_trade_figure_in_tracked_files():
    """His totals are computed from the private files at run time, so this test publishes none of them."""
    trades = Path(__file__).resolve().parents[1] / "private_trades" / "TRADES_2024_2025.csv"
    if not trades.exists():
        pytest.skip("private trades not on this machine")
    import csv
    with open(trades) as f:
        rows = list(csv.DictReader(f))
    q4 = [r for r in rows if r["t_open_utc"] < "2025-01-01"]
    closed = [r for r in q4 if r["closed"] == "True"]
    lamports = sum(int(r["realised_lamports"]) for r in closed)
    figures = {"%.2f" % (lamports / 1e9), "%.3f" % (lamports / 1e9), str(lamports), "{:,}".format(len(q4)),
               "{:,}".format(len(closed))}
    core = trades.parent / "derived" / "report_core.json"
    if core.exists():  # the totals after tips, and the capital side
        flows = json.loads(core.read_text())["capital"]["oct_dec"]["flows"]
        net = sum(flows[k] for k in ("buy", "sell", "token_other", "failed", "tip"))
        figures |= {"%.2f" % (net / 1e9), "%.2f" % (flows["tip"] / -1e9)}
        figures |= {"%.2f" % (flows["from_hot"] / 1e9), "%.2f" % (flows["to_deposit"] / -1e9)}
    for p in _tracked():
        if not p.is_file() or p.suffix == ".json" or "docs/baseline" in str(p) or "AUDIT" in p.name:
            continue  # raw on-chain numbers in data files can repeat a figure by chance
        text = p.read_text(errors="ignore")
        found = [x for x in figures if x in text]
        assert not found, "%s carries a private total: %s" % (p, len(found))


def test_no_private_wallet_in_tracked_files():
    """Runs only where the private ledger exists: the author's wallets must never reach the public branch."""
    ledger = Path.home() / "Documents/Crypto/WSMO-historical-edge-2024/historical_edge_2024/derived/q1_ledger.json"
    if not ledger.exists():
        pytest.skip("private ledger not on this machine")
    import json
    private = {w for w in json.loads(ledger.read_text())["candidates"]}
    extra = Path(__file__).resolve().parents[1] / "private_trades" / "WALLET_ATTRIBUTION.json"
    if extra.exists():
        private |= {r["wallet"] for r in json.loads(extra.read_text())["wallets"] if r["class"] != "THIRD_PARTY_INFRASTRUCTURE"}
    private -= {"6tmiM84AxMzmXzRByq7m1dgNkHtn9wp671e1GMe2ZmWU"}
    for p in _tracked():
        if p.is_file():
            text = p.read_text(errors="ignore")
            leaked = [w for w in private if w in text]
            assert not leaked, "%s names %d private wallets" % (p, len(leaked))


def test_no_private_wallet_prefix_in_this_package():
    """A shortened address identifies a wallet too. Levels come from the private list, so this test publishes none of them."""
    wallets = Path(__file__).resolve().parents[1] / "private_trades" / "WALLETS_V2.csv"
    if not wallets.exists():
        pytest.skip("private wallet list not on this machine")
    import csv

    with open(wallets) as f:
        private = {r["wallet"][:8] for r in csv.DictReader(f) if r["level"] in ("CERTAIN", "PROBABLE", "NOT_ESTABLISHED")}
    for p in _tracked():
        if p.is_file() and "forensics_v2" in p.parts:
            text = p.read_text(errors="ignore")
            leaked = [w for w in private if w in text]
            assert not leaked, "%s names %d private wallet prefixes" % (p, len(leaked))
