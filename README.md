# Table Contract Check

[![CI](https://github.com/vxxqv/table-contract-check/actions/workflows/ci.yml/badge.svg)](https://github.com/vxxqv/table-contract-check/actions/workflows/ci.yml)

Check whether a rerun changed the results in a CSV or TSV. Pick the columns that identify a row and record the differences you will accept in a TOML file. The checker works with exports from Python, R, Julia, or a spreadsheet and requires only Python 3.11 or newer at runtime.

## Install

```bash
conda install -c conda-forge table-contract-check
```

Check the available version on [conda-forge](https://anaconda.org/conda-forge/table-contract-check). To use the contract generator introduced in v0.3.0, install the wheel from the [GitHub release](https://github.com/vxxqv/table-contract-check/releases/tag/v0.3.0) or use the source installation below.

## Quick start

```bash
git clone https://github.com/vxxqv/table-contract-check.git
cd table-contract-check
python -m pip install .
table-contract-check examples/contract.toml examples/baseline.csv examples/rerun.csv
```

```text
PASS | 3 matched rows | 0 differences
```

The example contract uses `scenario` and `replicate` as a composite key, ignores per-run identifiers, and checks `estimate` against the numerical tolerance.

```toml
keys = ["scenario", "replicate"]
ignore = ["run_id"]

[numeric.estimate]
atol = 0.001
rtol = 0.01
```

Swap `examples/rerun.csv` for `examples/drift.csv` to see which row and value failed. Use `--format json` for a machine-readable report or `--limit` to control how many differences it includes.

## Generate a starter contract

Run `--init` on a baseline table and name at least one key column. This example starts a contract for the same files used above.

```bash
table-contract-check --init examples/baseline.csv --key scenario --key replicate --numeric estimate --ignore run_id --output generated-contract.toml
```

Repeat `--key`, `--numeric`, or `--ignore` to select more columns for that role. `--delimiter` accepts `comma` (the default) or `tab`. The initializer reads and validates the header. Table rows are checked when you run a comparison.

Each numeric rule starts with `atol = 0` and `rtol = 0`, which require exact decimal equality. For the demo, edit `generated-contract.toml` to use the two tolerances shown in the quick start, then run the comparison.

```bash
table-contract-check generated-contract.toml examples/baseline.csv examples/rerun.csv
```

Omit `--output` to print the TOML to standard output. With `--output PATH`, the checker creates a new file and returns an error if the path already exists.

## Tab-separated tables

Set `delimiter = "\t"` at the top level of the TOML contract, before any `[numeric.*]` blocks. This setting applies to both input files. Omitting it keeps the comma default. The contract accepts `","` or `"\t"`, and an unsupported value such as `"tab"` produces an input error with exit code `2`.

```bash
table-contract-check examples/tsv-contract.toml examples/baseline.tsv examples/rerun.tsv
```

This example matches two rows by `id` even though the row order changed. The `note` column includes a quoted tab, and one estimate changes by exactly the accepted tolerance.

## What it checks

- **Row identity.** Row and column order may change. Missing rows, extra rows and duplicate keys are reported.
- **Schema.** Missing or extra columns are differences. A malformed table or an absent key column is an input error.
- **Values.** Unlisted columns compare as exact text. When both tolerances are zero, numeric columns compare by exact decimal value, so `1.0` and `1` match. With a nonzero tolerance, numeric columns pass when `abs(candidate - baseline) <= atol + rtol * abs(baseline)`. The calculation uses 50 significant decimal digits. Non-finite or blank numeric values in matched rows are input errors.

Table Contract Check reads both UTF-8 input files into memory and works offline. See the [CI guide](docs/ci.md) for how to check a regenerated table before publishing it.

| Exit code | Meaning |
| --- | --- |
| `0` | All checks passed |
| `1` | Differences found |
| `2` | Invalid contract or input file |

## Contribute

Report reproducible cases with a tiny example. See the [contribution guide](CONTRIBUTING.md) and the [MIT license](LICENSE).

For a versioned wheel, see the [latest GitHub release](https://github.com/vxxqv/table-contract-check/releases/latest).
