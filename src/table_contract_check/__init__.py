"""Compare result tables by key with reviewable numerical tolerances."""

from __future__ import annotations

from collections.abc import Iterable, Iterator
import csv
from dataclasses import dataclass, field
from decimal import Decimal, DecimalException, localcontext
from pathlib import Path
import tomllib


class InputError(ValueError):
    """A contract or result table was incomplete, malformed, or ambiguous."""


@dataclass(frozen=True)
class Tolerance:
    absolute: Decimal = Decimal(0)
    relative: Decimal = Decimal(0)


@dataclass(frozen=True)
class Contract:
    keys: tuple[str, ...]
    ignore: tuple[str, ...] = ()
    numeric: dict[str, Tolerance] = field(default_factory=dict)
    delimiter: str = ","
    min_matched_rows: int = 0

    def __post_init__(self) -> None:
        if not self.keys:
            raise InputError("keys must identify at least one column")
        _validate_role_conflicts(self.keys, self.ignore, self.numeric)
        if self.delimiter not in (",", "\t"):
            raise InputError(r'delimiter must be "," for CSV or "\t" for TSV')
        if type(self.min_matched_rows) is not int or self.min_matched_rows < 0:
            raise InputError("min_matched_rows must be a nonnegative integer")


@dataclass(frozen=True)
class Difference:
    kind: str
    key: tuple[str, ...] = ()
    column: str | None = None
    baseline: str | None = None
    candidate: str | None = None
    allowed_delta: str | None = None


@dataclass(frozen=True)
class Report:
    baseline_rows: int
    candidate_rows: int
    matched_rows: int
    difference_count: int
    differences: tuple[Difference, ...]
    min_matched_rows: int = 0

    @property
    def passed(self) -> bool:
        return self.difference_count == 0


def _names(values, name: str) -> tuple[str, ...]:
    if not isinstance(values, list) or any(not isinstance(item, str) or not item for item in values):
        raise InputError(f"{name} must be an array of non-empty column names")
    if len(set(values)) != len(values):
        raise InputError(f"{name} contains duplicate column names")
    return tuple(values)


def _nonnegative(value, name: str) -> Decimal:
    if type(value) not in (int, Decimal):
        raise InputError(f"{name} must be a TOML number")
    value = Decimal(value)
    if not value.is_finite() or value < 0:
        raise InputError(f"{name} must be finite and nonnegative")
    return value


def _validate_role_conflicts(keys: Iterable[str], ignore: Iterable[str], numeric: Iterable[str]) -> None:
    key_names, ignored = set(keys), set(ignore)
    conflict = (key_names & ignored) | (set(numeric) & (key_names | ignored))
    if conflict:
        raise InputError(f"column(s) assigned conflicting roles: {', '.join(sorted(conflict))}")


def load_contract(path: str | Path) -> Contract:
    """Read a TOML contract and reject undeclared options or conflicting rules."""
    with Path(path).open("rb") as source:
        try:
            data = tomllib.load(source, parse_float=Decimal)
        except DecimalException as error:
            raise InputError("contract number exceeds the supported decimal range") from error

    extra = data.keys() - {"keys", "ignore", "numeric", "delimiter", "min_matched_rows"}
    if extra:
        raise InputError(f"unknown contract option(s): {', '.join(sorted(extra))}")
    keys = _names(data.get("keys", []), "keys")
    ignore = _names(data.get("ignore", []), "ignore")
    numeric = data.get("numeric", {})
    if not isinstance(numeric, dict):
        raise InputError("numeric must be a table of column-specific tolerances")
    rules = {}
    for name, values in numeric.items():
        if not name or not isinstance(values, dict) or values.keys() - {"atol", "rtol"}:
            raise InputError(f"numeric rule for {name!r} accepts atol and rtol")
        rules[name] = Tolerance(_nonnegative(values.get("atol", 0), f"{name}.atol"),
                                _nonnegative(values.get("rtol", 0), f"{name}.rtol"))

    return Contract(
        keys, ignore, rules, delimiter=data.get("delimiter", ","),
        min_matched_rows=data.get("min_matched_rows", 0),
    )


def _read_header(reader: Iterator[list[str]], path: Path) -> list[str]:
    header = next(reader, [])
    if not header or "" in header or len(header) != len(set(header)):
        raise InputError(f"{path}: the table must have distinct, non-empty column names")
    return header


def _read_table(path: Path, keys: tuple[str, ...], delimiter: str):
    with path.open(encoding="utf-8-sig", newline="") as source:
        reader = csv.reader(source, delimiter=delimiter, strict=True)
        header = _read_header(reader, path)
        missing = set(keys) - set(header)
        if missing:
            raise InputError(f"{path}: missing key column(s) {', '.join(sorted(missing))}")
        key_indexes = [header.index(key) for key in keys]
        rows = {}
        for row in reader:
            if not row:
                continue
            if len(row) != len(header):
                raise InputError(f"{path}:{reader.line_num}: expected {len(header)} fields, found {len(row)}")
            key = tuple(row[index] for index in key_indexes)
            if not all(key):
                raise InputError(f"{path}:{reader.line_num}: key values must be non-empty")
            if key in rows:
                raise InputError(f"{path}:{reader.line_num}: duplicate key {key!r}")
            rows[key] = dict(zip(header, row, strict=True))
    return header, rows


def _numeric(value: str, column: str, key: tuple[str, ...], table: str) -> Decimal:
    try:
        parsed = Decimal(value)
    except DecimalException as error:
        raise InputError(f"{table}: key {key!r}, {column!r} needs a finite number") from error
    if not parsed.is_finite():
        raise InputError(f"{table}: key {key!r}, {column!r} needs a finite number")
    return parsed


def compare_files(baseline: str | Path, candidate: str | Path, contract: Contract, *, limit: int = 20) -> Report:
    """Check schema, row identity and values. Keep at most `limit` differences in the report."""
    if limit < 0:
        raise InputError("limit must be nonnegative")
    return _compare(_baseline(baseline, contract), candidate, contract, limit)


def _baseline(baseline, contract):
    left_header, left = _read_table(Path(baseline), contract.keys, contract.delimiter)
    unknown = (set(contract.ignore) | set(contract.numeric)) - set(left_header)
    if unknown:
        raise InputError(f"column(s) absent from baseline: {', '.join(sorted(unknown))}")

    for key, row in left.items():
        for name in contract.numeric:
            _numeric(row[name], name, key, "baseline")
    return left_header, left


def _compare(reference, candidate, contract, limit):
    left_header, left = reference
    right_header, right = _read_table(Path(candidate), contract.keys, contract.delimiter)
    details = []
    difference_count = 0

    def record(difference: Difference) -> None:
        nonlocal difference_count
        difference_count += 1
        if len(details) < limit:
            details.append(difference)

    keys = left.keys() & right.keys()
    if len(keys) < contract.min_matched_rows:
        record(Difference("insufficient_matched_rows"))
    for name in sorted(set(left_header) - set(right_header)):
        record(Difference("missing_column", column=name))
    for name in sorted(set(right_header) - set(left_header)):
        record(Difference("unexpected_column", column=name))
    for key in sorted(left.keys() - right.keys()):
        record(Difference("missing_row", key=key))
    for key in sorted(right.keys() - left.keys()):
        record(Difference("unexpected_row", key=key))

    common = set(left_header) & set(right_header)
    columns = [name for name in left_header if name in common and name not in contract.keys and name not in contract.ignore]
    for key in sorted(keys):
        for name in columns:
            a, b = left[key][name], right[key][name]
            if name not in contract.numeric:
                if a != b:
                    record(Difference("text", key, name, a, b))
                continue
            x, y = _numeric(a, name, key, "baseline"), _numeric(b, name, key, "candidate")
            tolerance = contract.numeric[name]
            if not tolerance.absolute and not tolerance.relative:
                if x != y:
                    record(Difference("numeric", key, name, a, b, "0"))
                continue
            with localcontext() as context:
                context.prec = 50
                try:
                    allowed = tolerance.absolute + tolerance.relative * abs(x)
                    if abs(y - x) > allowed:
                        record(Difference("numeric", key, name, a, b, str(allowed)))
                except DecimalException as error:
                    raise InputError(f"numeric comparison exceeded the decimal range for {key!r}, {name!r}") from error

    return Report(len(left), len(right), len(keys), difference_count, tuple(details), contract.min_matched_rows)
