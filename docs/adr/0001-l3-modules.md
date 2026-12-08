# ADR 0001: L3 modules per feature

Status: accepted (decision 0007.3 and 0008.17). Each feature lives in
`src/handlechecker/modules/<feature>/` with `domain`, `application` and `infrastructure`.
Characterization records (`tests/characterization/*.json`) were captured before the move and
the move kept them unchanged.
