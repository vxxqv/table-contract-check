"""Command-line entry point for Table Contract Check."""

import argparse
import csv
from dataclasses import asdict
import json
import sys
import tomllib

from . import InputError, compare_files, load_contract


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Compare keyed CSV or TSV result tables using a TOML contract.")
    parser.add_argument("contract", help="TOML file defining key columns, delimiter and numeric tolerances")
    parser.add_argument("baseline", help="reference result table")
    parser.add_argument("candidate", help="result table to check")
    parser.add_argument("--format", choices=("text", "json"), default="text")
    parser.add_argument("--limit", type=int, default=20, help="maximum detail rows in the report")
    args = parser.parse_args(argv)
    try:
        result = compare_files(args.baseline, args.candidate, load_contract(args.contract), limit=args.limit)
    except (InputError, OSError, UnicodeError, csv.Error, tomllib.TOMLDecodeError) as error:
        print(f"Input error: {error}", file=sys.stderr)
        return 2

    if args.format == "json":
        print(json.dumps({"passed": result.passed, **asdict(result)}, indent=2))
    else:
        state = "PASS" if result.passed else "FAIL"
        print(f"{state} | {result.matched_rows} matched rows | {result.difference_count} differences")
        for change in result.differences:
            where = f" {change.key!r}" if change.key else ""
            if change.column:
                where += f" [{change.column!r}]"
            values = ""
            if change.baseline is not None:
                values = f". Baseline {change.baseline!r}, candidate {change.candidate!r}"
            if change.allowed_delta is not None:
                values += f", allowed delta {change.allowed_delta}"
            print(f"  {change.kind}{where}{values}")
        remaining = result.difference_count - len(result.differences)
        if remaining:
            print(f"  {remaining} more differences")
    return 0 if result.passed else 1


if __name__ == "__main__":
    sys.exit(main())
