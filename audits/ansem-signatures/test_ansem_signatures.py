"""Small synthetic fixtures. No RPC, optional research branch or real key material required."""

import importlib.util
import json
from pathlib import Path

import pytest

SPEC = importlib.util.spec_from_file_location("ansem_signature_audit", Path(__file__).with_name("verify.py"))
audit = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(audit)


def encode(raw):
    n = int.from_bytes(raw, "big")
    result = ""
    while n:
        n, digit = divmod(n, 58)
        result = audit.ALPHABET[digit] + result
    return "1" * (len(raw) - len(raw.lstrip(b"\x00"))) + result


def unsigned(version):
    msg = {
        "header": {"numRequiredSignatures": 2, "numReadonlySignedAccounts": 1, "numReadonlyUnsignedAccounts": 1},
        "accountKeys": [encode(bytes([i]) * 32) for i in [1, 2, 0]],
        "recentBlockhash": encode(bytes([3]) * 32),
        "instructions": [{"accounts": [0, 1], "programIdIndex": 2, "data": encode(bytes(128))}],
    }
    if version == 0:
        msg["addressTableLookups"] = [{"accountKey": encode(bytes([4]) * 32),
                                       "writableIndexes": [7], "readonlyIndexes": [9]}]
        msg["instructions"][0]["accounts"].extend([3, 4])
    return {"version": version, "transaction": {"message": msg}, "slot": 100, "meta": {"err": None}}


@pytest.fixture
def signed():
    ed = pytest.importorskip("cryptography.hazmat.primitives.asymmetric.ed25519")
    from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

    def sign(version):
        row = unsigned(version)
        tx = row["transaction"]
        keys = [ed.Ed25519PrivateKey.generate() for _ in range(2)]
        tx["message"]["accountKeys"][:2] = [
            encode(k.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)) for k in keys]
        tx["signatures"] = [encode(k.sign(audit.wire_message(row))) for k in keys]
        return row

    return sign


@pytest.mark.parametrize("version", ["legacy", 0])
def test_wire_bytes_against_independent_layout(version):
    expected = b"\x80" if version == 0 else b""
    expected += bytes([2, 1, 1, 3]) + bytes([1]) * 32 + bytes([2]) * 32 + bytes(32) + bytes([3]) * 32
    expected += bytes([1, 2]) + (bytes([4, 0, 1, 3, 4]) if version == 0 else bytes([2, 0, 1]))
    expected += bytes([128, 1]) + bytes(128)
    if version == 0:
        expected += bytes([1]) + bytes([4]) * 32 + bytes([1, 7, 1, 9])
    assert audit.wire_message(unsigned(version)) == expected


@pytest.mark.parametrize("version", ["legacy", 0])
def test_valid_signatures_and_unsigned_fields(signed, version):
    row = signed(version)
    before = audit.verify(row)
    row.update(slot=777, blockTime=123, transactionIndex=88)
    row["meta"].update(err="failed", fee=100, loadedAddresses={"writable": ["unverified"]})
    row["transaction"]["message"]["instructions"][0]["stackHeight"] = 9
    assert audit.verify(row) == before


def test_reject_modified_message(signed):
    from cryptography.exceptions import InvalidSignature
    row = signed("legacy")
    row["transaction"]["message"]["instructions"][0]["data"] = "2"
    with pytest.raises(InvalidSignature):
        audit.verify(row)


def test_lookup_index_is_signed(signed):
    from cryptography.exceptions import InvalidSignature
    row = signed(0)
    row["transaction"]["message"]["addressTableLookups"][0]["readonlyIndexes"] = [8]
    with pytest.raises(InvalidSignature):
        audit.verify(row)


@pytest.mark.parametrize("change", ["wrong_key", "reordered_signatures", "corrupt_second"])
def test_verify_every_signer(signed, change):
    from cryptography.exceptions import InvalidSignature
    row = signed(0)
    tx = row["transaction"]
    if change == "wrong_key":
        tx["message"]["accountKeys"][1] = encode(bytes([8]) * 32)
    elif change == "reordered_signatures":
        tx["signatures"].reverse()
    else:
        tx["signatures"][1] = tx["signatures"][0]
    with pytest.raises(InvalidSignature):
        audit.verify(row)


def test_signature_count_and_dictionary_key(signed):
    row = signed(0)
    with pytest.raises(ValueError, match="index key"):
        audit.verify(row, row["transaction"]["signatures"][1])
    row["transaction"]["signatures"].pop()
    with pytest.raises(ValueError, match="signature count"):
        audit.verify(row)


@pytest.mark.parametrize(("field", "value"), [("programIdIndex", 3), ("accounts", [5]), ("accounts", [-1]),
                                             ("accounts", [True])])
def test_reject_invalid_indexes(field, value):
    row = unsigned(0)
    row["transaction"]["message"]["instructions"][0][field] = value
    with pytest.raises(ValueError, match="index"):
        audit.wire_message(row)


def test_json_and_relationship_conflicts():
    with pytest.raises(ValueError, match="duplicate"):
        json.loads('{"key":1,"key":2}', object_pairs_hook=audit.unique_object)
    index = {}
    audit.record(index, "key", "a", "conflict")
    audit.record(index, "key", "a", "conflict")
    with pytest.raises(ValueError, match="conflict"):
        audit.record(index, "key", "b", "conflict")


def test_block_index_crosscheck():
    row = {"slot": 12, "transaction": {"signatures": ["s"], "message": {"accountKeys": [audit.MINT]}},
           "meta": {"err": None, "loadedAddresses": {"writable": [], "readonly": []}}}
    table = {"rows": [{"signature": "s", "index_in_block": 2, "ok": True}], "slot": 12,
             "same_signer_other_tx": [], "transactions_in_block": 3}
    assert audit.slot_table([row], table, {"s": {"transactionIndex": 2}})["mint_rows"] == 1
    with pytest.raises(ValueError, match="RPC block index"):
        audit.slot_table([row], table, {"s": {"transactionIndex": 1}})
    table["rows"][0]["index_in_block"] = 3
    with pytest.raises(ValueError, match="invalid block index"):
        audit.slot_table([row], table, {})


def test_reject_unpinned_file(tmp_path):
    (tmp_path / "raw").mkdir()
    (tmp_path / "raw/key_txs.json.gz").write_bytes(b"changed")
    with pytest.raises(ValueError, match="source hash"):
        audit.read_evidence(tmp_path)


def test_gift_uses_one_destination_and_signed_recipient():
    accounts = [audit.CREATOR, "destination", "source", "1" * 32, audit.MINT, audit.ATA,
                "other", audit.RECIPIENT, audit.TOKEN]
    payload = bytes([12]) + (650_000_000_000_000).to_bytes(8, "little") + bytes([6])
    create = {"accounts": [0, 1, 7, 4, 3, 8], "programIdIndex": 5, "data": ""}
    transfer = {"accounts": [2, 4, 1, 0], "programIdIndex": 8, "data": encode(payload)}
    row = {"transaction": {"message": {"accountKeys": accounts, "instructions": [create, transfer]}}}
    parsed = audit.gift_instruction(row)
    assert parsed["recipient"] == audit.RECIPIENT
    assert parsed["base_units"] == 650_000_000_000_000 and parsed["decimals"] == 6
    transfer["accounts"][2] = 6
    with pytest.raises(ValueError, match="reference mismatch"):
        audit.gift_instruction(row)
    create["accounts"][2] = 6
    with pytest.raises(ValueError, match="configuration"):
        audit.gift_instruction(row)


def test_pinned_capture_when_requested():
    import os

    folder = os.environ.get("ANSEM_EVIDENCE_DIR")
    if not folder:
        pytest.skip("optional end-to-end replay needs the four pinned files")
    pytest.importorskip("cryptography")
    result = audit.audit(audit.read_evidence(Path(folder)))
    assert result["unique_verified_signatures"] == 4081
    assert result["unique_transactions"] == result["unique_messages"] == 2142
    assert result["unique_signers"] == 139
    assert len(result["duplicate_rows"]) == 3
    assert all(r["different_fields"] == ["meta.rewards", "transactionIndex"] for r in result["duplicate_rows"])
    assert result["creation_rpc"]["matching_indexes_in_key_file"] == [279, 1383, 1384]
    assert result["gift"]["signers"] == (audit.CREATOR,)
    assert result["gift"]["base_units"] == 650_000_000_000_000
    assert [r["signers"] for r in result["fee_messages"]] == [(audit.CREATOR,), (audit.CREATOR,)]
    assert result["recipient_signed"] == 5 and not result["recipient_creator_cosigned"]
    screen = result["funding_cohort_2024"]
    assert screen["total_credited_lamports"] == 44652234000
    assert len(screen["overlap"]) == 2 and screen["unclassified_overlap"] == []
    assert sorted((r["references"], r["rpc_successes"], r["signatures"]) for r in screen["overlap"].values()) == [
        (4, 0, 0), (14, 2, 0)]


def test_cohort_screen_keeps_unknown_overlap_and_loaded_keys():
    repo = Path(__file__).resolve().parents[2]
    data = json.loads((repo / "forensics_v2/reports/nine_wallets/reconciliation.json").read_bytes())
    key = data["wallets"][0]["wallet"]
    first = unsigned(0)
    first["meta"]["loadedAddresses"] = {"writable": [key]}
    first["meta"]["err"] = {"failure": True}
    out = audit.cohort_screen({"one": first})
    assert out["unclassified_overlap"] == [key]
    assert out["overlap"][key] == {"role": "unclassified", "references": 1, "rpc_successes": 0, "signatures": 0}
    assert out["by_role"]["recipients"]["keys"] == 15
    assert out["without_best_mint_sol"] == "-23.903292565"


def test_multi_hop_screen_keeps_partial_paths_and_overlapping_roles():
    root = Path(__file__).resolve().parents[2] / "forensics_v2/reports/fleet_structure"
    hub = json.loads((root / "hub_float.json").read_bytes())["hub"]
    tx = unsigned(0)
    tx["meta"]["loadedAddresses"] = {"readonly": [hub]}
    screen = audit.cohort_screen({"one": tx})
    assert screen["unclassified_overlap"] == [hub]
    assert screen["by_role"]["creator_first_funders"]["overlap"] == [hub]
    assert screen["by_role"]["second_hop_destinations"]["overlap"] == [hub]
    assert screen["overlap"][hub]["references"] == 1
    assert screen["path_screen"] == {
        "sweeps": 30, "swept_lamports": 92_124_121_577, "first_sweep_utc": "2024-12-13 08:56:02",
        "paths_incomplete": 2, "distinct_path_keys": 8, "hub_is_second_hop": True,
        "creators_first_funded_by_hub": 2, "creators_also_first_funders": 2}
