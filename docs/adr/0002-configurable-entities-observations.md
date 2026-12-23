# ADR 0002: Describe markets with entity schemas and one observations table

Status: proposed · 23 December 2026

## Context

v1 has fixed columns such as price and rules such as storage size. A new market would need new code.

## Decision

Store the entity schema in the project configuration, and store each measured value as a row in `observations`.

## Alternatives considered

One table per market: fast, but needs a migration for each project. JSON only: flexible, but slow and hard to query safely.

## Consequences

Many more rows, so indexes and later partitioning by date matter. One generic query layer serves every market.
