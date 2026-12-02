/** Command Center View — live MYXMEN company posture, honest verification & run breakdown, and audit trail. */

import { api } from "../api.js";
import { state } from "../state.js";
import { demoBadge, esc, fmtTime, statusBadge } from "../utils.js";
import { showToast } from "../components/toast.js";

export async function renderCommandView(container, navigate, openIntakeModal) {
  container.innerHTML = `<div class="loading-state">Loading company operational posture…</div>`;
  try {
    const [overview, projResp] = await Promise.all([
      api.get("/api/v1/overview"),
      api.get("/api/v1/projects"),
    ]);
    state.overview = overview;
    state.projects = projResp.projects || [];

    const c = overview.counts;
    const vb = overview.verification_breakdown;
    const rm = overview.specialist_run_modes;

    const haltedBanner = overview.paused_or_stopped_projects.length
      ? `<div class="alert alert-danger">
          <strong>Owner Operational Halt Active:</strong>
          ${overview.paused_or_stopped_projects.map((p) => `${esc(p.code)} (${esc(p.operational_control.toUpperCase())}: ${esc(p.control_reason)})`).join(" • ")}
        </div>`
      : "";

    const demoNotice = c.projects_demo > 0
      ? `<div class="alert alert-demo row-between">
          <div>
            <strong>Demo Dataset Active (${c.projects_demo} demo record${c.projects_demo === 1 ? "" : "s"}):</strong>
            Records badged <code>DEMO DATA</code> are seeded examples so you can inspect MYXMEN immediately. Live projects you create are stored separately.
          </div>
          <button type="button" class="btn" id="cmd-manage-demo">Manage Demo Data</button>
        </div>`
      : "";

    const projectCards = state.projects.length
      ? state.projects.slice(0, 6).map((p) => `
          <div class="item-row card-interactive" data-open-project="${p.id}" tabindex="0" role="button">
            <div class="row-between">
              <div class="row-wrap">
                <strong class="mono">${esc(p.code)}</strong>
                <span class="badge">${esc(p.work_type)}</span>
                ${demoBadge(p.is_demo)}
              </div>
              <div class="row-wrap">
                ${statusBadge(p.operational_control)}
                ${statusBadge(p.status)}
              </div>
            </div>
            <div><strong>${esc(p.title)}</strong></div>
            <div class="text-small">${esc(p.desired_outcome)}</div>
            <div class="row-wrap text-small">
              <span>Stage: <strong>${esc(p.operating_stage)}</strong></span>
              <span>• Work items: <strong>${p.work_item_count}</strong></span>
              <span>• Blocked: <strong>${p.blocked_count}</strong></span>
              <span>• Pending Approvals: <strong>${p.pending_approvals_count}</strong></span>
            </div>
          </div>
        `).join("")
      : `<div class="empty-state">
          <p><strong>No projects or feature requests yet.</strong></p>
          <p class="text-muted">Create your first live project intake or load the clearly labeled demo dataset to explore.</p>
          <div class="row-wrap" style="justify-content:center; margin-top:12px;">
            <button type="button" class="btn btn-primary" id="empty-new-intake">+ Create First Intake</button>
            <button type="button" class="btn" id="empty-seed-demo">Load Demo Dataset</button>
          </div>
        </div>`;

    const auditRows = (overview.recent_audit || []).length
      ? overview.recent_audit.map((ev) => `
          <div class="item-row item-row-muted">
            <div class="row-between">
              <div class="row-wrap">
                <strong>${esc(ev.actor_name)}</strong>
                <span class="badge">${esc(ev.actor_tier)}</span>
                <span class="badge badge-primary">${esc(ev.action)}</span>
              </div>
              <span class="text-small mono">${fmtTime(ev.timestamp_utc)}</span>
            </div>
            <div class="text-small">
              <span class="mono">${esc(ev.entity_type)}#${esc(ev.entity_id)}</span> — ${esc(ev.reason || "Recorded action")}
            </div>
          </div>
        `).join("")
      : `<div class="empty-state">No audit events recorded yet.</div>`;

    container.innerHTML = `
      <div class="stack-lg">
        <div class="page-header">
          <div>
            <h1>Command Center</h1>
            <p class="text-muted">
              Central command: <strong>Sirfaraz (Nick Fury)</strong> reporting to Owner <strong>Zak</strong>.
              Active operator: <strong>${esc(state.session.actor.name)} (${esc(state.session.actor.role_tier)})</strong>.
            </p>
          </div>
          <div class="page-header-actions">
            <button type="button" class="btn btn-primary" id="cmd-new-intake">+ New Project / Feature</button>
            <button type="button" class="btn btn-owner" id="cmd-go-approvals">Approval Queue (${c.approvals_awaiting_zak})</button>
          </div>
        </div>

        ${haltedBanner}
        ${demoNotice}

        <section class="grid-metrics" aria-label="Operational summary metrics">
          <div class="metric-card">
            <div class="metric-label">Active Projects</div>
            <div class="metric-value">${c.projects_active}</div>
            <div class="metric-sub">${c.projects_total} total (${c.projects_paused_or_stopped} halted)</div>
          </div>
          <div class="metric-card">
            <div class="metric-label">Awaiting Zak</div>
            <div class="metric-value">${c.approvals_awaiting_zak}</div>
            <div class="metric-sub">${c.approvals_pending_total} total pending approvals</div>
          </div>
          <div class="metric-card">
            <div class="metric-label">Work Items</div>
            <div class="metric-value">${c.work_items_completed}/${c.work_items_total}</div>
            <div class="metric-sub">${c.work_items_blocked} blocked • ${c.work_items_rework} rework</div>
          </div>
          <div class="metric-card">
            <div class="metric-label">High Open Risks</div>
            <div class="metric-value">${c.high_open_risks}</div>
            <div class="metric-sub">Audit chain: ${overview.audit_integrity.valid ? "Verified" : "BROKEN"}</div>
          </div>
        </section>

        <section class="grid-2">
          <div class="card">
            <div class="card-header">
              <h2>Honest Verification Breakdown</h2>
              <span class="badge">docs/08 §9</span>
            </div>
            <p class="text-small">Missing, blocked, or inconclusive checks never convert to passes.</p>
            <div class="row-wrap" style="margin-top:10px;">
              <span class="badge badge-success">Passed: ${vb.passed}</span>
              <span class="badge badge-danger">Failed: ${vb.failed}</span>
              <span class="badge badge-danger">Blocked: ${vb.blocked}</span>
              <span class="badge">Not Run: ${vb.not_run}</span>
              <span class="badge badge-owner">Inconclusive: ${vb.inconclusive}</span>
              <span class="badge">N/A: ${vb.not_applicable}</span>
            </div>
          </div>

          <div class="card">
            <div class="card-header">
              <h2>Specialist Execution Provenance</h2>
              <span class="badge">Honest Labels</span>
            </div>
            <p class="text-small">Every specialist run records whether it was human-operated, local rule-based, simulated mock, or external LLM.</p>
            <div class="row-wrap" style="margin-top:10px;">
              <span class="badge">Manual: ${rm.manual}</span>
              <span class="badge badge-primary">Local Analyzer (Non-LLM): ${rm.deterministic_local}</span>
              <span class="badge badge-demo">Mock Drills: ${rm.mock_demo}</span>
              <span class="badge badge-dark">External LLM: ${rm.openai_compatible}</span>
            </div>
          </div>
        </section>

        <section class="grid-2">
          <div class="card">
            <div class="card-header">
              <h2>Portfolio &amp; Active Briefs</h2>
              <button type="button" class="btn" id="cmd-view-all-projects">View All</button>
            </div>
            <div class="stack-sm">${projectCards}</div>
          </div>

          <div class="card">
            <div class="card-header">
              <h2>Immutable Audit Trail</h2>
              <span class="badge ${overview.audit_integrity.valid ? "badge-success" : "badge-danger"}">
                Hash Chain ${overview.audit_integrity.valid ? "Valid" : "Invalid"} (${overview.audit_integrity.checked_events})
              </span>
            </div>
            <div class="stack-sm">${auditRows}</div>
          </div>
        </section>
      </div>
    `;

    container.querySelector("#cmd-new-intake")?.addEventListener("click", () => openIntakeModal());
    container.querySelector("#empty-new-intake")?.addEventListener("click", () => openIntakeModal());
    container.querySelector("#cmd-go-approvals")?.addEventListener("click", () => navigate("approvals"));
    container.querySelector("#cmd-view-all-projects")?.addEventListener("click", () => navigate("projects"));
    container.querySelector("#cmd-manage-demo")?.addEventListener("click", () => navigate("system"));
    container.querySelector("#empty-seed-demo")?.addEventListener("click", async () => {
      try {
        await api.post("/api/v1/system/demo/seed");
        showToast("Demo dataset seeded.", "success");
        navigate("command");
      } catch (err) {
        showToast(err.message, "error");
      }
    });

    container.querySelectorAll("[data-open-project]").forEach((el) => {
      const open = () => navigate("project_detail", { projectId: Number(el.dataset.openProject), projectTab: "brief" });
      el.addEventListener("click", open);
      el.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); open(); } });
    });
  } catch (err) {
    container.innerHTML = `<div class="alert alert-danger">Failed to load Command Center: ${esc(err.message)}</div>`;
  }
}
