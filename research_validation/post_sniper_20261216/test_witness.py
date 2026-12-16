"""An old valid witness is insufficient to protect a newly appended ledger row."""

import hashlib
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "code"))
from verify_witness import require_exact_head


class WitnessTests(unittest.TestCase):
    def test_exact_head(self):
        witness = {"n": 2, "tete": hashlib.sha256(b"second").hexdigest()}
        self.assertEqual(require_exact_head(b"first\nsecond\n", witness), 2)

    def test_stale_witness_fails(self):
        witness = {"n": 1, "tete": hashlib.sha256(b"first").hexdigest()}
        with self.assertRaises(ValueError):
            require_exact_head(b"first\nsecond\n", witness)

    def test_damaged_witness_fails(self):
        with self.assertRaises(KeyError):
            require_exact_head(b"first\n", {})


if __name__ == "__main__":
    unittest.main()
