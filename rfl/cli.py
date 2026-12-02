"""Command line: python -m rfl <lint|trace|summary|sample-data|demo>."""

import argparse
import shutil
import sys
from pathlib import Path

from rfl import report, rules
from rfl.errors import UsageError
from rfl.model import counts_line, load_path
from rfl.policy import default_policy_path, load_policy

FORMATS = ("text", "json", "csv", "md")
SAMPLES = Path(__file__).resolve().parent.parent / "samples"
DEMO_TRACE_ROWS = 8


def build_parser():
    # Global options work before or after the command. The copy on each
    # command uses SUPPRESS so it does not hide a value given before the command.
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--format", choices=FORMATS, default=argparse.SUPPRESS,
                        help="output format (default text)")
    common.add_argument("--policy", default=argparse.SUPPRESS,
                        help="policy JSON file (default policy.json in the input folder)")

    parser = argparse.ArgumentParser(
        prog="rfl", description="Lint the trace of a risk management file.")
    parser.add_argument("--format", choices=FORMATS, default="text", help="output format (default text)")
    parser.add_argument("--policy", default=None,
                        help="policy JSON file (default policy.json in the input folder)")
    sub = parser.add_subparsers(dest="command", required=True)
    for name, text in (
        ("lint", "check the file against all rules"),
        ("trace", "print one row per hazard-control-requirement-test path"),
        ("summary", "count hazards per region and controls per option"),
    ):
        p = sub.add_parser(name, parents=[common], help=text)
        p.add_argument("path", help="folder with the four CSV files, or one .json file")
    p = sub.add_parser("sample-data", parents=[common], help="write the synthetic sample files")
    p.add_argument("--out", required=True, help="output folder")
    sub.add_parser("demo", parents=[common], help="lint the sample and show the summary and trace")
    return parser


def _load(path, policy_file):
    model = load_path(path)
    policy = load_policy(policy_file or default_policy_path(path))
    return model, policy


def cmd_lint(args):
    model, policy = _load(args.path, args.policy)
    found = rules.lint(model, policy)
    print(report.findings(found, args.format, header=counts_line(model)))
    return 1 if any(f.severity == "ERROR" for f in found) else 0


def cmd_trace(args):
    model, policy = _load(args.path, args.policy)
    print(report.table(rules.TRACE_COLUMNS, rules.trace(model, policy), args.format))
    return 0


def cmd_summary(args):
    model, policy = _load(args.path, args.policy)
    print(report.summary(rules.summary(model, policy), args.format))
    return 0


def cmd_sample_data(args):
    out = Path(args.out)
    shutil.copytree(SAMPLES, out, dirs_exist_ok=True)
    print(f"wrote sample files to {out}")
    return 0


def cmd_demo(args):
    """Lint the sample, print the summary and the first trace rows. Exit 0 always."""
    path = SAMPLES / "demo-warmer"
    model, policy = _load(path, args.policy)
    found = rules.lint(model, policy)
    print(report.findings(found, "text", header=counts_line(model)))
    print()
    print(report.summary(rules.summary(model, policy), "text"))
    print()
    rows = rules.trace(model, policy)
    print(f"Trace (first {DEMO_TRACE_ROWS} of {len(rows)} rows)")
    print(report.table(rules.TRACE_COLUMNS, rows[:DEMO_TRACE_ROWS], "text"))
    return 0


COMMANDS = {
    "lint": cmd_lint,
    "trace": cmd_trace,
    "summary": cmd_summary,
    "sample-data": cmd_sample_data,
    "demo": cmd_demo,
}


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        return COMMANDS[args.command](args)
    except UsageError as exc:
        print(f"rfl: error: {exc}", file=sys.stderr)
        return 2
