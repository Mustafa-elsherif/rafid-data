from datetime import date
from pathlib import Path

from rafid.manifest import compare, write
from rafid.source import report_day, scan


def test_dates_come_from_file_names():
    assert report_day(Path("03-09-2023.csv")) == date(2023, 3, 9)
    assert report_day(Path("README.md")) is None
    assert report_day(Path("3-9-2023.csv")) is None


def test_manifest_finds_every_kind_of_difference(tmp_path):
    for name in ("01-01-2021.csv", "01-02-2021.csv"):
        (tmp_path / name).write_text(name)
    write(scan(tmp_path), tmp_path / "m")
    assert compare(scan(tmp_path), tmp_path / "m") == []
    (tmp_path / "01-01-2021.csv").write_text("edited")
    (tmp_path / "01-02-2021.csv").unlink()
    (tmp_path / "01-03-2021.csv").write_text("new")
    assert compare(scan(tmp_path), tmp_path / "m") == [
        "missing: 01-02-2021.csv", "unexpected: 01-03-2021.csv", "changed: 01-01-2021.csv"
    ]  # fmt: skip
