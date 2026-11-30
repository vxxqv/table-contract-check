import csv
import json
import subprocess
import sys
import tempfile
import unittest
from html.parser import HTMLParser
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from urllib.parse import urlsplit
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.hrefs = set()
        self.ids = set()

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if "href" in values:
            self.hrefs.add(values["href"])
        if "id" in values:
            self.ids.add(values["id"])


class SiteTests(unittest.TestCase):
    def test_downloads_and_examples_match_the_released_comparison(self):
        try:
            if version("table-contract-check") != "0.4.0":
                self.skipTest("The Pages build runs this test with the pinned v0.4.0 wheel.")
        except PackageNotFoundError:
            self.skipTest("Install Table Contract Check v0.4.0 to build the example site.")

        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "pages"
            run = subprocess.run(
                [sys.executable, "-B", str(ROOT / "scripts/build_site.py"), "--output", str(output)],
                capture_output=True, encoding="utf-8", timeout=30,
            )
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertEqual(run.stderr, "")
            page = (output / "index.html").read_text(encoding="utf-8")
            parser = Links()
            parser.feed(page)
            for link in parser.hrefs:
                url = urlsplit(link)
                if url.scheme or url.netloc:
                    continue
                with self.subTest(link=link):
                    if url.path:
                        self.assertTrue((output / url.path).is_file())
                    if url.fragment:
                        self.assertIn(url.fragment, parser.ids)

            self.assertEqual(
                {link for link in parser.hrefs if link.startswith("reports/")},
                {"reports/pass.json", "reports/pass.txt", "reports/drift.json", "reports/drift.txt"},
            )
            with ZipFile(output / "table-contract-check-examples.zip") as bundle:
                self.assertIsNone(bundle.testzip())
                self.assertCountEqual(bundle.namelist(), ["contract.toml", "baseline.csv", "rerun.csv", "drift.csv"])
                for name in bundle.namelist():
                    self.assertEqual(bundle.read(name), (output / "examples" / name).read_bytes())
                    self.assertEqual(bundle.read(name), (ROOT / "examples" / name).read_bytes())

            passing = json.loads((output / "reports/pass.json").read_bytes())
            drift = json.loads((output / "reports/drift.json").read_bytes())
            self.assertTrue(passing["passed"])
            self.assertFalse(drift["passed"])
            self.assertEqual(drift["differences"][0]["key"], ["reference", "2"])
            self.assertEqual(drift["differences"][0]["allowed_delta"], "0.00510")
            self.assertTrue((output / "reports/pass.txt").read_bytes().startswith(b"PASS | 3 matched rows"))
            self.assertTrue((output / "reports/drift.txt").read_bytes().startswith(b"FAIL | 3 matched rows"))
            for name, estimate in (("baseline", "0.410"), ("rerun", "0.413"), ("drift", "0.450")):
                with (output / "examples" / f"{name}.csv").open(encoding="utf-8", newline="") as stream:
                    row, = (row for row in csv.DictReader(stream) if (row["scenario"], row["replicate"]) == ("reference", "2"))
                    self.assertEqual(row["estimate"], estimate)
                    self.assertIn(f"<dd>{estimate}</dd>", page)
