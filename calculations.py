"""Every formula in the project lives here. No AI and no internet are used.

Three rules hold throughout:
  1. If something needed is missing or does not match, the answer is
     "cannot tell" with a reason. Nothing is estimated.
  2. "Exceeds" here means "our arithmetic shows the reported number is past the
     limit". It is not a legal finding. EPA's own violation codes are kept apart.
  3. Numbers are Python Decimals, not floats, because 0.0041 * 1000 as a float is
     4.1000000000000005, which would look like it exceeds a limit of 4.1.
"""

import math
from decimal import Decimal, InvalidOperation

EXCEEDS = "exceeds"
WITHIN = "within"
CANNOT_TELL = "cannot tell"

# Each unit belongs to a family. Only units in the same family can be converted.
# The number is how many "base units" one of that unit is worth.
UNITS = {
    "g/l": ("concentration", Decimal("1000")),     # base unit: mg/L
    "mg/l": ("concentration", Decimal("1")),
    "ug/l": ("concentration", Decimal("0.001")),
    "ng/l": ("concentration", Decimal("0.000001")),
    "pg/l": ("concentration", Decimal("0.000000001")),
    "lb/d": ("mass", Decimal("1")),                # base unit: lb/day
    "kg/d": ("mass", Decimal("2.20462262")),
    "g/d": ("mass", Decimal("0.00220462262")),
    "mgd": ("flow", Decimal("1")),                 # base unit: million gallons/day
    "gpd": ("flow", Decimal("0.000001")),
}

# 1 mg/L in 1 million gallons of water weighs 8.34 pounds.
POUNDS_FACTOR = Decimal("8.34")

FEWEST_POINTS_FOR_TREND = 10
TREND_P_VALUE = 0.05


# ---------------------------------------------------------------- reading values

def to_decimal(value):
    """Turn a value into a Decimal, or None if it is blank or not a number."""
    if value is None:
        return None
    try:
        number = Decimal(str(value).strip().replace(",", ""))
    except InvalidOperation:
        return None
    return number if number.is_finite() else None


def clean_unit(unit):
    """Make unit spellings match, for example 'MG/L ' becomes 'mg/l'."""
    text = str(unit or "").strip().lower().replace("µ", "u").replace("μ", "u")
    return text.replace("lb/day", "lb/d").replace("kg/day", "kg/d").replace("g/day", "g/d")


def convert(value, from_unit, to_unit):
    """Convert a value between units. Returns None if the units are incompatible."""
    number = to_decimal(value)
    old, new = clean_unit(from_unit), clean_unit(to_unit)
    if number is None or not old or not new:
        return None
    if old == new:
        return number
    if old not in UNITS or new not in UNITS:
        return None
    old_family, old_size = UNITS[old]
    new_family, new_size = UNITS[new]
    if old_family != new_family:
        return None
    return number * old_size / new_size


# ------------------------------------------------------------- comparing to limits

def compare_to_limit(measured, measured_unit, measured_qualifier, measured_basis,
                     limit, limit_unit, limit_qualifier, limit_basis):
    """Compare one reported result with one permit limit.

    measured_qualifier: "" or "=" for a plain number, "<" or "<=" when the true
        value is somewhere below, ">" or ">=" when it is somewhere above.
        Anything else, such as "E" for estimated, is not judged.
    limit_qualifier: "<=" or "<" for a maximum, ">=" or ">" for a minimum.
    basis: the kind of statistic, such as "MO AVG" or "DAILY MX". A monthly
        average is never judged against a daily maximum.

    Returns (status, reason).
    """
    value = to_decimal(measured)
    limit_value = to_decimal(limit)
    if value is None:
        return CANNOT_TELL, "no measurement was reported"
    if limit_value is None:
        return CANNOT_TELL, "no numeric limit applies"
    if not measured_basis or not limit_basis:
        return CANNOT_TELL, "the kind of statistic is not stated"
    if measured_basis.strip().upper() != limit_basis.strip().upper():
        return CANNOT_TELL, f"{measured_basis} cannot be judged against a {limit_basis} limit"

    value = convert(value, measured_unit, limit_unit)
    if value is None:
        return CANNOT_TELL, f"units do not match: {measured_unit!r} and {limit_unit!r}"

    qualifier = (measured_qualifier or "=").strip()
    if qualifier not in ("=", "<", "<=", ">", ">="):
        return CANNOT_TELL, f"unrecognised result qualifier {qualifier!r}"

    # Would a result of exactly `value` be past the limit?
    # `clear` allows for a "<" or ">" result, which can never be exactly `value`.
    if limit_qualifier in ("<=", "<"):
        past_limit = value > limit_value or (limit_qualifier == "<" and value == limit_value)
        clear = past_limit or (qualifier == ">" and value == limit_value)
        if qualifier in ("<", "<="):
            # The true value is lower than `value`, so it is safe only if `value` is.
            if not past_limit or (qualifier == "<" and value == limit_value):
                return WITHIN, "reported as below a value that meets the limit"
            return CANNOT_TELL, "reported only as below a value that is past the limit"
        if qualifier in (">", ">="):
            if clear:
                return EXCEEDS, "reported as above a value at or past the limit"
            return CANNOT_TELL, "reported only as above a value that meets the limit"
    elif limit_qualifier in (">=", ">"):
        past_limit = value < limit_value or (limit_qualifier == ">" and value == limit_value)
        clear = past_limit or (qualifier == "<" and value == limit_value)
        if qualifier in (">", ">="):
            if not past_limit or (qualifier == ">" and value == limit_value):
                return WITHIN, "reported as above a value that meets the minimum"
            return CANNOT_TELL, "reported only as above a value that is past the minimum"
        if qualifier in ("<", "<="):
            if clear:
                return EXCEEDS, "reported as below a value at or past the minimum"
            return CANNOT_TELL, "reported only as below a value that meets the minimum"
    else:
        return CANNOT_TELL, f"unrecognised limit qualifier {limit_qualifier!r}"

    if past_limit:
        return EXCEEDS, "the reported value is past the limit"
    return WITHIN, "the reported value meets the limit"


def percent_past_limit(measured, measured_unit, limit, limit_unit, limit_qualifier):
    """How far past the limit a result is, as a percent of the limit.

    Maximum limit:  (measured - limit) / limit * 100
    Minimum limit:  (limit - measured) / limit * 100

    Returns None when there is no fair answer: a limit of zero, units that do
    not match, or pH (its scale is logarithmic, so a percent would mislead).
    """
    limit_value = to_decimal(limit)
    value = convert(measured, measured_unit, limit_unit)
    if value is None or limit_value is None or limit_value <= 0:
        return None
    if clean_unit(limit_unit) in ("su", "s.u.", "ph"):
        return None
    if limit_qualifier in ("<=", "<"):
        return (value - limit_value) / limit_value * 100
    if limit_qualifier in (">=", ">"):
        return (limit_value - value) / limit_value * 100
    return None


def limit_in_effect(limits, day):
    """Pick the limit that applied on a given day.

    limits: a list of dictionaries with "start" and "end" dates ("end" may be
        None while a limit is still running), all for one outfall, pollutant
        and statistic.
    Returns (limit, reason). The limit is None if none applied, or if several
    different ones did, because choosing between them would be a guess.
    """
    matches = [item for item in limits
               if item["start"] <= day and (item["end"] is None or day <= item["end"])]
    if not matches:
        return None, "no limit was in effect on that date"
    different = {(to_decimal(item["value"]), clean_unit(item["unit"]), item["qualifier"])
                 for item in matches}
    if len(different) > 1:
        return None, "more than one different limit was in effect on that date"
    return matches[0], "one limit was in effect"


# -------------------------------------------------------------------- mass loading

def mass_loading(concentration, concentration_unit, concentration_qualifier,
                 concentration_basis, concentration_period,
                 flow, flow_unit, flow_basis, flow_period):
    """Pounds per day = concentration (mg/L) * flow (million gallons/day) * 8.34

    A period is a (first day, last day) pair. Both numbers must cover the same
    period and be the same kind of statistic, or no loading is calculated.
    Returns (pounds_per_day, qualifier, reason). A nondetect keeps its "<", so
    "<5 lb/day" means the load is somewhere below 5.
    """
    if to_decimal(concentration) is None:
        return None, "", "no concentration was reported"
    if to_decimal(flow) is None:
        return None, "", "no flow was reported"
    if concentration_period != flow_period:
        return None, "", "concentration and flow cover different periods"
    if (concentration_basis or "").strip().upper() != (flow_basis or "").strip().upper():
        return None, "", "concentration and flow are different kinds of statistic"
    milligrams = convert(concentration, concentration_unit, "mg/L")
    if milligrams is None:
        return None, "", f"cannot convert {concentration_unit!r} to mg/L"
    million_gallons = convert(flow, flow_unit, "MGD")
    if million_gallons is None:
        return None, "", f"cannot convert {flow_unit!r} to MGD"
    qualifier = (concentration_qualifier or "=").strip()
    if qualifier not in ("=", "<", "<=", ">", ">="):
        return None, "", f"unrecognised result qualifier {qualifier!r}"
    pounds = milligrams * million_gallons * POUNDS_FACTOR
    return pounds, "" if qualifier == "=" else qualifier, "calculated"


def flow_agrees_with_total(average_mgd, days, total_million_gallons):
    """Check a reported average flow against the reported total for the same period.

    average flow * number of days should come close to the total. The two are
    said to agree when they are within 10 percent of the total. This catches
    typing slips, such as a monthly total entered where the average belongs.
    Returns True, False, or None if either number is missing.
    """
    average, total = to_decimal(average_mgd), to_decimal(total_million_gallons)
    if average is None or total is None or total <= 0:
        return None
    return abs(average * days - total) <= total * Decimal("0.10")


# --------------------------------------------------------------------------- trend

def count_pairs(values):
    """Mann-Kendall S and its variance, for values in date order.

    Compare every pair. Add 1 when the later value is higher, subtract 1 when it is
    lower, add 0 when they tie. The total is S.
        Var(S) = [ n(n-1)(2n+5) - sum of t(t-1)(2t+5) for each group of t ties ] / 18
    """
    n, s = len(values), 0
    for earlier in range(n):
        for later in range(earlier + 1, n):
            if values[later] > values[earlier]:
                s += 1
            elif values[later] < values[earlier]:
                s -= 1
    ties = sum(t * (t - 1) * (2 * t + 5) for t in (values.count(v) for v in set(values)))
    return s, (n * (n - 1) * (2 * n + 5) - ties) / 18


def two_sided_p_value(s, variance):
    """Z = (S - 1) / sqrt(Var) if S > 0, (S + 1) / sqrt(Var) if S < 0, and 0 if S = 0."""
    if s == 0 or variance == 0:
        return 1.0
    z = (s - math.copysign(1, s)) / math.sqrt(variance)
    return math.erfc(abs(z) / math.sqrt(2))


def trend(points, worse_when="rising"):
    """Test whether results are drifting up or down.

    points: a list of (date, value, qualifier), all in the same unit.
    worse_when: "rising" for a maximum limit, "falling" for a minimum limit.

    Two tests are run, and a trend is reported only if both have p below 0.05:
      1. Mann-Kendall, on all results in date order.
      2. Seasonal Kendall, which compares each month only with the same month in
         other years (January with January) and adds up S and Var(S). This stops a
         record that starts in winter and ends in summer from looking like a trend.
    If no month appears twice, the second test can't be run, and the reason says so.

    Nondetects: every result below the highest detection limit is treated as a
    tie, because their true order is unknown.

    The slope is the middle value of all pairwise slopes (Theil-Sen), in units
    per year. It is left out when there are nondetects.
    """
    result = {"answer": CANNOT_TELL, "reason": "", "n": 0, "s": None, "p_value": None,
              "seasonal_p_value": None, "slope_per_year": None}
    clean = [(day, to_decimal(value), (qualifier or "=").strip().replace("<=", "<"))
             for day, value, qualifier in sorted(points, key=lambda point: point[0])
             if to_decimal(value) is not None]
    result["n"] = n = len(clean)
    if n < FEWEST_POINTS_FOR_TREND:
        result["reason"] = f"only {n} results, and at least {FEWEST_POINTS_FOR_TREND} are needed"
        return result
    if any(qualifier not in ("=", "<") for _, _, qualifier in clean):
        result["reason"] = "some results have a qualifier that cannot be ranked"
        return result
    if len({day for day, _, _ in clean}) < n:
        result["reason"] = "two results share a date, so their order is unknown"
        return result

    detection_limits = [value for _, value, qualifier in clean if qualifier == "<"]
    highest = max(detection_limits) if detection_limits else None
    # A nondetect, or a detected value below the highest detection limit, becomes -1.
    ranks = [Decimal(-1) if highest is not None and (qualifier == "<" or value < highest)
             else value for _, value, qualifier in clean]

    s, variance = count_pairs(ranks)
    result["s"], result["p_value"] = s, two_sided_p_value(s, variance)
    if variance == 0:
        result.update(answer="no clear trend", reason=(
            "every result ties" if highest is None
            else "the highest nondetect hides any change below it"))
        return result

    by_month = {}
    for (day, _, _), rank in zip(clean, ranks):
        by_month.setdefault(day.month, []).append(rank)
    pairs = [count_pairs(values) for values in by_month.values() if len(values) > 1]
    if pairs:
        result["seasonal_p_value"] = two_sided_p_value(
            sum(month_s for month_s, _ in pairs), sum(month_var for _, month_var in pairs))

    if highest is None:
        slopes = sorted(
            float(clean[later][1] - clean[earlier][1])
            / ((clean[later][0] - clean[earlier][0]).days / 365.25)
            for earlier in range(n) for later in range(earlier + 1, n))
        middle = len(slopes) // 2
        result["slope_per_year"] = (slopes[middle] if len(slopes) % 2
                                    else (slopes[middle - 1] + slopes[middle]) / 2)

    direction = "rising" if s > 0 else "falling"
    if result["p_value"] >= TREND_P_VALUE:
        result.update(answer="no clear trend", reason="the ups and downs could be chance")
    elif pairs and result["seasonal_p_value"] >= TREND_P_VALUE:
        result.update(answer="no clear trend",
                      reason=f"results are {direction}, but the seasons could explain it")
    else:
        result.update(answer="getting worse" if direction == worse_when else "improving",
                      reason=f"results are {direction}")
        if not pairs:
            result["reason"] += ", not checked for seasons"
    return result


# ------------------------------------------------------------------------- summary

def summarise(comparisons):
    """Count the outcomes of many comparisons.

    comparisons: a list of (status, percent_past_limit or None).
    The exceedance rate leaves out results that could not be judged, and the
    summary always says how many those were.
    """
    statuses = [status for status, _ in comparisons]
    exceeded = statuses.count(EXCEEDS)
    judged = exceeded + statuses.count(WITHIN)
    percents = [percent for status, percent in comparisons
                if status == EXCEEDS and percent is not None]
    return {
        "results": len(comparisons),
        "judged": judged,
        "exceedances": exceeded,
        "cannot_tell": statuses.count(CANNOT_TELL),
        "percent_of_judged": Decimal(exceeded) / judged * 100 if judged else None,
        "worst_percent_past_limit": max(percents) if percents else None,
    }
