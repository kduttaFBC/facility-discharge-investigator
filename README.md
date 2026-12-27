# Facility Discharge Investigator

Give it one NPDES permit ID. It reads the permit limits and discharge results that EPA holds for that
facility, checks them with plain arithmetic, and writes a report that traces each number to its source line.

The sample report is for C&H Sugar's refinery in Crockett, California: open `sample_report/report.md`.
`facility_choice.md` says why it was picked.

## Run it

You need Python 3.10 or newer. In this folder:

```
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt
```

| To do this | Run this |
|---|---|
| Make the sample report again | `python3 investigate.py CA0005240` |
| Report on **another** facility | the same, with its nine-character permit ID. It downloads the records from EPA first |
| Use records in another folder | `python3 investigate.py CA0005134 --records some_folder` |
| Check our counts against EPA's own | `python3 check_against_epa.py raw_epa_records` |
| Try it with made-up data | `python3 make_practice_data.py`, then `python3 investigate.py XX0000001` |
| Open the interactive demo | `streamlit run app.py` |
| Run the tests | `python3 -m pytest` |

Reports are saved in `reports/<permit ID>/`: `report.md`, `appendix.md` with the long tables, `evidence.csv` with
every result and its source line, and a `charts` folder. Permit IDs can be looked up on EPA's ECHO website.

In the demo, type a permit ID and press Search. CA0005240 opens at once, because its records are included.
A new facility gets every number and chart, but no text on effects, treatment or causes until someone adds
sourced notes to `pollutant_notes.py`. The notes there now cover solids, cyanide, coliform and chlorine.

## Every file

| File | What it does |
|---|---|
| `collect_epa_records.py` | Downloads EPA's records and saves the exact bytes, with a list of what worked and what failed |
| `epa_fields.py` | The only place that holds EPA's column names and codes. **Change this file if EPA's names differ** |
| `load_records.py` | Reads a saved download, joins repeated lines, and refuses files that look wrong |
| `calculations.py` | Every formula, and nothing else |
| `analysis.py` | Decides which numbers go together, and compares our answers with EPA's own codes |
| `report.py` | Writes the report, charts and evidence table |
| `pollutant_notes.py` | Hand-written background with sources, for four pollutants and for the sample facility |
| `investigate.py` | The command that runs it all for one permit |
| `app.py` | The interactive demo |
| `check_against_epa.py` | Compares our counts with EPA's own codes, for every saved permit |
| `make_practice_data.py` | Writes the made-up practice data |
| `facility_choice.md` | The nine facilities compared, and why this one was picked |
| `commercial_assessment.md` | Who might pay for this, with evidence kept apart from guesses |
| `tests/test_calculations.py` | Hand-checked examples for each formula |
| `tests/test_pipeline.py` | Loading, matching, report and interface, on made-up data |
| `tests/test_real_records.py` | The real C&H records, against EPA's codes and a count that skips the engine |
| `tests/test_collector.py` | The downloader, against a stand-in server |
| `raw_epa_records/` | EPA's records for the sample facility, exactly as sent, with EPA's own documentation |
| `sample_report/` | The finished report for the sample facility |
| `test_results.txt` | The last test run |
| `requirements.txt`, `.streamlit/` | The packages to install, and settings that keep the demo on your computer |

## Every formula

| Name | Formula | Notes |
|---|---|---|
| Past a maximum limit | measured > limit | Equal to a `<=` limit meets it |
| Past a minimum limit | measured < limit | For example, the lowest pH allowed |
| Percent past a maximum | (measured - limit) / limit x 100 | None for pH or a zero limit |
| Percent past a minimum | (limit - measured) / limit x 100 | |
| Mass loading, lb/day | concentration (mg/L) x flow (million gallons/day) x 8.34 | 8.34 is the weight in pounds of 1 mg/L in a million gallons |
| Exceedance rate | past the limit / results that could be judged x 100 | What could not be judged is counted separately |
| Flow check | average flow x days, compared with the reported total | Must be within 10%, or the flow is not used |
| Trend, first test | Mann-Kendall: S = later-is-higher pairs minus later-is-lower pairs. Z = (S - 1) / √Var(S), or (S + 1) when S is negative | Needs 10 results |
| Trend, second test | Seasonal Kendall: the same S and Var(S), worked out for each calendar month and added up | Both tests need a two-sided p-value under 0.05 |
| Var(S) | [n(n-1)(2n+5) - Σ t(t-1)(2t+5)] / 18 | t is the size of each group of ties |
| Change per year | middle value of the slopes between every pair of results (Theil-Sen) | Left out when there are nondetects |

Unit conversions: 1 mg/L = 1,000 ug/L. 1 kg = 2.20462262 lb. 1 million gallons = 1,000,000 gallons.

## When it answers "cannot tell"

It never estimates. It answers "cannot tell" when:

- there is no measurement, or the file says "below detection" without giving the level
- there is no numeric limit, or it is only an alert level, or it was on hold
- the units can't be converted to each other
- the period is before the limit took effect
- the result is "less than" a number that is itself past the limit
- the file holds two different versions of one result

A result dated **after** the limit's end date is judged and marked, because an expired permit can stay in force until
a new one replaces it. Check that this happened before relying on it.

A load is calculated only when flow was reported for the same outfall, place, period and kind of statistic.

## "Calculated" is not "violation"

| Label | Meaning |
|---|---|
| both | Our arithmetic shows an exceedance, and EPA's record has an exceedance code |
| calculated only | Past the limit by our arithmetic, with no EPA code |
| EPA only | EPA has a code, but the reported number meets the limit in the file |
| EPA only, not checkable | EPA has a code, but the reported result can't show it either way |

## How it was checked

- **By hand:** every formula has examples worked out on paper, in `tests/test_calculations.py`.
- **Against EPA:** across nine California facilities, EPA flags 67 exceedances. We agree on 62. The other 5 can't be
  checked: 4 are "less than" results above the limit, and 1 has a unit this program can't convert. No result that EPA
  flags came out as meeting its limit. We also calculate 8 exceedances that EPA does not flag, all for dioxin at two
  other sites.
- **Without the engine:** a separate count of the C&H file gives the same 15 exceedances.

Only the C&H records are included here. The nine-site check needs the full download.

## Known limits

- The records are self-reported by facilities. This program can't check sampling or laboratory work.
- It has been run on nine major industrial permits in California, and on no minor permit or other state.
- It doesn't read permits. Special rules in a permit, such as averaging or exceptions, are not applied.
- One high nondetect can hide a trend, and three years is short for judging one.
- A load from monthly averages is an approximation. Use the facility's own reported load where there is one.
- It lists EPA's formal actions, but it doesn't look up state orders. Those notes were researched by hand.
- It looks at the last three years. Change `YEARS_OF_HISTORY` in `collect_epa_records.py` for more.

## Not verified

- **How the demo looks.** Search, charts, tables, filters and error messages were tested with Streamlit's own test tool,
  and the server starts. Nobody has looked at it in a browser yet.
- **Downloading a new facility from inside the program.** The same download code worked against EPA when it was run
  as `collect_epa_records.py`. What EPA answers for a permit ID that doesn't exist has not been seen.
- **The 2018 permit for C&H.** Its limits were checked against the April 2018 draft, not the adopted text. That the
  permit stayed in force after June 2023 is inferred: EPA kept applying its limits, and the new permit replaced it in October 2026.
- **EPA's 2025 penalty case.** Read in a law site's summary, not in EPA's own document.
- **The background section of C&H's 2026 permit.** The document was too long to read in full. It may explain some exceedances.
- **Every cause.** The report gives hypotheses only.
