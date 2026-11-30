# Check a regenerated result table in CI

Commit a known baseline and a small TOML contract. Run your analysis into a separate directory, then compare the new table with the baseline. Keep the contract near the test inputs so reviewers can see the row keys and tolerances in a pull request.

Use [`--init`](../README.md#generate-a-starter-contract) locally to prepare the contract, then review the generated keys and tolerances before committing it. Pin a version in CI so the comparison uses the same checker on each run. [Table Contract Check releases](https://github.com/vxxqv/table-contract-check/releases)

```yaml
- name: Install the comparison tool
  run: python -m pip install 'git+https://github.com/vxxqv/table-contract-check.git@v0.4.0'
- name: Compare the results
  run: table-contract-check checks/results.toml checks/baseline.csv run/results.csv
```

Use absolute tolerance for differences near zero and relative tolerance for error proportional to the baseline. Set a tolerance from known numerical variation or the precision needed to support the result. Keep timestamp and run ID values in the input table under `ignore` when they should not affect the comparison. A skipped column must still be present in each CSV.

For a workflow that must produce shared result rows, set an explicit threshold using [`min_matched_rows`](../README.md#require-matched-rows). Place the option at the top level of the TOML contract. A failed minimum is a comparison difference, and the report keeps both the observed and required counts.

`--format json` includes the overall status, the total difference count, and representative differences. `--limit 0` returns counts only. A malformed file exits with `2` and writes its diagnostic to standard error.

Run the [Conda consumer workflow](../.github/workflows/conda-consumer.yml) to check the published 0.4.0 package from the explicit `main` label on Linux and Windows.

If Linux receives an HTTP transport error from the main-label index, the workflow checks the archive’s SHA-256 and installs that exact Conda package directly. The run summary records which installation path succeeded.
