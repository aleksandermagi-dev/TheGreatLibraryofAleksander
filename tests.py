import tempfile
import unittest
import zipfile
from pathlib import Path

import app


class MissionControlTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp.name) / "mission_control.sqlite"
        app.init_db(self.db_path)

    def tearDown(self):
        self.tmp.cleanup()

    def test_registry_creation_seeds_initial_agents(self):
        state = app.get_state(self.db_path)
        names = {agent["name"] for agent in state["agents"]}
        self.assertIn("Azari", names)
        self.assertIn("Astra", names)
        self.assertIn("Continuity Agent", names)
        self.assertIn("Experimental Clone", names)
        clone = next(agent for agent in state["agents"] if agent["agent_id"] == "experimental-clone")
        self.assertFalse(clone["enabled"])

    def test_add_agent(self):
        agent = app.add_agent(
            {
                "name": "Scout",
                "role": "Experimental research scout",
                "canonical_identity": "Scout",
                "aliases": ["Pathfinder"],
            },
            self.db_path,
        )
        self.assertEqual(agent["agent_id"], "scout")
        self.assertEqual(agent["aliases"], ["Pathfinder"])

    def test_add_and_view_observer_event_by_agent(self):
        event = app.add_observer_event(
            {
                "agent_id": "azari",
                "event_type": "identity_reference",
                "event_summary": "Azari referenced without merging lineage aliases.",
                "confidence": "high",
            },
            self.db_path,
        )
        state = app.get_state(self.db_path)
        azari_events = [item for item in state["events"] if item["agent_id"] == "azari"]
        self.assertEqual(event["event_id"], azari_events[0]["event_id"])
        self.assertEqual(event["severity"], "medium")

    def test_create_handoff_note(self):
        handoff = app.create_handoff(
            {
                "agent_id": "continuity-agent",
                "title": "Next session packet",
                "context": "Continue from observer foundation only.",
            },
            self.db_path,
        )
        self.assertEqual(handoff["status"], "open")
        events = app.get_state(self.db_path)["events"]
        self.assertTrue(any(event["event_type"] == "handoff_created" for event in events))

    def test_create_quarantine_item(self):
        item = app.add_quarantine_item(
            {
                "source_file": "archive.zip",
                "source_type": "archive",
                "extracted_text_or_summary": "Small staged summary.",
                "detected_entities": ["Azari", "Lumen"],
                "detected_attractors": ["identity"],
                "speaker_origin": "unknown",
            },
            self.db_path,
        )
        self.assertEqual(item["approved_for_use"], 0)
        self.assertEqual(item["use_mode"], "reference_only")

    def test_markdown_export(self):
        report = app.markdown_report("continuity-packet", self.db_path)
        self.assertIn("# Agent Mission Control Continuity Packet", report)
        self.assertIn("Raw archive is not injected into Azari", report)

    def test_task_lifecycle(self):
        task = app.create_task({"agent_id": "astra", "title": "Draft outreach plan"}, self.db_path)
        self.assertEqual(task["status"], "active")
        completed = app.complete_task({"task_id": task["task_id"]}, self.db_path)
        self.assertEqual(completed["status"], "complete")

    def test_update_agent_preserves_clone_guardrail(self):
        agent = app.update_agent(
            {
                "agent_id": "experimental-clone",
                "name": "Experimental Clone",
                "role": "Placeholder",
                "canonical_identity": "Azari-Echo",
                "aliases": "Azari-Echo, Lineage Instance",
                "status": "active",
                "enabled": True,
            },
            self.db_path,
        )
        self.assertFalse(agent["enabled"])
        self.assertEqual(agent["status"], "inactive")

    def test_add_metrics(self):
        metric = app.add_metrics(
            {
                "agent_id": "azari",
                "identity_stability": "high",
                "drift_score": 8,
                "continuity_score": 91,
                "source_trace_quality": "high",
            },
            self.db_path,
        )
        self.assertEqual(metric["identity_stability"], "high")
        self.assertEqual(metric["continuity_score"], 91)

    def test_chat_message_creates_observer_event(self):
        message = app.add_message({"recipient": "azari", "body": "Coordinate research handoff."}, self.db_path)
        self.assertEqual(message["recipient"], "azari")
        events = app.get_state(self.db_path)["events"]
        self.assertTrue(any(event["source_context"] == "Coordinate research handoff." for event in events))

    def test_packet_preview_contains_guardrails_and_tasks(self):
        app.create_task({"agent_id": "azari", "title": "Review continuity packet"}, self.db_path)
        preview = app.packet_preview(self.db_path)
        self.assertIn("Review continuity packet", preview["markdown"])
        self.assertIn("Raw archive is not injected into Azari", preview["markdown"])

    def test_severity_filtering_in_search(self):
        app.add_observer_event(
            {
                "agent_id": "azari",
                "event_type": "drift_detected",
                "event_summary": "Potential drift marker.",
                "severity": "critical",
                "drift_flag": True,
            },
            self.db_path,
        )
        result = app.search_records({"severity": ["critical"], "drift": ["1"]}, self.db_path)
        self.assertEqual(result["count"], 1)
        self.assertEqual(result["results"][0]["record"]["severity"], "critical")

    def test_guardrail_dashboard_status(self):
        status = app.guardrail_status(self.db_path)
        self.assertEqual(status["overall"], "clear")
        self.assertTrue(any(check["name"] == "Clone inactive" and check["ok"] for check in status["checks"]))

    def test_search_across_records(self):
        app.add_note({"agent_id": "astra", "body": "Launch calendar needs review."}, self.db_path)
        app.create_handoff({"agent_id": "astra", "title": "Calendar handoff", "context": "Launch calendar context."}, self.db_path)
        result = app.search_records({"q": ["calendar"], "agent_id": ["astra"]}, self.db_path)
        kinds = {item["kind"] for item in result["results"]}
        self.assertIn("note", kinds)
        self.assertIn("handoff", kinds)

    def test_backup_and_full_json_export(self):
        backup = app.create_backup_response({}, self.db_path)
        self.assertTrue(backup["created"])
        self.assertTrue(Path(backup["backup_path"]).exists())
        exported = app.full_json_export(self.db_path)
        self.assertEqual(exported["schema_version"], app.SCHEMA_VERSION)
        self.assertIn("agents", exported["state"])

    def test_foundation_database_files_created(self):
        expected = [
            app.library_db_path(self.db_path),
            app.observer_db_path(self.db_path),
            app.quarantine_db_path(self.db_path),
            app.agent_vault_path("azari", self.db_path),
            app.agent_vault_path("astra", self.db_path),
            app.agent_vault_path("continuity-agent", self.db_path),
            app.agent_vault_path("experimental-clone", self.db_path),
        ]
        for path in expected:
            self.assertTrue(path.exists(), path)

    def test_observer_and_quarantine_use_split_databases(self):
        event = app.add_observer_event({"agent_id": "azari", "event_summary": "Split observer event."}, self.db_path)
        item = app.add_quarantine_item({"extracted_text_or_summary": "Split quarantine item."}, self.db_path)
        with app.connect(app.observer_db_path(self.db_path)) as conn:
            self.assertIsNotNone(app.row(conn, "SELECT * FROM observer_events WHERE event_id = ?", (event["event_id"],)))
        with app.connect(app.quarantine_db_path(self.db_path)) as conn:
            self.assertIsNotNone(app.row(conn, "SELECT * FROM quarantine_items WHERE item_id = ?", (item["item_id"],)))

    def test_library_core_add_and_search(self):
        record = app.add_library_record(
            {
                "title": "Orbital Mechanics Reference",
                "category": "astronomy",
                "summary": "Approved reference note for orbital mechanics.",
                "status": "approved",
                "tags": "astronomy, reference",
            },
            self.db_path,
        )
        self.assertEqual(record["status"], "approved")
        result = app.list_library({"q": ["orbital"], "status": ["approved"]}, self.db_path)
        self.assertEqual(result["count"], 1)
        self.assertEqual(result["records"][0]["title"], "Orbital Mechanics Reference")

    def test_agent_vaults_are_separate_and_clone_locked(self):
        note = app.add_vault_note("azari", {"body": "Azari-local vault note."}, self.db_path)
        self.assertEqual(note["agent_id"], "azari")
        azari = app.vault_detail("azari", self.db_path)
        astra = app.vault_detail("astra", self.db_path)
        self.assertEqual(len(azari["local_notes"]), 1)
        self.assertEqual(len(astra["local_notes"]), 0)
        with self.assertRaises(ValueError):
            app.add_vault_note("experimental-clone", {"body": "Should stay locked."}, self.db_path)

    def test_backup_all_and_database_health(self):
        backup = app.backup_all_databases({}, self.db_path)
        self.assertTrue(all(item["created"] for item in backup["backups"]))
        health = app.database_health(self.db_path)
        names = {item["name"] for item in health}
        self.assertIn("library_core", names)
        self.assertIn("observer", names)
        self.assertIn("quarantine", names)
        self.assertIn("vault:azari", names)

    def test_latest_backup_is_scoped_to_database_stem(self):
        library_backup = app.backup_database(app.library_db_path(self.db_path))
        self.assertIsNotNone(library_backup)
        self.assertEqual(app.latest_backup(app.library_db_path(self.db_path)), str(library_backup))
        self.assertIsNone(app.latest_backup(app.observer_db_path(self.db_path)))

    def test_foundation_map_has_placeholders_and_guardrails(self):
        foundation = app.foundation_map(self.db_path)
        names = {component["name"] for component in foundation["components"]}
        self.assertIn("Library Core", names)
        self.assertIn("Learning Layer", names)
        self.assertIn("Neural Access Layer", names)
        self.assertIn("The Library is not an agent.", foundation["guardrails"])

    def test_integrity_check_reports_ok_for_all_databases(self):
        result = app.database_integrity(self.db_path)
        self.assertEqual(result["overall"], "ok")
        self.assertTrue(all(item["status"] == "ok" for item in result["databases"]))

    def test_schema_manifest_includes_foundation_tables(self):
        manifest = app.schema_manifest(self.db_path)
        self.assertEqual(manifest["app_version"], app.APP_VERSION)
        db_names = {database["name"] for database in manifest["databases"]}
        self.assertIn("library_core", db_names)
        library = next(database for database in manifest["databases"] if database["name"] == "library_core")
        table_names = {table["name"] for table in library["tables"]}
        self.assertIn("knowledge_records", table_names)

    def test_recovery_bundle_contains_core_artifacts(self):
        bundle = app.create_recovery_bundle({}, self.db_path)
        bundle_path = Path(bundle["bundle_path"])
        self.assertTrue(bundle_path.exists())
        with zipfile.ZipFile(bundle_path) as archive:
            names = set(archive.namelist())
        self.assertIn("schema-manifest.md", names)
        self.assertIn("continuity-snapshot.md", names)
        self.assertTrue(any(name.endswith("mission_control.sqlite") for name in names))

    def test_quarantine_review_and_promote_to_library(self):
        item = app.add_quarantine_item({"source_file": "candidate.md", "extracted_text_or_summary": "Candidate reference."}, self.db_path)
        reviewed = app.review_quarantine_item(item["item_id"], {"review_status": "approved_for_library"}, self.db_path)
        self.assertEqual(reviewed["review_status"], "approved_for_library")
        record = app.promote_quarantine_to_library(item["item_id"], {"title": "Candidate Reference"}, self.db_path)
        self.assertEqual(record["title"], "Candidate Reference")

    def test_rejected_quarantine_cannot_promote(self):
        item = app.add_quarantine_item({"extracted_text_or_summary": "Rejected reference."}, self.db_path)
        app.review_quarantine_item(item["item_id"], {"review_status": "rejected"}, self.db_path)
        with self.assertRaises(ValueError):
            app.promote_quarantine_to_library(item["item_id"], {"title": "Nope"}, self.db_path)

    def test_vault_boundary_creation_and_clone_lock(self):
        boundary = app.add_vault_boundary("azari", {"body": "Stay distinct from archive material.", "severity": "high"}, self.db_path)
        self.assertEqual(boundary["severity"], "high")
        with self.assertRaises(ValueError):
            app.add_vault_boundary("experimental-clone", {"body": "Should fail."}, self.db_path)

    def test_write_actions_create_audit_events(self):
        before = len(app.get_state(self.db_path)["events"])
        app.create_backup_response({}, self.db_path)
        app.create_recovery_bundle({}, self.db_path)
        after = app.get_state(self.db_path)["events"]
        self.assertGreaterEqual(len(after), before + 2)
        self.assertTrue(any(event["event_summary"] == "Recovery bundle created." for event in after))

    def test_health_includes_app_version_and_recovery(self):
        health = app.health_status(self.db_path)
        self.assertEqual(health["app_version"], app.APP_VERSION)
        self.assertIn("recovery", health)

    def test_neural_search_logs_session_results_and_observer_event(self):
        app.add_library_record(
            {
                "title": "Citation Discipline",
                "category": "research",
                "summary": "Approved reference about attribution and source tracking.",
                "source": "manual://citation-discipline",
                "status": "approved",
            },
            self.db_path,
        )
        result = app.neural_search({"agent_id": "azari", "query": "attribution", "access_type": "retrieval"}, self.db_path)
        self.assertEqual(result["session"]["agent_id"], "azari")
        self.assertEqual(result["session"]["access_type"], "retrieval")
        self.assertEqual(result["results"][0]["citation"], "manual://citation-discipline")
        events = app.get_state(self.db_path)["events"]
        self.assertTrue(any(event["continuity_anchor"] == "neural access" for event in events))

    def test_knowledge_upload_request_is_proposal_only(self):
        before = app.list_library({}, self.db_path)["count"]
        upload = app.create_knowledge_upload_request(
            {
                "agent_id": "astra",
                "title": "Outreach Reference Candidate",
                "summary": "Candidate source for future Library review.",
                "source": "manual://candidate",
                "attribution": "Astra proposal",
            },
            self.db_path,
        )
        self.assertEqual(upload["status"], "proposed")
        self.assertEqual(app.list_library({}, self.db_path)["count"], before)

    def test_knowledge_upload_review_can_apply_to_library(self):
        upload = app.create_knowledge_upload_request(
            {"agent_id": "continuity-agent", "title": "Approved Candidate", "summary": "Candidate after user approval."},
            self.db_path,
        )
        reviewed = app.review_knowledge_upload(upload["upload_id"], {"status": "applied", "library_status": "draft"}, self.db_path)
        self.assertEqual(reviewed["upload"]["status"], "applied")
        self.assertIsNotNone(reviewed["library_record"])
        self.assertEqual(reviewed["library_record"]["status"], "draft")

    def test_learning_proposal_review_flow(self):
        proposal = app.create_learning_proposal(
            {
                "agent_id": "azari",
                "title": "Improve citation routing",
                "summary": "Propose a stricter source trail for research retrieval.",
                "evidence": "Observer logs show source trace matters.",
                "proposed_action": "Add review checklist later.",
            },
            self.db_path,
        )
        self.assertEqual(proposal["status"], "proposed")
        reviewed = app.review_learning_proposal(proposal["proposal_id"], {"status": "approved"}, self.db_path)
        self.assertEqual(reviewed["status"], "approved")

    def test_learning_does_not_directly_alter_library(self):
        before = app.list_library({}, self.db_path)["count"]
        app.create_learning_proposal(
            {"agent_id": "astra", "title": "Learning candidate", "summary": "Proposal only, not a Library write."},
            self.db_path,
        )
        self.assertEqual(app.list_library({}, self.db_path)["count"], before)

    def test_schema_manifest_includes_neural_and_learning_tables(self):
        manifest = app.schema_manifest(self.db_path)
        library = next(database for database in manifest["databases"] if database["name"] == "library_core")
        table_names = {table["name"] for table in library["tables"]}
        self.assertIn("learning_systems", table_names)
        self.assertIn("neural_access_sessions", table_names)
        self.assertIn("knowledge_upload_requests", table_names)
        self.assertIn("learning_proposals", table_names)

    def test_learning_systems_are_seeded_per_agent(self):
        learning = app.list_learning({}, self.db_path)
        systems = {system["agent_id"]: system for system in learning["systems"]}
        self.assertEqual(systems["azari"]["name"], "Azari Learning")
        self.assertEqual(systems["astra"]["name"], "Astra Learning")
        self.assertEqual(systems["continuity-agent"]["name"], "Continuity Learning")
        self.assertEqual(systems["experimental-clone"]["status"], "locked")

    def test_locked_experimental_learning_rejects_proposals(self):
        with self.assertRaises(ValueError):
            app.create_learning_proposal(
                {
                    "agent_id": "experimental-clone",
                    "title": "Should stay locked",
                    "summary": "Experimental Learning is visible but inactive.",
                },
                self.db_path,
            )

    def test_control_center_report_rolls_up_agents_observer_and_alerts(self):
        app.create_task({"agent_id": "azari", "title": "Run research roll call"}, self.db_path)
        app.add_observer_event(
            {
                "agent_id": "azari",
                "event_type": "drift_detected",
                "event_summary": "Drift check needs review.",
                "severity": "high",
                "drift_flag": True,
                "continuity_anchor": "observer stability",
            },
            self.db_path,
        )
        report = app.control_center_report(self.db_path)
        self.assertEqual(report["prompt"], "Okay everyone, report.")
        self.assertEqual(report["summary"]["active_tasks"], 1)
        self.assertEqual(report["summary"]["alerts"], 1)
        self.assertIn("what_happened", report["observer"])
        azari = next(agent for agent in report["agents"] if agent["agent_id"] == "azari")
        self.assertEqual(azari["current_task"]["title"], "Run research roll call")

    def test_control_center_report_audit_logs_observer_event(self):
        before = len(app.get_state(self.db_path)["events"])
        app.control_center_report(self.db_path, audit=True)
        after = app.get_state(self.db_path)["events"]
        self.assertEqual(len(after), before + 1)
        self.assertEqual(after[0]["continuity_anchor"], "control center report")

    def test_control_center_markdown_export(self):
        report = app.markdown_report("control-center", self.db_path)
        self.assertIn("# Agent Mission Control Control Center", report)
        self.assertIn("## Observer System", report)


if __name__ == "__main__":
    unittest.main()
