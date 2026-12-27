"""Turn the analysis into a Markdown report, charts and an evidence table."""

import csv
import io
import re
import tempfile
import zipfile
from pathlib import Path

import matplotlib
matplotlib.use("Agg")                     # draw to files, with no window
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

import analysis
import calculations as calc
import pollutant_notes

INK, GREY, GRID = "#191919", "#666666", "#e7e7e7"
BLUE, RED = "#257de0", "#dc3c3d"
LONGEST_JOINED_GAP = 1.6      # join two points only if they are this many periods apart, or fewer

MADE_UP_WARNING = "MADE-UP PRACTICE DATA. This is not a real facility and these are not real results."


# ----------------------------------------------------------------- small helpers

def cell(value):
    """Make text safe to put in a Markdown table."""
    text = " ".join(str(value if value not in (None, "") else "-").split())
    return text.replace("|", "/").replace("<", "&lt;").replace(">", "&gt;")


def number(value, places=1):
    """Show a calculated number with thousands commas, or '-' if there is none."""
    return "-" if value is None else f"{value:,.{places}f}"


def small_number(value):
    """Show three significant figures, for loads that can be tiny."""
    return "-" if value is None else f"{float(value):,.3g}" if abs(value) < 1000 else f"{value:,.0f}"


def reported(record):
    """A result exactly as it was reported, with its qualifier and unit."""
    if calc.to_decimal(record["value"]) is None:
        return "none"
    qualifier = "" if record["qualifier"] in ("", "=") else record["qualifier"]
    return f"{qualifier}{record['value']} {record['unit']}"


def limit_text(record):
    if calc.to_decimal(record["limit"]) is None:
        return "none"
    return f"{record['limit_qualifier']} {record['limit']} {record['limit_unit']}"


def cite(source, used):
    """A numbered link to a source. `used` collects the sources in order of first use."""
    if source not in used:
        used.append(source)
    return f"[{used.index(source) + 1}]({source[1]})"


def percent_text(record):
    """Percent past the limit. A "more than" result gives a lowest possible percent."""
    if record["percent"] is None:
        return "-"
    return ("at least " if record["qualifier"].startswith(">") else "") + number(record["percent"])


def rows_text(rows):
    return ("line " if len(rows) == 1 else "lines ") + ", ".join(str(row) for row in rows)


def table(headings, rows):
    lines = ["| " + " | ".join(headings) + " |", "|" + "---|" * len(headings)]
    lines += ["| " + " | ".join(cell(value) for value in row) + " |" for row in rows]
    return "\n".join(lines) + "\n"


def series_names(result):
    """Give every series a short name (S1, S2, ...) that the report can cite."""
    return {item["key"]: f"S{index}" for index, item in enumerate(result["series"], start=1)}


# ------------------------------------------------------------------------ charts

def draw_series(axes, item):
    """Draw one series: results, nondetects, results past the limit, and the limit."""
    unit = next((r["limit_unit"] for r in reversed(item["records"])
                 if calc.to_decimal(r["limit"]) is not None), item["unit"])
    line_x, line_y = [], []
    limit_x, limit_y = [], []
    left_out, hidden = 0, []
    months = item["records"][0]["period_months"]
    longest_gap = LONGEST_JOINED_GAP * 30.4 * int(months) if months.isdigit() else None
    for record in item["records"]:
        day = record["period_start"] or record["period_end"]
        if day is None:
            left_out += 1
            continue
        if longest_gap and line_x and (day - line_x[-1]).days > longest_gap:
            line_x.append(day)
            line_y.append(float("nan"))       # no line across missing periods
        if analysis.is_nondetect_code(record):
            hidden.append(day)
        limit = calc.convert(record["limit"], record["limit_unit"], unit)
        limit_x.append(day)
        limit_y.append(float("nan") if limit is None else float(limit))
        value = None if record["conflict"] else calc.convert(record["value"], record["unit"], unit)
        line_x.append(day)
        line_y.append(float("nan") if value is None else float(value))    # leaves a gap
        if value is None:
            left_out += calc.to_decimal(record["value"]) is not None
            continue
        if record["status"] == calc.EXCEEDS:
            axes.plot(day, float(value), "D", color=RED, markersize=8,
                      markeredgecolor="white", markeredgewidth=1.5, zorder=4)
        elif record["match"] in (analysis.ONLY_EPA, analysis.UNJUDGED):
            axes.plot(day, float(value), "D", markerfacecolor="white", markeredgecolor=RED,
                      markeredgewidth=1.5, markersize=8, zorder=4)
        elif record["qualifier"] in ("<", "<="):
            axes.plot(day, float(value), "o", markerfacecolor="white",
                      markeredgecolor=BLUE, markeredgewidth=1.5, markersize=6, zorder=3)
        else:
            axes.plot(day, float(value), "o", color=BLUE, markersize=5, zorder=3)
    axes.plot(line_x, line_y, "-", color=BLUE, linewidth=1.5, alpha=0.6, zorder=2)
    axes.step(limit_x, limit_y, where="mid", color=INK, linewidth=1.5, linestyle="--", zorder=1)

    if hidden:
        # Drawn at the foot of the chart, because their true height is not known.
        axes.plot(hidden, [0.02] * len(hidden), "x", color=GREY, markersize=6,
                  transform=axes.get_xaxis_transform(), clip_on=False, zorder=3)

    axes.set_title(f"Outfall {item['outfall']}, {item['basis']}", loc="left",
                   fontsize=10, color=INK)
    axes.set_ylabel(unit, color=GREY)
    if not any(r["limit_qualifier"] in (">=", ">") for r in item["records"]):
        axes.set_ylim(bottom=0)
    axes.grid(axis="y", color=GRID, linewidth=0.8)
    axes.tick_params(colors=GREY, length=0)
    for side in ("top", "right", "left"):
        axes.spines[side].set_visible(False)
    axes.spines["bottom"].set_color("#c2c2c2")
    if left_out:
        axes.text(1, 1.02, f"{left_out} result(s) could not be drawn", ha="right",
                  transform=axes.transAxes, fontsize=8, color=GREY)


def draw_chart(parameter, items, made_up=False):
    """One figure per pollutant, with one panel for each outfall and statistic."""
    figure, all_axes = plt.subplots(len(items), 1, figsize=(9, 1.3 + 2.7 * len(items)),
                                    squeeze=False, sharex=True, layout="constrained")
    for axes, item in zip(all_axes[:, 0], items):
        draw_series(axes, item)
    heading = parameter + ("  (MADE-UP PRACTICE DATA)" if made_up else "")
    all_axes[-1, 0].set_xlabel("Start of monitoring period", color=GREY, fontsize=9)
    figure.suptitle(heading, x=0.01, ha="left", fontsize=13, color=INK)
    figure.legend(handles=[
        Line2D([], [], marker="o", color=BLUE, markersize=5, label="Reported result"),
        Line2D([], [], marker="o", color=BLUE, markerfacecolor="white", linestyle="",
               label="Reported as less than this"),
        Line2D([], [], marker="x", color=GREY, linestyle="",
               label="Below detection, level not given"),
        Line2D([], [], marker="D", color=RED, linestyle="", label="Past the limit"),
        Line2D([], [], marker="D", color=RED, markerfacecolor="white", linestyle="",
               label="Recorded by EPA, not checkable"),
        Line2D([], [], color=INK, linestyle="--", label="Permit limit"),
    ], loc="outside lower left", ncols=3, frameon=False, fontsize=9, labelcolor=GREY)
    return figure


def problem_groups(result):
    """Problem series grouped by pollutant."""
    groups = {}
    for item in result["problems"]:
        groups.setdefault(item["parameter"], []).append(item)
    return groups


# ----------------------------------------------------------------- report sections

def summary_section(result):
    exceeded = [r for r in result["records"] if r["status"] == calc.EXCEEDS]
    judged = sum(r["status"] != calc.CANNOT_TELL for r in result["records"])
    counts = {name: sum(r["match"] == name for r in result["records"])
              for name in (analysis.BOTH, analysis.ONLY_OURS, analysis.ONLY_EPA, analysis.UNJUDGED)}
    epa_total = counts[analysis.BOTH] + counts[analysis.ONLY_EPA] + counts[analysis.UNJUDGED]
    worse = sorted({s["parameter"] for s in result["problems"]
                    if s["trend"]["answer"] == "getting worse"})
    pollutants = sorted({r["parameter"] for r in exceeded})
    lines = [
        f"- **Period covered:** monitoring periods ending {result['first_period']} "
        f"to {result['last_period']}.",
        f"- **Calculated exceedances:** {len(exceeded)} of the {judged} results that could be "
        f"judged against a limit" + (f", in {'; '.join(pollutants)}." if pollutants else "."),
        f"- **Recorded by EPA:** {epa_total} results carry an EPA exceedance code. "
        f"{counts[analysis.BOTH]} match our calculation.",
        f"- **Differences:** {counts[analysis.ONLY_OURS]} calculated only, "
        f"{counts[analysis.ONLY_EPA]} recorded by EPA only, and {counts[analysis.UNJUDGED]} "
        "recorded by EPA that the reported result can't confirm.",
        f"- **Exceeded and getting worse:** {'; '.join(worse) if worse else 'none'}.",
        f"- **Overdue results recorded by EPA:** {len(result['missing_reports'])}. "
        "See the gaps below, because a missing code does not prove a complete record.",
    ]
    return ("## Summary\n\n" + "\n".join(lines) + "\n\nEvery count can be traced in "
            "`evidence.csv`, which lists each result with its line in EPA's file.\n\n"
            "A calculated exceedance is arithmetic. It is not a finding that the facility "
            "broke the law, which only a regulator or court can decide.\n")


def facility_section(result):
    facility = result["permit"]["facility"]
    rows = [("Permit ID", result["permit"]["permit_id"])]
    rows += list(facility.items()) or [("Facility details", "not in the saved records")]
    rows.append(("Outfalls with records", ", ".join(sorted({r["outfall"] for r in result["records"]}))))
    text = "## Facility and permit\n\n" + table(["Item", "What the record shows"], rows)
    actions = result["permit"].get("enforcement") or []
    if actions:
        text += "\nFormal Clean Water Act actions that EPA lists for this permit:\n\n" + table(
            ["Date", "Action", "Agency", "Penalty"],
            [[a.get("ActionDate"), a.get("ActionType"), a.get("LeadAgency"),
              a.get("PenaltyAmount")] for a in actions])
    lapsed = [r for r in result["records"] if r["lapsed"] and r["status"] != calc.CANNOT_TELL]
    if lapsed:
        ends = sorted({r["limit_end"] for r in lapsed})
        text += (f"\n**Limit dates:** {len(lapsed)} judged results come after the end date that "
                 f"EPA's file gives for their limit ({', '.join(str(day) for day in ends)}). The "
                 "file still pairs those limits with the results, so they are judged. Check that "
                 "the permit was continued.\n")
    return text


def other_records_section(result, used):
    notes = pollutant_notes.SITE_NOTES.get(result["permit"]["permit_id"])
    if not notes:
        return ""
    return ("## What other public records add\n\n"
            + "\n".join(f"- {text} {cite(source, used)}" for text, source in notes["facts"])
            + "\n\n**Where the state's record and EPA's file differ:**\n\n"
            + "\n".join(f"- {text} {cite(source, used)}" for text, source in notes["conflicts"]) + "\n")


def compliance_section(result, names):
    rows, empty = [], 0
    for item in result["series"]:
        summary = item["summary"]
        if not summary["results"]:
            continue
        if not summary["judged"] and not item["epa_exceedances"]:
            empty += 1
            continue
        rows.append([names[item["key"]], item["parameter"], item["outfall"], item["basis"],
                     summary["judged"], summary["exceedances"],
                     number(summary["percent_of_judged"]),
                     number(summary["worst_percent_past_limit"]),
                     item["below_detection"],
                     summary["cannot_tell"] - item["below_detection"], item["trend"]["answer"]])
    return ("## Every pollutant with a limit\n\nEach row is one pollutant, outfall and statistic. "
            "The S number finds its results in `evidence.csv`. \"Below detection\" counts results "
            "with no number, which are left out of the percentages.\n\n"
            + table(["Series", "Pollutant", "Outfall", "Statistic", "Judged", "Past limit",
                     "% of judged", "Worst, % past limit", "Below detection", "Other, not judged",
                     "Trend"], rows)
            + (f"\nAnother {empty} series have a limit but no result that could be judged, mostly "
               "because there was no discharge or no test was due.\n" if empty else ""))


def percents_that_differ(result):
    """Results where EPA's own percent and ours are more than rounding apart."""
    return [r for r in result["exceedances"]
            if r["percent"] is not None and calc.to_decimal(r["epa_percent"]) is not None
            and abs(r["percent"] - calc.to_decimal(r["epa_percent"])) > 1]


def exceedance_section(result):
    file = result["permit"]["source"]["file"]
    if not result["exceedances"]:
        return "## Exceedances\n\nNone were calculated and none were recorded by EPA.\n"
    rows = [[r["parameter"], r["outfall"], r["period_end"], r["basis"], reported(r),
             limit_text(r), percent_text(r), r["epa_percent"], r["match"], rows_text(r["rows"])]
            for r in result["exceedances"]]
    used = [name for name in (analysis.BOTH, analysis.ONLY_OURS, analysis.ONLY_EPA,
                              analysis.UNJUDGED)
            if any(r["match"] == name for r in result["exceedances"])]
    reasons = [f"- {r['parameter']}, {r['period_end']}: {r['reason']}."
               for r in result["exceedances"] if r["match"] == analysis.UNJUDGED]
    return (f"## Exceedances\n\nThe source for each row is the line shown in `{file}`.\n\n"
            + table(["Pollutant", "Outfall", "Period ending", "Statistic", "Reported", "Limit",
                     "% past limit", "EPA's %", "Who shows it", "Source"], rows)
            + "\n" + "\n".join(f"- **{name}:** {analysis.EXPLANATIONS[name]}" for name in used) + "\n"
            + f"\nEPA's percent and ours differ by more than 1 point on "
              f"{len(percents_that_differ(result))} result(s).\n"
            + ("\nWhy some could not be checked:\n\n" + "\n".join(reasons) + "\n" if reasons else ""))


def chart_section(result, chart_files):
    parts = ["## Charts\n"]
    for parameter, items in problem_groups(result).items():
        lines = sorted({row for item in items for r in item["records"] for row in r["rows"]})
        parts.append(f"![{cell(parameter)}](charts/{chart_files[parameter]})\n\n"
                     f"Source: `{result['permit']['source']['file']}`, "
                     f"{len(lines)} lines between {lines[0]} and {lines[-1]}, listed in "
                     "`evidence.csv`.\n")
    return "\n".join(parts) if chart_files else ""


def loading_section(result):
    """Loads for each problem pollutant, in the periods when it had an exceedance."""
    bad_periods = {(r["parameter_code"], r["outfall"], r["period_end"])
                   for r in result["exceedances"]}
    rows, skipped = [], {}
    for r in result["records"]:
        if (r["parameter_code"], r["outfall"], r["period_end"]) not in bad_periods:
            continue
        if r["load"] is None:
            if r["load_reason"] != "not reported as a concentration":
                skipped[r["load_reason"]] = skipped.get(r["load_reason"], 0) + 1
            continue
        own = analysis.reported_load(r, result["records"])
        rows.append([r["parameter"], r["period_end"], r["basis"],
                     r["load_qualifier"] + small_number(r["load"]),
                     reported(own) if own else "not reported",
                     rows_text(r["rows"]), rows_text(r["flow_rows"])])
    text = ("## Mass loading in the months with an exceedance\n\nPounds per day = concentration "
            "(mg/L) x flow (million gallons per day) x 8.34. Loads for other periods are in "
            "`evidence.csv`.\n\n")
    text += table(["Pollutant", "Period ending", "Statistic", "Calculated lb/day",
                   "Facility's own figure", "Concentration source", "Flow source"],
                  rows) if rows else "None could be calculated.\n"
    if any(analysis.reported_load(r, result["records"]) for r in result["records"]
           if r["load"] is not None):
        text += ("\nThe two figures need not match. A permit's monthly average is built from each "
                 "day's load, while this multiplies two monthly averages. Exceedances above are "
                 "judged on the facility's own figure.\n")
    if skipped:
        text += "\nNot calculated: " + "; ".join(
            f"{count} because {reason}" for reason, count in sorted(skipped.items())) + ".\n"
    return text


def p_text(p_value):
    return "-" if p_value is None else "under 0.001" if p_value < 0.001 else f"{p_value:.3f}"


def trend_section(result, names, everything=False):
    rows = []
    tested = sum(item["trend"]["p_value"] is not None for item in result["series"])
    for item in result["series"]:
        trend = item["trend"]
        if item in result["problems"] or (everything and trend["p_value"] is not None):
            rows.append([names[item["key"]], item["parameter"], item["outfall"], item["basis"],
                         trend["n"], trend["answer"], trend["reason"],
                         p_text(trend["p_value"]), p_text(trend["seasonal_p_value"]),
                         "-" if trend["slope_per_year"] is None
                         else f"{trend['slope_per_year']:+.3g} {item['unit']}"])
    return ("## Trends\n\nThe Mann-Kendall test asks whether results drift one way more than chance "
            "would explain. A second test compares each month only with the same month in other "
            "years, so that summer peaks don't look like a trend. Both must have a p-value under "
            "0.05. A trend does not show a cause. "
            f"{tested} series had enough results to test, so about {round(tested * 0.05)} could look "
            "like a trend by chance alone.\n\n"
            + (table(["Series", "Pollutant", "Outfall", "Statistic", "Results", "Trend", "Why",
                      "p-value", "p-value, same months", "Change per year"], rows) if rows else "Nothing to show.\n"))


def investigation_section(result, used):
    parts = ["## Investigation\n"]
    for parameter, items in problem_groups(result).items():
        notes = pollutant_notes.NOTES.get(items[0]["records"][0]["parameter_code"])
        parts.append(f"### {cell(parameter)}\n")
        total = sum(item["summary"]["exceedances"] for item in items)
        judged = sum(item["summary"]["judged"] for item in items)
        periods = sorted({str(r["period_end"])[:7] for item in items for r in item["records"]
                          if r["match"] != analysis.NEITHER})
        parts.append(f"**Verified from the record:** {total} of {judged} judged results are past "
                     f"a limit. Months with a calculated or EPA exceedance: {', '.join(periods)}.\n")
        if not notes:
            parts.append("No sourced notes on effects, treatment or possible causes have been "
                         "written for this pollutant.\n")
            continue
        for heading, name in (("Possible environmental effects", "effects"),
                              ("Treatment and its limits", "treatment")):
            parts.append(f"**{heading}:**\n\n" + "\n".join(
                f"- {text} {cite(source, used)}" for text, source in notes[name]) + "\n")
        parts.append("**Hypotheses, not findings:**\n\n" + "\n".join(
            f"- {text}" for text in notes["hypotheses"]) + "\n")
    site = pollutant_notes.SITE_NOTES.get(result["permit"]["permit_id"])
    if site:
        parts.append("### Across pollutants\n\n**Hypotheses, not findings:**\n\n" + "\n".join(
            f"- {text}" for text in site["hypotheses"]) + "\n")
    parts.append("**Needed before anyone can name a cause:**\n\n" + "\n".join(
        f"- {text}" for text in pollutant_notes.INFORMATION_NEEDED) + "\n")
    return "\n".join(parts)


def gaps_section(result, used, everything=False):
    """What was missing or looked wrong. The short report covers only problem pollutants."""
    codes = {item["records"][0]["parameter_code"] for item in result["problems"]}
    places = {item["outfall"] for item in result["problems"]}
    reasons = {}
    for r in result["records"]:
        if r["status"] == calc.CANNOT_TELL:
            reasons[r["reason"]] = reasons.get(r["reason"], 0) + 1
    text = "## Gaps and doubts\n\n**Results that could not be judged:**\n\n" + table(
        ["Results", "Why"], sorted(((n, why) for why, n in reasons.items()), reverse=True))

    # Periods with no line in the file, for series that have a limit.
    gaps = {}
    for item in result["series"]:
        if (item["missing_periods"] and item["summary"]["results"]
                and (everything or item["records"][0]["parameter_code"] in codes)):
            key = (item["outfall"], tuple(str(day)[:7] for day in item["missing_periods"]))
            gaps.setdefault(key, set()).add(item["parameter"])
    if gaps:
        text += ("\n**Periods with no line in EPA's file,** for pollutants with a limit. The file does "
                 "not say why, so this is not evidence that a report was missed.\n\n"
                 + table(["Outfall", "Periods ending in", "Pollutants"],
                         [[outfall, ", ".join(days), "; ".join(sorted(names))]
                          for (outfall, days), names in sorted(gaps.items())]))
    status = result["permit"]["facility"].get("EPA's status note", "")
    if "Partially Off" in status:
        text += ("\nEPA's status note for this permit says \"" + cell(status) + "\". "
                 "EPA explains that missing results create no violation record while that tracking is "
                 f"off {cite(pollutant_notes.CHARTS_HELP, used)}.\n")
    flows = [r for r in result["doubtful_flows"] if everything or r["outfall"] in places]
    if flows:
        text += ("\n**Flows that disagree with the reported total.** Average flow times days should "
                 "come within 10% of the total. These flows were not used for loads. A slip is one "
                 "explanation. Another is an average taken only over days with discharge.\n\n"
                 + table(["Outfall", "Period ending", "Average flow", "Reported total", "Source"],
                         [[r["outfall"], r["period_end"], reported(r), reported(r["total_row"]),
                           rows_text(r["rows"] + r["total_row"]["rows"])]
                          for r in flows]))
    return text + ("\nThe records are what the facility reported. This program can't check the "
                   "sampling or the laboratory work.\n")


def source_section(result, used):
    source = result["permit"]["source"]
    text = "## Sources\n\n" + table(["EPA record", "Value"], [
        ("File", source["file"]), ("Address", source["url"]),
        ("Downloaded (UTC)", source["retrieved_at_utc"][:19]), ("SHA-256", source["sha256"])])
    if used:
        text += "\n" + "\n".join(f"{index}. [{title}]({address})"
                                 for index, (title, address) in enumerate(used, start=1)) + "\n"
    return text


# --------------------------------------------------------------------- put together

def warnings(result):
    messages = []
    if result["permit"]["source"]["made_up"]:
        messages.append(MADE_UP_WARNING)
    return messages


def chart_filenames(result):
    """One safe, unique file name per problem pollutant."""
    return {parameter: f"{index}_{re.sub('[^a-z0-9]+', '_', parameter.lower()).strip('_')[:50]}.png"
            for index, parameter in enumerate(problem_groups(result), start=1)}


def heading(result, title):
    name = result["permit"]["facility"].get("Name", result["permit"]["permit_id"])
    return (f"# {title}: {cell(name)}\n\n"
            + "".join(f"> **{message}**\n\n" for message in warnings(result)))


def build_markdown(result):
    """The short report."""
    used = []                   # sources, numbered in the order they are first cited
    parts = [
        heading(result, "Wastewater discharge review"),
        summary_section(result), facility_section(result), exceedance_section(result),
        chart_section(result, chart_filenames(result)), trend_section(result, series_names(result)),
        loading_section(result), other_records_section(result, used),
        investigation_section(result, used), gaps_section(result, used),
        "Every other pollutant is in `appendix.md`.\n", source_section(result, used)]
    return "\n".join(part for part in parts if part)


def build_appendix(result):
    """The long tables: every pollutant, every trend, every gap."""
    names, used = series_names(result), []
    return "\n".join([
        heading(result, "Appendix"), compliance_section(result, names),
        trend_section(result, names, everything=True), gaps_section(result, used, everything=True),
        source_section(result, used)])


def evidence_rows(result):
    """One row per result: what was reported, what we worked out, and its source."""
    names = series_names(result)
    return [{
        "series": names[analysis.series_key(r)], "pollutant": r["parameter"],
        "outfall": r["outfall"], "period_start": r["period_start"], "period_end": r["period_end"],
        "statistic": r["basis"], "reported": reported(r), "limit": limit_text(r),
        "answer": r["status"], "reason": r["reason"],
        "percent_past_limit": "" if r["percent"] is None else f"{r['percent']:.1f}",
        "epa_percent": r["epa_percent"], "epa_codes": " ".join(r["codes"]),
        "who_shows_it": r["match"],
        "load_lb_per_day": "" if r["load"] is None else r["load_qualifier"] + f"{float(r['load']):.6g}",
        "source_file": result["permit"]["source"]["file"],
        "source_lines": " ".join(str(row) for row in r["rows"]),
        "flow_source_lines": " ".join(str(row) for row in r["flow_rows"]),
    } for r in result["records"]]


def write_report(result, folder):
    """Save report.md, appendix.md, evidence.csv and the charts. Returns the report's path."""
    folder = Path(folder)
    (folder / "charts").mkdir(parents=True, exist_ok=True)
    files = chart_filenames(result)
    for parameter, items in problem_groups(result).items():
        figure = draw_chart(parameter, items, result["permit"]["source"]["made_up"])
        figure.savefig(folder / "charts" / files[parameter], dpi=130)
        plt.close(figure)
    with open(folder / "evidence.csv", "w", newline="", encoding="utf-8") as handle:
        rows = evidence_rows(result)
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    path = folder / "report.md"
    path.write_text(build_markdown(result), encoding="utf-8")
    (folder / "appendix.md").write_text(build_appendix(result), encoding="utf-8")
    return path


def report_zip(result):
    """The report, its charts and its evidence table, as one zip file in memory."""
    with tempfile.TemporaryDirectory() as folder:
        write_report(result, folder)
        memory = io.BytesIO()
        with zipfile.ZipFile(memory, "w", zipfile.ZIP_DEFLATED) as archive:
            for path in sorted(Path(folder).rglob("*")):
                if path.is_file():
                    archive.write(path, path.relative_to(folder))
        return memory.getvalue()
