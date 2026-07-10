# Record Lifecycle

## States

- `proposal` — awaiting review; not queryable as shared knowledge.
- `published` — admitted by Aleks and available subject to its use law.
- `superseded` — retained for provenance but replaced by named records.
- `retracted` — explicitly withdrawn; retained only when privacy and safety
  allow.
- `archived` — historically retained and excluded from normal queries.

## Flow

1. Capture a source manifest without importing excluded material.
2. Create a proposal with classification, consent, and intended use.
3. Validate metadata and source references.
4. Aleks approves, rejects, requests correction, or sends it to the Private
   Vault.
5. Publication creates or updates a canonical record.
6. Later corrections use `supersedes` and an explanatory decision record.

Approval is never inferred from placement, a successful parse, agent
confidence, or prior access to the source.
