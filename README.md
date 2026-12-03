# agent-skills-lite

> 一个刻意写小的 **Agent Skills + MCP** 实现：把普通 Python 函数，变成 Agent 能自动挑选、MCP 客户端能直接调用的工具。**零第三方依赖，只用标准库，634 行源码，29 个测试。**

[![CI](https://github.com/ssdcpu/llm/actions/workflows/ci.yml/badge.svg)](https://github.com/ssdcpu/llm/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.9%2B-blue)
![Dependencies](https://img.shields.io/badge/dependencies-0-brightgreen)
![License](https://img.shields.io/badge/license-MIT-green)

---

## 为什么会有这个项目

做 Agent 应用，真正难的不是调模型，而是**怎么让模型的手变长**。

模型本身只会输出文字。要让它读文件、查数据库、发消息，你必须先回答三个问题：

1. **能力怎么描述？** 模型怎么知道「有这么一个工具，它叫什么、要什么参数」？
2. **描述怎么传递？** 这套描述用什么格式、走什么协议交给模型或宿主程序？
3. **结果怎么回来？** 工具报错了怎么表达，才不至于炸掉整轮对话？

业界对这三个问题已经收敛出两个答案：**Skill（技能）** 负责第 1 点——一个函数配一段说明；**MCP（Model Context Protocol）** 负责第 2、3 点——一套标准协议，让任意客户端都能发现并调用这些技能。

问题是，现成的实现动辄几千上万行：协议层、序列化层、并发层、鉴权层叠在一起，读完还是不知道「最小可用的东西到底长什么样」。

这个仓库就是那个最小可用版本。**四个文件、五个概念、零依赖**，你可以在一小时内读完每一行，然后放心地改它。

## 它能做什么

- 用 `@registry.register()` 装饰一个普通函数，它的参数表就自动变成了 JSON Schema——**不用手写任何 YAML**
- 把技能丢进 `src/agent_skills/skills/` 就会被自动发现；也可以写成独立 `.py` 文件，用 `-s` 参数热插拔
- `python main.py serve` 直接变成一个 **MCP stdio 服务端**，任何支持 MCP 的客户端都能接
- `python main.py ask "这个目录下有多少文件"` 走完整的 **规划 → 选工具 → 执行 → 组织回答** 闭环
- 全程不联网、不需要 API Key，`git clone` 完就能跑

## 它刻意不做什么

| 不做 | 原因 |
| --- | --- |
| 不实现 MCP 的 resources / prompts / sampling | 协议的另一半对理解「工具调用」没有增量价值，只会让代码变长 |
| 不内置 LLM 调用 | 会把「跑不起来」和「没填 Key」绑在一起；Planner 留成接口，想接自己接 |
| 不做并发、超时、鉴权、限流 | 这些是工程层的事，不是概念层的事 |
| 不引入 pydantic / attrs | 类型推导用 `inspect` + `typing` 就够，少一个依赖少一个坑 |

---

## 架构一览

```
                     ┌──────────────────────────────┐
                     │          你的技能             │
                     │  def count_files(path: str)  │
                     │      -> dict: ...            │
                     └──────────────┬───────────────┘
                                    │ 模块级 SKILLS 列表
                                    ▼
   ┌──────────────┐          ┌─────────────┐          ┌──────────────┐
   │    loader    │─────────▶│  Registry   │◀─────────│  mcp_server  │
   │ 内置扫描/外部 │  装配    │ 名字+描述+  │  包装    │  JSON-RPC    │
   │   文件加载    │          │ 函数+Schema │          │  stdio 服务  │
   └──────────────┘          └──────┬──────┘          └──────────────┘
                                    │ call()
                                    ▼
                             ┌─────────────┐
                             │   Agent     │
                             │ Planner+循环│
                             └─────────────┘
```

一句话概括数据流：**技能 → 注册表 → 分发给 Agent 或 MCP 客户端**。Registry 是唯一的中心，两边都只是它的不同出口。

## 一次 `ask` 的完整生命周期

```
你: "这个目录下有多少文件 C:\projects\llm"
                 │
                 ▼
        ┌────────────────┐      读注册表：有哪些工具可用、
        │  RulePlanner   │◄───── 名字是什么、必填参数是什么
        └───────┬────────┘
                │ Plan(tool="count_files",
                │      arguments={"path": "C:\\projects\\llm"})
                ▼
        ┌────────────────┐
        │    Registry    │  校验参数 → 调用函数 → 捕获异常
        └───────┬────────┘
                │ {"ok": true, "result": {"total": 21, ...}}
                ▼
        ┌────────────────┐
        │ Agent._render  │  把结构化结果翻译成人话
        └───────┬────────┘
                ▼
你: "C:\projects\llm 下共 21 个文件（.py 16 个，.md 1 个，…）"
```

注意几个刻意的设计：

- **Planner 拿到的是整个注册表**，不是硬编码的工具名。加工具不需要改 Agent。
- **`call()` 不抛异常**。工具失败时返回 `{"ok": false, "error": "..."}`，Planner 有机会重试或换方案，而不是让整轮对话崩掉。
- **渲染和决策分离**。`_render()` 只负责措辞，换个说法不影响工具逻辑。

---

## 核心概念

| 概念 | 文件 | 承担什么 |
| --- | --- | --- |
| `Skill` | `registry.py` | 名字 + 描述 + 函数。参数表由 `inspect.signature` + `get_type_hints` 自动推导 |
| `Registry` | `registry.py` | 技能集合。负责重名检查、参数校验、异常归一化 |
| `loader` | `loader.py` | 两条加载路径：`pkgutil` 扫描包内模块、`importlib.util` 加载任意 `.py` 文件 |
| `MCPServer` | `mcp_server.py` | 把 Registry 包装成 stdio JSON-RPC 2.0 服务端。`handle()` 是纯函数，可直接单测 |
| `Agent` | `agent.py` | 组合 Planner 与 Registry，形成「理解 → 决策 → 执行 → 表达」闭环 |

`Skill` 是整个项目的原子单位，它只有一个不变量：**函数签名就是契约**。描述从 docstring 第一行取，参数类型从注解取，必填性从有没有默认值判断。元数据只有一处来源，就永远不会和代码不一致。

## 快速开始

要求 Python 3.9+，**不需要安装任何依赖**：

```bash
git clone https://github.com/ssdcpu/llm.git
cd llm

python main.py list                                # 列出工具及其必填参数
python main.py run add --args a=1,b=2              # 直接调工具
python main.py run add --args '{"a":1,"b":2}'      # 也支持 JSON 写法
python main.py ask "这几个数的平均是多少 1 2 3 4"    # 让 Agent 自己选工具
python main.py ask "这个目录下有多少文件 ." --json    # 打印完整决策过程
```

想装成命令：

```bash
pip install -e ".[dev]"
agent-skills list
```

## 接入 MCP 客户端

`python main.py serve` 在 stdio 上跑一个 MCP 服务端（换行分隔的 JSON-RPC 2.0）。在任意支持 MCP 的客户端里加一段配置（路径换成你自己的绝对路径）：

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

## 协议长什么样

不用装客户端也能看懂。这个项目支持的四个方法，报文就是这样一来一回：

**握手**

```json
→ {"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2024-11-05"}}
← {"jsonrpc":"2.0","id":1,"result":{"protocolVersion":"2024-11-05",
     "capabilities":{"tools":{"listChanged":false}},
     "serverInfo":{"name":"agent-skills-lite","version":"0.1.0"}}}
```

**发现工具**

```json
→ {"jsonrpc":"2.0","id":2,"method":"tools/list"}
← {"jsonrpc":"2.0","id":2,"result":{"tools":[
     {"name":"count_files","description":"统计目录下的文件数量，可按后缀过滤",
      "inputSchema":{"type":"object",
                     "properties":{"path":{"type":"string","default":"."},
                                   "suffix":{"type":"string","default":""}},
                     "required":[]}}]}}
```

**调用工具**

```json
→ {"jsonrpc":"2.0","id":3,"method":"tools/call",
   "params":{"name":"add","arguments":{"a":1,"b":2}}}
← {"jsonrpc":"2.0","id":3,"result":{
     "content":[{"type":"text","text":"{\"ok\": true, \"tool\": \"add\", \"result\": {\"expression\": \"1 + 2\", \"value\": 3}}"}],
     "isError":false}}
```

**出错时**（工具内部抛异常也不返回堆栈，只返回一条结构化错误）

```json
→ {"jsonrpc":"2.0","id":4,"method":"tools/call","params":{"name":"add","arguments":{}}}
← {"jsonrpc":"2.0","id":4,"result":{"content":[{"type":"text",
     "text":"{\"ok\": false, \"tool\": \"add\", \"error\": \"缺少必填参数: a, b\"}"}],"isError":true}}
```

方法不存在返回 `-32601`，参数缺失返回 `-32602`，JSON 解析失败返回 `-32700`。三个码覆盖了绝大多数客户端会遇到的失败路径。

命令行直接验证：

```bash
echo '{"jsonrpc":"2.0","id":1,"method":"tools/list"}' | python main.py serve
```

## 加一个技能

**方式一：放进内置包**，重启即生效。

```python
# src/agent_skills/skills/weather_skill.py
from ..registry import Skill


def get_weather(city: str, unit: str = "c") -> dict:
    """查询城市天气。"""
    return {"city": city, "temp": 21, "unit": unit}


SKILLS = [Skill(name="get_weather", description="查询城市天气", func=get_weather)]
```

**方式二：独立文件外挂**，不改仓库、不重启进程。见 [`examples/custom_skill.py`](examples/custom_skill.py)：

```bash
python main.py list -s examples/custom_skill.py
python main.py run sha256 --args text=hello -s examples/custom_skill.py
```

技能文件唯一的要求是暴露一个模块级 `SKILLS` 列表。这就是「可插拔」的全部约定——没有基类、没有注册中心、没有生命周期钩子。

## 目录结构

```
llm/
├── main.py                      # 零安装入口（把 src 塞进 sys.path）
├── src/agent_skills/
│   ├── registry.py              # Skill / Registry / 签名到 Schema 的推导
│   ├── loader.py                # 内置包扫描 + 外部技能文件
│   ├── mcp_server.py            # MCP stdio 服务端（JSON-RPC 2.0）
│   ├── agent.py                 # Planner 协议 + RulePlanner + Agent 循环
│   ├── cli.py                   # list / run / ask / serve
│   └── skills/                  # 内置技能：math、file
├── examples/custom_skill.py     # 外部技能示例（sha256、word_count）
├── tests/                       # 29 个 pytest 用例
└── .github/workflows/ci.yml     # 3.9 / 3.11 / 3.13 矩阵 + ruff
```

## 设计取舍

**1. 参数表从签名推导，而不是写 YAML / JSON**

多一份元数据就多一处需要同步的地方，也多一类「文档说三个参数、代码只认两个」的 bug。函数签名本来就是唯一真相，那就让它当唯一真相。

**2. `Registry.call()` 永远不抛异常**

Agent 和 MCP 都需要「失败也是一条正常结果」。一旦让 `FileNotFoundError` 冒出去，宿主程序就得在每个调用点包 try/except；收敛成 `{"ok": false}`，调用方只需看一个字段。

**3. Planner 做成可替换接口，默认实现不依赖网络**

`RulePlanner` 用关键词 + 正则，看起来简陋，但它保证**克隆完立刻能跑通全链路**。要接大模型，实现同样的 `plan(question, registry) -> Plan | None` 就行，Agent 一行都不用改。

**4. MCP 只做 tools 子集**

`resources`（读资源）、`prompts`（模板）、`sampling`（反向调模型）加进来会让代码翻倍，而对「工具怎么被发现、怎么被调用」这个核心问题毫无增量。

**5. 返回 `dict` 而不是自定义类**

工具作者可以返回任何东西，序列化交给 `json.dumps(default=str)` 兜底。约束少了，写技能的心智负担就低了。

## 和生态里其他方案的关系

| | 本项目 | 官方 MCP Python SDK | LangChain Tools |
| --- | --- | --- | --- |
| 依赖 | 0 | mcp + pydantic + anyio | 几十个 |
| 代码量 | 634 行 | 数千行 | 数十万行 |
| 协议覆盖 | tools 子集 | 全协议 | 不涉及协议 |
| 上手成本 | 读一遍 | 读文档 | 读文档 + 学抽象 |
| 适合场景 | 理解原理、教学、极小嵌入 | 生产环境、完整客户端 | 复杂编排、多模型 |

它不是要取代谁。真上生产，用官方 SDK；想把原理吃透，读这个。

## 局限（提前说清楚）

- `RulePlanner` 只会关键词匹配，不理解语义，问法一变就抓瞎
- 没有并发、超时、重试，工具卡住就整轮卡住
- 没有鉴权，`count_files` 能扫任意目录——**不要对公网暴露这个服务**
- `tools/call` 的结果只做文本化 JSON，没实现 MCP 的结构化 content 类型
- 没有流式输出，长任务会静默等待

## 路线图

- [ ] 接 OpenAI 兼容接口的 function-calling planner，带重试与自我纠错
- [ ] 工具级超时 + 并发执行（`asyncio`）
- [ ] 补齐 MCP 的 `resources` 与 `prompts`
- [ ] 技能声明版本号与权限（读写文件这类高危能力应显式授权）
- [ ] 把「工具调用轨迹」落成可回放的日志，方便调试 Agent 决策

## 开发

```bash
pip install -e ".[dev]"
pytest -q          # 29 个用例
ruff check .       # 风格检查
```

测试覆盖了 Schema 推导、参数校验、异常归一化、外部技能加载、MCP 四个方法、错误码、CLI 三个子命令。CI 在 3.9 / 3.11 / 3.13 三个版本上跑同一套。

## License

[MIT](LICENSE) © ssdcpu
