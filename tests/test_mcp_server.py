from __future__ import annotations

import io
import json

from agent_skills.loader import build_registry
from agent_skills.mcp_server import MCPServer


def _server() -> MCPServer:
    return MCPServer(build_registry())


def test_initialize():
    response = _server().handle({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
    assert response["result"]["serverInfo"]["name"] == "agent-skills-lite"
    assert "tools" in response["result"]["capabilities"]


def test_tools_list_shape():
    response = _server().handle({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
    tools = response["result"]["tools"]
    assert tools
    assert {"name", "description", "inputSchema"} == set(tools[0])


def test_tools_call_success():
    response = _server().handle(
        {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {"name": "add", "arguments": {"a": 1, "b": 2}},
        }
    )
    content = response["result"]["content"][0]
    assert content["type"] == "text"
    assert json.loads(content["text"])["result"]["value"] == 3
    assert response["result"]["isError"] is False


def test_tools_call_failure_sets_is_error():
    response = _server().handle(
        {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "add", "arguments": {}}}
    )
    assert response["result"]["isError"] is True


def test_tools_call_without_name():
    response = _server().handle({"jsonrpc": "2.0", "id": 5, "method": "tools/call", "params": {}})
    assert response["error"]["code"] == -32602


def test_unknown_method():
    response = _server().handle({"jsonrpc": "2.0", "id": 6, "method": "resources/list"})
    assert response["error"]["code"] == -32601


def test_notification_gets_no_reply():
    assert _server().handle({"jsonrpc": "2.0", "method": "notifications/initialized"}) is None


def test_serve_reads_line_protocol():
    stdin = io.StringIO('{"jsonrpc":"2.0","id":7,"method":"ping"}\nnot-json\n')
    stdout = io.StringIO()
    _server().serve(stdin, stdout)
    lines = [json.loads(line) for line in stdout.getvalue().strip().splitlines()]
    assert lines[0]["result"] == {}
    assert lines[1]["error"]["code"] == -32700
