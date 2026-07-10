# Private Vault Boundary

This directory is reserved for material that must not enter the shared
Library: private corpora, miner-selected excerpts awaiting deliberate review,
personal material, identity-bearing records, security-sensitive research, and
Aleks-designated vault-classified discoveries.

Everything except this policy and `.gitignore` is excluded from Git. Ordinary
Library validation, indexing, querying, and export do not traverse this path.

## Important

Git ignore is not encryption. The current directory is a boundary scaffold,
not yet an approved store for sensitive payloads. Before placing sensitive
material here, choose and document encryption at rest, key recovery, backup,
and secure-deletion behavior appropriate to the material.

Run `python tools/library.py init-private-vault` to create local workflow
folders. This does not import or copy any corpus.

Suggested local flow:

- `incoming/` — deliberately selected candidate material;
- `manifests/` — private provenance and handling metadata;
- `records/` — reviewed private or vault-classified records;
- `exports/` — explicit, temporary release packages;
- `audit/` — local decisions and access events.

Release into the shared Library always requires Aleks's explicit decision and
a new shared source manifest that reveals only approved information.
