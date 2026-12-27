"""Read a saved EPA download into a simple list of records.

One record is one reported result: a pollutant, at one outfall, for one
monitoring period, for one kind of statistic. Nothing is filled in or corrected.
"""

import calendar
import csv
import datetime
import hashlib
import json
from pathlib import Path

import epa_fields


class RecordsProblem(Exception):
    """The records can't be used. The message says why in plain words."""


def read_date(text):
    """Read a date in any format EPA is known to use. Blank gives None."""
    text = (text or "").strip()
    if not text:
        return None
    for date_format in epa_fields.DATE_FORMATS:
        try:
            return datetime.datetime.strptime(text, date_format).date()
        except ValueError:
            pass
    raise RecordsProblem(f"The date {text!r} is not in a format this program knows.")


def period_start(period_end, months):
    """First day of a monitoring period, from its last day and its length in months.

    Example: a 3-month period ending 31 March starts on 1 January.
    Returns None when the length is not stated or the period does not end on the
    last day of a month, because then the start would be a guess.
    """
    if period_end is None or not str(months or "").strip().isdigit() or int(months) < 1:
        return None
    if period_end.day != calendar.monthrange(period_end.year, period_end.month)[1]:
        return None
    count = period_end.year * 12 + (period_end.month - 1) - (int(months) - 1)
    return datetime.date(count // 12, count % 12 + 1, 1)


def read_rows(path):
    """Read the CSV file and rename EPA's columns to ours."""
    text = Path(path).read_text(encoding="utf-8-sig", errors="replace")
    reader = csv.DictReader(text.splitlines())
    found = {(name or "").strip().lower(): name for name in reader.fieldnames or []}
    missing = [name for name in epa_fields.COLUMNS.values() if name not in found]
    if missing:
        raise RecordsProblem(
            f"{Path(path).name} does not have the expected columns. Missing: {', '.join(missing)}. "
            "EPA may have sent an error message, or its column names may differ from epa_fields.py.")
    rows = []
    for row in reader:
        record = {ours: (row[found[epas]] or "").strip()
                  for ours, epas in epa_fields.COLUMNS.items()}
        record["row"] = reader.line_num       # the line in the CSV file, for citations
        for name in ("limit_start", "limit_end", "period_end"):
            record[name] = read_date(record[name])
        record["period_start"] = period_start(record["period_end"], record["period_months"])
        rows.append(record)
    return rows


def identity(record):
    """What makes one reported result different from another."""
    return tuple(record[name] for name in (
        "permit_id", "outfall", "location", "parameter_code", "limit_set",
        "value_type", "basis", "period_end", "period_months"))


def merge_repeats(rows):
    """Join rows that repeat one result, so that it is not counted twice.

    EPA can list the same result once per violation code. If the repeats disagree
    on the value or the limit, the record is marked as conflicting, not chosen from.
    """
    merged = {}
    for row in rows:
        key = identity(row)
        code = row["violation_code"].upper()
        if key not in merged:
            merged[key] = dict(row, rows=[row["row"]], codes=[code] if code else [],
                               conflict=False)
            continue
        record = merged[key]
        record["rows"].append(row["row"])
        if code and code not in record["codes"]:
            record["codes"].append(code)
        same = all(row[name] == record[name] for name in
                   ("value", "unit", "qualifier", "limit", "limit_unit", "limit_qualifier"))
        record["conflict"] = record["conflict"] or not same
    return list(merged.values())


def load_manifest(folder):
    path = Path(folder) / "manifest.json"
    return json.loads(path.read_text()) if path.exists() else []


def read_results(folder, name):
    """The "Results" part of a saved JSON answer, or an empty dictionary."""
    try:
        return json.loads((Path(folder) / name).read_text(encoding="utf-8"))["Results"] or {}
    except (OSError, ValueError, KeyError, TypeError):
        return {}


def load_facility(folder, permit_id):
    """Facility details, or an empty dictionary if they were not downloaded."""
    results = read_results(folder, f"{permit_id}_effluent.json")
    details = {label: str(results[name]) for label, name in epa_fields.FACILITY_FIELDS.items()
               if results.get(name)}
    for permit in read_results(folder, f"{permit_id}_facility_report.json").get("Permits") or []:
        if permit.get("SourceID") == permit_id:
            details.update({label: str(permit[name])
                            for label, name in epa_fields.PERMIT_FIELDS.items()
                            if permit.get(name)})
    return details


def load_enforcement(folder, permit_id):
    """Formal Clean Water Act actions that EPA lists for this permit."""
    report = read_results(folder, f"{permit_id}_facility_report.json")
    actions = (report.get("FormalActions") or {}).get("Action") or []
    return [action for action in actions if action.get("SourceID") == permit_id]


def load_permit(folder, permit_id):
    """Load everything saved for one permit.

    Returns a dictionary: permit_id, facility, records, source.
    """
    path = Path(folder) / f"{permit_id}_effluent.csv"
    if not path.exists():
        errors = [item["error"] for item in load_manifest(folder) if item.get("error")]
        raise RecordsProblem(f"There are no saved records for {permit_id}."
                             + (f" The download failed: {errors[0]}" if errors else ""))
    entry = next((item for item in load_manifest(folder) if item.get("file") == path.name), {})
    if entry.get("error"):
        raise RecordsProblem(f"The download for {permit_id} failed: {entry['error']}")
    fingerprint = hashlib.sha256(path.read_bytes()).hexdigest()
    if entry.get("sha256") and entry["sha256"] != fingerprint:
        raise RecordsProblem(f"{path.name} has changed since it was downloaded.")
    rows = read_rows(path)
    if not rows:
        raise RecordsProblem(f"EPA returned no discharge records for {permit_id}. "
                             "The ID may not exist, or it may have no reports in this period.")
    others = {row["permit_id"].upper() for row in rows} - {permit_id.upper()}
    if others:
        raise RecordsProblem(f"{path.name} holds records for another permit: {', '.join(others)}.")
    return {
        "permit_id": permit_id,
        "facility": load_facility(folder, permit_id),
        "enforcement": load_enforcement(folder, permit_id),
        "records": merge_repeats(rows),
        "source": {
            "file": path.name,
            "sha256": fingerprint,
            "url": entry.get("url", "not recorded"),
            "retrieved_at_utc": entry.get("retrieved_at_utc", "not recorded"),
            "made_up": bool(entry.get("made_up")),
        },
    }
