"""最小 Agent 循环：理解问题 -> 选工具 -> 执行 -> 组织回答。

这里的 Planner 是规则版（不联网、不需要 API Key）。
想接大模型，只要实现同样的 ``plan()`` 接口替换掉 RulePlanner 即可。
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Protocol

from .registry import Registry

_PATH_RE = re.compile(r"(?:[A-Za-z]:[\\/]|\.{1,2}/|/)[^\s，。；;、]+|[\w\-]+\.(?:py|md|txt|json|toml|cfg|ya?ml)")
_NUM_RE = re.compile(r"-?\d+(?:\.\d+)?")


@dataclass
class Plan:
    tool: str
    arguments: dict[str, Any] = field(default_factory=dict)
    reason: str = ""


@dataclass
class AgentResult:
    question: str
    plan: Plan | None
    payload: dict[str, Any]
    answer: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "question": self.question,
            "plan": None if self.plan is None else {"tool": self.plan.tool, "arguments": self.plan.arguments},
            "payload": self.payload,
            "answer": self.answer,
        }


class Planner(Protocol):
    def plan(self, question: str, registry: Registry) -> Plan | None: ...


class RulePlanner:
    """关键词 + 正则的意图识别，够 demo 用，也方便对照换成 LLM。"""

    def plan(self, question: str, registry: Registry) -> Plan | None:
        text = question.strip()
        numbers = [float(n) for n in _NUM_RE.findall(text)]
        path_match = _PATH_RE.search(text)
        path = path_match.group(0) if path_match else "."

        if "average" in registry and any(k in text for k in ("平均", "均值")):
            return Plan("average", {"numbers": numbers}, "命中「平均」关键词")

        if "add" in registry and any(k in text for k in ("相加", "求和", "加起来")) and len(numbers) >= 2:
            return Plan("add", {"a": numbers[0], "b": numbers[1]}, "命中「相加」关键词且提取到两个数字")

        if "count_files" in registry and any(k in text for k in ("文件", "目录", "多少")):
            return Plan("count_files", {"path": path}, "命中「文件/目录」关键词")

        if "read_text" in registry and any(k in text for k in ("读取", "看一下", "内容", "预览")):
            return Plan("read_text", {"path": path, "max_chars": 300}, "命中「读取」关键词")

        return None


class Agent:
    def __init__(self, registry: Registry, planner: Planner | None = None) -> None:
        self.registry = registry
        self.planner = planner or RulePlanner()

    def answer(self, question: str) -> AgentResult:
        plan = self.planner.plan(question, self.registry)
        if plan is None:
            payload = {"ok": False, "error": "没有匹配到能处理这个问题的工具"}
            return AgentResult(question, None, payload, "抱歉，当前技能包里没有能处理这个问题的工具。")

        payload = self.registry.call(plan.tool, plan.arguments)
        if not payload["ok"]:
            return AgentResult(question, plan, payload, f"调用 {plan.tool} 失败：{payload['error']}")
        return AgentResult(question, plan, payload, self._render(plan.tool, payload["result"]))

    @staticmethod
    def _render(tool: str, result: Any) -> str:
        if tool == "add":
            return f"{tool}：{result['expression']} = {result['value']}"
        if tool == "average":
            return f"共 {result['count']} 个数字，平均值是 {result['value']}"
        if tool == "count_files":
            detail = "，".join(f"{k} {v} 个" for k, v in result["by_suffix"].items()) or "无"
            return f"{result['root']} 下共 {result['total']} 个文件（{detail}）"
        if tool == "read_text":
            return f"{result['path']} 共 {result['chars']} 字符：\n{result['preview']}"
        return str(result)
