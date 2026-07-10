# ADR-0001: Portable records are canonical

- Status: accepted
- Date: 2026-07-10
- Decider: Aleks
- Implementer: Codex
- Source: `src-20260708-great-library-shape`

## Context

The retired Mission Control foundation stored operational and Library data in
ignored SQLite files and combined agent governance with shared knowledge.
Aleks confirmed that the evolved system should instead be a shared,
source-bound institution with separate agent identities and memory systems.

## Decision

Markdown records with constrained YAML front matter are canonical. Generated
indexes and future databases are disposable. Mission Control is retired from
the active tree and remains recoverable through Git history.

The local Private Vault is structurally excluded from shared indexing and
version control. It receives no automatic miner or corpus ingestion.

## Consequences

Knowledge becomes diffable, portable, correctable, and reviewable. Search
performance may later require derived indexes, but rebuilding those indexes
must never require access to agent memory or Private Vault content.
