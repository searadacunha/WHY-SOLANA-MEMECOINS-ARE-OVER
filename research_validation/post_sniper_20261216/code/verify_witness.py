"""Read-only strict check: an absent, damaged or stale external ledger head fails."""

import hashlib
import json
from pathlib import Path

import registre

STUDY = Path(__file__).resolve().parents[1]


def require_exact_head(ledger, witness):
    lines = [line for line in ledger.splitlines() if line.strip()]
    head = hashlib.sha256(lines[-1]).hexdigest() if lines else registre.GENESE
    if witness["n"] != len(lines) or witness["tete"] != head:
        raise ValueError("External witness does not match the complete current ledger")
    return len(lines)


def main():
    rows, errors = registre.lire(str(STUDY))
    if errors:
        raise ValueError(errors)
    witness = json.loads(Path(registre._nom_temoin(str(STUDY))).read_text())
    count = require_exact_head((STUDY / registre.FICHIER).read_bytes(), witness)
    if count != len(rows):
        raise ValueError("Ledger parser and raw-line counts disagree")
    print(json.dumps({"status": "EXACT_EXTERNAL_WITNESS_VERIFIED", "ledger_rows": count}))


if __name__ == "__main__":
    main()
