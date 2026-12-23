# ADR 0008: Run agents with LangGraph checkpoints on Celery

Status: accepted · 23 December 2026

## Context

Agents may wait hours for approval and must survive restarts. v1 already uses LangGraph and Celery.

## Decision

Keep both. Save checkpoints in PostgreSQL, end the task when approval is needed, and queue a new one after the answer. Store schedules in the database with one tick per minute.

## Alternatives considered

Temporal: excellent for long workflows, but another system to operate. Keep workers waiting: wastes capacity and loses state.

## Consequences

Steps must be safe to repeat. Our own step log, not the checkpoint, feeds the timeline.
