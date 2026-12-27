"""Collect public wastewater records from EPA's ECHO website and save them as they arrive.

This script only downloads and saves. It calculates nothing and changes nothing.

How to run it:
    python3 collect_epa_records.py                 (the nine shortlisted permits)
    python3 collect_epa_records.py CA0005134       (one permit ID of your choice)

What it makes, next to this script:
    raw_epa_records/                 every response, exactly as EPA sent it
    raw_epa_records/manifest.json    what was asked, when, and whether it worked
    raw_epa_records.zip              the same folder, zipped
"""

import datetime
import hashlib
import json
import shutil
import sys
import time
from pathlib import Path

import requests

SERVICES = "https://echodata.epa.gov/echo/"
WEBSITE = "https://echo.epa.gov/"
OUTPUT_FOLDER = Path(__file__).resolve().parent / "raw_epa_records"

YEARS_OF_HISTORY = 3
SECONDS_BETWEEN_CALLS = 2   # be polite to a free public service
SECONDS_BEFORE_GIVING_UP = 180

# A starting shortlist of California industrial sites. The permit IDs were typed
# in by hand, so trust the facility name in EPA's answer and not this list.
SHORTLIST = [
    "CA0005134", "CA0005053", "CA0005550", "CA0005789", "CA0004961",
    "CA0005240", "CA0005002", "CA0000337", "CA0001309",
]


def date_range(today, years):
    """Return (start, end) as mm/dd/yyyy text, covering the last few years."""
    try:
        start = today.replace(year=today.year - years)
    except ValueError:  # today is 29 February and the start year has none
        start = today.replace(year=today.year - years, day=28)
    return start.strftime("%m/%d/%Y"), today.strftime("%m/%d/%Y")


def save_response(filename, url, params, manifest, folder=None):
    """Download one address, save the exact bytes, and note what happened."""
    folder = folder or OUTPUT_FOLDER
    entry = {
        "file": None,
        "url": url,
        "params": params,
        "retrieved_at_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "http_status": None,
        "bytes": 0,
        "sha256": None,
        "error": None,
    }
    content = None
    try:
        response = requests.get(url, params=params, timeout=SECONDS_BEFORE_GIVING_UP)
        content = response.content
        entry["url"] = response.url
        entry["http_status"] = response.status_code
        entry["bytes"] = len(content)
        entry["sha256"] = hashlib.sha256(content).hexdigest()
        # Error pages are saved too, because they show why a call failed.
        (folder / filename).write_bytes(content)
        entry["file"] = filename
        if response.status_code != 200:
            entry["error"] = f"EPA answered with status {response.status_code}"
            content = None
    except requests.RequestException as problem:
        entry["error"] = f"EPA's website could not be reached ({type(problem).__name__})"
        entry["detail"] = str(problem)

    manifest.append(entry)
    result = "ok    " if entry["error"] is None else "FAILED"
    print(f"  {result} {filename}  ({entry['bytes']:,} bytes)")
    if entry["error"]:
        print(f"         {entry['error']}")
    time.sleep(SECONDS_BETWEEN_CALLS)
    return content


def collect_documentation(manifest):
    """Save EPA's own description of the services and of the columns."""
    print("EPA documentation")
    save_response("docs_web_services.html", WEBSITE + "tools/web-services", {}, manifest)
    save_response("docs_effluent_charts.html",
                  WEBSITE + "tools/web-services/effluent-charts", {}, manifest)
    save_response("docs_effluent_charts_help.html",
                  WEBSITE + "help/reports/effluent-charts-help", {}, manifest)
    save_response("facility_search_columns.json",
                  SERVICES + "cwa_rest_services.metadata", {"output": "JSON"}, manifest)


def collect_california_list(manifest):
    """Save EPA's list of major dischargers in California, to choose from."""
    print("California facility list")
    content = save_response(
        "california_search.json",
        SERVICES + "cwa_rest_services.get_facilities",
        {"output": "JSON", "p_st": "CA", "p_maj": "Y", "responseset": "1000"},
        manifest,
    )
    if content is None:
        return
    try:
        query_id = json.loads(content)["Results"]["QueryID"]
    except (ValueError, KeyError, TypeError):
        print("         EPA's answer held no QueryID, so the list was not downloaded.")
        return
    save_response("california_facilities.json",
                  SERVICES + "cwa_rest_services.get_qid",
                  {"output": "JSON", "qid": query_id, "pageno": "1"}, manifest)


def collect_permit(permit_id, start, end, manifest, folder=None):
    """Save the limits, measurements, violations and facility report for one permit."""
    print(f"Permit {permit_id}")
    dates = {"p_id": permit_id, "start_date": start, "end_date": end}
    save_response(f"{permit_id}_effluent.csv",
                  SERVICES + "eff_rest_services.download_effluent_chart", dates, manifest, folder)
    save_response(f"{permit_id}_effluent.json",
                  SERVICES + "eff_rest_services.get_effluent_chart",
                  {**dates, "output": "JSON"}, manifest, folder)
    save_response(f"{permit_id}_facility_report.json",
                  SERVICES + "dfr_rest_services.get_dfr",
                  {"output": "JSON", "p_id": permit_id}, manifest, folder)


def is_permit_id(text):
    """NPDES permit IDs are nine letters and digits, such as CA0005134."""
    return len(text) == 9 and text.isascii() and text.isalnum()


def download_permit(permit_id, folder):
    """Download one permit into its own new folder. Used by investigate.py and app.py."""
    folder = Path(folder)
    folder.mkdir(parents=True)
    start, end = date_range(datetime.date.today(), YEARS_OF_HISTORY)
    manifest = []
    collect_permit(permit_id, start, end, manifest, folder)
    (folder / "manifest.json").write_text(json.dumps(manifest, indent=2))


def main():
    typed_ids = [text.strip().upper() for text in sys.argv[1:]]
    for permit_id in typed_ids:
        if not is_permit_id(permit_id):
            print(f"'{permit_id}' is not a permit ID. They look like CA0005134.")
            return 2

    # Never mix old and new responses, and never delete old ones.
    if OUTPUT_FOLDER.exists():
        print(f"{OUTPUT_FOLDER.name} already exists. Rename or move it, then run this again.")
        return 2
    OUTPUT_FOLDER.mkdir()

    start, end = date_range(datetime.date.today(), YEARS_OF_HISTORY)
    print(f"Asking EPA for records from {start} to {end}\n")

    manifest = []
    collect_documentation(manifest)
    if not typed_ids:
        collect_california_list(manifest)
    for permit_id in typed_ids or SHORTLIST:
        collect_permit(permit_id, start, end, manifest)

    (OUTPUT_FOLDER / "manifest.json").write_text(json.dumps(manifest, indent=2))
    shutil.make_archive(str(OUTPUT_FOLDER), "zip", OUTPUT_FOLDER)

    failed = [entry for entry in manifest if entry["error"]]
    print(f"\n{len(manifest) - len(failed)} of {len(manifest)} downloads worked.")
    if failed:
        print("The failed ones are listed in manifest.json. Nothing was filled in for them.")
    print(f"Saved: {OUTPUT_FOLDER.name}.zip")
    return 1 if len(failed) == len(manifest) else 0


if __name__ == "__main__":
    sys.exit(main())
