# ADR 0004: Own a thin LLM gateway with one adapter per provider

Status: accepted · 23 December 2026

## Context

The brief asks for Claude, OpenAI, Azure and Ollama. Their features differ: Claude Sonnet 5.6 rejects temperature, and Claude cannot combine citations with structured outputs.

## Decision

Define our own small interface with separate `structured`, `cited` and `tools` methods. Use the official SDKs behind it. Each adapter declares its capabilities.

## Alternatives considered

LiteLLM everywhere: quick, and already used through Crawl4AI, but it hides the differences we depend on. LangChain models: more abstraction than needed.

## Consequences

We maintain the adapters. Providers without native citations use numbered passages checked by our code.
