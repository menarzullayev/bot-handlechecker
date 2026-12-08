# Architecture

Command-line tools over one package:

- `modules/names`, `words`: Uzbek word list and name lists to username candidates.
- `modules/tme`, `fragment`, `mtproto`: availability checks (public pages, Fragment, MTProto).
- `modules/telegram`: sessions and login.
- `modules/checkers`, `claim`, `tools`: operator scripts.
- `runtime/`: entry points; `shared/`: config, HTTP, i18n, monitoring.

Dependencies point inward: `application` uses `domain`; `infrastructure` implements what
`application` needs.
