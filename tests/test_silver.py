import duckdb
import pytest

from rafid import bronze, silver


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
    quarantined = duckdb.sql(f"SELECT problem, published_country, confirmed_text "
                             f"FROM '{folder}/quarantine.parquet' ORDER BY 1").fetchall()  # fmt: skip
    assert quarantined == [
        ("count is not a number", "Korea, South", "abc"),
        ("repeated place", "South Korea", "3700"),
        ("unknown country", "Korea South", "4812"),
    ]


def test_partitions_by_year(lake):
    folder, _ = lake
    assert [p.name for p in (folder / "rows").iterdir()] == ["year=2020"]
