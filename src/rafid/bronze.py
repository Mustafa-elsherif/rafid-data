"""Bronze: each report as published, in one shared shape, one Parquet file per day.

The five header layouts used between 2020 and 2023 are mapped by name. Values
stay text here, so nothing is lost before the checks in the next layer.
"""

from __future__ import annotations

import json
import os
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

import duckdb

from .source import Report

# Every name a column has had -> its one name in the lake.
COLUMNS: dict[str, tuple[str, ...]] = {
    "province": ("Province/State", "Province_State"),
    "country": ("Country/Region", "Country_Region"),
    "admin2": ("Admin2",),
    "fips": ("FIPS",),
    "updated": ("Last Update", "Last_Update"),
    "lat": ("Latitude", "Lat"),
    "lon": ("Longitude", "Long_"),
    "confirmed": ("Confirmed",),
    "deaths": ("Deaths",),
    "recovered": ("Recovered",),
    "active": ("Active",),
}
KNOWN = {name for names in COLUMNS.values() for name in names} | {
    "Combined_Key", "Incident_Rate", "Incidence_Rate", "Case_Fatality_Ratio", "Case-Fatality_Ratio",
}  # fmt: skip


class LayoutError(ValueError):
    """A report has a column this pipeline has never seen."""


@dataclass(frozen=True, slots=True)
class FileResult:
    name: str
    rows: int
    layout: str


def _header(path: Path) -> list[str]:
    with path.open(encoding="utf-8-sig") as file:
        return [c.strip() for c in file.readline().strip().split(",")]


def convert(report: Report, target: Path) -> FileResult:
    header = _header(report.path)
    unknown = set(header) - KNOWN
    if unknown:
        raise LayoutError(f"{report.path.name} has new columns: {sorted(unknown)}")
    parts = []
    for name, sources in COLUMNS.items():
        present = [f'"{s}"' for s in sources if s in header]
        expression = f"coalesce({', '.join(present)})" if present else "NULL"
        parts.append(f"nullif(trim({expression}), '') AS {name}")
    con = duckdb.connect()
    con.execute("SET threads = 1")  # Files are converted in parallel instead.
    partial = target.with_suffix(".part")
    con.execute(
        f"""
        COPY (
            SELECT DATE '{report.day.isoformat()}' AS report_date, {", ".join(parts)},
                   row_number() OVER () AS source_row
            FROM read_csv(?, all_varchar = true, header = true, encoding = 'utf-8')
        ) TO '{partial}' (FORMAT parquet, COMPRESSION zstd)
        """,
        [str(report.path)],
    )
    rows = con.execute("SELECT count(*) FROM read_parquet(?)", [str(partial)]).fetchall()[0][0]
    con.close()
    os.replace(partial, target)
    return FileResult(report.path.name, rows, "|".join(header))


def state(folder: Path) -> dict[str, dict]:
    """What is already converted: checksum, rows and layout by file name."""
    path = folder / "_state.json"
    return json.loads(path.read_text()) if path.exists() else {}


def build(reports: list[Report], folder: Path, workers: int = 4) -> dict:
    """Convert new or changed reports only. Returns what was done."""
    folder.mkdir(parents=True, exist_ok=True)
    state_path = folder / "_state.json"
    done_before = state(folder)
    todo = [
        r for r in reports
        if done_before.get(r.path.name, {}).get("sha256") != r.sha256
        or not (folder / f"{r.day.isoformat()}.parquet").exists()
    ]  # fmt: skip
    with ThreadPoolExecutor(workers) as pool:
        done = list(pool.map(lambda r: (r, convert(r, folder / f"{r.day}.parquet")), todo))
    for report, result in done:
        done_before[report.path.name] = {"sha256": report.sha256, "rows": result.rows,
                                   "layout": result.layout}  # fmt: skip
    current = {r.path.name for r in reports}
    for name in set(done_before) - current:  # A report that disappeared upstream.
        del done_before[name]
    for path in folder.glob("*.parquet"):
        if path.stem not in {r.day.isoformat() for r in reports}:
            path.unlink()
    partial = state_path.with_suffix(".part")
    partial.write_text(json.dumps(done_before, indent=1, sort_keys=True))
    os.replace(partial, state_path)
    return {"converted": len(todo), "kept": len(reports) - len(todo),
            "rows": sum(s["rows"] for s in done_before.values())}  # fmt: skip


def layouts(done: dict[str, dict]) -> list[dict]:
    """Files and rows for each header layout, in the order the layouts first appeared.

    ``done`` is the bronze state: a layout, a row count and a checksum by file name.
    """
    from .source import report_day

    dated = [(day, entry) for name, entry in done.items() if (day := report_day(Path(name)))]
    found: dict[str, dict] = {}
    for day, entry in sorted(dated, key=lambda pair: pair[0]):
        group = found.setdefault(
            entry["layout"],
            {
                "columns": entry["layout"].split("|"),
                "files": 0,
                "rows": 0,
                "first_day": day.isoformat(),
            },  # fmt: skip
        )
        group["files"] += 1
        group["rows"] += entry["rows"]
        group["last_day"] = day.isoformat()
    return list(found.values())
