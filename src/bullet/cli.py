import sys

import fire

from .app import BulletApp


class BulletCli:
    """Fire adapter for bullet journal commands."""

    def __init__(self, data_dir: str | None = None) -> None:
        self.data_dir = data_dir

    def add(self, *text: str) -> str:
        """Add a task to the current week."""
        return self._app().add(*text)

    def list(self) -> str:
        """List the current week."""
        return self._app().list()

    def done(self, number: int) -> str:
        """Mark a task as complete."""
        return self._app().done(number)

    def undone(self, number: int) -> str:
        """Mark a task as incomplete."""
        return self._app().undone(number)

    def config(self) -> str:
        """Show configuration."""
        return self._app().config()

    def _app(self) -> BulletApp:
        return BulletApp(data_dir=self.data_dir)


def main(argv: list[str] | None = None) -> int:
    try:
        fire.Fire(BulletCli, command=argv)
    except SystemExit as error:
        if error.code is None:
            return 0
        if isinstance(error.code, int):
            return error.code
        return 1
    except ValueError as error:
        print(error, file=sys.stderr)
        return 2
    except OSError as error:
        print(error, file=sys.stderr)
        return 1
    return 0
