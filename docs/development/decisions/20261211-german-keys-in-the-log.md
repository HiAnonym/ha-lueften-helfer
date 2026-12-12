---
id: 20261211-german-keys-in-the-log
status: accepted
---

# Keep the German field names in the ventilation log

## Context

The code is English, but the log of ventilation runs continues the log of the earlier automation blueprint, whose
JSONL files use German field names (`raum`, `grund`, `werte_start`, `luftwechsel`, …). The log can be imported, and the
event carries the same content.

## Decision

The log schema keeps the German field names of the specification, including the reason codes (`done`, `cold`,
`timeout`, `closed`), which are English already. Everything else in the code, comments included, stays English.

## Consequences

- Imported entries and new entries share one schema, so the learning model reads both without a mapping.
- Anyone reading the log or listening to the event sees German keys beside English code; the log module's docstring
  names the specification chapter that defines them.
- The keys are a data format: renaming one is a breaking change.
