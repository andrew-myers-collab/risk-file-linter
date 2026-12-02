import unittest

from rfl.model import load_folder, load_json
from rfl.policy import load_policy
from rfl.rules import lint
from tests.helpers import SAMPLES

# Every planted finding in samples/demo-warmer, in output order.
EXPECTED = [
    ("hazards", "HAZ-003", "RFL010", "ERROR"),
    ("hazards", "HAZ-006", "RFL031", "ERROR"),
    ("hazards", "HAZ-007", "RFL033", "ERROR"),
    ("hazards", "HAZ-008", "RFL034", "WARN"),
    ("hazards", "HAZ-008", "RFL035", "WARN"),
    ("hazards", "HAZ-009", "RFL002", "ERROR"),
    ("controls", "RC-004", "RFL020", "ERROR"),
    ("controls", "RC-005", "RFL021", "WARN"),
    ("controls", "RC-007", "RFL011", "WARN"),
    ("controls", "RC-008", "RFL012", "ERROR"),
    ("requirements", "REQ-011", "RFL013", "ERROR"),
    ("requirements", "REQ-018", "RFL015", "INFO"),
    ("tests", "TST-012", "RFL023", "WARN"),
    ("tests", "TST-019", "RFL014", "WARN"),
]


class SamplesTest(unittest.TestCase):
    def test_planted_findings_and_nothing_else(self):
        folder = SAMPLES / "demo-warmer"
        csv_found = lint(load_folder(folder), load_policy(folder / "policy.json"))
        json_found = lint(load_json(SAMPLES / "demo-warmer.json"), load_policy(SAMPLES / "policy.json"))
        self.assertEqual([tuple(f)[:4] for f in csv_found], EXPECTED)
        self.assertEqual(csv_found, json_found)
        ids = {f.id for f in csv_found}
        self.assertFalse(ids & {"HAZ-001", "HAZ-002", "RC-001", "RC-002", "RC-003", "REQ-001",
                                "REQ-002", "REQ-003", "REQ-008", "TST-001", "TST-002", "TST-003",
                                "TST-008"})


if __name__ == "__main__":
    unittest.main()
