# Contributing

Check the issue tracker before filing a report. If a comparison surprises you, include the TOML contract, a minimal pair of synthetic CSVs, the command and the expected outcome.

```bash
python -m pip install -e .
python -m unittest discover -s tests -v
```

A pull request should explain the changed comparison or report behavior. Add a focused example when you change parsing, key matching, tolerance handling or exit codes. Follow the [Code of Conduct](CODE_OF_CONDUCT.md) and [Security Policy](SECURITY.md).
