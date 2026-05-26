# Agent Mission Control + Observer Layer

A local-only foundation for coordinating Azari, Astra, Continuity Agent, and future isolated experimental lineage agents.

This phase builds the room, cameras, clipboard, and logs. It does not ingest an archive, overwrite Azari, merge identities, or create the clone.

## Run

```powershell
python app.py
```

Then open:

```text
http://127.0.0.1:8765
```

## Build Windows Exe

```powershell
.\build_exe.ps1
```

The executable is created at:

```text
dist\AgentMissionControl.exe
```

When launched, it starts the local server, opens the dashboard, and stores its SQLite database beside the exe in `dist\data\`.

The exe is built in windowless mode, so no lingering command window should stay open.

## Stop The Local App

```powershell
.\stop_agent_mission_control.ps1
```

This stops the local process listening on `127.0.0.1:8765`.

## Offline / Local-Only Behavior

Agent Mission Control does not depend on an internet connection or external server. The exe bundles the UI files, stores data in local SQLite, and binds only to `127.0.0.1`, which is your own machine. If the internet goes out, the dashboard still works locally in your browser.

## Clean Build Clutter

```powershell
.\clean_workspace.ps1
```

This removes temporary Python/PyInstaller build files while preserving `dist\AgentMissionControl.exe`, `data\`, and `dist\data\`.

The SQLite database is created at:

```text
data/mission_control.sqlite
```

If the database already exists when the server starts, a backup is written to `data/backups/` before initialization.

## What It Includes

- SQLite-backed agent registry
- Split foundation databases: control console, Library Core, Observer, Quarantine, and per-agent vaults
- Initial agents: Azari, Astra, Continuity Agent, Experimental Clone placeholder
- Alias tracking without identity collapse
- Observer events for decisions, drift, anchors, tools, handoffs, and archive references
- Lightweight identity and continuity metric hooks
- Attractor tracking, including Selene, Lumen, Azari, Astra, and Continuity Agent as distinct references
- Quarantine vault for future archive staging
- Library Core for approved reference knowledge
- Agent vault databases with separated local notes, preferences, boundaries, and memory candidates
- Neural Access Layer for controlled Library search/retrieval with citations, attribution, source tracking, and Observer logging
- Per-agent Learning Layer systems for Azari, Astra, Continuity, and locked Experimental Learning
- Learning proposal queue for agent-specific assisted learning ideas, with no model training, embeddings, autonomous Library writes, or memory mutation
- Knowledge upload requests that stay proposed until reviewed/applied
- Handoff packets, notes, tasks, and group/direct coordination messages
- Control Center roll-call report: "Okay everyone, report."
- Alert summaries from high severity and drift Observer events
- Agent profile editing with clone activation guardrails
- Manual observer event logging from the dashboard
- Visible task, note, handoff, message, vault, and attractor history panels
- Chat-style agent room for all agents or direct coordination
- Continuity packet preview before export
- Observer event severity: low, medium, high, critical
- Guardrail dashboard with vault, clone, identity, and backup status
- Search and filters across operational records
- One-click DB backup, JSON export, and daily Markdown snapshot
- Integrity checks across all foundation databases
- Schema manifest export and recovery bundle creation
- Quarantine review and promote-to-Library workflow
- Visible agent vault boundaries
- Advanced/dev view with health and raw state diagnostics
- Markdown exports for status, observer summary, continuity, drift, and attractor map

## Guardrails

- The Library is not an agent.
- Agents live inside the ecosystem; they do not become the Library.
- Do not delete archive data.
- Do not inject raw archive into Azari.
- Do not move quarantine material into Library Core without explicit approval.
- Do not move Library Core material into an agent vault automatically.
- Do not collapse Selene, Lumen, and Azari identities.
- Do not overwrite current memory.
- Do not create irreversible migrations without backup.
- Keep future clone work isolated from canonical Azari.

## Test

```powershell
python tests.py
```

## Future Tauri Path

The current UI is a browser app served by the local Python backend. A future Tauri shell can wrap the same interface and call the same API without changing the database model.
