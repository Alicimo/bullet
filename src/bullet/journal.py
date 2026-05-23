from datetime import date, timedelta
from typing import Any


def empty_journal() -> dict[str, Any]:
    return {"periods": []}


def week_start(day: date) -> date:
    return day - timedelta(days=day.weekday())


def iso_week_label(start: date) -> str:
    iso_year, iso_week, _ = start.isocalendar()
    return f"{iso_year}-W{iso_week:02d}"


def new_period(start: date, tasks: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    if start.weekday() != 0:
        raise ValueError("Period start must be a Monday.")

    days: list[dict[str, Any]] = []
    for offset in range(7):
        days.append({"date": start + timedelta(days=offset), "tasks": []})

    if tasks:
        days[0]["tasks"].extend(tasks)

    return {"start": start, "days": days}


def ensure_current_period(journal: dict[str, Any], today: date) -> bool:
    current_start = week_start(today)
    if period_for_start(journal, current_start) is not None:
        return False

    previous = latest_period_before(journal, current_start)
    carried = incomplete_tasks(previous) if previous is not None else []
    journal["periods"].append(new_period(current_start, carried))
    journal["periods"].sort(key=lambda period: period["start"])
    return True


def current_period(journal: dict[str, Any], today: date) -> dict[str, Any]:
    period = period_for_start(journal, week_start(today))
    if period is None:
        raise ValueError("Current period is missing.")
    return period


def period_for_start(journal: dict[str, Any], start: date) -> dict[str, Any] | None:
    for period in journal["periods"]:
        if period["start"] == start:
            return period
    return None


def latest_period_before(journal: dict[str, Any], start: date) -> dict[str, Any] | None:
    previous = [period for period in journal["periods"] if period["start"] < start]
    if not previous:
        return None
    return max(previous, key=lambda period: period["start"])


def incomplete_tasks(period: dict[str, Any]) -> list[dict[str, Any]]:
    tasks = []
    for day in period["days"]:
        for task in day["tasks"]:
            if not task["done"]:
                tasks.append({"text": task["text"], "done": False})
    return tasks


def add_task(journal: dict[str, Any], today: date, text: str) -> None:
    period = current_period(journal, today)
    day = day_for_date(period, today)
    day["tasks"].append({"text": text, "done": False})


def day_for_date(period: dict[str, Any], target: date) -> dict[str, Any]:
    for day in period["days"]:
        if day["date"] == target:
            return day
    raise ValueError(f"Date {target.isoformat()} is not in the current period.")


def task_at(journal: dict[str, Any], today: date, number: int) -> dict[str, Any]:
    if type(number) is not int:
        raise ValueError("Task number must be an integer.")

    tasks = list(period_tasks(current_period(journal, today)))
    if number < 1 or number > len(tasks):
        raise ValueError(f"No task #{number}")
    return tasks[number - 1]


def period_tasks(period: dict[str, Any]) -> list[dict[str, Any]]:
    tasks = []
    for day in period["days"]:
        tasks.extend(day["tasks"])
    return tasks
