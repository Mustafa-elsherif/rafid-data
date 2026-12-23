import json

import pytest

from rafid.cli import main
from rafid.source import DAILY

from .conftest import FILES


@pytest.fixture
def source(tmp_path):
    folder = tmp_path / "jhu" / DAILY
    folder.mkdir(parents=True)
    for name, text in FILES.items():
        (folder / name).write_text(text, encoding="utf-8")
    return tmp_path / "jhu"


def test_build_writes_the_report_and_the_page_data(source, tmp_path):
    out, page = tmp_path / "r.json", tmp_path / "p.json"
    lake = ["--lake", str(tmp_path / "lake"), "--any-files"]
    assert main(["--source", str(source), "build", *lake, "--report", str(out),
                 "--page", str(page)]) == 0  # fmt: skip
    report = json.loads(out.read_text())
    assert (report["files"], report["layouts"], report["rows"]) == (5, 3, 13)
    assert "China" in json.loads(page.read_text())["countries"]


def test_files_that_are_not_the_pinned_ones_stop_the_build(source, tmp_path):
    with pytest.raises(SystemExit, match="not the pinned ones"):
        main(["--source", str(source), "build", "--lake", str(tmp_path / "lake")])


def test_missing_reports_say_what_to_do(tmp_path):
    with pytest.raises(SystemExit, match="rafid fetch"):
        main(["--source", str(tmp_path), "build"])


@pytest.fixture
def lake(reports, tmp_path):
    from rafid import bronze, gold, silver

    bronze.build(reports, tmp_path / "b")
    silver.build(tmp_path / "b", tmp_path / "lake" / "silver")
    gold.build(tmp_path / "lake" / "silver", tmp_path / "lake" / "country_daily.parquet")
    return tmp_path / "lake"


def test_query_reads_the_lake(lake, capsys):
    assert main(["query", "--lake", str(lake), "SELECT count(*) AS n FROM places"]) == 0
    assert "10" in capsys.readouterr().out


@pytest.mark.parametrize(
    "sql",
    ["SELECT * FROM read_csv('/etc/hostname')", "COPY country_daily TO '{out}'",
     "ATTACH '{out}' AS x", "SET enable_external_access = true", "INSTALL httpfs"],
)  # fmt: skip
def test_query_cannot_touch_other_files(lake, tmp_path, sql):
    out = tmp_path / "leak"
    assert main(["query", "--lake", str(lake), sql.format(out=out)]) == 1
    assert not out.exists()


def test_check_reports_altered_files(source, capsys):
    assert main(["--source", str(source), "check"]) == 1
    assert "missing" in capsys.readouterr().out
