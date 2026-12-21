# Contributing

Thanks for helping. Midgard is small on purpose: standard-library Python, plain Markdown, no services.

## Ground rules

- **No dependencies.** `midgard.py` and `install.py` use the standard library only and run on Python 3.10+.
- **Hooks never break Claude Code.** Hook handlers catch everything, log to `~/.midgard/midgard.log`, and exit 0.
- **Claude never edits Memory files on its own.** Changes go through reviews and `/promote`.
- **Nothing personal in the repo.** `tests/test_sanitized.py` fails the build on home paths, names and similar values. The template vault stays empty of memory.

## Development

```
pip install pytest
python -m pytest -q tests
```

The tests copy `vault/` into a temp folder and run the real CLIs against throwaway git repos. CI runs them on macOS, Windows and Linux.

## Requests

- **Sync services**: use the sync service issue template. Say what you tried and what happened.
- **Bugs**: include your OS, Python version, the command, and the relevant lines from `~/.midgard/midgard.log`.

## Pull requests

Keep them focused, add or update a test, and update the docs when behavior changes.
