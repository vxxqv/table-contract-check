"""Verify the published Conda package and run its installed CLI on both examples."""

import json
from importlib.metadata import PackageNotFoundError, version
import shutil
import subprocess
import sys
from pathlib import Path


PACKAGE = "table-contract-check"
VERSION = "0.4.0"
BUILD = "pyh5ded981_0"
FILE = f"{PACKAGE}-{VERSION}-{BUILD}.conda"
URL = f"https://conda.anaconda.org/conda-forge/label/main/noarch/{FILE}"
EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
DRIFT = {
    "kind": "numeric", "key": ["reference", "2"], "column": "estimate",
    "baseline": "0.410", "candidate": "0.450", "allowed_delta": "0.00510",
}


def verify() -> None:
    prefix = Path(sys.prefix).resolve()
    metadata_file = prefix / "conda-meta" / f"{PACKAGE}-{VERSION}-{BUILD}.json"
    record = json.loads(metadata_file.read_bytes())
    expected = {"name": PACKAGE, "version": VERSION, "build": BUILD, "subdir": "noarch", "fn": FILE, "url": URL}
    if any(record.get(key) != value for key, value in expected.items()) or version(PACKAGE) != VERSION:
        raise ValueError(f"Expected the installed Python distribution and Conda record for {FILE} from the main label.")
    executable = shutil.which(PACKAGE)
    if not executable or not Path(executable).resolve().is_relative_to(prefix):
        raise ValueError("The checker executable does not come from the active Conda environment.")
    print(f"Installed {FILE} from {URL}")

    for candidate, expected_exit, differences in (("rerun.csv", 0, []), ("drift.csv", 1, [DRIFT])):
        replay = subprocess.run(
            [executable, "contract.toml", "baseline.csv", candidate, "--format", "json"],
            cwd=EXAMPLES, capture_output=True, encoding="utf-8", timeout=30,
        )
        if replay.returncode != expected_exit or replay.stderr:
            raise ValueError(f"{candidate}: expected exit {expected_exit} and empty stderr, got exit {replay.returncode}.")
        expected_report = {
            "passed": expected_exit == 0, "baseline_rows": 3, "candidate_rows": 3,
            "matched_rows": 3, "difference_count": len(differences), "differences": differences,
        }
        if json.loads(replay.stdout) != expected_report:
            raise ValueError(f"{candidate}: the installed CLI report differs from the published example.")
        print(f"{candidate}: exit {expected_exit}, 3 matched rows, {len(differences)} differences")


if __name__ == "__main__":
    try:
        verify()
    except (OSError, PackageNotFoundError, ValueError, subprocess.TimeoutExpired) as error:
        print(f"conda-consumer: {error}", file=sys.stderr)
        sys.exit(1)
