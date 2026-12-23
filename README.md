# Rafid · رافد

Turns 1,143 inconsistent pandemic reports into a checked, queryable data lake.

[![ci](https://github.com/Mustafa-elsherif/rafid-data/actions/workflows/ci.yml/badge.svg)](https://github.com/Mustafa-elsherif/rafid-data/actions/workflows/ci.yml)
[![security](https://github.com/Mustafa-elsherif/rafid-data/actions/workflows/security.yml/badge.svg)](https://github.com/Mustafa-elsherif/rafid-data/actions/workflows/security.yml)
[![licence](https://img.shields.io/badge/licence-MIT-7ce0cf)](LICENSE)

From 2020 to 2023, Johns Hopkins University published a file of COVID-19 numbers every day. The files changed layout five times and renamed countries, and some hold the wrong day. Rafid reads all 4.3 million rows, fixes what can be fixed, sets aside what cannot with the reason, and checks the result against the publisher's own series.

![The dashboard: key figures, weekly cases for one country and how reporting slowed](docs/screen.png)

## Results

| | |
|---|---|
| Source | 1,143 files, 562 MB, 5 layouts |
| Lake | 19 MB of Parquet |
| Full build | 47 seconds on two CPU cores |
| Rerun with no change | 0.4 seconds |
| Same total as the publisher's series | 98.2% of 220,393 country-days |
| Rows set aside, each with a reason | 4,095 |

The checks found a file that holds another day's numbers. Read as published, it shows Taiwan, Australia and the United States losing about 500,000 cases between them in one day. The [findings](docs/findings.md) explain this and show how reporting slowed from 2022, when a growing share of countries sent numbers only once or twice a week.

## Run it

```bash
git clone https://github.com/Mustafa-elsherif/rafid-data && cd rafid-data
pip install .
rafid fetch                                   # about 560 MB at a pinned commit
rafid check                                   # every file against its checksum
rafid build --report docs/report.json --page docs/data.json
python -m http.server --directory docs 8000   # the dashboard
```

Ask the lake a question from the command line. The tables are `country_daily`, `places` and `quarantine`:

```bash
rafid query "SELECT country, sum(new_confirmed) AS cases FROM country_daily
             WHERE year(report_date) = 2021 GROUP BY 1 ORDER BY 2 DESC LIMIT 3"
```

The query runs with file and network access switched off, so it cannot read or write anything outside the lake.

Or from Python:

```python
import duckdb

duckdb.sql("""
    SELECT country, sum(new_confirmed) AS cases
    FROM 'lake/country_daily.parquet'
    WHERE year(report_date) = 2021 GROUP BY 1 ORDER BY 2 DESC LIMIT 5
""").show()
```

For larger data, `pip install ".[spark]"` adds a PySpark job that computes the same totals.

## How it works

| Layer | What it holds | File |
|---|---|---|
| Source | Pinned commit, checksum for every file | [`source.py`](src/rafid/source.py), [`manifest.py`](src/rafid/manifest.py) |
| Bronze | One Parquet file per report, one shape | [`bronze.py`](src/rafid/bronze.py) |
| Silver | Typed and named rows, by year, plus quarantine | [`silver.py`](src/rafid/silver.py) |
| Gold | Country by day, with change and reporting flags | [`gold.py`](src/rafid/gold.py) |
| Checks | Comparison with the publisher's series | [`validate.py`](src/rafid/validate.py) |

The [architecture notes](docs/architecture.md) cover the design and the DuckDB and Spark timings.

## بالعربية

رافد يحول 1,143 ملفا يوميا غير متسق عن جائحة كورونا إلى قاعدة بيانات واحدة مفحوصة. يوحد أسماء الدول والأعمدة، ويعزل الصفوف الخاطئة مع سبب كل منها، ويقارن النتيجة بالسلسلة الرسمية للناشر فتتطابق في 98٪ من الأيام.

## Credits

Data: COVID-19 Data Repository by the Center for Systems Science and Engineering (CSSE) at Johns Hopkins University, [CC BY 4.0](https://github.com/CSSEGISandData/COVID-19). Dong E, Du H, Gardner L. An interactive web-based dashboard to track COVID-19 in real time. *Lancet Infect Dis* 20(5):533-534.

Code: MIT, Mustafa ElSherif.
