"""Lint rules, control verification state, trace rows, and region summary."""

from collections import Counter, namedtuple

from rfl.model import ID_FIELD, TABLES, row_id

Finding = namedtuple("Finding", "table id rule severity message")

SEVERITY = {
    "RFL001": "ERROR", "RFL002": "ERROR", "RFL003": "ERROR", "RFL004": "ERROR",
    "RFL010": "ERROR", "RFL011": "WARN", "RFL012": "ERROR", "RFL013": "ERROR",
    "RFL014": "WARN", "RFL015": "INFO",
    "RFL020": "ERROR", "RFL021": "WARN", "RFL022": "ERROR", "RFL023": "WARN",
    "RFL030": "ERROR", "RFL031": "ERROR", "RFL032": "WARN", "RFL033": "ERROR",
    "RFL034": "WARN", "RFL035": "WARN", "RFL036": "WARN",
}

OPTIONS = ("design", "protective", "information")
IMPLEMENTED = ("Y", "N")
RESULTS = ("pass", "fail", "not_run")

# Required cells (RFL003). List cells are not here: RFL010 and RFL012 cover an
# empty control list and an empty requirement list with a more exact message.
REQUIRED = {
    "hazards": ("hazard_id", "hazard", "hazardous_situation", "harm", "severity", "probability"),
    "controls": ("control_id", "description", "option", "implemented"),
    "requirements": ("req_id", "text"),
    "tests": ("test_id", "result"),
}

TRACE_COLUMNS = (
    "hazard_id", "initial_region", "control_id", "option", "control_state",
    "req_id", "test_id", "result", "residual_region",
)


def parse_level(cell, levels):
    """Return the cell as an integer 1..levels, or None."""
    if not cell.isdigit():
        return None
    value = int(cell)
    return value if 1 <= value <= levels else None


def unique(items):
    """Keep the first copy of each item, in order."""
    return list(dict.fromkeys(items))


class RiskFile:
    """The model plus indexes and derived values that the rules share."""

    def __init__(self, model, policy):
        self.model = model
        self.policy = policy
        # Index by ID. The first row wins when an ID repeats (RFL001 reports it).
        self.index = {}
        for table in TABLES:
            idx = {}
            for row in model[table]:
                key = row[ID_FIELD[table]]
                if key:
                    idx.setdefault(key, row)
            self.index[table] = idx
        self.linked_reqs = {r for c in model["controls"] for r in c["requirement_ids"]}
        self.used_controls = {c for h in model["hazards"] for c in h["control_ids"]}
        self.used_tests = {t for r in model["requirements"] for t in r["test_ids"]}

    def region(self, sev_cell, prob_cell):
        """Region for two cells, or None when a cell is not a valid level."""
        s = parse_level(sev_cell, self.policy.severity_levels)
        p = parse_level(prob_cell, self.policy.probability_levels)
        if s is None or p is None:
            return None
        return self.policy.region(s, p)

    def initial_region(self, hazard):
        return self.region(hazard["severity"], hazard["probability"])

    def residual_region(self, hazard):
        return self.region(hazard["residual_severity"], hazard["residual_probability"])

    def hazard_controls(self, hazard):
        """Controls of a hazard that exist. Missing references are skipped (rule 4)."""
        idx = self.index["controls"]
        return [idx[c] for c in unique(hazard["control_ids"]) if c in idx]

    def control_state(self, control):
        """Return (state, failed_test_ids, not_run_test_ids, reqs_without_tests).

        verified: every linked requirement has at least one test and every test is pass.
        failed: any of those tests is fail.
        open: all other cases, which include a control with no requirement.
        """
        reqs, tests = self.index["requirements"], self.index["tests"]
        failed, not_run, no_tests = [], [], []
        all_pass = True
        good_reqs = [reqs[r] for r in unique(control["requirement_ids"]) if r in reqs]
        if not good_reqs:
            all_pass = False
        for req in good_reqs:
            good_tests = [tests[t] for t in unique(req["test_ids"]) if t in tests]
            if not good_tests:
                no_tests.append(req["req_id"])
                all_pass = False
            for test in good_tests:
                if test["result"] == "fail":
                    failed.append(test["test_id"])
                elif test["result"] != "pass":
                    all_pass = False
                    if test["result"] == "not_run":
                        not_run.append(test["test_id"])
        if failed:
            state = "failed"
        elif all_pass:
            state = "verified"
        else:
            state = "open"
        return state, unique(failed), unique(not_run), no_tests


def lint(model, policy):
    """Run every rule and return the sorted findings."""
    rf = RiskFile(model, policy)
    found = []

    def add(table, row, rule, message):
        found.append(Finding(table, row_id(table, row), rule, SEVERITY[rule], message))

    _check_tables(rf, add)
    _check_hazards(rf, add)
    _check_controls(rf, add)
    _check_requirements(rf, add)
    _check_tests(rf, add)
    return sort_findings(found)


def sort_findings(findings):
    """Sort by table (hazards, controls, requirements, tests), then ID, then rule (rule 5)."""
    order = {t: i for i, t in enumerate(TABLES)}
    return sorted(findings, key=lambda f: (order[f.table], f.id, f.rule, f.message))


def _check_tables(rf, add):
    """RFL001 to RFL004: IDs, references, required cells, allowed values."""
    refs = {
        "hazards": ("control_ids", "controls", "control"),
        "controls": ("requirement_ids", "requirements", "requirement"),
        "requirements": ("test_ids", "tests", "test"),
    }
    for table in TABLES:
        rows = rf.model[table]
        id_field = ID_FIELD[table]
        counts = Counter(r[id_field] for r in rows if r[id_field])
        reported = set()
        for row in rows:
            key = row[id_field]
            if counts.get(key, 0) > 1 and key not in reported:
                reported.add(key)
                add(table, row, "RFL001", f"ID appears {counts[key]} times in {table}")
            if table in refs:
                field, target, noun = refs[table]
                for ref in row[field]:
                    if ref not in rf.index[target]:
                        add(table, row, "RFL002", f"{field} references missing {noun} {ref}")
            for col in REQUIRED[table]:
                if not row[col]:
                    add(table, row, "RFL003", f"required cell '{col}' is empty")
            _check_values(rf, table, row, add)


def _check_values(rf, table, row, add):
    """RFL004: levels and enumerated values."""
    pol = rf.policy
    if table == "hazards":
        for col, levels in (
            ("severity", pol.severity_levels), ("probability", pol.probability_levels),
            ("residual_severity", pol.severity_levels), ("residual_probability", pol.probability_levels),
        ):
            if row[col] and parse_level(row[col], levels) is None:
                add(table, row, "RFL004", f"{col} '{row[col]}' is not an integer 1..{levels}")
    allowed = {
        "controls": (("option", OPTIONS), ("implemented", IMPLEMENTED)),
        "tests": (("result", RESULTS),),
    }.get(table, ())
    for col, values in allowed:
        if row[col] and row[col] not in values:
            add(table, row, "RFL004", f"{col} '{row[col]}' is not one of {'|'.join(values)}")


def _check_hazards(rf, add):
    """RFL010 and RFL030 to RFL036."""
    for h in rf.model["hazards"]:
        if not h["hazard_id"]:
            continue
        init = rf.initial_region(h)
        res = rf.residual_region(h)
        controls = rf.hazard_controls(h)
        all_info = bool(controls) and all(c["option"] == "information" for c in controls)
        s0 = parse_level(h["severity"], rf.policy.severity_levels)
        p0 = parse_level(h["probability"], rf.policy.probability_levels)
        s1 = parse_level(h["residual_severity"], rf.policy.severity_levels)
        p1 = parse_level(h["residual_probability"], rf.policy.probability_levels)

        if init in ("R", "U") and not h["control_ids"]:
            add("hazards", h, "RFL010", f"initial risk {init} (S{s0} P{p0}) and no risk control")
        if h["control_ids"] and not (h["residual_severity"] and h["residual_probability"]):
            add("hazards", h, "RFL030", "hazard has risk controls but no residual severity or probability")
        if res == "U" and not h["benefit_risk_ref"]:
            add("hazards", h, "RFL031", f"residual risk U (S{s1} P{p1}) and no benefit-risk reference")
        if res == "R" and not h["benefit_risk_ref"]:
            add("hazards", h, "RFL032", f"residual risk R (S{s1} P{p1}) and no benefit-risk reference")
        if None not in (s0, s1) and s1 > s0:
            add("hazards", h, "RFL033", f"residual severity {s1} is higher than initial severity {s0}")
        elif None not in (p0, p1) and p1 > p0:
            add("hazards", h, "RFL033", f"residual probability {p1} is higher than initial probability {p0}")
        if None not in (s0, s1) and s1 < s0 and all_info:
            add("hazards", h, "RFL034",
                f"severity goes down from {s0} to {s1} with information-only controls")
        if init == "U" and all_info:
            add("hazards", h, "RFL035",
                "initial risk U and all controls are 'information'; design and protective options come first")
        if controls and res == "U" and all(rf.control_state(c)[0] == "verified" for c in controls):
            add("hazards", h, "RFL036",
                "all controls are verified but residual risk is still U; check the evaluation")


def _check_controls(rf, add):
    """RFL011, RFL012, and RFL020 to RFL022."""
    with_residual = {
        c for h in rf.model["hazards"]
        if h["residual_severity"] or h["residual_probability"]
        for c in h["control_ids"]
    }
    for c in rf.model["controls"]:
        cid = c["control_id"]
        if not cid:
            continue
        if cid not in rf.used_controls:
            add("controls", c, "RFL011", "control is linked from no hazard (orphan)")
        if not c["requirement_ids"]:
            add("controls", c, "RFL012", "control has no requirement_ids")
        state, failed, not_run, no_tests = rf.control_state(c)
        if state == "failed":
            add("controls", c, "RFL020", f"verification failed: {', '.join(failed)}")
        # A control with no requirements is open, but RFL012 already reports it.
        if state == "open" and c["requirement_ids"]:
            parts = []
            if not_run:
                parts.append("not_run " + ", ".join(not_run))
            if no_tests:
                parts.append("no tests for " + ", ".join(no_tests))
            add("controls", c, "RFL021", "verification open: " + ("; ".join(parts) or "no passed tests"))
        if c["implemented"] == "N" and cid in with_residual:
            add("controls", c, "RFL022", "control is not implemented but a hazard that uses it has residual values")


def _check_requirements(rf, add):
    """RFL013 and RFL015."""
    for r in rf.model["requirements"]:
        if not r["req_id"]:
            continue
        if r["req_id"] in rf.linked_reqs:
            if not r["test_ids"]:
                add("requirements", r, "RFL013", "linked requirement has no test_ids")
        else:
            add("requirements", r, "RFL015", "requirement is linked from no control (listed for review)")


def _check_tests(rf, add):
    """RFL014 and RFL023."""
    for t in rf.model["tests"]:
        if not t["test_id"]:
            continue
        if t["test_id"] not in rf.used_tests:
            add("tests", t, "RFL014", "test is referenced by no requirement (orphan)")
        if t["result"] == "pass":
            empty = [col for col in ("date", "report_ref") if not t[col]]
            if empty:
                add("tests", t, "RFL023", f"test is pass but {' and '.join(empty)} is empty")


def count_severities(findings):
    """Return {"ERROR": n, "WARN": n, "INFO": n}."""
    counts = Counter(f.severity for f in findings)
    return {s: counts.get(s, 0) for s in ("ERROR", "WARN", "INFO")}


def trace(model, policy):
    """One row per hazard-control-requirement-test path, sorted (rule 6).

    A hazard with no control, a control with no requirement, or a requirement with
    no test gets one row with blanks. A reference to a missing ID shows 'missing'.
    """
    rf = RiskFile(model, policy)
    ctrls, reqs, tests = rf.index["controls"], rf.index["requirements"], rf.index["tests"]
    rows = []
    for h in model["hazards"]:
        if not h["hazard_id"]:
            continue
        base = {
            "hazard_id": h["hazard_id"],
            "initial_region": rf.initial_region(h) or "",
            "residual_region": rf.residual_region(h) or "",
        }

        def emit(control_id="", option="", state="", req_id="", test_id="", result=""):
            rows.append(dict(base, control_id=control_id, option=option, control_state=state,
                             req_id=req_id, test_id=test_id, result=result))

        if not h["control_ids"]:
            emit()
        for cid in unique(h["control_ids"]):
            c = ctrls.get(cid)
            if c is None:
                emit(cid, state="missing")
                continue
            state = rf.control_state(c)[0]
            if not c["requirement_ids"]:
                emit(cid, c["option"], state)
            for rid in unique(c["requirement_ids"]):
                r = reqs.get(rid)
                test_ids = unique(r["test_ids"]) if r else []
                if not test_ids:
                    emit(cid, c["option"], state, rid)
                for tid in test_ids:
                    t = tests.get(tid)
                    emit(cid, c["option"], state, rid, tid, t["result"] if t else "missing")
    rows.sort(key=lambda r: (r["hazard_id"], r["control_id"], r["req_id"], r["test_id"]))
    return [{col: r[col] for col in TRACE_COLUMNS} for r in rows]


def summary(model, policy):
    """Count hazards per region before and after controls, and controls per option."""
    rf = RiskFile(model, policy)
    initial = dict.fromkeys("ARU", 0)
    residual = dict.fromkeys("ARU", 0)
    for h in model["hazards"]:
        init = rf.initial_region(h)
        if init:
            initial[init] += 1
        res = rf.residual_region(h)  # only hazards with valid residual values
        if res:
            residual[res] += 1
    options = dict.fromkeys(OPTIONS, 0)
    for c in model["controls"]:
        if c["option"] in options:
            options[c["option"]] += 1
    return {"initial": initial, "residual": residual, "options": options}
