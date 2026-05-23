from datetime import date
from pathlib import Path
from typing import Any

import pytest

from bullet.app import BulletApp
from bullet.cli import main


def app(data_dir: Path, today: date = date(2026, 5, 22)) -> BulletApp:
    return BulletApp(data_dir=data_dir, today=today)


def month_file(data_dir: Path, year: int, month: int) -> Path:
    return data_dir / str(year) / f"{month:02d}.md"


def test_add_creates_markdown_week_and_config(tmp_path: Path) -> None:
    output = app(tmp_path).add("write", "tests")

    assert "Week 2026-W21: 2026-05-18" in output
    assert "### Friday 2026-05-22" in output
    assert "1. [ ] write tests" in output
    assert (tmp_path / ".bullet.json").read_text(encoding="utf-8") == '{\n  "version": 1\n}\n'
    markdown = month_file(tmp_path, 2026, 5).read_text(encoding="utf-8")
    assert markdown.startswith("# May 2026\n\n## Week 2026-W21: 2026-05-18")
    assert "### Monday 2026-05-18" in markdown
    assert "### Friday 2026-05-22\n\n- [ ] write tests" in markdown
    assert markdown.rstrip().endswith("### Sunday 2026-05-24")


def test_add_and_complete_task(tmp_path: Path) -> None:
    app(tmp_path).add("write", "tests")

    output = app(tmp_path).done(1)
    assert "1. [x] write tests" in output

    output = app(tmp_path).undone(1)
    assert "1. [ ] write tests" in output


def test_auto_rollover_carries_only_incomplete_tasks(tmp_path: Path) -> None:
    app(tmp_path, today=date(2026, 5, 22)).add("finished")
    app(tmp_path, today=date(2026, 5, 22)).add("carry", "me")
    app(tmp_path, today=date(2026, 5, 22)).done(1)

    output = app(tmp_path, today=date(2026, 5, 25)).list()

    assert "Week 2026-W22: 2026-05-25" in output
    assert "finished" not in output
    assert "### Monday 2026-05-25" in output
    assert "1. [ ] carry me" in output

    markdown = month_file(tmp_path, 2026, 5).read_text(encoding="utf-8")
    assert "## Week 2026-W21: 2026-05-18" in markdown
    assert "## Week 2026-W22: 2026-05-25" in markdown
    assert "### Sunday 2026-05-31" in markdown


def test_auto_rollover_scans_previous_month_for_incomplete_tasks(tmp_path: Path) -> None:
    app(tmp_path, today=date(2026, 4, 30)).add("carry", "from", "april")

    output = app(tmp_path, today=date(2026, 5, 3)).list()

    assert "Week 2026-W18: 2026-04-27" in output
    assert "1. [ ] carry from april" in output
    assert not month_file(tmp_path, 2026, 5).exists()

    output = app(tmp_path, today=date(2026, 5, 4)).list()

    assert "Week 2026-W19: 2026-05-04" in output
    assert "1. [ ] carry from april" in output
    assert month_file(tmp_path, 2026, 5).exists()


def test_current_week_load_skips_malformed_older_month(tmp_path: Path) -> None:
    app(tmp_path, today=date(2026, 5, 22)).add("current")
    old_path = month_file(tmp_path, 2026, 4)
    old_path.parent.mkdir(parents=True, exist_ok=True)
    old_path.write_text("# Broken\n", encoding="utf-8")

    output = app(tmp_path, today=date(2026, 5, 22)).list()

    assert "1. [ ] current" in output


def test_rollover_full_scan_rejects_malformed_older_month(tmp_path: Path) -> None:
    app(tmp_path, today=date(2026, 5, 22)).add("current")
    old_path = month_file(tmp_path, 2026, 4)
    old_path.parent.mkdir(parents=True, exist_ok=True)
    old_path.write_text("# Broken\n", encoding="utf-8")

    with pytest.raises(ValueError) as error:
        app(tmp_path, today=date(2026, 5, 25)).list()

    assert str(error.value) == f"Monthly file has invalid heading: {old_path}"


def test_week_crossing_year_stays_in_start_month_file(tmp_path: Path) -> None:
    output = app(tmp_path, today=date(2026, 12, 31)).add("cross", "year")

    assert "Week 2026-W53: 2026-12-28" in output
    december = month_file(tmp_path, 2026, 12).read_text(encoding="utf-8")
    assert "### Thursday 2026-12-31" in december
    assert "### Friday 2027-01-01" in december
    assert not month_file(tmp_path, 2027, 1).exists()


def test_rejects_invalid_task_number(tmp_path: Path) -> None:
    with pytest.raises(ValueError) as error:
        app(tmp_path).done(1)

    assert str(error.value) == "No task #1"


def test_rejects_non_integer_task_number(tmp_path: Path) -> None:
    invalid_number: Any = "nope"

    with pytest.raises(ValueError) as error:
        app(tmp_path).done(invalid_number)

    assert str(error.value) == "Task number must be an integer."


def test_rejects_empty_task_text(tmp_path: Path) -> None:
    with pytest.raises(ValueError) as error:
        app(tmp_path).add("   ")

    assert str(error.value) == "Task text cannot be empty."


def test_rejects_multiline_task_text(tmp_path: Path) -> None:
    with pytest.raises(ValueError) as error:
        app(tmp_path).add("line one\nline two")

    assert str(error.value) == "Task text cannot contain newlines."
    assert not month_file(tmp_path, 2026, 5).exists()


def test_rejects_task_text_with_leading_or_trailing_newline(tmp_path: Path) -> None:
    with pytest.raises(ValueError) as error:
        app(tmp_path).add("\nline one")
    assert str(error.value) == "Task text cannot contain newlines."

    with pytest.raises(ValueError) as error:
        app(tmp_path).add("line one\n")
    assert str(error.value) == "Task text cannot contain newlines."

    assert not month_file(tmp_path, 2026, 5).exists()


def test_config_command_uses_hidden_root_config(tmp_path: Path) -> None:
    output = app(tmp_path).config()

    assert output == "version = 1"
    assert (tmp_path / ".bullet.json").exists()
    assert not month_file(tmp_path, 2026, 5).exists()


def test_corrupt_config_returns_error(tmp_path: Path) -> None:
    (tmp_path / ".bullet.json").write_text("not json", encoding="utf-8")

    with pytest.raises(ValueError) as error:
        app(tmp_path).list()

    assert "Could not parse config JSON" in str(error.value)


def test_invalid_month_heading_returns_error(tmp_path: Path) -> None:
    path = month_file(tmp_path, 2026, 5)
    path.parent.mkdir(parents=True)
    path.write_text("# Wrong\n", encoding="utf-8")

    with pytest.raises(ValueError) as error:
        app(tmp_path).list()

    assert str(error.value) == f"Monthly file has invalid heading: {path}"


def test_invalid_week_label_returns_error(tmp_path: Path) -> None:
    path = month_file(tmp_path, 2026, 5)
    path.parent.mkdir(parents=True)
    path.write_text(
        "# May 2026\n"
        "\n"
        "## Week 2026-W22: 2026-05-18\n"
        "\n"
        "### Monday 2026-05-18\n"
        "\n"
        "### Tuesday 2026-05-19\n"
        "\n"
        "### Wednesday 2026-05-20\n"
        "\n"
        "### Thursday 2026-05-21\n"
        "\n"
        "### Friday 2026-05-22\n"
        "\n"
        "### Saturday 2026-05-23\n"
        "\n"
        "### Sunday 2026-05-24\n",
        encoding="utf-8",
    )

    with pytest.raises(ValueError) as error:
        app(tmp_path).list()

    assert str(error.value) == f"Week label does not match start date in {path}: line 3"


def test_missing_day_heading_returns_error(tmp_path: Path) -> None:
    path = month_file(tmp_path, 2026, 5)
    path.parent.mkdir(parents=True)
    path.write_text(
        "# May 2026\n\n## Week 2026-W21: 2026-05-18\n\n### Monday 2026-05-18\n",
        encoding="utf-8",
    )

    with pytest.raises(ValueError) as error:
        app(tmp_path).list()

    assert str(error.value) == f"Missing day heading in {path}: expected 2026-05-19"


def test_invalid_task_line_returns_error(tmp_path: Path) -> None:
    app(tmp_path).add("valid")
    path = month_file(tmp_path, 2026, 5)
    path.write_text(
        path.read_text(encoding="utf-8").replace("- [ ] valid", "not a task"),
        encoding="utf-8",
    )

    with pytest.raises(ValueError) as error:
        app(tmp_path).list()

    assert "Expected task line" in str(error.value)


def test_fire_main_add_and_done(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code = main([f"--data-dir={tmp_path}", "add", "from", "fire"])
    output = capsys.readouterr()
    assert code == 0
    assert "1. [ ] from fire" in output.out
    assert output.err == ""

    code = main([f"--data-dir={tmp_path}", "done", "1"])
    output = capsys.readouterr()
    assert code == 0
    assert "1. [x] from fire" in output.out
    assert output.err == ""


def test_fire_main_list_undone_and_config(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main([f"--data-dir={tmp_path}", "add", "from", "fire"]) == 0
    capsys.readouterr()
    assert main([f"--data-dir={tmp_path}", "done", "1"]) == 0
    capsys.readouterr()

    code = main([f"--data-dir={tmp_path}", "undone", "1"])
    output = capsys.readouterr()
    assert code == 0
    assert "1. [ ] from fire" in output.out
    assert output.err == ""

    code = main([f"--data-dir={tmp_path}", "list"])
    output = capsys.readouterr()
    assert code == 0
    assert "1. [ ] from fire" in output.out
    assert output.err == ""

    code = main([f"--data-dir={tmp_path}", "config"])
    output = capsys.readouterr()
    assert code == 0
    assert output.out.strip() == "version = 1"
    assert output.err == ""


def test_fire_main_error_uses_stderr_and_exit_code(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code = main([f"--data-dir={tmp_path}", "done", "nope"])
    output = capsys.readouterr()

    assert code == 2
    assert output.out == ""
    assert output.err.strip() == "Task number must be an integer."


def test_fire_main_unknown_command_returns_error(capsys: pytest.CaptureFixture[str]) -> None:
    code = main(["unknown"])
    output = capsys.readouterr()

    assert code != 0
    assert "Could not consume arg: unknown" in output.err
