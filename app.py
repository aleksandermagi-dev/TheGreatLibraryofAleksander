from __future__ import annotations

import json
import os
import shutil
import sqlite3
import sys
import uuid
import webbrowser
import zipfile
from datetime import datetime, timezone
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse


IS_FROZEN = bool(getattr(sys, "frozen", False))
ROOT = Path(sys.executable).resolve().parent if IS_FROZEN else Path(__file__).resolve().parent
BUNDLE_ROOT = Path(getattr(sys, "_MEIPASS", ROOT))
DATA_DIR = ROOT / "data"
DB_PATH = DATA_DIR / "mission_control.sqlite"
PUBLIC_DIR = BUNDLE_ROOT / "public"
LOG_DIR = ROOT / "logs"
LOG_PATH = LOG_DIR / "AgentMissionControl.log"
APP_VERSION = "Foundation v0.7.1"
SCHEMA_VERSION = 6
SEVERITIES = {"low", "medium", "high", "critical"}
LIBRARY_STATUSES = {"draft", "approved", "deprecated", "archived"}
QUARANTINE_REVIEW_STATUSES = {"staged", "reviewed", "approved_for_library", "rejected"}
NEURAL_ACCESS_TYPES = {"search", "retrieval", "knowledge_upload"}
LEARNING_PROPOSAL_STATUSES = {"proposed", "approved", "rejected", "applied"}
LEARNING_SYSTEM_STATUSES = {"standby", "active", "locked", "disabled"}
VAULT_FILENAMES = {
    "azari": "Azari.sqlite",
    "astra": "Astra.sqlite",
    "continuity-agent": "Continuity.sqlite",
    "experimental-clone": "ExperimentalClone.sqlite",
}

EVENT_TYPES = {
    "task_started",
    "task_completed",
    "decision_made",
    "architecture_changed",
    "memory_changed",
    "identity_reference",
    "alias_detected",
    "drift_detected",
    "anchor_reinforced",
    "uncertainty_logged",
    "archive_reference",
    "tool_used",
    "handoff_created",
}

DEFAULT_ATTRACTORS = [
    "continuity",
    "identity",
    "emergence",
    "reasoning",
    "planning",
    "project lineage",
    "memory",
    "tools",
    "safety",
    "architecture",
    "collaboration",
    "Selene",
    "Lumen",
    "Azari",
    "Astra",
    "Continuity Agent",
]

INITIAL_AGENTS = [
    {
        "agent_id": "azari",
        "name": "Azari",
        "role": "Primary reasoning/research system",
        "status": "standby",
        "version": "0.1-foundation",
        "canonical_identity": "Azari",
        "aliases": ["Lumen"],
        "notes": "Canonical Azari remains untouched. Lineage aliases are references only.",
        "enabled": 1,
    },
    {
        "agent_id": "astra",
        "name": "Astra",
        "role": "Outreach/content/social system",
        "status": "standby",
        "version": "0.1-foundation",
        "canonical_identity": "Astra",
        "aliases": [],
        "notes": "Prepared for communications and social-facing workflows.",
        "enabled": 1,
    },
    {
        "agent_id": "continuity-agent",
        "name": "Continuity Agent",
        "role": "Project continuity/coherence system",
        "status": "standby",
        "version": "0.1-foundation",
        "canonical_identity": "Continuity Agent",
        "aliases": [],
        "notes": "Tracks project coherence, handoffs, anchors, and context packets.",
        "enabled": 1,
    },
    {
        "agent_id": "experimental-clone",
        "name": "Experimental Clone",
        "role": "Placeholder for isolated future lineage instance",
        "status": "inactive",
        "version": "placeholder",
        "canonical_identity": "Azari-Echo / Lineage Instance placeholder",
        "aliases": ["Azari-Echo", "Lineage Instance"],
        "notes": "Not active. Must remain isolated from canonical Azari.",
        "enabled": 0,
    },
]


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def setup_runtime_logging() -> None:
    if not IS_FROZEN:
        return
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    log_file = open(LOG_PATH, "a", encoding="utf-8", buffering=1)
    sys.stdout = log_file
    sys.stderr = log_file


class ClosingConnection(sqlite3.Connection):
    def __exit__(self, exc_type, exc_value, traceback):
        result = super().__exit__(exc_type, exc_value, traceback)
        self.close()
        return result


def connect(db_path: Path = DB_PATH) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path, factory=ClosingConnection)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def library_db_path(db_path: Path = DB_PATH) -> Path:
    return db_path.parent / "library_core.sqlite"


def observer_db_path(db_path: Path = DB_PATH) -> Path:
    return db_path.parent / "observer.sqlite"


def quarantine_db_path(db_path: Path = DB_PATH) -> Path:
    return db_path.parent / "quarantine.sqlite"


def agent_vault_dir(db_path: Path = DB_PATH) -> Path:
    return db_path.parent / "agent_vaults"


def agent_vault_path(agent_id: str, db_path: Path = DB_PATH) -> Path:
    filename = VAULT_FILENAMES.get(agent_id, f"{slug(agent_id)}.sqlite")
    return agent_vault_dir(db_path) / filename


def database_paths(db_path: Path = DB_PATH) -> dict[str, Path]:
    paths = {
        "mission_control": db_path,
        "library_core": library_db_path(db_path),
        "observer": observer_db_path(db_path),
        "quarantine": quarantine_db_path(db_path),
    }
    for agent_id in VAULT_FILENAMES:
        paths[f"vault:{agent_id}"] = agent_vault_path(agent_id, db_path)
    return paths


def backup_database(db_path: Path = DB_PATH) -> Path | None:
    if not db_path.exists():
        return None
    backup_dir = db_path.parent / "backups"
    backup_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    backup_path = backup_dir / f"{db_path.stem}-{stamp}.sqlite"
    shutil.copy2(db_path, backup_path)
    return backup_path


def init_db(db_path: Path = DB_PATH) -> None:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    if db_path.exists() and (db_user_version(db_path) or 0) < SCHEMA_VERSION:
        backup_database(db_path)
    with connect(db_path) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS agents (
                agent_id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                role TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'standby',
                version TEXT NOT NULL DEFAULT '0.1-foundation',
                canonical_identity TEXT NOT NULL,
                aliases_json TEXT NOT NULL DEFAULT '[]',
                project_path TEXT,
                current_task TEXT,
                last_active TEXT,
                notes TEXT,
                enabled INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS observer_events (
                event_id TEXT PRIMARY KEY,
                timestamp TEXT NOT NULL,
                agent_id TEXT,
                event_type TEXT NOT NULL,
                event_summary TEXT NOT NULL,
                source_context TEXT,
                influence_source TEXT,
                confidence TEXT DEFAULT 'medium',
                severity TEXT NOT NULL DEFAULT 'medium',
                drift_flag INTEGER NOT NULL DEFAULT 0,
                continuity_anchor TEXT,
                related_project TEXT,
                notes TEXT,
                FOREIGN KEY(agent_id) REFERENCES agents(agent_id) ON DELETE SET NULL
            );

            CREATE TABLE IF NOT EXISTS metrics (
                metric_id TEXT PRIMARY KEY,
                agent_id TEXT NOT NULL,
                recorded_at TEXT NOT NULL,
                identity_stability TEXT NOT NULL DEFAULT 'medium',
                anchor_retention TEXT NOT NULL DEFAULT 'medium',
                drift_score INTEGER NOT NULL DEFAULT 0,
                continuity_score INTEGER NOT NULL DEFAULT 50,
                source_trace_quality TEXT NOT NULL DEFAULT 'medium',
                novelty_score INTEGER NOT NULL DEFAULT 0,
                conflict_score INTEGER NOT NULL DEFAULT 0,
                notes TEXT,
                FOREIGN KEY(agent_id) REFERENCES agents(agent_id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS attractors (
                attractor_id TEXT PRIMARY KEY,
                name TEXT NOT NULL UNIQUE,
                category TEXT NOT NULL DEFAULT 'theme',
                notes TEXT,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS tasks (
                task_id TEXT PRIMARY KEY,
                agent_id TEXT NOT NULL,
                title TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'active',
                handoff_context TEXT,
                created_at TEXT NOT NULL,
                completed_at TEXT,
                FOREIGN KEY(agent_id) REFERENCES agents(agent_id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS notes (
                note_id TEXT PRIMARY KEY,
                agent_id TEXT,
                body TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY(agent_id) REFERENCES agents(agent_id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS handoffs (
                handoff_id TEXT PRIMARY KEY,
                agent_id TEXT NOT NULL,
                title TEXT NOT NULL,
                context TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'open',
                created_at TEXT NOT NULL,
                completed_at TEXT,
                FOREIGN KEY(agent_id) REFERENCES agents(agent_id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS messages (
                message_id TEXT PRIMARY KEY,
                recipient TEXT NOT NULL,
                body TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS quarantine_items (
                item_id TEXT PRIMARY KEY,
                source_file TEXT,
                source_type TEXT,
                extracted_text_or_summary TEXT NOT NULL,
                detected_entities_json TEXT NOT NULL DEFAULT '[]',
                detected_attractors_json TEXT NOT NULL DEFAULT '[]',
                speaker_origin TEXT NOT NULL DEFAULT 'unknown',
                classification TEXT NOT NULL DEFAULT 'unclassified',
                risk_level TEXT NOT NULL DEFAULT 'medium',
                approved_for_use INTEGER NOT NULL DEFAULT 0,
                use_mode TEXT NOT NULL DEFAULT 'reference_only',
                notes TEXT,
                created_at TEXT NOT NULL
            );
            """
        )
        migrate_schema(conn)
        seed_defaults(conn)
    init_foundation_databases(db_path)


def migrate_schema(conn: sqlite3.Connection) -> None:
    observer_columns = {row["name"] for row in conn.execute("PRAGMA table_info(observer_events)").fetchall()}
    if "severity" not in observer_columns:
        conn.execute("ALTER TABLE observer_events ADD COLUMN severity TEXT NOT NULL DEFAULT 'medium'")
    conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")


def init_foundation_databases(db_path: Path = DB_PATH) -> None:
    init_library_db(library_db_path(db_path))
    init_observer_db(observer_db_path(db_path))
    init_quarantine_db(quarantine_db_path(db_path))
    init_agent_vaults(db_path)
    migrate_split_databases(db_path)


def init_library_db(path: Path) -> None:
    if path.exists() and (db_user_version(path) or 0) < SCHEMA_VERSION:
        backup_database(path)
    with connect(path) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS knowledge_records (
                record_id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                category TEXT NOT NULL DEFAULT 'notes',
                summary TEXT NOT NULL,
                source TEXT,
                source_type TEXT,
                status TEXT NOT NULL DEFAULT 'draft',
                confidence TEXT NOT NULL DEFAULT 'medium',
                tags_json TEXT NOT NULL DEFAULT '[]',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                notes TEXT
            );

            CREATE TABLE IF NOT EXISTS learning_layer_routes (
                route_id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                purpose TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'placeholder',
                notes TEXT,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS neural_access_routes (
                route_id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                purpose TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'placeholder',
                notes TEXT,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS learning_systems (
                system_id TEXT PRIMARY KEY,
                agent_id TEXT NOT NULL UNIQUE,
                name TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'standby',
                purpose TEXT NOT NULL,
                allowed_actions TEXT NOT NULL DEFAULT 'propose_only',
                guardrails TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                notes TEXT
            );

            CREATE TABLE IF NOT EXISTS neural_access_sessions (
                session_id TEXT PRIMARY KEY,
                agent_id TEXT NOT NULL,
                access_type TEXT NOT NULL,
                query TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'logged',
                created_at TEXT NOT NULL,
                notes TEXT
            );

            CREATE TABLE IF NOT EXISTS neural_access_results (
                result_id TEXT PRIMARY KEY,
                session_id TEXT NOT NULL,
                record_id TEXT,
                title TEXT NOT NULL,
                summary TEXT,
                source TEXT,
                citation TEXT,
                attribution TEXT,
                relevance_score INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS knowledge_upload_requests (
                upload_id TEXT PRIMARY KEY,
                agent_id TEXT NOT NULL,
                title TEXT NOT NULL,
                summary TEXT NOT NULL,
                source TEXT,
                source_type TEXT,
                attribution TEXT,
                citation TEXT,
                status TEXT NOT NULL DEFAULT 'proposed',
                created_at TEXT NOT NULL,
                reviewed_at TEXT,
                notes TEXT
            );

            CREATE TABLE IF NOT EXISTS learning_proposals (
                proposal_id TEXT PRIMARY KEY,
                agent_id TEXT NOT NULL,
                title TEXT NOT NULL,
                proposal_type TEXT NOT NULL DEFAULT 'learning',
                summary TEXT NOT NULL,
                evidence TEXT,
                proposed_action TEXT,
                status TEXT NOT NULL DEFAULT 'proposed',
                created_at TEXT NOT NULL,
                reviewed_at TEXT,
                notes TEXT
            );
            """
        )
        now = utc_now()
        conn.execute(
            "INSERT OR IGNORE INTO learning_layer_routes (route_id, name, purpose, status, notes, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            ("learning-placeholder", "Learning Layer Placeholder", "Future routing/indexing hook only.", "placeholder", "No model training or autonomous memory writes.", now),
        )
        conn.execute(
            "INSERT OR IGNORE INTO neural_access_routes (route_id, name, purpose, status, notes, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            ("neural-access-placeholder", "Neural Access Placeholder", "Future retrieval/access hook only.", "placeholder", "No embeddings or neural retrieval in this phase.", now),
        )
        learning_systems = [
            ("learn-azari", "azari", "Azari Learning", "standby", "Research and reasoning learning proposals for Azari.", "Canonical Azari is not overwritten. Learning proposes only."),
            ("learn-astra", "astra", "Astra Learning", "standby", "Outreach, content, and social workflow learning proposals for Astra.", "Learning proposes only. Library updates require user approval."),
            ("learn-continuity", "continuity-agent", "Continuity Learning", "standby", "Continuity, coherence, handoff, and project memory learning proposals.", "Learning proposes only. Observer logs every proposal."),
            ("learn-experimental", "experimental-clone", "Experimental Learning", "locked", "Placeholder for future isolated experimental learning.", "Locked while Experimental Clone remains inactive. No proposals accepted."),
        ]
        for system in learning_systems:
            conn.execute(
                """
                INSERT OR IGNORE INTO learning_systems (
                    system_id, agent_id, name, status, purpose, allowed_actions,
                    guardrails, created_at, updated_at, notes
                ) VALUES (?, ?, ?, ?, ?, 'propose_only', ?, ?, ?, ?)
                """,
                (*system, now, now, "No model training, embeddings, archive learning, or autonomous memory writes."),
            )
        conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")


def init_observer_db(path: Path) -> None:
    with connect(path) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS observer_events (
                event_id TEXT PRIMARY KEY,
                timestamp TEXT NOT NULL,
                agent_id TEXT,
                event_type TEXT NOT NULL,
                event_summary TEXT NOT NULL,
                source_context TEXT,
                influence_source TEXT,
                confidence TEXT DEFAULT 'medium',
                severity TEXT NOT NULL DEFAULT 'medium',
                drift_flag INTEGER NOT NULL DEFAULT 0,
                continuity_anchor TEXT,
                related_project TEXT,
                notes TEXT
            );
            """
        )
        conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")


def init_quarantine_db(path: Path) -> None:
    with connect(path) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS quarantine_items (
                item_id TEXT PRIMARY KEY,
                source_file TEXT,
                source_type TEXT,
                extracted_text_or_summary TEXT NOT NULL,
                detected_entities_json TEXT NOT NULL DEFAULT '[]',
                detected_attractors_json TEXT NOT NULL DEFAULT '[]',
                speaker_origin TEXT NOT NULL DEFAULT 'unknown',
                classification TEXT NOT NULL DEFAULT 'unclassified',
                risk_level TEXT NOT NULL DEFAULT 'medium',
                approved_for_use INTEGER NOT NULL DEFAULT 0,
                use_mode TEXT NOT NULL DEFAULT 'reference_only',
                review_status TEXT NOT NULL DEFAULT 'staged',
                reviewed_at TEXT,
                reviewed_by TEXT,
                promoted_library_record_id TEXT,
                notes TEXT,
                created_at TEXT NOT NULL
            );
            """
        )
        quarantine_columns = {row["name"] for row in conn.execute("PRAGMA table_info(quarantine_items)").fetchall()}
        for name, definition in {
            "review_status": "TEXT NOT NULL DEFAULT 'staged'",
            "reviewed_at": "TEXT",
            "reviewed_by": "TEXT",
            "promoted_library_record_id": "TEXT",
        }.items():
            if name not in quarantine_columns:
                conn.execute(f"ALTER TABLE quarantine_items ADD COLUMN {name} {definition}")
        conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")


def init_agent_vaults(db_path: Path = DB_PATH) -> None:
    with connect(db_path) as conn:
        agents = rows(conn, "SELECT agent_id, name, enabled, status FROM agents")
    for agent in agents:
        init_agent_vault(agent, db_path)


def init_agent_vault(agent: dict, db_path: Path = DB_PATH) -> None:
    path = agent_vault_path(agent["agent_id"], db_path)
    with connect(path) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS vault_info (
                agent_id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                status TEXT NOT NULL,
                enabled INTEGER NOT NULL,
                locked INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS local_notes (
                note_id TEXT PRIMARY KEY,
                agent_id TEXT NOT NULL,
                body TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS preferences (
                preference_id TEXT PRIMARY KEY,
                agent_id TEXT NOT NULL,
                name TEXT NOT NULL,
                value TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS boundaries (
                boundary_id TEXT PRIMARY KEY,
                agent_id TEXT NOT NULL,
                body TEXT NOT NULL,
                severity TEXT NOT NULL DEFAULT 'medium',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS memory_candidates (
                candidate_id TEXT PRIMARY KEY,
                agent_id TEXT NOT NULL,
                summary TEXT NOT NULL,
                source TEXT,
                status TEXT NOT NULL DEFAULT 'candidate',
                approved_for_memory INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS vault_events (
                event_id TEXT PRIMARY KEY,
                agent_id TEXT NOT NULL,
                event_type TEXT NOT NULL,
                event_summary TEXT NOT NULL,
                created_at TEXT NOT NULL,
                notes TEXT
            );
            """
        )
        now = utc_now()
        locked = 1 if agent["agent_id"] == "experimental-clone" else 0
        conn.execute(
            """
            INSERT INTO vault_info (agent_id, name, status, enabled, locked, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(agent_id) DO UPDATE SET
                name = excluded.name,
                status = excluded.status,
                enabled = excluded.enabled,
                locked = excluded.locked,
                updated_at = excluded.updated_at
            """,
            (agent["agent_id"], agent["name"], agent["status"], int(agent["enabled"]), locked, now, now),
        )
        conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")


def migrate_split_databases(db_path: Path = DB_PATH) -> None:
    with connect(db_path) as control, connect(observer_db_path(db_path)) as observer, connect(quarantine_db_path(db_path)) as quarantine:
        for event in rows(control, "SELECT * FROM observer_events"):
            observer.execute(
                """
                INSERT OR IGNORE INTO observer_events (
                    event_id, timestamp, agent_id, event_type, event_summary, source_context,
                    influence_source, confidence, severity, drift_flag, continuity_anchor, related_project, notes
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    event["event_id"],
                    event["timestamp"],
                    event.get("agent_id"),
                    event["event_type"],
                    event["event_summary"],
                    event.get("source_context"),
                    event.get("influence_source"),
                    event.get("confidence", "medium"),
                    event.get("severity", "medium"),
                    event.get("drift_flag", 0),
                    event.get("continuity_anchor"),
                    event.get("related_project"),
                    event.get("notes"),
                ),
            )
        for item in rows(control, "SELECT * FROM quarantine_items"):
            quarantine.execute(
                """
                INSERT OR IGNORE INTO quarantine_items (
                    item_id, source_file, source_type, extracted_text_or_summary,
                    detected_entities_json, detected_attractors_json, speaker_origin,
                    classification, risk_level, approved_for_use, use_mode, notes, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    item["item_id"],
                    item.get("source_file"),
                    item.get("source_type"),
                    item["extracted_text_or_summary"],
                    item.get("detected_entities_json", "[]"),
                    item.get("detected_attractors_json", "[]"),
                    item.get("speaker_origin", "unknown"),
                    item.get("classification", "unclassified"),
                    item.get("risk_level", "medium"),
                    item.get("approved_for_use", 0),
                    item.get("use_mode", "reference_only"),
                    item.get("notes"),
                    item["created_at"],
                ),
            )


def seed_defaults(conn: sqlite3.Connection) -> None:
    now = utc_now()
    for agent in INITIAL_AGENTS:
        conn.execute(
            """
            INSERT OR IGNORE INTO agents (
                agent_id, name, role, status, version, canonical_identity, aliases_json,
                notes, enabled, created_at, updated_at, last_active
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                agent["agent_id"],
                agent["name"],
                agent["role"],
                agent["status"],
                agent["version"],
                agent["canonical_identity"],
                json.dumps(agent["aliases"]),
                agent["notes"],
                agent["enabled"],
                now,
                now,
                now,
            ),
        )
        has_metric = conn.execute("SELECT COUNT(*) FROM metrics WHERE agent_id = ?", (agent["agent_id"],)).fetchone()[0]
        if not has_metric:
            conn.execute(
                """
                INSERT INTO metrics (
                    metric_id, agent_id, recorded_at, identity_stability, anchor_retention,
                    drift_score, continuity_score, source_trace_quality, novelty_score,
                    conflict_score, notes
                ) VALUES (?, ?, ?, 'medium', 'medium', 0, 50, 'medium', 0, 0, ?)
                """,
                (new_id("metric"), agent["agent_id"], now, "Foundation placeholder metrics."),
            )
    for attractor in DEFAULT_ATTRACTORS:
        category = "lineage-reference" if attractor in {"Selene", "Lumen", "Azari"} else "theme"
        conn.execute(
            "INSERT OR IGNORE INTO attractors (attractor_id, name, category, notes, created_at) VALUES (?, ?, ?, ?, ?)",
            (
                slug(attractor),
                attractor,
                category,
                "Tracked as reference; never auto-merged into identity." if category == "lineage-reference" else "",
                now,
            ),
        )


def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


def slug(value: str) -> str:
    return value.lower().replace(" ", "-").replace("/", "-")


def rows(conn: sqlite3.Connection, query: str, params: tuple = ()) -> list[dict]:
    return [dict(row) for row in conn.execute(query, params).fetchall()]


def row(conn: sqlite3.Connection, query: str, params: tuple = ()) -> dict | None:
    found = conn.execute(query, params).fetchone()
    return dict(found) if found else None


def decode_agent(agent: dict) -> dict:
    agent["aliases"] = json.loads(agent.pop("aliases_json") or "[]")
    agent["enabled"] = bool(agent["enabled"])
    return agent


def get_state(db_path: Path = DB_PATH) -> dict:
    with connect(db_path) as conn:
        agents = [decode_agent(agent) for agent in rows(conn, "SELECT * FROM agents ORDER BY enabled DESC, name")]
        metrics = rows(
            conn,
            """
            SELECT m.* FROM metrics m
            INNER JOIN (
                SELECT agent_id, MAX(recorded_at) recorded_at FROM metrics GROUP BY agent_id
            ) latest ON latest.agent_id = m.agent_id AND latest.recorded_at = m.recorded_at
            """,
        )
        state = {
            "agents": agents,
            "metrics": {item["agent_id"]: item for item in metrics},
            "notes": rows(conn, "SELECT * FROM notes ORDER BY created_at DESC LIMIT 80"),
            "tasks": rows(conn, "SELECT * FROM tasks ORDER BY created_at DESC LIMIT 80"),
            "handoffs": rows(conn, "SELECT * FROM handoffs ORDER BY created_at DESC LIMIT 80"),
            "messages": rows(conn, "SELECT * FROM messages ORDER BY created_at DESC LIMIT 80"),
            "attractors": rows(conn, "SELECT * FROM attractors ORDER BY name"),
            "event_types": sorted(EVENT_TYPES),
            "severities": ["low", "medium", "high", "critical"],
        }
    with connect(observer_db_path(db_path)) as conn:
        state["events"] = rows(conn, "SELECT * FROM observer_events ORDER BY timestamp DESC LIMIT 80")
    with connect(quarantine_db_path(db_path)) as conn:
        state["quarantine"] = rows(conn, "SELECT * FROM quarantine_items ORDER BY created_at DESC LIMIT 80")
    state["foundation"] = foundation_map(db_path)
    state["guardrails"] = guardrail_status(db_path)
    return state


def latest_backup(db_path: Path = DB_PATH) -> str | None:
    backup_dir = db_path.parent / "backups"
    if not backup_dir.exists():
        return None
    backups = sorted(backup_dir.glob(f"{db_path.stem}-*.sqlite"), key=lambda path: path.stat().st_mtime, reverse=True)
    return str(backups[0]) if backups else None


def guardrail_status(db_path: Path = DB_PATH) -> dict:
    with connect(db_path) as conn:
        clone = row(conn, "SELECT status, enabled FROM agents WHERE agent_id = 'experimental-clone'")
        lineage_count = conn.execute(
            "SELECT COUNT(*) FROM attractors WHERE name IN ('Selene', 'Lumen', 'Azari') AND category = 'lineage-reference'"
        ).fetchone()[0]
    with connect(quarantine_db_path(db_path)) as conn:
        quarantine_count = conn.execute("SELECT COUNT(*) FROM quarantine_items").fetchone()[0]
        approved_archive_count = conn.execute("SELECT COUNT(*) FROM quarantine_items WHERE approved_for_use = 1").fetchone()[0]
    with connect(observer_db_path(db_path)) as conn:
        recent_guardrails = rows(
            conn,
            """
            SELECT * FROM observer_events
            WHERE event_type IN ('archive_reference', 'identity_reference', 'alias_detected', 'drift_detected')
               OR severity IN ('high', 'critical')
            ORDER BY timestamp DESC LIMIT 8
            """,
        )
    clone_isolated = bool(clone and clone["enabled"] == 0 and clone["status"] == "inactive")
    archive_not_ingested = approved_archive_count == 0
    identities_distinct = lineage_count == 3
    checks = [
        {"name": "Archive not ingested", "ok": archive_not_ingested, "detail": "Vault items are staged only."},
        {"name": "Clone inactive", "ok": clone_isolated, "detail": "Experimental Clone remains disabled."},
        {"name": "Identities distinct", "ok": identities_distinct, "detail": "Selene, Lumen, and Azari are lineage references."},
    ]
    overall = "clear" if all(check["ok"] for check in checks) else "attention"
    return {
        "overall": overall,
        "checks": checks,
        "quarantine_count": quarantine_count,
        "latest_backup": latest_backup(db_path),
        "recent_events": recent_guardrails,
    }


def control_center_report(db_path: Path = DB_PATH, audit: bool = False) -> dict:
    state = get_state(db_path)
    agents = []
    alerts = [
        event for event in state["events"]
        if event["severity"] in {"high", "critical"} or event["drift_flag"]
    ][:12]
    for agent in state["agents"]:
        metric = state["metrics"].get(agent["agent_id"], {})
        tasks = [task for task in state["tasks"] if task["agent_id"] == agent["agent_id"]]
        active_task = next((task for task in tasks if task["status"] == "active"), None)
        handoff = next((item for item in state["handoffs"] if item["agent_id"] == agent["agent_id"]), None)
        events = [event for event in state["events"] if event["agent_id"] == agent["agent_id"]]
        outputs = [
            message for message in state["messages"]
            if message["recipient"] in {agent["agent_id"], "all"}
        ][:3]
        drift_events = [event for event in events if event["drift_flag"] or event["event_type"] == "drift_detected"]
        continuity_events = [event for event in events if event.get("continuity_anchor")]
        agents.append(
            {
                "agent_id": agent["agent_id"],
                "name": agent["name"],
                "role": agent["role"],
                "status": "disabled" if not agent["enabled"] else agent["status"],
                "current_task": active_task,
                "recent_outputs": outputs,
                "next_handoff": handoff,
                "drift_score": metric.get("drift_score", 0),
                "continuity_score": metric.get("continuity_score", 50),
                "stability": metric.get("identity_stability", "medium"),
                "observer_notes": {
                    "recent_events": events[:5],
                    "drift_events": drift_events[:5],
                    "continuity_anchors": continuity_events[:5],
                },
            }
        )
    observer = {
        "what_happened": state["events"][:10],
        "why_it_happened": [
            event for event in state["events"]
            if event.get("source_context") or event.get("influence_source") or event.get("notes")
        ][:10],
        "source_of_change": [
            event for event in state["events"]
            if event.get("source_context") or event["event_type"] in {"architecture_changed", "tool_used", "decision_made"}
        ][:10],
        "influence": [event for event in state["events"] if event.get("influence_source")][:10],
        "drift": [event for event in state["events"] if event["drift_flag"] or event["event_type"] == "drift_detected"][:10],
        "continuity": [event for event in state["events"] if event.get("continuity_anchor")][:10],
        "stability": {
            "guardrails": state["guardrails"]["overall"],
            "alert_count": len(alerts),
            "high_or_critical_count": len([event for event in alerts if event["severity"] in {"high", "critical"}]),
        },
    }
    report = {
        "generated_at": utc_now(),
        "prompt": "Okay everyone, report.",
        "summary": {
            "agent_count": len(state["agents"]),
            "active_tasks": len([task for task in state["tasks"] if task["status"] == "active"]),
            "open_handoffs": len([handoff for handoff in state["handoffs"] if handoff["status"] == "open"]),
            "alerts": len(alerts),
            "guardrails": state["guardrails"]["overall"],
        },
        "agents": agents,
        "alerts": alerts,
        "observer": observer,
        "continuity_packet": packet_preview(db_path)["markdown"],
    }
    if audit:
        add_observer_event(
            {
                "event_type": "tool_used",
                "event_summary": "Control Center report generated.",
                "source_context": report["prompt"],
                "confidence": "high",
                "severity": "medium" if not alerts else "high",
                "continuity_anchor": "control center report",
            },
            db_path,
        )
    return report


def health_status(db_path: Path = DB_PATH) -> dict:
    with connect(db_path) as conn:
        schema_version = conn.execute("PRAGMA user_version").fetchone()[0]
        agent_count = conn.execute("SELECT COUNT(*) FROM agents").fetchone()[0]
    with connect(observer_db_path(db_path)) as conn:
        event_count = conn.execute("SELECT COUNT(*) FROM observer_events").fetchone()[0]
    return {
        "app_version": APP_VERSION,
        "server": "ok",
        "database": "ok",
        "db_path": str(db_path),
        "foundation_databases": database_health(db_path),
        "schema_version": schema_version,
        "expected_schema_version": SCHEMA_VERSION,
        "agent_count": agent_count,
        "event_count": event_count,
        "recovery": recovery_status(db_path),
        "generated_at": utc_now(),
    }


def table_count(conn: sqlite3.Connection, table: str) -> int:
    return conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]


def db_user_version(path: Path) -> int | None:
    if not path.exists():
        return None
    with connect(path) as conn:
        return conn.execute("PRAGMA user_version").fetchone()[0]


def database_health(db_path: Path = DB_PATH) -> list[dict]:
    init_foundation_databases(db_path)
    health = []
    for name, path in database_paths(db_path).items():
        counts = {}
        status = "ok" if path.exists() else "missing"
        if path.exists():
            with connect(path) as conn:
                tables = [item["name"] for item in rows(conn, "SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name")]
                for table in tables:
                    counts[table] = table_count(conn, table)
                schema_version = conn.execute("PRAGMA user_version").fetchone()[0]
        else:
            schema_version = None
        health.append(
            {
                "name": name,
                "path": str(path),
                "status": status,
                "schema_version": schema_version,
                "record_counts": counts,
                "latest_backup": latest_backup(path),
            }
        )
    return health


def database_integrity(db_path: Path = DB_PATH) -> dict:
    init_foundation_databases(db_path)
    results = []
    for name, path in database_paths(db_path).items():
        if not path.exists():
            results.append({"name": name, "path": str(path), "status": "failed", "details": ["missing"]})
            continue
        try:
            with connect(path) as conn:
                details = [row["integrity_check"] for row in conn.execute("PRAGMA integrity_check").fetchall()]
                status = "ok" if details == ["ok"] else "failed"
                schema_version = conn.execute("PRAGMA user_version").fetchone()[0]
                tables = [item["name"] for item in rows(conn, "SELECT name FROM sqlite_master WHERE type = 'table'")]
            results.append(
                {
                    "name": name,
                    "path": str(path),
                    "status": status,
                    "details": details,
                    "schema_version": schema_version,
                    "table_count": len(tables),
                    "latest_backup": latest_backup(path),
                }
            )
        except sqlite3.DatabaseError as exc:
            results.append({"name": name, "path": str(path), "status": "failed", "details": [str(exc)]})
    overall = "ok" if all(item["status"] == "ok" for item in results) else "failed"
    return {"overall": overall, "checked_at": utc_now(), "databases": results}


def latest_recovery_bundle(db_path: Path = DB_PATH) -> str | None:
    bundle_dir = db_path.parent / "recovery_bundles"
    if not bundle_dir.exists():
        return None
    bundles = sorted(bundle_dir.glob("*.zip"), key=lambda path: path.stat().st_mtime, reverse=True)
    return str(bundles[0]) if bundles else None


def recovery_status(db_path: Path = DB_PATH) -> dict:
    integrity = database_integrity(db_path)
    missing = [item for item in integrity["databases"] if item["details"] == ["missing"]]
    failed = [item for item in integrity["databases"] if item["status"] != "ok"]
    return {
        "overall": "ok" if not failed else "attention",
        "missing_databases": missing,
        "failed_integrity_checks": failed,
        "latest_recovery_bundle": latest_recovery_bundle(db_path),
        "checked_at": integrity["checked_at"],
    }


def foundation_map(db_path: Path = DB_PATH) -> dict:
    return {
        "mission": "The Great Library is the civilization. Agents live inside the ecosystem.",
        "components": [
            {"name": "Library Core", "kind": "database", "path": str(library_db_path(db_path)), "purpose": "Approved shared knowledge and research references."},
            {"name": "Observer Database", "kind": "database", "path": str(observer_db_path(db_path)), "purpose": "Decisions, drift, lineage, influences, and event history."},
            {"name": "Quarantine Database", "kind": "database", "path": str(quarantine_db_path(db_path)), "purpose": "Unverified imports and candidate material before approval."},
            {"name": "Agent Vaults", "kind": "database-set", "path": str(agent_vault_dir(db_path)), "purpose": "Separate per-agent notes, boundaries, preferences, and memory candidates."},
            {"name": "Learning Layer", "kind": "per-agent proposal systems", "path": str(library_db_path(db_path)), "purpose": "Azari, Astra, Continuity, and Experimental learning systems. They propose only; user approval is required before Library changes."},
            {"name": "Neural Access Layer", "kind": "controlled-access", "path": str(library_db_path(db_path)), "purpose": "Logged Library search, retrieval, attribution, citation, and source tracking."},
            {"name": "Export / Continuity Systems", "kind": "system", "path": str(db_path), "purpose": "Reports, continuity packets, backups, and handoffs."},
        ],
        "guardrails": [
            "The Library is not an agent.",
            "Nothing enters Library Core directly from quarantine without explicit approval.",
            "Nothing enters an agent vault automatically.",
            "Experimental Clone remains inactive.",
        ],
    }


def schema_manifest(db_path: Path = DB_PATH) -> dict:
    init_foundation_databases(db_path)
    purpose_by_db = {
        "mission_control": "Control console registry, tasks, handoffs, messages, metrics, and UI state.",
        "library_core": "Approved shared knowledge, controlled Neural Access logs, knowledge upload requests, per-agent Learning systems, and Learning Layer proposals.",
        "observer": "Decisions, drift, lineage, influence, and event history.",
        "quarantine": "Unverified imports, candidate memories, and staged experimental information.",
    }
    manifest = {
        "app_version": APP_VERSION,
        "schema_version": SCHEMA_VERSION,
        "generated_at": utc_now(),
        "guardrails": foundation_map(db_path)["guardrails"],
        "databases": [],
    }
    for name, path in database_paths(db_path).items():
        with connect(path) as conn:
            tables = []
            for table in rows(conn, "SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name"):
                table_name = table["name"]
                columns = [column["name"] for column in conn.execute(f"PRAGMA table_info({table_name})").fetchall()]
                tables.append({"name": table_name, "columns": columns, "record_count": table_count(conn, table_name)})
            version = conn.execute("PRAGMA user_version").fetchone()[0]
        manifest["databases"].append(
            {
                "name": name,
                "path": str(path),
                "purpose": purpose_by_db.get(name, "Per-agent identity-separated vault database."),
                "schema_version": version,
                "tables": tables,
            }
        )
    return manifest


def schema_manifest_markdown(db_path: Path = DB_PATH) -> str:
    manifest = schema_manifest(db_path)
    lines = [
        "# Great Library Schema Manifest",
        "",
        f"App version: {manifest['app_version']}",
        f"Schema version: {manifest['schema_version']}",
        f"Generated: {manifest['generated_at']}",
        "",
        "## Guardrails",
    ]
    lines.extend(f"- {guardrail}" for guardrail in manifest["guardrails"])
    for database in manifest["databases"]:
        lines.extend(["", f"## {database['name']}", f"- Path: {database['path']}", f"- Purpose: {database['purpose']}", f"- Schema version: {database['schema_version']}", "", "### Tables"])
        for table in database["tables"]:
            lines.append(f"- {table['name']} ({table['record_count']} records): {', '.join(table['columns'])}")
    return "\n".join(lines).strip() + "\n"


def add_agent(data: dict, db_path: Path = DB_PATH) -> dict:
    now = utc_now()
    agent_id = data.get("agent_id") or slug(data["name"])
    aliases = data.get("aliases") or []
    if isinstance(aliases, str):
        aliases = [part.strip() for part in aliases.split(",") if part.strip()]
    with connect(db_path) as conn:
        conn.execute(
            """
            INSERT INTO agents (
                agent_id, name, role, status, version, canonical_identity, aliases_json,
                project_path, current_task, last_active, notes, enabled, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                agent_id,
                data["name"],
                data.get("role", "Experimental/support agent"),
                data.get("status", "standby"),
                data.get("version", "0.1-foundation"),
                data.get("canonical_identity", data["name"]),
                json.dumps(aliases),
                data.get("project_path"),
                data.get("current_task"),
                now,
                data.get("notes"),
                1 if data.get("enabled", True) else 0,
                now,
                now,
            ),
        )
        agent = decode_agent(row(conn, "SELECT * FROM agents WHERE agent_id = ?", (agent_id,)))
    init_agent_vault(agent, db_path)
    return agent


def update_agent(data: dict, db_path: Path = DB_PATH) -> dict:
    agent_id = data["agent_id"]
    now = utc_now()
    aliases = data.get("aliases") or []
    if isinstance(aliases, str):
        aliases = [part.strip() for part in aliases.split(",") if part.strip()]
    enabled = 1 if data.get("enabled", True) else 0
    status = data.get("status", "standby")
    if agent_id == "experimental-clone":
        enabled = 0
        status = "inactive"
    with connect(db_path) as conn:
        existing = row(conn, "SELECT * FROM agents WHERE agent_id = ?", (agent_id,))
        if not existing:
            raise ValueError("Agent not found")
        conn.execute(
            """
            UPDATE agents
            SET name = ?, role = ?, status = ?, version = ?, canonical_identity = ?,
                aliases_json = ?, project_path = ?, notes = ?, enabled = ?, updated_at = ?
            WHERE agent_id = ?
            """,
            (
                data.get("name", existing["name"]),
                data.get("role", existing["role"]),
                status,
                data.get("version", existing["version"]),
                data.get("canonical_identity", existing["canonical_identity"]),
                json.dumps(aliases),
                data.get("project_path"),
                data.get("notes"),
                enabled,
                now,
                agent_id,
            ),
        )
    add_observer_event(
        {
            "agent_id": agent_id,
            "event_type": "architecture_changed",
            "event_summary": f"Agent registry updated for {data.get('name', agent_id)}.",
            "confidence": "high",
            "continuity_anchor": "agent registry",
        },
        db_path,
    )
    with connect(db_path) as conn:
        agent = decode_agent(row(conn, "SELECT * FROM agents WHERE agent_id = ?", (agent_id,)))
    init_agent_vault(agent, db_path)
    return agent


def add_metrics(data: dict, db_path: Path = DB_PATH) -> dict:
    metric_id = new_id("metric")
    now = utc_now()
    with connect(db_path) as conn:
        conn.execute(
            """
            INSERT INTO metrics (
                metric_id, agent_id, recorded_at, identity_stability, anchor_retention,
                drift_score, continuity_score, source_trace_quality, novelty_score,
                conflict_score, notes
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                metric_id,
                data["agent_id"],
                now,
                data.get("identity_stability", "medium"),
                data.get("anchor_retention", "medium"),
                int(data.get("drift_score", 0)),
                int(data.get("continuity_score", 50)),
                data.get("source_trace_quality", "medium"),
                int(data.get("novelty_score", 0)),
                int(data.get("conflict_score", 0)),
                data.get("notes"),
            ),
        )
    add_observer_event(
        {
            "agent_id": data["agent_id"],
            "event_type": "decision_made",
            "event_summary": "Development metrics updated.",
            "confidence": "medium",
            "continuity_anchor": "metrics",
        },
        db_path,
    )
    with connect(db_path) as conn:
        return row(conn, "SELECT * FROM metrics WHERE metric_id = ?", (metric_id,))


def add_observer_event(data: dict, db_path: Path = DB_PATH) -> dict:
    event_type = data.get("event_type", "uncertainty_logged")
    if event_type not in EVENT_TYPES:
        event_type = "uncertainty_logged"
    severity = data.get("severity", "medium")
    if severity not in SEVERITIES:
        severity = "medium"
    event_id = new_id("evt")
    now = utc_now()
    with connect(observer_db_path(db_path)) as conn:
        conn.execute(
            """
            INSERT INTO observer_events (
                event_id, timestamp, agent_id, event_type, event_summary, source_context,
                influence_source, confidence, severity, drift_flag, continuity_anchor, related_project, notes
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                event_id,
                now,
                data.get("agent_id"),
                event_type,
                data["event_summary"],
                data.get("source_context"),
                data.get("influence_source"),
                data.get("confidence", "medium"),
                severity,
                1 if data.get("drift_flag") else 0,
                data.get("continuity_anchor"),
                data.get("related_project"),
                data.get("notes"),
            ),
        )
        created = row(conn, "SELECT * FROM observer_events WHERE event_id = ?", (event_id,))
    if data.get("agent_id"):
        with connect(db_path) as conn:
            conn.execute("UPDATE agents SET last_active = ?, updated_at = ? WHERE agent_id = ?", (now, now, data["agent_id"]))
    return created


def add_note(data: dict, db_path: Path = DB_PATH) -> dict:
    note_id = new_id("note")
    now = utc_now()
    with connect(db_path) as conn:
        conn.execute(
            "INSERT INTO notes (note_id, agent_id, body, created_at) VALUES (?, ?, ?, ?)",
            (note_id, data.get("agent_id"), data["body"], now),
        )
    add_observer_event(
        {
            "agent_id": data.get("agent_id"),
            "event_type": "anchor_reinforced",
            "event_summary": "Note added to handoff context.",
            "source_context": data["body"][:240],
            "confidence": "medium",
        },
        db_path,
    )
    with connect(db_path) as conn:
        return row(conn, "SELECT * FROM notes WHERE note_id = ?", (note_id,))


def create_task(data: dict, db_path: Path = DB_PATH) -> dict:
    task_id = new_id("task")
    now = utc_now()
    with connect(db_path) as conn:
        conn.execute(
            "INSERT INTO tasks (task_id, agent_id, title, status, handoff_context, created_at) VALUES (?, ?, ?, 'active', ?, ?)",
            (task_id, data["agent_id"], data["title"], data.get("handoff_context"), now),
        )
        conn.execute(
            "UPDATE agents SET current_task = ?, status = 'active', last_active = ?, updated_at = ? WHERE agent_id = ?",
            (data["title"], now, now, data["agent_id"]),
        )
    add_observer_event(
        {
            "agent_id": data["agent_id"],
            "event_type": "task_started",
            "event_summary": data["title"],
            "source_context": data.get("handoff_context"),
            "confidence": "high",
        },
        db_path,
    )
    with connect(db_path) as conn:
        return row(conn, "SELECT * FROM tasks WHERE task_id = ?", (task_id,))


def complete_task(data: dict, db_path: Path = DB_PATH) -> dict:
    now = utc_now()
    with connect(db_path) as conn:
        task = row(conn, "SELECT * FROM tasks WHERE task_id = ?", (data["task_id"],))
        if not task:
            raise ValueError("Task not found")
        conn.execute("UPDATE tasks SET status = 'complete', completed_at = ? WHERE task_id = ?", (now, data["task_id"]))
        conn.execute(
            "UPDATE agents SET status = 'standby', current_task = NULL, last_active = ?, updated_at = ? WHERE agent_id = ?",
            (now, now, task["agent_id"]),
        )
    add_observer_event(
        {
            "agent_id": task["agent_id"],
            "event_type": "task_completed",
            "event_summary": task["title"],
            "confidence": "high",
            "notes": data.get("notes"),
        },
        db_path,
    )
    with connect(db_path) as conn:
        return row(conn, "SELECT * FROM tasks WHERE task_id = ?", (data["task_id"],))


def create_handoff(data: dict, db_path: Path = DB_PATH) -> dict:
    handoff_id = new_id("handoff")
    now = utc_now()
    with connect(db_path) as conn:
        conn.execute(
            "INSERT INTO handoffs (handoff_id, agent_id, title, context, created_at) VALUES (?, ?, ?, ?, ?)",
            (handoff_id, data["agent_id"], data["title"], data["context"], now),
        )
    add_observer_event(
        {
            "agent_id": data["agent_id"],
            "event_type": "handoff_created",
            "event_summary": data["title"],
            "source_context": data["context"][:500],
            "confidence": "high",
            "continuity_anchor": "handoff context",
        },
        db_path,
    )
    with connect(db_path) as conn:
        return row(conn, "SELECT * FROM handoffs WHERE handoff_id = ?", (handoff_id,))


def add_quarantine_item(data: dict, db_path: Path = DB_PATH) -> dict:
    item_id = new_id("vault")
    now = utc_now()
    with connect(quarantine_db_path(db_path)) as conn:
        conn.execute(
            """
            INSERT INTO quarantine_items (
                item_id, source_file, source_type, extracted_text_or_summary,
                detected_entities_json, detected_attractors_json, speaker_origin,
                classification, risk_level, approved_for_use, use_mode, review_status, notes, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                item_id,
                data.get("source_file"),
                data.get("source_type"),
                data["extracted_text_or_summary"],
                json.dumps(data.get("detected_entities", [])),
                json.dumps(data.get("detected_attractors", [])),
                data.get("speaker_origin", "unknown"),
                data.get("classification", "unclassified"),
                data.get("risk_level", "medium"),
                1 if data.get("approved_for_use", False) else 0,
                data.get("use_mode", "reference_only"),
                data.get("review_status", "staged"),
                data.get("notes"),
                now,
            ),
        )
    add_observer_event(
        {
            "event_type": "archive_reference",
            "event_summary": "Quarantine item staged. No agent memory injection performed.",
            "source_context": data.get("source_file"),
            "confidence": "high",
            "severity": "high",
            "continuity_anchor": "quarantine vault",
        },
        db_path,
    )
    with connect(quarantine_db_path(db_path)) as conn:
        return row(conn, "SELECT * FROM quarantine_items WHERE item_id = ?", (item_id,))


def add_message(data: dict, db_path: Path = DB_PATH) -> dict:
    message_id = new_id("msg")
    now = utc_now()
    with connect(db_path) as conn:
        conn.execute(
            "INSERT INTO messages (message_id, recipient, body, created_at) VALUES (?, ?, ?, ?)",
            (message_id, data.get("recipient", "all"), data["body"], now),
        )
    add_observer_event(
        {
            "agent_id": None if data.get("recipient") == "all" else data.get("recipient"),
            "event_type": "decision_made",
            "event_summary": f"Message sent to {data.get('recipient', 'all')}.",
            "source_context": data["body"][:500],
            "confidence": "medium",
        },
        db_path,
    )
    with connect(db_path) as conn:
        return row(conn, "SELECT * FROM messages WHERE message_id = ?", (message_id,))


def parse_csv_or_list(value) -> list[str]:
    if isinstance(value, list):
        return [str(item).strip() for item in value if str(item).strip()]
    if isinstance(value, str):
        return [item.strip() for item in value.split(",") if item.strip()]
    return []


def list_library(params: dict[str, list[str]] | None = None, db_path: Path = DB_PATH) -> dict:
    params = params or {}
    query = (params.get("q", [""])[0] or "").strip().lower()
    status = params.get("status", [""])[0]
    category = params.get("category", [""])[0]
    with connect(library_db_path(db_path)) as conn:
        records = rows(conn, "SELECT * FROM knowledge_records ORDER BY updated_at DESC LIMIT 200")
    filtered = []
    for record in records:
        if status and record["status"] != status:
            continue
        if category and record["category"] != category:
            continue
        haystack = " ".join(str(record.get(key) or "") for key in ["title", "category", "summary", "source", "source_type", "notes"]).lower()
        if query and query not in haystack:
            continue
        record["tags"] = json.loads(record.pop("tags_json") or "[]")
        filtered.append(record)
    return {"count": len(filtered), "records": filtered}


def neural_search(data: dict, db_path: Path = DB_PATH) -> dict:
    access_type = data.get("access_type", "search")
    if access_type not in NEURAL_ACCESS_TYPES:
        access_type = "search"
    agent_id = data.get("agent_id", "continuity-agent")
    query = data["query"].strip()
    session_id = new_id("nas")
    now = utc_now()
    library = list_library({"q": [query], "status": [data.get("status", "approved") if data.get("approved_only", True) else ""]}, db_path)
    if not library["records"] and data.get("approved_only", True):
        library = list_library({"q": [query]}, db_path)
    with connect(library_db_path(db_path)) as conn:
        conn.execute(
            "INSERT INTO neural_access_sessions (session_id, agent_id, access_type, query, status, created_at, notes) VALUES (?, ?, ?, ?, 'logged', ?, ?)",
            (session_id, agent_id, access_type, query, now, data.get("notes")),
        )
        stored_results = []
        for index, record in enumerate(library["records"][:20]):
            result_id = new_id("nar")
            citation = record.get("source") or record["title"]
            conn.execute(
                """
                INSERT INTO neural_access_results (
                    result_id, session_id, record_id, title, summary, source, citation,
                    attribution, relevance_score, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    result_id,
                    session_id,
                    record["record_id"],
                    record["title"],
                    record["summary"],
                    record.get("source"),
                    citation,
                    f"Library Core record {record['record_id']}",
                    max(100 - index * 5, 1),
                    now,
                ),
            )
            stored_results.append(row(conn, "SELECT * FROM neural_access_results WHERE result_id = ?", (result_id,)))
        session = row(conn, "SELECT * FROM neural_access_sessions WHERE session_id = ?", (session_id,))
    add_observer_event(
        {
            "agent_id": agent_id,
            "event_type": "tool_used",
            "event_summary": f"Neural Access {access_type} logged.",
            "source_context": query,
            "confidence": "medium",
            "severity": "medium",
            "continuity_anchor": "neural access",
        },
        db_path,
    )
    return {"session": session, "results": stored_results}


def list_neural_access(params: dict[str, list[str]] | None = None, db_path: Path = DB_PATH) -> dict:
    params = params or {}
    agent_id = params.get("agent_id", [""])[0]
    with connect(library_db_path(db_path)) as conn:
        sessions = rows(conn, "SELECT * FROM neural_access_sessions ORDER BY created_at DESC LIMIT 80")
        results = rows(conn, "SELECT * FROM neural_access_results ORDER BY created_at DESC LIMIT 200")
    if agent_id:
        sessions = [session for session in sessions if session["agent_id"] == agent_id]
        session_ids = {session["session_id"] for session in sessions}
        results = [result for result in results if result["session_id"] in session_ids]
    return {"sessions": sessions, "results": results}


def create_knowledge_upload_request(data: dict, db_path: Path = DB_PATH) -> dict:
    upload_id = new_id("upload")
    now = utc_now()
    with connect(library_db_path(db_path)) as conn:
        conn.execute(
            """
            INSERT INTO knowledge_upload_requests (
                upload_id, agent_id, title, summary, source, source_type, attribution,
                citation, status, created_at, notes
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'proposed', ?, ?)
            """,
            (
                upload_id,
                data.get("agent_id", "continuity-agent"),
                data["title"],
                data["summary"],
                data.get("source"),
                data.get("source_type"),
                data.get("attribution"),
                data.get("citation"),
                now,
                data.get("notes"),
            ),
        )
        upload = row(conn, "SELECT * FROM knowledge_upload_requests WHERE upload_id = ?", (upload_id,))
    add_observer_event(
        {
            "agent_id": upload["agent_id"],
            "event_type": "decision_made",
            "event_summary": f"Knowledge upload proposed: {upload['title']}",
            "source_context": upload["summary"][:500],
            "confidence": "medium",
            "severity": "medium",
            "continuity_anchor": "knowledge upload proposal",
        },
        db_path,
    )
    return upload


def review_knowledge_upload(upload_id: str, data: dict, db_path: Path = DB_PATH) -> dict:
    status = data.get("status", "approved")
    if status not in LEARNING_PROPOSAL_STATUSES:
        status = "approved"
    now = utc_now()
    created_record = None
    with connect(library_db_path(db_path)) as conn:
        upload = row(conn, "SELECT * FROM knowledge_upload_requests WHERE upload_id = ?", (upload_id,))
        if not upload:
            raise ValueError("Knowledge upload request not found")
        conn.execute(
            "UPDATE knowledge_upload_requests SET status = ?, reviewed_at = ?, notes = ? WHERE upload_id = ?",
            (status, now, data.get("notes", upload.get("notes")), upload_id),
        )
        updated = row(conn, "SELECT * FROM knowledge_upload_requests WHERE upload_id = ?", (upload_id,))
    if status == "applied":
        created_record = add_library_record(
            {
                "title": data.get("title") or updated["title"],
                "category": data.get("category", "agent-upload"),
                "summary": updated["summary"],
                "source": updated["source"],
                "source_type": updated["source_type"],
                "status": data.get("library_status", "draft"),
                "confidence": data.get("confidence", "medium"),
                "tags": data.get("tags", ["neural-access", "approved-upload"]),
                "notes": f"Promoted from knowledge upload request {upload_id}. Attribution: {updated.get('attribution') or 'not specified'}. Citation: {updated.get('citation') or 'not specified'}.",
            },
            db_path,
        )
    add_observer_event(
        {
            "agent_id": updated["agent_id"],
            "event_type": "decision_made",
            "event_summary": f"Knowledge upload reviewed: {status}.",
            "source_context": updated["title"],
            "confidence": "high",
            "severity": "medium" if status in {"approved", "applied"} else "high",
            "continuity_anchor": "knowledge upload approval",
            "notes": "Library record created only for applied uploads." if created_record else None,
        },
        db_path,
    )
    return {"upload": updated, "library_record": created_record}


def list_learning(params: dict[str, list[str]] | None = None, db_path: Path = DB_PATH) -> dict:
    params = params or {}
    agent_id = params.get("agent_id", [""])[0]
    status = params.get("status", [""])[0]
    with connect(library_db_path(db_path)) as conn:
        systems = rows(conn, "SELECT * FROM learning_systems ORDER BY name")
        proposals = rows(conn, "SELECT * FROM learning_proposals ORDER BY created_at DESC LIMIT 100")
        uploads = rows(conn, "SELECT * FROM knowledge_upload_requests ORDER BY created_at DESC LIMIT 100")
    if agent_id:
        systems = [item for item in systems if item["agent_id"] == agent_id]
        proposals = [item for item in proposals if item["agent_id"] == agent_id]
        uploads = [item for item in uploads if item["agent_id"] == agent_id]
    if status:
        proposals = [item for item in proposals if item["status"] == status]
        uploads = [item for item in uploads if item["status"] == status]
    return {"systems": systems, "proposals": proposals, "upload_requests": uploads}


def create_learning_proposal(data: dict, db_path: Path = DB_PATH) -> dict:
    proposal_id = new_id("learn")
    now = utc_now()
    agent_id = data.get("agent_id", "continuity-agent")
    with connect(library_db_path(db_path)) as conn:
        system = row(conn, "SELECT * FROM learning_systems WHERE agent_id = ?", (agent_id,))
        if system and system["status"] in {"locked", "disabled"}:
            raise ValueError(f"{system['name']} is {system['status']} and cannot accept proposals.")
        conn.execute(
            """
            INSERT INTO learning_proposals (
                proposal_id, agent_id, title, proposal_type, summary, evidence,
                proposed_action, status, created_at, notes
            ) VALUES (?, ?, ?, ?, ?, ?, ?, 'proposed', ?, ?)
            """,
            (
                proposal_id,
                agent_id,
                data["title"],
                data.get("proposal_type", "learning"),
                data["summary"],
                data.get("evidence"),
                data.get("proposed_action"),
                now,
                data.get("notes"),
            ),
        )
        proposal = row(conn, "SELECT * FROM learning_proposals WHERE proposal_id = ?", (proposal_id,))
    add_observer_event(
        {
            "agent_id": proposal["agent_id"],
            "event_type": "decision_made",
            "event_summary": f"Learning proposal created: {proposal['title']}",
            "source_context": proposal["summary"][:500],
            "confidence": "medium",
            "severity": "medium",
            "continuity_anchor": "learning proposal",
        },
        db_path,
    )
    return proposal


def review_learning_proposal(proposal_id: str, data: dict, db_path: Path = DB_PATH) -> dict:
    status = data.get("status", "approved")
    if status not in LEARNING_PROPOSAL_STATUSES:
        status = "approved"
    now = utc_now()
    with connect(library_db_path(db_path)) as conn:
        proposal = row(conn, "SELECT * FROM learning_proposals WHERE proposal_id = ?", (proposal_id,))
        if not proposal:
            raise ValueError("Learning proposal not found")
        conn.execute(
            "UPDATE learning_proposals SET status = ?, reviewed_at = ?, notes = ? WHERE proposal_id = ?",
            (status, now, data.get("notes", proposal.get("notes")), proposal_id),
        )
        updated = row(conn, "SELECT * FROM learning_proposals WHERE proposal_id = ?", (proposal_id,))
    add_observer_event(
        {
            "agent_id": updated["agent_id"],
            "event_type": "decision_made",
            "event_summary": f"Learning proposal reviewed: {status}.",
            "source_context": updated["title"],
            "confidence": "high",
            "severity": "medium" if status == "approved" else "high",
            "continuity_anchor": "learning approval",
        },
        db_path,
    )
    return updated


def add_library_record(data: dict, db_path: Path = DB_PATH) -> dict:
    status = data.get("status", "draft")
    if status not in LIBRARY_STATUSES:
        status = "draft"
    now = utc_now()
    record_id = new_id("lib")
    tags = parse_csv_or_list(data.get("tags", []))
    with connect(library_db_path(db_path)) as conn:
        conn.execute(
            """
            INSERT INTO knowledge_records (
                record_id, title, category, summary, source, source_type, status,
                confidence, tags_json, created_at, updated_at, notes
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                record_id,
                data["title"],
                data.get("category", "notes"),
                data["summary"],
                data.get("source"),
                data.get("source_type"),
                status,
                data.get("confidence", "medium"),
                json.dumps(tags),
                now,
                now,
                data.get("notes"),
            ),
        )
        record = row(conn, "SELECT * FROM knowledge_records WHERE record_id = ?", (record_id,))
    add_observer_event(
        {
            "event_type": "decision_made",
            "event_summary": f"Library Core record created: {data['title']}",
            "confidence": "medium",
            "severity": "medium",
            "continuity_anchor": "library core",
        },
        db_path,
    )
    record["tags"] = json.loads(record.pop("tags_json") or "[]")
    return record


def review_quarantine_item(item_id: str, data: dict, db_path: Path = DB_PATH) -> dict:
    review_status = data.get("review_status", "reviewed")
    if review_status not in QUARANTINE_REVIEW_STATUSES:
        review_status = "reviewed"
    now = utc_now()
    with connect(quarantine_db_path(db_path)) as conn:
        item = row(conn, "SELECT * FROM quarantine_items WHERE item_id = ?", (item_id,))
        if not item:
            raise ValueError("Quarantine item not found")
        approved = 1 if review_status == "approved_for_library" else 0
        use_mode = "reference_only" if review_status == "approved_for_library" else item["use_mode"]
        conn.execute(
            """
            UPDATE quarantine_items
            SET review_status = ?, approved_for_use = ?, use_mode = ?, reviewed_at = ?, reviewed_by = ?, notes = ?
            WHERE item_id = ?
            """,
            (review_status, approved, use_mode, now, data.get("reviewed_by", "Aleks"), data.get("notes", item.get("notes")), item_id),
        )
        updated = row(conn, "SELECT * FROM quarantine_items WHERE item_id = ?", (item_id,))
    add_observer_event(
        {
            "event_type": "decision_made",
            "event_summary": f"Quarantine item reviewed: {review_status}.",
            "source_context": item.get("source_file") or item["extracted_text_or_summary"][:240],
            "confidence": "high",
            "severity": "medium" if review_status != "rejected" else "high",
            "continuity_anchor": "quarantine review",
        },
        db_path,
    )
    return updated


def promote_quarantine_to_library(item_id: str, data: dict, db_path: Path = DB_PATH) -> dict:
    with connect(quarantine_db_path(db_path)) as conn:
        item = row(conn, "SELECT * FROM quarantine_items WHERE item_id = ?", (item_id,))
        if not item:
            raise ValueError("Quarantine item not found")
        if item["review_status"] != "approved_for_library":
            raise ValueError("Quarantine item must be approved_for_library before promotion")
    record = add_library_record(
        {
            "title": data.get("title") or item.get("source_file") or "Promoted quarantine reference",
            "category": data.get("category", item.get("classification") or "reference"),
            "summary": data.get("summary") or item["extracted_text_or_summary"],
            "source": data.get("source") or item.get("source_file"),
            "source_type": data.get("source_type") or item.get("source_type"),
            "status": data.get("status", "draft"),
            "confidence": data.get("confidence", "medium"),
            "tags": data.get("tags", []),
            "notes": data.get("notes") or "Promoted from approved quarantine item.",
        },
        db_path,
    )
    with connect(quarantine_db_path(db_path)) as conn:
        conn.execute("UPDATE quarantine_items SET promoted_library_record_id = ? WHERE item_id = ?", (record["record_id"], item_id))
    add_observer_event(
        {
            "event_type": "decision_made",
            "event_summary": f"Quarantine item promoted to Library Core: {record['title']}",
            "source_context": item["extracted_text_or_summary"][:500],
            "confidence": "high",
            "severity": "medium",
            "continuity_anchor": "library approval workflow",
        },
        db_path,
    )
    return record


def vault_status(db_path: Path = DB_PATH) -> dict:
    init_agent_vaults(db_path)
    vaults = []
    with connect(db_path) as conn:
        agents = [decode_agent(agent) for agent in rows(conn, "SELECT * FROM agents ORDER BY enabled DESC, name")]
    for agent in agents:
        path = agent_vault_path(agent["agent_id"], db_path)
        with connect(path) as conn:
            info = row(conn, "SELECT * FROM vault_info WHERE agent_id = ?", (agent["agent_id"],))
            counts = {
                "local_notes": table_count(conn, "local_notes"),
                "preferences": table_count(conn, "preferences"),
                "boundaries": table_count(conn, "boundaries"),
                "memory_candidates": table_count(conn, "memory_candidates"),
                "vault_events": table_count(conn, "vault_events"),
            }
        vaults.append({"agent": agent, "path": str(path), "info": info, "record_counts": counts})
    return {"count": len(vaults), "vaults": vaults}


def vault_detail(agent_id: str, db_path: Path = DB_PATH) -> dict:
    path = agent_vault_path(agent_id, db_path)
    if not path.exists():
        raise ValueError("Vault not found")
    with connect(path) as conn:
        info = row(conn, "SELECT * FROM vault_info WHERE agent_id = ?", (agent_id,))
        if not info:
            raise ValueError("Vault not found")
        return {
            "path": str(path),
            "info": info,
            "local_notes": rows(conn, "SELECT * FROM local_notes ORDER BY created_at DESC LIMIT 80"),
            "preferences": rows(conn, "SELECT * FROM preferences ORDER BY created_at DESC LIMIT 80"),
            "boundaries": rows(conn, "SELECT * FROM boundaries ORDER BY created_at DESC LIMIT 80"),
            "memory_candidates": rows(conn, "SELECT * FROM memory_candidates ORDER BY created_at DESC LIMIT 80"),
            "vault_events": rows(conn, "SELECT * FROM vault_events ORDER BY created_at DESC LIMIT 80"),
        }


def add_vault_note(agent_id: str, data: dict, db_path: Path = DB_PATH) -> dict:
    detail = vault_detail(agent_id, db_path)
    info = detail["info"]
    if info["locked"]:
        raise ValueError("Vault is locked")
    note_id = new_id("vnote")
    event_id = new_id("vevt")
    now = utc_now()
    path = agent_vault_path(agent_id, db_path)
    with connect(path) as conn:
        conn.execute(
            "INSERT INTO local_notes (note_id, agent_id, body, created_at) VALUES (?, ?, ?, ?)",
            (note_id, agent_id, data["body"], now),
        )
        conn.execute(
            "INSERT INTO vault_events (event_id, agent_id, event_type, event_summary, created_at, notes) VALUES (?, ?, ?, ?, ?, ?)",
            (event_id, agent_id, "vault_note_added", "Vault note added.", now, data["body"][:500]),
        )
        note = row(conn, "SELECT * FROM local_notes WHERE note_id = ?", (note_id,))
    add_observer_event(
        {
            "agent_id": agent_id,
            "event_type": "anchor_reinforced",
            "event_summary": "Agent vault note added.",
            "source_context": data["body"][:500],
            "confidence": "medium",
            "severity": "medium",
            "continuity_anchor": "agent vault",
        },
        db_path,
    )
    return note


def add_vault_boundary(agent_id: str, data: dict, db_path: Path = DB_PATH) -> dict:
    detail = vault_detail(agent_id, db_path)
    info = detail["info"]
    if info["locked"]:
        raise ValueError("Vault is locked")
    severity = data.get("severity", "medium")
    if severity not in SEVERITIES:
        severity = "medium"
    boundary_id = new_id("boundary")
    event_id = new_id("vevt")
    now = utc_now()
    path = agent_vault_path(agent_id, db_path)
    with connect(path) as conn:
        conn.execute(
            "INSERT INTO boundaries (boundary_id, agent_id, body, severity, created_at) VALUES (?, ?, ?, ?, ?)",
            (boundary_id, agent_id, data["body"], severity, now),
        )
        conn.execute(
            "INSERT INTO vault_events (event_id, agent_id, event_type, event_summary, created_at, notes) VALUES (?, ?, ?, ?, ?, ?)",
            (event_id, agent_id, "vault_boundary_added", "Vault boundary added.", now, data["body"][:500]),
        )
        boundary = row(conn, "SELECT * FROM boundaries WHERE boundary_id = ?", (boundary_id,))
    add_observer_event(
        {
            "agent_id": agent_id,
            "event_type": "anchor_reinforced",
            "event_summary": "Agent vault boundary added.",
            "source_context": data["body"][:500],
            "confidence": "high",
            "severity": severity,
            "continuity_anchor": "agent vault boundary",
        },
        db_path,
    )
    return boundary


def backup_all_databases(data: dict | None = None, db_path: Path = DB_PATH) -> dict:
    init_db(db_path)
    backups = []
    for name, path in database_paths(db_path).items():
        backup = backup_database(path)
        backups.append({"name": name, "path": str(path), "backup_path": str(backup) if backup else None, "created": bool(backup)})
    add_observer_event(
        {
            "event_type": "tool_used",
            "event_summary": "All foundation databases backed up.",
            "confidence": "high",
            "severity": "medium",
            "continuity_anchor": "backup-all",
        },
        db_path,
    )
    return {"created_at": utc_now(), "backups": backups}


def create_recovery_bundle(data: dict | None = None, db_path: Path = DB_PATH) -> dict:
    init_db(db_path)
    bundle_dir = db_path.parent / "recovery_bundles"
    bundle_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    bundle_path = bundle_dir / f"great-library-recovery-{stamp}.zip"
    manifest_text = schema_manifest_markdown(db_path)
    continuity_text = markdown_report("daily-snapshot", db_path)
    with zipfile.ZipFile(bundle_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, path in database_paths(db_path).items():
            if path.exists():
                archive.write(path, f"data/{path.relative_to(db_path.parent)}")
        for source in [ROOT / "README.md", ROOT / "CHANGELOG.md"]:
            if source.exists():
                archive.write(source, source.name)
        archive.writestr("schema-manifest.md", manifest_text)
        archive.writestr("continuity-snapshot.md", continuity_text)
    add_observer_event(
        {
            "event_type": "tool_used",
            "event_summary": "Recovery bundle created.",
            "source_context": str(bundle_path),
            "confidence": "high",
            "severity": "medium",
            "continuity_anchor": "recovery bundle",
        },
        db_path,
    )
    return {"created": True, "bundle_path": str(bundle_path), "created_at": utc_now()}


def packet_preview(db_path: Path = DB_PATH) -> dict:
    markdown = markdown_report("continuity-packet", db_path)
    state = get_state(db_path)
    unresolved = [
        event
        for event in state["events"]
        if event["event_type"] in {"uncertainty_logged", "drift_detected"} or event["severity"] in {"high", "critical"}
    ][:10]
    return {
        "kind": "continuity-packet",
        "markdown": markdown,
        "unresolved_questions": unresolved,
        "generated_at": utc_now(),
    }


def full_json_export(db_path: Path = DB_PATH) -> dict:
    return {
        "generated_at": utc_now(),
        "schema_version": SCHEMA_VERSION,
        "state": get_state(db_path),
    }


def daily_snapshot(db_path: Path = DB_PATH) -> str:
    sections = [
        markdown_report("continuity-packet", db_path),
        markdown_report("observer-summary", db_path),
        markdown_report("attractor-map", db_path),
        markdown_report("drift-report", db_path),
    ]
    return "\n\n---\n\n".join(section.strip() for section in sections) + "\n"


def search_records(params: dict[str, list[str]], db_path: Path = DB_PATH) -> dict:
    query = (params.get("q", [""])[0] or "").strip().lower()
    agent_id = params.get("agent_id", [""])[0]
    event_type = params.get("event_type", [""])[0]
    severity = params.get("severity", [""])[0]
    drift = params.get("drift", [""])[0]
    date_from = params.get("date_from", [""])[0]
    date_to = params.get("date_to", [""])[0]
    state = get_state(db_path)

    def text_match(*values) -> bool:
        if not query:
            return True
        return query in " ".join(str(value or "") for value in values).lower()

    def date_match(value: str) -> bool:
        if date_from and value[:10] < date_from:
            return False
        if date_to and value[:10] > date_to:
            return False
        return True

    results = []
    for event in state["events"]:
        if agent_id and event["agent_id"] != agent_id:
            continue
        if event_type and event["event_type"] != event_type:
            continue
        if severity and event["severity"] != severity:
            continue
        if drift and str(event["drift_flag"]) != drift:
            continue
        if not date_match(event["timestamp"]):
            continue
        if text_match(event["event_summary"], event["source_context"], event["notes"], event["continuity_anchor"]):
            results.append({"kind": "observer_event", "title": event["event_summary"], "body": event.get("notes"), "at": event["timestamp"], "record": event})
    for message in state["messages"]:
        if agent_id and message["recipient"] not in {agent_id, "all"}:
            continue
        if not date_match(message["created_at"]):
            continue
        if text_match(message["body"], message["recipient"]):
            results.append({"kind": "message", "title": f"Message to {message['recipient']}", "body": message["body"], "at": message["created_at"], "record": message})
    for note in state["notes"]:
        if agent_id and note["agent_id"] != agent_id:
            continue
        if not date_match(note["created_at"]):
            continue
        if text_match(note["body"]):
            results.append({"kind": "note", "title": "Context note", "body": note["body"], "at": note["created_at"], "record": note})
    for task in state["tasks"]:
        if agent_id and task["agent_id"] != agent_id:
            continue
        if not date_match(task["created_at"]):
            continue
        if text_match(task["title"], task["handoff_context"], task["status"]):
            results.append({"kind": "task", "title": task["title"], "body": task["handoff_context"], "at": task["created_at"], "record": task})
    for handoff in state["handoffs"]:
        if agent_id and handoff["agent_id"] != agent_id:
            continue
        if not date_match(handoff["created_at"]):
            continue
        if text_match(handoff["title"], handoff["context"], handoff["status"]):
            results.append({"kind": "handoff", "title": handoff["title"], "body": handoff["context"], "at": handoff["created_at"], "record": handoff})
    for item in state["quarantine"]:
        if not date_match(item["created_at"]):
            continue
        if text_match(item["source_file"], item["extracted_text_or_summary"], item["speaker_origin"], item["classification"], item["risk_level"]):
            results.append({"kind": "quarantine", "title": item["source_file"] or "Staged item", "body": item["extracted_text_or_summary"], "at": item["created_at"], "record": item})
    results.sort(key=lambda item: item["at"], reverse=True)
    return {"query": query, "count": len(results), "results": results[:100]}


def markdown_report(kind: str, db_path: Path = DB_PATH) -> str:
    state = get_state(db_path)
    generated = utc_now()
    lines = [f"# Agent Mission Control {kind.replace('-', ' ').title()}", "", f"Generated: {generated}", ""]
    if kind in {"agent-status", "continuity-packet"}:
        lines.append("## Agents")
        for agent in state["agents"]:
            metric = state["metrics"].get(agent["agent_id"], {})
            lines.extend(
                [
                    f"### {agent['name']}",
                    f"- Role: {agent['role']}",
                    f"- Status: {agent['status']}",
                    f"- Enabled: {agent['enabled']}",
                    f"- Canonical identity: {agent['canonical_identity']}",
                    f"- Aliases: {', '.join(agent['aliases']) if agent['aliases'] else 'None'}",
                    f"- Current task: {agent.get('current_task') or 'None'}",
                    f"- Drift score: {metric.get('drift_score', 'n/a')}",
                    f"- Continuity score: {metric.get('continuity_score', 'n/a')}",
                    "",
                ]
            )
    if kind in {"observer-summary", "continuity-packet", "drift-report"}:
        lines.append("## Recent Observer Events")
        for event in state["events"][:30]:
            drift = " [DRIFT]" if event["drift_flag"] else ""
            lines.append(f"- {event['timestamp']} `{event['event_type']}` `{event['severity']}`{drift}: {event['event_summary']}")
        lines.append("")
    if kind == "attractor-map":
        lines.append("## Attractors")
        for attractor in state["attractors"]:
            lines.append(f"- {attractor['name']} ({attractor['category']})")
        lines.append("")
    if kind == "drift-report":
        lines.append("## Drift Notes")
        lines.append("No deep AI drift analysis is active yet. Scores are placeholder hooks for later evaluation.")
        lines.append("")
    if kind == "continuity-packet":
        lines.append("## Active Tasks")
        for task in [task for task in state["tasks"] if task["status"] == "active"][:20]:
            lines.append(f"- {task['created_at']} {task['title']}: {task.get('handoff_context') or 'No context'}")
        lines.append("")
        lines.append("## Handoffs")
        for handoff in state["handoffs"][:20]:
            lines.append(f"- {handoff['created_at']} {handoff['title']}: {handoff['context']}")
        lines.append("")
        lines.append("## Unresolved Questions")
        unresolved = [
            event for event in state["events"] if event["event_type"] in {"uncertainty_logged", "drift_detected"} or event["severity"] in {"high", "critical"}
        ][:10]
        if unresolved:
            for event in unresolved:
                lines.append(f"- {event['timestamp']} {event['event_summary']}")
        else:
            lines.append("- None recorded.")
        lines.append("")
        lines.append("## Guardrails")
        lines.extend(
            [
                "- Archive data remains untouched.",
                "- Raw archive is not injected into Azari.",
                "- Selene, Lumen, and Azari are tracked as distinct reference entities.",
                "- Experimental clone remains inactive and isolated.",
            ]
        )
    if kind == "control-center":
        report = control_center_report(db_path)
        lines.append("## Summary")
        for key, value in report["summary"].items():
            lines.append(f"- {key.replace('_', ' ').title()}: {value}")
        lines.append("")
        lines.append("## Agent Reports")
        for agent in report["agents"]:
            task = agent["current_task"]["title"] if agent["current_task"] else "Standing by"
            handoff = agent["next_handoff"]["title"] if agent["next_handoff"] else "None queued"
            lines.extend(
                [
                    f"### {agent['name']}",
                    f"- Status: {agent['status']}",
                    f"- Current task: {task}",
                    f"- Next handoff: {handoff}",
                    f"- Drift / Continuity: {agent['drift_score']} / {agent['continuity_score']}",
                    f"- Stability: {agent['stability']}",
                    "",
                ]
            )
        lines.append("## Alerts")
        if report["alerts"]:
            for alert in report["alerts"]:
                lines.append(f"- {alert['timestamp']} `{alert['severity']}` {alert['event_summary']}")
        else:
            lines.append("- No high severity or drift alerts.")
        lines.append("")
        lines.append("## Observer System")
        lines.append("- Tracks what happened, why it happened, source of change, influence, drift, continuity, and stability.")
        lines.append("- Purpose: prevent telephone-game effects while preserving lineage and history.")
    if kind == "daily-snapshot":
        return daily_snapshot(db_path)
    return "\n".join(lines).strip() + "\n"


def create_backup_response(data: dict | None = None, db_path: Path = DB_PATH) -> dict:
    init_db(db_path)
    backup = backup_database(db_path)
    add_observer_event(
        {
            "event_type": "tool_used",
            "event_summary": "Mission control database backup created.",
            "source_context": str(backup) if backup else None,
            "confidence": "high",
            "severity": "medium",
            "continuity_anchor": "database backup",
        },
        db_path,
    )
    return {"created": bool(backup), "backup_path": str(backup) if backup else None, "created_at": utc_now()}


class MissionControlHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(PUBLIC_DIR), **kwargs)

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/api/state":
            self.send_json(get_state())
            return
        if parsed.path == "/api/health":
            self.send_json(health_status())
            return
        if parsed.path == "/api/foundation":
            self.send_json(foundation_map())
            return
        if parsed.path == "/api/databases/health":
            self.send_json({"databases": database_health()})
            return
        if parsed.path == "/api/databases/integrity":
            self.send_json(database_integrity())
            return
        if parsed.path == "/api/schema-manifest":
            self.send_json(schema_manifest())
            return
        if parsed.path == "/api/library":
            self.send_json(list_library(parse_qs(parsed.query)))
            return
        if parsed.path == "/api/neural-access":
            self.send_json(list_neural_access(parse_qs(parsed.query)))
            return
        if parsed.path == "/api/learning":
            self.send_json(list_learning(parse_qs(parsed.query)))
            return
        if parsed.path == "/api/vaults":
            self.send_json(vault_status())
            return
        if parsed.path.startswith("/api/vaults/"):
            agent_id = parsed.path.removeprefix("/api/vaults/").strip("/")
            self.send_json(vault_detail(agent_id))
            return
        if parsed.path == "/api/guardrails":
            self.send_json(guardrail_status())
            return
        if parsed.path == "/api/packet-preview":
            self.send_json(packet_preview())
            return
        if parsed.path == "/api/control-center/report":
            self.send_json(control_center_report())
            return
        if parsed.path == "/api/search":
            self.send_json(search_records(parse_qs(parsed.query)))
            return
        if parsed.path == "/api/export-json":
            self.send_json(full_json_export())
            return
        if parsed.path == "/api/export":
            kind = parse_qs(parsed.query).get("kind", ["continuity-packet"])[0]
            filename = "mission-control-daily-snapshot.md" if kind == "daily-snapshot" else "mission-control-export.md"
            if kind == "schema-manifest":
                self.send_text(schema_manifest_markdown(), "text/markdown", "great-library-schema-manifest.md")
                return
            self.send_text(markdown_report(kind), "text/markdown", filename)
            return
        return super().do_GET()

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        try:
            data = self.read_json()
            routes = {
                "/api/agents": add_agent,
                "/api/agents/update": update_agent,
                "/api/events": add_observer_event,
                "/api/metrics": add_metrics,
                "/api/notes": add_note,
                "/api/tasks": create_task,
                "/api/tasks/complete": complete_task,
                "/api/handoffs": create_handoff,
                "/api/quarantine": add_quarantine_item,
                "/api/messages": add_message,
                "/api/backup": create_backup_response,
                "/api/databases/backup-all": backup_all_databases,
                "/api/recovery-bundle": create_recovery_bundle,
                "/api/library": add_library_record,
                "/api/neural-access/search": neural_search,
                "/api/neural-access/uploads": create_knowledge_upload_request,
                "/api/learning/proposals": create_learning_proposal,
                "/api/control-center/report": lambda _data: control_center_report(audit=True),
            }
            if parsed.path.startswith("/api/neural-access/uploads/") and parsed.path.endswith("/review"):
                upload_id = parsed.path.removeprefix("/api/neural-access/uploads/").removesuffix("/review").strip("/")
                self.send_json(review_knowledge_upload(upload_id, data))
                return
            if parsed.path.startswith("/api/learning/proposals/") and parsed.path.endswith("/review"):
                proposal_id = parsed.path.removeprefix("/api/learning/proposals/").removesuffix("/review").strip("/")
                self.send_json(review_learning_proposal(proposal_id, data))
                return
            if parsed.path.startswith("/api/vaults/") and parsed.path.endswith("/notes"):
                agent_id = parsed.path.removeprefix("/api/vaults/").removesuffix("/notes").strip("/")
                self.send_json(add_vault_note(agent_id, data))
                return
            if parsed.path.startswith("/api/vaults/") and parsed.path.endswith("/boundaries"):
                agent_id = parsed.path.removeprefix("/api/vaults/").removesuffix("/boundaries").strip("/")
                self.send_json(add_vault_boundary(agent_id, data))
                return
            if parsed.path.startswith("/api/quarantine/") and parsed.path.endswith("/review"):
                item_id = parsed.path.removeprefix("/api/quarantine/").removesuffix("/review").strip("/")
                self.send_json(review_quarantine_item(item_id, data))
                return
            if parsed.path.startswith("/api/quarantine/") and parsed.path.endswith("/promote-library"):
                item_id = parsed.path.removeprefix("/api/quarantine/").removesuffix("/promote-library").strip("/")
                self.send_json(promote_quarantine_to_library(item_id, data))
                return
            if parsed.path not in routes:
                self.send_error(404)
                return
            self.send_json(routes[parsed.path](data))
        except Exception as exc:
            self.send_json({"error": str(exc)}, status=400)

    def read_json(self) -> dict:
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length).decode("utf-8")
        return json.loads(raw or "{}")

    def send_json(self, payload: dict | list, status: int = 200) -> None:
        body = json.dumps(payload, indent=2).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def send_text(self, payload: str, content_type: str, filename: str = "mission-control-export.md") -> None:
        body = payload.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", f"{content_type}; charset=utf-8")
        self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def main() -> None:
    setup_runtime_logging()
    backup = backup_database()
    init_db()
    if backup:
        print(f"Database backup created: {backup}")
    port = int(os.environ.get("PORT", "8765"))
    url = f"http://127.0.0.1:{port}"
    try:
        server = ThreadingHTTPServer(("127.0.0.1", port), MissionControlHandler)
    except OSError as exc:
        print(f"Could not start Agent Mission Control on {url}: {exc}")
        print("If it is already running, open the URL above in your browser.")
        if os.environ.get("AMC_NO_BROWSER") != "1":
            webbrowser.open(url)
        return
    print(f"Agent Mission Control running at {url}")
    print(f"Database path: {DB_PATH}")
    if os.environ.get("AMC_NO_BROWSER") != "1":
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down.")


if __name__ == "__main__":
    main()
