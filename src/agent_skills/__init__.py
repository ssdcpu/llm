"""agent-skills-lite：一个刻意写小的 Agent Skills + MCP 实现。

对外只暴露四件事：Registry / Skill / Agent / MCPServer。
"""

from .agent import Agent, Plan, Planner, RulePlanner
from .loader import build_registry, load_package_skills, load_skill_file
from .mcp_server import MCPServer
from .registry import Registry, Skill, ToolError

__version__ = "0.1.0"
__all__ = [
    "Agent",
    "MCPServer",
    "Plan",
    "Planner",
    "Registry",
    "RulePlanner",
    "Skill",
    "ToolError",
    "build_registry",
    "load_package_skills",
    "load_skill_file",
]
