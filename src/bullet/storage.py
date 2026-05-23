import calendar
import json
import os
import re
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date, timedelta
from pathlib import Path
from typing import Any

from .config import APP_NAME, CONFIG_FILE_NAME, CONFIG_VERSION
from .journal import empty_journal, iso_week_label, new_period

WEEK_HEADING_RE = re.compile(r"^## Week (\d{4}-W\d{2}): (\d{4}-\d{2}-\d{2})$")
DAY_HEADING_RE = re.compile(r"^### ([A-Za-z]+) (\d{4}-\d{2}-\d{2})$")
TASK_RE = re.compile(r"^- \[([ x])\] (.+)$")
WEEKDAY_NAMES = [calendar.day_name[index] for index in range(7)]


def month_heading(year: int, month: int) -> str:
    return f"# {calendar.month_name[month]} {year}"


def week_heading(start: date) -> str:
    return f"## Week {iso_week_label(start)}: {start.isoformat()}"


def day_heading(day: date) -> str:
    return f"### {WEEKDAY_NAMES[day.weekday()]} {day.isoformat()}"


def default_data_dir() -> Path:
    override = os.environ.get("BULLET_DATA_DIR")
    if override:
        return Path(override).expanduser()

    data_home = os.environ.get("XDG_DATA_HOME")
    if data_home:
        return Path(data_home).expanduser() / APP_NAME

    return Path.home() / ".local" / "share" / APP_NAME


class JournalStore:
    def __init__(self, data_dir: str | Path | None = None) -> None:
        self.data_dir = Path(data_dir).expanduser() if data_dir else default_data_dir()

    def load(self) -> dict[str, Any]:
        self.ensure_config()
        journal = empty_journal()

        if not self.data_dir.exists():
            return journal

        for year_dir in sorted(self.data_dir.iterdir()):
            if not year_dir.is_dir() or not year_dir.name.isdigit():
                continue
            for month_file in sorted(year_dir.glob("*.md")):
                journal["periods"].extend(parse_month_file(month_file))

        journal["periods"].sort(key=lambda period: period["start"])
        validate_unique_periods(journal)
        return journal

    def load_month(self, period_start: date) -> dict[str, Any]:
        self.ensure_config()
        journal = empty_journal()
        month_file = self.path_for_period(period_start)
        if month_file.exists():
            journal["periods"].extend(parse_month_file(month_file))
        validate_unique_periods(journal)
        return journal

    def save(self, journal: dict[str, Any]) -> None:
        self.ensure_config()
        grouped: dict[tuple[int, int], list[dict[str, Any]]] = {}
        for period in journal["periods"]:
            start = period["start"]
            grouped.setdefault((start.year, start.month), []).append(period)

        for (year, month), periods in grouped.items():
            month_file = self.data_dir / str(year) / f"{month:02d}.md"
            month_file.parent.mkdir(parents=True, exist_ok=True)
            write_text_atomic(month_file, render_month(year, month, periods))

    def path_for_period(self, period_start: date) -> Path:
        return self.data_dir / str(period_start.year) / f"{period_start.month:02d}.md"

    def ensure_config(self) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        config_file = self.data_dir / CONFIG_FILE_NAME
        if not config_file.exists():
            write_text_atomic(config_file, json.dumps({"version": CONFIG_VERSION}, indent=2) + "\n")
            return

        try:
            config = json.loads(config_file.read_text(encoding="utf-8"))
        except json.JSONDecodeError as error:
            raise ValueError(f"Could not parse config JSON: {config_file}") from error
        if config != {"version": CONFIG_VERSION}:
            raise ValueError(f"Unsupported config file: {config_file}")

    @contextmanager
    def lock(self) -> Iterator[None]:
        import fcntl

        self.data_dir.mkdir(parents=True, exist_ok=True)
        lock_file = self.data_dir / ".bullet.lock"
        with lock_file.open("a", encoding="utf-8") as file:
            fcntl.flock(file.fileno(), fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(file.fileno(), fcntl.LOCK_UN)


def parse_month_file(month_file: Path) -> list[dict[str, Any]]:
    year = parse_year(month_file.parent.name, month_file)
    month = parse_month(month_file.stem, month_file)
    lines = month_file.read_text(encoding="utf-8").splitlines()
    if not lines:
        raise ValueError(f"Monthly file is empty: {month_file}")
    if lines[0] != month_heading(year, month):
        raise ValueError(f"Monthly file has invalid heading: {month_file}")

    periods = []
    index = skip_blank(lines, 1)
    previous_start: date | None = None
    while index < len(lines):
        period, index = parse_period(lines, index, month_file, year, month)
        if previous_start is not None and period["start"] <= previous_start:
            raise ValueError(f"Monthly file periods must be chronological: {month_file}")
        previous_start = period["start"]
        periods.append(period)
        index = skip_blank(lines, index)
    return periods


def parse_period(
    lines: list[str], index: int, month_file: Path, year: int, month: int
) -> tuple[dict[str, Any], int]:
    match = WEEK_HEADING_RE.match(lines[index])
    if not match:
        raise ValueError(f"Expected week heading in {month_file}: line {index + 1}")

    week_label, start_text = match.groups()
    start = parse_date(start_text, month_file, index)
    if start.weekday() != 0:
        raise ValueError(f"Week start must be a Monday in {month_file}: line {index + 1}")
    if start.year != year or start.month != month:
        raise ValueError(
            f"Week must be stored in its start month in {month_file}: line {index + 1}"
        )
    if week_label != iso_week_label(start):
        raise ValueError(f"Week label does not match start date in {month_file}: line {index + 1}")

    period = new_period(start)
    index = skip_blank(lines, index + 1)
    for offset, day in enumerate(period["days"]):
        expected_date = start + timedelta(days=offset)
        index = parse_day(lines, index, month_file, expected_date, day)
        index = skip_blank(lines, index)
    return period, index


def parse_day(
    lines: list[str], index: int, month_file: Path, expected_date: date, day: dict[str, Any]
) -> int:
    if index >= len(lines):
        raise ValueError(
            f"Missing day heading in {month_file}: expected {expected_date.isoformat()}"
        )

    match = DAY_HEADING_RE.match(lines[index])
    if not match:
        raise ValueError(f"Expected day heading in {month_file}: line {index + 1}")
    weekday_name, day_text = match.groups()
    parsed_day = parse_date(day_text, month_file, index)
    if parsed_day != expected_date or weekday_name != WEEKDAY_NAMES[expected_date.weekday()]:
        raise ValueError(f"Day heading does not match week in {month_file}: line {index + 1}")

    index += 1
    while index < len(lines):
        line = lines[index]
        if line.startswith("### ") or line.startswith("## "):
            break
        if not line:
            index += 1
            continue
        task_match = TASK_RE.match(line)
        if not task_match:
            raise ValueError(f"Expected task line in {month_file}: line {index + 1}")
        mark, text = task_match.groups()
        day["tasks"].append({"text": text, "done": mark == "x"})
        index += 1
    return index


def render_month(year: int, month: int, periods: list[dict[str, Any]]) -> str:
    lines = [month_heading(year, month), ""]
    for period in sorted(periods, key=lambda item: item["start"]):
        lines.append(week_heading(period["start"]))
        lines.append("")
        for day in period["days"]:
            lines.append(day_heading(day["date"]))
            lines.append("")
            for task in day["tasks"]:
                mark = "x" if task["done"] else " "
                lines.append(f"- [{mark}] {task['text']}")
            lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def write_text_atomic(path: Path, text: str) -> None:
    temp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            "w",
            encoding="utf-8",
            dir=path.parent,
            prefix=f".{path.name}.",
            suffix=".tmp",
            delete=False,
        ) as file:
            temp_path = Path(file.name)
            file.write(text)
            file.flush()
            os.fsync(file.fileno())
        temp_path.replace(path)
        fsync_directory(path.parent)
    finally:
        if temp_path is not None and temp_path.exists():
            temp_path.unlink()


def fsync_directory(path: Path) -> None:
    descriptor = os.open(path, os.O_RDONLY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def skip_blank(lines: list[str], index: int) -> int:
    while index < len(lines) and lines[index] == "":
        index += 1
    return index


def parse_year(value: str, month_file: Path) -> int:
    if not value.isdigit() or len(value) != 4:
        raise ValueError(f"Invalid year directory for monthly file: {month_file}")
    return int(value)


def parse_month(value: str, month_file: Path) -> int:
    if not value.isdigit() or len(value) != 2:
        raise ValueError(f"Invalid month file name: {month_file}")
    month = int(value)
    if month < 1 or month > 12:
        raise ValueError(f"Invalid month file name: {month_file}")
    return month


def parse_date(value: str, month_file: Path, index: int) -> date:
    try:
        return date.fromisoformat(value)
    except ValueError as error:
        raise ValueError(f"Invalid date in {month_file}: line {index + 1}") from error


def validate_unique_periods(journal: dict[str, Any]) -> None:
    seen: set[date] = set()
    for period in journal["periods"]:
        if period["start"] in seen:
            raise ValueError(f"Duplicate period: {period['start'].isoformat()}")
        seen.add(period["start"])
