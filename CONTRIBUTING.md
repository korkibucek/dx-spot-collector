# Contributing

## Development Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
```

Run tests:

```bash
make test
```

Run lint:

```bash
make lint
```

## Project Standards

- Keep collector, API, CLI, and persistence logic separately testable.
- Preserve raw DX cluster lines when parser behavior changes.
- Add tests for parser, dedupe, API, CLI, and config changes.
- Avoid committing secrets or real operator credentials.
- Update documentation for configuration, deployment, or user-facing behavior changes.

