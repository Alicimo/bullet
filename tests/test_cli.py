import json
from datetime import date
from pathlib import Path
from typing import Any

import pytest

from bullet.app import BulletApp
from bullet.cli import main


def app(data_file: Path, today: date = date(2026, 5, 22)) -> BulletApp:
    bullet = BulletApp(data_file=str(data_file))
    bullet.today = today
    return bullet


def write_journal(data_file: Path, data: dict[str, object]) -> None:
    data_file.write_text(json.dumps(data), encoding="utf-8")


def test_add_and_complete_task(tmp_path: Path) -> None:
    data_file = tmp_path / "journal.json"

    output = app(data_file).add("write", "tests")
    assert "1. [ ] write tests" in output

    output = app(data_file).done(1)
    assert "1. [x] write tests" in output


def test_rollover_carries_only_incomplete_tasks(tmp_path: Path) -> None:
    data_file = tmp_path / "journal.json"
    app(data_file, today=date(2026, 5, 1)).add("finished")
    app(data_file, today=date(2026, 5, 1)).add("carry", "me")
    app(data_file, today=date(2026, 5, 1)).done(1)

    output = app(data_file, today=date(2026, 5, 8)).list()

    assert "Period started 2026-05-08" in output
    assert "finished" not in output
    assert "1. [ ] carry me" in output


def test_configures_period_days(tmp_path: Path) -> None:
    data_file = tmp_path / "journal.json"

    output = app(data_file, today=date(2026, 5, 1)).config(period_days=14)
    assert output == "period_days = 14"

    app(data_file, today=date(2026, 5, 1)).add("long", "period")
    output = app(data_file, today=date(2026, 5, 8)).list()

    assert "Period started 2026-05-01" in output
    assert "long period" in output


def test_rejects_invalid_task_number(tmp_path: Path) -> None:
    data_file = tmp_path / "journal.json"

    with pytest.raises(ValueError) as error:
        app(data_file).done(1)

    assert str(error.value) == "No task #1"


def test_rejects_non_integer_task_number(tmp_path: Path) -> None:
    data_file = tmp_path / "journal.json"
    invalid_number: Any = "nope"

    with pytest.raises(ValueError) as error:
        app(data_file).done(invalid_number)

    assert str(error.value) == "Task number must be an integer."


def test_rejects_invalid_config_period(tmp_path: Path) -> None:
    data_file = tmp_path / "journal.json"

    with pytest.raises(ValueError) as error:
        app(data_file).config(period_days=0)

    assert str(error.value) == "--period-days must be between 1 and 3650."


def test_rejects_too_large_config_period(tmp_path: Path) -> None:
    data_file = tmp_path / "journal.json"

    with pytest.raises(ValueError) as error:
        app(data_file).config(period_days=3651)

    assert str(error.value) == "--period-days must be between 1 and 3650."


def test_rejects_empty_task_text(tmp_path: Path) -> None:
    data_file = tmp_path / "journal.json"

    with pytest.raises(ValueError) as error:
        app(data_file).add("   ")

    assert str(error.value) == "Task text cannot be empty."


def test_empty_data_file_initializes_journal(tmp_path: Path) -> None:
    data_file = tmp_path / "journal.json"
    data_file.write_text("", encoding="utf-8")

    output = app(data_file).list()

    assert "No tasks yet." in output


def test_corrupt_data_file_returns_error(tmp_path: Path) -> None:
    data_file = tmp_path / "journal.json"
    data_file.write_text("not json", encoding="utf-8")

    with pytest.raises(ValueError) as error:
        app(data_file).list()

    assert "Could not parse journal JSON" in str(error.value)


def test_invalid_started_on_returns_error(tmp_path: Path) -> None:
    data_file = tmp_path / "journal.json"
    write_journal(
        data_file,
        {"config": {}, "current_period": {"started_on": "nope", "tasks": []}, "archive": []},
    )

    with pytest.raises(ValueError) as error:
        app(data_file).list()

    assert str(error.value) == "Journal current_period.started_on is not a valid date."


def test_invalid_done_value_returns_error(tmp_path: Path) -> None:
    data_file = tmp_path / "journal.json"
    write_journal(
        data_file,
        {
            "config": {},
            "current_period": {
                "started_on": "2026-05-22",
                "tasks": [{"text": "keep", "done": "false"}],
            },
            "archive": [],
        },
    )

    with pytest.raises(ValueError) as error:
        app(data_file).list()

    assert str(error.value) == "Journal current_period.tasks[1].done must be a boolean."


def test_out_of_range_journal_period_returns_error(tmp_path: Path) -> None:
    data_file = tmp_path / "journal.json"
    write_journal(
        data_file,
        {
            "config": {"period_days": 3651},
            "current_period": {"started_on": "2026-05-22", "tasks": []},
            "archive": [],
        },
    )

    with pytest.raises(ValueError) as error:
        app(data_file).list()

    assert str(error.value) == "Journal config.period_days must be between 1 and 3650."


def test_non_integer_journal_period_returns_error(tmp_path: Path) -> None:
    data_file = tmp_path / "journal.json"
    write_journal(
        data_file,
        {
            "config": {"period_days": "7"},
            "current_period": {"started_on": "2026-05-22", "tasks": []},
            "archive": [],
        },
    )

    with pytest.raises(ValueError) as error:
        app(data_file).list()

    assert str(error.value) == "Journal config.period_days must be an integer."


def test_invalid_archive_period_returns_error(tmp_path: Path) -> None:
    data_file = tmp_path / "journal.json"
    write_journal(
        data_file,
        {
            "config": {},
            "current_period": {"started_on": "2026-05-22", "tasks": []},
            "archive": [{"started_on": "nope", "tasks": []}],
        },
    )

    with pytest.raises(ValueError) as error:
        app(data_file).list()

    assert str(error.value) == "Journal archive[1].started_on is not a valid date."


def test_fire_main_add_and_done(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    data_file = tmp_path / "journal.json"

    code = main([f"--data-file={data_file}", "add", "from", "fire"])
    output = capsys.readouterr()
    assert code == 0
    assert "1. [ ] from fire" in output.out
    assert output.err == ""

    code = main([f"--data-file={data_file}", "done", "1"])
    output = capsys.readouterr()
    assert code == 0
    assert "1. [x] from fire" in output.out
    assert output.err == ""


def test_fire_main_list_undone_and_rollover(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    data_file = tmp_path / "journal.json"

    assert main([f"--data-file={data_file}", "add", "from", "fire"]) == 0
    capsys.readouterr()
    assert main([f"--data-file={data_file}", "done", "1"]) == 0
    capsys.readouterr()

    code = main([f"--data-file={data_file}", "undone", "1"])
    output = capsys.readouterr()
    assert code == 0
    assert "1. [ ] from fire" in output.out
    assert output.err == ""

    code = main([f"--data-file={data_file}", "list"])
    output = capsys.readouterr()
    assert code == 0
    assert "1. [ ] from fire" in output.out
    assert output.err == ""

    code = main([f"--data-file={data_file}", "rollover"])
    output = capsys.readouterr()
    assert code == 0
    assert "1. [ ] from fire" in output.out
    assert output.err == ""


def test_fire_main_config(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    data_file = tmp_path / "journal.json"

    code = main([f"--data-file={data_file}", "config", "--period-days=14"])
    output = capsys.readouterr()

    assert code == 0
    assert output.out.strip() == "period_days = 14"
    assert output.err == ""


def test_fire_main_error_uses_stderr_and_exit_code(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    data_file = tmp_path / "journal.json"

    code = main([f"--data-file={data_file}", "done", "nope"])
    output = capsys.readouterr()

    assert code == 2
    assert output.out == ""
    assert output.err.strip() == "Task number must be an integer."


def test_fire_main_unknown_command_returns_error(capsys: pytest.CaptureFixture[str]) -> None:
    code = main(["unknown"])
    output = capsys.readouterr()

    assert code != 0
    assert "Could not consume arg: unknown" in output.err
