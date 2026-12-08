# Run and monitor

1. Copy `.env.example` to `.env`; never commit it.
2. Run a tool with `uv run <command>`; some are long jobs, so run them under `nohup` or a service.
3. `HC_PING_KEY` (optional) lets the shell watchdogs in `scripts/monitors/` report: the check
   `bot-handlechecker-<process>` goes down when a watchdog stops pinging (period 2 min, grace 3 min).
4. `SENTRY_DSN` (optional) reports ERROR logs; tokens and personal data are removed first.
