# The Great Library of Aleksander

The Great Library is a shared, source-bound knowledge institution for Aleks,
Selene, Codex, Azari work, intelligenceOS, and explicitly admitted future
systems.

It preserves what was learned, where it came from, how confident we are, what
may use it, what must not use it, and how it has been corrected. It is not an
agent, an identity system, or anyone's personal memory.

## Governing rule

> Memory is personal continuity. The Library is shared knowledge.

Knowledge crosses project and agent boundaries only through explicit,
attributed interfaces. Private corpora, miner output, Cocoon records, personal
memory, and sensitive research do not enter the shared Library automatically.

Start with the [Library Charter](constitution/LIBRARY_CHARTER.md) and
[classification policy](policies/CLASSIFICATION.md).

## Repository map

- `constitution/` — mission, boundaries, authority, and correction law.
- `schema/` — machine-readable metadata contracts.
- `registry/` — stable identifiers for contributors, consumers, and projects.
- `sources/` — admitted source material and source manifests.
- `knowledge/` — canonical, portable knowledge records.
- `decisions/` — architecture and governance decision records.
- `dossiers/` — attributed syntheses spanning multiple records.
- `proposals/` — material awaiting Aleks's review.
- `interfaces/` — admission, query, agent, and CA-agent contracts.
- `indexes/` — generated, disposable catalogs.
- `private-vault/` — local-only boundary for sensitive material; never queried
  by ordinary Library tools.
- `tools/` — validation, indexing, querying, and vault-initialization tools.

Shelves are generated views over metadata. A record has one stable identity
even when it belongs to several projects, topics, or consumer views.

## Canonical format

Canonical records are Markdown with YAML front matter. The metadata values use
a deliberately small, JSON-compatible subset of YAML so the standard-library
tooling has no external dependency.

SQLite or other search databases may be generated later, but they are indexes,
never the source of truth.

## Use

```powershell
python tools/library.py validate
python tools/library.py index
python tools/library.py query "memory is personal continuity" --caller codex --purpose implementation
python tools/library.py init-private-vault
python -m unittest discover -s tests -v
```

Normal queries return only `published` records classified `shared`. They never
search the Private Vault and never fall back to draft, restricted, private, or
classified material.

## Current authority

Aleks is the sole publication, correction, declassification, and release
authority in the initial phase. Agents and the future CA agent may create
proposals. They have no autonomous publication or memory authority.

## Legacy foundation

The earlier Agent Mission Control application is preserved in Git history
through commit `fbc0cdc`. Its ignored local `data/` and `dist/` artifacts may
still exist in a working copy, but they are not part of the canonical Library.
