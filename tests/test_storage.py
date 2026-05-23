import time
from datetime import date
from multiprocessing import Process
from pathlib import Path

import pytest

from bullet.app import BulletApp
from bullet.storage import JournalStore, write_text_atomic


def hold_lock(data_dir: str, marker: str) -> None:
    store = JournalStore(data_dir)
    with store.lock():
        Path(marker).write_text("locked", encoding="utf-8")
        time.sleep(0.4)


def test_write_text_atomic_replaces_file_and_cleans_temp_files(tmp_path: Path) -> None:
    target = tmp_path / "journal.md"
    target.write_text("old", encoding="utf-8")

    write_text_atomic(target, "new")

    assert target.read_text(encoding="utf-8") == "new"
    assert list(tmp_path.glob(".journal.md.*.tmp")) == []


def test_write_text_atomic_preserves_file_when_replace_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    target = tmp_path / "journal.md"
    target.write_text("old", encoding="utf-8")

    def fail_replace(self: Path, target: str | Path) -> Path:
        raise OSError("replace failed")

    monkeypatch.setattr(Path, "replace", fail_replace)

    with pytest.raises(OSError, match="replace failed"):
        write_text_atomic(target, "new")

    assert target.read_text(encoding="utf-8") == "old"
    assert list(tmp_path.glob(".journal.md.*.tmp")) == []


def test_write_text_atomic_propagates_directory_fsync_errors(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    target = tmp_path / "journal.md"
    target.write_text("old", encoding="utf-8")

    def fail_fsync_directory(path: Path) -> None:
        raise OSError("directory fsync failed")

    monkeypatch.setattr("bullet.storage.fsync_directory", fail_fsync_directory)

    with pytest.raises(OSError, match="directory fsync failed"):
        write_text_atomic(target, "new")

    assert target.read_text(encoding="utf-8") == "new"
    assert list(tmp_path.glob(".journal.md.*.tmp")) == []


def test_store_lock_serializes_app_writes(tmp_path: Path) -> None:
    marker = tmp_path / "locked"
    process = Process(target=hold_lock, args=(str(tmp_path), str(marker)))
    process.start()
    try:
        deadline = time.monotonic() + 2
        while not marker.exists() and time.monotonic() < deadline:
            time.sleep(0.01)

        assert marker.exists()
        started = time.monotonic()
        BulletApp(data_dir=tmp_path, today=date(2026, 5, 22)).add("after", "lock")

        assert time.monotonic() - started >= 0.25
        assert "after lock" in (tmp_path / "2026" / "05.md").read_text(encoding="utf-8")
    finally:
        process.join(timeout=2)
        if process.is_alive():
            process.terminate()
            process.join(timeout=2)

    assert process.exitcode == 0
