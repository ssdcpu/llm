from __future__ import annotations

from agent_skills.agent import Agent, RulePlanner
from agent_skills.cli import main
from agent_skills.loader import build_registry


def _agent() -> Agent:
    return Agent(build_registry())


def test_plan_average():
    plan = RulePlanner().plan("这几个数的平均是多少 1 2 3 4", build_registry())
    assert plan.tool == "average"
    assert plan.arguments["numbers"] == [1.0, 2.0, 3.0, 4.0]


def test_plan_add():
    plan = RulePlanner().plan("帮我算 12 相加 30", build_registry())
    assert plan.tool == "add"
    assert plan.arguments == {"a": 12.0, "b": 30.0}


def test_answer_count_files(tmp_path):
    (tmp_path / "a.py").write_text("x", encoding="utf-8")
    result = _agent().answer(f"这个目录下有多少文件 {tmp_path}")
    assert result.payload["ok"] is True
    assert "1 个文件" in result.answer


def test_unknown_question_falls_back():
    result = _agent().answer("今天天气如何")
    assert result.plan is None
    assert result.payload["ok"] is False


def test_cli_list(capsys):
    assert main(["list"]) == 0
    out = capsys.readouterr().out
    assert "count_files" in out


def test_cli_run(capsys):
    assert main(["run", "add", "--args", "a=1,b=2"]) == 0
    assert '"value": 3' in capsys.readouterr().out


def test_cli_ask(capsys):
    assert main(["ask", "2 相加 3"]) == 0
    assert "2.0 + 3.0 = 5.0" in capsys.readouterr().out
