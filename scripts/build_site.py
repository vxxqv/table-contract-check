"""Build the static quickstart with evidence from the v0.4.0 checker."""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo


ROOT = Path(__file__).resolve().parents[1]
VERSION = "0.4.0"
EXAMPLES = ("baseline.csv", "contract.toml", "drift.csv", "rerun.csv")
CASES = (("pass", "rerun.csv", 0), ("drift", "drift.csv", 1))
DRIFT = {
    "kind": "numeric", "key": ["reference", "2"], "column": "estimate",
    "baseline": "0.410", "candidate": "0.450", "allowed_delta": "0.00510",
}


def collect_reports(output: Path) -> None:
    examples = output / "examples"
    reports = output / "reports"
    reports.mkdir()
    for name, candidate, exit_code in CASES:
        command = [
            sys.executable, "-I", "-B", "-m", "table_contract_check", "contract.toml", "baseline.csv", candidate,
        ]
        for format_name, suffix in (("json", "json"), ("text", "txt")):
            replay = subprocess.run(
                [*command, "--format", format_name], cwd=examples, capture_output=True, timeout=15,
            )
            if replay.returncode != exit_code or replay.stderr or not replay.stdout:
                raise RuntimeError(f"Unexpected {format_name} result for {candidate}: exit {replay.returncode}.")
            if format_name == "json":
                expected = {
                    "passed": exit_code == 0, "baseline_rows": 3, "candidate_rows": 3,
                    "matched_rows": 3, "difference_count": exit_code, "differences": [DRIFT] if exit_code else [],
                }
                if json.loads(replay.stdout) != expected:
                    raise RuntimeError(f"The report for {candidate} differs from the documented example.")
            (reports / f"{name}.{suffix}").write_bytes(replay.stdout)


def build(output: Path) -> None:
    if version("table-contract-check") != VERSION:
        raise RuntimeError(f"Install the published Table Contract Check {VERSION} wheel before building the site.")
    output.mkdir(parents=True)
    for name in ("index.html", "style.css"):
        shutil.copyfile(ROOT / "site" / name, output / name)
    examples = output / "examples"
    examples.mkdir()
    with ZipFile(output / "table-contract-check-examples.zip", "w") as bundle:
        for name in EXAMPLES:
            payload = (ROOT / "examples" / name).read_bytes()
            (examples / name).write_bytes(payload)
            info = ZipInfo(name)
            info.compress_type = ZIP_DEFLATED
            bundle.writestr(info, payload)
    collect_reports(output)
    (output / ".nojekyll").touch()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "build" / "pages", help="New output directory.")
    args = parser.parse_args()
    try:
        build(args.output.resolve())
    except PackageNotFoundError:
        print(f"build-site: Install the published Table Contract Check {VERSION} wheel first.", file=sys.stderr)
        return 1
    except (OSError, ValueError, RuntimeError, subprocess.TimeoutExpired) as error:
        print(f"build-site: {error}", file=sys.stderr)
        return 1
    print(f"Quickstart built at {args.output.resolve() / 'index.html'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
