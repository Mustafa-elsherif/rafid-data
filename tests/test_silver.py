import duckdb
import pytest

from rafid import bronze, silver
from rafid.source import scan


@pytest.fixture
def lake(reports, tmp_path):
    bronze.build(reports, tmp_path / "bronze")
    totals = silver.build(tmp_path / "bronze", tmp_path / "silver")
    return tmp_path / "silver", totals


def rows(folder, query):
    return duckdb.sql(query.format(rows=f"read_parquet('{folder}/rows/**/*.parquet')")).fetchall()


def test_outcomes_add_up(lake):
    _, totals = lake
    assert totals == {"kept": 10, "repeated place": 1, "unknown country": 1,
                      "count is not a number": 1}  # fmt: skip


def test_old_names_and_territories_are_mapped(lake):
    folder, _ = lake
    found = rows(folder, "SELECT DISTINCT country, province FROM {rows} ORDER BY 1, 2")
    assert found == [("China", "Hubei"), ("France", "Martinique"), ("Korea, South", "")]


def test_every_time_format_is_read(lake):
    folder, _ = lake
    assert rows(folder, "SELECT count(*) FROM {rows} WHERE updated IS NULL") == [(0,)]


def test_problems_are_kept_with_their_reason(lake):
    folder, _ = lake
    query = "SELECT problem, published_country, confirmed_text FROM '{}' ORDER BY 1"
    quarantined = duckdb.sql(query.format(folder / "quarantine.parquet")).fetchall()
    assert quarantined == [
        ("count is not a number", "Korea, South", "abc"),
        ("repeated place", "South Korea", "3700"),
        ("unknown country", "Korea South", "4812"),
    ]


def test_partitions_by_year(lake):
    folder, _ = lake
    assert [p.name for p in (folder / "rows").iterdir()] == ["year=2020"]


def write_reports(folder, by_day):
    folder.mkdir(exist_ok=True)
    for day, offset in by_day.items():
        lines = ["Province/State,Country/Region,Last Update,Confirmed,Deaths,Recovered"]
        lines += [f"P{i},Italy,2020-03-01T00:00:00,{100 * offset + i},0,0" for i in range(150)]
        (folder / f"03-{day:02}-2020.csv").write_text("\n".join(lines), encoding="utf-8")
    return scan(folder)


@pytest.mark.parametrize("wrong", [9, 1])
def test_a_file_with_another_days_numbers_is_set_aside(tmp_path, wrong):
    days = {1: 1, 2: 2, 3: 3, 4: wrong, 5: 5, 6: 6}
    days = {d: o + 1 for d, o in days.items()}
    bronze.build(write_reports(tmp_path / "r", days), tmp_path / "b")
    totals = silver.build(tmp_path / "b", tmp_path / "s")
    assert totals == {"kept": 750, "file holds another day": 150}
    query = "SELECT DISTINCT day(report_date) FROM {rows} ORDER BY 1"
    assert rows(tmp_path / "s", query) == [(1,), (2,), (3,), (5,), (6,)]


def test_a_lasting_correction_is_not_a_misplaced_file(tmp_path):
    days = {1: 5, 2: 6, 3: 7, 4: 2, 5: 3, 6: 4}
    bronze.build(write_reports(tmp_path / "r", days), tmp_path / "b")
    assert silver.build(tmp_path / "b", tmp_path / "s") == {"kept": 900}


def test_negative_rows_count_only_where_they_balance_a_total(tmp_path):
    folder = tmp_path / "r"
    folder.mkdir()
    (folder / "11-02-2020.csv").write_text(
        "Province_State,Country_Region,Last_Update,Confirmed,Deaths\n"
        "Unknown,Colombia,2020-11-03 05:00:00,-300,0\nBogota,Colombia,2020-11-03 05:00:00,900,0\n"
        "Bogota,Peru,2020-11-03 05:00:00,-5,0\n"
    )
    bronze.build(scan(folder), tmp_path / "b")
    assert silver.build(tmp_path / "b", tmp_path / "s") == {"kept": 2, "negative count": 1}


def write_days(folder, days, extra=""):
    """150 places whose counts follow ``days``, one file per day."""
    folder.mkdir()
    head = "Province_State,Country_Region,Last_Update,Confirmed,Deaths,Admin2\n"
    for number, count in enumerate(days, 1):
        lines = [f"P{i},US,2022-05-0{number} 04:00:00,{count + i},0,\n" for i in range(150)]
        (folder / f"05-0{number}-2022.csv").write_text(head + "".join(lines) + extra)
    return scan(folder)


def outcomes(tmp_path, days, extra=""):
    bronze.build(write_days(tmp_path / "days", days, extra), tmp_path / "b")
    totals = silver.build(tmp_path / "b", tmp_path / "s")
    found = duckdb.sql(
        f"SELECT DISTINCT day(report_date) FROM '{tmp_path}/s/quarantine.parquet'"
        " WHERE problem = 'file holds another day'"
    ).fetchall()
    return totals, [d for (d,) in found]


@pytest.mark.parametrize("days", [[10, 20, 99, 40, 50], [10, 20, 5, 40, 50]])
def test_a_file_with_another_days_numbers_is_set_aside(tmp_path, days):
    assert outcomes(tmp_path, days)[1] == [3]


@pytest.mark.parametrize("days", [[10, 20, 30, 40, 50], [50, 60, 20, 30, 40]])
def test_growth_and_a_lasting_correction_are_left_alone(tmp_path, days):
    assert outcomes(tmp_path, days)[1] == []


def test_balancing_rows_stay_and_other_negatives_do_not(tmp_path):
    extra = "Unknown,Colombia,2022-05-01 04:00:00,-5,0,\nCauca,Colombia,2022-05-01 04:00:00,-5,0,\n"
    totals, _ = outcomes(tmp_path, [10], extra)
    assert totals == {"kept": 151, "negative count": 1}
