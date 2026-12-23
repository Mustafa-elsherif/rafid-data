"""Silver: typed, named consistently, checked, and partitioned by year.

Rows that cannot be read are kept in a quarantine table with the reason,
never dropped silently.
"""

from __future__ import annotations

import shutil
from pathlib import Path

import duckdb

from .countries import alias_rows, known

# Every timestamp layout the publisher used.
TIME_FORMATS = ["%m/%d/%Y %H:%M", "%m/%d/%y %H:%M", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S",
                "%m/%d/%Y %H:%M:%S", "%m/%d/%Y"]  # fmt: skip
COUNTS = ("confirmed", "deaths", "recovered", "active")
# The publisher balances a country's total with a negative row in one of these places.
BALANCING = (
    "(province = 'Unknown' OR admin2 IN ('Unassigned', 'Unknown') OR admin2 LIKE 'Out of %')"
)
MIN_PLACES = 100  # Too few places say nothing about a whole file.


def _setup(con: duckdb.DuckDBPyConnection, bronze: Path) -> None:
    con.execute("CREATE TEMP TABLE aliases (old TEXT, new TEXT, province TEXT)")
    con.executemany("INSERT INTO aliases VALUES (?, ?, ?)", alias_rows())
    con.execute("CREATE TEMP TABLE countries (name TEXT PRIMARY KEY)")
    con.executemany("INSERT INTO countries VALUES (?)", [(c,) for c in sorted(known())])
    formats = ", ".join(f"'{f}'" for f in TIME_FORMATS)
    numbers = ",\n".join(
        f"try_cast(replace({c}, ',', '') AS DOUBLE) AS {c}_value, {c} AS {c}_text" for c in COUNTS
    )
    con.execute(
        f"""
        CREATE TEMP VIEW typed AS
        SELECT b.report_date, b.source_row,
               coalesce(a.new, b.country) AS country,
               coalesce(a.province, b.province, '') AS province,
               coalesce(b.admin2, '') AS admin2,
               b.country AS published_country,
               try_strptime(b.updated, [{formats}]) AS updated,
               try_cast(b.lat AS DOUBLE) AS lat, try_cast(b.lon AS DOUBLE) AS lon,
               {numbers}
        FROM read_parquet('{bronze}/*.parquet') AS b
        LEFT JOIN aliases AS a ON a.old = b.country
        """
    )


def _problem() -> str:
    """The first reason a row cannot be trusted, or NULL."""
    unreadable = " OR ".join(f"({c}_text IS NOT NULL AND {c}_value IS NULL)" for c in COUNTS)
    negative = " OR ".join(f"{c}_value < 0" for c in COUNTS)
    fractional = " OR ".join(f"{c}_value <> floor({c}_value)" for c in COUNTS)
    return f"""CASE
        WHEN country IS NULL THEN 'no country'
        WHEN country NOT IN (SELECT name FROM countries) THEN 'unknown country'
        WHEN {unreadable} THEN 'count is not a number'
        WHEN ({negative}) AND NOT {BALANCING} THEN 'negative count'
        WHEN {fractional} THEN 'count is not whole'
        WHEN lat NOT BETWEEN -90 AND 90 OR lon NOT BETWEEN -180 AND 180 THEN 'impossible position'
        END"""


def misplaced_days(con: duckdb.DuckDBPyConnection) -> list:
    """Days whose file holds the numbers of another day.

    Totals only grow, apart from a few corrections. When a quarter of all places
    fall or jump back around one day, while the days on both sides agree with
    each other, the file in the middle is the wrong one.
    """
    return [
        row[0]
        for row in con.execute(
            """
            WITH places AS (
                SELECT report_date, country, province, admin2, max(confirmed_value) AS n
                FROM checked WHERE problem IS NULL GROUP BY ALL
            ), around AS (
                SELECT report_date, n, lag(n) OVER w AS before, lead(n) OVER w AS after
                FROM places
                WINDOW w AS (PARTITION BY country, province, admin2 ORDER BY report_date)
            )
            SELECT report_date FROM around WHERE before IS NOT NULL AND after IS NOT NULL
            GROUP BY report_date
            HAVING count(*) >= ?
               AND greatest(avg((n > after)::INT), avg((before > n)::INT)) >= 0.25
               AND avg((before > after)::INT) < 0.05
            ORDER BY report_date
            """,
            [MIN_PLACES],
        ).fetchall()
    ]


def build(bronze: Path, silver: Path) -> dict:
    """Rebuild silver from bronze. Returns row counts by outcome."""
    con = duckdb.connect()
    _setup(con, bronze)
    con.execute(f"CREATE TEMP TABLE checked AS SELECT *, {_problem()} AS problem FROM typed")
    for day in misplaced_days(con):
        con.execute(
            "UPDATE checked SET problem = 'file holds another day' WHERE report_date = ?", [day]
        )
    # The same place twice in one day: keep the row with the larger count.
    con.execute(
        """
        CREATE TEMP TABLE ranked AS
        SELECT *, row_number() OVER (
            PARTITION BY report_date, country, province, admin2
            ORDER BY confirmed_value DESC NULLS LAST, source_row) AS copy
        FROM checked WHERE problem IS NULL
        """
    )
    partial = silver.with_name(silver.name + ".part")
    shutil.rmtree(partial, ignore_errors=True)
    partial.mkdir(parents=True)
    columns = ", ".join(f"CAST({c}_value AS BIGINT) AS {c}" for c in COUNTS)
    con.execute(
        f"""
        COPY (
            SELECT report_date, year(report_date) AS year, country, province, admin2,
                   published_country, updated, lat, lon, {columns}
            FROM ranked WHERE copy = 1 ORDER BY report_date, country, province, admin2
        ) TO '{partial}/rows' (FORMAT parquet, COMPRESSION zstd, PARTITION_BY (year))
        """
    )
    con.execute(
        f"""
        COPY (
            SELECT report_date, source_row, published_country, problem,
                   confirmed_text, deaths_text FROM checked WHERE problem IS NOT NULL
            UNION ALL
            SELECT report_date, source_row, published_country, 'repeated place',
                   confirmed_text, deaths_text FROM ranked WHERE copy > 1
            ORDER BY report_date, source_row
        ) TO '{partial}/quarantine.parquet' (FORMAT parquet)
        """
    )
    totals = dict(
        con.execute(
            "SELECT coalesce(checked.problem,"
            " CASE WHEN ranked.copy > 1 THEN 'repeated place' ELSE 'kept' END),"
            " count(*) FROM checked LEFT JOIN ranked USING (report_date, source_row)"
            " GROUP BY ALL ORDER BY 2 DESC"
        ).fetchall()
    )
    con.close()
    shutil.rmtree(silver, ignore_errors=True)
    partial.rename(silver)  # The old version stays usable until this point.
    return totals
