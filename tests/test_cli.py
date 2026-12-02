import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from rfl.cli import main
from tests.helpers import POLICY_DATA, SAMPLES, data


def run(argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(argv)
    return code, out.getvalue(), err.getvalue()


class CliTest(unittest.TestCase):
    def test_exit_0_clean_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "rf.json").write_text(json.dumps(data()), encoding="utf-8")
            (Path(tmp) / "policy.json").write_text(json.dumps(POLICY_DATA), encoding="utf-8")
            code, out, _ = run(["lint", str(Path(tmp) / "rf.json")])
        self.assertEqual(code, 0)
        self.assertIn("0 ERROR, 0 WARN, 0 INFO", out)

    def test_exit_1_sample_has_errors(self):
        for fmt_args in ([], ["--format", "json"]):
            code, out, _ = run(fmt_args + ["lint", str(SAMPLES / "demo-warmer")])
            self.assertEqual(code, 1)
        self.assertEqual(json.loads(out)["summary"]["ERROR"], 7)
        code, out, _ = run(["demo"])
        self.assertEqual(code, 0)
        self.assertIn("hazards:HAZ-003: RFL010 ERROR initial risk U (S4 P3) and no risk control", out)

    def test_exit_2_usage_errors(self):
        code, _, err = run(["lint", str(SAMPLES / "no-such-folder")])
        self.assertEqual(code, 2)
        self.assertIn("not found", err)
        with tempfile.TemporaryDirectory() as tmp:
            code, _, err = run(["trace", tmp])  # folder without CSV files
            self.assertEqual(code, 2)
            self.assertIn("missing file", err)
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as cm:
            main(["lint"])  # argparse: missing PATH
        self.assertEqual(cm.exception.code, 2)


if __name__ == "__main__":
    unittest.main()
