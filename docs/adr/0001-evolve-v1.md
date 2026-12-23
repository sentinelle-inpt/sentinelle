# ADR 0001: Evolve v1 instead of rewriting

Status: proposed · 23 December 2026

## Context

v1 is small, tested and well separated, but tied to smartphones. A rewrite would lose a working demo.

## Decision

Keep the monorepo, the pure stages, the contracts and the versioned configuration. Replace parts one phase at a time, with the v1 end-to-end test as a safety net.

## Alternatives considered

Rewrite from zero: cleaner on paper, but months without a working product. Separate services: more operations work than one team needs.

## Consequences

Old and new tables coexist for one phase. Some v1 names remain until the clean-up step.
