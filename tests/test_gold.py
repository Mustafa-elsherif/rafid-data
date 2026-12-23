from datetime import date

import duckdb
import pytest

from rafid import gold, validate


def write_silver(folder, values):
    """``values`` maps a country to its cumulative counts by day of January 2021."""
    rows = [
        (date(2021, 1, day), country, count, 0)
        for country, counts in values.items()
        for day, count in counts.items()
    ]
    (folder / "rows" / "year=2021").mkdir(parents=True)
    con = duckdb.connect()
    con.execute("CREATE TABLE t (report_date DATE, country TEXT, confirmed BIGINT, deaths BIGINT)")
    con.executemany("INSERT INTO t VALUES (?, ?, ?, ?)", rows)
    con.execute(f"COPY t TO '{folder}/rows/year=2021/a.parquet' (FORMAT parquet)")


def flagged(path, flag):
    query = f"SELECT country, day(report_date) FROM '{path}' WHERE {flag} ORDER BY ALL"
    return duckdb.sql(query).fetchall()


@pytest.fixture
def table(tmp_path):
    steady = {day: 100 * day for day in range(1, 12)}
    write_silver(tmp_path / "silver", {
        "Steady": steady,
        "Dump": {**steady, 12: 1100 + 1001},
        "Small": {1: 1, 2: 2, 3: 3, 4: 900},
        "Down": {1: 10, 2: 8, 3: 8},
        "Gap": {1: 10, 5: 20},
    })  # fmt: skip
    gold.build(tmp_path / "silver", tmp_path / "g.parquet")
    return tmp_path / "g.parquet"


def test_flags(table):
    assert flagged(table, "revised_down") == [("Down", 2)]
    assert flagged(table, "unchanged") == [("Down", 3)]
    assert flagged(table, "gap_before") == [("Gap", 5)]
    # Ten times the typical day, and large enough to matter.
    assert flagged(table, "catch_up") == [("Dump", 12)]


def test_the_first_day_has_no_change_and_no_flag(table):
    query = f"SELECT count(new_confirmed) FROM '{table}' WHERE day(report_date) = 1"
    assert duckdb.sql(query).fetchall() == [(0,)]


def test_validation_counts_matches_and_missing_days(table, tmp_path):
    series = tmp_path / "s.csv"
    series.write_text(
        "Province/State,Country/Region,Lat,Long,1/1/21,1/2/21\n"
        ",Down,0,0,10,9\n,Absent,0,0,0,5\n"
    )  # fmt: skip
    result = validate.against_series(table, series)
    assert result["compared_country_days"] == 2
    assert result["identical"] == 0.5
    assert result["official_nonzero_days_missing_from_lake"] == 1
    assert result["most_differing_countries"] == {"Down": 1}
