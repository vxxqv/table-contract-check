"""Generate an explicit TOML contract from a baseline table header."""

import csv
import json
from pathlib import Path

from . import InputError, _names, _read_header, _validate_role_conflicts


def _toml_literal(value: str | tuple[str, ...]) -> str:
    # JSON string escapes also work in TOML basic strings. TOML additionally requires escaping DEL.
    return json.dumps(value, ensure_ascii=False).replace("\x7f", r"\u007f")


def generate_contract(
    baseline: Path, delimiter: str, *, key_columns: list[str], numeric_columns: list[str], ignored_columns: list[str],
) -> str:
    keys = _names(key_columns, "keys")
    numeric = _names(numeric_columns, "numeric")
    ignore = _names(ignored_columns, "ignore")
    if not keys:
        raise InputError("keys must identify at least one column")
    _validate_role_conflicts(keys, ignore, numeric)

    # TextIO can buffer bytes past the header. Validate UTF-8 only in the record we consume.
    with baseline.open(encoding="utf-8-sig", errors="surrogateescape", newline="") as source:
        header = _read_header(csv.reader(source, delimiter=delimiter, strict=True), baseline)
        for name in header:
            try:
                name.encode("utf-8")
            except UnicodeEncodeError as error:
                raise InputError(f"{baseline}: table header must be valid UTF-8") from error

    unknown = (set(keys) | set(numeric) | set(ignore)) - set(header)
    if unknown:
        raise InputError(f"column(s) absent from baseline: {', '.join(repr(name) for name in sorted(unknown))}")

    lines = [
        f"keys = {_toml_literal(keys)}",
        f"ignore = {_toml_literal(ignore)}",
        f"delimiter = {_toml_literal(delimiter)}",
    ]
    for name in numeric:
        lines.extend(("", f"[numeric.{_toml_literal(name)}]", "atol = 0", "rtol = 0"))
    return "\n".join(lines) + "\n"
