# risk-file-linter (`rfl`)

[![ci](https://github.com/andrew-myers-collab/risk-file-linter/actions/workflows/ci.yml/badge.svg)](https://github.com/andrew-myers-collab/risk-file-linter/actions/workflows/ci.yml)

## Problem
In a risk management file, the chain hazard -> risk control -> requirement -> verification test breaks
quietly. A control has no requirement, a requirement has no test, a failed test sits behind a control that
looks "verified", or a residual risk is higher than the initial risk. Spreadsheet reviews miss these gaps.
`rfl` reads the file as four CSV tables or one JSON file, rebuilds the trace, and reports gaps, orphans,
unverified controls, and risk evaluation errors against your own risk policy.

## Quick start
Python 3.10 or later, standard library only. No install step.

```
python -m rfl demo                                   # lint the synthetic sample
python -m rfl lint samples/demo-warmer               # exit 1: the sample has planted errors
python -m rfl trace samples/demo-warmer --format md  # trace matrix as Markdown
python -m rfl summary samples/demo-warmer.json       # same file in JSON form
python -m rfl sample-data --out my-copy              # copy the sample files
python -m unittest discover -s tests -t .            # run the tests
```

Global options: `--format text|json|csv|md` (default `text`) and `--policy FILE` (default `policy.json` in
the input folder, or next to the JSON input file). They work before or after the command.

Exit codes: `0` no ERROR, `1` one or more ERROR, `2` usage error, missing file or column, or bad policy.

## Sample output (real)
`python -m rfl demo`:

```
Risk file: 12 hazards, 14 controls, 18 requirements, 20 tests
hazards:HAZ-003: RFL010 ERROR initial risk U (S4 P3) and no risk control
hazards:HAZ-006: RFL031 ERROR residual risk U (S4 P3) and no benefit-risk reference
hazards:HAZ-007: RFL033 ERROR residual probability 2 is higher than initial probability 1
hazards:HAZ-008: RFL034 WARN severity goes down from 4 to 3 with information-only controls
hazards:HAZ-008: RFL035 WARN initial risk U and all controls are 'information'; design and protective options come first
hazards:HAZ-009: RFL002 ERROR control_ids references missing control RC-099
controls:RC-004: RFL020 ERROR verification failed: TST-004
controls:RC-005: RFL021 WARN verification open: not_run TST-005; no tests for REQ-011
controls:RC-007: RFL011 WARN control is linked from no hazard (orphan)
controls:RC-008: RFL012 ERROR control has no requirement_ids
requirements:REQ-011: RFL013 ERROR linked requirement has no test_ids
requirements:REQ-018: RFL015 INFO requirement is linked from no control (listed for review)
tests:TST-012: RFL023 WARN test is pass but date is empty
tests:TST-019: RFL014 WARN test is referenced by no requirement (orphan)
7 ERROR, 6 WARN, 1 INFO

Regions    A   R   U
initial    3   5   4
residual   7   3   1

Controls by option
design         7
protective     4
information    3

Trace (first 8 of 21 rows)
hazard_id  initial_region  control_id  option       control_state  req_id   test_id  result   residual_region
HAZ-001    R               RC-001      design       verified       REQ-001  TST-001  pass     A
HAZ-001    R               RC-002      information  verified       REQ-002  TST-002  pass     A
HAZ-002    R               RC-003      design       verified       REQ-003  TST-003  pass     A
HAZ-002    R               RC-003      design       verified       REQ-008  TST-008  pass     A
HAZ-003    U
HAZ-004    R               RC-004      protective   failed         REQ-004  TST-004  fail     A
HAZ-005    A               RC-006      design       verified       REQ-006  TST-006  pass     A
HAZ-006    U               RC-005      design       open           REQ-005  TST-005  not_run  U
```

The demo always exits 0. `rfl lint` on the same sample exits 1.

## File format
A folder with four CSV files (UTF-8, a BOM is allowed, LF or CRLF line ends). A list cell uses `;` as the
separator; spaces around items are trimmed. IDs are case sensitive. An unknown or missing column stops the run
with exit 2.

| File | Columns |
|---|---|
| `hazards.csv` | `hazard_id, hazard, hazardous_situation, harm, severity, probability, control_ids, residual_severity, residual_probability, benefit_risk_ref` |
| `controls.csv` | `control_id, description, option (design\|protective\|information), requirement_ids, implemented (Y\|N)` |
| `requirements.csv` | `req_id, text, test_ids` |
| `tests.csv` | `test_id, title, result (pass\|fail\|not_run), date, report_ref` |

```
hazard_id,hazard,hazardous_situation,harm,severity,probability,control_ids,residual_severity,residual_probability,benefit_risk_ref
HAZ-001,Surface heat,User holds the DEMO warmer above 48 C for 10 min,Minor burn,3,3,RC-001;RC-002,3,1,
```

JSON form: one file `{"hazards":[...],"controls":[...],"requirements":[...],"tests":[...]}` with the same
field names. List fields are JSON arrays. Numbers and `null` are allowed in scalar fields.

Policy (`policy.json`): the levels and the acceptability matrix. `matrix[s-1][p-1]` is the region for
severity `s` and probability `p`. Row 1 is the lowest severity. `A` = acceptable, `R` = review (benefit-risk
analysis needed), `U` = not acceptable. A wrong row count, a wrong row length, or a letter other than A/R/U
stops the run with exit 2. Other keys (for example `note`) are ignored.

```json
{"note": "Example only. ...", "severity_levels": 5, "probability_levels": 5,
 "matrix": ["AAARR", "AARRU", "ARRUU", "RRUUU", "RUUUU"]}
```

The sample matrix is example data only. It is not an official or recommended matrix.

## Trace model
```
hazard ──control_ids──> control ──requirement_ids──> requirement ──test_ids──> test
 (severity, probability,  (option, implemented,        (text)                  (result, date,
  residual pair,           state: verified|failed|open)                          report_ref)
  benefit_risk_ref)
```

`trace` prints one row per hazard-control-requirement-test path, sorted by hazard, control, requirement, test.
A hazard with no control, a control with no requirement, or a requirement with no test gets one row with
blanks. A reference to a missing ID shows `missing`.

## Rules
Findings sort by table (hazards, controls, requirements, tests), then ID, then rule. Clause numbers refer to
ISO 14971:2019 topics; the tool does not quote or interpret the standard.

| ID | Sev | Fires when | Clause topic |
|---|---|---|---|
| RFL001 | ERROR | Duplicate ID within a table | file structure |
| RFL002 | ERROR | A reference points to a missing ID (one finding per bad reference) | file structure, 7.6 |
| RFL003 | ERROR | A required cell is empty | file structure |
| RFL004 | ERROR | Severity or probability not an integer 1..levels; bad `option`, `implemented`, or `result` | 4.2, 5 |
| RFL010 | ERROR | Initial region `R` or `U` and no controls | 6, 7.1 |
| RFL011 | WARN | Control linked from no hazard (orphan) | 7.6 |
| RFL012 | ERROR | Control has no `requirement_ids` | 7.2 |
| RFL013 | ERROR | Linked requirement has no `test_ids` | 7.2 |
| RFL014 | WARN | Test referenced by no requirement (orphan) | 7.2 |
| RFL015 | INFO | Requirement linked from no control (allowed; listed for review) | 7.2 |
| RFL020 | ERROR | Control state `failed` (names the failed tests) | 7.2 |
| RFL021 | WARN | Control state `open` (names `not_run` tests and requirements with no test) | 7.2 |
| RFL022 | ERROR | Control `implemented = N` while a hazard that uses it has residual values | 7.2 |
| RFL023 | WARN | Test `pass` with empty `date` or `report_ref` | 7.2 |
| RFL030 | ERROR | Hazard has controls but no residual severity or probability | 7.3 |
| RFL031 | ERROR | Residual region `U` and `benefit_risk_ref` empty | 7.3, 7.4 |
| RFL032 | WARN | Residual region `R` and `benefit_risk_ref` empty | 7.4 |
| RFL033 | ERROR | Residual severity or probability higher than the initial value | 7.3 |
| RFL034 | WARN | Residual severity lower than initial and every control is `information` | 7.1, 7.3 |
| RFL035 | WARN | Initial region `U` and every control is `information` | 7.1 |
| RFL036 | WARN | All controls of the hazard are `verified` and residual region is still `U` | 7.3 |

Interpretation notes:
- RFL003 does not check the list cells. RFL010 reports an empty `control_ids` and RFL012 reports an empty
  `requirement_ids`, with a more exact message.
- A control with no requirement has state `open`. RFL012 reports it, so RFL021 does not fire a second time.
- A hazard with a bad reference still runs the other rules with its good references.
- When an ID repeats, RFL001 reports it and the first row is used for lookups.

## Control states
- `verified`: every linked requirement has at least one test, and every one of those tests is `pass`.
- `failed`: any of those tests is `fail`.
- `open`: all other cases (a `not_run` test, a requirement with no test, or no requirement).

## What it does not check
- The acceptability criteria. The policy file holds them; the tool only looks them up.
- The overall residual risk evaluation, the risk management report, and production and post-production
  information.
- FMEA scoring. The tool never computes an RPN or any severity x probability product. A region comes only
  from the matrix.
- Spreadsheet files (.xlsx). Export to CSV first. The tool never edits the input file.

## Limits
- The policy is yours; the standard sets no matrix. The sample matrix is example data only.
- No conformity claim: the tool checks the structure and trace of the file, not the quality of the analysis.
- Severity and probability are integer levels. Free-text or range values are reported as RFL004.

## Design notes
- Standard library only (`csv`, `json`, `argparse`). No network code.
- `rfl/model.py` loads CSV or JSON into one model; `rfl/policy.py` validates the policy; `rfl/rules.py` holds
  the rules, the control state, the trace, and the summary; `rfl/report.py` renders the four output formats.
- CSV and JSON load into the same model, and a test checks that both sample forms give the same findings.

## References
- ISO 14971:2019, Medical devices - Application of risk management to medical devices, 3rd edition
  (December 2019; listed by ISO as confirmed in 2025). Clause topics used: 4.2 policy for risk acceptability,
  5 risk analysis, 6 risk evaluation, 7.1 risk control option analysis, 7.2 implementation and verification,
  7.3 residual risk evaluation, 7.4 benefit-risk analysis, 7.6 completeness of risk control.
- ISO/TR 24971:2020 (confirmed 2025 per a standards retailer; not re-checked on iso.org): background for the
  example matrix only.
- 21 CFR Part 820 (QMSR, effective 2 Feb 2026) incorporates ISO 13485:2016 (clause 7.1 risk management).
  Background only.

## Synthetic data
All data in this repository is synthetic. The "DEMO hand warmer" is fictional; IDs such as `HAZ-001`,
`VR-DEMO-001`, and `BR-DEMO-01` are invented.

## License
MIT. See [LICENSE](LICENSE).
