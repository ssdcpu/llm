"""数学类工具：演示最基础的 Skill 形态。"""

from __future__ import annotations

from ..registry import Skill


def add(a: float, b: float) -> dict:
    """两数相加。"""
    return {"expression": f"{a} + {b}", "value": a + b}


def average(numbers: list) -> dict:
    """求一组数字的平均值。"""
    values = [float(x) for x in numbers]
    if not values:
        raise ValueError("numbers 不能为空")
    return {"count": len(values), "value": round(sum(values) / len(values), 6)}


SKILLS = [
    Skill(name="add", description="两数相加", func=add),
    Skill(name="average", description="求一组数字的平均值", func=average),
]
