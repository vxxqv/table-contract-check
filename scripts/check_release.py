"""Check Python release bytes and run the installed comparison in a fresh venv."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory
import tomllib
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]


def digest(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def project_assets(distribution):
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    version = project["version"]
    citation = (ROOT / "CITATION.cff").read_text(encoding="utf-8").splitlines()
    version_lines = (f'version: {version}', f'version: "{version}"', f"version: '{version}'")
    if not any(line in citation for line in version_lines):
        raise ValueError("Project and citation versions differ")
    source_prefix = f"table_contract_check-{version}"
    return version, distribution / f"{source_prefix}-py3-none-any.whl", distribution / f"{source_prefix}.tar.gz"


def check_source(wheel, source):
    files = sorted((ROOT / "src/table_contract_check").glob("*.py"))
    if not files:
        raise ValueError("No package source files found")
    with ZipFile(wheel) as zipped, tarfile.open(source, "r:gz") as tarred:
        prefix = source.name.removesuffix(".tar.gz")
        for path in files:
            expected = path.read_bytes()
            relative = path.relative_to(ROOT / "src").as_posix()
            member = tarred.extractfile(f"{prefix}/src/{relative}")
            if member is None:
                raise ValueError(f"Missing source archive entry for {relative}")
            with member:
                if zipped.read(relative) != expected or member.read() != expected:
                    raise ValueError(f"Package archives differ from the tagged bytes for {relative}")
    print(f"Wheel and source archive match all {len(files)} package modules.")


def check_installed(wheel, version):
    with TemporaryDirectory(prefix="table-contract-release-") as folder:
        root = Path(folder)
        env = root / "venv"
        subprocess.run([sys.executable, "-I", "-m", "venv", env], check=True)
        python = env / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        subprocess.run(
            [python, "-I", "-m", "pip", "--isolated", "install", "--no-index", "--no-deps", wheel],
            cwd=root, check=True,
        )
        check_version = "from importlib.metadata import version; print(version('table-contract-check'))"
        installed = subprocess.check_output([python, "-I", "-c", check_version], cwd=root, text=True).strip()
        if installed != version:
            raise ValueError("Installed version is not the tagged version")
        subprocess.run(
            [python, "-I", "-m", "unittest", "discover", "-s", ROOT / "tests"],
            cwd=root, check=True,
        )
        contract = root / "contract.toml"
        table = root / "table.tsv"
        contract.write_text('keys = ["id"]\ndelimiter = "\\t"\nmin_matched_rows = 1\n', encoding="utf-8")
        table.write_text("id\tvalue\n", encoding="utf-8")
        command = [python, "-I", "-m", "table_contract_check", contract, table, table, "--format", "json", "--limit", "0"]
        empty = subprocess.run(command, cwd=root, capture_output=True, text=True)
        if empty.returncode != 1:
            raise ValueError(f"Expected the row minimum to fail.\n{empty.stdout}{empty.stderr}")
        empty_report = json.loads(empty.stdout)
        if empty_report["passed"] or empty_report["matched_rows"] != 0 or empty_report["min_matched_rows"] != 1:
            raise ValueError("Header-only exports bypassed the minimum or omitted the required counts")
        table.write_text("id\tvalue\nA01\t2\n", encoding="utf-8")
        subprocess.run(command, cwd=root, check=True)
        result = subprocess.run(
            [python, "-I", "-m", "table_contract_check", "--batch", contract, table,
             table, root / "missing.tsv", "--junit", "batch.xml"],
            cwd=root, capture_output=True, text=True,
        )
        if result.returncode != 2 or json.loads(result.stdout)["counts"] != {"pass": 1, "fail": 0, "error": 1}:
            raise ValueError(f"Expected one pass and one input error. {result.stderr}")
        if not (root / "batch.xml").stat().st_size:
            raise ValueError("Missing batch test cases")
        print(f"Installed v{version} verified a comparison below and at the matched-row threshold.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("distribution", type=Path)
    parser.add_argument("--tag")
    parser.add_argument("--write-checksums", action="store_true")
    args = parser.parse_args()
    distribution = args.distribution.resolve()
    version, wheel, source = project_assets(distribution)
    if args.tag and args.tag != f"v{version}":
        raise ValueError(f"Tag {args.tag} does not match project version {version}")
    checksums = distribution / "SHA256SUMS.txt"
    expected = "".join(f"{digest(asset)}  {asset.name}\n" for asset in sorted((wheel, source)))
    if args.write_checksums:
        checksums.write_text(expected, encoding="ascii", newline="\n")
    elif checksums.read_text(encoding="ascii") != expected:
        raise ValueError("Release asset checksum mismatch")
    check_source(wheel, source)
    if not args.write_checksums:
        check_installed(wheel, version)


if __name__ == "__main__":
    main()
