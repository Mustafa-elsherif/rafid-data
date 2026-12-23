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
        "layouts": len({s["layout"] for s in bronze.state(lake / "bronze").values()}),
        "rows": converted["rows"],
        "outcomes": outcomes,
        "country_days": rows,
        "validation": validate.against_series(table, series) if series.exists() else None,
        "findings": findings.compute(table),
    }
    print(json.dumps({"converted": converted["converted"], "seconds": timings}), file=sys.stderr)
    return report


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
    args = parser.parse_args(argv)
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
