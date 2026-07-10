from __future__ import annotations

import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("gloa_library", ROOT / "tools" / "library.py")
assert SPEC and SPEC.loader
library = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = library
SPEC.loader.exec_module(library)


class LibraryFoundationTests(unittest.TestCase):
    def test_repository_validates(self):
        self.assertEqual(library.validate_library(ROOT), [])

    def test_query_returns_attributed_shared_record(self):
        results = library.query_library(
            "memory personal continuity", caller="codex", purpose="implementation", root=ROOT
        )
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].metadata["id"], "kno-20260710-memory-library-boundary")
        self.assertEqual(results[0].metadata["source_ids"], ["src-20260708-great-library-shape"])

    def test_query_enforces_caller_and_purpose(self):
        self.assertEqual(
            library.query_library("memory", caller="unknown-agent", purpose="implementation", root=ROOT),
            [],
        )
        self.assertEqual(
            library.query_library("memory", caller="codex", purpose="personal-memory", root=ROOT),
            [],
        )

    def test_private_vault_initialization_is_locked_by_default(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            created = library.initialize_private_vault(root)
            self.assertTrue(created)
            state = json.loads((root / "private-vault" / ".vault-state.json").read_text(encoding="utf-8"))
            self.assertFalse(state["encryption_ready"])
            self.assertFalse(state["payload_storage_authorized"])

    def test_front_matter_requires_json_compatible_yaml(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "bad.md"
            path.write_text("---\nid: unquoted-value\n---\nBody\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "JSON-compatible YAML"):
                library.parse_front_matter(path)

    def test_catalog_contains_only_published_shared_records(self):
        json_path, markdown_path = library.build_catalog(ROOT)
        catalog = json.loads(json_path.read_text(encoding="utf-8"))
        self.assertTrue(markdown_path.exists())
        self.assertTrue(catalog["records"])
        self.assertTrue(all(item["status"] == "published" for item in catalog["records"]))
        self.assertTrue(all(item["classification"] == "shared" for item in catalog["records"]))


if __name__ == "__main__":
    unittest.main()
