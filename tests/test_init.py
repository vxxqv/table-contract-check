import csv
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import tomllib
import unittest


class InitContractTest(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)

    def invoke(self, *args):
        return subprocess.run(
            [sys.executable, "-X", "utf8", "-m", "table_contract_check", *map(str, args)],
            capture_output=True,
            encoding="utf-8",
            timeout=15,
        )

    def write(self, name, text):
        path = self.root / name
        path.write_text(text, encoding="utf-8")
        return path

    def test_csv_composite_keys_and_only_explicit_roles(self):
        baseline = self.write("baseline.csv", "sample,replicate,score,looks_numeric,stamp\n")
        result = self.invoke(
            "--init", baseline, "--key", "replicate", "--key", "sample",
            "--numeric", "score", "--ignore", "stamp",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        contract = tomllib.loads(result.stdout)
        self.assertEqual(contract["keys"], ["replicate", "sample"])
        self.assertEqual(contract["ignore"], ["stamp"])
        self.assertEqual(contract["numeric"], {"score": {"atol": 0, "rtol": 0}})
        self.assertEqual(contract.get("delimiter", ","), ",")

        policy = self.write("contract.toml", result.stdout)
        baseline = self.write("baseline.csv", "sample,replicate,score,looks_numeric,stamp\ns,1,2,001,old\n")
        equivalent = self.write("rerun.csv", "sample,replicate,score,looks_numeric,stamp\ns,1,2.00,001,new\n")
        passed = self.invoke(policy, baseline, equivalent, "--format", "json")
        self.assertEqual(passed.returncode, 0, passed.stderr)
        self.assertEqual(json.loads(passed.stdout)["difference_count"], 0)

        changed = self.write("rerun.csv", "sample,replicate,score,looks_numeric,stamp\ns,1,2.01,1,new\n")
        failed = self.invoke(policy, baseline, changed, "--format", "json")
        self.assertEqual(failed.returncode, 1, failed.stderr)
        self.assertEqual(
            {row["column"] for row in json.loads(failed.stdout)["differences"]},
            {"score", "looks_numeric"},
        )

    def test_init_reads_the_header_even_when_the_table_body_is_malformed(self):
        baseline = self.write("baseline.csv", "id,value,other\nmissing-columns\n")
        result = self.invoke("--init", baseline, "--key", "id", "--numeric", "value", "--delimiter", "comma")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(tomllib.loads(result.stdout)["numeric"], {"value": {"atol": 0, "rtol": 0}})

    def test_tsv_quoted_headers_roundtrip_to_toml_without_nested_keys(self):
        sample = 'échantillon."jour"\tcode'
        score = 'moyenne.µ "mesurée"'
        ignored = "lot.測定\\note 🧪"
        baseline = self.root / "baseline.tsv"
        with baseline.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.writer(handle, delimiter="\t", quoting=csv.QUOTE_ALL)
            writer.writerow([sample, score, ignored])
            writer.writerow(["a", "2.00", "old"])

        result = self.invoke(
            "--init", baseline, "--delimiter", "tab", "--key", sample,
            "--numeric", score, "--ignore", ignored,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        contract = tomllib.loads(result.stdout)
        self.assertEqual(contract["delimiter"], "\t")
        self.assertEqual(contract["keys"], [sample])
        self.assertEqual(contract["ignore"], [ignored])
        self.assertEqual(contract["numeric"], {score: {"atol": 0, "rtol": 0}})
        compared = self.invoke(self.write("contract.toml", result.stdout), baseline, baseline)
        self.assertEqual(compared.returncode, 0, compared.stderr)

    def test_invalid_roles_fail_without_creating_or_printing_a_template(self):
        baseline = self.write("baseline.csv", "id,score,note\n")
        output = self.root / "contract.toml"
        for args in (
            (),
            ("--key", "unknown"),
            ("--key", "id", "--numeric", "unknown"),
            ("--key", "id", "--ignore", "unknown"),
            ("--key", "id", "--key", "id"),
            ("--key", "id", "--numeric", "score", "--numeric", "score"),
            ("--key", "id", "--ignore", "note", "--ignore", "note"),
            ("--key", "id", "--ignore", "id"),
            ("--key", "id", "--numeric", "id"),
            ("--key", "id", "--numeric", "score", "--ignore", "score"),
        ):
            with self.subTest(args=args):
                result = self.invoke("--init", baseline, "--output", output, *args)
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertEqual(result.stdout, "")
                self.assertTrue(result.stderr.strip())
                self.assertFalse(output.exists())

    def test_invalid_headers_fail_without_printing_a_template(self):
        for contents in ("", "id,score,score\n", "id,,score\n"):
            with self.subTest(contents=contents):
                baseline = self.write("baseline.csv", contents)
                result = self.invoke("--init", baseline, "--key", "id")
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertEqual(result.stdout, "")
                self.assertTrue(result.stderr.strip())

    def test_output_creates_a_utf8_file_and_refuses_to_overwrite_it(self):
        baseline = self.write("baseline.csv", "échantillon,測定\n")
        output = self.root / "contract.toml"
        args = ("--init", baseline, "--key", "échantillon", "--output", output)
        result = self.invoke(*args)
        self.assertEqual(result.returncode, 0, result.stderr)
        original = output.read_bytes()
        contract = tomllib.loads(original.decode("utf-8"))
        self.assertEqual(contract["keys"], ["échantillon"])
        self.assertEqual(contract.get("numeric", {}), {})
        self.assertEqual(contract.get("ignore", []), [])

        exists = self.invoke(*args, "--numeric", "測定")
        self.assertEqual(exists.returncode, 2, exists.stderr)
        self.assertTrue(exists.stderr.strip())
        self.assertEqual(output.read_bytes(), original)


if __name__ == "__main__":
    unittest.main()
