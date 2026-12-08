# Contributing

Thanks for helping improve discord-mcp.

## Setup

```bash
git clone <repo>
cd discord-mcp
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
```

## Tests

```bash
pytest -q
```

Tests must not require network or a real token.

## Guidelines

- Keep the server dependency-light: only `mcp` and `httpx`.
- Never commit `.env` or real tokens.
- Add tests for new logic (cursor handling, formatting, error mapping).
- Keep messages and tool descriptions clear for agents.
