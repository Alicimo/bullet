from datetime import date
from pathlib import Path
from typing import Any

from .config import MAX_PERIOD_DAYS
from .journal import add_task, force_rollover, format_current, period_days, rollover, task_at
from .storage import default_data_file, load_journal, save_journal


class BulletApp:
    """Core bullet journal application service."""

    def __init__(self, data_file: str | Path | None = None, today: date | None = None) -> None:
        self.data_file = Path(data_file).expanduser() if data_file else default_data_file()
        self.today = today or date.today()

    def add(self, *text: str) -> str:
        task_text = " ".join(text).strip()
        if not task_text:
            raise ValueError("Task text cannot be empty.")
        journal = self._load()
        add_task(journal, task_text)
        self._save(journal)
        return format_current(journal)

    def list(self) -> str:
        return format_current(self._load())

    def done(self, number: int) -> str:
        journal = self._load()
        task_at(journal, number)["done"] = True
        self._save(journal)
        return format_current(journal)

    def undone(self, number: int) -> str:
        journal = self._load()
        task_at(journal, number)["done"] = False
        self._save(journal)
        return format_current(journal)

    def rollover(self) -> str:
        journal = self._load()
        force_rollover(journal, self.today)
        self._save(journal)
        return format_current(journal)

    def config(self, period_days: int | None = None) -> str:
        journal = self._load()
        if period_days is not None:
            if type(period_days) is not int or period_days < 1 or period_days > MAX_PERIOD_DAYS:
                raise ValueError(f"--period-days must be between 1 and {MAX_PERIOD_DAYS}.")
            journal["config"]["period_days"] = period_days
            self._save(journal)
        return f"period_days = {period_days_value(journal)}"

    def _load(self) -> dict[str, Any]:
        journal = load_journal(self.data_file, self.today)
        changed = rollover(journal, self.today)
        if changed:
            self._save(journal)
        return journal

    def _save(self, journal: dict[str, Any]) -> None:
        save_journal(self.data_file, journal)


def period_days_value(journal: dict[str, Any]) -> int:
    return period_days(journal)
