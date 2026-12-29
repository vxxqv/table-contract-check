"""Command-line entry point for Table Contract Check."""

import argparse
import csv
from dataclasses import asdict
from importlib.metadata import PackageNotFoundError, version
import json
from pathlib import Path
import sys
import tomllib

from . import InputError, compare_files, load_contract
from ._init_contract import generate_contract
from .batch_cli import batch_main


def _init_main(argv: list[str], prog: str) -> int:
    parser = argparse.ArgumentParser(
        prog=f"{prog} --init",
        description="Generate a TOML contract from a baseline header and explicit column roles.",
        allow_abbrev=False,
    )
    parser.add_argument("baseline", type=Path, help="reference result table")
    parser.add_argument("--key", action="append", required=True, metavar="COLUMN", help="key column (repeatable)")
    parser.add_argument("--numeric", action="append", default=[], metavar="COLUMN",
                        help="numeric column with zero tolerances (repeatable)")
    parser.add_argument("--ignore", action="append", default=[], metavar="COLUMN",
                        help="column to ignore when comparing values (repeatable)")
    parser.add_argument("--delimiter", choices=("comma", "tab"), default="comma")
    parser.add_argument("--output", type=Path, metavar="PATH",
                        help="create a new file instead of writing to standard output")
    args = parser.parse_args(argv)

    try:
        contract = generate_contract(
            args.baseline, "\t" if args.delimiter == "tab" else ",",
            key_columns=args.key, numeric_columns=args.numeric, ignored_columns=args.ignore,
        )
        data = contract.encode("utf-8")
        if args.output is not None:
            with args.output.open("xb") as destination:
                destination.write(data)
        elif hasattr(sys.stdout, "buffer"):
            sys.stdout.buffer.write(data)
            sys.stdout.buffer.flush()
        else:
            sys.stdout.write(contract)
    except (InputError, OSError, UnicodeError, csv.Error) as error:
        print(f"Input error: {error}", file=sys.stderr)
        return 2
    return 0


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    parser = argparse.ArgumentParser(
        description="Compare keyed CSV or TSV result tables using a TOML contract.",
        epilog="Generate a contract with --init BASELINE --key COLUMN. See --init --help or --batch --help for multiple reruns.",
    )
    if argv and argv[0] == "--batch":
        return batch_main(argv[1:], parser.prog)
    if argv and argv[0] == "--init":
        return _init_main(argv[1:], parser.prog)

    try:
        installed_version = version("table-contract-check")
    except PackageNotFoundError:
        installed_version = "development checkout"
    parser.add_argument("--version", action="version", version=f"%(prog)s {installed_version}")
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
        report = {"passed": result.passed, **asdict(result)}
        if not result.min_matched_rows:
            del report["min_matched_rows"]
        print(json.dumps(report, indent=2))
    else:
        state = "PASS" if result.passed else "FAIL"
        matched = f"{result.matched_rows} matched rows"
        if result.min_matched_rows:
            matched += f" (minimum {result.min_matched_rows})"
        print(f"{state} | {matched} | {result.difference_count} differences")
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
