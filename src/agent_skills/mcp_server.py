"""一个够用就好的 MCP 服务端（stdio，JSON-RPC 2.0 换行分隔）。

只实现教学需要的最小方法集：initialize / ping / tools/list / tools/call。
真实 MCP 还有 resources、prompts、notifications 等，这里刻意不做。
"""

from __future__ import annotations

import json
import sys
from typing import Any, TextIO

from .registry import Registry

PROTOCOL_VERSION = "2024-11-05"
SERVER_INFO = {"name": "agent-skills-lite", "version": "0.1.0"}


class MCPError(Exception):
    def __init__(self, code: int, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


class MCPServer:
    """把 Registry 包成 MCP 服务端。handle() 是纯函数，方便直接单测。"""

    def __init__(self, registry: Registry) -> None:
        self.registry = registry

    def handle(self, request: dict[str, Any]) -> dict[str, Any] | None:
        req_id = request.get("id")
        method = request.get("method")
        params = request.get("params") or {}

        # 通知（无 id）不需要回包
        if req_id is None and method and method.startswith("notifications/"):
            return None

        try:
            result = self._dispatch(method, params)
        except MCPError as exc:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": exc.code, "message": exc.message},
            }
        return {"jsonrpc": "2.0", "id": req_id, "result": result}

    def _dispatch(self, method: str | None, params: dict[str, Any]) -> Any:
        if method == "initialize":
            return {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": SERVER_INFO,
            }
        if method == "ping":
            return {}
        if method == "tools/list":
            return {"tools": [skill.to_dict() for skill in self.registry.skills]}
        if method == "tools/call":
            name = params.get("name")
            if not name:
                raise MCPError(-32602, "tools/call 缺少 name 参数")
            payload = self.registry.call(name, params.get("arguments") or {})
            text = json.dumps(payload, ensure_ascii=False, default=str)
            return {"content": [{"type": "text", "text": text}], "isError": not payload["ok"]}
        raise MCPError(-32601, f"不支持的方法: {method}")

    def serve(self, stdin: TextIO | None = None, stdout: TextIO | None = None) -> None:
        """阻塞式读取 stdin，一行一个请求，一行一个响应。"""
        reader = stdin or sys.stdin
        writer = stdout or sys.stdout
        for line in reader:
            line = line.strip()
            if not line:
                continue
            try:
                request = json.loads(line)
            except json.JSONDecodeError as exc:
                response = {
                    "jsonrpc": "2.0",
                    "id": None,
                    "error": {"code": -32700, "message": f"JSON 解析失败: {exc}"},
                }
            else:
                response = self.handle(request)
            if response is not None:
                writer.write(json.dumps(response, ensure_ascii=False) + "\n")
                writer.flush()


def main() -> int:
    from .loader import build_registry

    MCPServer(build_registry()).serve()
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
