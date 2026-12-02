import contextlib
import copy
import io
import json
import tempfile
import unittest
from pathlib import Path

from rfl.cli import main
from rfl.errors import UsageError
from rfl.policy import parse_policy
from tests.helpers import POLICY, POLICY_DATA, SAMPLES, data, rules_of


def bad(**changes):
    d = copy.deepcopy(POLICY_DATA)
    d.update(changes)
    return d


class PolicyTest(unittest.TestCase):
    def test_region_corners(self):
        self.assertEqual(POLICY.region(1, 1), "A")
        self.assertEqual(POLICY.region(1, 5), "R")
        self.assertEqual(POLICY.region(5, 1), "R")
        self.assertEqual(POLICY.region(5, 5), "U")
        self.assertEqual(POLICY.region(3, 4), "U")

    def test_bad_row_count_exit_2(self):
        with self.assertRaises(UsageError):
            parse_policy(bad(matrix=POLICY_DATA["matrix"][:4]))
        with tempfile.TemporaryDirectory() as tmp:
            pol = Path(tmp) / "p.json"
            pol.write_text(json.dumps(bad(matrix=POLICY_DATA["matrix"][:4])), encoding="utf-8")
            with contextlib.redirect_stderr(io.StringIO()):
                code = main(["lint", str(SAMPLES / "demo-warmer"), "--policy", str(pol)])
        self.assertEqual(code, 2)

    def test_bad_row_length(self):
        with self.assertRaises(UsageError):
            parse_policy(bad(matrix=["AAAR", "AARRU", "ARRUU", "RRUUU", "RUUUU"]))

    def test_bad_letter(self):
        with self.assertRaises(UsageError):
            parse_policy(bad(matrix=["AAARX", "AARRU", "ARRUU", "RRUUU", "RUUUU"]))
        with self.assertRaises(UsageError):
            parse_policy(bad(severity_levels=0))

    def test_level_bounds(self):
        with self.assertRaises(ValueError):
            POLICY.region(0, 1)
        with self.assertRaises(ValueError):
            POLICY.region(1, 6)
        d = data()
        d["hazards"][0]["severity"] = "6"
        self.assertIn("RFL004", rules_of(d))
        d["hazards"][0]["severity"] = "5"
        self.assertNotIn("RFL004", rules_of(d))


if __name__ == "__main__":
    unittest.main()
