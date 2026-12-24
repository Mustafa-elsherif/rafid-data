"""``rafid fetch`` gets the reports, ``rafid build`` turns them into the lake and the report."""

from __future__ import annotations

import argparse
import json
import sys
import time
from importlib import resources
from pathlib import Path

from . import bronze, findings, gold, manifest, page_data, silver, validate
from .source import DAILY, SERIES, fetch, scan


def build(source: Path, lake: Path, workers: int, check_files: bool = True) -> dict:
    timings: dict[str, float] = {}

    def timed(name, action):
        started = time.perf_counter()
        result = action()
        timings[name] = round(time.perf_counter() - started, 2)
        return result

    reports = timed("scan", lambda: scan(source / DAILY))
    if not reports:
        raise SystemExit(f"no reports in {source / DAILY}; run 'rafid fetch' first")
    if check_files:
        with resources.as_file(resources.files("rafid") / "reference" / "manifest.sha256") as path:
            problems = manifest.compare(reports, path)
        if problems:
            raise SystemExit(
                "the source files are not the pinned ones:\n" + "\n".join(problems[:10])
            )
    table = lake / "country_daily.parquet"
    converted = timed("bronze", lambda: bronze.build(reports, lake / "bronze", workers))
    outcomes = timed("silver", lambda: silver.build(lake / "bronze", lake / "silver"))
    rows = timed("gold", lambda: gold.build(lake / "silver", table))
    series = source / SERIES / "time_series_covid19_confirmed_global.csv"
    report = {
        "files": len(reports),
        "layouts": len(channels := bronze.layouts(bronze.state(lake / "bronze"))),
        "channels": channels,
        "rows": converted["rows"],
        "outcomes": outcomes,
        "country_days": rows,
        "validation": validate.against_series(table, series) if series.exists() else None,
        "findings": findings.compute(table),
    }
    print(json.dumps({"converted": converted["converted"], "seconds": timings}), file=sys.stderr)
    return report


def query(lake: Path, sql: str) -> int:
    """Answer from the lake on a connection that cannot read or write any other file.

    The tables are copied into memory first, then file and network access are
    switched off and the settings locked, so the query cannot turn them back on.
    """
    import duckdb

    sources = {
        "country_daily": f"read_parquet('{lake}/country_daily.parquet')",
        "quarantine": f"read_parquet('{lake}/silver/quarantine.parquet')",
        "places": f"read_parquet('{lake}/silver/rows/**/*.parquet', hive_partitioning = true)",
    }
    con = duckdb.connect()
    for name, source in sources.items():
        if name == "places" and "places" not in sql.lower():
            continue  # 4.3 million rows; load them only when asked.
        con.execute(f"CREATE TABLE {name} AS SELECT * FROM {source}")
    con.execute("SET enable_external_access = false")
    con.execute("SET lock_configuration = true")
    try:
        result = con.sql(sql)
        if result is not None:
            result.show(max_rows=40)
    except duckdb.Error as exc:
        print(f"rafid: {exc}", file=sys.stderr)
        return 1
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="rafid", description=__doc__)
    parser.add_argument("--source", type=Path, default=Path("source/jhu"))
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("fetch", help="download the pinned reports (about 560 MB)")
    make = commands.add_parser("build", help="build or update the lake")
    make.add_argument("--lake", type=Path, default=Path("lake"))
    make.add_argument("--workers", type=int, default=4)
    make.add_argument("--report", type=Path, help="write the report as JSON")
    make.add_argument("--page", type=Path, help="write the data file for the web page")
    make.add_argument("--any-files", action="store_true", help="skip the checksum comparison")
    commands.add_parser("check", help="compare the source files with the pinned checksums")
    ask = commands.add_parser("query", help="run one read-only SQL query on the lake")
    ask.add_argument("sql")
    ask.add_argument("--lake", type=Path, default=Path("lake"))
    args = parser.parse_args(argv)
    if args.action == "check":
        with resources.as_file(resources.files("rafid") / "reference" / "manifest.sha256") as path:
            problems = manifest.compare(scan(args.source / DAILY), path)
        print("\n".join(problems) or "all 1,143 files match the pinned checksums")
        return 1 if problems else 0
    if args.action == "query":
        return query(args.lake, args.sql)
    if args.action == "fetch":
        fetch(args.source)
        return 0
    report = build(args.source, args.lake, args.workers, not args.any_files)
    text = json.dumps(report, indent=2, ensure_ascii=False)
    if args.report:
        args.report.write_text(text + "\n", encoding="utf-8")
    else:
        print(text)
    if args.page:
        page_data.export(args.lake / "country_daily.parquet", report, args.page)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
