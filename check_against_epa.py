"""Compare our calculation with EPA's own exceedance codes, for every saved permit.

    python3 check_against_epa.py raw_epa_records

This is the independent check on real data: EPA's system worked out its codes
without this program. It is also how the sample facility was compared with others.
"""

import sys
from pathlib import Path

import analysis
import load_records


def compare(folder):
    """One row per saved permit, with counts of agreement and difference."""
    rows = []
    for path in sorted(Path(folder).glob("*_effluent.csv")):
        permit_id = path.name.split("_")[0]
        result = analysis.analyse(load_records.load_permit(folder, permit_id))
        count = {kind: sum(r["match"] == kind for r in result["records"])
                 for kind in analysis.EXPLANATIONS}
        epa_months = {r["period_end"] for r in result["records"]
                      if r["match"] in (analysis.BOTH, analysis.ONLY_EPA, analysis.UNJUDGED)}
        rows.append({
            "Permit": permit_id,
            "Facility": result["permit"]["facility"].get("Name", "-"),
            "Results": len(result["records"]),
            "EPA exceedances": count[analysis.BOTH] + count[analysis.ONLY_EPA]
                               + count[analysis.UNJUDGED],
            "Months": len(epa_months),
            "We agree": count[analysis.BOTH],
            "We disagree": count[analysis.ONLY_EPA],
            "Not checkable": count[analysis.UNJUDGED],
            "Calculated only": count[analysis.ONLY_OURS],
        })
    return rows


def main():
    folder = sys.argv[1] if len(sys.argv) > 1 else "raw_epa_records"
    rows = compare(folder)
    if not rows:
        print(f"No saved permits were found in {folder}.")
        return 1
    print("| " + " | ".join(rows[0]) + " |")
    print("|" + "---|" * len(rows[0]))
    for row in rows:
        print("| " + " | ".join(str(value) for value in row.values()) + " |")
    return 0


if __name__ == "__main__":
    sys.exit(main())
