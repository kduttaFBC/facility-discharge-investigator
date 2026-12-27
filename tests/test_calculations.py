"""Hand-checked examples for every formula.

The expected answers were worked out on paper from the formula in each comment.
They are typed in as numbers and never calculated by the code being tested.
"""

import sys
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from calculations import (CANNOT_TELL, EXCEEDS, WITHIN, compare_to_limit, convert,
                          flow_agrees_with_total, limit_in_effect, mass_loading, percent_past_limit,
                          summarise, to_decimal, trend)

JANUARY = (date(2025, 1, 1), date(2025, 1, 31))
QUARTER_ONE = (date(2025, 1, 1), date(2025, 3, 31))


def check(value, limit=10, unit="mg/L", limit_unit="mg/L", qualifier="",
          limit_qualifier="<=", basis="MO AVG", limit_basis="MO AVG"):
    return compare_to_limit(value, unit, qualifier, basis,
                            limit, limit_unit, limit_qualifier, limit_basis)[0]


# ------------------------------------------------------------- reading and converting

@pytest.mark.parametrize("text, expected", [
    ("12.5", Decimal("12.5")), ("1,200", Decimal("1200")), (0, Decimal("0")),
    ("", None), (None, None), ("NODI", None), (float("nan"), None),
])
def test_to_decimal(text, expected):
    assert to_decimal(text) == expected


@pytest.mark.parametrize("value, old, new, expected", [
    ("2.5", "mg/L", "ug/L", "2500"),         # 2.5 * 1000
    ("750", "ug/L", "mg/L", "0.75"),         # 750 / 1000
    ("0.0041", "mg/L", "ug/L", "4.1"),       # a float would give 4.1000000000000005
    ("10", "kg/d", "lb/d", "22.0462262"),    # 10 * 2.20462262
    ("500000", "gpd", "MGD", "0.5"),         # 500,000 / 1,000,000
    ("7.2", "SU", "SU", "7.2"),              # same unit, unknown family
])
def test_convert(value, old, new, expected):
    assert convert(value, old, new) == Decimal(expected)


@pytest.mark.parametrize("old, new", [
    ("mg/L", "lb/d"), ("mg/L", "MGD"), ("SU", "mg/L"), ("", "mg/L"), ("mg/L", None),
])
def test_incompatible_units_give_no_answer(old, new):
    assert convert("5", old, new) is None


# ------------------------------------------------------------------ comparing to limits

def test_plain_maximum_limit():
    assert check("10.1") == EXCEEDS
    assert check("10") == WITHIN            # equal to a "<=" limit meets it
    assert check("10", limit_qualifier="<") == EXCEEDS
    assert check("0") == WITHIN


def test_minimum_limit():
    # A pH floor of 6.0
    assert check("5.9", 6, "SU", "SU", limit_qualifier=">=") == EXCEEDS
    assert check("6.0", 6, "SU", "SU", limit_qualifier=">=") == WITHIN


def test_unit_conversion_does_not_invent_an_exceedance():
    assert check("0.0041", "4.1", "mg/L", "ug/L") == WITHIN
    assert check("0.0042", "4.1", "mg/L", "ug/L") == EXCEEDS


def test_nondetects():
    assert check("5", qualifier="<") == WITHIN        # below 5, so below 10
    assert check("10", qualifier="<") == WITHIN       # below 10
    assert check("25", qualifier="<") == CANNOT_TELL  # could be 3 or could be 20


def test_greater_than_results():
    assert check("10", qualifier=">") == EXCEEDS      # above 10
    assert check("8", qualifier=">") == CANNOT_TELL
    # Against a minimum, the two signs swap roles.
    assert check("6", 6, "SU", "SU", ">", ">=") == WITHIN
    assert check("5", 6, "SU", "SU", "<", ">=") == EXCEEDS
    assert check("7", 6, "SU", "SU", "<", ">=") == CANNOT_TELL


def test_at_most_and_at_least_results():
    # "<=" and ">=" results may be exactly the number given, which matters at the limit.
    assert check("10", qualifier="<=") == WITHIN
    assert check("10", qualifier="<=", limit_qualifier="<") == CANNOT_TELL
    assert check("10", qualifier="<", limit_qualifier="<") == WITHIN
    assert check("10", qualifier=">=") == CANNOT_TELL    # exactly 10 would meet the limit
    assert check("16000", 10000, qualifier=">=") == EXCEEDS
    assert check("6", 6, "SU", "SU", ">=", ">=") == WITHIN
    assert check("6", 6, "SU", "SU", "<=", ">=") == CANNOT_TELL
    assert check("6", 6, "SU", "SU", "<", ">=") == EXCEEDS


def test_a_limit_of_zero_cannot_be_confirmed_by_a_nondetect():
    # Real case: chlorine reported as "<0.01" against a limit of 0.
    assert check("0.01", 0, qualifier="<") == CANNOT_TELL
    assert check("0", 0, qualifier="<=") == WITHIN


def test_things_that_must_never_be_compared():
    assert check("50", basis="DAILY MX", limit_basis="MO AVG") == CANNOT_TELL
    assert check("50", unit="lb/d", limit_unit="mg/L") == CANNOT_TELL
    assert check("50", basis="") == CANNOT_TELL
    assert check("50", qualifier="E") == CANNOT_TELL     # estimated
    assert check("50", qualifier="T") == CANNOT_TELL     # too numerous to count
    assert check("50", limit_qualifier="?") == CANNOT_TELL


def test_missing_values_are_not_treated_as_zero():
    assert check(None) == CANNOT_TELL
    assert check("") == CANNOT_TELL
    assert check("50", limit=None) == CANNOT_TELL


def test_percent_past_limit():
    # (15 - 10) / 10 * 100 = 50
    assert percent_past_limit("15", "mg/L", "10", "mg/L", "<=") == 50
    # 12 ug/L is 0.012 mg/L. (0.012 - 0.010) / 0.010 * 100 = 20
    assert percent_past_limit("12", "ug/L", "0.010", "mg/L", "<=") == 20
    # Minimum of 85, measured 68: (85 - 68) / 85 * 100 = 20
    assert percent_past_limit("68", "%", "85", "%", ">=") == 20


def test_percent_has_no_answer_for_ph_zero_limits_or_wrong_units():
    assert percent_past_limit("9.5", "SU", "9", "SU", "<=") is None
    assert percent_past_limit("1", "mg/L", "0", "mg/L", "<=") is None
    assert percent_past_limit("1", "lb/d", "1", "mg/L", "<=") is None


# ------------------------------------------------------------------ changing permit limits

def test_changing_permit_limits():
    old = {"start": date(2020, 1, 1), "end": date(2024, 12, 31),
           "value": "30", "unit": "mg/L", "qualifier": "<="}
    new = {"start": date(2025, 1, 1), "end": None,
           "value": "20", "unit": "mg/L", "qualifier": "<="}
    assert limit_in_effect([old, new], date(2024, 12, 31))[0] is old
    assert limit_in_effect([old, new], date(2025, 1, 1))[0] is new
    assert limit_in_effect([old, new], date(2019, 6, 1))[0] is None
    # The same result of 25 met the old limit and is past the new one.
    assert check("25", old["value"]) == WITHIN
    assert check("25", new["value"]) == EXCEEDS


def test_overlapping_limits_are_not_guessed_between():
    first = {"start": date(2025, 1, 1), "end": None,
             "value": "30", "unit": "mg/L", "qualifier": "<="}
    second = dict(first, value="20")
    assert limit_in_effect([first, second], date(2025, 6, 1))[0] is None
    assert limit_in_effect([first, dict(first)], date(2025, 6, 1))[0] is first


# ----------------------------------------------------------------------------- mass loading

def load(concentration="20", unit="mg/L", qualifier="", basis="MO AVG", period=JANUARY,
         flow="2", flow_unit="MGD", flow_basis="MO AVG", flow_period=JANUARY):
    return mass_loading(concentration, unit, qualifier, basis, period,
                        flow, flow_unit, flow_basis, flow_period)


def test_mass_loading():
    # 20 mg/L * 2 MGD * 8.34 = 333.6 lb/day
    assert load()[:2] == (Decimal("333.6"), "")
    # 500 ug/L is 0.5 mg/L. 0.5 * 1.5 * 8.34 = 6.255 lb/day
    assert load("500", "ug/L", flow="1.5")[0] == Decimal("6.255")
    # 250,000 gpd is 0.25 MGD. 20 * 0.25 * 8.34 = 41.7 lb/day
    assert load(flow="250000", flow_unit="gpd")[0] == Decimal("41.7")
    assert load(flow="0")[0] == 0


def test_mass_loading_keeps_the_nondetect_sign():
    assert load("5", qualifier="<")[:2] == (Decimal("83.4"), "<")  # 5 * 2 * 8.34


def test_mass_loading_refuses_mismatched_or_missing_flow():
    assert load(flow=None)[0] is None
    assert load(flow="")[0] is None
    assert load(flow_period=QUARTER_ONE)[0] is None
    assert load(flow_basis="DAILY MX")[0] is None
    assert load(unit="SU")[0] is None
    assert load(flow_unit="mg/L")[0] is None


def test_flow_against_total():
    # Real case: 0.55 MGD * 31 days = 17.05, and the total was 16.912. Within 10%.
    assert flow_agrees_with_total("0.55", 31, "16.912") is True
    # Real case: the total, 20.423, was entered as the average. 20.423 * 31 = 633.
    assert flow_agrees_with_total("20.423", 31, "20.423") is False
    assert flow_agrees_with_total("1.1", 10, "10") is True       # exactly 10% over
    assert flow_agrees_with_total("1.11", 10, "10") is False
    assert flow_agrees_with_total(None, 31, "20") is None
    assert flow_agrees_with_total("1", 31, "0") is None


# ------------------------------------------------------------------------------------ trend

def monthly(values, qualifiers=None):
    qualifiers = qualifiers or [""] * len(values)
    return [(date(2024 + i // 12, i % 12 + 1, 1), value, qualifier)
            for i, (value, qualifier) in enumerate(zip(values, qualifiers))]


def test_steady_rise():
    # 10 rising values: all 45 pairs go up, so S = 45.
    # Var = 10 * 9 * 25 / 18 = 125.  Z = 44 / 11.18034 = 3.93548.  p = 0.0000830
    result = trend(monthly(range(1, 11)))
    assert result["s"] == 45
    assert result["p_value"] == pytest.approx(0.0000830, abs=0.0000005)
    assert result["answer"] == "getting worse"
    assert trend(monthly(range(1, 11)), worse_when="falling")["answer"] == "improving"
    assert trend(monthly(range(10, 0, -1)))["answer"] == "improving"


def test_trend_with_ties():
    # 1,1,2,...,9: one tied pair, so S = 45 - 1 = 44.
    # Var = (10*9*25 - 2*1*9) / 18 = 2232 / 18 = 124.
    # Z = 43 / 11.13553 = 3.86151.  p = 0.000113
    result = trend(monthly([1, 1, 2, 3, 4, 5, 6, 7, 8, 9]))
    assert result["s"] == 44
    assert result["p_value"] == pytest.approx(0.000113, abs=0.000001)


def test_up_and_down_is_not_a_trend():
    # 1,2,1,2,...: every (1 then 2) pair adds 1, every (2 then 1) pair takes 1.
    # Rising pairs 5+4+3+2+1 = 15, falling pairs 4+3+2+1 = 10, so S = 5.
    result = trend(monthly([1, 2] * 5))
    assert result["s"] == 5
    assert result["answer"] == "no clear trend"


def test_seasons_do_not_look_like_a_trend():
    # A record that starts in winter and ends in summer, with three identical years.
    # Results rise from January to August. The first year lacks its summer and the last
    # lacks its winter end, so the plain test alone sees a rise.
    year = [1, 2, 3, 4, 5, 6, 7, 8, 3, 2, 1.5, 1.2]
    points = monthly(year + year + year[:8])[:]
    points = [p for p in points if not (p[0].year == 2024 and p[0].month in (5, 6, 7, 8))]
    result = trend(points)
    assert result["p_value"] < 0.05
    assert result["seasonal_p_value"] == 1.0
    assert result["answer"] == "no clear trend"


def test_a_rise_in_every_month_passes_both_tests():
    # 24 rising months. Each month appears twice and rises once, so the seasonal S is 12.
    # Var for n = 2 is 2 * 1 * 9 / 18 = 1, and 12 months give 12.
    # Z = 11 / 3.46410 = 3.17543.  p = 0.0014961
    result = trend(monthly(range(24)))
    assert result["seasonal_p_value"] == pytest.approx(0.0014961, abs=0.000001)
    assert result["answer"] == "getting worse"


def test_slope_uses_real_dates():
    # 1 unit every 365.25/12 days is 12 per year. Days are whole, so use exact steps:
    # 10 results, 73 days apart, each 2 higher: 2 / (73 / 365.25) = 10.00685 per year
    start = date(2023, 1, 1).toordinal()
    points = [(date.fromordinal(start + 73 * i), 2 * i, "") for i in range(10)]
    assert trend(points)["slope_per_year"] == pytest.approx(10.00685, abs=0.00001)


def test_better_lab_methods_do_not_look_like_an_improvement():
    # All nondetects, but the detection limit fell from 10 to 1. No real change.
    result = trend(monthly([10] * 5 + [1] * 5, ["<"] * 10))
    assert result["s"] == 0
    assert result["answer"] == "no clear trend"
    assert result["slope_per_year"] is None


def test_too_few_or_missing_results():
    assert trend(monthly(range(9)))["answer"] == CANNOT_TELL
    with_gaps = monthly([1, None, 2, "", 3, 4, 5, 6, 7, 8, 9])
    assert trend(with_gaps)["n"] == 9        # gaps are skipped, not counted as zero
    assert trend(with_gaps)["answer"] == CANNOT_TELL
    assert trend([])["answer"] == CANNOT_TELL


# ---------------------------------------------------------------------------------- summary

def test_summary_leaves_out_what_could_not_be_judged():
    result = summarise([(EXCEEDS, Decimal(50)), (EXCEEDS, None), (WITHIN, None),
                        (WITHIN, None), (CANNOT_TELL, None)])
    assert (result["results"], result["judged"], result["cannot_tell"]) == (5, 4, 1)
    assert result["exceedances"] == 2
    assert result["percent_of_judged"] == 50      # 2 of the 4 that could be judged
    assert result["worst_percent_past_limit"] == 50


def test_summary_of_nothing():
    assert summarise([])["percent_of_judged"] is None
