# Commercial opportunity assessment

Based on public web pages read on 26 December 2026. Some were stored copies, dated between October and December 2026.
Statements are marked **Evidence** (a source says it) or **Guess** (my reasoning, untested).

**Short version:** the need is real, but the basic product already exists several times over. The least crowded angle is
evidence-checked reports on *any* facility from public records, for people who don't run that facility.
Nobody has yet been asked whether they would pay for that.

## What this project shows today, and what it doesn't

| | Status |
|---|---|
| Limit comparison, percent past limit, mass loading and trend formulas | Built and tested on hand-checked examples |
| Refusing to judge when units, periods or statistics don't match | Built and tested |
| Running on real EPA records | Works on nine California facilities. It agrees with 62 of the 67 exceedances EPA flags there, and can't check the other 5 |
| Report and interactive demo | Working for one facility, C&H Sugar. Background notes are hand-written, so a new facility gets numbers but no investigation text |
| Finding where public records disagree | Shown once: an enterococci result in the state's settlement is missing from EPA's file. Found by hand, not by the program |
| Anyone wanting to buy it | **No evidence** |

## The need

- **Evidence:** California must charge at least $3,000 for each "serious" permit violation, and for repeated smaller ones. It counted 1,428 violations subject to these penalties in 2024 [1]. "Serious" depends on how far past the limit a result is: 40% for one group of pollutants, 20% for another [2].
- **Evidence:** EPA's public data has known gaps. GAO reports EPA's estimate that about 70% of permitted facilities have complete enough data to track compliance, and that only 2 of 17 states assessed met expectations for accuracy and completeness [3].
- **Evidence, from a vendor with an interest:** 39% of individual sewage-plant permits expire between January 2026 and December 2028 [4].

## Who might pay

| Customer | What they might want | Basis |
|---|---|---|
| Environmental consulting firms | A first-draft compliance history for a client, a bid or a site purchase | Barr Engineering built a custom tool to compare over 500 Minnesota permits for one industrial client [5]. That is **evidence** of one paid need, and that a firm chose to build it itself. |
| Industrial facilities | A check of what EPA's public record says about them, and where it is wrong | **Guess.** The data gaps make it plausible. |
| Wastewater treatment operators | Early warning before a limit is passed | **Evidence** that vendors already sell this [6]. |
| Compliance teams with many sites | One view across all permits | **Evidence** that vendors already sell this [7][8]. |

## What already exists

| Product | What it does | Price found |
|---|---|---|
| EPA ECHO | Free charts, limits and violations for any facility | Free |
| Klir | Permits, sampling and monitoring reports for utilities, with alerts [6] | None published on the page |
| ecesis | Checks lab results against limits, calculates loads, exports reports, and keeps the limits in effect at the time [7] | Not on the page |
| Locus | Automates monitoring reports for permit holders [8], in a 2013 article | None stated |
| NPDESPro | Inspections, permits and tracking | From $3,500 a year [9] |
| Klarifi | Turns permit and exceedance records into sales leads for treatment vendors [4] | None stated |

Most of these work from a facility's **own** data. Klarifi works from public records, but to find sales leads.

## Needs that may be unmet

- **Guess:** reports on facilities the reader doesn't run, with each figure traced to its source record.
- **Guess:** clear separation of "past the limit by our arithmetic", "recorded by EPA as a violation" and "cannot tell".
- **Guess:** finding where EPA's public record and a facility's own files disagree.

I found no product page claiming these, but that was a short search and doesn't prove that none exists.

## Ways to charge

All of these are **guesses**. The only price found that helps is NPDESPro's $3,500 a year.

1. **Per report**, for consultants. It is the quickest to test, because one report can be sold by hand.
2. **Yearly subscription** for a consulting firm, covering many facilities.
3. **Monitoring** of a list of facilities, with a note when new records appear.

## What would have to be true

- Consultants spend enough hours gathering this by hand to pay for it.
- The public data is complete enough in the states they work in.
- A buyer accepts a report that says "cannot tell" where the record is thin.

**Cheapest next test:** show one finished report to about five environmental consultants, and ask what they would have paid for it on their last project.

## Sources

1. California State Water Resources Control Board, 2024 report under Water Code 13385: https://waterboards.ca.gov/publications_forms/publications/2024_13385report.html
2. California Water Boards, mandatory minimum penalties, 2025-26: https://www.waterboards.ca.gov/about_us/performance_report_2526/enforce/npdes_mandatory_minimum_penalties.html
3. U.S. Government Accountability Office, GAO-21-290: https://www.gao.gov/products/gao-21-290
4. Water Online guest column by the co-founder of Klarifi, 13 November 2026: https://www.wateronline.com/doc/your-next-npdes-permit-won-t-look-like-your-last-one-0001
5. Barr Engineering project page: https://www.barr.com/project/transforming-regulatory-analysis-with-ai-for-an-industrial-facility/
6. Klir: https://klir.com/npdes/
7. ecesis: https://www.ecesis.net/Water-Quality-Software/NPDES-Permit-Compliance-Software.aspx
8. Environment + Energy Leader, 24 May 2013: https://www.environmentenergyleader.com/articles/27405-locus-software-automates-discharge-monitoring-reporting
9. Capterra listing for NPDESPro: https://www.capterra.com/p/162369/NPDESPro/
