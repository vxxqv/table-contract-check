# Check a table in Snakemake

Run these commands from the Table Contract Check checkout in an isolated Python
environment. The starter uses Snakemake 9.27.2 and the [released v0.4.0 wheel](https://github.com/vxxqv/table-contract-check/releases/tag/v0.4.0).

```sh
python -m pip install "snakemake==9.27.2"
python -m pip install https://github.com/vxxqv/table-contract-check/releases/download/v0.4.0/table_contract_check-0.4.0-py3-none-any.whl
python -m snakemake --snakefile integrations/snakemake/Snakefile --cores 1 build/snakemake-table/pass.ok
python -m snakemake --snakefile integrations/snakemake/Snakefile --cores 1 build/snakemake-table/drift.ok
```

The first run writes `pass.ok` and `pass.json` under `build/snakemake-table/`.
The second run fails intentionally. `drift.json` remains in that same directory
and reports a change in `estimate` for row key `reference, 2`. There is no
`drift.ok`. Snakemake retains both the JSON and stderr paths declared as logs.

The checker exits `0` for a pass, `1` for differences, and `2` for invalid input.
An input error writes a diagnostic to the matching `*.stderr.txt` log and can
leave an empty JSON log. Snakemake stops on any nonzero checker exit.

To adapt the starter, use UTF-8 CSV or TSV tables and a TOML contract with key
columns that identify each row. The bundled CSV contract uses `scenario` and
`replicate`. Point the rule at your baseline and rerun outputs, then use its
`.ok` target as an input for work that can proceed after a pass. The example runs
locally once the tools are installed.

Run `python integrations/snakemake/smoke.py` in the same environment to check
the retained reports against direct CLI output. The smoke also checks that a
failed rerun removes a prior success marker.
