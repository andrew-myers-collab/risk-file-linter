import json
import unittest

from rfl import report
from rfl.model import from_dict, load_folder
from rfl.rules import TRACE_COLUMNS, lint, summary, trace
from tests.helpers import POLICY, SAMPLES, data


class OutputTest(unittest.TestCase):
    def test_trace_rows_and_order(self):
        d = data()
        d["hazards"][0]["control_ids"] = ["RC-2", "RC-1"]
        d["controls"].append({"control_id": "RC-2", "description": "Label", "option": "information",
                              "requirement_ids": ["REQ-1"], "implemented": "Y"})
        d["requirements"][0]["test_ids"] = ["TST-2", "TST-1"]
        d["tests"].append(dict(d["tests"][0], test_id="TST-2"))
        d["hazards"].insert(0, dict(d["hazards"][0], hazard_id="HAZ-0", control_ids=[],
                                    residual_severity="", residual_probability=""))
        rows = trace(from_dict(d), POLICY)
        keys = [(r["hazard_id"], r["control_id"], r["req_id"], r["test_id"]) for r in rows]
        self.assertEqual(keys, [
            ("HAZ-0", "", "", ""),
            ("HAZ-1", "RC-1", "REQ-1", "TST-1"), ("HAZ-1", "RC-1", "REQ-1", "TST-2"),
            ("HAZ-1", "RC-2", "REQ-1", "TST-1"), ("HAZ-1", "RC-2", "REQ-1", "TST-2"),
        ])
        self.assertEqual(tuple(rows[1]), TRACE_COLUMNS)
        self.assertEqual((rows[1]["initial_region"], rows[1]["residual_region"]), ("R", "A"))
        # Sample: one row per path, already sorted.
        sample = trace(load_folder(SAMPLES / "demo-warmer"), POLICY)
        order = [(r["hazard_id"], r["control_id"], r["req_id"], r["test_id"]) for r in sample]
        self.assertEqual(order, sorted(order))
        self.assertEqual(len(order), len(set(order)))
        self.assertEqual(len(sample), 21)

    def test_summary_counts(self):
        s = summary(load_folder(SAMPLES / "demo-warmer"), POLICY)
        self.assertEqual(s["initial"], {"A": 3, "R": 5, "U": 4})
        self.assertEqual(s["residual"], {"A": 7, "R": 3, "U": 1})
        self.assertEqual(s["options"], {"design": 7, "protective": 4, "information": 3})
        self.assertIn("initial    3   5   4", report.summary(s, "text"))

    def test_markdown_table_header(self):
        out = report.table(TRACE_COLUMNS, trace(from_dict(data()), POLICY), "md")
        lines = out.splitlines()
        self.assertEqual(lines[0], "| " + " | ".join(TRACE_COLUMNS) + " |")
        self.assertEqual(lines[1], "|" + "---|" * len(TRACE_COLUMNS))
        self.assertEqual(len(lines), 3)

    def test_json_shape(self):
        d = data()
        d["tests"][0]["date"] = ""
        found = lint(from_dict(d), POLICY)
        out = json.loads(report.findings(found, "json"))
        self.assertEqual(set(out), {"findings", "summary"})
        self.assertEqual(out["summary"], {"ERROR": 0, "WARN": 1, "INFO": 0})
        self.assertEqual(set(out["findings"][0]), {"table", "id", "rule", "severity", "message"})
        self.assertEqual(out["findings"][0]["rule"], "RFL023")


if __name__ == "__main__":
    unittest.main()
