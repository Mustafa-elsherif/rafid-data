"""Questions about how the numbers were reported, answered from the gold table."""

from __future__ import annotations

from pathlib import Path

import duckdb


def _rows(con: duckdb.DuckDBPyConnection, query: str) -> list[dict]:
    cursor = con.execute(query)
    names = [c[0] for c in cursor.description]
    return [dict(zip(names, row, strict=True)) for row in cursor.fetchall()]


def compute(gold: Path) -> dict:
    con = duckdb.connect()
    con.execute(f"CREATE TEMP VIEW g AS SELECT * FROM read_parquet('{gold}')")
    # Only places that had an outbreak to report on.
    con.execute(
        """CREATE TEMP TABLE active AS SELECT * FROM g WHERE new_confirmed IS NOT NULL
           AND country IN (SELECT country FROM g GROUP BY 1 HAVING max(confirmed) >= 10000)"""
    )
    by_year = _rows(
        con,
        """SELECT year(report_date) AS year, count(*) AS country_days,
                  round(avg(unchanged::INT), 4) AS share_unchanged,
                  round(avg((new_confirmed < 0)::INT), 4) AS share_cases_revised_down,
                  round(avg(catch_up::INT), 4) AS share_catch_up
           FROM active GROUP BY 1 ORDER BY 1""",
    )
    weekday = _rows(
        con,
        """WITH weekly AS (
               SELECT country, date_trunc('week', report_date) AS week, report_date, new_confirmed,
                      sum(new_confirmed) OVER w AS total, count(*) OVER w AS days,
                      min(new_confirmed) OVER w AS lowest
               FROM active WINDOW w AS (PARTITION BY country, date_trunc('week', report_date)))
           SELECT isodow(report_date) AS weekday, dayname(report_date) AS name,
                  round(avg(new_confirmed / total) * 7, 3) AS relative_to_even
           FROM weekly WHERE total >= 700 AND days = 7 AND lowest >= 0
           GROUP BY 1, 2 ORDER BY 1""",
    )
    # A country reports weekly when at most two days of a full week bring news.
    rhythm = _rows(
        con,
        """WITH weeks AS (
               SELECT country, date_trunc('week', report_date) AS week,
                      count(*) FILTER (WHERE new_confirmed <> 0) AS days_with_news
               FROM active GROUP BY ALL HAVING count(*) = 7)
           SELECT strftime(date_trunc('quarter', week), '%Y') || '-Q' || quarter(week) AS quarter,
                  round(avg((days_with_news BETWEEN 1 AND 2)::INT), 4) AS share_one_or_two_days,
                  round(avg((days_with_news >= 5)::INT), 4) AS share_five_or_more_days
           FROM weeks GROUP BY 1 ORDER BY 1""",
    )
    largest = _rows(
        con,
        """SELECT country, report_date::TEXT AS day, new_confirmed
           FROM active WHERE new_confirmed < 0 ORDER BY new_confirmed LIMIT 5""",
    )
    span = con.execute(
        "SELECT min(report_date)::TEXT, max(report_date)::TEXT, count(DISTINCT country) FROM g"
    ).fetchall()[0]
    countries = con.execute("SELECT count(DISTINCT country) FROM active").fetchall()[0][0]
    con.close()
    return {"first_day": span[0], "last_day": span[1], "countries": span[2],
            "countries_with_10000_cases": countries, "by_year": by_year, "weekday": weekday,
            "reporting_rhythm": rhythm, "largest_downward_revisions": largest}  # fmt: skip
