"""Minimal JUnit export for batch comparisons."""

import re
from xml.etree import ElementTree as ET


def render_junit(batch):
    counts = batch["counts"]
    root = ET.Element("testsuite", name="table-contract-check",
                      tests=str(len(batch["results"])), failures=str(counts["fail"]),
                      errors=str(counts["error"]))
    for row in batch["results"]:
        name = re.sub(r"[^\t\r\n\x20-\ud7ff\ue000-\ufffd\U00010000-\U0010ffff]",
                      "\ufffd", row["candidate"])
        case = ET.SubElement(root, "testcase", classname="table_contract_check", name=name)
        if row["status"] == "fail":
            ET.SubElement(case, "failure", message=f"{row['difference_count']} differences")
        elif row["status"] == "error":
            ET.SubElement(case, "error", message="Invalid input. Review the local JSON report.")
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)
