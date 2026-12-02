"""One test per rule ID: each checks a fire case and a silent case."""

import unittest

from tests.helpers import data, hits, rules_of


def set_hazard(d, **cells):
    d["hazards"][0].update(cells)
    return d


class RulesTest(unittest.TestCase):
    def test_clean_file_has_no_findings(self):
        self.assertEqual(hits(data()), set())

    def test_rfl001_duplicate_id(self):
        d = data()
        d["controls"].append(dict(d["controls"][0]))
        self.assertIn(("controls", "RC-1", "RFL001"), hits(d))
        self.assertNotIn("RFL001", rules_of(data()))

    def test_rfl002_missing_reference(self):
        d = data()
        d["hazards"][0]["control_ids"] = ["RC-1", "RC-9"]
        d["controls"][0]["requirement_ids"] = ["REQ-1", "REQ-9"]
        d["requirements"][0]["test_ids"] = ["TST-1", "TST-9"]
        found = hits(d)
        self.assertIn(("hazards", "HAZ-1", "RFL002"), found)
        self.assertIn(("controls", "RC-1", "RFL002"), found)
        self.assertIn(("requirements", "REQ-1", "RFL002"), found)
        # Rule 4: the good references still count, so nothing else fires.
        self.assertEqual({r for _, _, r in found}, {"RFL002"})
        self.assertNotIn("RFL002", rules_of(data()))

    def test_rfl003_required_cell_empty(self):
        d = set_hazard(data(), harm="")
        self.assertIn(("hazards", "HAZ-1", "RFL003"), hits(d))
        d = data()
        d["tests"][0]["test_id"] = ""
        self.assertIn(("tests", "row 1", "RFL003"), hits(d))
        # Residual cells and benefit_risk_ref are optional.
        self.assertNotIn("RFL003", rules_of(set_hazard(data(), benefit_risk_ref="")))

    def test_rfl004_bad_value(self):
        for table, col, value in (("controls", "option", "label"), ("controls", "implemented", "yes"),
                                  ("tests", "result", "passed"), ("hazards", "probability", "2.5"),
                                  ("hazards", "residual_severity", "0")):
            d = data()
            d[table][0][col] = value
            self.assertIn("RFL004", rules_of(d), f"{col}={value}")
        self.assertNotIn("RFL004", rules_of(data()))

    def test_rfl010_no_control_for_r_or_u(self):
        d = set_hazard(data(), control_ids=[], residual_severity="", residual_probability="")
        self.assertIn(("hazards", "HAZ-1", "RFL010"), hits(d))
        d = set_hazard(d, severity="1", probability="1")  # region A
        self.assertNotIn("RFL010", rules_of(d))

    def test_rfl011_orphan_control(self):
        d = set_hazard(data(), control_ids=[], residual_severity="", residual_probability="")
        self.assertIn(("controls", "RC-1", "RFL011"), hits(d))
        self.assertNotIn("RFL011", rules_of(data()))

    def test_rfl012_control_without_requirements(self):
        d = data()
        d["controls"][0]["requirement_ids"] = []
        found = rules_of(d)
        self.assertIn("RFL012", found)
        self.assertNotIn("RFL021", found)  # RFL012 already reports it
        self.assertNotIn("RFL012", rules_of(data()))

    def test_rfl013_linked_requirement_without_tests(self):
        d = data()
        d["requirements"][0]["test_ids"] = []
        self.assertIn(("requirements", "REQ-1", "RFL013"), hits(d))
        self.assertNotIn("RFL013", rules_of(data()))

    def test_rfl014_orphan_test(self):
        d = data()
        d["tests"].append(dict(d["tests"][0], test_id="TST-2"))
        self.assertIn(("tests", "TST-2", "RFL014"), hits(d))
        self.assertNotIn("RFL014", rules_of(data()))

    def test_rfl015_unlinked_requirement(self):
        d = data()
        d["requirements"].append({"req_id": "REQ-2", "text": "Gray case", "test_ids": ["TST-1"]})
        found = hits(d)
        self.assertIn(("requirements", "REQ-2", "RFL015"), found)
        self.assertEqual({r for _, _, r in found}, {"RFL015"})
        self.assertNotIn("RFL015", rules_of(data()))

    def test_rfl020_failed_control(self):
        d = data()
        d["tests"][0]["result"] = "fail"
        self.assertIn(("controls", "RC-1", "RFL020"), hits(d))
        self.assertNotIn("RFL020", rules_of(data()))

    def test_rfl021_open_control(self):
        d = data()
        d["tests"][0]["result"] = "not_run"
        self.assertIn(("controls", "RC-1", "RFL021"), hits(d))
        self.assertNotIn("RFL021", rules_of(data()))

    def test_rfl022_not_implemented_with_residual(self):
        d = data()
        d["controls"][0]["implemented"] = "N"
        self.assertIn(("controls", "RC-1", "RFL022"), hits(d))
        d = set_hazard(d, residual_severity="", residual_probability="")
        self.assertNotIn("RFL022", rules_of(d))

    def test_rfl023_pass_without_date_or_report(self):
        for col in ("date", "report_ref"):
            d = data()
            d["tests"][0][col] = ""
            self.assertIn(("tests", "TST-1", "RFL023"), hits(d))
        d = data()
        d["tests"][0].update(result="not_run", date="")
        self.assertNotIn("RFL023", rules_of(d))

    def test_rfl030_controls_without_residual(self):
        d = set_hazard(data(), residual_probability="")
        self.assertIn(("hazards", "HAZ-1", "RFL030"), hits(d))
        self.assertNotIn("RFL030", rules_of(data()))

    def test_rfl031_residual_u_without_benefit_risk(self):
        d = set_hazard(data(), severity="5", probability="5", residual_severity="5", residual_probability="5")
        self.assertIn(("hazards", "HAZ-1", "RFL031"), hits(d))
        self.assertNotIn("RFL031", rules_of(set_hazard(d, benefit_risk_ref="BR-1")))

    def test_rfl032_residual_r_without_benefit_risk(self):
        d = set_hazard(data(), residual_probability="3")  # S3 P3 = R
        self.assertIn(("hazards", "HAZ-1", "RFL032"), hits(d))
        self.assertNotIn("RFL032", rules_of(set_hazard(d, benefit_risk_ref="BR-1")))

    def test_rfl033_residual_higher_than_initial(self):
        self.assertIn("RFL033", rules_of(set_hazard(data(), residual_severity="4")))
        self.assertIn("RFL033", rules_of(set_hazard(data(), residual_probability="4")))
        self.assertNotIn("RFL033", rules_of(set_hazard(data(), residual_severity="2")))

    def test_rfl034_severity_down_by_information_only(self):
        d = set_hazard(data(), residual_severity="2")
        d["controls"][0]["option"] = "information"
        self.assertIn(("hazards", "HAZ-1", "RFL034"), hits(d))
        d["controls"][0]["option"] = "design"
        self.assertNotIn("RFL034", rules_of(d))

    def test_rfl035_initial_u_information_only(self):
        d = set_hazard(data(), severity="4", probability="4")  # U
        d["controls"][0]["option"] = "information"
        self.assertIn(("hazards", "HAZ-1", "RFL035"), hits(d))
        d["controls"][0]["option"] = "protective"
        self.assertNotIn("RFL035", rules_of(d))

    def test_rfl036_verified_but_residual_u(self):
        d = set_hazard(data(), severity="5", probability="5", residual_severity="5",
                       residual_probability="5", benefit_risk_ref="BR-1")
        self.assertIn(("hazards", "HAZ-1", "RFL036"), hits(d))
        d["tests"][0]["result"] = "not_run"
        self.assertNotIn("RFL036", rules_of(d))


if __name__ == "__main__":
    unittest.main()
