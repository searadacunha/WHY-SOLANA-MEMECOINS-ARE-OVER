"""Synthetic trust-boundary and attribution checks; no endpoint or real private key."""
import copy
import importlib.util
import gzip
import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

SPEC = importlib.util.spec_from_file_location(
    "convergence", Path(__file__).resolve().parents[2] / "code/ansem_convergence.py")
C = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(C)


def fixture(token=False):
    private = Ed25519PrivateKey.from_private_bytes(bytes([51]) * 32)
    sender = C.D.b58encode(private.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw))
    other = [C.D.b58encode(bytes([i]) * 32) for i in range(2, 6)]
    keys = [sender] + other + [C.D.TOKEN22 if token else C.D.SYSTEM]
    data = bytes([12]) + (10).to_bytes(8, "little") + bytes([6]) if token else (
        (2).to_bytes(4, "little") + (10).to_bytes(8, "little"))
    row = {"version": "legacy", "slot": 10, "blockTime": 100, "transaction": {"message": {
        "header": {"numRequiredSignatures": 1, "numReadonlySignedAccounts": 0, "numReadonlyUnsignedAccounts": 1},
        "accountKeys": keys, "recentBlockhash": C.D.b58encode(bytes([8]) * 32),
        "instructions": [{"programIdIndex": 5, "accounts": [1, 3, 2, 0] if token else [0, 1],
                          "data": C.D.b58encode(data)}]}},
        "meta": {"err": None, "fee": 5, "innerInstructions": [], "logMessages": [],
                 "preBalances": [100, 10, 10, 0, 0, 0], "postBalances": [95, 10, 10, 0, 0, 0],
                 "preTokenBalances": [], "postTokenBalances": []}}
    if token:
        for side in ("pre", "post"):
            for index in (1, 2):
                amount = 10 if (side == "pre") == (index == 1) else 0
                row["meta"][side + "TokenBalances"].append({
                    "accountIndex": index, "mint": keys[3], "owner": keys[4], "programId": C.D.TOKEN22,
                    "uiTokenAmount": {"amount": str(amount), "decimals": 6}})
    else:
        row["meta"]["postBalances"][:2] = [85, 20]
    row["transaction"]["signatures"] = [C.D.b58encode(private.sign(C.V.wire_message(row)))]
    return row


def test_system_transfer_exact_fee_and_signer():
    edge, = C.ledger(fixture(), {})
    assert edge["amount_raw"] == 10 and edge["fee_lamports"] == 5
    assert edge["authority_status"] == "owner_signed"
    assert edge["lamport_residual"] == {}


def test_delegate_is_not_owner_decision():
    edge, = C.ledger(fixture(token=True), {})
    assert edge["source_owner"] != edge["authority"]
    assert edge["authority_status"] == "other_authority_signed"
    assert edge["amount_raw"] == 10


def test_failed_transaction_has_no_transfer():
    row = fixture()
    row["meta"]["err"] = {"InstructionError": [0, "failed"]}
    row["meta"]["postBalances"][:2] = [95, 10]
    assert C.ledger(row, {}) == []


@pytest.mark.parametrize("field", ["err", "innerInstructions", "logMessages", "postBalances", "preTokenBalances"])
def test_missing_metadata_fails(field):
    row = fixture()
    del row["meta"][field]
    with pytest.raises((KeyError, ValueError)):
        C.ledger(row, {})


@pytest.mark.parametrize("change", [
    "null_cpi", "duplicate_cpi", "negative_cpi", "extra_balance", "boolean_balance", "loaded_keys"])
def test_corrupt_metadata_fails(change):
    row = fixture()
    m = row["meta"]
    if change == "null_cpi":
        m["innerInstructions"] = None
    elif change == "duplicate_cpi":
        m["innerInstructions"] = [{"index": 0, "instructions": []}] * 2
    elif change == "negative_cpi":
        m["innerInstructions"] = [{"index": -1, "instructions": []}]
    elif change == "extra_balance":
        m["postBalances"].append(0)
    elif change == "boolean_balance":
        m["preBalances"][0] = True
    else:
        m["loadedAddresses"] = {"writable": [C.D.b58encode(bytes([99]) * 32)], "readonly": []}
    with pytest.raises(ValueError):
        C.ledger(row, {})


def test_owner_change_is_ambiguous():
    row = fixture(token=True)
    row["meta"]["postTokenBalances"][0]["owner"] = row["transaction"]["message"]["accountKeys"][0]
    with pytest.raises(ValueError, match="owner"):
        C.ledger(row, {})


@pytest.mark.parametrize("field,value", [("decimals", 9), ("mint", C.D.b58encode(bytes([88]) * 32))])
def test_token_metadata_cannot_override_checked_instruction(field, value):
    row = fixture(token=True)
    for side in ("preTokenBalances", "postTokenBalances"):
        for b in row["meta"][side]:
            if field == "decimals":
                b["uiTokenAmount"][field] = value
            else:
                b[field] = value
    with pytest.raises(ValueError):
        C.ledger(row, {})


def test_snapshot_rejects_misfiled_signed_transaction(tmp_path):
    row = fixture()
    entry = {"method": "getTransaction", "params": ["wrong_signature", {"encoding": "json"}], "result": row}
    key = C.sha(json.dumps([entry["method"], entry["params"]], sort_keys=True).encode())
    (tmp_path / (key + ".json.gz")).write_bytes(gzip.compress(json.dumps(entry).encode()))
    seed = tmp_path / "seeds.json"
    seed.write_text(json.dumps({"addresses": [row["transaction"]["message"]["accountKeys"][0]]}))
    with pytest.raises(ValueError, match="request transaction"):
        C.snapshot(tmp_path, seed, tmp_path / "out.gz")


def test_outputs_are_not_overwritten(tmp_path):
    with pytest.raises(ValueError, match="output directory already exists"):
        C.replay(tmp_path / "nonexistent.gz", tmp_path)


def test_duplicate_is_deduplicated_but_economic_conflict_fails():
    rows = {}
    row = fixture()
    C.add_row(rows, row)
    C.add_row(rows, copy.deepcopy(row))
    assert len(rows) == 1
    changed = copy.deepcopy(row)
    changed["meta"]["postBalances"][1] += 1
    with pytest.raises(ValueError, match="conflicting"):
        C.add_row(rows, changed)


def test_bound_does_not_reverse_time_or_invent_lower_bound():
    payment = {"source": "B", "asset": "SOL", "slot": 20, "amount_raw": 40}
    receipt = {"destination": "B", "asset": "SOL", "slot": 10, "amount_raw": 30}
    assert C.proceeds_bound([receipt], payment)["upper_raw"] == 30
    assert C.proceeds_bound([receipt], payment)["lower_raw"] == 0
    receipt["slot"] = 20
    assert C.proceeds_bound([receipt], payment)["upper_raw"] == 30
    assert C.proceeds_bound([receipt], payment)["same_slot_order_unknown"]
    receipt["slot"] = 30
    assert C.proceeds_bound([receipt], payment)["upper_raw"] == 0


def swap_case():
    keys = [C.D.PUMPSWAP, C.POOL, C.V.CREATOR, C.V.MINT, C.D.WSOL]
    instruction = {"programIdIndex": 0, "accounts": [1, 2, 3, 4],
                   "data": C.D.b58encode(C.hashlib.sha256(b"global:sell").digest()[:8])}
    debit = {"source_owner": C.V.CREATOR, "destination_owner": C.POOL, "asset": C.V.MINT,
             "authority_status": "owner_signed", "edge_id": "debit"}
    credit = {"source_owner": C.POOL, "destination_owner": C.V.CREATOR, "asset": C.D.WSOL,
              "decimals": 9, "amount_raw": 100, "destination": "ATA", "instruction_path": "3.3", "edge_id": "credit"}
    decoded = SimpleNamespace(keys=keys, slot=10, signature="signature", owners={C.V.CREATOR: SimpleNamespace(sol=19)},
                              transfers=[SimpleNamespace(kind="close_refund", src="ATA", dst=C.V.CREATOR, path="3.8")])
    return decoded, [debit, credit], [("3.1", instruction)]


def test_gross_receipt_not_net_gain_sets_upper_bound():
    d, group, instructions = swap_case()
    receipt = C.match_swap_receipt(d, group, instructions)
    assert receipt["amount_raw"] == 100 and receipt["net_owner_gain_lamports"] == 19
    payment = {"source": C.V.CREATOR, "asset": "SOL", "slot": 10, "amount_raw": 80}
    assert C.proceeds_bound([receipt], payment)["upper_raw"] == 80


def test_token_gift_plus_independent_deposit_is_not_a_sale():
    d, group, instructions = swap_case()
    assert C.match_swap_receipt(d, group, []) is None
    group[1]["source_owner"] = "independent-depositor"
    assert C.match_swap_receipt(d, group, instructions) is None
