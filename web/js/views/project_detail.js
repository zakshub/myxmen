/** Deep Project Workspace View — End-to-End Lifecycle Operations (M1-M5). */

import { api } from "../api.js";
import { getSpecialistRoles, state } from "../state.js";
import { copyText, demoBadge, esc, executionModeBadge, fmtTime, formDataObj, statusBadge } from "../utils.js";
import { closeModal, openModal } from "../components/modal.js";
import { showToast } from "../components/toast.js";

const TABS = [
  { id: "brief", label: "1. Brief & Definition" },
  { id: "plan", label: "2. Plan & Work Items" },
  { id: "runs", label: "3. Specialist Runs" },
  { id: "decisions", label: "4. Decisions & Approvals" },
  { id: "quality", label: "5. Risks, QA & Release" },
  { id: "artifacts", label: "6. Artifacts & Audit" },
];

export async function renderProjectDetailView(container, projectId, initialTab, navigate) {
  let activeTab = initialTab || "brief";
  container.innerHTML = `<div class="loading-state">Loading project workspace…</div>`;

  const reload = async (tabOverride) => {
    if (tabOverride) activeTab = tabOverride;
    state.projectTab = activeTab;
    try {
      const ws = await api.get(`/api/v1/projects/${projectId}`);
      renderWorkspace(ws);
    } catch (err) {
      container.innerHTML = `<div class="alert alert-danger">Failed to load project workspace: ${esc(err.message)}</div>`;
    }
  };

  const roleOptions = (includeNone = false) => {
    const specialists = getSpecialistRoles();
    return (includeNone ? `<option value="">Unassigned</option>` : "") +
      specialists.map((r) => `<option value="${r.id}">${esc(r.display_name)} (${esc(r.role_title)})</option>`).join("");
  };

  const renderWorkspace = (ws) => {
    const p = ws.project;
    const isHalted = p.operational_control === "paused" || p.operational_control === "stopped";

    const haltBanner = isHalted
      ? `<div class="alert alert-danger">
          <strong>PROJECT ${esc(p.operational_control.toUpperCase())} BY ${esc(p.control_actor)}:</strong>
          ${esc(p.control_reason)} (${fmtTime(p.control_updated_at)}). Production edits and runs are blocked until Zak resumes work.
        </div>`
      : p.operational_control === "closed"
        ? `<div class="alert alert-success"><strong>PROJECT CLOSED &amp; ACCEPTED:</strong> ${esc(p.control_reason)}</div>`
        : "";

    let tabBody = "";
    if (activeTab === "brief") tabBody = renderBriefTab(ws);
    else if (activeTab === "plan") tabBody = renderPlanTab(ws);
    else if (activeTab === "runs") tabBody = renderRunsTab(ws);
    else if (activeTab === "decisions") tabBody = renderDecisionsTab(ws);
    else if (activeTab === "quality") tabBody = renderQualityTab(ws);
    else tabBody = renderArtifactsTab(ws);

    container.innerHTML = `
      <div class="stack-md">
        <div class="row-between">
          <button type="button" class="btn" id="ws-back">← All Projects</button>
          <div class="row-wrap">
            <a class="btn" href="/api/v1/projects/${p.id}/export?format=json" download>Export JSON</a>
            <a class="btn" href="/api/v1/projects/${p.id}/export?format=markdown" download>Export Markdown</a>
          </div>
        </div>

        <section class="card stack-sm">
          <div class="row-between">
            <div class="row-wrap">
              <strong class="mono">${esc(p.code)}</strong>
              <span class="badge">${esc(p.work_type)}</span>
              ${demoBadge(p.is_demo)}
              <span class="badge badge-primary">Stage: ${esc(p.operating_stage)}</span>
              ${statusBadge(p.status)}
              ${statusBadge(p.operational_control)}
            </div>
            <div class="row-wrap">
              ${p.operational_control === "active" ? `
                <button type="button" class="btn btn-owner" id="btn-ctrl-pause">Pause Work (Zak)</button>
                <button type="button" class="btn btn-danger" id="btn-ctrl-stop">Emergency Stop (Zak)</button>
              ` : p.operational_control !== "closed" ? `
                <button type="button" class="btn btn-success" id="btn-ctrl-resume">Resume Work (Zak)</button>
              ` : ""}
            </div>
          </div>
          <h1 style="margin:0;">${esc(p.title)}</h1>
          <div class="text-small">
            Commander: <strong>${esc(p.commander_name)} (${esc(p.commander_marvel)})</strong> •
            Requestor: <strong>${esc(p.requestor)}</strong> •
            Priority: <strong>${esc(p.priority)}</strong> •
            Sensitivity: <strong>${esc(p.data_sensitivity)}</strong>
          </div>
        </section>

        ${haltBanner}

        <div class="tabs-bar" role="tablist" aria-label="Project workspace sections">
          ${TABS.map((t) => `
            <button type="button" role="tab" aria-selected="${activeTab === t.id}" class="tab-btn ${activeTab === t.id ? "active" : ""}" data-tab="${t.id}">
              ${esc(t.label)}
            </button>
          `).join("")}
        </div>

        <div id="ws-tab-panel">${tabBody}</div>
      </div>
    `;

    container.querySelector("#ws-back")?.addEventListener("click", () => navigate("projects"));
    container.querySelectorAll("[data-tab]").forEach((btn) => {
      btn.addEventListener("click", () => {
        activeTab = btn.dataset.tab;
        state.projectTab = activeTab;
        renderWorkspace(ws);
      });
    });

    // Owner Controls: Pause / Resume / Stop
    const openControlModal = (control, title, btnClass) => {
      openModal(
        title,
        `
        <form id="ctrl-form" class="stack-md">
          <div class="alert alert-owner">Authority rule (docs/03 §2, docs/07 §6): Only <strong>Zak (Owner)</strong> can pause, resume, or stop project operations.</div>
          <div class="field">
            <label for="ctrl-reason">Mandatory Audit Reason *</label>
            <textarea id="ctrl-reason" name="reason" required placeholder="Explain why work is being ${control === "active" ? "resumed" : control}..."></textarea>
          </div>
          <div class="row-wrap" style="justify-content:flex-end;">
            <button type="button" class="btn" id="ctrl-cancel">Cancel</button>
            <button type="submit" class="btn ${btnClass}">Confirm</button>
          </div>
        </form>
        `,
        (root) => {
          root.querySelector("#ctrl-cancel")?.addEventListener("click", closeModal);
          root.querySelector("#ctrl-form")?.addEventListener("submit", async (e) => {
            e.preventDefault();
            try {
              await api.post(`/api/v1/projects/${p.id}/control`, {
                control,
                reason: root.querySelector("#ctrl-reason").value,
              });
              closeModal();
              showToast(`Project operational control set to ${control.toUpperCase()}.`, "success");
              reload();
            } catch (err) {
              showToast(err.message, "error");
            }
          });
        }
      );
    };
    container.querySelector("#btn-ctrl-pause")?.addEventListener("click", () => openControlModal("paused", `Pause ${p.code}`, "btn-owner"));
    container.querySelector("#btn-ctrl-stop")?.addEventListener("click", () => openControlModal("stopped", `Emergency Stop ${p.code}`, "btn-danger"));
    container.querySelector("#btn-ctrl-resume")?.addEventListener("click", () => openControlModal("active", `Resume ${p.code}`, "btn-success"));

    bindTabHandlers(container, ws, reload, roleOptions);
  };

  await reload(activeTab);
}

/* ---------------- Tab Renderers ---------------- */

function renderBriefTab(ws) {
  const p = ws.project;
  return `
    <div class="stack-lg">
      <section class="card stack-sm">
        <div class="card-header">
          <h2>Intake Brief &amp; Scope Definition</h2>
          <button type="button" class="btn btn-primary" id="btn-edit-def">Update Stage / Scope</button>
        </div>
        <div class="kv-grid">
          <div class="kv-box"><div class="kv-label">Problem / Opportunity</div><div>${esc(p.problem_statement)}</div></div>
          <div class="kv-box"><div class="kv-label">Desired Outcome</div><div>${esc(p.desired_outcome)}</div></div>
          <div class="kv-box"><div class="kv-label">Scope Summary</div><div>${esc(p.scope_summary || "Not defined yet")}</div></div>
          <div class="kv-box"><div class="kv-label">Explicit Exclusions</div><div>${esc(p.exclusions || "None recorded")}</div></div>
          <div class="kv-box"><div class="kv-label">Constraints</div><div>${esc(p.constraints || "None recorded")}</div></div>
          <div class="kv-box"><div class="kv-label">Target Users &amp; Timing</div><div>${esc(p.target_users || "—")} • ${esc(p.target_timing || "—")}</div></div>
        </div>
      </section>

      <section class="card stack-sm">
        <div class="card-header">
          <h2>Requirements &amp; Acceptance Criteria (${ws.requirements.length})</h2>
          <button type="button" class="btn btn-primary" id="btn-add-req">+ Add Requirement</button>
        </div>
        ${ws.requirements.length
          ? ws.requirements.map((r) => `
              <div class="item-row item-row-muted">
                <div class="row-between">
                  <div class="row-wrap">
                    <strong class="mono">${esc(r.code)}</strong>
                    <span class="badge">${esc(r.req_type)}</span>
                    <span class="badge">${esc(r.priority)}</span>
                  </div>
                  ${statusBadge(r.status)}
                </div>
                <div><strong>${esc(r.title)}</strong> — ${esc(r.description)}</div>
                <div class="text-small"><strong>Acceptance Criteria:</strong> ${esc(r.acceptance_criteria)}</div>
              </div>
            `).join("")
          : `<div class="empty-state">No requirements captured yet.</div>`}
      </section>

      <div class="grid-2">
        <section class="card stack-sm">
          <div class="card-header">
            <h2>Assumptions &amp; Clarifications (${ws.assumptions.length})</h2>
            <button type="button" class="btn" id="btn-add-assumption">+ Add Assumption</button>
          </div>
          ${ws.assumptions.length
            ? ws.assumptions.map((a) => `
                <div class="item-row item-row-muted">
                  <div class="row-between">
                    <span class="badge">Confidence: ${esc(a.confidence)}</span>
                    ${statusBadge(a.status)}
                  </div>
                  <div><strong>${esc(a.statement)}</strong></div>
                  ${a.clarification_question ? `<div class="text-small">Question: ${esc(a.clarification_question)}</div>` : ""}
                  ${a.validation_plan ? `<div class="text-small">Validation: ${esc(a.validation_plan)}</div>` : ""}
                  ${a.status === "open" ? `
                    <div class="row-wrap">
                      <button type="button" class="btn btn-success" data-resolve-assump="${a.id}" data-astatus="validated">Mark Validated</button>
                      <button type="button" class="btn btn-danger" data-resolve-assump="${a.id}" data-astatus="invalidated">Mark Invalidated</button>
                    </div>
                  ` : `<div class="text-small">Resolution: ${esc(a.resolution_notes || a.status)}</div>`}
                </div>
              `).join("")
            : `<div class="empty-state">No assumptions recorded.</div>`}
        </section>

        <section class="card stack-sm">
          <div class="card-header">
            <h2>Discovery Evidence Register (${ws.discovery_evidence.length})</h2>
            <button type="button" class="btn" id="btn-add-evidence">+ Log Evidence</button>
          </div>
          ${ws.discovery_evidence.length
            ? ws.discovery_evidence.map((e) => `
                <div class="item-row item-row-muted">
                  <div class="row-between">
                    <span class="badge badge-primary">${esc(e.epistemic_type)}</span>
                    <span class="badge">${esc(e.sensitivity)}</span>
                  </div>
                  <div><strong>${esc(e.title)}</strong></div>
                  <div class="text-small">${esc(e.summary)}</div>
                  ${e.source_reference ? `<div class="text-small">Source: ${esc(e.source_reference)}</div>` : ""}
                </div>
              `).join("")
            : `<div class="empty-state">No discovery evidence logged yet.</div>`}
        </section>
      </div>
    </div>
  `;
}

function renderPlanTab(ws) {
  return `
    <div class="stack-lg">
      <section class="card stack-sm">
        <div class="card-header">
          <h2>Milestones (${ws.milestones.length})</h2>
          <button type="button" class="btn btn-primary" id="btn-add-milestone">+ Add Milestone</button>
        </div>
        ${ws.milestones.length
          ? `<div class="grid-2">${ws.milestones.map((m) => `
              <div class="item-row item-row-muted">
                <div class="row-between">
                  <strong class="mono">${esc(m.code)}: ${esc(m.title)}</strong>
                  ${statusBadge(m.status)}
                </div>
                <div class="text-small">${esc(m.description)}</div>
                <div class="text-small"><strong>Exit Criteria:</strong> ${esc(m.exit_criteria)}</div>
                <div class="text-small tabular">Progress: <strong>${m.done_items}/${m.total_items}</strong> verified items</div>
              </div>
            `).join("")}</div>`
          : `<div class="empty-state">No milestones defined yet.</div>`}
      </section>

      <section class="card stack-sm">
        <div class="card-header">
          <h2>Work Items &amp; Sirfaraz Assignments (${ws.work_items.length})</h2>
          <button type="button" class="btn btn-primary" id="btn-add-wi">+ Assign Work Item</button>
        </div>
        ${ws.work_items.length
          ? ws.work_items.map((w) => `
              <article class="item-row">
                <div class="row-between">
                  <div class="row-wrap">
                    <strong class="mono">${esc(w.code)}</strong>
                    ${w.milestone_code ? `<span class="badge">${esc(w.milestone_code)}</span>` : ""}
                    <span class="badge">${esc(w.priority)}</span>
                    <span class="badge">Risk: ${esc(w.risk_level)}</span>
                  </div>
                  ${statusBadge(w.status)}
                </div>
                <h3 style="margin:0;">${esc(w.title)}</h3>
                <div class="text-small">${esc(w.objective)}</div>
                <div class="text-small"><strong>Acceptance Criteria:</strong> ${esc(w.acceptance_criteria)}</div>
                <div class="row-wrap text-small">
                  <span>Owner: <strong>${esc(w.owner_role_name)}</strong> (${executionModeBadge(w.owner_capability)})</span>
                  <span>• Independent Reviewer: <strong>${esc(w.reviewer_role_name || "Unassigned")}</strong></span>
                </div>
                ${(w.dependencies || []).length ? `
                  <div class="row-wrap text-small">
                    <strong>Depends on:</strong>
                    ${w.dependencies.map((d) => `<span class="badge">${esc(d.depends_on_code)} (${esc(d.depends_on_status)})</span>`).join("")}
                  </div>
                ` : ""}
                <div class="row-wrap">
                  <button type="button" class="btn btn-primary" data-run-wi="${w.id}">Dispatch Specialist Run</button>
                  <button type="button" class="btn" data-ctx-wi="${w.id}">Context Package</button>
                  <button type="button" class="btn" data-trans-wi="${w.id}">Transition Status</button>
                  <button type="button" class="btn" data-dep-wi="${w.id}">+ Dependency</button>
                </div>
              </article>
            `).join("")
          : `<div class="empty-state">No work items assigned yet. Sirfaraz assigns bounded work items with independent reviewers.</div>`}
      </section>
    </div>
  `;
}

function renderRunsTab(ws) {
  return `
    <section class="card stack-md">
      <div class="card-header">
        <div>
          <h2>Specialist Execution &amp; Review History (${ws.specialist_runs.length})</h2>
          <div class="text-small">Clearly distinguishes Manual Human-Operated runs, Deterministic Local Analyzers (Non-LLM), Mock Drills, and External LLM runs.</div>
        </div>
      </div>
      ${ws.specialist_runs.length
        ? ws.specialist_runs.map((r) => `
            <article class="item-row">
              <div class="row-between">
                <div class="row-wrap">
                  <strong class="mono">RUN #${r.id} (Attempt ${r.attempt_number})</strong>
                  <span class="badge">${esc(r.work_item_code)}</span>
                  ${executionModeBadge(r.execution_mode)}
                </div>
                ${statusBadge(r.status)}
              </div>
              <div><strong>${esc(r.role_name)}</strong> → ${esc(r.work_item_title)}</div>
              <div class="text-small">
                Independent Reviewer: <strong>${esc(r.reviewer_role_name || "Must assign before approval")}</strong> •
                Started by ${esc(r.started_by)} • ${fmtTime(r.created_at)}
              </div>
              ${r.output?.execution_disclaimer ? `<div class="alert alert-demo">${esc(r.output.execution_disclaimer)}</div>` : ""}
              ${r.output?.work_performed ? `
                <div class="kv-box">
                  <div class="kv-label">Work Performed</div>
                  <div style="white-space:pre-line;">${esc(r.output.work_performed)}</div>
                </div>
              ` : ""}
              ${(r.output?.risks_and_blockers || []).length ? `
                <div class="alert alert-danger">
                  <strong>Risks / Blockers Flagged:</strong>
                  <ul style="margin:6px 0 0 18px;">
                    ${r.output.risks_and_blockers.map((x) => `<li>${esc(x)}</li>`).join("")}
                  </ul>
                </div>
              ` : ""}
              ${r.failure_reason ? `<div class="alert alert-danger"><strong>Failure / Timeout:</strong> ${esc(r.failure_reason)}</div>` : ""}
              ${r.escalation_notes ? `<div class="alert alert-owner"><strong>Escalation / Blocker Note:</strong> ${esc(r.escalation_notes)}</div>` : ""}
              ${r.review_notes ? `<div class="alert alert-success"><strong>Independent Review (${esc(r.reviewed_by)}):</strong> ${esc(r.review_notes)}</div>` : ""}

              <div class="row-wrap">
                ${r.status === "packaged" ? `<button type="button" class="btn btn-primary" data-submit-run="${r.id}">Submit Manual Output</button>` : ""}
                ${r.status === "submitted" || r.status === "in_review" ? `<button type="button" class="btn btn-success" data-review-run="${r.id}">Independent Review</button>` : ""}
                ${["failed", "timed_out", "changes_requested", "escalated", "blocked"].includes(r.status)
                  ? `<button type="button" class="btn btn-primary" data-retry-wi="${r.work_item_id}" data-retry-mode="${esc(r.execution_mode)}">Retry Run</button>` : ""}
                ${!["approved", "escalated"].includes(r.status)
                  ? `<button type="button" class="btn btn-owner" data-esc-run="${r.id}">Escalate / Block</button>` : ""}
              </div>
            </article>
          `).join("")
        : `<div class="empty-state">No specialist runs dispatched yet. Go to "2. Plan &amp; Work Items" to dispatch a run.</div>`}
    </section>
  `;
}

function renderDecisionsTab(ws) {
  return `
    <div class="stack-lg">
      <section class="card stack-sm">
        <div class="card-header">
          <h2>Decision Register (${ws.decisions.length})</h2>
          <button type="button" class="btn btn-primary" id="btn-add-decision">+ Record Decision</button>
        </div>
        ${ws.decisions.length
          ? ws.decisions.map((d) => `
              <div class="item-row item-row-muted">
                <div class="row-between">
                  <div class="row-wrap">
                    <strong class="mono">${esc(d.code)}</strong>
                    <span class="badge">${esc(d.decision_class)}</span>
                    <span class="badge badge-owner">Authority: ${esc(d.required_tier)}</span>
                  </div>
                  ${statusBadge(d.status)}
                </div>
                <div><strong>${esc(d.statement)}</strong></div>
                <div class="text-small">${esc(d.context)}</div>
                ${d.recommendation ? `<div class="text-small"><strong>Recommendation:</strong> ${esc(d.recommendation)}</div>` : ""}
                ${d.rationale ? `<div class="text-small"><strong>Recorded Rationale (${esc(d.decided_by)}):</strong> ${esc(d.rationale)}</div>` : ""}
                ${d.status === "proposed" ? `
                  <div class="row-wrap">
                    <button type="button" class="btn btn-success" data-decide-id="${d.id}" data-dstatus="approved">Approve Decision</button>
                    <button type="button" class="btn btn-danger" data-decide-id="${d.id}" data-dstatus="rejected">Reject Decision</button>
                  </div>
                ` : ""}
              </div>
            `).join("")
          : `<div class="empty-state">No decisions logged yet.</div>`}
      </section>

      <section class="card stack-sm">
        <div class="card-header">
          <h2>Project Approval Requests (${ws.approvals.length})</h2>
          <button type="button" class="btn btn-owner" id="btn-add-approval">+ Request Human Approval</button>
        </div>
        ${ws.approvals.length
          ? ws.approvals.map((a) => `
              <div class="item-row">
                <div class="row-between">
                  <div class="row-wrap">
                    <strong class="mono">APR-${a.id}</strong>
                    <span class="badge">${esc(a.approval_type)}</span>
                    <span class="badge badge-owner">Required: ${esc(a.required_tier)}</span>
                  </div>
                  ${statusBadge(a.status)}
                </div>
                <div><strong>${esc(a.title)}</strong></div>
                <div class="text-small"><strong>Decision Needed:</strong> ${esc(a.what_is_needed)}</div>
                <div class="text-small"><strong>Exact Authorization:</strong> ${esc(a.exact_authorization)}</div>
                ${a.status === "pending" ? `
                  <div class="row-wrap">
                    <button type="button" class="btn btn-success" data-ws-apr="${a.id}" data-action="approve">Approve</button>
                    <button type="button" class="btn btn-danger" data-ws-apr="${a.id}" data-action="reject">Reject</button>
                  </div>
                ` : `<div class="text-small">Resolved by ${esc(a.resolved_by)}: ${esc(a.resolution_notes)}</div>`}
              </div>
            `).join("")
          : `<div class="empty-state">No approval requests raised for this project.</div>`}
      </section>
    </div>
  `;
}

function renderQualityTab(ws) {
  const h = ws.handover;
  return `
    <div class="stack-lg">
      <section class="card stack-sm">
        <div class="card-header">
          <h2>Quality Gates A–G (docs/08 §2)</h2>
        </div>
        <div class="grid-2">
          ${ws.quality_gates.map((g) => `
            <div class="item-row item-row-muted">
              <div class="row-between">
                <strong>Gate ${esc(g.gate_code)}: ${esc(g.gate_name)}</strong>
                ${statusBadge(g.status)}
              </div>
              <div class="text-small">${esc(g.criteria)}</div>
              ${g.evidence_notes ? `<div class="text-small"><strong>Evidence:</strong> ${esc(g.evidence_notes)} (${esc(g.evaluated_by)})</div>` : ""}
              <div><button type="button" class="btn" data-eval-gate="${esc(g.gate_code)}">Evaluate Gate ${esc(g.gate_code)}</button></div>
            </div>
          `).join("")}
        </div>
      </section>

      <div class="grid-2">
        <section class="card stack-sm">
          <div class="card-header">
            <h2>Risk Register (${ws.risks.length})</h2>
            <button type="button" class="btn btn-primary" id="btn-add-risk">+ Register Risk</button>
          </div>
          ${ws.risks.length
            ? ws.risks.map((r) => `
                <div class="item-row item-row-muted">
                  <div class="row-between">
                    <div class="row-wrap">
                      <strong class="mono">${esc(r.code)}</strong>
                      <span class="badge">${esc(r.category)}</span>
                      <span class="badge ${r.impact === "high" || r.impact === "critical" ? "badge-danger" : ""}">L:${esc(r.likelihood)} / I:${esc(r.impact)}</span>
                    </div>
                    ${statusBadge(r.status)}
                  </div>
                  <div><strong>${esc(r.description)}</strong></div>
                  <div class="text-small"><strong>Mitigation:</strong> ${esc(r.mitigation)}</div>
                  <div class="text-small">Owner: ${esc(r.owner_role_name)} • Acceptance: ${esc(r.acceptance_authority)}</div>
                  ${r.status !== "closed" ? `
                    <div class="row-wrap">
                      <button type="button" class="btn" data-risk-upd="${r.id}" data-rstatus="mitigating">Mitigating</button>
                      <button type="button" class="btn btn-owner" data-risk-upd="${r.id}" data-rstatus="accepted">Accept Risk</button>
                      <button type="button" class="btn btn-success" data-risk-upd="${r.id}" data-rstatus="closed">Close</button>
                    </div>
                  ` : ""}
                </div>
              `).join("")
            : `<div class="empty-state">No risks logged yet.</div>`}
        </section>

        <section class="card stack-sm">
          <div class="card-header">
            <h2>Independent Verifications (${ws.verifications.length})</h2>
            <button type="button" class="btn btn-primary" id="btn-add-verif">+ Record Check</button>
          </div>
          ${ws.verifications.length
            ? ws.verifications.map((v) => `
                <div class="item-row item-row-muted">
                  <div class="row-between">
                    <div class="row-wrap">
                      <span class="badge">${esc(v.category)}</span>
                      ${v.work_item_code ? `<span class="badge">${esc(v.work_item_code)}</span>` : ""}
                      ${v.defect_severity !== "none" ? `<span class="badge badge-danger">Defect: ${esc(v.defect_severity)}</span>` : ""}
                    </div>
                    ${statusBadge(v.outcome)}
                  </div>
                  <div><strong>${esc(v.title)}</strong></div>
                  <div class="text-small">${esc(v.evidence_summary)}</div>
                  <div class="text-small">Verifier: <strong>${esc(v.verifier_role_name)}</strong> • Method: ${esc(v.command_or_method || "Recorded check")}</div>
                </div>
              `).join("")
            : `<div class="empty-state">No verification checks recorded yet.</div>`}
        </section>
      </div>

      <section class="card stack-sm">
        <div class="card-header">
          <h2>Release Readiness &amp; Rollback Gate (${ws.releases.length})</h2>
          <button type="button" class="btn btn-primary" id="btn-prep-release">+ Prepare Release Package</button>
        </div>
        ${ws.releases.length
          ? ws.releases.map((rel) => `
              <div class="item-row">
                <div class="row-between">
                  <strong class="mono">${esc(rel.version)} — ${esc(rel.title)}</strong>
                  ${statusBadge(rel.status)}
                </div>
                <div class="text-small"><strong>Inventory:</strong> ${esc(rel.package_inventory)}</div>
                <div class="text-small"><strong>Rollback Plan:</strong> ${esc(rel.rollback_plan)}</div>
                ${(rel.blockers || []).length ? `
                  <div class="alert alert-danger">
                    <strong>Active Release Blockers (docs/08 §8):</strong>
                    <ul style="margin:6px 0 0 18px;">
                      ${rel.blockers.map((b) => `<li><code>${esc(b.rule)}</code>: ${esc(b.message)}</li>`).join("")}
                    </ul>
                  </div>
                ` : `<div class="alert alert-success">All 6 MYXMEN release blockers are clear.</div>`}
                ${rel.status !== "released" ? `
                  <div><button type="button" class="btn btn-owner" data-exec-release="${rel.id}">Execute Release (Zak Only)</button></div>
                ` : `<div class="text-small">Released by <strong>${esc(rel.released_by)}</strong> at ${fmtTime(rel.released_at)}</div>`}
              </div>
            `).join("")
          : `<div class="empty-state">No release package prepared yet. Preparing a release evaluates all 6 mandatory release blockers deterministically.</div>`}
      </section>

      <section class="card stack-sm">
        <div class="card-header">
          <h2>Final Handover &amp; Controlled Project Closure</h2>
          <button type="button" class="btn btn-primary" id="btn-save-handover">${h ? "Update Handover Dossier" : "+ Prepare Handover Dossier"}</button>
        </div>
        ${h ? `
          <div class="kv-grid">
            <div class="kv-box"><div class="kv-label">Deliverable Inventory</div><div>${esc(h.deliverable_inventory)}</div></div>
            <div class="kv-box"><div class="kv-label">Operator Instructions</div><div>${esc(h.operator_instructions)}</div></div>
            <div class="kv-box"><div class="kv-label">Verification Summary</div><div>${esc(h.verification_summary)}</div></div>
            <div class="kv-box"><div class="kv-label">Known Limitations (Disclosed)</div><div>${esc(h.known_limitations)}</div></div>
          </div>
          <div class="row-between">
            <div>Acceptance Status: ${statusBadge(h.acceptance_status)} ${h.accepted_by ? `by <strong>${esc(h.accepted_by)}</strong>` : ""}</div>
            ${h.acceptance_status === "pending" ? `<button type="button" class="btn btn-success" id="btn-accept-handover">Accept Delivery &amp; Close Project (Zak)</button>` : ""}
          </div>
        ` : `<div class="empty-state">No handover dossier prepared yet. A project cannot be closed without a handover record disclosing deliverables and limitations (docs/02 §9).</div>`}
      </section>
    </div>
  `;
}

function renderArtifactsTab(ws) {
  return `
    <div class="stack-lg">
      <section class="card stack-sm">
        <div class="card-header">
          <h2>Versioned Artifacts &amp; Evidence (${ws.artifacts.length})</h2>
          <button type="button" class="btn btn-primary" id="btn-add-artifact">+ Record Artifact</button>
        </div>
        ${ws.artifacts.length
          ? ws.artifacts.map((a) => `
              <div class="item-row item-row-muted">
                <div class="row-between">
                  <div class="row-wrap">
                    <strong>${esc(a.title)}</strong>
                    <span class="badge">v${a.version}</span>
                    <span class="badge">${esc(a.artifact_type)}</span>
                    ${a.work_item_code ? `<span class="badge badge-primary">${esc(a.work_item_code)}</span>` : ""}
                  </div>
                  ${statusBadge(a.verification_status)}
                </div>
                <div class="text-small">
                  Author: <strong>${esc(a.author_name)}</strong> • SHA-256: <code class="mono">${esc(a.content_sha256.slice(0, 16))}…</code> • ${fmtTime(a.created_at)}
                </div>
                ${a.content ? `<pre>${esc(a.content.slice(0, 900))}${a.content.length > 900 ? "\n…(truncated; export project for full content)" : ""}</pre>` : ""}
              </div>
            `).join("")
          : `<div class="empty-state">No artifacts recorded yet.</div>`}
      </section>

      <section class="card stack-sm">
        <div class="card-header">
          <h2>Project Immutable Audit History (${ws.audit_events.length})</h2>
        </div>
        ${ws.audit_events.map((ev) => `
          <div class="item-row item-row-muted">
            <div class="row-between">
              <div class="row-wrap">
                <strong>${esc(ev.actor_name)}</strong>
                <span class="badge">${esc(ev.actor_tier)}</span>
                <span class="badge badge-primary">${esc(ev.action)}</span>
              </div>
              <span class="text-small mono">${fmtTime(ev.timestamp_utc)}</span>
            </div>
            <div class="text-small">${esc(ev.reason)}</div>
          </div>
        `).join("")}
      </section>
    </div>
  `;
}

/* ---------------- Tab Event Handlers ---------------- */

function bindTabHandlers(container, ws, reload, roleOptions) {
  const p = ws.project;
  const v = state.vocabularies || {};

  // Brief Tab handlers
  container.querySelector("#btn-edit-def")?.addEventListener("click", () => {
    const stages = v.operating_stages || ["receive", "clarify", "discover", "define", "plan", "approve", "produce", "verify", "release", "handover", "learn"];
    const statuses = v.statuses || ["Proposed", "Needs Clarification", "Ready for Planning", "Planned", "Awaiting Approval", "Ready", "In Progress", "Blocked", "In Review", "Changes Requested", "Verified", "Ready for Release", "Released", "Delivered", "Accepted", "Rejected", "Cancelled"];
    openModal(
      `Update Stage & Scope — ${p.code}`,
      `
      <form id="edit-def-form" class="stack-md">
        <div class="form-row-2">
          <div class="field">
            <label for="ed-stage">Operating Stage</label>
            <select id="ed-stage" name="operating_stage">
              ${stages.map((s) => `<option value="${s}" ${p.operating_stage === s ? "selected" : ""}>${esc(s)}</option>`).join("")}
            </select>
          </div>
          <div class="field">
            <label for="ed-status">Controlled Status</label>
            <select id="ed-status" name="status">
              ${statuses.map((s) => `<option value="${s}" ${p.status === s ? "selected" : ""}>${esc(s)}</option>`).join("")}
            </select>
          </div>
        </div>
        <div class="field"><label for="ed-scope">Scope Summary</label><textarea id="ed-scope" name="scope_summary">${esc(p.scope_summary)}</textarea></div>
        <div class="field"><label for="ed-excl">Explicit Exclusions</label><textarea id="ed-excl" name="exclusions">${esc(p.exclusions)}</textarea></div>
        <div class="field"><label for="ed-cons">Constraints</label><input id="ed-cons" name="constraints" value="${esc(p.constraints)}" /></div>
        <div class="field"><label for="ed-reason">Audit Reason *</label><input id="ed-reason" name="reason" required placeholder="Why is stage/status/scope being updated?" /></div>
        <div class="row-wrap" style="justify-content:flex-end;">
          <button type="button" class="btn" id="ed-cancel">Cancel</button>
          <button type="submit" class="btn btn-primary">Save Changes</button>
        </div>
      </form>
      `,
      (root) => {
        root.querySelector("#ed-cancel")?.addEventListener("click", closeModal);
        root.querySelector("#edit-def-form")?.addEventListener("submit", async (e) => {
          e.preventDefault();
          try {
            await api.patch(`/api/v1/projects/${p.id}`, formDataObj(e.target));
            closeModal();
            showToast("Project definition updated.", "success");
            reload("brief");
          } catch (err) {
            showToast(err.message, "error");
          }
        });
      }
    );
  });

  container.querySelector("#btn-add-req")?.addEventListener("click", () => {
    openModal(
      "Add Requirement & Acceptance Criteria",
      `
      <form id="req-form" class="stack-md">
        <div class="form-row-2">
          <div class="field">
            <label for="rq-type">Type</label>
            <select id="rq-type" name="req_type">
              <option value="functional">Functional</option>
              <option value="non_functional">Non-Functional</option>
              <option value="constraint">Constraint</option>
              <option value="exclusion">Exclusion</option>
            </select>
          </div>
          <div class="field">
            <label for="rq-pri">Priority</label>
            <select id="rq-pri" name="priority">
              <option value="high">High</option><option value="critical">Critical</option><option value="medium" selected>Medium</option><option value="low">Low</option>
            </select>
          </div>
        </div>
        <div class="field"><label for="rq-title">Title *</label><input id="rq-title" name="title" required /></div>
        <div class="field"><label for="rq-desc">Description *</label><textarea id="rq-desc" name="description" required></textarea></div>
        <div class="field"><label for="rq-ac">Testable Acceptance Criteria *</label><textarea id="rq-ac" name="acceptance_criteria" required></textarea></div>
        <div class="row-wrap" style="justify-content:flex-end;">
          <button type="button" class="btn" id="rq-cancel">Cancel</button>
          <button type="submit" class="btn btn-primary">Save Requirement</button>
        </div>
      </form>
      `,
      (root) => {
        root.querySelector("#rq-cancel")?.addEventListener("click", closeModal);
        root.querySelector("#req-form")?.addEventListener("submit", async (e) => {
          e.preventDefault();
          try {
            await api.post(`/api/v1/projects/${p.id}/requirements`, formDataObj(e.target));
            closeModal();
            showToast("Requirement added.", "success");
            reload("brief");
          } catch (err) { showToast(err.message, "error"); }
        });
      }
    );
  });

  container.querySelector("#btn-add-assumption")?.addEventListener("click", () => {
    openModal(
      "Record Assumption / Clarification",
      `
      <form id="assump-form" class="stack-md">
        <div class="field"><label for="as-stmt">Assumption Statement *</label><textarea id="as-stmt" name="statement" required></textarea></div>
        <div class="field"><label for="as-q">Clarification Question</label><input id="as-q" name="clarification_question" /></div>
        <div class="form-row-2">
          <div class="field"><label for="as-conf">Confidence</label><select id="as-conf" name="confidence"><option value="medium">Medium</option><option value="high">High</option><option value="low">Low</option></select></div>
          <div class="field"><label for="as-owner">Owner Role</label><select id="as-owner" name="owner_role_id">${roleOptions(true)}</select></div>
        </div>
        <div class="field"><label for="as-plan">Validation Plan</label><input id="as-plan" name="validation_plan" /></div>
        <div class="row-wrap" style="justify-content:flex-end;">
          <button type="button" class="btn" id="as-cancel">Cancel</button>
          <button type="submit" class="btn btn-primary">Save Assumption</button>
        </div>
      </form>
      `,
      (root) => {
        root.querySelector("#as-cancel")?.addEventListener("click", closeModal);
        root.querySelector("#assump-form")?.addEventListener("submit", async (e) => {
          e.preventDefault();
          try {
            await api.post(`/api/v1/projects/${p.id}/assumptions`, formDataObj(e.target));
            closeModal();
            showToast("Assumption recorded.", "success");
            reload("brief");
          } catch (err) { showToast(err.message, "error"); }
        });
      }
    );
  });

  container.querySelectorAll("[data-resolve-assump]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      try {
        await api.patch(`/api/v1/assumptions/${btn.dataset.resolveAssump}`, {
          status: btn.dataset.astatus,
          resolution_notes: `Marked ${btn.dataset.astatus} during project review.`,
        });
        showToast(`Assumption marked ${btn.dataset.astatus}.`, "success");
        reload("brief");
      } catch (err) { showToast(err.message, "error"); }
    });
  });

  container.querySelector("#btn-add-evidence")?.addEventListener("click", () => {
    openModal(
      "Log Discovery Evidence (Epistemic Tagging)",
      `
      <form id="ev-form" class="stack-md">
        <div class="field"><label for="ev-title">Title *</label><input id="ev-title" name="title" required /></div>
        <div class="form-row-2">
          <div class="field">
            <label for="ev-type">Epistemic Type *</label>
            <select id="ev-type" name="epistemic_type">
              <option value="verified_fact">Verified Fact</option>
              <option value="source_backed" selected>Source-Backed Finding</option>
              <option value="human_supplied">Human-Supplied Info</option>
              <option value="hypothesis">Hypothesis</option>
              <option value="assumption">Assumption</option>
              <option value="unknown">Unknown</option>
            </select>
          </div>
          <div class="field">
            <label for="ev-sens">Sensitivity</label>
            <select id="ev-sens" name="sensitivity"><option value="internal">Internal</option><option value="public">Public</option><option value="confidential">Confidential</option><option value="restricted">Restricted</option></select>
          </div>
        </div>
        <div class="field"><label for="ev-sum">Summary *</label><textarea id="ev-sum" name="summary" required></textarea></div>
        <div class="field"><label for="ev-src">Source Reference</label><input id="ev-src" name="source_reference" /></div>
        <div class="row-wrap" style="justify-content:flex-end;">
          <button type="button" class="btn" id="ev-cancel">Cancel</button>
          <button type="submit" class="btn btn-primary">Save Evidence</button>
        </div>
      </form>
      `,
      (root) => {
        root.querySelector("#ev-cancel")?.addEventListener("click", closeModal);
        root.querySelector("#ev-form")?.addEventListener("submit", async (e) => {
          e.preventDefault();
          try {
            await api.post(`/api/v1/projects/${p.id}/evidence`, formDataObj(e.target));
            closeModal();
            showToast("Discovery evidence logged.", "success");
            reload("brief");
          } catch (err) { showToast(err.message, "error"); }
        });
      }
    );
  });

  // Plan Tab handlers
  container.querySelector("#btn-add-milestone")?.addEventListener("click", () => {
    openModal(
      "Create Milestone",
      `
      <form id="ms-form" class="stack-md">
        <div class="field"><label for="ms-title">Milestone Title *</label><input id="ms-title" name="title" required /></div>
        <div class="field"><label for="ms-desc">Description</label><textarea id="ms-desc" name="description"></textarea></div>
        <div class="field"><label for="ms-exit">Measurable Exit Criteria *</label><textarea id="ms-exit" name="exit_criteria" required></textarea></div>
        <div class="row-wrap" style="justify-content:flex-end;">
          <button type="button" class="btn" id="ms-cancel">Cancel</button>
          <button type="submit" class="btn btn-primary">Create Milestone</button>
        </div>
      </form>
      `,
      (root) => {
        root.querySelector("#ms-cancel")?.addEventListener("click", closeModal);
        root.querySelector("#ms-form")?.addEventListener("submit", async (e) => {
          e.preventDefault();
          try {
            await api.post(`/api/v1/projects/${p.id}/milestones`, formDataObj(e.target));
            closeModal();
            showToast("Milestone created.", "success");
            reload("plan");
          } catch (err) { showToast(err.message, "error"); }
        });
      }
    );
  });

  container.querySelector("#btn-add-wi")?.addEventListener("click", () => {
    const msOpts = `<option value="">Unlinked</option>` +
      ws.milestones.map((m) => `<option value="${m.id}">${esc(m.code)} — ${esc(m.title)}</option>`).join("");
    openModal(
      "Sirfaraz Work Item Assignment",
      `
      <form id="wi-form" class="stack-md">
        <div class="alert">Enforces docs/02 §7: One accountable specialist owner and a <strong>separate</strong> independent reviewer (no self-approval).</div>
        <div class="field"><label for="wi-title">Work Item Title *</label><input id="wi-title" name="title" required /></div>
        <div class="field"><label for="wi-obj">Objective *</label><textarea id="wi-obj" name="objective" required></textarea></div>
        <div class="field"><label for="wi-ac">Acceptance Criteria *</label><textarea id="wi-ac" name="acceptance_criteria" required></textarea></div>
        <div class="form-row-2">
          <div class="field"><label for="wi-owner">Accountable Specialist *</label><select id="wi-owner" name="owner_role_id" required>${roleOptions(false)}</select></div>
          <div class="field"><label for="wi-rev">Independent Reviewer (!= Owner)</label><select id="wi-rev" name="reviewer_role_id">${roleOptions(true)}</select></div>
        </div>
        <div class="form-row-2">
          <div class="field"><label for="wi-ms">Milestone</label><select id="wi-ms" name="milestone_id">${msOpts}</select></div>
          <div class="field"><label for="wi-pri">Priority</label><select id="wi-pri" name="priority"><option value="high">High</option><option value="medium" selected>Medium</option><option value="critical">Critical</option><option value="low">Low</option></select></div>
        </div>
        <div class="field"><label for="wi-exp">Expected Artifacts</label><input id="wi-exp" name="expected_artifacts" placeholder="e.g., Audit Report, Architecture Spec, Verified Code" /></div>
        <div class="row-wrap" style="justify-content:flex-end;">
          <button type="button" class="btn" id="wi-cancel">Cancel</button>
          <button type="submit" class="btn btn-primary">Assign Work Item</button>
        </div>
      </form>
      `,
      (root) => {
        root.querySelector("#wi-cancel")?.addEventListener("click", closeModal);
        root.querySelector("#wi-form")?.addEventListener("submit", async (e) => {
          e.preventDefault();
          try {
            await api.post(`/api/v1/projects/${p.id}/work-items`, formDataObj(e.target));
            closeModal();
            showToast("Work item assigned by command.", "success");
            reload("plan");
          } catch (err) { showToast(err.message, "error"); }
        });
      }
    );
  });

  container.querySelectorAll("[data-ctx-wi]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      try {
        const pkg = await api.get(`/api/v1/work-items/${btn.dataset.ctxWi}/context-package`);
        openModal(
          `Sirfaraz Context Package — ${pkg.task_assignment.code}`,
          `
          <div class="stack-md">
            <div class="row-wrap">
              <button type="button" class="btn btn-primary" id="copy-ctx-md">Copy Markdown Brief</button>
              <button type="button" class="btn" id="copy-ctx-json">Copy Full JSON</button>
            </div>
            <pre>${esc(pkg.markdown)}</pre>
          </div>
          `,
          (root) => {
            root.querySelector("#copy-ctx-md")?.addEventListener("click", async () => {
              await copyText(pkg.markdown);
              showToast("Copied Markdown Context Package.", "success");
            });
            root.querySelector("#copy-ctx-json")?.addEventListener("click", async () => {
              await copyText(JSON.stringify(pkg, null, 2));
              showToast("Copied JSON Context Package.", "success");
            });
          }
        );
      } catch (err) { showToast(err.message, "error"); }
    });
  });

  container.querySelectorAll("[data-trans-wi]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const wi = ws.work_items.find((x) => x.id === Number(btn.dataset.transWi));
      const statuses = v.statuses || ["Planned", "Ready", "In Progress", "Blocked", "In Review", "Changes Requested", "Verified", "Ready for Release", "Released", "Delivered", "Accepted", "Rejected", "Cancelled"];
      openModal(
        `Transition Status — ${wi.code} (Current: ${wi.status})`,
        `
        <form id="tr-form" class="stack-md">
          <div class="field">
            <label for="tr-st">New Controlled Status *</label>
            <select id="tr-st" name="status">
              ${statuses.map((s) => `<option value="${s}" ${s === wi.status ? "selected" : ""}>${esc(s)}</option>`).join("")}
            </select>
          </div>
          <div class="field"><label for="tr-reason">Mandatory Audit Reason *</label><input id="tr-reason" name="reason" required placeholder="Why is this status changing?" /></div>
          <div class="field"><label for="tr-ev">Evidence Summary (required for Verified / Delivered / Accepted)</label><textarea id="tr-ev" name="evidence_summary">${esc(wi.evidence_summary)}</textarea></div>
          <div class="row-wrap" style="justify-content:flex-end;">
            <button type="button" class="btn" id="tr-cancel">Cancel</button>
            <button type="submit" class="btn btn-primary">Apply Transition</button>
          </div>
        </form>
        `,
        (root) => {
          root.querySelector("#tr-cancel")?.addEventListener("click", closeModal);
          root.querySelector("#tr-form")?.addEventListener("submit", async (e) => {
            e.preventDefault();
            try {
              await api.post(`/api/v1/work-items/${wi.id}/transition`, formDataObj(e.target));
              closeModal();
              showToast(`Updated ${wi.code} status.`, "success");
              reload("plan");
            } catch (err) { showToast(err.message, "error"); }
          });
        }
      );
    });
  });

  container.querySelectorAll("[data-dep-wi]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const wi = ws.work_items.find((x) => x.id === Number(btn.dataset.depWi));
      const others = ws.work_items.filter((x) => x.id !== wi.id);
      if (!others.length) {
        showToast("Create another work item first to add a dependency.", "error");
        return;
      }
      openModal(
        `Add Dependency for ${wi.code}`,
        `
        <form id="dep-form" class="stack-md">
          <div class="field">
            <label for="dp-target">${esc(wi.code)} depends on:</label>
            <select id="dp-target" name="depends_on_item_id">
              ${others.map((o) => `<option value="${o.id}">${esc(o.code)} — ${esc(o.title)} (${esc(o.status)})</option>`).join("")}
            </select>
          </div>
          <div class="row-wrap" style="justify-content:flex-end;">
            <button type="button" class="btn" id="dp-cancel">Cancel</button>
            <button type="submit" class="btn btn-primary">Link Dependency</button>
          </div>
        </form>
        `,
        (root) => {
          root.querySelector("#dp-cancel")?.addEventListener("click", closeModal);
          root.querySelector("#dep-form")?.addEventListener("submit", async (e) => {
            e.preventDefault();
            try {
              await api.post(`/api/v1/work-items/${wi.id}/dependencies`, formDataObj(e.target));
              closeModal();
              showToast("Dependency added.", "success");
              reload("plan");
            } catch (err) { showToast(err.message, "error"); }
          });
        }
      );
    });
  });

  container.querySelectorAll("[data-run-wi]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const wi = ws.work_items.find((x) => x.id === Number(btn.dataset.runWi));
      openModal(
        `Dispatch Specialist Run — ${wi.code} (${wi.owner_role_name})`,
        `
        <form id="run-form" class="stack-md">
          <div class="alert">Choose an explicit execution mode. MYXMEN labels every run honestly so manual work, local deterministic audits, and mock drills are never misrepresented as autonomous AI.</div>
          <div class="field">
            <label for="rn-mode">Execution Mode *</label>
            <select id="rn-mode" name="execution_mode">
              <option value="deterministic_local">Local Rule-Based Analyzer (Real Local Non-LLM Audit)</option>
              <option value="manual">Manual Workflow (Generate Context Package → Human Submission)</option>
              <option value="mock_demo">Mock Drill — Clearly Badged MOCK (Test Timeout/Failure/Retry)</option>
              <option value="openai_compatible">External OpenAI-Compatible Model (Requires MYXMEN_LLM_ENABLED=true)</option>
            </select>
          </div>
          <div class="field">
            <label for="rn-sim">Mock Drill Outcome (used only if Mock Drill selected)</label>
            <select id="rn-sim" name="simulate_outcome">
              <option value="success">Mock Success Submission</option>
              <option value="timeout">Mock Timeout (Tests Retry/Escalation)</option>
              <option value="failure">Mock Failure (Tests Recovery)</option>
            </select>
          </div>
          <div class="row-wrap" style="justify-content:flex-end;">
            <button type="button" class="btn" id="rn-cancel">Cancel</button>
            <button type="submit" class="btn btn-primary">Dispatch Run</button>
          </div>
        </form>
        `,
        (root) => {
          root.querySelector("#rn-cancel")?.addEventListener("click", closeModal);
          root.querySelector("#run-form")?.addEventListener("submit", async (e) => {
            e.preventDefault();
            try {
              const run = await api.post(`/api/v1/work-items/${wi.id}/runs`, formDataObj(e.target));
              closeModal();
              showToast(`Specialist Run #${run.id} (${run.execution_mode}) -> ${run.status}`, "success");
              reload("runs");
            } catch (err) { showToast(err.message, "error"); }
          });
        }
      );
    });
  });

  // Specialist Runs Tab handlers
  container.querySelectorAll("[data-submit-run]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const rid = Number(btn.dataset.submitRun);
      openModal(
        `Submit Manual Specialist Output (Run #${rid})`,
        `
        <form id="sub-form" class="stack-md">
          <div class="field"><label for="sb-work">Work Performed *</label><textarea id="sb-work" name="work_performed" required></textarea></div>
          <div class="field"><label for="sb-art">Artifacts Produced (one per line)</label><textarea id="sb-art" name="artifacts_produced" placeholder="e.g., Responsive Intake Screen v1"></textarea></div>
          <div class="field"><label for="sb-src">Sources &amp; Evidence (one per line)</label><textarea id="sb-src" name="sources_and_evidence"></textarea></div>
          <div class="field"><label for="sb-chk">Checks Performed (one per line)</label><textarea id="sb-chk" name="checks_performed"></textarea></div>
          <div class="field"><label for="sb-risk">Risks &amp; Blockers (one per line)</label><textarea id="sb-risk" name="risks_and_blockers"></textarea></div>
          <div class="field"><label for="sb-next">Suggested Next Action</label><input id="sb-next" name="suggested_next_action" value="Submit for independent review." /></div>
          <div class="row-wrap" style="justify-content:flex-end;">
            <button type="button" class="btn" id="sb-cancel">Cancel</button>
            <button type="submit" class="btn btn-primary">Submit Output for Review</button>
          </div>
        </form>
        `,
        (root) => {
          root.querySelector("#sb-cancel")?.addEventListener("click", closeModal);
          root.querySelector("#sub-form")?.addEventListener("submit", async (e) => {
            e.preventDefault();
            try {
              await api.post(`/api/v1/specialist-runs/${rid}/submit`, formDataObj(e.target));
              closeModal();
              showToast(`Manual output submitted on Run #${rid}.`, "success");
              reload("runs");
            } catch (err) { showToast(err.message, "error"); }
          });
        }
      );
    });
  });

  container.querySelectorAll("[data-review-run]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const run = ws.specialist_runs.find((x) => x.id === Number(btn.dataset.reviewRun));
      openModal(
        `Independent Review — Run #${run.id}`,
        `
        <form id="rev-form" class="stack-md">
          <div class="alert">Independence Rule (docs/08 §3): Reviewer must NOT be ${esc(run.role_name)} (the producing specialist).</div>
          <div class="field">
            <label for="rv-role">Independent Reviewer Role *</label>
            <select id="rv-role" name="reviewer_role_id" required>
              ${getSpecialistRoles().map((r) => `<option value="${r.id}" ${r.id === run.reviewer_role_id ? "selected" : ""}>${esc(r.display_name)} (${esc(r.role_title)})</option>`).join("")}
            </select>
          </div>
          <div class="field">
            <label for="rv-verdict">Verdict *</label>
            <select id="rv-verdict" name="verdict">
              <option value="approved">Approve → Mark Work Item Verified</option>
              <option value="changes_requested">Request Changes → Rework Cycle</option>
            </select>
          </div>
          <div class="field"><label for="rv-notes">Independent Review Findings *</label><textarea id="rv-notes" name="review_notes" required></textarea></div>
          <div class="row-wrap" style="justify-content:flex-end;">
            <button type="button" class="btn" id="rv-cancel">Cancel</button>
            <button type="submit" class="btn btn-success">Record Review Verdict</button>
          </div>
        </form>
        `,
        (root) => {
          root.querySelector("#rv-cancel")?.addEventListener("click", closeModal);
          root.querySelector("#rev-form")?.addEventListener("submit", async (e) => {
            e.preventDefault();
            try {
              await api.post(`/api/v1/specialist-runs/${run.id}/review`, formDataObj(e.target));
              closeModal();
              showToast(`Independent review recorded for Run #${run.id}.`, "success");
              reload("runs");
            } catch (err) { showToast(err.message, "error"); }
          });
        }
      );
    });
  });

  container.querySelectorAll("[data-retry-wi]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      try {
        const res = await api.post(`/api/v1/work-items/${btn.dataset.retryWi}/runs`, {
          execution_mode: btn.dataset.retryMode,
          simulate_outcome: "success",
        });
        showToast(`Retry Run #${res.id} (Attempt ${res.attempt_number}) dispatched.`, "success");
        reload("runs");
      } catch (err) { showToast(err.message, "error"); }
    });
  });

  container.querySelectorAll("[data-esc-run]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const rid = Number(btn.dataset.escRun);
      openModal(
        `Escalate or Block Run #${rid}`,
        `
        <form id="esc-form" class="stack-md">
          <div class="field"><label for="es-act">Action</label><select id="es-act" name="action"><option value="escalate">Escalate to Sirfaraz (Alerts Inbox &amp; Blocks Item)</option><option value="block">Mark Blocked</option></select></div>
          <div class="field"><label for="es-notes">Blocker / Escalation Details *</label><textarea id="es-notes" name="notes" required></textarea></div>
          <div class="row-wrap" style="justify-content:flex-end;">
            <button type="button" class="btn" id="es-cancel">Cancel</button>
            <button type="submit" class="btn btn-owner">Confirm</button>
          </div>
        </form>
        `,
        (root) => {
          root.querySelector("#es-cancel")?.addEventListener("click", closeModal);
          root.querySelector("#esc-form")?.addEventListener("submit", async (e) => {
            e.preventDefault();
            try {
              await api.post(`/api/v1/specialist-runs/${rid}/escalate`, formDataObj(e.target));
              closeModal();
              showToast(`Run #${rid} escalated and work item marked Blocked.`, "success");
              reload("runs");
            } catch (err) { showToast(err.message, "error"); }
          });
        }
      );
    });
  });

  // Decisions & Approvals handlers
  container.querySelector("#btn-add-decision")?.addEventListener("click", () => {
    const classes = Object.entries(v.decision_classes || { routine_task_sequencing: "COMMANDER", major_scope_change: "OWNER", production_release: "OWNER" });
    openModal(
      "Record Decision",
      `
      <form id="dec-form" class="stack-md">
        <div class="field">
          <label for="dc-cls">Decision Class (sets required authority)</label>
          <select id="dc-cls" name="decision_class">
            ${classes.map(([k, tier]) => `<option value="${k}">${esc(k)} (${esc(tier)})</option>`).join("")}
          </select>
        </div>
        <div class="field"><label for="dc-stmt">Decision Statement *</label><input id="dc-stmt" name="statement" required /></div>
        <div class="field"><label for="dc-ctx">Context *</label><textarea id="dc-ctx" name="context" required></textarea></div>
        <div class="field"><label for="dc-opts">Options Considered (one per line)</label><textarea id="dc-opts" name="options"></textarea></div>
        <div class="field"><label for="dc-rec">Recommendation</label><input id="dc-rec" name="recommendation" /></div>
        <div class="row-wrap" style="justify-content:flex-end;">
          <button type="button" class="btn" id="dc-cancel">Cancel</button>
          <button type="submit" class="btn btn-primary">Log Decision</button>
        </div>
      </form>
      `,
      (root) => {
        root.querySelector("#dc-cancel")?.addEventListener("click", closeModal);
        root.querySelector("#dec-form")?.addEventListener("submit", async (e) => {
          e.preventDefault();
          try {
            await api.post(`/api/v1/projects/${p.id}/decisions`, formDataObj(e.target));
            closeModal();
            showToast("Decision recorded.", "success");
            reload("decisions");
          } catch (err) { showToast(err.message, "error"); }
        });
      }
    );
  });

  container.querySelectorAll("[data-decide-id]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const did = Number(btn.dataset.decideId);
      const st = btn.dataset.dstatus;
      openModal(
        `${st === "approved" ? "Approve" : "Reject"} Decision #${did}`,
        `
        <form id="dec-res-form" class="stack-md">
          <div class="field"><label for="dr-rat">Mandatory Rationale *</label><textarea id="dr-rat" name="rationale" required></textarea></div>
          <div class="row-wrap" style="justify-content:flex-end;">
            <button type="button" class="btn" id="dr-cancel">Cancel</button>
            <button type="submit" class="btn ${st === "approved" ? "btn-success" : "btn-danger"}">Confirm</button>
          </div>
        </form>
        `,
        (root) => {
          root.querySelector("#dr-cancel")?.addEventListener("click", closeModal);
          root.querySelector("#dec-res-form")?.addEventListener("submit", async (e) => {
            e.preventDefault();
            try {
              await api.post(`/api/v1/decisions/${did}/resolve`, { status: st, rationale: root.querySelector("#dr-rat").value });
              closeModal();
              showToast(`Decision ${st}.`, "success");
              reload("decisions");
            } catch (err) { showToast(err.message, "error"); }
          });
        }
      );
    });
  });

  container.querySelector("#btn-add-approval")?.addEventListener("click", () => {
    openModal(
      "Create Decision-Ready Approval Request (docs/07 §5)",
      `
      <form id="ap-form" class="stack-md">
        <div class="form-row-2">
          <div class="field">
            <label for="ap-type">Approval Type</label>
            <select id="ap-type" name="approval_type">
              <option value="project_baseline">Project Baseline</option>
              <option value="production_release">Production Release Authorization</option>
              <option value="major_scope_change">Major Scope Change</option>
              <option value="security_exception">Security Exception</option>
              <option value="budget_commitment">Budget / External Commitment</option>
            </select>
          </div>
          <div class="field">
            <label for="ap-tier">Required Authority</label>
            <select id="ap-tier" name="required_tier"><option value="OWNER">Zak (Owner)</option><option value="COMMANDER">Sirfaraz (Commander)</option></select>
          </div>
        </div>
        <div class="field"><label for="ap-title">Title *</label><input id="ap-title" name="title" required /></div>
        <div class="field"><label for="ap-1">1. What decision is needed? *</label><input id="ap-1" name="what_is_needed" required /></div>
        <div class="field"><label for="ap-2">2. Why is it needed now? *</label><input id="ap-2" name="why_now" required /></div>
        <div class="field"><label for="ap-3">3. What options exist? *</label><input id="ap-3" name="options_summary" required /></div>
        <div class="field"><label for="ap-4">4. What are the tradeoffs? *</label><input id="ap-4" name="tradeoffs" required /></div>
        <div class="field"><label for="ap-5">5. What evidence supports the recommendation? *</label><input id="ap-5" name="supporting_evidence" required /></div>
        <div class="field"><label for="ap-6">6. What happens if delayed? *</label><input id="ap-6" name="delay_impact" required /></div>
        <div class="field"><label for="ap-7">7. Risk of each option? *</label><input id="ap-7" name="option_risks" required /></div>
        <div class="field"><label for="ap-8">8. What exact action will be authorized? *</label><input id="ap-8" name="exact_authorization" required /></div>
        <div class="row-wrap" style="justify-content:flex-end;">
          <button type="button" class="btn" id="ap-cancel">Cancel</button>
          <button type="submit" class="btn btn-owner">Submit to Approval Queue</button>
        </div>
      </form>
      `,
      (root) => {
        root.querySelector("#ap-cancel")?.addEventListener("click", closeModal);
        root.querySelector("#ap-form")?.addEventListener("submit", async (e) => {
          e.preventDefault();
          try {
            await api.post(`/api/v1/projects/${p.id}/approvals`, formDataObj(e.target));
            closeModal();
            showToast("Approval request queued.", "success");
            reload("decisions");
          } catch (err) { showToast(err.message, "error"); }
        });
      }
    );
  });

  container.querySelectorAll("[data-ws-apr]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const id = Number(btn.dataset.wsApr);
      const act = btn.dataset.action;
      openModal(
        `${act === "approve" ? "Approve" : "Reject"} APR-${id}`,
        `
        <form id="ws-apr-form" class="stack-md">
          <div class="field"><label for="wa-n">Decision Notes *</label><textarea id="wa-n" name="notes" required></textarea></div>
          <div class="row-wrap" style="justify-content:flex-end;">
            <button type="button" class="btn" id="wa-cancel">Cancel</button>
            <button type="submit" class="btn ${act === "approve" ? "btn-success" : "btn-danger"}">Confirm</button>
          </div>
        </form>
        `,
        (root) => {
          root.querySelector("#wa-cancel")?.addEventListener("click", closeModal);
          root.querySelector("#ws-apr-form")?.addEventListener("submit", async (e) => {
            e.preventDefault();
            try {
              await api.post(`/api/v1/approvals/${id}/resolve`, { action: act, notes: root.querySelector("#wa-n").value });
              closeModal();
              showToast(`Approval APR-${id} resolved.`, "success");
              reload("decisions");
            } catch (err) { showToast(err.message, "error"); }
          });
        }
      );
    });
  });

  // Quality, Risk, Release & Handover handlers
  container.querySelectorAll("[data-eval-gate]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const code = btn.dataset.evalGate;
      openModal(
        `Evaluate Quality Gate ${code}`,
        `
        <form id="qg-form" class="stack-md">
          <div class="field"><label for="qg-st">Gate Status</label><select id="qg-st" name="status"><option value="passed">Passed</option><option value="in_review">In Review</option><option value="blocked">Blocked</option><option value="failed">Failed</option></select></div>
          <div class="field"><label for="qg-rev">Reviewing Role</label><select id="qg-rev" name="reviewer_role_id">${roleOptions(true)}</select></div>
          <div class="field"><label for="qg-ev">Evidence Notes *</label><textarea id="qg-ev" name="evidence_notes" required></textarea></div>
          <div class="row-wrap" style="justify-content:flex-end;">
            <button type="button" class="btn" id="qg-cancel">Cancel</button>
            <button type="submit" class="btn btn-primary">Save Gate Evaluation</button>
          </div>
        </form>
        `,
        (root) => {
          root.querySelector("#qg-cancel")?.addEventListener("click", closeModal);
          root.querySelector("#qg-form")?.addEventListener("submit", async (e) => {
            e.preventDefault();
            try {
              await api.post(`/api/v1/projects/${p.id}/quality-gates/${code}`, formDataObj(e.target));
              closeModal();
              showToast(`Quality Gate ${code} updated.`, "success");
              reload("quality");
            } catch (err) { showToast(err.message, "error"); }
          });
        }
      );
    });
  });

  container.querySelector("#btn-add-risk")?.addEventListener("click", () => {
    const cats = v.risk_categories || ["technical_operational", "security_privacy", "product_user_harm", "legal_regulatory", "financial_commercial", "data_quality_integrity", "vendor_dependency", "reputation_trust"];
    openModal(
      "Register Project Risk (docs/08 §5)",
      `
      <form id="rk-form" class="stack-md">
        <div class="field"><label for="rk-desc">Risk Description *</label><textarea id="rk-desc" name="description" required></textarea></div>
        <div class="form-row-2">
          <div class="field"><label for="rk-cat">Category</label><select id="rk-cat" name="category">${cats.map((c) => `<option value="${c}">${esc(c)}</option>`).join("")}</select></div>
          <div class="field"><label for="rk-own">Risk Owner Role *</label><select id="rk-own" name="owner_role_id" required>${roleOptions(false)}</select></div>
        </div>
        <div class="form-row-2">
          <div class="field"><label for="rk-lik">Likelihood</label><select id="rk-lik" name="likelihood"><option value="medium">Medium</option><option value="high">High</option><option value="critical">Critical</option><option value="low">Low</option></select></div>
          <div class="field"><label for="rk-imp">Impact</label><select id="rk-imp" name="impact"><option value="high">High</option><option value="critical">Critical</option><option value="medium">Medium</option><option value="low">Low</option></select></div>
        </div>
        <div class="field"><label for="rk-mit">Mitigation *</label><textarea id="rk-mit" name="mitigation" required></textarea></div>
        <div class="field"><label for="rk-cont">Contingency</label><input id="rk-cont" name="contingency" /></div>
        <div class="row-wrap" style="justify-content:flex-end;">
          <button type="button" class="btn" id="rk-cancel">Cancel</button>
          <button type="submit" class="btn btn-primary">Register Risk</button>
        </div>
      </form>
      `,
      (root) => {
        root.querySelector("#rk-cancel")?.addEventListener("click", closeModal);
        root.querySelector("#rk-form")?.addEventListener("submit", async (e) => {
          e.preventDefault();
          try {
            await api.post(`/api/v1/projects/${p.id}/risks`, formDataObj(e.target));
            closeModal();
            showToast("Risk registered.", "success");
            reload("quality");
          } catch (err) { showToast(err.message, "error"); }
        });
      }
    );
  });

  container.querySelectorAll("[data-risk-upd]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      try {
        await api.patch(`/api/v1/risks/${btn.dataset.riskUpd}`, {
          status: btn.dataset.rstatus,
          reason: `Updated risk status to ${btn.dataset.rstatus} during quality review.`,
        });
        showToast(`Risk marked ${btn.dataset.rstatus}.`, "success");
        reload("quality");
      } catch (err) { showToast(err.message, "error"); }
    });
  });

  container.querySelector("#btn-add-verif")?.addEventListener("click", () => {
    const wiOpts = `<option value="">Project-wide check</option>` +
      ws.work_items.map((w) => `<option value="${w.id}">${esc(w.code)} — ${esc(w.title)}</option>`).join("");
    openModal(
      "Record Independent Verification Check (Honest 6-State Outcomes)",
      `
      <form id="vf-form" class="stack-md">
        <div class="field"><label for="vf-title">Check Title *</label><input id="vf-title" name="title" required /></div>
        <div class="form-row-2">
          <div class="field">
            <label for="vf-cat">Category</label>
            <select id="vf-cat" name="category">
              <option value="functional_test">Functional Test</option>
              <option value="integration_test">Integration Test</option>
              <option value="security_review">Security Review</option>
              <option value="requirement_traceability">Requirement Traceability</option>
              <option value="accessibility_review">Accessibility Review</option>
              <option value="performance_review">Performance Review</option>
              <option value="edge_case_analysis">Edge Case Analysis</option>
              <option value="acceptance_evaluation">Acceptance Evaluation</option>
            </select>
          </div>
          <div class="field">
            <label for="vf-out">Honest Outcome (docs/08 §9)</label>
            <select id="vf-out" name="outcome">
              <option value="passed">Passed</option>
              <option value="failed">Failed</option>
              <option value="blocked">Blocked</option>
              <option value="not_run">Not Run</option>
              <option value="inconclusive">Inconclusive</option>
              <option value="not_applicable">Not Applicable</option>
            </select>
          </div>
        </div>
        <div class="form-row-2">
          <div class="field"><label for="vf-ver">Independent Verifier Role *</label><select id="vf-ver" name="verifier_role_id" required>${roleOptions(false)}</select></div>
          <div class="field"><label for="vf-wi">Linked Work Item</label><select id="vf-wi" name="work_item_id">${wiOpts}</select></div>
        </div>
        <div class="form-row-2">
          <div class="field"><label for="vf-sev">Defect Severity</label><select id="vf-sev" name="defect_severity"><option value="none">None</option><option value="low">Low</option><option value="medium">Medium</option><option value="high">High</option><option value="critical">Critical</option></select></div>
          <div class="field"><label for="vf-cmd">Command / Test Method</label><input id="vf-cmd" name="command_or_method" /></div>
        </div>
        <div class="field"><label for="vf-ev">Evidence Summary *</label><textarea id="vf-ev" name="evidence_summary" required></textarea></div>
        <div class="row-wrap" style="justify-content:flex-end;">
          <button type="button" class="btn" id="vf-cancel">Cancel</button>
          <button type="submit" class="btn btn-primary">Record Verification</button>
        </div>
      </form>
      `,
      (root) => {
        root.querySelector("#vf-cancel")?.addEventListener("click", closeModal);
        root.querySelector("#vf-form")?.addEventListener("submit", async (e) => {
          e.preventDefault();
          try {
            await api.post(`/api/v1/projects/${p.id}/verifications`, formDataObj(e.target));
            closeModal();
            showToast("Independent verification recorded.", "success");
            reload("quality");
          } catch (err) { showToast(err.message, "error"); }
        });
      }
    );
  });

  container.querySelector("#btn-prep-release")?.addEventListener("click", () => {
    openModal(
      "Prepare Release Package & Evaluate 6 Release Blockers",
      `
      <form id="rel-form" class="stack-md">
        <div class="form-row-2">
          <div class="field"><label for="rl-ver">Version *</label><input id="rl-ver" name="version" required placeholder="v1.0.0" /></div>
          <div class="field"><label for="rl-tit">Release Title *</label><input id="rl-tit" name="title" required placeholder="Initial Pilot Release" /></div>
        </div>
        <div class="field"><label for="rl-inv">Deliverable Package Inventory *</label><textarea id="rl-inv" name="package_inventory" required></textarea></div>
        <div class="field"><label for="rl-rb">Rollback &amp; Recovery Plan *</label><textarea id="rl-rb" name="rollback_plan" required placeholder="Exact steps to roll back or restore SQLite backup if post-release checks fail..."></textarea></div>
        <div class="field"><label for="rl-rk">Known Risks &amp; Operational Readiness</label><textarea id="rl-rk" name="known_risks"></textarea></div>
        <div class="row-wrap" style="justify-content:flex-end;">
          <button type="button" class="btn" id="rl-cancel">Cancel</button>
          <button type="submit" class="btn btn-primary">Evaluate Release Readiness</button>
        </div>
      </form>
      `,
      (root) => {
        root.querySelector("#rl-cancel")?.addEventListener("click", closeModal);
        root.querySelector("#rel-form")?.addEventListener("submit", async (e) => {
          e.preventDefault();
          try {
            const rel = await api.post(`/api/v1/projects/${p.id}/releases`, formDataObj(e.target));
            closeModal();
            showToast(`Release ${rel.version} evaluated: ${rel.status.toUpperCase()} (${rel.blockers.length} blockers).`, rel.status === "ready" ? "success" : "info");
            reload("quality");
          } catch (err) { showToast(err.message, "error"); }
        });
      }
    );
  });

  container.querySelectorAll("[data-exec-release]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      try {
        await api.post(`/api/v1/releases/${btn.dataset.execRelease}/execute`, { reason: "Zak authorized verified release." });
        showToast("Release executed cleanly!", "success");
        reload("quality");
      } catch (err) { showToast(err.message, "error"); }
    });
  });

  container.querySelector("#btn-save-handover")?.addEventListener("click", () => {
    const h = ws.handover || {};
    openModal(
      "Prepare Final Handover Dossier (docs/06 §10)",
      `
      <form id="ho-form" class="stack-md">
        <div class="field"><label for="ho-inv">Deliverable Inventory *</label><textarea id="ho-inv" name="deliverable_inventory" required>${esc(h.deliverable_inventory || "")}</textarea></div>
        <div class="field"><label for="ho-ops">Operator &amp; Run Instructions *</label><textarea id="ho-ops" name="operator_instructions" required>${esc(h.operator_instructions || "")}</textarea></div>
        <div class="field"><label for="ho-ver">Verification &amp; Test Summary *</label><textarea id="ho-ver" name="verification_summary" required>${esc(h.verification_summary || "")}</textarea></div>
        <div class="field"><label for="ho-lim">Known Limitations &amp; Pending Integrations *</label><textarea id="ho-lim" name="known_limitations" required>${esc(h.known_limitations || "")}</textarea></div>
        <div class="field"><label for="ho-open">Open Issues &amp; Risk Disposition</label><textarea id="ho-open" name="open_issues_risks">${esc(h.open_issues_risks || "")}</textarea></div>
        <div class="field"><label for="ho-les">Lessons Learned (Stage 11)</label><textarea id="ho-les" name="lessons_learned">${esc(h.lessons_learned || "")}</textarea></div>
        <div class="row-wrap" style="justify-content:flex-end;">
          <button type="button" class="btn" id="ho-cancel">Cancel</button>
          <button type="submit" class="btn btn-primary">Save Handover Dossier</button>
        </div>
      </form>
      `,
      (root) => {
        root.querySelector("#ho-cancel")?.addEventListener("click", closeModal);
        root.querySelector("#ho-form")?.addEventListener("submit", async (e) => {
          e.preventDefault();
          try {
            await api.post(`/api/v1/projects/${p.id}/handover`, formDataObj(e.target));
            closeModal();
            showToast("Final Handover dossier saved.", "success");
            reload("quality");
          } catch (err) { showToast(err.message, "error"); }
        });
      }
    );
  });

  container.querySelector("#btn-accept-handover")?.addEventListener("click", () => {
    openModal(
      "Owner Final Delivery Acceptance & Closure (Zak Only)",
      `
      <form id="ha-form" class="stack-md">
        <div class="field"><label for="ha-st">Closure Decision</label><select id="ha-st" name="acceptance_status"><option value="accepted">Accept Delivery &amp; Close Project</option><option value="closed_with_exceptions">Close with Disclosed Exceptions</option><option value="rejected">Reject Delivery</option></select></div>
        <div class="field"><label for="ha-notes">Owner Acceptance Notes *</label><textarea id="ha-notes" name="acceptance_notes" required placeholder="Record final acceptance notes and residual risk acknowledgement..."></textarea></div>
        <div class="row-wrap" style="justify-content:flex-end;">
          <button type="button" class="btn" id="ha-cancel">Cancel</button>
          <button type="submit" class="btn btn-success">Record Final Decision</button>
        </div>
      </form>
      `,
      (root) => {
        root.querySelector("#ha-cancel")?.addEventListener("click", closeModal);
        root.querySelector("#ha-form")?.addEventListener("submit", async (e) => {
          e.preventDefault();
          try {
            await api.post(`/api/v1/projects/${p.id}/handover/accept`, formDataObj(e.target));
            closeModal();
            showToast("Final delivery decision recorded.", "success");
            reload("quality");
          } catch (err) { showToast(err.message, "error"); }
        });
      }
    );
  });

  // Artifacts Tab handler
  container.querySelector("#btn-add-artifact")?.addEventListener("click", () => {
    const wiOpts = `<option value="">Project-level</option>` +
      ws.work_items.map((w) => `<option value="${w.id}">${esc(w.code)} — ${esc(w.title)}</option>`).join("");
    openModal(
      "Record Versioned Artifact / Evidence",
      `
      <form id="art-form" class="stack-md">
        <div class="field"><label for="ar-tit">Artifact Title *</label><input id="ar-tit" name="title" required placeholder="Same title auto-increments version" /></div>
        <div class="form-row-2">
          <div class="field"><label for="ar-typ">Type</label><input id="ar-typ" name="artifact_type" value="document" /></div>
          <div class="field"><label for="ar-wi">Linked Work Item</label><select id="ar-wi" name="work_item_id">${wiOpts}</select></div>
        </div>
        <div class="field"><label for="ar-loc">Location / URI (optional)</label><input id="ar-loc" name="location_or_uri" placeholder="e.g., docs/architecture/DECISION_LOG.md" /></div>
        <div class="field"><label for="ar-cnt">Content / Evidence Summary</label><textarea id="ar-cnt" name="content"></textarea></div>
        <div class="row-wrap" style="justify-content:flex-end;">
          <button type="button" class="btn" id="ar-cancel">Cancel</button>
          <button type="submit" class="btn btn-primary">Save Versioned Artifact</button>
        </div>
      </form>
      `,
      (root) => {
        root.querySelector("#ar-cancel")?.addEventListener("click", closeModal);
        root.querySelector("#art-form")?.addEventListener("submit", async (e) => {
          e.preventDefault();
          try {
            await api.post(`/api/v1/projects/${p.id}/artifacts`, formDataObj(e.target));
            closeModal();
            showToast("Versioned artifact saved with SHA-256 hash.", "success");
            reload("artifacts");
          } catch (err) { showToast(err.message, "error"); }
        });
      }
    );
  });
}
