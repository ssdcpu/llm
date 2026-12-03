"""文件类工具：演示「工具能碰到真实环境」这件事。"""

from __future__ import annotations

from pathlib import Path

from ..registry import Skill

_SKIP_DIRS = {".git", "__pycache__", ".venv", "venv", "node_modules", ".mypy_cache"}


def count_files(path: str = ".", suffix: str = "") -> dict:
    """统计目录下的文件数量，可按后缀过滤。"""
    root = Path(path).expanduser()
    if not root.exists():
        raise FileNotFoundError(f"路径不存在: {root}")
    if not root.is_dir():
        raise NotADirectoryError(f"不是目录: {root}")

    total = 0
    by_suffix: dict[str, int] = {}
    for item in root.rglob("*"):
        if not item.is_file():
            continue
        if any(part in _SKIP_DIRS for part in item.parts):
            continue
        if suffix and item.suffix != suffix:
            continue
        total += 1
        key = item.suffix or "<无后缀>"
        by_suffix[key] = by_suffix.get(key, 0) + 1

    top = sorted(by_suffix.items(), key=lambda kv: kv[1], reverse=True)[:5]
    return {"root": str(root), "total": total, "by_suffix": dict(top)}


def read_text(path: str, max_chars: int = 500) -> dict:
    """读取文本文件的一段内容（默认前 500 字符）。"""
    target = Path(path).expanduser()
    if not target.is_file():
        raise FileNotFoundError(f"文件不存在: {target}")
    text = target.read_text(encoding="utf-8", errors="replace")
    return {
        "path": str(target),
        "chars": len(text),
        "truncated": len(text) > max_chars,
        "preview": text[:max_chars],
    }


SKILLS = [
    Skill(name="count_files", description="统计目录下的文件数量，可按后缀过滤", func=count_files),
    Skill(name="read_text", description="读取文本文件的一段内容", func=read_text),
]
