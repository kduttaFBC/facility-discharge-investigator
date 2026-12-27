"""Apply the formulas in calculations.py to the loaded records.

This file decides which numbers go together. It contains no formulas of its own.
"""

import calendar
import datetime

import calculations as calc
import epa_fields

# How our arithmetic and EPA's own record line up for one result.
BOTH = "both"
ONLY_OURS = "calculated only"
ONLY_EPA = "EPA only"
UNJUDGED = "EPA only, not checkable"
NEITHER = "neither"

EXPLANATIONS = {
    BOTH: "Our calculation and EPA's record agree.",
    ONLY_OURS: "The reported number is past the limit, but the file has no EPA exceedance code "
               "for it. The file does not say why, so this is not called a violation.",
    ONLY_EPA: "EPA records an exceedance, but the reported number meets the limit in the file.",
    UNJUDGED: "EPA records an exceedance, but the reported result can't show it either way. "
              "The reason is in the notes under the table.",
    NEITHER: "No exceedance by either measure.",
}


# ----------------------------------------------------------------- judging a result

def is_nondetect_code(record):
    """True when the file says "below detection" and gives no number."""
    return (calc.to_decimal(record["value"]) is None
            and record["no_data_code"] in epa_fields.NONDETECT_CODES)


def judge(record):
    """Compare one record with its limit. Returns (status, reason)."""
    if calc.to_decimal(record["limit"]) is None:
        return calc.CANNOT_TELL, "no numeric limit applies"
    if record["limit_type"] != epa_fields.ENFORCEABLE_LIMIT:
        return calc.CANNOT_TELL, "the number is an alert level, not an enforceable limit"
    if record["stay"]:
        return calc.CANNOT_TELL, "the limit was on hold (stayed)"
    if record["conflict"]:
        return calc.CANNOT_TELL, "the file holds conflicting versions of this result"
    if is_nondetect_code(record):
        return calc.CANNOT_TELL, "below detection, but the file does not give the detection level"
    if calc.to_decimal(record["value"]) is None:
        why = record["no_data_reason"] or record["no_data_code"] or "no reason given"
        return calc.CANNOT_TELL, f"no measurement was reported ({why})"
    if record["period_end"] is None or record["limit_start"] is None:
        return calc.CANNOT_TELL, "the monitoring period or the limit's start date is missing"
    if record["period_end"] < record["limit_start"]:
        return calc.CANNOT_TELL, "the period is before the limit took effect"
    # The value and the limit come from the same row, so their statistic is the same.
    return calc.compare_to_limit(
        record["value"], record["unit"], record["qualifier"], record["basis"],
        record["limit"], record["limit_unit"], record["limit_qualifier"], record["basis"])


def limit_has_lapsed(record):
    """True when the limit's end date is before the monitoring period.

    An expired permit often stays in force until a new one replaces it, and EPA's file
    keeps pairing its limits with new results. Such results are judged, and marked.
    """
    return bool(record["period_end"] and record["limit_end"]
                and record["limit_end"] < record["period_end"])


def reconcile(status, codes):
    """Line up our answer with EPA's exceedance codes for the same result."""
    epa_says_so = bool(epa_fields.EXCEEDANCE_CODES & set(codes))
    if status == calc.EXCEEDS:
        return BOTH if epa_says_so else ONLY_OURS
    if not epa_says_so:
        return NEITHER
    return ONLY_EPA if status == calc.WITHIN else UNJUDGED


# -------------------------------------------------------------------- mass loading

def plain_basis(basis):
    """Give the different names for a period average one shared name."""
    return "AVERAGE" if basis.upper() in epa_fields.AVERAGE_BASES else basis.upper()


def same_place_and_time(one, other):
    return (plain_basis(one["basis"]) == plain_basis(other["basis"])
            and all(one[name] == other[name] for name in
                    ("outfall", "location", "period_start", "period_end")))


def check_flows(records):
    """Mark each average flow that disagrees with the total for the same period."""
    totals = [r for r in records if r["parameter_code"] == epa_fields.TOTAL_FLOW_PARAMETER_CODE
              and calc.clean_unit(r["unit"]) == epa_fields.TOTAL_FLOW_UNIT]
    for flow in records:
        flow["flow_check"], flow["total_row"] = None, None
        if (flow["parameter_code"] != epa_fields.FLOW_PARAMETER_CODE
                or plain_basis(flow["basis"]) != "AVERAGE" or flow["period_start"] is None):
            continue
        matches = [t for t in totals if t["outfall"] == flow["outfall"]
                   and t["location"] == flow["location"] and t["period_end"] == flow["period_end"]
                   and t["period_start"] == flow["period_start"]]
        average = calc.convert(flow["value"], flow["unit"], "MGD")
        if len(matches) == 1 and average is not None:
            days = (flow["period_end"] - flow["period_start"]).days + 1
            flow["total_row"] = matches[0]
            flow["flow_check"] = calc.flow_agrees_with_total(average, days, matches[0]["value"])


def add_loading(record, records):
    """Work out pounds per day for a concentration result, where flow allows it."""
    record["load"], record["load_qualifier"], record["flow_rows"] = None, "", []
    family = calc.UNITS.get(calc.clean_unit(record["unit"]), ("", 0))[0]
    if family != "concentration":
        record["load_reason"] = "not reported as a concentration"
        return
    if record["conflict"]:
        record["load_reason"] = "the file holds conflicting versions of this result"
        return
    if record["period_start"] is None:
        record["load_reason"] = "the length of the monitoring period is not known"
        return
    flows = [other for other in records
             if other["parameter_code"] == epa_fields.FLOW_PARAMETER_CODE
             and same_place_and_time(record, other)]
    if len(flows) != 1 or flows[0]["conflict"]:
        record["load_reason"] = "no single matching flow result"
        return
    flow = flows[0]
    if (flow["qualifier"] or "=") != "=":
        record["load_reason"] = "the flow is not reported as a plain number"
        return
    if flow["flow_check"] is False:
        record["load_reason"] = "the reported flow disagrees with the monthly total"
        return
    period = (record["period_start"], record["period_end"])
    record["load"], record["load_qualifier"], record["load_reason"] = calc.mass_loading(
        record["value"], record["unit"], record["qualifier"], plain_basis(record["basis"]), period,
        flow["value"], flow["unit"], plain_basis(flow["basis"]), period)
    if record["load"] is not None:
        record["flow_rows"] = flow["rows"]


def reported_load(record, records):
    """The mass the facility itself reported for the same pollutant and period, if any."""
    matches = [other for other in records
               if other["parameter_code"] == record["parameter_code"]
               and same_place_and_time(record, other)
               and calc.convert(other["value"], other["unit"], "lb/d") is not None]
    return matches[0] if len(matches) == 1 else None


# ------------------------------------------------------------------------- series

def series_key(record):
    return (record["parameter"], record["outfall"], record["location"],
            record["limit_set"], record["value_type"], record["basis"])


def series_trend(records):
    """Trend for one series, with every result converted to the latest unit.

    When the file says "below detection" without giving a level, the test is run
    twice: without those results, and with them ranked lowest. A trend is reported
    only if both runs agree.
    """
    usable = [r for r in records if not r["conflict"]
              and calc.to_decimal(r["value"]) is not None and r["period_end"]]
    hidden = [r for r in records if is_nondetect_code(r) and r["period_end"]]
    if not usable:
        answer = calc.trend([])
        answer["reason"] = "there are no measured results"
        return answer, ""
    unit = usable[-1]["unit"]
    points = [(r["period_end"], calc.convert(r["value"], r["unit"], unit), r["qualifier"])
              for r in usable]
    if any(value is None for _, value, _ in points):
        answer = calc.trend([])
        answer["reason"] = "results are in units that cannot be converted to each other"
        return answer, unit
    worse_when = "falling" if usable[-1]["limit_qualifier"] in (">=", ">") else "rising"
    answer = calc.trend(points, worse_when)
    if hidden:
        lowest = min(value for _, value, _ in points)
        second = calc.trend(points + [(r["period_end"], lowest, "<") for r in hidden], worse_when)
        note = f"{len(hidden)} more result(s) below an unstated detection level"
        if second["answer"] != answer["answer"]:
            second.update(answer=calc.CANNOT_TELL, reason=note + ", and they change the answer")
        elif second["answer"] != calc.CANNOT_TELL:
            second["reason"] += f"; {note}"
        answer = second
    has_limit = any(calc.to_decimal(r["limit"]) is not None for r in records)
    if not has_limit and answer["answer"] in ("getting worse", "improving"):
        # With no limit, up is not known to be worse, so only the direction is given.
        answer["answer"] = "rising" if answer["s"] > 0 else "falling"
    return answer, unit


def missing_periods(records, last_day):
    """Monitoring periods with no line in the file, between the first line and last_day."""
    ends = sorted({r["period_end"] for r in records if r["period_end"]})
    months = records[0]["period_months"]
    if not ends or not months.isdigit() or int(months) < 1:
        return []
    missing, count = [], ends[0].year * 12 + ends[0].month - 1
    while True:
        count += int(months)
        year, month = count // 12, count % 12 + 1
        end = datetime.date(year, month, calendar.monthrange(year, month)[1])
        if end > last_day:
            return missing
        if end not in ends:
            missing.append(end)


def analyse(permit):
    """Run every check for one permit. Returns the results the report and app show."""
    records = [dict(record) for record in permit["records"]]
    check_flows(records)
    for record in records:
        record["status"], record["reason"] = judge(record)
        record["lapsed"] = limit_has_lapsed(record)
        record["percent"] = None
        if record["status"] == calc.EXCEEDS:
            record["percent"] = calc.percent_past_limit(
                record["value"], record["unit"], record["limit"],
                record["limit_unit"], record["limit_qualifier"])
        record["match"] = reconcile(record["status"], record["codes"])
        add_loading(record, records)

    dates = [record["period_end"] for record in records if record["period_end"]]
    first, last = (min(dates), max(dates)) if dates else (None, None)

    groups = {}
    for record in sorted(records, key=lambda item: (str(item["period_end"]), item["row"])):
        groups.setdefault(series_key(record), []).append(record)

    series = []
    for key, members in sorted(groups.items()):
        trend, unit = series_trend(members)
        with_limit = [m for m in members if calc.to_decimal(m["limit"]) is not None]
        series.append({
            "key": key, "parameter": key[0], "outfall": key[1], "location": key[2],
            "basis": key[5], "unit": unit, "records": members,
            "summary": calc.summarise([(m["status"], m["percent"]) for m in with_limit]),
            "below_detection": sum(is_nondetect_code(m) for m in with_limit),
            "missing_periods": missing_periods(members, last) if last else [],
            "epa_exceedances": sum(m["match"] in (BOTH, ONLY_EPA, UNJUDGED) for m in members),
            "trend": trend,
        })

    return {
        "permit": permit,
        "records": records,
        "series": series,
        "problems": [item for item in series
                     if item["summary"]["exceedances"] or item["epa_exceedances"]],
        "exceedances": sorted((r for r in records if r["match"] != NEITHER),
                              key=lambda r: (r["parameter"], str(r["period_end"]), r["row"])),
        "missing_reports": [r for r in records
                            if epa_fields.MISSING_REPORT_CODES & set(r["codes"])],
        "doubtful_flows": [r for r in records if r["flow_check"] is False],
        "first_period": first,
        "last_period": last,
    }
