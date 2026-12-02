"""Render findings, trace rows, and the summary as text, JSON, CSV, or Markdown."""

import csv
import io
import json

from rfl.rules import OPTIONS, count_severities

FINDING_COLUMNS = ("table", "id", "rule", "severity", "message")


def _csv(columns, rows):
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(columns)
    for row in rows:
        writer.writerow([row[c] for c in columns])
    return buf.getvalue().rstrip("\n")


def _md_cell(value):
    return str(value).replace("|", "\\|")


def _markdown(columns, rows):
    lines = ["| " + " | ".join(columns) + " |", "|" + "---|" * len(columns)]
    for row in rows:
        lines.append("| " + " | ".join(_md_cell(row[c]) for c in columns) + " |")
    return "\n".join(lines)


def _aligned(columns, rows):
    widths = [max([len(c)] + [len(str(r[c])) for r in rows]) for c in columns]
    lines = ["  ".join(c.ljust(w) for c, w in zip(columns, widths)).rstrip()]
    for row in rows:
        lines.append("  ".join(str(row[c]).ljust(w) for c, w in zip(columns, widths)).rstrip())
    return "\n".join(lines)


def table(columns, rows, fmt):
    """Render a list of row dicts in one of the four formats."""
    if fmt == "json":
        return json.dumps([{c: r[c] for c in columns} for r in rows], indent=2)
    if fmt == "csv":
        return _csv(columns, rows)
    if fmt == "md":
        return _markdown(columns, rows)
    return _aligned(columns, rows)


def finding_line(f):
    """Text line: <table>:<id>: <RULE> <SEVERITY> <message>."""
    return f"{f.table}:{f.id}: {f.rule} {f.severity} {f.message}"


def findings(items, fmt, header=None):
    """Render lint findings."""
    counts = count_severities(items)
    if fmt == "json":
        data = {"findings": [f._asdict() for f in items], "summary": counts}
        return json.dumps(data, indent=2)
    rows = [f._asdict() for f in items]
    if fmt == "csv":
        return _csv(FINDING_COLUMNS, rows)
    if fmt == "md":
        return _markdown(FINDING_COLUMNS, rows)
    lines = [header] if header else []
    lines += [finding_line(f) for f in items]
    lines.append(f"{counts['ERROR']} ERROR, {counts['WARN']} WARN, {counts['INFO']} INFO")
    return "\n".join(lines)


def _summary_rows(data):
    rows = [{"count": name, **data[name]} for name in ("initial", "residual")]
    opts = [{"option": o, "controls": data["options"][o]} for o in OPTIONS]
    return rows, opts


def summary(data, fmt):
    """Render the region and option counts."""
    if fmt == "json":
        return json.dumps(data, indent=2)
    rows, opts = _summary_rows(data)
    if fmt == "csv":
        # One long table: group, key, count.
        lines = ["group,key,count"]
        for group in ("initial", "residual", "options"):
            lines += [f"{group},{k},{v}" for k, v in data[group].items()]
        return "\n".join(lines)
    if fmt == "md":
        return (_markdown(("count", "A", "R", "U"), rows) + "\n\n"
                + _markdown(("option", "controls"), opts))
    lines = ["Regions".ljust(8) + "".join(r.rjust(4) for r in "ARU")]
    for r in rows:
        lines.append(r["count"].ljust(8) + "".join(str(r[k]).rjust(4) for k in "ARU"))
    lines.append("")
    lines.append("Controls by option")
    for o in opts:
        lines.append(o["option"].ljust(12) + str(o["controls"]).rjust(4))
    return "\n".join(lines)
