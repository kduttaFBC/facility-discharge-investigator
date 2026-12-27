"""Checks on the real EPA records for the sample facility, CA0005240.

The expected numbers do not come from this program. They come from EPA's own codes
and percents in the same file, and from a separate count that does not use the engine.
"""

import csv
import sys
from datetime import date
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))
import analysis
import calculations as calc
import load_records

RAW = HERE / "raw_epa_records"
FILE = RAW / "CA0005240_effluent.csv"
pytestmark = pytest.mark.skipif(not FILE.exists(), reason="the real records are not here")


@pytest.fixture(scope="module")
def result():
    return analysis.analyse(load_records.load_permit(RAW, "CA0005240"))


@pytest.fixture(scope="module")
def lines():
    with open(FILE, encoding="utf-8-sig") as handle:
        return list(csv.DictReader(handle))


def test_same_count_without_the_engine(result, lines):
    """Compare plain numbers in the file directly, as a person with a spreadsheet would."""
    past = 0
    for line in lines:
        if not line["dmr_value_nmbr"] or not line["limit_value_nmbr"]:
            continue
        if line["dmr_value_qualifier_code"] in ("<", "<="):
            continue
        assert line["dmr_unit_desc"] == line["limit_unit_desc"]
        value, limit = float(line["dmr_value_nmbr"]), float(line["limit_value_nmbr"])
        past += value > limit if line["limit_value_qualifier_code"] == "<=" else value < limit
    assert past == 15
    assert sum(r["status"] == calc.EXCEEDS for r in result["records"]) == past


def test_every_epa_exceedance_is_explained(result, lines):
    assert sum(line["violation_code"] == "E90" for line in lines) == 17
    matches = [r["match"] for r in result["exceedances"]]
    assert matches.count(analysis.BOTH) == 15
    assert matches.count(analysis.UNJUDGED) == 2
    assert len(matches) == 17


def test_our_percent_rounds_to_epas(result):
    compared = 0
    for record in result["exceedances"]:
        if record["percent"] is not None and record["epa_percent"].isdigit():
            assert abs(float(record["percent"]) - int(record["epa_percent"])) <= 0.5
            compared += 1
    assert compared == 14


def test_loads_worked_out_by_hand(result):
    # Solids, September 2025: 397.7 mg/L * 0.54 MGD * 8.34 = 1791.08 lb/day
    # Cyanide, June 2026: 34 ug/L = 0.034 mg/L. 0.034 * 0.57 * 8.34 = 0.16163 lb/day
    loads = {(r["parameter_code"], r["period_end"]): float(r["load"]) for r in result["records"]
             if r["outfall"] == "002" and r["load"] is not None and r["basis"] == "MO AVG"}
    assert loads["00530", date(2025, 9, 30)] == pytest.approx(1791.08, abs=0.01)
    assert loads["00720", date(2026, 6, 30)] == pytest.approx(0.16163, abs=0.00001)
    # August 2026: the average flow, 20.423, repeats the monthly total, so no load is given.
    assert ("00530", date(2026, 8, 31)) not in loads
