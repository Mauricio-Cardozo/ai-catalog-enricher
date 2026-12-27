import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent
WEB = ROOT / "web"
sys.path.insert(0, str(WEB))

import bridge  # noqa: E402


def test_sample_result_matches_the_tool():
    """The page shows this file before Python loads, so it must stay in sync."""
    sample = WEB / "samples" / "messy_catalog.csv"
    assert sample.read_bytes() == (ROOT / "sample_data" / sample.name).read_bytes()
    saved = json.loads(sample.with_suffix(".json").read_text(encoding="utf-8"))
    assert json.loads(bridge.process_json(str(sample))) == saved


def test_limits_rows(tmp_path):
    f = tmp_path / "list.csv"
    f.write_text("name\n" + "\n".join(f"A{i}" for i in range(12)))
    result = bridge.process(str(f), limit=5)
    assert (result["total"], len(result["raw"]["rows"])) == (12, 5)
    assert all(len(view["rows"]) == 5 for view in result["views"].values())


def test_unsupported_file_is_a_readable_error(tmp_path):
    f = tmp_path / "list.docx"
    f.write_text("x")
    with pytest.raises(ValueError, match="Unsupported format"):
        bridge.process(str(f))
