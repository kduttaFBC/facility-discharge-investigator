"""Background on pollutants and on one facility, with sources.

These notes are written by hand, and every fact carries its source. A pollutant
or facility without a note is shown as having none. Nothing is generated.
All sources were read on 26 December 2026.
"""

# ------------------------------------------------------------------------ sources

TURBIDITY = ("EPA fact sheet on turbidity, 841F21007D",
             "https://www.epa.gov/system/files/documents/2021-07/parameter-factsheet_turbidity.pdf")
SLUDGE = ("Richard, Activated Sludge Microbiology Problems and Their Control, 2003",
          "https://extapps.dec.ny.gov/docs/water_pdf/drrichard1.pdf")
CYANIDE_GOAL = ("San Francisco Bay Basin Plan, Table 3-3C",
                "https://www.waterboards.ca.gov/rwqcb2/water_issues/programs/planningtmdls/"
                "basinplan/web/tab/tab_3-03c.pdf")
CYANIDE_BAY = ("San Francisco Bay Water Board staff summary, December 2006",
               "https://www.waterboards.ca.gov/rwqcb2/board_info/agendas/2006/December/6_SSR.pdf")
CYANIDE_LAB = ("Wistrom and Carmona, Cyanide Compliance: Some Problems and Some Solutions, 2014",
               "https://www.waterboards.ca.gov/rwqcb7/water_issues/programs/npdes/docs/"
               "cyanide_compliance.pdf")
DISINFECTION = ("EPA fact sheet on disinfection for small systems, 832-F-03-024",
                "https://19january2021snapshot.epa.gov/sites/static/files/2015-06/documents/"
                "disinfection_small.pdf")
RECREATION = ("EPA Recreational Water Quality Criteria, 2012",
              "https://epa.gov/sites/default/files/2015-10/documents/rwqc2012.pdf")
NEW_PERMIT = ("San Francisco Bay Water Board Order R2-2026-0019",
              "https://www.waterboards.ca.gov/sanfranciscobay/board_decisions/adopted_orders/"
              "2026/R2-2026-0019.pdf")
OLD_PERMIT = ("Draft of Order R2-2018-0012, April 2018",
              "https://waterboards.ca.gov/rwqcb2/board_info/agendas/2018/April/C&HSugar/"
              "CH%20Sugar_TOrder.pdf")
SETTLEMENT = ("San Francisco Bay Water Board Order R2-2025-1022",
              "https://www.waterboards.ca.gov/rwqcb2/board_decisions/adopted_orders/2025/"
              "R2-2025-1022.pdf")
CONTINUATION = ("California Code of Regulations, title 23, section 2235.4",
                "https://regulations.justia.com/states/california/title-23/division-3/chapter-9/"
                "article-3/section-2235-4")
EPA_CASE = ("JD Supra summary of EPA docket CWA-09-2026-0002",
            "https://www.jdsupra.com/legalnews/clean-water-act-enforcement-u-s-7843806/")
CHARTS_HELP = ("EPA Effluent Charts Help", "https://echo.epa.gov/help/reports/effluent-charts-help")

# --------------------------------------------------------------------- pollutants

# The key is EPA's parameter code.
NOTES = {
    "00530": {
        "effects": [
            ("Suspended particles can damage fish gills, clog filter feeders, and cut the light "
             "that underwater plants need.", TURBIDITY),
            ("Solids can also shield microbes from disinfection and use up chlorine.", DISINFECTION),
        ],
        "treatment": [
            ("Biological treatment relies on sludge settling. Polymer or faster sludge return can "
             "help in the short term, but does not cure a lasting settling problem.", SLUDGE),
            ("Dosing nitrogen and phosphorus can help when bacteria lack nutrients. Chlorinating the "
             "sludge can make that kind of problem worse, so the cause has to be known first.", SLUDGE),
        ],
        "hypotheses": [
            "An upset in biological treatment or settling let solids leave with the effluent.",
            "Refinery wastewater that is rich in sugar and poor in nutrients produced slimy sludge "
            "that settles badly.",
        ],
    },
    "00720": {
        "effects": [
            ("Cyanide is toxic to aquatic life. The Bay's water quality objectives are 9.4 ug/L over "
             "1 hour and 2.9 ug/L over 4 days. They apply in the receiving water, not to the "
             "effluent before it mixes.", CYANIDE_GOAL),
            ("Cyanide does not persist in natural waters or build up in living things.", CYANIDE_BAY),
        ],
        "treatment": [
            ("The first step is usually finding and controlling the source. A plant upgrade can be "
             "costly, and is wasted if the result is a laboratory false positive.", CYANIDE_LAB),
            ("Cyanide can form during disinfection itself, by chlorine or UV, so more disinfection "
             "is not a cure.", CYANIDE_LAB),
        ],
        "hypotheses": [
            "Cyanide formed inside the plant during chlorination.",
            "A source upstream, in the refinery or the community sewer, sent cyanide to the plant.",
            "Some results are false positives from sample preservation or interference.",
        ],
    },
    "74056": {
        "effects": [
            ("Coliform bacteria are a warning sign for sewage, which can carry germs that cause "
             "stomach illness. EPA now considers enterococci and E. coli better indicators than "
             "total coliform.", RECREATION),
        ],
        "treatment": [
            ("Chlorine works less well when solids are high, because solids shield bacteria and use "
             "up chlorine. Solids and organic matter should be cut first.", DISINFECTION),
        ],
        "hypotheses": [
            "Disinfection fell short for a short time, because the chlorine dose or contact time was "
            "too low for the solids present.",
        ],
    },
    "50060": {
        "effects": [("Leftover chlorine is toxic to aquatic life.", DISINFECTION)],
        "treatment": [
            ("Dechlorination removes the residual, at the cost of extra equipment and chemicals.",
             DISINFECTION),
        ],
        "hypotheses": [
            "There may have been no chlorine at all. Both results say only that it was no more than "
            "0.01 mg/L, and a result like that can never show that a limit of zero was met.",
        ],
    },
}

# Needed to look for a cause at any site. Public discharge records hold none of it.
INFORMATION_NEEDED = [
    "Laboratory reports for the results past the limit, with methods and quality checks",
    "The facility's own explanation filed with its monitoring report, if there is one",
    "Treatment operating records around those dates: flow, chemical doses, maintenance, bypasses",
    "Production and waste stream changes around those dates",
]

# --------------------------------------------------------------------- facilities

# The key is the permit ID. Facts that EPA's discharge file does not hold.
SITE_NOTES = {
    "CA0005240": {
        "facts": [
            ("Outfall 002 is not only the refinery. It carries treated water from the Philip F. Meads "
             "plant, which C&H co-owns with the Crockett Community Services District and which also "
             "treats the town's sewage.", SETTLEMENT),
            ("The limits in EPA's file end on 30 June 2023, but the order behind them, R2-2018-0012, "
             "was replaced only on 1 October 2026.", NEW_PERMIT),
            ("California continues an expired permit until a new one is issued, if federal conditions "
             "are met. This report therefore applies the old limits throughout.", CONTINUATION),
            ("The April 2018 draft of that order lists the same outfall 002 limits as EPA's file for "
             "solids, cyanide, coliform and chlorine.", OLD_PERMIT),
            ("The new permit lowers the monthly average limits for solids from 730 to 670 lb/day and "
             "for cyanide from 19 to 17 ug/L. It also requires a cyanide action plan and a study of "
             "the treatment plant's capacity.", NEW_PERMIT),
            ("In a $734,000 settlement in 2025, the state alleged effluent violations from 2020 to "
             "2024, and odors in 2022 after blowers failed in the heat. It found no cause for "
             "the isolated exceedances.", SETTLEMENT),
            ("EPA's $128,500 penalty of October 2025 concerned sugar and wastewater releases in 2022 "
             "and 2023, not the results in this report.", EPA_CASE),
        ],
        "conflicts": [
            ("The state lists an enterococci result of 131.7 MPN/100 mL on 3 January 2024, against a "
             "limit of 35. EPA's file has no such result. Its value for the first half of 2024 is "
             "1.36, with no exceedance.", SETTLEMENT),
            ("The state lists the coliform result of 26 December 2024 as \"more than 16,000\". EPA's "
             "file has exactly 16,000. Both are past the limit of 10,000.", SETTLEMENT),
        ],
        "hypotheses": [
            "The three pollutants past their limits in September 2025 share one cause, such as an "
            "upset of the treatment plant.",
            "Hot weather or low oxygen plays a part. Every solids and cyanide exceedance falls between "
            "June and September, but nothing in these records shows why.",
        ],
    },
}
