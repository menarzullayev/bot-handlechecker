# handlechecker: rules for people and agents

## Delivery

- `main` changes only through a pull request with green CI. Never push to `main` directly
  (`git config core.hooksPath .githooks` enables the guard).
- Conventional Commits.
- Before a pull request: `uv run ruff format --check .`, `uv run ruff check .`, `uv run mypy`,
  `uv run pytest`. New or changed lines need 80% coverage (`diff-cover`).
- Dependencies are exact pins plus `uv.lock`. CI rejects a shared library version that differs
  from the central policy.

## Layout

- `src/handlechecker/modules/<feature>/{domain,application,infrastructure}`: `names`, `words`,
  `tme`, `fragment`, `mtproto`, `telegram`, `checkers`, `claim`, `tools`. `domain` imports no
  framework; `application` depends on `domain` only.
- `src/handlechecker/runtime/`: command-line entry points (`*_cli.py`).
- `src/handlechecker/shared/`: configuration, HTTP helpers, i18n (`locales/{uz,ru,en}/cli.ftl`),
  monitoring (Sentry scrub).
- `scripts/monitors/`: shell watchdogs; they ping Healthchecks through `lib/heartbeat.sh`.

## Behaviour

- `tests/characterization/*.json` records what the pure functions and CLIs do. A change that
  alters a golden record is a behaviour change: update it only in a commit that says why.

## Safety

- Never commit `.env`, session files or plain secrets (see `secrets/README.md`).
- Never log or report tokens or personal data; monitoring removes them before sending.
