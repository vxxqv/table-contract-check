# Checking multiple reruns

From the project root with version 0.5.0 installed, compare three independent exports.

```sh
table-contract-check --batch examples/contract.toml examples/baseline.csv examples/rerun.csv examples/drift.csv examples/repeated-key.csv --limit 3 --output local.json --junit checks.xml
```

Expect exit **2**. The first export passes. The second has one difference. The last has a duplicate key. Each input gets a case in command-line order, even after a candidate error. Use new filenames on each run. For JSON on standard output, omit `--output`.

| Exit | Meaning |
| --- | --- |
| 0 | All exports passed |
| 1 | Differences found, all exports readable |
| 2 | Input or output error, including any unreadable candidate |

Contract and reference errors abort before comparisons. A repeated candidate path is a configuration error. All candidates use one in-memory reference. The checker reads each candidate serially. Numeric reference values must be valid even in unmatched rows.

## CI integration

Use an always-run artifact step to collect `checks.xml` even if the command fails. JUnit includes candidate paths and counts without row contents. Use neutral paths for public builds. Keep the JSON report private when keys, values or error messages contain sensitive data. A write error may leave one output on disk.

JSON schema `table-contract-batch/v1` has `baseline`, `counts` and ordered `results`. Each result has a candidate path and status. Errors include an error message. Comparisons include row counts, matched-row minimum, total differences and up to `--limit` detailed differences per candidate. A limit of zero suppresses details without changing totals or exit codes.
