"""Tests for how the usability benchmark judges and reports its runs."""

import json
from pathlib import Path

import pytest

from tools.ux_bench.run import Result, model_command, read_report, task_prompt, write_report
from tools.ux_bench.tasks import ANY, TASKS, Task, find_problems

TASK = Task(
    goal="Forecast the load.",
    settings={
        "forecast_type": ANY,
        "outputs": ["sensor.a - sensor.b"],
        "lowest": 0,
        "highest": ("auto", "none"),
        "inputs": [(["sensor.c"], ["sensor.c", "weather.home.temperature"])],
    },
)
MET: dict[str, object] = {
    "forecast_type": "regression",
    "inputs": [["sensor.c"]],
    "outputs": ["sensor.a-sensor.b"],
    "advanced": {"lowest": 0.0, "highest": "none"},
}


def test_the_right_settings_meet_the_goal() -> None:
    """What the goal doesn't mention can be anything."""
    assert find_problems(TASK, [MET]) == []


@pytest.mark.parametrize(
    ("forecasts", "problem"),
    [
        ([], "there are 0"),
        ([MET, MET], "there are 2"),
        ([{**MET, "outputs": ["sensor.b - sensor.a"]}], "outputs should be"),
        ([{**MET, "advanced": {"lowest": "auto", "highest": "auto"}}], "lowest should be 0, but is 'auto'"),
        ([{**MET, "advanced": {"lowest": 0, "highest": 3}}], "highest should be"),
        ([{**MET, "forecast_type": "other"}], "forecast_type should be"),
        ([{**MET, "inputs": [["sensor.c", "sensor.d"]]}], "inputs should be"),
    ],
)
def test_other_settings_dont(forecasts: list[dict[str, object]], problem: str) -> None:
    """Each thing that is wrong is named."""
    (found,) = find_problems(TASK, forecasts)
    assert problem in found


def test_a_replaced_forecast() -> None:
    """Its sensor is gone, so having the right settings isn't enough."""
    (found,) = find_problems(TASK, [MET], replaced=True)
    assert "was replaced" in found


@pytest.mark.parametrize("task", TASKS.values(), ids=TASKS)
def test_nothing_is_done_yet(task: Task) -> None:
    """No goal is met by the forecast that is there from the start."""
    assert find_problems(task, [] if task.existing is None else [task.existing])


def test_the_model_only_reaches_the_browser() -> None:
    """It is told the goal, and nothing about how it is judged."""
    command = model_command(TASK, Path("/run"), "haiku", 0.5)
    assert command[command.index("--allowedTools") + 1 :][:2] == ["Bash(./browse *)", "Read(//run/**)"]
    assert command[command.index("--permission-mode") + 1] == "dontAsk"
    assert "sensor." not in task_prompt(TASK)


def test_report() -> None:
    """A run counts as met when nothing is wrong."""
    events = [{"type": "assistant"}, {"type": "result", "result": "It was easy.", "total_cost_usd": 0.12}]
    said = read_report(map(json.dumps, events))
    runs: list[Result] = [
        {
            "task": "solar",
            "problems": [],
            "dollars": 0.0,
            "seconds": 30.0,
            "actions": 9,
            "refused": 1,
            "errors_shown": 0,
            **said,
        },
        {"task": "price", "problems": ["highest should be 1"], "dollars": 0.0, "seconds": 600.0, "report": ""},
    ]
    report = write_report(runs, "haiku")
    assert "1 of 2 runs met their goal, with haiku" in report
    assert "| solar | yes | 9 | 1 | 0 | 30.0 | 0.12 |" in report
    assert "It was easy." in report
    assert "- **highest should be 1**" in report


@pytest.mark.parametrize(
    ("events", "expected"),
    [
        ([], {"report": "The model stopped without a word."}),
        (
            [{"type": "result", "result": "Not logged in", "is_error": True}],
            {"report": "Not logged in", "dollars": 0.0, "problems": ["The model stopped with an error"]},
        ),
    ],
)
def test_a_model_that_fails(events: list[dict[str, object]], expected: dict[str, object]) -> None:
    """A model that couldn't try isn't mistaken for one that didn't manage."""
    assert read_report(map(json.dumps, events)) == expected
