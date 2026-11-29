from decimal import Decimal
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from table_contract_check import InputError, compare_files, load_contract


class ComparisonTest(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)

    def write(self, name, text, encoding="utf-8"):
        path = self.root / name
        path.write_text(text, encoding=encoding)
        return path

    def compare(self, left, right, contract='keys = ["id"]\n', **kwargs):
        policy = load_contract(self.write("contract.toml", contract))
        return compare_files(self.write("left.csv", left), self.write("right.csv", right), policy, **kwargs)

    def test_order_and_column_ignores(self):
        report = self.compare("id,text,stamp\na,x,old\nb,y,old\n",
                              "stamp,text,id\nnew,y,b\nnew,x,a\n",
                              'keys = ["id"]\nignore = ["stamp"]\n')
        self.assertTrue(report.passed)
        self.assertEqual(report.matched_rows, 2)

    def test_tolerance_is_inclusive_and_relative_to_baseline(self):
        contract = 'keys = ["id"]\n[numeric.score]\natol = 0.001\nrtol = 0.01\n'
        passed = self.compare("id,score\na,0.2\n", "id,score\na,0.203\n", contract)
        self.assertTrue(passed.passed)
        failed = self.compare("id,score\na,-0.2\n", "id,score\na,-0.203001\n", contract)
        self.assertEqual(Decimal(failed.differences[0].allowed_delta), Decimal("0.003"))
        self.assertFalse(failed.passed)

    def test_zero_tolerance_compares_numbers_without_rounding(self):
        contract = 'keys = ["id"]\n[numeric.score]\n'
        for baseline, candidate, matches in (
            ("0", "-0.000", True),
            ("1e1000000", "10e999999", True),
            ("0", "1e-1000100", False),
        ):
            with self.subTest(baseline=baseline, candidate=candidate):
                report = self.compare(f"id,score\na,{baseline}\n", f"id,score\na,{candidate}\n", contract)
                self.assertEqual(report.passed, matches)
                if not matches:
                    self.assertEqual(report.differences[0].allowed_delta, "0")

    def test_duplicate_keys_rejected_and_composite_keys_allowed(self):
        csv = "id,rep,score\na,1,1.0\na,2,2.0\n"
        with self.assertRaisesRegex(InputError, "duplicate key"):
            self.compare(csv, csv)
        self.assertTrue(self.compare(csv, csv, 'keys = ["id", "rep"]\n').passed)

    def test_schema_and_row_changes_are_reported(self):
        report = self.compare("id,name\na,alpha\n", "id,new\nb,beta\n")
        self.assertEqual({item.kind for item in report.differences}, {
            "missing_column", "unexpected_column", "missing_row", "unexpected_row",
        })

    def test_report_limit_preserves_total(self):
        report = self.compare("id,name\na,a\nb,b\n", "id,name\na,b\nb,c\n", limit=1)
        self.assertFalse(report.passed)
        self.assertEqual(report.difference_count, 2)
        self.assertEqual(len(report.differences), 1)

    def test_csv_supports_bom_quoted_cell_and_blank_lines(self):
        text = 'id,name\na,"delta, value"\n\n'
        path = self.write("bom.csv", text, "utf-8-sig")
        contract = load_contract(self.write("contract.toml", 'keys = ["id"]\n'))
        self.assertTrue(compare_files(path, self.write("plain.csv", text), contract).passed)

    def test_tsv_keys_quoted_tabs_and_numeric_tolerance(self):
        policy = self.write("contract.toml", 'keys = ["id"]\ndelimiter = "\\t"\n[numeric.score]\natol = 0.003\n')
        contract = load_contract(policy)
        label = '"group A\tday 1, ""morning"""'
        baseline = self.write("left.tsv", f"id\tnote\tscore\na\t{label}\t0.200\nb\tcontrol\t0.1\n")
        candidate = self.write("right.tsv", f"score\tid\tnote\n0.1\tb\tcontrol\n0.203\ta\t{label}\n")
        report = compare_files(baseline, candidate, contract)
        self.assertTrue(report.passed)
        self.assertEqual(report.matched_rows, 2)

        candidate = self.write("right.tsv", f"score\tid\tnote\n0.1\tb\tcontrol\n0.203001\ta\t{label}\n")
        report = compare_files(baseline, candidate, contract)
        self.assertEqual(report.difference_count, 1)
        self.assertEqual(report.differences[0].key, ("a",))
        self.assertEqual(report.differences[0].column, "score")
        self.assertEqual(report.differences[0].kind, "numeric")

    def test_invalid_delimiter_settings_are_rejected(self):
        for setting in ('"tab"', '";"', '""', '"\\n"', "true"):
            with self.subTest(setting=setting), self.assertRaisesRegex(InputError, "delimiter must be"):
                load_contract(self.write("contract.toml", f'keys = ["id"]\ndelimiter = {setting}\n'))

    def test_invalid_numeric_inputs_are_diagnosed(self):
        for value in ("nan", "Infinity", "", "text"):
            with self.subTest(value=value), self.assertRaisesRegex(InputError, "finite number"):
                self.compare("id,score\na,0\n", f"id,score\na,{value}\n", 'keys = ["id"]\n[numeric.score]\n')

    def test_unknown_and_conflicting_options_are_rejected(self):
        for text in ('keys=["id"]\nflag=3', 'keys=["id"]\nignore=["id"]',
                     'keys=["id"]\n[numeric.score]\natol=-1', 'keys=["id"]\n[numeric.score]\nrtol=true'):
            with self.subTest(text=text), self.assertRaises(InputError):
                load_contract(self.write("contract.toml", text))

    def test_module_entry_point_json_and_exit_codes(self):
        policy = self.write("contract.toml", 'keys = ["id"]\n')
        baseline = self.write("left.csv", "id,value\na,original\n")
        different = self.write("right.csv", "id,value\na,changed\n")
        command = [sys.executable, "-m", "table_contract_check", str(policy), str(baseline)]
        changed = subprocess.run(command + [str(different), "--format", "json"], capture_output=True, text=True)
        self.assertEqual(changed.returncode, 1, changed.stderr)
        self.assertEqual(json.loads(changed.stdout)["difference_count"], 1)
        good = subprocess.run(command + [str(baseline)], capture_output=True, text=True)
        self.assertEqual(good.returncode, 0, good.stderr)
        missing = subprocess.run(command + [str(self.root / "missing.csv")], capture_output=True, text=True)
        self.assertEqual(missing.returncode, 2)
        self.assertIn("Input error", missing.stderr)


if __name__ == "__main__":
    unittest.main()
