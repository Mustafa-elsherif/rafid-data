"""A checked list of every source file, kept in the repository."""

from __future__ import annotations

from pathlib import Path

from .source import Report


def write(reports: list[Report], path: Path) -> None:
    lines = [f"{r.sha256}  {r.path.name}" for r in reports]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def read(path: Path) -> dict[str, str]:
    expected = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        digest, name = line.split("  ", 1)
        expected[name] = digest
    return expected


def compare(reports: list[Report], path: Path) -> list[str]:
    """Problems found; an empty list means the files are exactly the published ones."""
    expected, actual = read(path), {r.path.name: r.sha256 for r in reports}
    problems = [f"missing: {n}" for n in sorted(set(expected) - set(actual))]
    problems += [f"unexpected: {n}" for n in sorted(set(actual) - set(expected))]
    problems += [
        f"changed: {n}" for n in sorted(expected) if n in actual and expected[n] != actual[n]
    ]
    return problems
