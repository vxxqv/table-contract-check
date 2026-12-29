"""Batch command with independent candidate diagnostics."""

import argparse
import csv
import json
from pathlib import Path
import sys
import tomllib

from . import InputError, load_contract
from .batch import compare_batch, exit_code
from .junit import render_junit


def batch_main(argv, prog):
    parser = argparse.ArgumentParser(prog=f"{prog} --batch", allow_abbrev=False,
                                     description="Check several reruns against one reference.")
    parser.add_argument("contract", type=Path)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("candidates", nargs="+", type=Path)
    parser.add_argument("--limit", type=int, default=20, help="details per candidate")
    parser.add_argument("--output", type=Path, help="new JSON file (default stdout)")
    parser.add_argument("--junit", type=Path, help="new XML test report")
    args = parser.parse_args(argv)
    try:
        seen = {p.resolve() for p in (args.contract, args.baseline, *args.candidates)}
        for target in (args.output, args.junit):
            if target is None:
                continue
            if target.exists() or target.resolve() in seen or not target.parent.is_dir():
                raise InputError(f"choose a new output path in an existing directory: {target}")
            seen.add(target.resolve())
        batch = compare_batch(args.baseline, args.candidates, load_contract(args.contract),
                              limit=args.limit)
        data = json.dumps(batch, indent=2) + "\n"
        if args.output:
            with args.output.open("x", encoding="utf-8", newline="\n") as stream:
                stream.write(data)
        else:
            sys.stdout.write(data)
        if args.junit:
            with args.junit.open("xb") as stream:
                stream.write(render_junit(batch))
    except (InputError, OSError, UnicodeError, csv.Error, tomllib.TOMLDecodeError) as exc:
        print(f"Input error: {exc}", file=sys.stderr)
        return 2
    return exit_code(batch)
