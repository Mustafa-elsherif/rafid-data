"""Compare the lake with the publisher's own time series, built by a different process."""

from __future__ import annotations

from pathlib import Path

import duckdb

from .countries import alias_rows


def against_series(gold: Path, series_csv: Path) -> dict:
    con = duckdb.connect()
    con.execute("CREATE TEMP TABLE aliases (old TEXT, new TEXT, province TEXT)")
    con.executemany("INSERT INTO aliases VALUES (?, ?, ?)", alias_rows())
    con.execute(
        f"""
        CREATE TEMP TABLE series AS
        WITH wide AS (SELECT * EXCLUDE ("Province/State", Lat, Long)
                      FROM read_csv('{series_csv}', header = true)),
        tall AS (UNPIVOT wide ON COLUMNS(* EXCLUDE ("Country/Region"))
                 INTO NAME day VALUE confirmed)
        SELECT strptime(day, '%m/%d/%y')::DATE AS report_date,
               coalesce(a.new, "Country/Region") AS country, sum(confirmed) AS confirmed
        FROM tall LEFT JOIN aliases AS a ON a.old = "Country/Region" GROUP BY ALL
        """
    )
    row = con.execute(
        f"""
        WITH joined AS (
            SELECT s.confirmed AS official, g.confirmed AS lake
            FROM series AS s JOIN '{gold}' AS g USING (report_date, country)
        )
        SELECT count(*), count(*) FILTER (WHERE official = lake),
               count(*) FILTER (WHERE abs(official - lake) <= 0.001 * greatest(official, 1)),
               (SELECT count(*) FROM series WHERE confirmed > 0),
               (SELECT count(*) FROM series s ANTI JOIN '{gold}' g USING (report_date, country)
                WHERE s.confirmed > 0)
        FROM joined
        """
    ).fetchall()[0]
    worst = con.execute(
        f"""
        SELECT country, count(*) FILTER (WHERE s.confirmed <> g.confirmed) AS differing_days
        FROM series AS s JOIN '{gold}' AS g USING (report_date, country)
        GROUP BY country HAVING differing_days > 0 ORDER BY 2 DESC LIMIT 5
        """
    ).fetchall()
    con.close()
    joined, same, close, nonzero, missing = row
    return {
        "compared_country_days": joined,
        "identical": round(same / joined, 4),
        "within_0.1_percent": round(close / joined, 4),
        "official_nonzero_days_missing_from_lake": missing,
        "official_nonzero_days": nonzero,
        "most_differing_countries": dict(worst),
    }
