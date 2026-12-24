# ADR 0003: Isolate tenants with shared tables and row-level security

Status: accepted · 23 December 2026

## Context

A leak between organisations would be the most serious failure. Adding isolation late means changing every query.

## Decision

Put `organisation_id` on every tenant-owned table in Phase 0. Filter in the data access layer and again with PostgreSQL row-level security.

## Alternatives considered

One database or schema per tenant: stronger separation, but harder migrations and operations; still possible later for a demanding client.

## Consequences

The tenant must be set in every transaction, including workers. SQLite has no such protection, so it is for one local user only.
