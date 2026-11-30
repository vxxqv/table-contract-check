"""Verify the real Snakemake targets and retained CLI reports in a temporary checkout."""

import json
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory


SNAKEFILE = Path(__file__).with_name("Snakefile").resolve()
ROOT = SNAKEFILE.parents[2]


def main() -> None:
    with TemporaryDirectory(prefix="table-snakemake-") as temporary:
        work = Path(temporary)
        shutil.copytree(ROOT / "examples", work / "examples")
        reports = work / "build/snakemake-table"
        cases = (
            ("pass", "rerun.csv", 0, False),
            ("drift", "drift.csv", 1, False),
            ("pass", "rerun.csv", 1, True),
        )
        for case, candidate, expected_exit, rerun in cases:
            flags = []
            if rerun:
                shutil.copyfile(work / "examples/drift.csv", work / "examples" / candidate)
                flags.append("--force")
            process = subprocess.run(
                [sys.executable, "-m", "snakemake", "--snakefile", str(SNAKEFILE), "--cores", "1",
                 f"build/snakemake-table/{case}.ok", *flags],
                cwd=work, capture_output=True, timeout=120,
            )
            if (process.returncode == 0) != (expected_exit == 0):
                raise RuntimeError(process.stderr.decode("utf-8", errors="replace"))
            direct = subprocess.run(
                [sys.executable, "-I", "-m", "table_contract_check",
                 "contract.toml", "baseline.csv", candidate, "--format", "json"],
                cwd=work / "examples", capture_output=True, timeout=20,
            )
            report = (reports / f"{case}.json").read_bytes()
            if direct.returncode != expected_exit or direct.stdout != report or direct.stderr:
                raise RuntimeError(f"{case}: retained report differs from the direct checker result")
            marker = reports / f"{case}.ok"
            if marker.exists() != (expected_exit == 0) or (reports / f"{case}.stderr.txt").read_bytes():
                raise RuntimeError(f"{case}: unexpected marker or diagnostic")
            data = json.loads(report)
            if (
                data["passed"] != (expected_exit == 0) or data["matched_rows"] != 3
                or data["difference_count"] != expected_exit
            ):
                raise RuntimeError(f"{case}: unexpected report outcome")
            label = "rerun after a pass" if rerun else case
            print(f"{label}: retained exact JSON, marker present={marker.exists()}")


if __name__ == "__main__":
    main()
