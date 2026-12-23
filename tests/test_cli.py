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
