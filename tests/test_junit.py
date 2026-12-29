import unittest
from xml.etree import ElementTree as ET

from table_contract_check.junit import render_junit


class JUnitTest(unittest.TestCase):
    def test_mixed_output(self):
        data = render_junit({"counts": {"fail": 1, "error": 1}, "results": [
            {"candidate": 'a<&"\x01', "status": "pass"},
            {"candidate": "b", "status": "fail", "difference_count": 3,
             "differences": [{"key": "sensitive"}]},
            {"candidate": "c", "status": "error", "error": "sensitive"},
        ]})
        self.assertNotIn(b"sensitive", data)
        root = ET.fromstring(data)
        self.assertEqual(root.get("tests"), "3")
        self.assertEqual(root.get("errors"), "1")
        self.assertEqual(root.get("failures"), "1")
        self.assertEqual(root[0].get("name"), 'a<&"\ufffd')
        self.assertEqual(root[1].find("failure").get("message"), "3 differences")
        self.assertIsNotNone(root[2].find("error"))
