import json
from datetime import date, timedelta

import duckdb

from rafid import findings, page_data


def write_gold(path):
    """Two full weeks for one country: daily news first, then news on Mondays only."""
    start = date(2022, 1, 3)  # A Monday.
    rows, total = [], 20_000
    for n in range(14):
        new = (100 if n < 7 else (700 if n % 7 == 0 else 0)) if n else None
        total += new or 0
        rows.append((start + timedelta(n), "A", total, new, new == 0))
    con = duckdb.connect()
    con.execute("""CREATE TABLE g (report_date DATE, country TEXT, confirmed BIGINT,
                   new_confirmed BIGINT, unchanged BOOLEAN)""")
    con.executemany("INSERT INTO g VALUES (?, ?, ?, ?, ?)", rows)
    con.execute("""ALTER TABLE g ADD COLUMN catch_up BOOLEAN DEFAULT false""")
    con.execute(f"COPY g TO '{path}' (FORMAT parquet)")


def test_weekly_reporting_is_noticed(tmp_path):
    write_gold(tmp_path / "g.parquet")
    result = findings.compute(tmp_path / "g.parquet")
    assert result["countries_with_10000_cases"] == 1
    # The first week lacks the first day's change, so only the full second week counts.
    assert result["reporting_rhythm"] == [
        {"quarter": "2022-Q1", "share_one_or_two_days": 1.0, "share_five_or_more_days": 0.0}
    ]  # fmt: skip
    assert result["by_year"][0]["share_unchanged"] == round(6 / 13, 4)


def test_page_data_has_one_value_per_week(tmp_path):
    write_gold(tmp_path / "g.parquet")
    page_data.export(tmp_path / "g.parquet", {"files": 1}, tmp_path / "p.json")
    payload = json.loads((tmp_path / "p.json").read_text())
    assert payload["weeks"] == ["2022-01-03", "2022-01-10"]
    assert payload["countries"]["A"] == {"cases": [600, 700], "days_with_news": [6, 1]}
    assert payload["report"] == {"files": 1}
