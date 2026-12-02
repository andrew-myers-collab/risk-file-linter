import json
import shutil
import tempfile
import unittest
from pathlib import Path

from rfl.errors import UsageError
from rfl.model import from_dict, load_folder, load_json, split_list
from tests.helpers import SAMPLES, data


def copy_sample(tmp):
    dst = Path(tmp) / "rf"
    shutil.copytree(SAMPLES / "demo-warmer", dst)
    return dst


class LoadTest(unittest.TestCase):
    def test_csv_lists_with_semicolons_and_spaces(self):
        self.assertEqual(split_list(" RC-1 ;RC-2;  ; RC-3 "), ["RC-1", "RC-2", "RC-3"])
        model = load_folder(SAMPLES / "demo-warmer")
        haz9 = next(h for h in model["hazards"] if h["hazard_id"] == "HAZ-009")
        self.assertEqual(haz9["control_ids"], ["RC-011", "RC-099"])

    def test_json_arrays(self):
        d = data()
        d["hazards"][0]["control_ids"] = [" RC-1 ", "", "RC-2"]
        d["hazards"][0]["severity"] = 3
        d["hazards"][0]["benefit_risk_ref"] = None
        h = from_dict(d)["hazards"][0]
        self.assertEqual(h["control_ids"], ["RC-1", "RC-2"])
        self.assertEqual(h["severity"], "3")
        self.assertEqual(h["benefit_risk_ref"], "")

    def test_csv_and_json_give_equal_models(self):
        self.assertEqual(load_folder(SAMPLES / "demo-warmer"), load_json(SAMPLES / "demo-warmer.json"))

    def test_unknown_column_exit_2(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = copy_sample(tmp)
            path = folder / "tests.csv"
            text = path.read_text(encoding="utf-8").replace("report_ref", "report_ref,owner", 1)
            path.write_text(text, encoding="utf-8")
            with self.assertRaises(UsageError):
                load_folder(folder)
        d = data()
        d["tests"][0]["owner"] = "x"
        with self.assertRaises(UsageError):
            from_dict(d)
        d = data()
        del d["tests"][0]["date"]
        with self.assertRaises(UsageError):
            from_dict(d)

    def test_bom_and_line_ends(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = copy_sample(tmp)
            expected = load_folder(SAMPLES / "demo-warmer")
            for name in ("hazards", "controls", "requirements", "tests"):
                path = folder / f"{name}.csv"
                text = path.read_bytes().decode("utf-8").replace("\r\n", "\n")
                # Write CRLF with a BOM; the result must be the same model.
                path.write_bytes(b"\xef\xbb\xbf" + text.replace("\n", "\r\n").encode("utf-8"))
            self.assertEqual(load_folder(folder), expected)
            for name in ("hazards", "controls", "requirements", "tests"):
                path = folder / f"{name}.csv"
                path.write_bytes(path.read_bytes().replace(b"\r\n", b"\n"))
            self.assertEqual(load_folder(folder), expected)
            raw = json.loads((SAMPLES / "demo-warmer.json").read_text(encoding="utf-8"))
            self.assertEqual(len(raw["hazards"]), 12)


if __name__ == "__main__":
    unittest.main()
