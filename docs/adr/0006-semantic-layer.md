# ADR 0006: Let models write query descriptions, never SQL

Status: proposed · 23 December 2026

## Context

Generated SQL can leak data, overload the database or be silently wrong.

## Decision

Accept only a validated description of metric, dimensions and filters. The backend compiles it with bound parameters and adds tenant filters.

## Alternatives considered

Generated SQL on a read-only role: more flexible, but harder to secure and explain. An external BI tool: another product to run and secure.

## Consequences

Questions outside the registry get a clear refusal. New metrics must be registered.
