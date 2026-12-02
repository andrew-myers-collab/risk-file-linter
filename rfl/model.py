"""Load the risk file from four CSV tables or one JSON file into one model.

The model is a dict: table name -> list of row dicts. Every cell is a string,
except the list fields, which are lists of strings. Each row also has "_row",
the 1-based data row number, so a finding can point to a row with no ID.
"""

import csv
import json
from pathlib import Path

from rfl.errors import UsageError

TABLES = ("hazards", "controls", "requirements", "tests")

COLUMNS = {
    "hazards": (
        "hazard_id", "hazard", "hazardous_situation", "harm", "severity", "probability",
        "control_ids", "residual_severity", "residual_probability", "benefit_risk_ref",
    ),
    "controls": ("control_id", "description", "option", "requirement_ids", "implemented"),
    "requirements": ("req_id", "text", "test_ids"),
    "tests": ("test_id", "title", "result", "date", "report_ref"),
}

ID_FIELD = {
    "hazards": "hazard_id",
    "controls": "control_id",
    "requirements": "req_id",
    "tests": "test_id",
}

LIST_FIELDS = {"control_ids", "requirement_ids", "test_ids"}


def split_list(cell):
    """Split a cell on ';', trim spaces, and drop empty parts."""
    return [part.strip() for part in cell.split(";") if part.strip()]


def _scalar(value):
    if value is None:
        return ""
    if isinstance(value, bool):
        return "Y" if value else "N"
    return str(value).strip()


def _list(value):
    if value is None:
        return []
    if isinstance(value, list):
        return [_scalar(v) for v in value if _scalar(v)]
    return split_list(_scalar(value))


def normalize_rows(table, rows, source):
    """Check the columns of each row and convert the cells. Return the clean rows."""
    expected = COLUMNS[table]
    out = []
    for n, row in enumerate(rows, start=1):
        if not isinstance(row, dict):
            raise UsageError(f"{source}: row {n} is not an object")
        unknown = [k for k in row if k not in expected]
        if unknown:
            raise UsageError(f"{source}: unknown column(s): {', '.join(map(str, unknown))}")
        missing = [k for k in expected if k not in row]
        if missing:
            raise UsageError(f"{source}: missing column(s): {', '.join(missing)}")
        clean = {"_row": n}
        for key in expected:
            clean[key] = _list(row[key]) if key in LIST_FIELDS else _scalar(row[key])
        out.append(clean)
    return out


def read_csv_table(path, table):
    """Read one CSV table. Handle a UTF-8 BOM and LF or CRLF line ends."""
    if not path.is_file():
        raise UsageError(f"missing file: {path}")
    with open(path, encoding="utf-8-sig", newline="") as fh:
        reader = csv.reader(fh)
        header = next(reader, None)
        if header is None:
            raise UsageError(f"{path}: file is empty")
        header = [h.strip() for h in header]
        unknown = [h for h in header if h not in COLUMNS[table]]
        if unknown:
            raise UsageError(f"{path}: unknown column(s): {', '.join(unknown)}")
        missing = [c for c in COLUMNS[table] if c not in header]
        if missing:
            raise UsageError(f"{path}: missing column(s): {', '.join(missing)}")
        rows = []
        for line_no, cells in enumerate(reader, start=2):
            if not any(c.strip() for c in cells):
                continue  # skip blank lines
            if len(cells) > len(header):
                raise UsageError(f"{path}: line {line_no} has more cells than the header")
            cells = cells + [""] * (len(header) - len(cells))
            rows.append(dict(zip(header, cells)))
    return normalize_rows(table, rows, str(path))


def load_folder(folder):
    """Load the four CSV tables from a folder."""
    folder = Path(folder)
    return {t: read_csv_table(folder / f"{t}.csv", t) for t in TABLES}


def from_dict(data, source="input"):
    """Build a model from a dict with the four table lists (the JSON form)."""
    if not isinstance(data, dict):
        raise UsageError(f"{source}: top level must be a JSON object")
    unknown = [k for k in data if k not in TABLES]
    if unknown:
        raise UsageError(f"{source}: unknown table(s): {', '.join(unknown)}")
    model = {}
    for table in TABLES:
        rows = data.get(table)
        if not isinstance(rows, list):
            raise UsageError(f"{source}: '{table}' must be a list")
        model[table] = normalize_rows(table, rows, f"{source}:{table}")
    return model


def load_json(path):
    """Load the model from one JSON file."""
    path = Path(path)
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError) as exc:
        raise UsageError(f"cannot read {path}: {exc}") from exc
    return from_dict(data, str(path))


def load_path(path):
    """Load a folder of CSV files or one .json file."""
    p = Path(path)
    if p.is_dir():
        return load_folder(p)
    if p.is_file() and p.suffix.lower() == ".json":
        return load_json(p)
    if not p.exists():
        raise UsageError(f"path not found: {p}")
    raise UsageError(f"{p}: give a folder with the four CSV files or one .json file")


def row_id(table, row):
    """Return the ID of a row, or 'row N' when the ID cell is empty."""
    return row[ID_FIELD[table]] or f"row {row['_row']}"


def counts_line(model):
    """One line that counts the rows of each table."""
    return "Risk file: " + ", ".join(f"{len(model[t])} {t}" for t in TABLES)
