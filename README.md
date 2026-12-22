# What does an RBI credit card ban cost a bank?

RBI barred HDFC Bank (Dec 2020 to Aug 2021) and Kotak Mahindra Bank (Apr 2024 to Feb 2025) from issuing new credit cards.
This project estimates what each ban cost, who gained, and whether the banks recovered, using 118 months of RBI data.

![Ban impact](docs/img/impact.png)

## Findings

| | Cards at end of ban | Spending during ban |
|---|---|---|
| HDFC Bank | **−6.4%** (90% range −14.1% to +2.0%), about 10 lakh cards | **−8.8%** (−25.7% to +11.8%), about ₹14,400 crore |
| Kotak | **−19.2%** (−40.6% to +9.9%), about 11.9 lakh cards | **−10.3%** (−30.7% to +16.2%), about ₹7,000 crore |

1. **Before/after comparisons mislead.** HDFC's average monthly spending *rose* 28% during its ban as the market recovered from COVID. Against similar banks it fell about 9%.
2. **HDFC's cards recovered, but its spending lagged.** Cards were back on the no-ban path by April 2022. Spending was still 15% below in July 2022.
3. **Kotak hasn't recovered.** Its cards were about 24% below the no-ban path in October 2026, 20 months after the ban ended.
4. **ICICI Bank gained most from HDFC's ban:** +1.6 points of card share, about 3x its fair share by size.

## How sure is this?
- At the end of each ban, no estimate is significant at the 10% level. There are only two usable bans and 9 to 16 comparison banks per estimate.
- The strongest evidence is Kotak's cards from June to October 2024: largest gap of 17 banks, with a 90% range that excludes zero in each month.
- The sign holds in all 14 (HDFC cards) and 21 (Kotak cards) re-runs of the chosen method. One of the four methods, Trend DiD, gives HDFC cards the opposite sign (+6.3%), but its error on unbanned banks was nearly 3x larger.
- Trend DiD was added after seeing the first results. It's reported for that reason.
- American Express (2021 to 2022) was tested and **rejected**: fake ban dates before the real one also produce large "losses".
- An on/off timing test for HDFC wasn't conclusive (p = 0.27).

## Method
1. **Parse** 118 RBI Excel files with 3 layouts and 3 units. Each month is reconciled to RBI's total row.
2. **Clean:** merged banks are carried back into their successor, and Citi is combined with Axis, which took over its cards in March 2023.
3. **Pick comparison banks by rule:** at least 5 lakh cards, no RBI restriction of their own, no one-month jump above 15% before the ban.
4. **Estimate** with DiD, synthetic control, synthetic DiD and Trend DiD. Run each on banks that were never banned and keep the most accurate one.
5. **Stress-test:** drop each bank in turn, drop the biggest rivals, shorten the history, use fake ban dates, and correct for customers who switched.

## Run it
```bash
pip install -r requirements.txt
python src/01_parse_rbi.py && python src/02_harmonise.py && python src/03_model.py && python src/04_extra_tests.py
createdb cards && python src/05_load_postgres.py "dbname=cards"
python src/06_recovery.py && python src/07_export.py && python src/08_excel.py && python src/09_standalone_dashboard.py
python -m pytest -q
```

## What's here
| Path | What it is |
|---|---|
| `data/raw` | RBI's monthly Excel files |
| `src` | Parsing, cleaning, models, exports |
| `docs/index.html` | Interactive dashboard in one file. Opens offline and works on GitHub Pages |
| `sql` | PostgreSQL star schema and views (window functions, `FILTER`, CTEs) |
| `outputs` | Result tables and the Excel scenario model |
| `powerbi` | Star-schema tables, DAX measures, theme and build guide |
| `tests` | 11 checks against RBI, press figures and simulated data |

## Data and credit
Source: [RBI Bank-wise ATM/POS/Card Statistics](https://www.rbi.org.in/Scripts/ATMView.aspx). The original RBI files were collected from
[illusionist-creator/rbi-payments-data](https://github.com/illusionist-creator/rbi-payments-data), which archives them. All parsing and analysis here is separate from that project.
Sample figures were checked against RBI's own web page.

RBI publishes bank totals only, so this project can't show which customers moved or what the bans did to profit.
"Spending" means card purchases and excludes ATM cash.
