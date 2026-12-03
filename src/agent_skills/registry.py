"""工具注册表：把一个普通 Python 函数变成 Agent / MCP 都能调用的工具。

核心只有一个概念：Skill = 名字 + 描述 + 函数（参数表由函数签名自动推导）。
"""

from __future__ import annotations

import inspect
from dataclasses import dataclass
from typing import Any, Callable, get_type_hints

_JSON_TYPES = {
    str: "string",
    int: "integer",
    float: "number",
    bool: "boolean",
    list: "array",
    dict: "object",
}


class ToolError(Exception):
    """工具调用失败。会被上层包装成结构化错误，而不是直接抛出堆栈。"""


def json_schema(func: Callable[..., Any]) -> dict[str, Any]:
    """从函数签名推导出 JSON Schema 形式的入参定义。"""
    hints = get_type_hints(func)
    properties: dict[str, Any] = {}
    required: list[str] = []

    for name, param in inspect.signature(func).parameters.items():
        if name in ("self", "cls") or param.kind in (
            inspect.Parameter.VAR_POSITIONAL,
            inspect.Parameter.VAR_KEYWORD,
        ):
            continue
        spec: dict[str, Any] = {"type": _JSON_TYPES.get(hints.get(name, str), "string")}
        if param.default is inspect.Parameter.empty:
            required.append(name)
        else:
            spec["default"] = param.default
        properties[name] = spec

    return {"type": "object", "properties": properties, "required": required}


@dataclass(frozen=True)
class Skill:
    """一个可被调用的能力单元。"""

    name: str
    description: str
    func: Callable[..., Any]

    @property
    def parameters(self) -> dict[str, Any]:
        return json_schema(self.func)

    def to_dict(self) -> dict[str, Any]:
        """MCP tools/list 里单个工具的形态。"""
        return {
            "name": self.name,
            "description": self.description,
            "inputSchema": self.parameters,
        }

    def run(self, **kwargs: Any) -> Any:
        accepted = {k: v for k, v in kwargs.items() if k in inspect.signature(self.func).parameters}
        unknown = set(kwargs) - set(accepted)
        if unknown:
            raise ToolError(f"未知参数: {', '.join(sorted(unknown))}")

        missing = [n for n in self.parameters["required"] if n not in accepted]
        if missing:
            raise ToolError(f"缺少必填参数: {', '.join(missing)}")

        try:
            return self.func(**accepted)
        except ToolError:
            raise
        except Exception as exc:  # noqa: BLE001 - 统一收敛成工具错误
            raise ToolError(f"{self.name} 执行失败: {exc}") from exc


class Registry:
    """工具集合，支持装饰器注册和动态追加。"""

    def __init__(self) -> None:
        self._skills: dict[str, Skill] = {}

    def __len__(self) -> int:
        return len(self._skills)

    def __contains__(self, name: object) -> bool:
        return name in self._skills

    @property
    def skills(self) -> list[Skill]:
        return sorted(self._skills.values(), key=lambda s: s.name)

    def register(
        self,
        name: str | None = None,
        description: str | None = None,
    ) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
        """用法::

            @registry.register()
            def add(a: float, b: float) -> float:
                "两数相加"
                return a + b
        """

        def decorator(func: Callable[..., Any]) -> Callable[..., Any]:
            doc = (inspect.getdoc(func) or "").strip().splitlines()
            self.add(
                Skill(
                    name=name or func.__name__,
                    description=description or (doc[0] if doc else func.__name__),
                    func=func,
                )
            )
            return func

        return decorator

    def add(self, skill: Skill) -> Skill:
        if skill.name in self._skills:
            raise ValueError(f"工具重名: {skill.name}")
        self._skills[skill.name] = skill
        return skill

    def get(self, name: str) -> Skill:
        try:
            return self._skills[name]
        except KeyError:
            raise ToolError(f"没有名为 {name} 的工具，可用: {', '.join(sorted(self._skills))}") from None

    def call(self, name: str, arguments: dict[str, Any] | None = None) -> dict[str, Any]:
        """永远返回结构化结果，方便 Agent / MCP 直接消费。"""
        try:
            result = self.get(name).run(**(arguments or {}))
        except ToolError as exc:
            return {"ok": False, "tool": name, "error": str(exc)}
        return {"ok": True, "tool": name, "result": result}
