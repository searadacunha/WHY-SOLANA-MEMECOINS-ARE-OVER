"""Failure boundaries for the archive registry; no network or private input."""
import copy
from datetime import timedelta
import json
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "code"))
import group_registry as G
from forensics_v2.tests.test_decode import A, B, SYS, mk, sys_transfer


def transaction(failed=False):
    keys = [A, B, SYS]
    return mk(keys, [100000, 0, 1], [95000, 0, 1] if failed else [94300, 700, 1],
              [sys_transfer(keys, A, B, 700)], err={"InstructionError": [0, "x"]} if failed else None)


def test_case_is_not_normalized():
    assert G.address(G.BY4) == G.BY4
    assert G.address(G.BY4.replace("Y", "y", 1)) != G.BY4
    with pytest.raises((ValueError, KeyError)):
        G.address("BY4...")


def test_empty_partial_history_is_unknown():
    row = G.activity_row({"address": G.BY4, "group_id": "infrastructure", "available_at": "2026-12-16"},
                         [], [], "2026-12-16T13:55:23Z", 7)
    assert row["status"] == "ACTIVITY_UNKNOWN"
    assert row["current_balance"] is None and row["last_sale"] is None


def test_window_has_both_inclusive_endpoints_and_excludes_future():
    end = G.utc("2026-12-16T13:55:23Z")
    rows = [{"t": d.isoformat()} for d in [end - timedelta(days=7, seconds=1), end - timedelta(days=7),
                                         end, end + timedelta(seconds=1)]]
    assert G.window_rows(rows, "t", end.isoformat(), 7) == rows[1:3]


def test_future_discovery_never_backdates_an_edge():
    edge = {"available_at": "2026-12-16T14:00:00Z", "event_end_utc": "2026-06-16T00:00:00Z"}
    assert G.causal_edges([edge], "2026-12-16T13:55:23Z") == []
    assert G.causal_edges([edge], "2026-12-16T14:00:00Z") == [edge]
    assert G.causal_edges([{**edge, "event_end_utc": "2026-12-17T00:00:00Z"}], edge["available_at"]) == []


def test_duplicate_archives_keep_sources_but_conflicts_fail():
    tx = transaction()
    copy_with_index = {**tx, "transactionIndex": 4, "meta": {**tx["meta"], "rewards": None}}
    records = G.raw_transactions([("one", {"SIG": tx}), ("two", [copy_with_index])])
    assert len(records) == 1 and records["SIG"][1] == ["one", "two"]
    tampered = copy.deepcopy(tx)
    tampered["meta"]["postBalances"][0] += 1
    with pytest.raises(ValueError, match="conflicting"):
        G.raw_transactions([("one", [tx]), ("two", [tampered])])


@pytest.mark.parametrize("data", [{"WRONG": transaction()}, {"SIG": None},
                                  [{**transaction(), "blockTime": None}], [{**transaction(), "meta": None}], [], {}])
def test_malformed_records_are_not_silently_dropped(data):
    with pytest.raises(ValueError):
        G.raw_transactions([("bad", data)])


def test_failed_transaction_does_not_create_payment_or_bundle():
    assert G.transfer_edges(G.decode(transaction(True)), {A: {}}, ["raw"], "2026-12-16") == []
    edge, = G.transfer_edges(G.decode(transaction()), {A: {}}, ["raw"], "2026-12-16")
    assert edge["amount_raw"] == 700 and edge["source_signed"]
    assert edge["owner_merge_allowed"] is False
    assert edge["bundle_status"] == "unknown" and edge["bundle_id"] is None


def test_missing_error_status_is_not_success():
    tx = transaction(True)
    del tx["meta"]["err"]
    with pytest.raises(ValueError, match="metadata"):
        G.raw_transactions([("bad", [tx])])


def test_token_owner_snapshot_does_not_replace_transfer_account():
    from dataclasses import replace
    decoded = G.decode(transaction())
    decoded.transfers = [replace(decoded.transfers[0], kind="spl", src_owner=G.BY4)]
    edge, = G.transfer_edges(decoded, {G.BY4: {}}, ["raw"], "2026-12-16")
    assert edge["source"] == A and edge["source_owner_snapshot"] == G.BY4
    assert not edge["external_signed_sol_transfer"]


def test_missing_instruction_data_is_rejected():
    tx = transaction()
    del tx["transaction"]["message"]["instructions"][0]["data"]
    with pytest.raises(ValueError, match="instruction"):
        G.raw_transactions([("bad", [tx])])


def test_zero_net_and_pre_owner_mentions_are_not_lost():
    tx = transaction()
    tx["meta"]["preTokenBalances"] = [{"owner": G.BY4}]
    tx["meta"]["postTokenBalances"] = [{"owner": G.MINT}]
    decoded = G.decode(transaction())
    assert G.BY4 not in decoded.keys and G.BY4 not in decoded.owners
    assert G.transaction_mentions(tx, decoded) == set(decoded.keys) | {G.BY4, G.MINT}


def test_shipped_outputs_have_consistent_manifests_and_stop_points():
    out = G.ROOT / G.STUDY / "out_v2"
    if not out.exists():
        pytest.skip("generated replay not present; run after evidence generation")
    hashes = json.loads((out / "SHA256SUMS.json").read_text())
    for name, value in hashes.items():
        assert G.digest((out / name).read_bytes()) == value
    registry = json.loads((out / "registry.json").read_text())
    assert {a["alias"] for a in registry["aliases"] if a["status"] == "UNRESOLVED"} == {"Ethena", "Ensemble"}
    by4 = next(e for e in registry["entities"] if e["address"] == G.BY4)
    assert by4["stop_owner_propagation"] and "role_before_correction" in by4
    graph = json.loads((out / "graph_retrospective.json").read_text())
    assert all(not e["owner_merge_allowed"] for e in graph["edges"])
    assert json.loads((out / "graph_causal.json").read_text())["edges"] == []
