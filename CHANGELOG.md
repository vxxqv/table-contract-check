# Changelog

## 0.3.0

- Generate a starter TOML contract with `--init` and explicitly selected key, numeric, and ignored columns.
- Validate CSV and TSV headers during setup. Generated numeric rules start with zero absolute and relative tolerance.
- Print the contract or create a new UTF-8 file with `--output`.

## 0.2.1

- Compare zero-tolerance numeric cells exactly, including finite decimals outside the arithmetic context's exponent range.

## 0.2.0

- Set the table delimiter in the TOML contract to compare tab-separated files. The default delimiter is a comma.
- Add a worked TSV example with a quoted tab, reordered rows, and an estimate at the tolerance boundary.
- Report unsupported delimiter settings as input errors.

## 0.1.0

- Compare UTF-8 result tables by one or more identifying columns.
- Report schema and row changes, exact text changes, and numerical deviations outside the declared tolerance.
- Print readable or JSON reports with separate exit codes for differences and input errors.
- Include a worked comparison and CI setup guide.
