"""Write a small MADE-UP data set, for tests and for trying the interface.

The permit ID starts with XX, which is not a state, and every number is invented.
The columns follow epa_fields.py. This data must never appear in a real report.
"""

import calendar
import csv
import datetime
import hashlib
import json
from pathlib import Path

import epa_fields

PERMIT_ID = "XX0000001"
FOLDER = Path(__file__).resolve().parent / "practice_data"


def month_end(index):
    """Last day of a month, counting from January 2024 as 0."""
    year, month = 2024 + index // 12, index % 12 + 1
    return datetime.date(year, month, calendar.monthrange(year, month)[1])


def make_row(parameter, code, index, value, limit, **changes):
    """One line of the file, using our own names, turned into EPA's names."""
    record = {
        "permit_id": PERMIT_ID, "outfall": "001", "location": "Effluent Gross",
        "parameter_code": code, "parameter": parameter, "limit_set": "A",
        "limit_type": "ENF", "stay": "", "season": "0", "severity": "",
        "limit_start": "01/01/2020", "limit_end": "12/31/2028", "period_months": "1",
        "period_end": month_end(index).strftime("%m/%d/%Y"), "value_type": "C2",
        "basis": "MO AVG", "limit": limit, "limit_unit": "mg/L" if limit else "",
        "limit_qualifier": "<=" if limit else "", "value_id": "", "value": value,
        "unit": "mg/L" if value else "", "qualifier": "=" if value else "",
        "no_data_code": "", "no_data_reason": "", "epa_percent": "",
        "violation_code": "", "violation": "",
    }
    record.update(changes)
    return {epa_fields.COLUMNS[name]: text for name, text in record.items()}


def make_rows():
    rows = []
    e90 = {"violation_code": "E90", "violation": "Numeric effluent violation"}

    # Flow: 2 MGD every month, except one month with no result. The total for the month
    # agrees, except in November 2025, when the total was typed in place of the average.
    for i in range(24):
        flow = "" if i == 20 else "60" if i == 22 else "2"
        rows.append(make_row("Flow", "50050", i, flow, "", value_type="Q1",
                             unit="MGD" if flow else "", basis="DAILY AV"))
        rows.append(make_row("Flow, total", "51500", i, str(2 * month_end(i).day), "",
                             value_type="Q1", unit="Mgal", basis="MO TOTAL"))

    # Solids: rises from 10 to 33. The limit drops from 30 to 25 in January 2025.
    for i in range(24):
        old = i < 12
        limit = "30" if old else "25"
        dates = ({"limit_end": "12/31/2024"} if old else {"limit_start": "01/01/2025"})
        value = 10 + i
        extra = dict(e90, epa_percent=str(round((value - 25) / 25 * 100))) if not old and value > 25 else {}
        if i == 17:
            extra = {}                       # 27 against 25, but EPA has no code for it
        rows.append(make_row("Solids, total suspended", "00530", i, str(value), limit,
                             **dates, **extra))
    # The same December 2025 result listed again, with a second EPA code.
    rows.append(make_row("Solids, total suspended", "00530", 23, "33", "25",
                         limit_start="01/01/2025", epa_percent="32", violation_code="X99"))

    # Copper in ug/L with nondetects, one unusable nondetect, and one missing report.
    for i in range(24):
        text, qualifier, extra = "5", "<", {}
        if i % 6 == 3:
            text, qualifier = "8", "="
        if i == 10:
            text, qualifier = "20", "<"      # detection limit above the permit limit
        if i == 14:
            text, qualifier, extra = "18", "=", dict(e90, epa_percent="50")
        if i == 15:
            text, qualifier = "", ""
            extra = {"violation_code": "D90", "violation": "DMR overdue", "unit": "",
                     "no_data_code": "", "no_data_reason": ""}
        if i == 16:
            text, qualifier, extra = "11", "=", dict(e90)   # EPA code, but 11 meets 12
        rows.append(make_row("Copper, total", "01042", i, text, "0.012",
                             **{"unit": "ug/L", "qualifier": qualifier, **extra}))

    # pH has a floor and a ceiling, on separate lines.
    for i in range(24):
        low = "5.8" if i == 7 else "6.9"
        extra = e90 if i == 7 else {}
        rows.append(make_row("pH", "00400", i, low, "6.0", value_type="C1", basis="MINIMUM",
                             unit="SU", limit_unit="SU", limit_qualifier=">=", **extra))
        rows.append(make_row("pH", "00400", i, "8.1", "9.0", value_type="C3", basis="MAXIMUM",
                             unit="SU", limit_unit="SU"))

    # Zinc is measured each quarter, so it must not be paired with monthly flow.
    for i in range(2, 24, 3):
        rows.append(make_row("Zinc, total", "01092", i, "0.30" if i == 5 else "0.05", "0.12",
                             period_months="3", **(dict(e90, epa_percent="150") if i == 5 else {})))

    # Oil and grease by mass, with a limit in lb/d and results in kg/d.
    for i in range(24):
        rows.append(make_row("Oil and grease", "00556", i, "10", "25", value_type="Q1",
                             unit="kg/d", limit_unit="lb/d"))

    # Nickel is monitored with no limit. No discharge in one month.
    for i in range(24):
        gone = i == 4
        rows.append(make_row("Nickel, total", "01067", i, "" if gone else str(1 + i / 10), "",
                             no_data_code="C" if gone else "",
                             no_data_reason="No discharge" if gone else ""))

    # Cyanide has a detection code and no number in some months, and May 2025 is missing.
    # Its limit expired in 2024, but the file still pairs it with later results.
    for i in range(24):
        if i == 16:
            continue
        hidden = i in (2, 3)
        value = "" if hidden else "25" if i == 21 else str(5 + i % 3)
        rows.append(make_row("Cyanide, total", "00720", i, value, "19",
                             limit_end="06/30/2024", limit_unit="ug/L",
                             unit="" if hidden else "ug/L", no_data_code="B" if hidden else "",
                             no_data_reason="Below Detection Limit" if hidden else "",
                             **(dict(e90, epa_percent="32") if i == 21 else {})))

    # Two limits that must not be judged: an alert level, and a limit on hold.
    rows.append(make_row("Iron, total", "01045", 5, "9", "1", limit_type="ALR"))
    rows.append(make_row("Barium, total", "01007", 5, "9", "1", stay="X"))
    return rows


def write(folder=FOLDER):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{PERMIT_ID}_effluent.csv"
    with open(path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(epa_fields.COLUMNS.values()))
        writer.writeheader()
        writer.writerows(make_rows())
    details = {"Name": "MADE-UP Practice Plant", "City": "Nowhere", "State": "XX"}
    (folder / f"{PERMIT_ID}_effluent.json").write_text(json.dumps(
        {"Results": {epa_fields.FACILITY_FIELDS[k]: v for k, v in details.items()}}))
    (folder / "manifest.json").write_text(json.dumps([{
        "file": path.name, "url": "made up on this computer", "retrieved_at_utc": "never",
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(), "error": None,
        "made_up": True}], indent=2))
    return folder


if __name__ == "__main__":
    print(f"Saved made-up practice data in {write()}")
