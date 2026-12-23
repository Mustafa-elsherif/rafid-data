"""Fetch the published daily reports at one pinned commit and check every file."""

from __future__ import annotations

import hashlib
import re
import subprocess
from dataclasses import dataclass
from datetime import date
from pathlib import Path

REPOSITORY = "https://github.com/CSSEGISandData/COVID-19"
COMMIT = "4360e50239b4eb6b22f3a1759323748f36752177"
DAILY = "csse_covid_19_data/csse_covid_19_daily_reports"
SERIES = "csse_covid_19_data/csse_covid_19_time_series"
_NAME = re.compile(r"^(\d{2})-(\d{2})-(\d{4})\.csv$")


@dataclass(frozen=True, slots=True)
class Report:
    path: Path
    day: date
    sha256: str


def report_day(path: Path) -> date | None:
    """The date in the file name. The rows' own timestamps disagree too often to use."""
    match = _NAME.match(path.name)
    if not match:
        return None
    month, day, year = map(int, match.groups())
    return date(year, month, day)


def digest(path: Path) -> str:
    sha = hashlib.sha256()
    with path.open("rb") as file:
        for block in iter(lambda: file.read(1 << 20), b""):
            sha.update(block)
    return sha.hexdigest()


def scan(folder: Path) -> list[Report]:
    reports = []
    for path in sorted(folder.glob("*.csv")):
        day = report_day(path)
        if day is not None:
            reports.append(Report(path, day, digest(path)))
    return sorted(reports, key=lambda r: r.day)


def fetch(target: Path) -> Path:
    """Sparse, shallow clone of only the two folders that are needed."""
    if not (target / ".git").exists():
        target.mkdir(parents=True, exist_ok=True)
        git = ["git", "-C", str(target)]
        for step in (
            ["init", "-q"],
            ["remote", "add", "origin", REPOSITORY],
            ["sparse-checkout", "set", DAILY, SERIES],
            ["fetch", "-q", "--depth", "1", "--filter=blob:none", "origin", COMMIT],
            ["checkout", "-q", "FETCH_HEAD"],
        ):
            subprocess.run([*git, *step], check=True)  # noqa: S603, S607 - fixed arguments
    command = ["git", "-C", str(target), "rev-parse", "HEAD"]
    done = subprocess.run(command, check=True, capture_output=True, text=True)  # noqa: S603, S607
    head = done.stdout.strip()
    if head != COMMIT:
        raise RuntimeError(f"{target} holds commit {head}, not the pinned one")
    return target
