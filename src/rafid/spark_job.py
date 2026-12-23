"""The country totals again, in PySpark, for lakes that outgrow one machine."""

from __future__ import annotations

from pathlib import Path


def session(name: str = "rafid", cores: str = "local[2]", memory: str = "3g"):
    from pyspark.sql import SparkSession

    return (
        SparkSession.builder.appName(name)
        .master(cores)
        .config("spark.driver.memory", memory)
        .config("spark.driver.bindAddress", "127.0.0.1")
        .config("spark.driver.host", "127.0.0.1")
        .config("spark.ui.enabled", "false")
        .config("spark.sql.shuffle.partitions", "8")
        .config("spark.sql.session.timeZone", "UTC")
        .getOrCreate()
    )


def country_totals(spark, rows: Path):
    """Same grouping as ``gold.py``. Grows by adding workers, not by changing code."""
    from pyspark.sql import functions as f

    return (
        spark.read.parquet(str(rows))
        .groupBy("report_date", "country")
        .agg(
            f.sum("confirmed").alias("confirmed"),
            f.sum("deaths").alias("deaths"),
            f.count(f.lit(1)).alias("places"),
        )
    )
