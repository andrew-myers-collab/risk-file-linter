import unittest

from rfl.model import from_dict
from rfl.rules import RiskFile
from tests.helpers import POLICY, data, rules_of


def state(d):
    rf = RiskFile(from_dict(d), POLICY)
    return rf.control_state(rf.index["controls"]["RC-1"])


class StateTest(unittest.TestCase):
    def test_verified(self):
        d = data()
        d["requirements"][0]["test_ids"] = ["TST-1", "TST-2"]
        d["tests"].append(dict(d["tests"][0], test_id="TST-2"))
        self.assertEqual(state(d)[0], "verified")

    def test_failed(self):
        d = data()
        d["requirements"][0]["test_ids"] = ["TST-1", "TST-2"]
        d["tests"].append(dict(d["tests"][0], test_id="TST-2", result="fail"))
        st, failed, _, _ = state(d)
        self.assertEqual((st, failed), ("failed", ["TST-2"]))

    def test_open(self):
        d = data()
        d["tests"][0]["result"] = "not_run"
        st, _, not_run, _ = state(d)
        self.assertEqual((st, not_run), ("open", ["TST-1"]))

    def test_requirement_without_test_is_open_plus_rfl013(self):
        d = data()
        d["controls"][0]["requirement_ids"] = ["REQ-1", "REQ-2"]
        d["requirements"].append({"req_id": "REQ-2", "text": "Light", "test_ids": []})
        st, _, _, no_tests = state(d)
        self.assertEqual((st, no_tests), ("open", ["REQ-2"]))
        self.assertIn("RFL013", rules_of(d))


if __name__ == "__main__":
    unittest.main()
