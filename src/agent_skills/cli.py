"""命令行入口：agent-skills list | run | ask | serve"""

from __future__ import annotations

import argparse
import json
import sys
from typing import Any

from .agent import Agent
from .loader import build_registry
from .mcp_server import MCPServer


def _parse_arguments(raw: list[str]) -> dict[str, Any]:
    """支持 --args '{"a":1}' 和 --args a=1,b=2 两种写法。"""
    if not raw:
        return {}

    joined = " ".join(raw).strip()
    if joined.startswith("{"):
        return json.loads(joined)

    result: dict[str, Any] = {}
    for pair in joined.split(","):
        if not pair.strip():
            continue
        if "=" not in pair:
            raise SystemExit(f"参数格式错误: {pair}（应为 key=value）")
        key, value = pair.split("=", 1)
        result[key.strip()] = json.loads(value.strip())
    return result


def cmd_list(args: argparse.Namespace) -> int:
    registry = build_registry(args.skill)
    if not registry.skills:
        print("没有加载到任何技能")
        return 0
    for skill in registry.skills:
        required = ", ".join(skill.parameters["required"]) or "无"
        print(f"- {skill.name}: {skill.description}  (必填: {required})")
    print(f"\n共 {len(registry.skills)} 个工具")
    return 0


def cmd_run(args: argparse.Namespace) -> int:
    registry = build_registry(args.skill)
    payload = registry.call(args.tool, _parse_arguments(args.args))
    print(json.dumps(payload, ensure_ascii=False, indent=2, default=str))
    return 0 if payload["ok"] else 1


def cmd_ask(args: argparse.Namespace) -> int:
    agent = Agent(build_registry(args.skill))
    result = agent.answer(" ".join(args.question))
    if args.json:
        print(json.dumps(result.to_dict(), ensure_ascii=False, indent=2, default=str))
    else:
        print(result.answer)
    return 0 if result.payload["ok"] else 1


def cmd_serve(args: argparse.Namespace) -> int:
    MCPServer(build_registry(args.skill)).serve()
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="agent-skills",
        description="一个 300 行的 Agent Skills / MCP 最小实现",
    )
    sub = parser.add_subparsers(dest="command")

    def add_common(p: argparse.ArgumentParser) -> None:
        p.add_argument("-s", "--skill", action="append", default=[], help="额外加载的技能文件，可重复")

    p_list = sub.add_parser("list", help="列出所有工具")
    add_common(p_list)
    p_list.set_defaults(func=cmd_list)

    p_run = sub.add_parser("run", help="直接调用一个工具")
    p_run.add_argument("tool", help="工具名")
    p_run.add_argument("--args", nargs="*", default=[], help='入参，如 {"a":1,"b":2} 或 a=1,b=2')
    add_common(p_run)
    p_run.set_defaults(func=cmd_run)

    p_ask = sub.add_parser("ask", help="用自然语言提问，交给 Agent 选工具")
    p_ask.add_argument("question", nargs="+", help="问题")
    p_ask.add_argument("--json", action="store_true", help="输出完整结构化结果")
    add_common(p_ask)
    p_ask.set_defaults(func=cmd_ask)

    p_serve = sub.add_parser("serve", help="以 MCP stdio 服务端方式运行")
    add_common(p_serve)
    p_serve.set_defaults(func=cmd_serve)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not getattr(args, "func", None):
        parser.print_help()
        return 0
    try:
        return args.func(args)
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main(sys.argv[1:]))
