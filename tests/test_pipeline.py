"""Tests for loading, matching, the report and the interface, on made-up data.

They show that the program treats data correctly WHEN it has the expected layout.
They do not show that EPA's real files have that layout.
"""

import csv
import io
import json
import sys
import zipfile
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))
import analysis
import calculations as calc
import collect_epa_records
import epa_fields
import investigate
import load_records
import make_practice_data
import report

PERMIT = make_practice_data.PERMIT_ID


@pytest.fixture
def folder(tmp_path):
    return make_practice_data.write(tmp_path / "records")


@pytest.fixture
def result(folder):
    return analysis.analyse(load_records.load_permit(folder, PERMIT))


def pick(result, parameter, period_end):
    found = [r for r in result["records"]
             if r["parameter"] == parameter and r["period_end"] == period_end]
    assert len(found) == 1
    return found[0]


def rewrite(folder, change):
    """Edit the practice file, and clear its fingerprint so that it still loads."""
    path = folder / f"{PERMIT}_effluent.csv"
    rows = list(csv.DictReader(open(path)))
    rows = change(rows)
    with open(path, "w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    (folder / "manifest.json").unlink()


# -------------------------------------------------------------------------- loading

def test_period_start():
    assert load_records.period_start(date(2025, 3, 31), "3") == date(2025, 1, 1)
    assert load_records.period_start(date(2025, 1, 31), "3") == date(2024, 11, 1)
    assert load_records.period_start(date(2025, 12, 31), "12") == date(2025, 1, 1)
    assert load_records.period_start(date(2025, 3, 31), "") is None
    assert load_records.period_start(date(2025, 3, 15), "1") is None


def test_unknown_date_format_is_refused():
    with pytest.raises(load_records.RecordsProblem):
        load_records.read_date("31.12.2025")


def test_an_error_page_instead_of_records_is_refused(folder):
    (folder / f"{PERMIT}_effluent.csv").write_text("<html>Sorry</html>\n")
    (folder / "manifest.json").unlink()
    with pytest.raises(load_records.RecordsProblem, match="expected columns"):
        load_records.load_permit(folder, PERMIT)


def test_a_permit_with_no_rows_is_reported_plainly(folder):
    path = folder / f"{PERMIT}_effluent.csv"
    path.write_text(path.read_text().splitlines()[0] + "\n")
    (folder / "manifest.json").unlink()
    with pytest.raises(load_records.RecordsProblem, match="no discharge records"):
        load_records.load_permit(folder, PERMIT)


def test_a_changed_file_is_refused(folder):
    path = folder / f"{PERMIT}_effluent.csv"
    path.write_text(path.read_text().replace("33", "3"))
    with pytest.raises(load_records.RecordsProblem, match="changed"):
        load_records.load_permit(folder, PERMIT)


def test_a_failed_download_is_not_read_as_data(folder):
    manifest = json.loads((folder / "manifest.json").read_text())
    manifest[0]["error"] = "EPA answered with status 500"
    (folder / "manifest.json").write_text(json.dumps(manifest))
    with pytest.raises(load_records.RecordsProblem, match="500"):
        load_records.load_permit(folder, PERMIT)


def test_source_lines_point_at_the_right_line_of_the_file(folder, result):
    lines = (folder / f"{PERMIT}_effluent.csv").read_text().splitlines()
    for record in result["records"]:
        for row in record["rows"]:
            assert record["parameter_code"] in lines[row - 1]
            assert record["period_end"].strftime("%m/%d/%Y") in lines[row - 1]


# ------------------------------------------------------------------------- judging

def test_counts_worked_out_by_hand(result):
    # Solids: 25 is not past a limit of 25, so 26 to 33 are the 8 exceedances.
    # Copper: 18 ug/L against 0.012 mg/L. Zinc: 0.30 against 0.12. pH: 5.8 under 6.0.
    # Cyanide: 25 against 19.
    counts = {}
    for record in result["records"]:
        if record["status"] == calc.EXCEEDS:
            counts[record["parameter"]] = counts.get(record["parameter"], 0) + 1
    assert counts == {"Solids, total suspended": 8, "Copper, total": 1,
                      "Zinc, total": 1, "pH": 1, "Cyanide, total": 1}


def test_a_result_listed_twice_is_counted_once(result):
    record = pick(result, "Solids, total suspended", date(2025, 12, 31))
    assert len(record["rows"]) == 2
    assert record["codes"] == ["E90", "X99"]
    assert record["percent"] == 32          # (33 - 25) / 25 * 100


def test_conflicting_copies_are_not_chosen_between(folder):
    def change(rows):
        rows[-1] = dict(rows[-1])
        copy = dict(next(r for r in rows if r["dmr_value_nmbr"] == "33"), dmr_value_nmbr="20")
        return rows + [copy]
    rewrite(folder, change)
    result = analysis.analyse(load_records.load_permit(folder, PERMIT))
    record = pick(result, "Solids, total suspended", date(2025, 12, 31))
    assert record["status"] == calc.CANNOT_TELL
    assert record["match"] == analysis.UNJUDGED


def test_limit_change_is_followed(result):
    # 21 in December 2024 was judged against 30, and 22 in January 2025 against 25.
    assert pick(result, "Solids, total suspended", date(2024, 12, 31))["limit"] == "30"
    assert pick(result, "Solids, total suspended", date(2025, 1, 31))["limit"] == "25"


def test_limit_dates(folder, result):
    # After the end date: judged and marked, because an expired permit can stay in force.
    record = pick(result, "Cyanide, total", date(2025, 10, 31))
    assert record["status"] == calc.EXCEEDS and record["lapsed"]
    assert not pick(result, "Cyanide, total", date(2024, 6, 30))["lapsed"]
    assert "2024-06-30" in report.facility_section(result)

    # Before the start date: never judged.
    def change(rows):
        for row in rows:
            if row["parameter_code"] == "00530":
                row["limit_begin_date"] = "01/01/2026"
        return rows
    rewrite(folder, change)
    result = analysis.analyse(load_records.load_permit(folder, PERMIT))
    record = pick(result, "Solids, total suspended", date(2025, 12, 31))
    assert record["status"] == calc.CANNOT_TELL


def test_alert_levels_and_stayed_limits_are_not_judged(result):
    assert "alert level" in pick(result, "Iron, total", date(2024, 6, 30))["reason"]
    assert "on hold" in pick(result, "Barium, total", date(2024, 6, 30))["reason"]


def test_detection_code_without_a_number(result):
    record = pick(result, "Cyanide, total", date(2024, 3, 31))
    assert record["status"] == calc.CANNOT_TELL
    assert "detection level" in record["reason"]
    series = next(s for s in result["series"] if s["parameter"] == "Cyanide, total")
    assert series["below_detection"] == 2
    assert "2 more result(s)" in series["trend"]["reason"]


def test_missing_month_is_listed(result):
    series = next(s for s in result["series"] if s["parameter"] == "Cyanide, total")
    assert series["missing_periods"] == [date(2025, 5, 31)]
    zinc = next(s for s in result["series"] if s["parameter"] == "Zinc, total")
    assert zinc["missing_periods"] == []            # quarterly, so gaps of 3 months are normal


def test_every_kind_of_difference_from_epa(result):
    assert pick(result, "Solids, total suspended", date(2025, 6, 30))["match"] == analysis.ONLY_OURS
    assert pick(result, "Copper, total", date(2025, 5, 31))["match"] == analysis.ONLY_EPA
    assert pick(result, "Copper, total", date(2025, 3, 31))["match"] == analysis.BOTH
    assert analysis.reconcile(calc.CANNOT_TELL, ["E90"]) == analysis.UNJUDGED
    # A late report is not an exceedance.
    late = pick(result, "Copper, total", date(2025, 4, 30))
    assert late["match"] == analysis.NEITHER
    assert result["missing_reports"] == [late]


def test_loads_only_where_flow_matches(result):
    # 33 mg/L * 2 MGD * 8.34 = 550.44
    assert pick(result, "Solids, total suspended", date(2025, 12, 31))["load"] == Decimal("550.44")
    # In November 2025 the reported flow of 60 disagrees with the total of 60.
    assert pick(result, "Solids, total suspended", date(2025, 11, 30))["load"] is None
    assert len(result["doubtful_flows"]) == 1
    # Flow is missing in September 2025, and zinc is quarterly while flow is monthly.
    assert pick(result, "Solids, total suspended", date(2025, 9, 30))["load"] is None
    assert pick(result, "Zinc, total", date(2024, 6, 30))["load"] is None


def test_direction_without_a_limit_is_not_called_worse(result):
    nickel = next(s for s in result["series"] if s["parameter"] == "Nickel, total")
    assert nickel["trend"]["answer"] == "rising"


# -------------------------------------------------------------------------- report

def test_report_carries_warnings_and_every_exceedance(result, tmp_path):
    path = report.write_report(result, tmp_path / "out")
    text = path.read_text()
    assert report.MADE_UP_WARNING in text
    for record in result["exceedances"]:
        assert report.rows_text(record["rows"]) in text
    links = [part.split(")")[0] for part in text.split("](")[1:]]
    charts = [link for link in links if link.startswith("charts/")]
    assert len(charts) == 5                 # one for each problem pollutant
    assert all((path.parent / link).exists() for link in charts)
    evidence = list(csv.DictReader(open(path.parent / "evidence.csv")))
    assert len(evidence) == len(result["records"])
    assert sum(row["answer"] == "exceeds" for row in evidence) == 12


def test_table_cells_cannot_break_the_page():
    assert report.cell("a|b\n<script>") == "a/b &lt;script&gt;"


# ------------------------------------------------------------------------ interface

@pytest.fixture
def app(tmp_path, monkeypatch):
    from streamlit.testing.v1 import AppTest
    make_practice_data.write(tmp_path / "practice_data")
    monkeypatch.setattr(investigate, "HERE", tmp_path)
    return AppTest.from_file(str(HERE / "app.py"), default_timeout=60).run()


def search(app, text):
    app.text_input[0].set_value(text)
    return app.button[0].click().run()


def test_app_shows_a_permit(app):
    search(app, " xx0000001 ")
    assert not app.exception
    assert [metric.value for metric in app.metric] == ["12", "11", "147"]
    assert any("MADE-UP" in warning.value for warning in app.warning)
    app.selectbox[0].set_value("Zinc, total").run()
    app.selectbox[2].set_value("calculated only").run()
    assert not app.exception
    assert len(app.dataframe[0].value) == 1


def test_app_refuses_nonsense(app):
    search(app, "hello")
    assert "not a permit ID" in app.error[0].value
    assert not app.metric


def test_app_when_epa_has_no_such_permit(app, monkeypatch):
    def empty_answer(permit_id, folder):
        folder.mkdir(parents=True)
        header = ",".join(epa_fields.COLUMNS.values())
        (folder / f"{permit_id}_effluent.csv").write_text(header + "\n")
        (folder / "manifest.json").write_text("[]")
    monkeypatch.setattr(collect_epa_records, "download_permit", empty_answer)
    search(app, "CA9999999")
    assert not app.exception
    assert "may not exist" in app.error[0].value


def test_app_when_epa_cannot_be_reached(app, monkeypatch):
    monkeypatch.setattr(collect_epa_records, "SERVICES", "http://127.0.0.1:1/")
    monkeypatch.setattr(collect_epa_records, "SECONDS_BETWEEN_CALLS", 0)
    search(app, "CA9999999")
    assert not app.exception
    assert "download failed" in app.error[0].value
    assert not app.metric


def test_a_failed_download_can_be_tried_again(app, monkeypatch, tmp_path):
    folder = make_practice_data.write(tmp_path / "downloads" / f"{PERMIT}_20250101_000000")
    manifest = json.loads((folder / "manifest.json").read_text())
    manifest[0]["error"] = "EPA answered with status 500"
    (folder / "manifest.json").write_text(json.dumps(manifest))
    assert investigate.find_saved_records(PERMIT) == tmp_path / "practice_data"


def test_downloaded_report_is_complete(result):
    names = zipfile.ZipFile(io.BytesIO(report.report_zip(result))).namelist()
    assert "report.md" in names and "evidence.csv" in names
    assert sum(name.endswith(".png") for name in names) == 5
