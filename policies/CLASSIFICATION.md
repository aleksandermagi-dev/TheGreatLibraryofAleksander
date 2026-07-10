# Classification and Handling Policy

Classification describes where material may live and which interfaces may
touch it. It is independent from confidence and from hazard handling.

## Shared

Approved for the canonical repository and ordinary purpose-scoped queries.
Records still retain allowed-consumer and prohibited-use rules.

## Restricted

Not available to ordinary Library queries. A restricted record may exist only
in an explicitly approved access-controlled store. The initial shared
repository should contain no restricted payloads.

## Private

Personal, intimate, identity-bearing, or otherwise confidential material.
Private material belongs in the local Private Vault or an approved external
store. Shared records may not reveal sensitive filenames, summaries, or
metadata about it.

## Vault-classified

Aleks's local designation for especially sensitive research, security-relevant
findings, or discoveries whose release could create harm. This term does not
claim governmental classification. It always requires Private Vault handling
and an explicit release decision.

## Hazard flags

Hazard flags are orthogonal annotations such as `privacy`, `security`,
`dual-use`, `identity`, or `unknown-risk`. They increase review requirements;
they never lower classification.

## Private Vault warning

Git ignore rules prevent accidental version control, but they are not
encryption, access control, or secure deletion. The current Private Vault is a
boundary scaffold. Sensitive payloads must not be stored there until an
encryption and backup policy appropriate to the material has been selected.

No ordinary Library command indexes, searches, previews, exports, or hashes
Private Vault payloads.
