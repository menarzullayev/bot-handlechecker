# handlechecker

Checks Uzbek words and names as Telegram @usernames: free, taken, or on Fragment for sale. It
scrapes public sources (t.me, Fragment, name sites), checks usernames through MTProto with its
own Telegram sessions, and prints results in Uzbek, Russian or English.

## Run

```bash
cp .env.example .env          # Telegram API id/hash and session slots; never commit .env
uv sync --frozen --all-groups
uv run hc-names --help        # every tool is an hc-* command; see pyproject.toml
```

Commands: `[project.scripts]` in `pyproject.toml` (all `hc-*`). Output folders: `data/`,
`results/`, `reports/`, `logs/` (git-ignored).

## Develop

```bash
uv run ruff format --check .
uv run ruff check .
uv run mypy
uv run pytest -q
```

## Monitoring

Both are off unless their variable is set (see `.env.example`):

- `HC_PING_KEY`: Healthchecks heartbeat for the shell watchdogs (`bot-handlechecker-<process>`).
- `SENTRY_DSN`: error reporting with tokens and personal data removed.

## Documentation

- [AGENTS.md](AGENTS.md): rules for people and agents (CLAUDE.md imports it).
- [docs/architecture](docs/architecture/overview.md), [docs/adr](docs/adr), [docs/runbooks](docs/runbooks).
- [CONTRIBUTING.md](CONTRIBUTING.md), [SECURITY.md](SECURITY.md), [CHANGELOG.md](CHANGELOG.md).
