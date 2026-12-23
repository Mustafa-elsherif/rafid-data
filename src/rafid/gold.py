"""Gold: one row per country and day, with daily changes and reporting flags."""

from __future__ import annotations

import os
from pathlib import Path

import duckdb

DUMP_FACTOR = 10  # A day this many times the recent typical day is a catch-up release.
DUMP_FLOOR = 1000


def build(silver: Path, target: Path) -> int:
    """Write ``country_daily.parquet`` and return its row count."""
    con = duckdb.connect()
    partial = target.with_name(target.name + ".part")
    con.execute(
        f"""
        COPY (
            WITH totals AS (
                SELECT report_date, country, sum(confirmed) AS confirmed, sum(deaths) AS deaths,
                       count(*) AS places
                FROM read_parquet('{silver}/rows/**/*.parquet', hive_partitioning = true)
                GROUP BY ALL
            ), changes AS (
                SELECT *,
                    confirmed - lag(confirmed) OVER w AS new_confirmed,
                    deaths - lag(deaths) OVER w AS new_deaths,
                    report_date - lag(report_date) OVER w AS days_since_last
                FROM totals WINDOW w AS (PARTITION BY country ORDER BY report_date)
            ), typical AS (
                SELECT *, median(new_confirmed) FILTER (WHERE new_confirmed > 0) OVER (
                    PARTITION BY country ORDER BY report_date
                    ROWS BETWEEN 14 PRECEDING AND 1 PRECEDING) AS typical_new
                FROM changes
            )
            SELECT report_date, country, confirmed, deaths, places, new_confirmed, new_deaths,
                   days_since_last,
                   coalesce(new_confirmed < 0 OR new_deaths < 0, false) AS revised_down,
                   coalesce(new_confirmed = 0, false) AS unchanged,
                   coalesce(new_confirmed > greatest({DUMP_FACTOR} * typical_new, {DUMP_FLOOR}),
                            false) AS catch_up,
                   coalesce(days_since_last > 1, false) AS gap_before
            FROM typical ORDER BY country, report_date
        ) TO '{partial}' (FORMAT parquet, COMPRESSION zstd)
        """
    )
    count = con.execute("SELECT count(*) FROM read_parquet(?)", [str(partial)]).fetchall()[0][0]
    con.close()
    os.replace(partial, target)
    return count
