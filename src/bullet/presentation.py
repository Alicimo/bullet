import calendar
from datetime import date
from typing import Any

from .journal import current_period, iso_week_label

WEEKDAY_NAMES = [calendar.day_name[index] for index in range(7)]


def format_current(journal: dict[str, Any], today: date) -> str:
    period = current_period(journal, today)
    lines = [f"Week {iso_week_label(period['start'])}: {period['start'].isoformat()}"]
    task_number = 1

    for day in period["days"]:
        if not day["tasks"]:
            continue
        lines.append(format_day(day["date"]))
        for task in day["tasks"]:
            mark = "x" if task["done"] else " "
            lines.append(f"{task_number}. [{mark}] {task['text']}")
            task_number += 1

    if task_number == 1:
        lines.append("No tasks yet.")

    return "\n".join(lines)


def format_day(day: date) -> str:
    return f"### {WEEKDAY_NAMES[day.weekday()]} {day.isoformat()}"
