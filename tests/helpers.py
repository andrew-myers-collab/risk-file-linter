"""Shared test data: a small clean risk file and the example policy."""

import copy
from pathlib import Path

from rfl.model import from_dict
from rfl.policy import parse_policy
from rfl.rules import lint

ROOT = Path(__file__).resolve().parent.parent
SAMPLES = ROOT / "samples"

POLICY_DATA = {"severity_levels": 5, "probability_levels": 5,
               "matrix": ["AAARR", "AARRU", "ARRUU", "RRUUU", "RUUUU"]}
POLICY = parse_policy(POLICY_DATA)

CLEAN = {
    "hazards": [{
        "hazard_id": "HAZ-1", "hazard": "Heat", "hazardous_situation": "Long contact", "harm": "Burn",
        "severity": "3", "probability": "3", "control_ids": ["RC-1"],
        "residual_severity": "3", "residual_probability": "1", "benefit_risk_ref": "",
    }],
    "controls": [{
        "control_id": "RC-1", "description": "Thermostat", "option": "design",
        "requirement_ids": ["REQ-1"], "implemented": "Y",
    }],
    "requirements": [{"req_id": "REQ-1", "text": "Max 44 C", "test_ids": ["TST-1"]}],
    "tests": [{"test_id": "TST-1", "title": "Heat test", "result": "pass",
               "date": "2026-01-01", "report_ref": "VR-1"}],
}


def data():
    """Return a fresh copy of the clean file as a dict."""
    return copy.deepcopy(CLEAN)


def hits(d, policy=POLICY):
    """Lint a dict and return the set of (table, id, rule)."""
    return {(f.table, f.id, f.rule) for f in lint(from_dict(d), policy)}


def rules_of(d, policy=POLICY):
    """Lint a dict and return the set of rule IDs."""
    return {r for _, _, r in hits(d, policy)}
