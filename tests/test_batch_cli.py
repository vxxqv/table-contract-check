import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from xml.etree import ElementTree as ET

from table_contract_check.__main__ import main

EX = Path(__file__).resolve().parents[1] / "examples"
ARGS = ["--batch", str(EX / "contract.toml"), str(EX / "baseline.csv")]


class BatchCommandTest(unittest.TestCase):
    def test_saved_outputs(self):
        with tempfile.TemporaryDirectory() as folder:
            output, xml = Path(folder) / "out.json", Path(folder) / "out.xml"
            options = ["--output", str(output), "--junit", str(xml)]
            self.assertEqual(main(ARGS + [str(EX / "drift.csv")] + options), 1)
            self.assertEqual(json.loads(output.read_bytes())["counts"]["fail"], 1)
            self.assertEqual(ET.parse(xml).getroot().get("failures"), "1")
            with redirect_stderr(io.StringIO()):
                self.assertEqual(main(ARGS + [str(EX / "rerun.csv")] + options), 2)
            self.assertEqual(json.loads(output.read_bytes())["counts"]["fail"], 1)

    def test_alias_cannot_create_a_missing_input(self):
        with tempfile.TemporaryDirectory() as folder, redirect_stderr(io.StringIO()):
            path = Path(folder) / "missing"
            self.assertEqual(main(ARGS + [str(path), "--output", str(path)]), 2)
            self.assertFalse(path.exists())

    def test_missing_candidate_does_not_abort(self):
        with redirect_stdout(io.StringIO()) as out:
            code = main(ARGS + [str(EX / "missing"), str(EX / "rerun.csv")])
        self.assertEqual(code, 2)
        self.assertEqual(json.loads(out.getvalue())["counts"]["pass"], 1)
