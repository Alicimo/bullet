# bullet

A minimal bullet journal CLI for weekly task lists stored as markdown.

## Shape

- Tasks live in the current Monday-Sunday week.
- Open tasks are shown as `[ ]`; completed tasks are shown as `[x]`.
- When a new week starts, incomplete tasks roll into Monday of the new week.
- Monthly markdown files are owned by Bullet and validated at runtime.

## Structure

- `bullet.config` holds shared app constants.
- `bullet.journal` contains pure journal operations and validation.
- `bullet.storage` owns markdown directory loading and saves.
- `bullet.presentation` formats journal data for CLI output.
- `bullet.app` is the core application service.
- `bullet.cli` is only the Fire adapter and process entrypoint.

## Storage

```text
~/.local/share/bullet/
  .bullet.json
  2026/
    05.md
```

Example month file:

```markdown
# May 2026

## Week 2026-W21: 2026-05-18

### Monday 2026-05-18

### Tuesday 2026-05-19

### Wednesday 2026-05-20

### Thursday 2026-05-21

### Friday 2026-05-22

- [ ] Write the first task

### Saturday 2026-05-23

### Sunday 2026-05-24
```

## Usage

```sh
bullet add "Write the first task"
bullet list
bullet done 1
bullet undone 1
bullet config
```

The journal is stored at `$XDG_DATA_HOME/bullet` or `~/.local/share/bullet`. For tests or experiments, pass `--data-dir=path/to/journal` before the command or set `BULLET_DATA_DIR`.

## Development

```sh
uv run --extra dev pytest
uv run python -m bullet add "Try the CLI"
```
