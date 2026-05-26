let state = null;
let selectedAgentId = "azari";
let selectedVaultAgentId = "azari";
let databaseHealth = [];
let integrityResults = null;
let vaults = { vaults: [] };
let currentVaultDetail = null;
let neuralAccess = { sessions: [], results: [] };
let learningState = { systems: [], proposals: [], upload_requests: [] };
let controlReport = null;

const $ = (selector) => document.querySelector(selector);
const $$ = (selector) => Array.from(document.querySelectorAll(selector));

async function api(path, options = {}) {
  const response = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!response.ok) {
    const payload = await response.json().catch(() => ({}));
    throw new Error(payload.error || response.statusText);
  }
  return response.json();
}

async function refresh() {
  state = await api("/api/state");
  if (!state.agents.some((agent) => agent.agent_id === selectedAgentId)) {
    selectedAgentId = state.agents[0]?.agent_id;
  }
  render();
}

function selectedAgent() {
  return state.agents.find((agent) => agent.agent_id === selectedAgentId) || state.agents[0];
}

function render() {
  renderAgents();
  renderOverview();
  renderControlCenter();
  renderGuardrails();
  renderFoundationMap();
  renderDatabaseHealth();
  renderIntegrityResults();
  renderRecipients();
  renderLayerAgentOptions();
  renderVaultAgents();
  renderEventTypes();
  renderSearchOptions();
  renderObserverFeed();
  renderChat();
  renderMessages();
  renderWork();
  renderHandoffs();
  renderVault();
  renderVaultStatus();
  renderVaultDetail();
  renderNeuralAccess();
  renderLearning();
  renderAttractors();
  renderAdvanced();
  fillAgentForm();
}

function renderAgents() {
  $("#agentList").innerHTML = state.agents
    .map((agent) => {
      const metric = state.metrics[agent.agent_id] || {};
      const activeTask = state.tasks.find((task) => task.agent_id === agent.agent_id && task.status === "active");
      const lastDecision = state.events.find((event) => event.agent_id === agent.agent_id && event.event_type === "decision_made");
      const nextHandoff = state.handoffs.find((handoff) => handoff.agent_id === agent.agent_id);
      const latestNote = state.notes.find((note) => note.agent_id === agent.agent_id);
      const active = agent.agent_id === selectedAgentId ? "active" : "";
      return `
        <button class="agent-card ${active}" data-agent="${agent.agent_id}">
          <h2>${escapeHtml(agent.name)}</h2>
          <p>${escapeHtml(agent.role)}</p>
          <dl class="standup">
            <div><dt>Doing</dt><dd>${escapeHtml(activeTask?.title || agent.current_task || "Standing by")}</dd></div>
            <div><dt>Needs</dt><dd>${escapeHtml(latestNote?.body || "No needs logged")}</dd></div>
            <div><dt>Last decision</dt><dd>${escapeHtml(lastDecision?.event_summary || "None yet")}</dd></div>
            <div><dt>Next handoff</dt><dd>${escapeHtml(nextHandoff?.title || "None queued")}</dd></div>
          </dl>
          <div class="mini">
            <span>${agent.enabled ? agent.status : "disabled"}</span>
            <span>D ${metric.drift_score ?? 0} / C ${metric.continuity_score ?? 50}</span>
          </div>
        </button>
      `;
    })
    .join("");
  $$(".agent-card").forEach((card) => {
    card.addEventListener("click", () => {
      selectedAgentId = card.dataset.agent;
      render();
    });
  });
}

function renderGuardrails() {
  const guardrails = state.guardrails;
  $("#guardrailOverall").textContent = guardrails.overall === "clear" ? "All clear" : "Needs attention";
  $("#guardrailChecks").innerHTML = [
    ...guardrails.checks.map(
      (check) => `<span class="guardrail ${check.ok ? "ok" : "bad"}">${escapeHtml(check.name)}</span>`
    ),
    `<span class="guardrail">Vault: ${guardrails.quarantine_count}</span>`,
    `<span class="guardrail">Backup: ${guardrails.latest_backup ? "ready" : "none yet"}</span>`,
  ].join("");
}

function renderFoundationMap() {
  const foundation = state.foundation || { components: [] };
  $("#foundationMap").innerHTML = foundation.components
    .map(
      (component) => `
      <article class="foundation-card">
        <strong>${escapeHtml(component.name)}</strong>
        <span>${escapeHtml(component.kind)}</span>
        <p>${escapeHtml(component.purpose)}</p>
      </article>
    `
    )
    .join("");
}

function renderDatabaseHealth() {
  $("#databaseHealth").innerHTML = databaseHealth.length
    ? databaseHealth
        .map(
          (db) => `
          <article class="db-card">
            <strong>${escapeHtml(db.name)}</strong>
            <span>${escapeHtml(db.status)} · schema ${escapeHtml(db.schema_version ?? "n/a")}</span>
            <p>${escapeHtml(db.path)}</p>
          </article>
        `
        )
        .join("")
    : `<p class="event-meta">Database health loads after startup.</p>`;
}

function renderIntegrityResults() {
  $("#integrityResults").innerHTML = integrityResults
    ? integrityResults.databases
        .map(
          (db) => `
          <article class="db-card ${db.status}">
            <strong>${escapeHtml(db.name)}</strong>
            <span>${escapeHtml(db.status)} · ${escapeHtml((db.details || []).join(", "))}</span>
            <p>${escapeHtml(db.path)}</p>
          </article>
        `
        )
        .join("")
    : `<p class="event-meta">Integrity check has not been run yet.</p>`;
}

function renderOverview() {
  const agent = selectedAgent();
  const metric = state.metrics[agent.agent_id] || {};
  $("#agentName").textContent = agent.name;
  $("#agentStatus").textContent = agent.enabled ? agent.status : "disabled";
  $("#agentRole").textContent = agent.role;
  $("#agentTask").textContent = agent.current_task ? `Current task: ${agent.current_task}` : "Current task: none";
  $("#driftScore").textContent = metric.drift_score ?? 0;
  $("#continuityScore").textContent = metric.continuity_score ?? 50;
  $("#identityStability").textContent = metric.identity_stability || "medium";
  $("#traceQuality").textContent = metric.source_trace_quality || "medium";
  $("#statusDot").className = `dot ${agent.enabled ? agent.status : "inactive"}`;
}

function renderControlCenter() {
  if (!controlReport) {
    $("#controlSummary").innerHTML = `<p class="event-meta">Ask the workshop for a report.</p>`;
    $("#controlAgents").innerHTML = `<p class="event-meta">Agent reports will appear here.</p>`;
    $("#controlObserver").innerHTML = `<p class="event-meta">Observer stability notes will appear here.</p>`;
    return;
  }
  const summary = controlReport.summary;
  $("#controlSummary").innerHTML = [
    ["Agents", summary.agent_count],
    ["Active Tasks", summary.active_tasks],
    ["Open Handoffs", summary.open_handoffs],
    ["Alerts", summary.alerts],
    ["Guardrails", summary.guardrails],
  ]
    .map(([label, value]) => `<div><span>${escapeHtml(label)}</span><strong>${escapeHtml(value)}</strong></div>`)
    .join("");
  $("#controlAgents").innerHTML = controlReport.agents
    .map((agent) => {
      const task = agent.current_task?.title || "Standing by";
      const handoff = agent.next_handoff?.title || "None queued";
      return `
        <article class="message">
          <strong>${escapeHtml(agent.name)} · ${escapeHtml(agent.status)}</strong>
          <p>${escapeHtml(task)}</p>
          <div class="event-meta">Handoff: ${escapeHtml(handoff)} · Drift ${escapeHtml(agent.drift_score)} / Continuity ${escapeHtml(agent.continuity_score)} · Stability ${escapeHtml(agent.stability)}</div>
        </article>
      `;
    })
    .join("");
  const observer = controlReport.observer;
  const alerts = controlReport.alerts.length
    ? controlReport.alerts.map((alert) => `<p>${escapeHtml(alert.severity)} · ${escapeHtml(alert.event_summary)}</p>`).join("")
    : `<p>No high severity or drift alerts.</p>`;
  $("#controlObserver").innerHTML = `
    <article class="message">
      <strong>Observer System</strong>
      <p>Tracks what happened, why it happened, source of change, influence, drift, continuity, and stability.</p>
      <div class="event-meta">Guardrails ${escapeHtml(observer.stability.guardrails)} · Alerts ${escapeHtml(observer.stability.alert_count)}</div>
    </article>
    <article class="message">
      <strong>Alerts</strong>
      ${alerts}
    </article>
  `;
}

function renderObserverFeed() {
  const filter = $("#eventFilter").value;
  const events = state.events.filter((event) => {
    if (filter === "all") return true;
    return event.agent_id === selectedAgentId || event.agent_id === null;
  });
  $("#observerFeed").innerHTML = events.length
    ? events
        .map(
          (event) => `
          <article class="event ${event.drift_flag ? "drift" : ""}">
            <strong>${escapeHtml(event.event_summary)}</strong>
            <div class="event-meta">
              ${escapeHtml(event.event_type)} · ${escapeHtml(event.severity || "medium")} · ${formatDate(event.timestamp)}
              ${event.continuity_anchor ? ` · Anchor: ${escapeHtml(event.continuity_anchor)}` : ""}
            </div>
          </article>
        `
        )
        .join("")
    : `<p class="event-meta">No observer events yet.</p>`;
}

function renderChat() {
  const channel = $("#chatChannel").value || "all";
  const messages = state.messages.filter((message) => message.recipient === channel || (channel === "all" && message.recipient === "all"));
  $("#chatFeed").innerHTML = messages.length
    ? messages
        .map(
          (message) => `
          <article class="chat-message">
            <strong>${escapeHtml(labelForRecipient(message.recipient))}</strong>
            <p>${escapeHtml(message.body)}</p>
            <span>${formatDate(message.created_at)}</span>
          </article>
        `
        )
        .join("")
    : `<p class="event-meta">No messages in this room yet.</p>`;
}

function renderMessages() {
  $("#messageFeed").innerHTML = state.messages.length
    ? state.messages
        .map(
          (message) => `
          <article class="message">
            <strong>To ${escapeHtml(labelForRecipient(message.recipient))}</strong>
            <p>${escapeHtml(message.body)}</p>
            <div class="event-meta">${formatDate(message.created_at)}</div>
          </article>
        `
        )
        .join("")
    : `<p class="event-meta">No messages yet.</p>`;
}

function renderWork() {
  const items = state.tasks.filter((task) => task.agent_id === selectedAgentId);
  $("#workFeed").innerHTML = items.length
    ? items
        .map(
          (task) => `
          <article class="message">
            <strong>${escapeHtml(task.title)}</strong>
            <p>${escapeHtml(task.handoff_context || "No context added.")}</p>
            <div class="event-meta">${escapeHtml(task.status)} · ${formatDate(task.created_at)}</div>
          </article>
        `
        )
        .join("")
    : `<p class="event-meta">No tasks recorded for this agent.</p>`;
}

function renderHandoffs() {
  const handoffs = state.handoffs.filter((handoff) => handoff.agent_id === selectedAgentId);
  const notes = state.notes.filter((note) => note.agent_id === selectedAgentId);
  const combined = [
    ...handoffs.map((item) => ({ kind: "Handoff", title: item.title, body: item.context, at: item.created_at })),
    ...notes.map((item) => ({ kind: "Note", title: "Context note", body: item.body, at: item.created_at })),
  ].sort((a, b) => new Date(b.at) - new Date(a.at));
  $("#handoffFeed").innerHTML = combined.length
    ? combined
        .map(
          (item) => `
          <article class="message">
            <strong>${escapeHtml(item.kind)} · ${escapeHtml(item.title)}</strong>
            <p>${escapeHtml(item.body)}</p>
            <div class="event-meta">${formatDate(item.at)}</div>
          </article>
        `
        )
        .join("")
    : `<p class="event-meta">No handoffs or notes for this agent.</p>`;
}

function renderVault() {
  $("#vaultFeed").innerHTML = state.quarantine.length
    ? state.quarantine
        .map(
          (item) => `
          <article class="message">
            <strong>${escapeHtml(item.source_file || "Staged item")}</strong>
            <p>${escapeHtml(item.extracted_text_or_summary)}</p>
            <div class="event-meta">
              ${escapeHtml(item.speaker_origin)} · ${escapeHtml(item.risk_level)} risk · ${escapeHtml(item.use_mode)}
            </div>
          </article>
        `
        )
        .join("")
    : `<p class="event-meta">No archive material has been staged.</p>`;
}

function renderAttractors() {
  $("#attractorMap").innerHTML = state.attractors
    .map((attractor) => `<span class="tag ${escapeHtml(attractor.category)}">${escapeHtml(attractor.name)}</span>`)
    .join("");
}

function renderRecipients() {
  const options = [
    `<option value="all">All agents</option>`,
    ...state.agents
      .filter((agent) => agent.agent_id !== "experimental-clone")
      .map((agent) => `<option value="${agent.agent_id}">${escapeHtml(agent.name)}</option>`),
  ];
  $("#messageRecipient").innerHTML = options.join("");
  const currentChannel = $("#chatChannel").value || "all";
  $("#chatChannel").innerHTML = options.join("");
  $("#chatChannel").value = options.some((option) => option.includes(`value="${currentChannel}"`)) ? currentChannel : "all";
}

function renderLayerAgentOptions() {
  const activeAgents = state.agents.filter((agent) => agent.agent_id !== "experimental-clone");
  const options = activeAgents.map((agent) => `<option value="${agent.agent_id}">${escapeHtml(agent.name)}</option>`).join("");
  const filterOptions = [`<option value="">All active agents</option>`, options].join("");
  preserveSelect("#neuralAgent", options);
  preserveSelect("#uploadAgent", options);
  preserveSelect("#learningAgent", options);
  preserveSelect("#learningFilterAgent", filterOptions);
  ["#neuralAgent", "#uploadAgent", "#learningAgent"].forEach((selector) => {
    if (!$(selector).value) {
      $(selector).value = selectedAgentId === "experimental-clone" ? "continuity-agent" : selectedAgentId;
    }
  });
}

function renderVaultAgents() {
  const options = state.agents.map((agent) => `<option value="${agent.agent_id}">${escapeHtml(agent.name)}</option>`).join("");
  preserveSelect("#vaultAgent", options);
  if (!$("#vaultAgent").value) {
    $("#vaultAgent").value = selectedVaultAgentId;
  }
}

function renderVaultStatus() {
  $("#vaultSummary").innerHTML = vaults.vaults.length
    ? vaults.vaults
        .map(
          (vault) => `
          <article class="db-card">
            <strong>${escapeHtml(vault.agent.name)}</strong>
            <span>${vault.info.locked ? "locked" : "open"} · ${escapeHtml(vault.info.status)}</span>
            <p>${escapeHtml(vault.path)}</p>
          </article>
        `
        )
        .join("")
    : `<p class="event-meta">Vault status loads after startup.</p>`;
}

function renderVaultDetail() {
  if (!currentVaultDetail) {
    $("#vaultDetail").innerHTML = `<p class="event-meta">Select a vault to inspect.</p>`;
    return;
  }
  const locked = currentVaultDetail.info.locked;
  $("#vaultNoteForm button").disabled = Boolean(locked);
  $("#vaultNoteForm textarea").disabled = Boolean(locked);
  $("#vaultBoundaryForm button").disabled = Boolean(locked);
  $("#vaultBoundaryForm textarea").disabled = Boolean(locked);
  $("#vaultBoundaryForm select").disabled = Boolean(locked);
  $("#vaultDetail").innerHTML = [
    `<article class="message"><strong>${escapeHtml(currentVaultDetail.info.name)}</strong><p>${locked ? "Vault locked. No writes allowed." : "Vault open for local notes."}</p><div class="event-meta">${escapeHtml(currentVaultDetail.path)}</div></article>`,
    ...currentVaultDetail.boundaries.map(
      (boundary) => `<article class="message"><strong>Boundary · ${escapeHtml(boundary.severity)}</strong><p>${escapeHtml(boundary.body)}</p><div class="event-meta">${formatDate(boundary.created_at)}</div></article>`
    ),
    ...currentVaultDetail.local_notes.map(
      (note) => `<article class="message"><strong>Vault note</strong><p>${escapeHtml(note.body)}</p><div class="event-meta">${formatDate(note.created_at)}</div></article>`
    ),
  ].join("");
}

function renderNeuralAccess() {
  const resultBySession = neuralAccess.results.reduce((grouped, result) => {
    grouped[result.session_id] = grouped[result.session_id] || [];
    grouped[result.session_id].push(result);
    return grouped;
  }, {});
  $("#neuralResults").innerHTML = neuralAccess.sessions.length
    ? neuralAccess.sessions
        .slice(0, 12)
        .map((session) => {
          const results = resultBySession[session.session_id] || [];
          return `
            <article class="message">
              <strong>${escapeHtml(labelForRecipient(session.agent_id))} · ${escapeHtml(session.access_type)}</strong>
              <p>${escapeHtml(session.query)}</p>
              <div class="event-meta">${formatDate(session.created_at)} · ${results.length} cited result${results.length === 1 ? "" : "s"}</div>
              ${results
                .slice(0, 4)
                .map((result) => `<p>${escapeHtml(result.title)} · ${escapeHtml(result.citation || result.source || "No citation")}</p>`)
                .join("")}
            </article>
          `;
        })
        .join("")
    : `<p class="event-meta">No Neural Access sessions yet.</p>`;
}

function renderLearning() {
  const systems = learningState.systems || [];
  const items = [
    ...learningState.proposals.map((item) => ({ ...item, kind: "Learning proposal" })),
    ...learningState.upload_requests.map((item) => ({ ...item, kind: "Upload request" })),
  ].sort((a, b) => new Date(b.created_at) - new Date(a.created_at));
  const systemCards = systems.length
    ? systems
        .map(
          (system) => `
          <article class="message learning-system ${system.status}">
            <strong>${escapeHtml(system.name)}</strong>
            <p>${escapeHtml(system.purpose)}</p>
            <div class="event-meta">${escapeHtml(system.status)} · ${escapeHtml(system.allowed_actions)} · ${escapeHtml(system.guardrails)}</div>
          </article>
        `
        )
        .join("")
    : `<p class="event-meta">Learning systems are initializing.</p>`;
  const activity = items.length
    ? items
        .map(
          (item) => `
          <article class="message">
            <strong>${escapeHtml(item.kind)} · ${escapeHtml(item.title)}</strong>
            <p>${escapeHtml(item.summary)}</p>
            <div class="event-meta">
              ${escapeHtml(labelForRecipient(item.agent_id))} · ${escapeHtml(item.status)} · ${formatDate(item.created_at)}
            </div>
          </article>
        `
        )
        .join("")
    : `<p class="event-meta">No learning proposals or upload requests yet.</p>`;
  $("#learningFeed").innerHTML = systemCards + activity;
}

function renderEventTypes() {
  $("#eventTypeSelect").innerHTML = state.event_types
    .map((eventType) => `<option value="${eventType}">${eventType.replaceAll("_", " ")}</option>`)
    .join("");
}

function renderSearchOptions() {
  const agentOptions = [
    `<option value="">Any agent</option>`,
    ...state.agents.map((agent) => `<option value="${agent.agent_id}">${escapeHtml(agent.name)}</option>`),
  ].join("");
  const eventOptions = [
    `<option value="">Any event type</option>`,
    ...state.event_types.map((eventType) => `<option value="${eventType}">${eventType.replaceAll("_", " ")}</option>`),
  ].join("");
  const severityOptions = [
    `<option value="">Any severity</option>`,
    ...state.severities.map((severity) => `<option value="${severity}">${severity}</option>`),
  ].join("");
  preserveSelect("#searchAgent", agentOptions);
  preserveSelect("#searchEventType", eventOptions);
  preserveSelect("#searchSeverity", severityOptions);
}

function renderAdvanced() {
  $("#rawStateView").textContent = JSON.stringify(state, null, 2);
}

function fillAgentForm() {
  const agent = selectedAgent();
  const form = $("#agentForm");
  form.elements.name.value = agent.name || "";
  form.elements.role.value = agent.role || "";
  form.elements.canonical_identity.value = agent.canonical_identity || "";
  form.elements.aliases.value = (agent.aliases || []).join(", ");
  form.elements.project_path.value = agent.project_path || "";
  form.elements.status.value = agent.status || "standby";
  form.elements.enabled.checked = Boolean(agent.enabled);
  form.elements.enabled.disabled = agent.agent_id === "experimental-clone";
  form.elements.status.disabled = agent.agent_id === "experimental-clone";
  form.elements.notes.value = agent.notes || "";
}

function bindTabs() {
  $$(".tab").forEach((tab) => {
    tab.addEventListener("click", () => {
      $$(".tab").forEach((item) => item.classList.remove("active"));
      $$(".tab-panel").forEach((panel) => panel.classList.remove("active"));
      tab.classList.add("active");
      $(`#${tab.dataset.tab}Form`).classList.add("active");
    });
  });
}

function bindForms() {
  $("#noteForm").addEventListener("submit", async (event) => {
    event.preventDefault();
    const form = event.currentTarget;
    const body = formValue(form, "body");
    if (!body) return;
    await api("/api/notes", {
      method: "POST",
      body: JSON.stringify({ agent_id: selectedAgentId, body }),
    });
    form.reset();
    refresh();
  });

  $("#taskForm").addEventListener("submit", async (event) => {
    event.preventDefault();
    const form = event.currentTarget;
    const title = formValue(form, "title");
    if (!title) return;
    await api("/api/tasks", {
      method: "POST",
      body: JSON.stringify({
        agent_id: selectedAgentId,
        title,
        handoff_context: formValue(form, "handoff_context"),
      }),
    });
    form.reset();
    refresh();
  });

  $("#completeTask").addEventListener("click", async () => {
    const active = state.tasks.find((task) => task.agent_id === selectedAgentId && task.status === "active");
    if (!active) return;
    await api("/api/tasks/complete", {
      method: "POST",
      body: JSON.stringify({ task_id: active.task_id }),
    });
    refresh();
  });

  $("#handoffForm").addEventListener("submit", async (event) => {
    event.preventDefault();
    const form = event.currentTarget;
    const title = formValue(form, "title");
    const context = formValue(form, "context");
    if (!title || !context) return;
    await api("/api/handoffs", {
      method: "POST",
      body: JSON.stringify({ agent_id: selectedAgentId, title, context }),
    });
    form.reset();
    refresh();
  });

  $("#messageForm").addEventListener("submit", async (event) => {
    event.preventDefault();
    const form = event.currentTarget;
    const body = formValue(form, "body");
    if (!body) return;
    await api("/api/messages", {
      method: "POST",
      body: JSON.stringify({ recipient: formValue(form, "recipient"), body }),
    });
    form.reset();
    refresh();
  });

  $("#chatForm").addEventListener("submit", async (event) => {
    event.preventDefault();
    const form = event.currentTarget;
    const body = formValue(form, "body");
    if (!body) return;
    await api("/api/messages", {
      method: "POST",
      body: JSON.stringify({ recipient: $("#chatChannel").value || "all", body }),
    });
    form.reset();
    refresh();
  });

  $("#eventForm").addEventListener("submit", async (event) => {
    event.preventDefault();
    const form = event.currentTarget;
    const event_summary = formValue(form, "event_summary");
    if (!event_summary) return;
    await api("/api/events", {
      method: "POST",
      body: JSON.stringify({
        agent_id: selectedAgentId,
        event_type: formValue(form, "event_type"),
        event_summary,
        continuity_anchor: formValue(form, "continuity_anchor"),
        confidence: formValue(form, "confidence"),
        severity: formValue(form, "severity"),
        drift_flag: form.elements.drift_flag.checked,
        notes: formValue(form, "notes"),
        source_context: formValue(form, "notes"),
      }),
    });
    form.reset();
    refresh();
  });

  $("#agentForm").addEventListener("submit", async (event) => {
    event.preventDefault();
    const form = event.currentTarget;
    await api("/api/agents/update", {
      method: "POST",
      body: JSON.stringify({
        agent_id: selectedAgentId,
        name: formValue(form, "name"),
        role: formValue(form, "role"),
        canonical_identity: formValue(form, "canonical_identity"),
        aliases: formValue(form, "aliases"),
        project_path: formValue(form, "project_path"),
        status: form.elements.status.disabled ? "inactive" : formValue(form, "status"),
        enabled: form.elements.enabled.disabled ? false : form.elements.enabled.checked,
        notes: formValue(form, "notes"),
      }),
    });
    refresh();
  });

  $("#vaultForm").addEventListener("submit", async (event) => {
    event.preventDefault();
    const form = event.currentTarget;
    const summary = formValue(form, "extracted_text_or_summary");
    if (!summary) return;
    await api("/api/quarantine", {
      method: "POST",
      body: JSON.stringify({
        source_file: formValue(form, "source_file"),
        speaker_origin: formValue(form, "speaker_origin"),
        extracted_text_or_summary: summary,
        approved_for_use: false,
        use_mode: "reference_only",
      }),
    });
    form.reset();
    refresh();
  });

  $("#libraryForm").addEventListener("submit", async (event) => {
    event.preventDefault();
    const form = event.currentTarget;
    const title = formValue(form, "title");
    const summary = formValue(form, "summary");
    if (!title || !summary) return;
    await api("/api/library", {
      method: "POST",
      body: JSON.stringify({
        title,
        category: formValue(form, "category") || "notes",
        summary,
        source: formValue(form, "source"),
        source_type: formValue(form, "source_type"),
        status: formValue(form, "status"),
        tags: formValue(form, "tags"),
        notes: formValue(form, "notes"),
      }),
    });
    form.reset();
    await loadLibrary();
    await refresh();
  });

  $("#knowledgeUploadForm").addEventListener("submit", async (event) => {
    event.preventDefault();
    const form = event.currentTarget;
    const title = formValue(form, "title");
    const summary = formValue(form, "summary");
    if (!title || !summary) return;
    await api("/api/neural-access/uploads", {
      method: "POST",
      body: JSON.stringify({
        agent_id: formValue(form, "agent_id"),
        title,
        summary,
        source: formValue(form, "source"),
        source_type: formValue(form, "source_type"),
        attribution: formValue(form, "attribution"),
        citation: formValue(form, "citation"),
        notes: formValue(form, "notes"),
      }),
    });
    form.reset();
    await loadLearning();
    await refresh();
  });

  $("#learningProposalForm").addEventListener("submit", async (event) => {
    event.preventDefault();
    const form = event.currentTarget;
    const title = formValue(form, "title");
    const summary = formValue(form, "summary");
    if (!title || !summary) return;
    await api("/api/learning/proposals", {
      method: "POST",
      body: JSON.stringify({
        agent_id: formValue(form, "agent_id"),
        title,
        proposal_type: formValue(form, "proposal_type") || "learning",
        summary,
        evidence: formValue(form, "evidence"),
        proposed_action: formValue(form, "proposed_action"),
        notes: formValue(form, "notes"),
      }),
    });
    form.reset();
    await loadLearning();
    await refresh();
  });

  $("#vaultNoteForm").addEventListener("submit", async (event) => {
    event.preventDefault();
    const form = event.currentTarget;
    const body = formValue(form, "body");
    if (!body) return;
    await api(`/api/vaults/${selectedVaultAgentId}/notes`, {
      method: "POST",
      body: JSON.stringify({ body }),
    });
    form.reset();
    await loadVaults();
  });

  $("#vaultBoundaryForm").addEventListener("submit", async (event) => {
    event.preventDefault();
    const form = event.currentTarget;
    const body = formValue(form, "body");
    if (!body) return;
    await api(`/api/vaults/${selectedVaultAgentId}/boundaries`, {
      method: "POST",
      body: JSON.stringify({ body, severity: formValue(form, "severity") }),
    });
    form.reset();
    await loadVaults();
  });
}

function bindExports() {
  $$("[data-export]").forEach((button) => {
    button.addEventListener("click", () => {
      window.location.href = `/api/export?kind=${button.dataset.export}`;
    });
  });
  $("#previewPacket").addEventListener("click", loadPacketPreview);
  $("#refreshPacket").addEventListener("click", loadPacketPreview);
  $("#exportJson").addEventListener("click", () => {
    window.location.href = "/api/export-json";
  });
  $("#backupDb").addEventListener("click", async () => {
    await api("/api/backup", { method: "POST", body: "{}" });
    await refresh();
  });
  $("#backupAllDb").addEventListener("click", async () => {
    await api("/api/databases/backup-all", { method: "POST", body: "{}" });
    await loadDatabaseHealth();
    await refresh();
  });
  $("#createRecoveryBundle").addEventListener("click", async () => {
    await api("/api/recovery-bundle", { method: "POST", body: "{}" });
    await loadHealth();
    await refresh();
  });
  $("#runIntegrity").addEventListener("click", loadIntegrity);
  $("#runSearch").addEventListener("click", runSearch);
  $("#everyoneReport").addEventListener("click", loadControlReport);
  $("#searchLibrary").addEventListener("click", loadLibrary);
  $("#runNeuralSearch").addEventListener("click", runNeuralSearch);
  $("#learningFilterAgent").addEventListener("change", loadLearning);
  $("#chatChannel").addEventListener("change", renderChat);
  $("#vaultAgent").addEventListener("change", async () => {
    selectedVaultAgentId = $("#vaultAgent").value;
    await loadVaultDetail();
  });
}

function formValue(form, name) {
  return new FormData(form).get(name)?.toString().trim() || "";
}

function preserveSelect(selector, html) {
  const select = $(selector);
  const previous = select.value;
  select.innerHTML = html;
  select.value = previous;
}

async function loadPacketPreview() {
  const preview = await api("/api/packet-preview");
  $("#packetPreview").textContent = preview.markdown;
}

async function loadControlReport() {
  controlReport = await api("/api/control-center/report", { method: "POST", body: "{}" });
  renderControlCenter();
  await refresh();
}

async function runSearch() {
  const params = new URLSearchParams({
    q: $("#searchQuery").value.trim(),
    agent_id: $("#searchAgent").value,
    event_type: $("#searchEventType").value,
    severity: $("#searchSeverity").value,
    drift: $("#searchDrift").value,
    date_from: $("#searchFrom").value,
    date_to: $("#searchTo").value,
  });
  const result = await api(`/api/search?${params.toString()}`);
  $("#searchResults").innerHTML = result.results.length
    ? result.results
        .map(
          (item) => `
          <article class="message">
            <strong>${escapeHtml(item.kind)} · ${escapeHtml(item.title)}</strong>
            <p>${escapeHtml(item.body || "")}</p>
            <div class="event-meta">${formatDate(item.at)}</div>
          </article>
        `
        )
        .join("")
    : `<p class="event-meta">No matches yet.</p>`;
}

async function loadHealth() {
  const health = await api("/api/health");
  $("#healthView").textContent = JSON.stringify(health, null, 2);
  $("#recoveryView").textContent = JSON.stringify(health.recovery, null, 2);
}

async function loadDatabaseHealth() {
  const response = await api("/api/databases/health");
  databaseHealth = response.databases;
  renderDatabaseHealth();
}

async function loadIntegrity() {
  integrityResults = await api("/api/databases/integrity");
  renderIntegrityResults();
}

async function loadLibrary() {
  const params = new URLSearchParams({
    q: $("#librarySearchQuery").value.trim(),
    status: $("#libraryStatus").value,
  });
  const response = await api(`/api/library?${params.toString()}`);
  $("#libraryResults").innerHTML = response.records.length
    ? response.records
        .map(
          (record) => `
          <article class="message">
            <strong>${escapeHtml(record.title)}</strong>
            <p>${escapeHtml(record.summary)}</p>
            <div class="event-meta">${escapeHtml(record.category)} · ${escapeHtml(record.status)} · ${escapeHtml((record.tags || []).join(", "))}</div>
          </article>
        `
        )
        .join("")
    : `<p class="event-meta">No Library Core records yet.</p>`;
}

async function runNeuralSearch() {
  const query = $("#neuralQuery").value.trim();
  if (!query) return;
  const response = await api("/api/neural-access/search", {
    method: "POST",
    body: JSON.stringify({
      agent_id: $("#neuralAgent").value || "continuity-agent",
      access_type: $("#neuralAccessType").value || "search",
      query,
      approved_only: true,
    }),
  });
  neuralAccess.sessions = [response.session, ...neuralAccess.sessions.filter((item) => item.session_id !== response.session.session_id)];
  neuralAccess.results = [...response.results, ...neuralAccess.results];
  renderNeuralAccess();
  await refresh();
}

async function loadNeuralAccess() {
  neuralAccess = await api("/api/neural-access");
  renderNeuralAccess();
}

async function loadLearning() {
  const params = new URLSearchParams({ agent_id: $("#learningFilterAgent").value || "" });
  learningState = await api(`/api/learning?${params.toString()}`);
  renderLearning();
}

async function loadVaults() {
  vaults = await api("/api/vaults");
  if (!vaults.vaults.some((vault) => vault.agent.agent_id === selectedVaultAgentId)) {
    selectedVaultAgentId = vaults.vaults[0]?.agent.agent_id || "azari";
  }
  $("#vaultAgent").value = selectedVaultAgentId;
  renderVaultStatus();
  await loadVaultDetail();
}

async function loadVaultDetail() {
  selectedVaultAgentId = $("#vaultAgent").value || selectedVaultAgentId;
  currentVaultDetail = await api(`/api/vaults/${selectedVaultAgentId}`);
  renderVaultDetail();
}

function formatDate(value) {
  return new Date(value).toLocaleString([], { dateStyle: "medium", timeStyle: "short" });
}

function labelForRecipient(recipient) {
  if (recipient === "all") return "All agents";
  return state.agents.find((agent) => agent.agent_id === recipient)?.name || recipient;
}

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

$("#eventFilter").addEventListener("change", renderObserverFeed);
bindTabs();
bindForms();
bindExports();
refresh().then(() => {
  loadPacketPreview();
  api("/api/control-center/report").then((report) => {
    controlReport = report;
    renderControlCenter();
  });
  loadHealth();
  loadDatabaseHealth();
  loadIntegrity();
  loadLibrary();
  loadNeuralAccess();
  loadLearning();
  loadVaults();
});
