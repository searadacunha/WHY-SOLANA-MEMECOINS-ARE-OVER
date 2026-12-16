"""Prepare or apply a narrow patch to the inspected SAR revision, with hash-checked backups.

Run only after draining and stopping SAR. This tool neither stops nor starts a
service and never enables a budget. A changed runtime requires another review.
"""
import argparse
import difflib
import hashlib
import json
from pathlib import Path

from .live import atomic

EXPECTED = {
    "sar/rpc.py": "0680c7e7dfe1cab4beeacfe2a8f903bb9746687cf02d8bca16afcf0735b5a861",
    "sar/server.py": "f9175c546c1c5f2448738dbd15777f9dbdc68f18b79a0f2df58505d252fd4ee6",
    "sar/guards.py": "d23619b8cb67a6e46f06eee5a3ef614b0624ff514a591c7f11e57efd599f4ad7",
}


def replacements(root):
    originals = {}
    for name, digest in EXPECTED.items():
        data = (root / name).read_bytes()
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError("unreviewed SAR revision: " + name)
        originals[name] = data.decode()
    updated = dict(originals)
    text = originals["sar/rpc.py"]
    start, end = text.index("def _request("), text.index("\n\ndef get_tx(")
    updated["sar/rpc.py"] = (text[:start] + "def _request(ctx, method, params, digest):\n"
                            "    from forensics_v2.sar_bridge import request\n"
                            "    return request(ctx, method, params, digest)\n" + text[end:])
    text = originals["sar/server.py"]
    marker = "            if self.path == '/ingest':"
    assert text.count(marker) == 1
    updated["sar/server.py"] = text.replace(marker, "            if self.path == '/collector':\n"
        "                from forensics_v2.sar_bridge import handle\n"
        "                return self._send(200, handle(b))\n" + marker)
    text = originals["sar/guards.py"]
    updated["sar/guards.py"] = text.replace("p.get('code') == 'OUTBOX_DAILY_CAP'",
                                            "p.get('code') in ('OUTBOX_DAILY_CAP', 'RPC_BUDGET')")
    updated["sar/guards.py"] = updated["sar/guards.py"].replace(
        "auto-resume: OUTBOX_DAILY_CAP pause of", "auto-resume: {p.get('code')} pause of")
    return originals, updated


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--backup", type=Path)
    args = parser.parse_args()
    old, new = replacements(args.root)
    if not args.apply:
        for name in old:
            print("".join(difflib.unified_diff(old[name].splitlines(True), new[name].splitlines(True),
                                              fromfile="a/" + name, tofile="b/" + name)), end="")
        return
    if args.backup is None or args.backup.exists():
        raise ValueError("a new backup directory is required")
    args.backup.mkdir(parents=True, mode=0o700)
    for name, value in old.items():
        path = args.backup / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(value)
    for name, value in new.items():
        atomic(args.root / name, value.encode())
    print(json.dumps({"files": {name: hashlib.sha256(value.encode()).hexdigest() for name, value in new.items()},
                      "backup": str(args.backup), "services_started": False}))


if __name__ == "__main__":
    main()
