import duckdb
import pytest

from rafid.bronze import LayoutError, build


def test_every_layout_lands_in_one_shape(reports, tmp_path):
    summary = build(reports, tmp_path / "bronze")
    assert summary == {"converted": 5, "kept": 0, "rows": 13}
    relation = duckdb.sql(f"SELECT * FROM '{tmp_path}/bronze/*.parquet' ORDER BY report_date")
    assert relation.columns[:3] == ["report_date", "province", "country"]
    first = dict(zip(relation.columns, relation.limit(1).fetchall()[0], strict=True))
    assert (first["country"], first["confirmed"], first["deaths"]) == (
        "Mainland China",
        "444",
        None,
    )
    located = duckdb.sql(f"SELECT count(lat) FROM '{tmp_path}/bronze/*.parquet'").fetchall()[0][0]
    assert located == 9  # Three layouts carry positions, three rows each.


def test_only_changed_reports_are_converted_again(reports, tmp_path):
    build(reports, tmp_path / "b")
    assert build(reports, tmp_path / "b")["converted"] == 0
    reports[0].path.write_text(reports[0].path.read_text() + ",Japan,1/22/2020,2,,\n")
    from rafid.source import scan

    again = scan(reports[0].path.parent)
    assert build(again, tmp_path / "b") == {"converted": 1, "kept": 4, "rows": 14}


def test_a_removed_report_leaves_the_lake(reports, tmp_path):
    build(reports, tmp_path / "b")
    build(reports[:-1], tmp_path / "b")
    assert len(list((tmp_path / "b").glob("*.parquet"))) == 4


def test_an_unknown_column_stops_the_build(reports, tmp_path):
    path = reports[0].path
    path.write_text("Province/State,Country/Region,Surprise\nA,B,C\n")
    from rafid.source import scan

    with pytest.raises(LayoutError, match="Surprise"):
        build(scan(path.parent), tmp_path / "b")
