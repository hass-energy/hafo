"""Have a model try every task, and report how that went.

Each run is a session (see ``session``) and a ``claude -p`` that can only run
``./browse`` and look at the screenshots that it takes. This uses the account
that ``claude`` is logged in to.

Usage::

    uv run python -m tools.ux_bench.run
    uv run python -m tools.ux_bench.run --task solar --repeats 3 --model sonnet
"""

import argparse
from collections.abc import Iterable
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
import time
from typing import NotRequired, TypedDict

from tools.demo_home import NOW
from tools.live_hass import PROJECT_ROOT

from .tasks import TASKS, Task

START_SECONDS = 60
END_SECONDS = 60

INSTRUCTIONS = """\
You are at home, setting something up in the web interface of Home Assistant.
You know your own home, but you have never used HAFO before. You have no documentation of it.

You can only see and control the browser with the ./browse command, which you run with the Bash tool:

  ./browse look              Show the page or the open dialog. Its elements have refs, like [ref=f2e15].
  ./browse click REF         Click on an element. If it has no ref, give the text that it shows instead.
  ./browse type REF TEXT     Replace the text in a box.
  ./browse press KEY         Press a key, such as Enter, Escape, ArrowDown or Tab.
  ./browse reload            Reload the page.
  ./browse screenshot        Take a screenshot, and print the path of it. Read that file to see it.
  ./browse done SUMMARY      Say that you have reached the goal.
  ./browse giveup REASON     Say that you can't reach it.

Every command shows the page as it is afterwards. Refs change, so take them from what was shown last.
Run one ./browse command at a time, with nothing else on the line. Everything else is refused.

Do what a careful person would. Read the labels and the texts below them, and choose what you think is right.
Check that it worked before you say that you are done.

End with a short list of every point where you hesitated, weren't sure or got something wrong, and say why.
"""


def task_prompt(task: Task) -> str:
    """Return what the model is told to do."""
    return (
        f"{task.goal}\n\n"
        "Use HAFO Forecast for this, which is installed in your Home Assistant. It adds forecasts as helpers."
        " You are logged in, and looking at the page with your helpers."
        # The model knows the real date, and would take the demo home's forecasts for old ones
        f" It is {NOW:%A, %B %-d, %Y}, whatever date you were told before."
    )


def model_command(task: Task, directory: Path, model: str, dollars: float) -> list[str]:
    """Return the command that runs the model, with nothing in reach but the browser."""
    return [
        *("claude", "-p", task_prompt(task)),
        *("--model", model),
        *("--system-prompt", INSTRUCTIONS),
        *("--tools", "Bash,Read"),
        *("--allowedTools", "Bash(./browse *)", f"Read(/{directory}/**)"),
        *("--permission-mode", "dontAsk"),
        *("--setting-sources", ""),
        "--strict-mcp-config",
        "--no-session-persistence",
        *("--output-format", "stream-json", "--verbose"),
        *("--max-budget-usd", str(dollars)),
    ]


def model_environment() -> dict[str, str]:
    """Return the environment without what ties the model to a session of Claude that started this."""
    return {
        name: value
        for name, value in os.environ.items()
        if name == "CLAUDE_CONFIG_DIR" or not name.startswith(("CLAUDE", "AI_AGENT"))
    }


class Report(TypedDict):
    """What the model said at the end, what it cost, and what went wrong if it stopped with an error."""

    report: str
    dollars: NotRequired[float]
    problems: NotRequired[list[str]]


class Result(TypedDict):
    """How a run went."""

    task: str
    problems: list[str]
    report: str
    seconds: float
    dollars: float
    actions: NotRequired[int]
    refused: NotRequired[int]
    errors_shown: NotRequired[int]


def run_task(name: str, directory: Path, *, model: str, dollars: float, seconds: float) -> Result:
    """Have the model try a task once, and return how that went."""
    folder = directory / "model"
    folder.mkdir(parents=True)
    result: Result = {"task": name, "problems": [], "report": "", "seconds": 0.0, "dollars": 0.0}
    with (directory / "session.log").open("wb") as log:
        session = subprocess.Popen(  # noqa: S603 (the name is one of the tasks)
            [sys.executable, "-W", "ignore", "-m", "tools.ux_bench.session", name, str(directory)],
            cwd=PROJECT_ROOT,
            stdin=subprocess.PIPE,
            stdout=log,
            stderr=log,
        )
    try:
        port = _wait_for(directory / "port", session)
        browse = folder / "browse"
        command = shlex.join([sys.executable, str(Path(__file__).with_name("browse.py"))])
        browse.write_text(f'#!/bin/sh\nUX_BENCH_PORT={port} exec {command} "$@"\n', encoding="utf-8")
        browse.chmod(0o755)
        began = time.monotonic()
        with (directory / "model.jsonl").open("wb") as output, (directory / "model.log").open("wb") as errors:
            subprocess.run(  # noqa: S603 (the texts are in this file and in tasks)
                model_command(TASKS[name], folder, model, dollars),
                cwd=folder,
                env=model_environment(),
                stdin=subprocess.DEVNULL,
                stdout=output,
                stderr=errors,
                timeout=seconds,
                check=False,
            )
        result["seconds"] = round(time.monotonic() - began, 1)
        session.communicate(timeout=END_SECONDS)
        result |= json.loads((directory / "result.json").read_text(encoding="utf-8"))
        lines = (directory / "model.jsonl").read_text(encoding="utf-8").splitlines()
        result = {**result, **read_report(lines)}
    except (OSError, subprocess.TimeoutExpired, TimeoutError) as error:
        result["problems"] = [f"It didn't finish: {error}. See {directory}"]
    finally:
        session.kill()
        session.wait()
    return result


def _wait_for(file: Path, session: subprocess.Popen[bytes]) -> str:
    """Return what the session writes to a file when it is ready."""
    end = time.monotonic() + START_SECONDS
    while time.monotonic() < end and session.poll() is None:
        if file.exists():
            return file.read_text(encoding="utf-8")
        time.sleep(0.2)
    msg = "the session didn't start"
    raise TimeoutError(msg)


def read_report(lines: Iterable[str]) -> Report:
    """Return what the model said at the end, and what it cost."""
    for line in lines:
        event = json.loads(line)
        if event.get("type") == "result":
            report: Report = {"report": event.get("result", ""), "dollars": event.get("total_cost_usd", 0.0)}
            if event.get("is_error"):
                report["problems"] = ["The model stopped with an error"]
            return report
    return {"report": "The model stopped without a word."}


def write_report(results: list[Result], model: str) -> str:
    """Return the results as Markdown, with the model's own words about each run."""
    met = sum(not result["problems"] for result in results)
    lines = [
        f"# {met} of {len(results)} runs met their goal, with {model}",
        "",
        "| Task | Met | Actions | Refused | Errors shown | Seconds | Dollars |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for result in results:
        numbers = [result.get(name, "") for name in ("actions", "refused", "errors_shown", "seconds")]
        cells = [result["task"], "no" if result["problems"] else "yes", *numbers, f"{result['dollars']:.2f}"]
        lines.append(f"| {' | '.join(map(str, cells))} |")
    for result in results:
        lines += ["", f"## {result['task']}", "", f"> {TASKS[result['task']].goal}", ""]
        lines += [f"- **{problem}**" for problem in result["problems"]]
        lines += ["", result["report"]]
    return "\n".join(lines) + "\n"


def main() -> None:
    """Run the benchmark."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--task", action="append", choices=TASKS, help="a task to run, instead of all of them")
    parser.add_argument("--repeats", type=int, default=1, help="how often to run each task")
    parser.add_argument("--parallel", type=int, default=3, help="how many to run at the same time")
    parser.add_argument("--model", default="haiku")
    parser.add_argument("--dollars", type=float, default=0.5, help="the most that one run may cost")
    parser.add_argument("--seconds", type=float, default=600, help="the longest that one run may take")
    options = parser.parse_args()

    directory = PROJECT_ROOT / ".ux-bench" / f"{datetime.now().astimezone():%Y-%m-%dT%H-%M-%S}"
    names = [name for name in options.task or TASKS for _ in range(options.repeats)]
    with ThreadPoolExecutor(options.parallel) as pool:
        runs = [
            pool.submit(
                run_task,
                name,
                directory / f"{number:02d}-{name}",
                model=options.model,
                dollars=options.dollars,
                seconds=options.seconds,
            )
            for number, name in enumerate(names, start=1)
        ]
        results = [run.result() for run in runs]
    report = write_report(results, options.model)
    (directory / "report.md").write_text(report, encoding="utf-8")
    print(report)
    print(f"Everything is in {directory}")


if __name__ == "__main__":
    main()
