# Changelog

Format: [Keep a Changelog](https://keepachangelog.com/). Releases come from Conventional Commits.

## Unreleased

### Added
- Fluent CLI texts in Uzbek (default), Russian and English for the telegram, tme and words commands.
- Healthchecks heartbeat for the shell watchdogs (`HC_PING_KEY`) and Sentry error reporting (`SENTRY_DSN`); both off when unset.
- sops + age wiring with the shared public key; `secrets/` template.

### Changed
- Code moved to L3 `modules/<feature>/` layers and `runtime/`; operator scripts moved into the modules; behaviour unchanged (golden records).
