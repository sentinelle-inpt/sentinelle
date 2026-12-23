# Architecture decision records

All are **proposed** until the v2 plan is approved. Later changes get a new record that replaces the old one.

| # | Decision |
|---|---|
| [0001](0001-evolve-v1.md) | Evolve v1 instead of rewriting |
| [0002](0002-configurable-entities-observations.md) | Describe markets with entity schemas and one observations table |
| [0003](0003-tenant-isolation.md) | Isolate tenants with shared tables and row-level security |
| [0004](0004-llm-gateway.md) | Own a thin LLM gateway with one adapter per provider |
| [0005](0005-grounding.md) | Ground every statement and check it in code |
| [0006](0006-semantic-layer.md) | Let models write query descriptions, never SQL |
| [0007](0007-egress-guard.md) | Send all web traffic through one egress guard |
| [0008](0008-agent-runtime.md) | Run agents with LangGraph checkpoints on Celery |
