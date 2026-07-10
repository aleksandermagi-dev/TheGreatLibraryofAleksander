# Operating Rules for Agents

Read `constitution/LIBRARY_CHARTER.md` before changing this repository.

## Non-negotiable boundaries

- The Library is shared knowledge, not identity or personal memory.
- Do not infer or merge aliases, identities, or lineages.
- File access is not consent to ingest, summarize, index, or publish.
- Never traverse, search, preview, hash, summarize, or export
  `private-vault/` payloads unless Aleks explicitly requests a narrowly scoped
  Private Vault operation.
- Never copy private corpora, miner output, Cocoon records, or personal memory
  into the shared tree automatically.
- Canonical shared records must be source-bound and pass
  `python tools/library.py validate`.
- Ordinary queries return only published, shared, caller-allowed, and
  purpose-allowed records. Never implement a fallback that weakens those
  constraints.
- The future CA agent and all other agents are proposal-only unless Aleks gives
  explicit publication authority in the active session.
- Corrections, supersessions, retractions, and uncertainty stay visible.

## Change protocol

1. Identify the source and authority basis.
2. Decide whether the material is shared or belongs outside the repository.
3. Use `proposals/` when publication authority is absent or ambiguous.
4. Preserve a stable record ID and explicit source IDs.
5. Run validation and tests before handing work back.

Ignored legacy `data/` and `dist/` artifacts belong to the retired Mission
Control foundation. Do not treat them as canonical Library content.
