"""Make a report for one permit.

    python3 investigate.py CA0005134
        uses records already saved, or downloads them from EPA if there are none

    python3 investigate.py CA0005134 --records some_folder
        uses the records in that folder
"""

import argparse
import datetime
import sys
from pathlib import Path

import analysis
import collect_epa_records
import load_records
import report

HERE = Path(__file__).resolve().parent


def find_saved_records(permit_id):
    """The folder that already holds this permit's records, or None."""
    downloads = sorted((HERE / "downloads").glob(f"{permit_id}_*"), reverse=True)   # newest first
    for folder in [*downloads, HERE / "raw_epa_records", HERE / "practice_data"]:
        name = f"{permit_id}_effluent.csv"
        failed = any(entry["error"] for entry in load_records.load_manifest(folder)
                     if entry["file"] == name)
        if (folder / name).exists() and not failed:
            return folder
    return None


def get_records(permit_id):
    """Find saved records or download them. Returns the folder they are in."""
    folder = find_saved_records(permit_id)
    if folder is None:
        now = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        folder = HERE / "downloads" / f"{permit_id}_{now}"
        collect_epa_records.download_permit(permit_id, folder)
    return folder


def main():
    parser = argparse.ArgumentParser(description="Make a wastewater report for one permit.")
    parser.add_argument("permit_id", help="an NPDES permit ID, such as CA0005134")
    parser.add_argument("--records", help="a folder of saved EPA records")
    choices = parser.parse_args()
    permit_id = choices.permit_id.strip().upper()
    if not collect_epa_records.is_permit_id(permit_id):
        print(f"'{permit_id}' is not a permit ID. They look like CA0005134.")
        return 2
    try:
        folder = choices.records or get_records(permit_id)
        result = analysis.analyse(load_records.load_permit(folder, permit_id))
    except load_records.RecordsProblem as problem:
        print(f"No report was made. {problem}")
        return 1
    for message in report.warnings(result):
        print(f"WARNING: {message}")
    print(f"Report saved: {report.write_report(result, HERE / 'reports' / permit_id)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
