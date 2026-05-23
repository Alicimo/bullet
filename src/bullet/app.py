from datetime import date
from pathlib import Path
from typing import Any

from .config import CONFIG_VERSION
from .journal import (
    add_task,
    ensure_current_period,
    period_for_start,
    task_at,
    week_start,
)
from .presentation import format_current
from .storage import JournalStore


class BulletApp:
    """Core bullet journal application service."""

    def __init__(self, data_dir: str | Path | None = None, today: date | None = None) -> None:
        self.store = JournalStore(data_dir)
        self.today = today or date.today()

    def add(self, *text: str) -> str:
        raw_text = " ".join(text)
        if "\n" in raw_text or "\r" in raw_text:
            raise ValueError("Task text cannot contain newlines.")
        task_text = raw_text.strip()
        if not task_text:
            raise ValueError("Task text cannot be empty.")
        with self.store.lock():
            journal = self._load()
            add_task(journal, self.today, task_text)
            self._save(journal)
            return format_current(journal, self.today)

    def list(self) -> str:
        with self.store.lock():
            return format_current(self._load(), self.today)

    def done(self, number: int) -> str:
        with self.store.lock():
            journal = self._load()
            task_at(journal, self.today, number)["done"] = True
            self._save(journal)
            return format_current(journal, self.today)

    def undone(self, number: int) -> str:
        with self.store.lock():
            journal = self._load()
            task_at(journal, self.today, number)["done"] = False
            self._save(journal)
            return format_current(journal, self.today)

    def config(self) -> str:
        with self.store.lock():
            self.store.ensure_config()
            return f"version = {CONFIG_VERSION}"

    def _load(self) -> dict[str, Any]:
        current_start = week_start(self.today)
        journal = self.store.load_month(current_start)
        if period_for_start(journal, current_start) is None:
            journal = self.store.load()
        changed = ensure_current_period(journal, self.today)
        if changed:
            self._save(journal)
        return journal

    def _save(self, journal: dict[str, Any]) -> None:
        self.store.save(journal)
