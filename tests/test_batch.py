import tempfile
import unittest
from pathlib import Path

from table_contract_check import InputError, compare_files, load_contract
from table_contract_check.batch import compare_batch, exit_code

EX = Path(__file__).resolve().parents[1] / "examples"
BASE = EX / "baseline.csv"
GOOD = EX / "rerun.csv"
BAD = EX / "drift.csv"
ERROR = EX / "repeated-key.csv"
CONTRACT = load_contract(EX / "contract.toml")


class BatchTest(unittest.TestCase):
    def test_mixed_candidates_keep_order_and_continue(self):
        result = compare_batch(BASE, [ERROR, GOOD, BAD], CONTRACT, limit=0)
        self.assertEqual(exit_code(result), 2)
        self.assertEqual(result["counts"], dict(error=1, **{"pass": 1, "fail": 1}))
        rows = result["results"]
        self.assertEqual([r["status"] for r in rows], ["error", "pass", "fail"])
        self.assertIn("duplicate key", rows[0]["error"])
        self.assertEqual(rows[2]["difference_count"], 1)
        self.assertFalse(rows[2]["differences"])

    def test_single_candidate_parity(self):
        for path, code in [(GOOD, 0), (BAD, 1)]:
            result = compare_batch(BASE, [path], CONTRACT)
            self.assertEqual(exit_code(result), code)
            self.assertEqual(result["results"][0]["difference_count"],
                             compare_files(BASE, path, CONTRACT).difference_count)

    def test_invalid_configuration(self):
        for paths in [[], [GOOD, GOOD.parent / ".." / "examples" / GOOD.name]]:
            with self.assertRaises(InputError):
                compare_batch(BASE, paths, CONTRACT)
        with self.assertRaises(InputError):
            compare_batch(BASE, [GOOD], CONTRACT, limit=-1)

    def test_bad_numeric_reference_fails_even_when_unmatched(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "bad.csv"
            path.write_text(BASE.read_text() + "missing,5,nope,A,1\n")
            with self.assertRaises(InputError):
                compare_batch(path, [GOOD], CONTRACT)
