# Query Interface

A query request identifies a caller, purpose, search text, and desired output
form. Results must include record IDs, source IDs, classification, confidence,
and applicable prohibitions.

The initial command-line query has the strictest safe behavior:

- it searches only canonical `knowledge/` records;
- it returns only `published` and `shared` records;
- it never searches proposals or the Private Vault;
- it never falls back to a less trusted status or classification;
- it reports no result when no permitted result exists.

Future purpose-scoped access must be additive and explicitly approved. A caller
being an agent known to the registry does not itself grant access.
