from pathlib import Path

from handlechecker.runtime.fragment_cli import _load_target_set, _status_label


def test_status_complete_when_not_running() -> None:
    assert _status_label(running=False, covered=479024, unique_total=479024) == "✅ tugadi"


def test_status_stopped_incomplete() -> None:
    label = _status_label(running=False, covered=100, unique_total=479024)
    assert "to‘xtagan" in label
    assert "478,924" in label


def test_load_target_set_counts_unique(tmp_path: Path) -> None:
    path = tmp_path / "c.jsonl"
    path.write_text(
        '{"username":"alpha"}\n{"username":"beta"}\n{"username":"alpha"}\n',
        encoding="utf-8",
    )
    lines, unique, names = _load_target_set(path)
    assert lines == 3
    assert unique == 2
    assert names == {"alpha", "beta"}
