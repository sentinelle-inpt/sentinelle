# ADR 0005: Ground every statement and check it in code

Status: accepted · 23 December 2026

## Context

Users will act on these insights. Prompts alone cannot prevent invented facts.

## Decision

Numbers come from queries. Statements cite record or passage identifiers. Code checks that they exist, belong to the organisation and match quoted figures; failures are dropped or flagged.

## Alternatives considered

Trust the prompt: not verifiable. A second model as judge: useful in evaluations, not reliable enough as the only check.

## Consequences

Some correct sentences will be dropped. The check does not prove that an interpretation is right, so evidence stays visible.
