from datetime import date, timedelta
from typing import Any

from .config import DEFAULT_PERIOD_DAYS, MAX_PERIOD_DAYS


def empty_journal(today: date) -> dict[str, Any]:
    return {
        "config": {"period_days": DEFAULT_PERIOD_DAYS},
        "current_period": {"started_on": today.isoformat(), "tasks": []},
        "archive": [],
    }


def validate_journal(data: Any, today: date) -> dict[str, Any]:
    if not isinstance(data, dict):
        raise ValueError("Journal must be a JSON object.")

    data.setdefault("config", {})
    if not isinstance(data["config"], dict):
        raise ValueError("Journal config must be an object.")
    data["config"].setdefault("period_days", DEFAULT_PERIOD_DAYS)

    data.setdefault("current_period", {"started_on": today.isoformat(), "tasks": []})
    validate_period(data["current_period"], "current_period")

    data.setdefault("archive", [])
    if not isinstance(data["archive"], list):
        raise ValueError("Journal archive must be a list.")
    for index, period in enumerate(data["archive"], start=1):
        validate_period(period, f"archive[{index}]")

    return data


def validate_period(period: Any, name: str) -> None:
    if not isinstance(period, dict):
        raise ValueError(f"Journal {name} must be an object.")
    if not isinstance(period.get("started_on"), str):
        raise ValueError(f"Journal {name}.started_on must be a date string.")
    try:
        date.fromisoformat(period["started_on"])
    except ValueError as error:
        raise ValueError(f"Journal {name}.started_on is not a valid date.") from error
    if not isinstance(period.get("tasks"), list):
        raise ValueError(f"Journal {name}.tasks must be a list.")
    for index, task in enumerate(period["tasks"], start=1):
        if not isinstance(task, dict) or not isinstance(task.get("text"), str):
            raise ValueError(f"Journal {name}.tasks[{index}] is invalid.")
        if "done" in task and not isinstance(task["done"], bool):
            raise ValueError(f"Journal {name}.tasks[{index}].done must be a boolean.")


def period_days(journal: dict[str, Any]) -> int:
    value = journal["config"].get("period_days", DEFAULT_PERIOD_DAYS)
    if type(value) is not int:
        raise ValueError("Journal config.period_days must be an integer.")
    if value < 1 or value > MAX_PERIOD_DAYS:
        raise ValueError(f"Journal config.period_days must be between 1 and {MAX_PERIOD_DAYS}.")
    return value


def rollover(journal: dict[str, Any], today: date) -> bool:
    current = journal["current_period"]
    try:
        started_on = date.fromisoformat(current["started_on"])
        ends_on = started_on + timedelta(days=period_days(journal))
    except OverflowError as error:
        raise ValueError("Current period end date is out of range.") from error
    if today < ends_on:
        return False

    move_to_next_period(journal, today)
    return True


def force_rollover(journal: dict[str, Any], today: date) -> None:
    move_to_next_period(journal, today)


def move_to_next_period(journal: dict[str, Any], today: date) -> None:
    current = journal["current_period"]
    incomplete = [task for task in current["tasks"] if not task.get("done", False)]
    journal["archive"].append(current)
    journal["current_period"] = {
        "started_on": today.isoformat(),
        "tasks": [{"text": task["text"], "done": False} for task in incomplete],
    }


def add_task(journal: dict[str, Any], text: str) -> None:
    journal["current_period"]["tasks"].append({"text": text, "done": False})


def task_at(journal: dict[str, Any], number: int) -> dict[str, Any]:
    if type(number) is not int:
        raise ValueError("Task number must be an integer.")
    tasks = journal["current_period"]["tasks"]
    if number < 1 or number > len(tasks):
        raise ValueError(f"No task #{number}")
    return tasks[number - 1]


def format_current(journal: dict[str, Any]) -> str:
    current = journal["current_period"]
    lines = [f"Period started {current['started_on']}"]
    tasks = current["tasks"]
    if not tasks:
        lines.append("No tasks yet.")
        return "\n".join(lines)

    for index, task in enumerate(tasks, start=1):
        mark = "x" if task.get("done", False) else " "
        lines.append(f"{index}. [{mark}] {task['text']}")
    return "\n".join(lines)
