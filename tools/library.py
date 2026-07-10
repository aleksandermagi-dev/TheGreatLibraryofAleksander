from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
PRIVATE_VAULT_NAME = "private-vault"

KNOWLEDGE_REQUIRED = {
    "id",
    "title",
    "record_type",
    "status",
    "classification",
    "authors",
    "source_ids",
    "created_at",
    "updated_at",
    "confidence",
    "reviewed_by",
    "authority_basis",
    "allowed_consumers",
    "allowed_purposes",
    "prohibited_uses",
    "tags",
    "projects",
    "supersedes",
}
SOURCE_REQUIRED = {
    "id",
    "title",
    "source_type",
    "origin",
    "authors",
    "provided_by",
    "captured_at",
    "admitted_at",
    "location",
    "classification",
    "consent",
    "sha256",
    "reviewed_by",
}
PROPOSAL_REQUIRED = {
    "id",
    "title",
    "proposal_type",
    "status",
    "proposed_by",
    "created_at",
    "classification",
    "source_ids",
    "review_required_by",
}

RECORD_TYPES = {
    "principle",
    "research",
    "implementation",
    "lesson",
    "failure-analysis",
    "blueprint",
    "idea",
    "source-note",
}
RECORD_STATUSES = {"proposal", "published", "superseded", "retracted", "archived"}
CLASSIFICATIONS = {"shared", "restricted", "private", "vault-classified"}
CONFIDENCES = {"low", "medium", "high", "mixed", "unknown"}
PROPOSAL_TYPES = {
    "admission",
    "correction",
    "link",
    "classification",
    "supersession",
    "release",
    "deletion",
}
PROPOSAL_STATUSES = {"proposed", "approved", "rejected", "applied"}
ID_PATTERNS = {
    "knowledge": re.compile(r"^kno-[a-z0-9-]+$"),
    "source": re.compile(r"^src-[a-z0-9-]+$"),
    "proposal": re.compile(r"^prp-[a-z0-9-]+$"),
}
DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")
SHA256_PATTERN = re.compile(r"^[a-f0-9]{64}$")


@dataclass(frozen=True)
class Document:
    path: Path
    metadata: dict[str, Any]
    body: str


def _relative(path: Path, root: Path) -> str:
    return path.resolve().relative_to(root.resolve()).as_posix()


def parse_front_matter(path: Path) -> Document:
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        raise ValueError("missing opening YAML front-matter delimiter")
    try:
        closing = next(i for i, line in enumerate(lines[1:], start=1) if line.strip() == "---")
    except StopIteration as exc:
        raise ValueError("missing closing YAML front-matter delimiter") from exc

    metadata: dict[str, Any] = {}
    for line_number, line in enumerate(lines[1:closing], start=2):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if ":" not in line:
            raise ValueError(f"front matter line {line_number} has no colon")
        key, raw_value = line.split(":", 1)
        key = key.strip()
        if not re.fullmatch(r"[a-z][a-z0-9_]*", key):
            raise ValueError(f"invalid metadata key {key!r} on line {line_number}")
        if key in metadata:
            raise ValueError(f"duplicate metadata key {key!r}")
        raw_value = raw_value.strip()
        try:
            metadata[key] = json.loads(raw_value)
        except json.JSONDecodeError as exc:
            raise ValueError(
                f"metadata value for {key!r} must use JSON-compatible YAML on line {line_number}"
            ) from exc

    return Document(path=path, metadata=metadata, body="\n".join(lines[closing + 1 :]).strip())


def _require(metadata: dict[str, Any], required: set[str], label: str) -> list[str]:
    missing = sorted(required - metadata.keys())
    return [f"{label}: missing required field {field}" for field in missing]


def _require_string_list(metadata: dict[str, Any], fields: set[str], label: str) -> list[str]:
    errors: list[str] = []
    for field in sorted(fields):
        value = metadata.get(field)
        if not isinstance(value, list) or any(not isinstance(item, str) or not item for item in value):
            errors.append(f"{label}: {field} must be a list of non-empty strings")
    return errors


def _load_documents(directory: Path) -> tuple[list[Document], list[str]]:
    documents: list[Document] = []
    errors: list[str] = []
    if not directory.exists():
        return documents, errors
    for path in sorted(directory.rglob("*.md")):
        if path.name == "README.md":
            continue
        try:
            documents.append(parse_front_matter(path))
        except (OSError, ValueError) as exc:
            errors.append(f"{path}: {exc}")
    return documents, errors


def _safe_shared_location(root: Path, location: str) -> Path | None:
    candidate = (root / location).resolve()
    try:
        relative = candidate.relative_to(root.resolve())
    except ValueError:
        return None
    if not relative.parts or relative.parts[0] == PRIVATE_VAULT_NAME:
        return None
    return candidate


def validate_library(root: Path = ROOT) -> list[str]:
    root = root.resolve()
    errors: list[str] = []

    for schema_path in sorted((root / "schema").glob("*.json")):
        try:
            json.loads(schema_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            errors.append(f"{schema_path}: invalid JSON schema: {exc}")

    sources, source_parse_errors = _load_documents(root / "sources" / "manifests")
    knowledge, knowledge_parse_errors = _load_documents(root / "knowledge")
    proposals, proposal_parse_errors = _load_documents(root / "proposals")
    errors.extend(source_parse_errors + knowledge_parse_errors + proposal_parse_errors)

    source_ids: set[str] = set()
    knowledge_ids: set[str] = set()
    proposal_ids: set[str] = set()

    for document in sources:
        label = _relative(document.path, root)
        metadata = document.metadata
        errors.extend(_require(metadata, SOURCE_REQUIRED, label))
        errors.extend(_require_string_list(metadata, {"authors"}, label))
        source_id = metadata.get("id")
        if not isinstance(source_id, str) or not ID_PATTERNS["source"].fullmatch(source_id):
            errors.append(f"{label}: invalid source id")
        elif source_id in source_ids:
            errors.append(f"{label}: duplicate source id {source_id}")
        else:
            source_ids.add(source_id)
        if metadata.get("classification") != "shared":
            errors.append(f"{label}: shared source manifests must be classified shared")
        if metadata.get("reviewed_by") != "aleks":
            errors.append(f"{label}: initial source reviewer must be aleks")
        for field in ("captured_at", "admitted_at"):
            if not isinstance(metadata.get(field), str) or not DATE_PATTERN.fullmatch(metadata[field]):
                errors.append(f"{label}: {field} must use YYYY-MM-DD")
        digest = metadata.get("sha256")
        if not isinstance(digest, str) or not SHA256_PATTERN.fullmatch(digest):
            errors.append(f"{label}: sha256 must be a lowercase SHA-256 digest")
        location = metadata.get("location")
        if not isinstance(location, str):
            errors.append(f"{label}: location must be a string")
        elif metadata.get("source_type") == "external-pointer":
            if not location.startswith(("https://", "http://", "urn:", "external://")):
                errors.append(f"{label}: external-pointer location must be an approved URI")
        else:
            payload = _safe_shared_location(root, location)
            if payload is None:
                errors.append(f"{label}: location leaves the shared repository or enters the Private Vault")
            elif not payload.is_file():
                errors.append(f"{label}: source payload does not exist: {location}")
            elif isinstance(digest, str) and SHA256_PATTERN.fullmatch(digest):
                actual = hashlib.sha256(payload.read_bytes()).hexdigest()
                if actual != digest:
                    errors.append(f"{label}: source hash mismatch for {location}")

    for document in knowledge:
        label = _relative(document.path, root)
        metadata = document.metadata
        errors.extend(_require(metadata, KNOWLEDGE_REQUIRED, label))
        errors.extend(
            _require_string_list(
                metadata,
                {
                    "authors",
                    "source_ids",
                    "allowed_consumers",
                    "allowed_purposes",
                    "prohibited_uses",
                    "tags",
                    "projects",
                    "supersedes",
                },
                label,
            )
        )
        record_id = metadata.get("id")
        if not isinstance(record_id, str) or not ID_PATTERNS["knowledge"].fullmatch(record_id):
            errors.append(f"{label}: invalid knowledge id")
        elif record_id in knowledge_ids:
            errors.append(f"{label}: duplicate knowledge id {record_id}")
        else:
            knowledge_ids.add(record_id)
        if isinstance(record_id, str) and document.path.stem != record_id:
            errors.append(f"{label}: filename must match record id")
        if metadata.get("record_type") not in RECORD_TYPES:
            errors.append(f"{label}: invalid record_type")
        if metadata.get("status") not in RECORD_STATUSES:
            errors.append(f"{label}: invalid status")
        if metadata.get("classification") != "shared":
            errors.append(f"{label}: canonical shared knowledge may only be classified shared")
        if metadata.get("confidence") not in CONFIDENCES:
            errors.append(f"{label}: invalid confidence")
        if metadata.get("reviewed_by") != "aleks":
            errors.append(f"{label}: initial reviewer must be aleks")
        if not document.body:
            errors.append(f"{label}: record body must not be empty")
        for field in ("created_at", "updated_at"):
            if not isinstance(metadata.get(field), str) or not DATE_PATTERN.fullmatch(metadata[field]):
                errors.append(f"{label}: {field} must use YYYY-MM-DD")

    for document in proposals:
        label = _relative(document.path, root)
        metadata = document.metadata
        errors.extend(_require(metadata, PROPOSAL_REQUIRED, label))
        errors.extend(_require_string_list(metadata, {"source_ids"}, label))
        proposal_id = metadata.get("id")
        if not isinstance(proposal_id, str) or not ID_PATTERNS["proposal"].fullmatch(proposal_id):
            errors.append(f"{label}: invalid proposal id")
        elif proposal_id in proposal_ids:
            errors.append(f"{label}: duplicate proposal id {proposal_id}")
        else:
            proposal_ids.add(proposal_id)
        if metadata.get("proposal_type") not in PROPOSAL_TYPES:
            errors.append(f"{label}: invalid proposal_type")
        if metadata.get("status") not in PROPOSAL_STATUSES:
            errors.append(f"{label}: invalid proposal status")
        if metadata.get("classification") != "shared":
            errors.append(f"{label}: tracked proposals must be share-safe; private proposals belong in the Private Vault")
        if metadata.get("review_required_by") != "aleks":
            errors.append(f"{label}: initial proposal reviewer must be aleks")

    for document in knowledge + proposals:
        label = _relative(document.path, root)
        for source_id in document.metadata.get("source_ids", []):
            if source_id not in source_ids:
                errors.append(f"{label}: unknown source id {source_id}")

    for document in knowledge:
        label = _relative(document.path, root)
        for superseded_id in document.metadata.get("supersedes", []):
            if superseded_id not in knowledge_ids:
                errors.append(f"{label}: unknown superseded record id {superseded_id}")

    return sorted(set(errors))


def query_library(search: str, caller: str, purpose: str, root: Path = ROOT) -> list[Document]:
    knowledge, parse_errors = _load_documents(root.resolve() / "knowledge")
    if parse_errors:
        raise ValueError("Library contains invalid records; run validate first")
    needle = search.casefold().strip()
    if not needle:
        return []
    results: list[Document] = []
    for document in knowledge:
        metadata = document.metadata
        if metadata.get("status") != "published" or metadata.get("classification") != "shared":
            continue
        if caller not in metadata.get("allowed_consumers", []):
            continue
        if purpose not in metadata.get("allowed_purposes", []):
            continue
        searchable = " ".join(
            [
                str(metadata.get("title", "")),
                " ".join(metadata.get("tags", [])),
                " ".join(metadata.get("projects", [])),
                document.body,
            ]
        ).casefold()
        if needle in searchable or all(token in searchable for token in needle.split()):
            results.append(document)
    return sorted(results, key=lambda item: item.metadata["id"])


def build_catalog(root: Path = ROOT) -> tuple[Path, Path]:
    root = root.resolve()
    errors = validate_library(root)
    if errors:
        raise ValueError("Library validation failed:\n" + "\n".join(errors))
    knowledge, _ = _load_documents(root / "knowledge")
    records = []
    for document in knowledge:
        metadata = document.metadata
        if metadata.get("status") != "published" or metadata.get("classification") != "shared":
            continue
        records.append({**metadata, "path": _relative(document.path, root)})
    records.sort(key=lambda item: item["id"])
    indexes = root / "indexes"
    indexes.mkdir(parents=True, exist_ok=True)
    json_path = indexes / "catalog.json"
    markdown_path = indexes / "catalog.md"
    json_path.write_text(json.dumps({"schema_version": 1, "records": records}, indent=2) + "\n", encoding="utf-8")
    lines = ["# Great Library Catalog", "", f"Published shared records: {len(records)}", ""]
    for record in records:
        lines.extend(
            [
                f"## {record['title']}",
                "",
                f"- ID: `{record['id']}`",
                f"- Type: `{record['record_type']}`",
                f"- Sources: {', '.join(f'`{item}`' for item in record['source_ids'])}",
                f"- Tags: {', '.join(record['tags'])}",
                f"- Path: `{record['path']}`",
                "",
            ]
        )
    markdown_path.write_text("\n".join(lines), encoding="utf-8")
    return json_path, markdown_path


def initialize_private_vault(root: Path = ROOT) -> list[Path]:
    vault = root.resolve() / PRIVATE_VAULT_NAME
    created: list[Path] = []
    for name in ("incoming", "manifests", "records", "exports", "audit"):
        path = vault / name
        path.mkdir(parents=True, exist_ok=True)
        created.append(path)
    state = vault / ".vault-state.json"
    if not state.exists():
        state.write_text(
            json.dumps(
                {
                    "schema_version": 1,
                    "encryption_ready": False,
                    "payload_storage_authorized": False,
                    "release_authority": "aleks",
                    "warning": "Git ignore is not encryption. Do not store sensitive payloads yet.",
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
        created.append(state)
    return created


def _command_validate(root: Path) -> int:
    errors = validate_library(root)
    if errors:
        for error in errors:
            print(f"ERROR: {error}")
        return 1
    print("Library validation passed.")
    return 0


def _command_query(args: argparse.Namespace, root: Path) -> int:
    errors = validate_library(root)
    if errors:
        for error in errors:
            print(f"ERROR: {error}", file=sys.stderr)
        return 1
    results = query_library(args.search, args.caller, args.purpose, root)
    if not results:
        print("No permitted published shared records found.")
        return 0
    for document in results:
        metadata = document.metadata
        print(f"{metadata['id']}: {metadata['title']}")
        print(f"  sources: {', '.join(metadata['source_ids'])}")
        print(f"  confidence: {metadata['confidence']}")
        print(f"  prohibited uses: {', '.join(metadata['prohibited_uses']) or 'none stated'}")
        print(f"  path: {_relative(document.path, root)}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate and query the Great Library")
    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("validate", help="validate canonical records and sources")
    subparsers.add_parser("index", help="build disposable shared-only catalogs")
    query_parser = subparsers.add_parser("query", help="query published shared knowledge")
    query_parser.add_argument("search")
    query_parser.add_argument("--caller", required=True)
    query_parser.add_argument("--purpose", required=True)
    subparsers.add_parser("init-private-vault", help="create ignored local vault workflow folders")
    args = parser.parse_args(argv)

    if args.command == "validate":
        return _command_validate(ROOT)
    if args.command == "index":
        try:
            json_path, markdown_path = build_catalog(ROOT)
        except ValueError as exc:
            print(exc, file=sys.stderr)
            return 1
        print(f"Built {_relative(json_path, ROOT)} and {_relative(markdown_path, ROOT)}.")
        return 0
    if args.command == "query":
        return _command_query(args, ROOT)
    if args.command == "init-private-vault":
        created = initialize_private_vault(ROOT)
        print(f"Private Vault boundary initialized ({len(created)} local paths).")
        print("WARNING: encryption is not configured; sensitive payload storage is not authorized.")
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
