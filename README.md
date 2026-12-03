# agent-skills-lite

> 一个刻意写小的 **Agent Skills + MCP** 实现：把普通 Python 函数，变成 Agent 能自动挑选、MCP 客户端能直接调用的工具。零第三方依赖，只用标准库。

[![CI](https://github.com/ssdcpu/llm/actions/workflows/ci.yml/badge.svg)](https://github.com/ssdcpu/llm/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.9%2B-blue)
![License](https://img.shields.io/badge/license-MIT-green)

## 这个项目解决什么问题

写 Agent 最难的不是调模型，而是**怎么让模型的手变长**。业界逐渐收敛到两个概念：

- **Skill（技能）**：一个函数 + 一段说明，告诉模型「你能做什么、参数长什么样」。
- **MCP**：一套标准协议，让任意客户端（编辑器、桌面端、别的 Agent）都能发现并调用这些技能。

这个仓库把两者压到最小可读的规模：**约 600 行源码、4 个核心概念、0 个依赖**。你可以在一小时内读完，再拿去改。

## 核心概念

| 概念 | 位置 | 一句话 |
| --- | --- | --- |
| `Skill` | `registry.py` | 名字 + 描述 + 函数；参数表由**函数签名自动推导**，不用手写 schema |
| `Registry` | `registry.py` | 技能集合，`call()` 永远返回结构化结果，不抛堆栈 |
| `Loader` | `loader.py` | 扫包自动发现 + 支持外部单文件技能热插拔 |
| `MCPServer` | `mcp_server.py` | 把 Registry 包成 stdio JSON-RPC 服务端 |
| `Agent` | `agent.py` | 规划 → 选工具 → 执行 → 组织回答的完整闭环 |

## 快速开始

要求 Python 3.9+，不需要安装任何依赖：

```bash
git clone https://github.com/ssdcpu/llm.git
cd llm

python main.py list                              # 列出所有工具及其必填参数
python main.py run add --args a=1,b=2            # 直接调工具（也支持 JSON：--args '{"a":1,"b":2}'）
python main.py ask "这几个数的平均是多少 1 2 3 4"   # 让 Agent 自己选工具
python main.py ask "这个目录下有多少文件 ." --json     # 看完整决策过程
```

也可以按标准包安装，得到 `agent-skills` 命令：

```bash
pip install -e ".[dev]"
agent-skills list
```

## 作为 MCP 服务端接入

`python main.py serve` 会在 stdio 上跑一个 MCP 服务端（换行分隔的 JSON-RPC 2.0），实现 `initialize` / `ping` / `tools/list` / `tools/call`。

任意支持 MCP 的客户端里加一段配置即可（路径换成你自己的）：

```json
{
  "mcpServers": {
    "agent-skills-lite": {
      "command": "python",
      "args": ["/absolute/path/to/llm/main.py", "serve"]
    }
  }
}
```

手工验证协议：

```bash
echo '{"jsonrpc":"2.0","id":1,"method":"tools/list"}' | python main.py serve
```

## 加一个技能

技能就是普通函数。丢进 `src/agent_skills/skills/` 就会自动被发现：

```python
# src/agent_skills/skills/weather_skill.py
from ..registry import Skill


def get_weather(city: str, unit: str = "c") -> dict:
    """查询城市天气。"""
    return {"city": city, "temp": 21, "unit": unit}


SKILLS = [Skill(name="get_weather", description="查询城市天气", func=get_weather)]
```

不想改仓库？把技能写成一个独立文件，用 `-s` 挂进来即可（见 [`examples/custom_skill.py`](examples/custom_skill.py)）：

```bash
python main.py list -s examples/custom_skill.py
python main.py run sha256 --args text=hello -s examples/custom_skill.py
```

## 目录结构

```
llm/
├── main.py                          # 零安装入口
├── src/agent_skills/
│   ├── registry.py                  # Skill / Registry / schema 推导
│   ├── loader.py                    # 内置扫描 + 外部技能文件
│   ├── mcp_server.py                # MCP stdio 服务端
│   ├── agent.py                     # 规划器 + Agent 循环
│   ├── cli.py                       # list / run / ask / serve
│   └── skills/                      # 内置技能（math / file）
├── examples/custom_skill.py         # 外部技能示例
├── tests/                           # pytest，29 个用例
└── .github/workflows/ci.yml         # 3.9 / 3.11 / 3.13 三版本矩阵
```

## 设计取舍

- **参数表从签名推导，而不是写 YAML**。少一份需要同步的元数据，也就少一类「文档和代码不一致」的 bug。
- **`Registry.call()` 不抛异常**。Agent 和 MCP 都需要「失败也是一条正常结果」，否则一次工具报错就会炸掉整轮对话。
- **Planner 做成可替换接口**。默认 `RulePlanner` 用关键词 + 正则，跑起来不需要 API Key；换成 LLM 只需实现同样的 `plan()` 签名。
- **MCP 只做 tools**。resources / prompts / sampling 都刻意省略，避免读代码时被协议细节淹没。

## 局限（提前说清楚）

- `RulePlanner` 只会关键词匹配，不理解语义——它存在的意义是让项目**不联网也能跑通全链路**。
- 没有鉴权、没有并发控制、没有工具级超时，不适合直接对公网暴露。
- `tools/call` 的返回只做文本化 JSON，没做结构化 content 类型。

## 下一步可以做什么

1. 把 `RulePlanner` 换成 OpenAI / 兼容接口的 function-calling planner（retry + 反思）。
2. 给 `Registry` 加工具级超时与并发执行。
3. 支持 MCP 的 `resources` 与 `prompts`，补齐协议另一半。
4. 技能加版本号与权限声明（读写文件这类高危能力应该显式授权）。

## License

[MIT](LICENSE)
