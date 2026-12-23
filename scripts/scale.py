"""Time the main aggregation on enlarged data, in DuckDB and in Spark.

The extra rows are copies of the real ones under other country names. They
test speed only and are never part of a finding.
"""

from __future__ import annotations

import argparse
import json
import os
import resource
import shutil
import time
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parent.parent


def enlarge(rows: Path, target: Path, copies: int) -> int:
    shutil.rmtree(target, ignore_errors=True)
    target.mkdir(parents=True)
    con = duckdb.connect()
    for n in range(copies):
        con.execute(
            f"""COPY (SELECT report_date, country || '#{n}' AS country, province, admin2,
                             confirmed + {n} AS confirmed, deaths
                      FROM read_parquet('{rows}/**/*.parquet', hive_partitioning = true))
                TO '{target}/{n:03}.parquet' (FORMAT parquet, COMPRESSION zstd)"""
        )
    return con.execute(f"SELECT count(*) FROM '{target}/*.parquet'").fetchall()[0][0]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--copies", type=int, nargs="+", default=[1, 5, 25])
    args = parser.parse_args()
    results = []
    for copies in args.copies:
        folder = ROOT / "lake" / "scale"
        count = enlarge(ROOT / "lake" / "silver" / "rows", folder, copies)
        size = sum(p.stat().st_size for p in folder.glob("*.parquet")) / 1e6
        started = time.perf_counter()
        con = duckdb.connect(config={"threads": 2})
        a = con.execute(
            f"""SELECT count(*), sum(confirmed) FROM (
                SELECT report_date, country, sum(confirmed) AS confirmed, sum(deaths) AS deaths,
                       count(*) AS places FROM '{folder}/*.parquet' GROUP BY ALL)"""
        ).fetchall()[0]
        duck = time.perf_counter() - started
        con.close()

        from pyspark.sql import functions as f

        from rafid.spark_job import country_totals, session

        spark = session("scale")
        spark.range(1).count()  # Leave the start of the JVM out of the measurement.
        started = time.perf_counter()
        row = country_totals(spark, folder).agg(f.count("*"), f.sum("confirmed")).collect()[0]
        sparked = time.perf_counter() - started
        spark.stop()
        if (a[0], int(a[1])) != (row[0], int(row[1])):
            raise SystemExit("the two engines disagree")
        results.append(
            {
                "copies": copies,
                "rows": count,
                "parquet_mb": round(size),
                "duckdb_seconds": round(duck, 2),
                "spark_seconds": round(sparked, 2),
            }
        )
        print(results[-1], flush=True)
        shutil.rmtree(folder)
    report = {
        "cores": os.cpu_count(),
        "results": results,
        "python_peak_mb": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024,
    }
    (ROOT / "docs" / "scale.json").write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    main()
