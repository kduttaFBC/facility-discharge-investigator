"""The only file that knows EPA's own column names and codes.

The column names were checked on 26 December 2026 against real downloads for nine
permits. The codes come from the data dictionary on EPA's Effluent Charts Help page:
https://echo.epa.gov/help/reports/effluent-charts-help
If EPA changes its files, this is the one file to change. The loader stops with a
clear message when a needed column is missing.
"""

# our name: EPA's column name in the effluent chart download
COLUMNS = {
    "permit_id": "npdes_id",
    "outfall": "perm_feature_nmbr",
    "location": "monitoring_location_desc",
    "parameter_code": "parameter_code",
    "parameter": "parameter_desc",
    "limit_set": "limit_set_id",
    "limit_type": "limit_type_code",
    "stay": "stay_type_code",
    "season": "limit_season_id",
    "limit_start": "limit_begin_date",
    "limit_end": "limit_end_date",
    "period_months": "nmbr_of_submission",
    "period_end": "monitoring_period_end_date",
    "value_type": "limit_value_type_code",
    "basis": "statistical_base_short_desc",
    "limit": "limit_value_nmbr",
    "limit_unit": "limit_unit_desc",
    "limit_qualifier": "limit_value_qualifier_code",
    "value_id": "dmr_value_id",
    "value": "dmr_value_nmbr",
    "unit": "dmr_unit_desc",
    "qualifier": "dmr_value_qualifier_code",
    "no_data_code": "nodi_code",
    "no_data_reason": "nodi_desc",
    "epa_percent": "exceedence_pct",
    "violation_code": "violation_code",
    "violation": "violation_desc",
    "severity": "violation_severity",
}

# Facility details, from the top of the effluent chart JSON answer ("Results").
FACILITY_FIELDS = {
    "Name": "CWPName",
    "Street": "CWPStreet",
    "City": "CWPCity",
    "State": "CWPState",
    "Permit status": "CWPPermitStatusDesc",
    "Permit type": "CWPPermitTypeDesc",
}

# More details, from the facility report JSON answer (one entry per permit).
PERMIT_FIELDS = {
    "County": "FacilityCountyName",
    "Industry code (SIC)": "SIC",
    "Current permit expires": "ExpDate",
    "EPA's status note": "FacilityStatus",
}

FLOW_PARAMETER_CODE = "50050"          # average flow, usually million gallons per day
TOTAL_FLOW_PARAMETER_CODE = "51500"    # total flow for the period, million gallons
TOTAL_FLOW_UNIT = "mgal"

# Different names for "the average over the whole monitoring period".
AVERAGE_BASES = {"MO AVG", "DAILY AV", "AVERAGE"}

# "ENF" is an enforceable limit. "ALR" is an alert level, which EPA does not enforce.
ENFORCEABLE_LIMIT = "ENF"

# Codes used in place of a number when a pollutant was looked for and not measured.
NONDETECT_CODES = {"B", "Q"}

# EPA's codes for "the reported number is past the limit" and "no report arrived".
EXCEEDANCE_CODES = {"E90"}
MISSING_REPORT_CODES = {"D80", "D90"}

DATE_FORMATS = ["%m/%d/%Y", "%Y-%m-%d"]
