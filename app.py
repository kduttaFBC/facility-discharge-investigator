"""The interactive demo. Start it with:  streamlit run app.py"""

import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st

import analysis
import calculations as calc
import collect_epa_records
import investigate
import load_records
import make_practice_data
import report


@st.cache_data(show_spinner=False)
def investigate_permit(permit_id):
    """Find or download the records and run every check. Kept, so that clicks stay fast."""
    folder = investigate.get_records(permit_id)
    return analysis.analyse(load_records.load_permit(folder, permit_id))


@st.cache_data(show_spinner=False)
def download_file(permit_id):
    """The report as a zip file. Built once for each permit."""
    return report.report_zip(investigate_permit(permit_id))


def show(rows):
    st.dataframe(pd.DataFrame(rows).astype(str), hide_index=True, width="stretch")


st.set_page_config(page_title="Facility Discharge Investigator", layout="wide")
st.title("Facility Discharge Investigator")
st.write("Look up one facility's wastewater permit limits and reported discharges.")

with st.form("search"):
    typed = st.text_input("NPDES permit ID", placeholder="CA0005134",
                          help=f"To try made-up practice data, use {make_practice_data.PERMIT_ID}.")
    searched = st.form_submit_button("Search")
if searched:
    st.session_state["permit_id"] = typed.strip().upper()

permit_id = st.session_state.get("permit_id")
if permit_id is None:
    st.stop()
if not collect_epa_records.is_permit_id(permit_id):
    st.error("That is not a permit ID. They have nine letters and digits, such as CA0005134.")
    st.stop()

try:
    with st.spinner("Reading the records. A first download from EPA can take a few minutes."):
        result = investigate_permit(permit_id)
except load_records.RecordsProblem as problem:
    st.error(str(problem))
    st.stop()

for message in report.warnings(result):
    st.warning(message)

source = result["permit"]["source"]
exceeded = [r for r in result["records"] if r["status"] == calc.EXCEEDS]

st.header(result["permit"]["facility"].get("Name", permit_id))
left, middle, right = st.columns(3)
left.metric("Calculated exceedances", len(exceeded))
middle.metric("Also recorded by EPA", sum(r["match"] == analysis.BOTH for r in result["records"]))
right.metric("Results we could judge",
             sum(r["status"] != calc.CANNOT_TELL for r in result["records"]))
st.caption("A calculated exceedance is arithmetic, not a finding that the law was broken.")

overview, pollutants, exceedances, loads, sources = st.tabs(
    ["Overview", "Pollutants", "Exceedances", "Mass loading", "Sources and report"])
names = report.series_names(result)
used = []                     # sources cited below, in order

with overview:
    st.markdown(report.facility_section(result))
    st.markdown(report.summary_section(result))
    st.markdown(report.other_records_section(result, used))

with pollutants:
    # Pollutants with an exceedance come first. Only those with a measured result can be drawn.
    problems = list(report.problem_groups(result))
    drawable = [item for item in result["series"]
                if any(calc.to_decimal(r["value"]) is not None for r in item["records"])]
    others = sorted({item["parameter"] for item in drawable} - set(problems))
    chosen = st.selectbox("Pollutant", problems + others)
    outfalls = sorted({item["outfall"] for item in drawable if item["parameter"] == chosen})
    bad = [item["outfall"] for item in result["problems"] if item["parameter"] == chosen]
    outfall = st.selectbox("Outfall", outfalls, index=outfalls.index(bad[0]) if bad else 0)
    items = [item for item in drawable
             if item["parameter"] == chosen and item["outfall"] == outfall]
    figure = report.draw_chart(chosen, items, source["made_up"])
    st.pyplot(figure)
    plt.close(figure)
    for item in items:
        st.write(f"**{item['basis']}, {item['unit']}:** {item['trend']['answer']} "
                 f"({item['trend']['reason']}).")
    st.markdown(report.compliance_section(result, names))

with exceedances:
    if not result["exceedances"]:
        st.info("None were calculated and none were recorded by EPA.")
    else:
        only = st.selectbox("Filter by who shows it", ["all"] + sorted(
            {r["match"] for r in result["exceedances"]}))
        show([{"Pollutant": r["parameter"], "Outfall": r["outfall"],
               "Period ending": r["period_end"], "Statistic": r["basis"],
               "Reported": report.reported(r), "Limit": report.limit_text(r),
               "% past limit": report.percent_text(r),
               "EPA codes": ", ".join(r["codes"]) or "-", "Who shows it": r["match"],
               "Source": report.rows_text(r["rows"])}
              for r in result["exceedances"] if only in ("all", r["match"])])
        for name, meaning in analysis.EXPLANATIONS.items():
            if any(r["match"] == name for r in result["exceedances"]):
                st.write(f"**{name}:** {meaning}")
    st.markdown(report.investigation_section(result, used))

with loads:
    st.write("Pounds per day = concentration (mg/L) x flow (million gallons per day) x 8.34")
    with_load = [r for r in result["records"] if r["load"] is not None]
    if with_load:
        show([{"Pollutant": r["parameter"], "Outfall": r["outfall"],
               "Period ending": r["period_end"], "Statistic": r["basis"],
               "lb/day": r["load_qualifier"] + report.small_number(r["load"]),
               "Concentration source": report.rows_text(r["rows"]),
               "Flow source": report.rows_text(r["flow_rows"])} for r in with_load])
    else:
        st.info("No load could be calculated, because no concentration has a matching flow.")

with sources:
    st.markdown(report.gaps_section(result, used))
    st.markdown(report.source_section(result, used))
    st.download_button("Download the report", download_file(permit_id),
                       file_name=f"{permit_id}_report.zip", mime="application/zip")
    st.write("Every result, with the line it came from in EPA's file:")
    show(report.evidence_rows(result))
