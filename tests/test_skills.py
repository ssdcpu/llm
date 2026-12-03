from __future__ import annotations

from pathlib import Path

from agent_skills.loader import build_registry, load_package_skills, load_skill_file

EXAMPLES = Path(__file__).resolve().parents[1] / "examples" / "custom_skill.py"


def test_builtin_skills_loaded():
    names = {s.name for s in load_package_skills()}
    assert {"add", "average", "count_files", "read_text"} <= names


def test_add_and_average():
    registry = build_registry()
    assert registry.call("add", {"a": 2, "b": 3})["result"]["value"] == 5
    assert registry.call("average", {"numbers": [1, 2, 3]})["result"]["value"] == 2.0


def test_average_rejects_empty():
    payload = build_registry().call("average", {"numbers": []})
    assert payload["ok"] is False
    assert "不能为空" in payload["error"]


def test_count_files(tmp_path: Path):
    (tmp_path / "a.py").write_text("x", encoding="utf-8")
    (tmp_path / "b.py").write_text("x", encoding="utf-8")
    (tmp_path / "c.md").write_text("x", encoding="utf-8")

    result = build_registry().call("count_files", {"path": str(tmp_path)})["result"]
    assert result["total"] == 3
    assert result["by_suffix"][".py"] == 2


def test_count_files_missing_path():
    payload = build_registry().call("count_files", {"path": "no/such/dir"})
    assert payload["ok"] is False
    assert "路径不存在" in payload["error"]


def test_read_text_truncates(tmp_path: Path):
    target = tmp_path / "note.txt"
    target.write_text("hello world", encoding="utf-8")
    result = build_registry().call("read_text", {"path": str(target), "max_chars": 5})["result"]
    assert result["preview"] == "hello"
    assert result["truncated"] is True


def test_external_skill_file():
    skills = load_skill_file(EXAMPLES)
    assert {s.name for s in skills} == {"sha256", "word_count"}

    registry = build_registry([EXAMPLES])
    payload = registry.call("word_count", {"text": "agent skills mcp"})
    assert payload["result"]["words"] == 3
