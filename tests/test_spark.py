import duckdb
import pytest

from rafid import bronze, gold, silver

pytest.importorskip("pyspark")
pytestmark = pytest.mark.spark


def test_spark_and_duckdb_agree(reports, tmp_path):
    from rafid.spark_job import country_totals, session

    bronze.build(reports, tmp_path / "b")
    silver.build(tmp_path / "b", tmp_path / "s")
    gold.build(tmp_path / "s", tmp_path / "g.parquet")
    spark = session("test")
    try:
        found = {tuple(r) for r in country_totals(spark, tmp_path / "s" / "rows").collect()}
    finally:
        spark.stop()
    query = f"SELECT report_date, country, confirmed, deaths, places FROM '{tmp_path}/g.parquet'"
    assert found == set(duckdb.sql(query).fetchall())
