# bullet

A minimal bullet journal CLI for task lists that roll over by period.

## Shape

- Tasks live in a current period.
- Open tasks are shown as `[ ]`; completed tasks are shown as `[x]`.
- When the period expires, incomplete tasks roll into a new period and completed tasks stay archived.
- The default period length is 7 days.

## Structure

- `bullet.config` holds shared app constants.
- `bullet.journal` contains pure journal operations and validation.
- `bullet.storage` owns JSON file loading and atomic saves.
- `bullet.app` is the core application service.
- `bullet.cli` is only the Fire adapter and process entrypoint.

## Usage

```sh
bullet add "Write the first task"
bullet list
bullet done 1
bullet undone 1
bullet rollover
bullet config --period-days=14
```

The journal is stored at `$XDG_DATA_HOME/bullet/journal.json` or `~/.local/share/bullet/journal.json`. For tests or experiments, pass `--data-file=path/to/journal.json` before the command or set `BULLET_DATA_FILE`.

## Development

```sh
uv run --extra dev pytest
uv run python -m bullet add "Try the CLI"
```
