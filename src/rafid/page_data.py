"""The small file behind the web page: weekly numbers, because daily ones mislead."""

from __future__ import annotations

import json
from pathlib import Path

import duckdb


def export(gold: Path, report: dict, target: Path) -> int:
    """Write weekly new cases per country next to the report. Returns the country count."""
    con = duckdb.connect()
    weeks = [
        r[0]
        for r in con.execute(
            f"""SELECT DISTINCT date_trunc('week', report_date)::DATE::TEXT
                FROM '{gold}' GROUP BY date_trunc('week', report_date)
                HAVING count(DISTINCT report_date) >= 6 ORDER BY 1"""
        ).fetchall()
    ]
    index = {week: i for i, week in enumerate(weeks)}
    countries: dict[str, dict] = {}
    for country, week, cases, news in con.execute(
        f"""SELECT country, date_trunc('week', report_date)::DATE::TEXT,
                   greatest(sum(new_confirmed), 0)::BIGINT,
                   count(*) FILTER (WHERE new_confirmed <> 0)
            FROM '{gold}' WHERE country IN (
                SELECT country FROM '{gold}' GROUP BY 1 HAVING max(confirmed) >= 10000)
            GROUP BY ALL ORDER BY 1, 2"""
    ).fetchall():
        entry = countries.setdefault(
            country, {"cases": [0] * len(weeks), "days_with_news": [0] * len(weeks)}
        )
        if week in index:
            entry["cases"][index[week]] = cases or 0
            entry["days_with_news"][index[week]] = news
    con.close()
    payload = {"weeks": weeks, "countries": countries, "report": report}
    target.write_text(
        json.dumps(payload, separators=(",", ":"), ensure_ascii=False) + "\n", "utf-8"
    )
    return len(countries)
