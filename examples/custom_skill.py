"""演示：往项目里丢一个文件就多一组能力，不用改任何核心代码。"""

from __future__ import annotations

import hashlib

from agent_skills.registry import Skill


def sha256(text: str) -> dict:
    """计算字符串的 sha256 摘要。"""
    return {"sha256": hashlib.sha256(text.encode("utf-8")).hexdigest()}


def word_count(text: str) -> dict:
    """统计中英混合文本的字数。"""
    stripped = text.strip()
    return {"chars": len(stripped), "words": len(stripped.split())}


SKILLS = [
    Skill(name="sha256", description="计算字符串的 sha256 摘要", func=sha256),
    Skill(name="word_count", description="统计文本字数", func=word_count),
]
