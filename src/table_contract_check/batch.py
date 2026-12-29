"""Compare independent reruns and retain each candidate's outcome."""

import csv
from dataclasses import asdict
from pathlib import Path

from . import InputError, _baseline, _compare


def compare_batch(baseline, candidates, contract, *, limit=20):
    """Return a JSON-ready batch. Configuration and reference errors are fatal."""
    if type(limit) is not int or limit < 0:
        raise InputError("limit must be a nonnegative integer")
    paths = [Path(candidate) for candidate in candidates]
    if not paths:
        raise InputError("at least one candidate is required")
    if len({p.resolve() for p in paths}) != len(paths):
        raise InputError("duplicate candidate path")
    reference = _baseline(baseline, contract)
    totals = {"pass": 0, "fail": 0, "error": 0}
    results = []
    for path in paths:
        row = {"candidate": str(path)}
        try:
            report = _compare(reference, path, contract, limit)
        except (InputError, OSError, UnicodeError, csv.Error) as exc:
            row.update(status="error", error=str(exc))
        else:
            row.update(status="pass" if report.passed else "fail", **asdict(report))
        totals[row["status"]] += 1
        results.append(row)
    return {"schema": "table-contract-batch/v1", "baseline": str(baseline),
            "counts": totals, "results": results}


def exit_code(batch):
    """An invalid candidate takes precedence over valid differences."""
    return 2 if batch["counts"]["error"] else int(bool(batch["counts"]["fail"]))
