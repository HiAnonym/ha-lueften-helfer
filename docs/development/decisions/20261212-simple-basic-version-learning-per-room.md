---
id: 20261212-simple-basic-version-learning-per-room
status: accepted
---

# Keep the basic version simple; learning per room is the centre

## Context

The first specification planned a rich model: a regression for the air exchange with a forgetting factor, outlier
rejection, extra terms for wind and cross ventilation, a measured remaining-time estimate and a heating pause. That is
a lot to build and verify before a single real ventilation run has been seen, and each part adds ways to be wrong.

## Decision

The basic version stays deliberately simple, and the value of the integration is that every room learns its own
numbers. Each room learns two values, the air exchange factor and the moisture that returns after closing, as a moving
average (specification chapter 10). The room type and the rule of thumb only provide starting values until three valid
runs exist. The remaining time is a plain countdown from the recommended duration. The minimum duration and the
switch that adapts the duration to the outdoor temperature are removed; saved values of both are ignored without a
migration.

Every refinement is listed in chapter 16 of the specification and is not built until the basic version runs and the
need is there, each with its own plan. The log still records all data from the start, so later models can learn from
it retroactively.

## Consequences

- Stage 3 and 5 implement only chapters 5, 6 and 10 as written; nothing from chapter 16 is added on the side.
- The room form loses two fields; the room type templates gain a starting value for the returning moisture.
- A later refinement reads the existing log, so the log schema must stay complete even where the basic version does
  not use a field.
