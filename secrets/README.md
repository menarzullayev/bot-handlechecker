# Secrets

Real values go into `secrets/*.sops.yaml`, encrypted with sops + age (`.sops.yaml` holds
the shared public recipient). The private key is never in the repository, a chat or a log.

- Template: `handlechecker.sops.yaml` (unencrypted and empty until the owner encrypts it).
- Names used: `TELEGRAM_API_ID`, `TELEGRAM_API_HASH`, `HC_PING_KEY`, `SENTRY_DSN`.
- Telegram session strings stay outside the repository.
