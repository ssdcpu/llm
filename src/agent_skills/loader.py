"""技能加载器：内置包扫描 + 外部单文件技能。"""

from __future__ import annotations

import importlib
import importlib.util
import pkgutil
from pathlib import Path
from typing import Iterable

from .registry import Registry, Skill

BUILTIN_PACKAGE = "agent_skills.skills"


def _iter_builtin_modules(package_name: str = BUILTIN_PACKAGE) -> Iterable[str]:
    package = importlib.import_module(package_name)
    for info in pkgutil.iter_modules(package.__path__):
        if info.name.startswith("_"):
            continue
        yield f"{package_name}.{info.name}"


def load_package_skills(package_name: str = BUILTIN_PACKAGE) -> list[Skill]:
    """扫描包内所有模块，收集模块级 ``SKILLS`` 列表。"""
    skills: list[Skill] = []
    for module_name in _iter_builtin_modules(package_name):
        module = importlib.import_module(module_name)
        skills.extend(getattr(module, "SKILLS", []))
    return skills


def load_skill_file(path: str | Path) -> list[Skill]:
    """加载一个独立 .py 文件里的技能——用户丢文件进来就能扩展能力。"""
    file_path = Path(path).expanduser().resolve()
    if not file_path.is_file():
        raise FileNotFoundError(f"技能文件不存在: {file_path}")

    spec = importlib.util.spec_from_file_location(f"agent_skills_user_{file_path.stem}", file_path)
    if spec is None or spec.loader is None:
        raise ImportError(f"无法加载技能文件: {file_path}")

    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    skills = getattr(module, "SKILLS", None)
    if skills is None:
        raise AttributeError(f"{file_path.name} 里没有定义 SKILLS 列表")
    return list(skills)


def build_registry(extra_files: Iterable[str | Path] = ()) -> Registry:
    """组装一个可用注册表：内置技能 + 任意数量的外部技能文件。"""
    registry = Registry()
    found = load_package_skills()
    for extra in extra_files:
        found.extend(load_skill_file(extra))
    for skill in found:
        registry.add(skill)
    return registry
