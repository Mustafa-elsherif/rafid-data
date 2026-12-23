# Findings

Every number here comes from [`report.json`](report.json), which `rafid build --report` writes. Countries are counted once they reached 10,000 cases.

## The lake matches the publisher's own series

The publisher also keeps cumulative time series, built by a separate process. On 220,393 country-days found in both, the lake's total is **identical on 98.2%** of days and within 0.1% on 98.7%.

The rest is not noise. The differing days cluster in five countries (United States 1,096, Germany 756, Netherlands 725, Sweden 183, United Kingdom 158). The publisher's errata file lists about 70,000 later corrections, and these were made to the series but not to the daily files. 230 non-zero days of the series have no daily report behind them.

## What had to be fixed

| Problem | Rows | What the lake does |
|---|---|---|
| Five header layouts, two date styles and changed column names | all 4,287,473 | Mapped by name, every time format parsed |
| 48 old country names, such as Mainland China and Czech Republic | 1,943 | Mapped to the current name; former territories become provinces |
| The file for 22 May 2022 holds another day's numbers | 4,016 | Set aside. Without this, Taiwan, Australia and the US seem to lose 500,000 cases in one day |
| The same place twice in one file | 79 | The larger count is kept |
| Negative rows that balance a national total | 7 | Kept, since they correct the sum |

Nothing is deleted. Set-aside rows go to `quarantine.parquet` with their reason.

## Reporting slowed long before the data stopped

![Two lines cross in 2022: weeks with news on most days fall, weeks with news on one or two days rise](rhythm.png)

| Quarter | Weeks with news on one or two days | Weeks with news on five days or more |
|---|---|---|
| 2020 Q1 | 13.8% | 60.9% |
| 2021 Q3 | 6.3% | 80.9% |
| 2022 Q1 | 9.7% | 76.4% |
| 2022 Q4 | 34.7% | 36.8% |
| 2023 Q1 | 38.3% | 30.7% |

From the second quarter of 2022, a growing share of countries sent new numbers once or twice a week. In 2023, 62% of country-days brought no change. A daily chart from that period shows reporting days, not infections. The dashboard therefore shows weekly sums.

## Weekends report less

In full weeks, Sunday carries 0.77 of an even share of cases and Thursday 1.16. Any comparison of single days must account for the weekday.

## Limits

- The data counts reported cases, which depend on testing. This project checks the reporting, not the epidemic.
- Places with fewer than 100 rows a day are not checked for misplaced files.
- The catch-up flag, a day more than ten times the recent typical day, is a rule of thumb, not a statistical test.
