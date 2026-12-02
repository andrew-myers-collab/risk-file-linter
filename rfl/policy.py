"""Risk policy: severity and probability levels plus the acceptability matrix.

The policy belongs to the user. The tool never invents one and never multiplies
severity by probability. A region comes only from a matrix lookup.
"""

import json
from pathlib import Path

from rfl.errors import UsageError

REGIONS = "ARU"
# Order of regions: A < R < U.
REGION_RANK = {r: i for i, r in enumerate(REGIONS)}


class Policy:
    """A validated risk policy."""

    def __init__(self, severity_levels, probability_levels, matrix):
        self.severity_levels = severity_levels
        self.probability_levels = probability_levels
        self.matrix = matrix

    def region(self, severity, probability):
        """Return the region for severity s and probability p: matrix[s-1][p-1]."""
        if not (1 <= severity <= self.severity_levels):
            raise ValueError(f"severity {severity} out of range 1..{self.severity_levels}")
        if not (1 <= probability <= self.probability_levels):
            raise ValueError(f"probability {probability} out of range 1..{self.probability_levels}")
        return self.matrix[severity - 1][probability - 1]


def _level(data, key):
    value = data.get(key)
    # bool is a subclass of int; reject it on purpose.
    if not isinstance(value, int) or isinstance(value, bool) or value < 1:
        raise UsageError(f"policy: '{key}' must be an integer of 1 or more")
    return value


def parse_policy(data):
    """Validate a policy dict and return a Policy. Raise UsageError when it is bad."""
    if not isinstance(data, dict):
        raise UsageError("policy: top level must be a JSON object")
    sev = _level(data, "severity_levels")
    prob = _level(data, "probability_levels")
    matrix = data.get("matrix")
    if not isinstance(matrix, list) or not all(isinstance(row, str) for row in matrix):
        raise UsageError("policy: 'matrix' must be a list of strings")
    if len(matrix) != sev:
        raise UsageError(f"policy: matrix has {len(matrix)} rows, severity_levels is {sev}")
    for i, row in enumerate(matrix, start=1):
        if len(row) != prob:
            raise UsageError(f"policy: matrix row {i} has {len(row)} cells, probability_levels is {prob}")
        bad = sorted(set(row) - set(REGIONS))
        if bad:
            raise UsageError(f"policy: matrix row {i} has letter(s) {''.join(bad)}; use only A, R, U")
    return Policy(sev, prob, list(matrix))


def load_policy(path):
    """Read and validate a policy file."""
    path = Path(path)
    if not path.is_file():
        raise UsageError(f"policy file not found: {path}")
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError) as exc:
        raise UsageError(f"policy: cannot read {path}: {exc}") from exc
    return parse_policy(data)


def default_policy_path(input_path):
    """Default policy: policy.json in the input folder, or next to the JSON input file."""
    p = Path(input_path)
    folder = p if p.is_dir() else p.parent
    return folder / "policy.json"
