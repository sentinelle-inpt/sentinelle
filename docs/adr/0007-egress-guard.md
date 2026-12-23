# ADR 0007: Send all web traffic through one egress guard

Status: accepted · 23 December 2026

## Context

v1 checks a URL before fetching it, but the browser then follows redirects to refused addresses. API sources can also send server secrets to any URL.

## Decision

Check every request, redirect and sub-resource, and connect to the checked address. In production, workers reach the web only through this guard. Replace environment substitution with stored credentials bound to a host.

## Alternatives considered

Check only the final URL: too late, the request has been made. Hooks in the browser only: useful at once, but weaker against DNS rebinding.

## Consequences

Phase 0 adds browser hooks and disables substitution; the proxy follows in the same phase. Collection becomes slightly slower.
