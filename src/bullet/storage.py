import json
import os
import tempfile
from datetime import date
from pathlib import Path
from typing import Any

from .config import APP_NAME
from .journal import empty_journal, validate_journal


def default_data_file() -> Path:
    override = os.environ.get("BULLET_DATA_FILE")
    if override:
        return Path(override).expanduser()

    data_home = os.environ.get("XDG_DATA_HOME")
    if data_home:
        return Path(data_home).expanduser() / APP_NAME / "journal.json"

    return Path.home() / ".local" / "share" / APP_NAME / "journal.json"


def load_journal(data_file: Path, today: date) -> dict[str, Any]:
    if not data_file.exists() or data_file.stat().st_size == 0:
        return empty_journal(today)

    try:
        with data_file.open("r", encoding="utf-8") as file:
            data = json.load(file)
    except json.JSONDecodeError as error:
        raise ValueError(f"Could not parse journal JSON: {data_file}") from error

    return validate_journal(data, today)


def save_journal(data_file: Path, journal: dict[str, Any]) -> None:
    data_file.parent.mkdir(parents=True, exist_ok=True)
    temp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            "w",
            encoding="utf-8",
            dir=data_file.parent,
            prefix=f".{data_file.name}.",
            suffix=".tmp",
            delete=False,
        ) as file:
            temp_path = Path(file.name)
            json.dump(journal, file, indent=2)
            file.write("\n")
            file.flush()
            os.fsync(file.fileno())
        os.replace(temp_path, data_file)
    finally:
        if temp_path is not None and temp_path.exists():
            temp_path.unlink()
