from __future__ import annotations

import pytest

from agent_skills.registry import Registry, Skill, ToolError, json_schema


def _add(a: float, b: float = 1.0) -> dict:
    """两数相加"""
    return {"value": a + b}


def test_schema_infers_types_and_required():
    schema = json_schema(_add)
    assert schema["type"] == "object"
    assert schema["properties"]["a"]["type"] == "number"
    assert schema["properties"]["b"]["default"] == 1.0
    assert schema["required"] == ["a"]


def test_register_via_decorator():
    registry = Registry()

    @registry.register()
    def greet(name: str) -> str:
        """打个招呼"""
        return f"hi {name}"

    assert "greet" in registry
    assert registry.get("greet").description == "打个招呼"
    assert registry.call("greet", {"name": "wb"})["result"] == "hi wb"


def test_duplicate_name_rejected():
    registry = Registry()
    registry.add(Skill("dup", "d", _add))
    with pytest.raises(ValueError):
        registry.add(Skill("dup", "d", _add))


def test_missing_argument_is_error():
    registry = Registry()
    registry.add(Skill("add", "两数相加", _add))
    payload = registry.call("add", {})
    assert payload["ok"] is False
    assert "缺少必填参数" in payload["error"]


def test_unknown_argument_is_error():
    registry = Registry()
    registry.add(Skill("add", "两数相加", _add))
    payload = registry.call("add", {"a": 1, "nope": 2})
    assert payload["ok"] is False
    assert "未知参数" in payload["error"]


def test_unknown_tool_lists_available():
    registry = Registry()
    registry.add(Skill("add", "两数相加", _add))
    with pytest.raises(ToolError) as exc:
        registry.get("ghost")
    assert "add" in str(exc.value)


def test_exception_is_wrapped():
    registry = Registry()

    def boom() -> None:
        raise RuntimeError("炸了")

    registry.add(Skill("boom", "故意失败", boom))
    payload = registry.call("boom", {})
    assert payload["ok"] is False
    assert "炸了" in payload["error"]
