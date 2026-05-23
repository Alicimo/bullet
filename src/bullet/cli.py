import sys

import fire

from .app import BulletApp


class BulletCli:
    """Fire adapter for bullet journal commands."""

    def __init__(self, data_file: str | None = None) -> None:
        self.data_file = data_file

    def add(self, *text: str) -> str:
        """Add a task to the current period."""
        return self._app().add(*text)

    def list(self) -> str:
        """List the current period."""
        return self._app().list()

    def done(self, number: int) -> str:
        """Mark a task as complete."""
        return self._app().done(number)

    def undone(self, number: int) -> str:
        """Mark a task as incomplete."""
        return self._app().undone(number)

    def rollover(self) -> str:
        """Start a new period now."""
        return self._app().rollover()

    def config(self, period_days: int | None = None) -> str:
        """Show or update configuration."""
        return self._app().config(period_days=period_days)

    def _app(self) -> BulletApp:
        return BulletApp(data_file=self.data_file)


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
