/** Projects & Feature Intake Portfolio View + Reusable Intake Modal. */

import { api } from "../api.js";
import { state } from "../state.js";
import { demoBadge, esc, formDataObj, statusBadge } from "../utils.js";
import { closeModal, openModal } from "../components/modal.js";
import { showToast } from "../components/toast.js";

export function openIntakeModal(onCreated) {
  const existingProjects = (state.projects || []).filter((p) => p.work_type === "project");
  const parentOptions = `<option value="">None (Standalone)</option>` +
    existingProjects.map((p) => `<option value="${p.id}">${esc(p.code)} — ${esc(p.title)}</option>`).join("");

  openModal(
    "New Project or Feature Request Intake",
    `
    <form id="intake-form" class="stack-md">
      <div class="form-row-2">
        <div class="field">
          <label for="in-type">Intake Type *</label>
          <select id="in-type" name="work_type" required>
            <option value="project">Full Project Intake</option>
            <option value="feature">Single Feature Request</option>
          </select>
        </div>
        <div class="field">
          <label for="in-priority">Priority</label>
          <select id="in-priority" name="priority">
            <option value="high">High</option>
            <option value="medium" selected>Medium</option>
            <option value="critical">Critical</option>
            <option value="low">Low</option>
          </select>
        </div>
      </div>

      <div class="field">
        <label for="in-title">Title *</label>
        <input id="in-title" name="title" required placeholder="e.g., Customer Portal Redesign or Exportable Audit Pack" />
      </div>

      <div class="form-row-2">
        <div class="field">
          <label for="in-requestor">Requestor *</label>
          <input id="in-requestor" name="requestor" required value="${esc(state.session.actor.name)}" />
        </div>
        <div class="field">
          <label for="in-parent">Parent Project (optional for feature)</label>
          <select id="in-parent" name="parent_project_id">${parentOptions}</select>
        </div>
      </div>

      <div class="field">
        <label for="in-problem">Current Problem or Opportunity *</label>
        <textarea id="in-problem" name="problem_statement" required placeholder="What problem needs solving and why does it matter?"></textarea>
      </div>

      <div class="field">
        <label for="in-outcome">Desired Outcome *</label>
        <textarea id="in-outcome" name="desired_outcome" required placeholder="What concrete, verifiable outcome defines success?"></textarea>
      </div>

      <div class="form-row-2">
        <div class="field">
          <label for="in-scope">Initial Scope Summary</label>
          <textarea id="in-scope" name="scope_summary" placeholder="Key deliverables included in scope"></textarea>
        </div>
        <div class="field">
          <label for="in-exclusions">Explicit Exclusions</label>
          <textarea id="in-exclusions" name="exclusions" placeholder="What is explicitly OUT of scope?"></textarea>
        </div>
      </div>

      <div class="form-row-2">
        <div class="field">
          <label for="in-constraints">Constraints</label>
          <input id="in-constraints" name="constraints" placeholder="Budget, timeline, offline/privacy constraints" />
        </div>
        <div class="field">
          <label for="in-sensitivity">Data Sensitivity</label>
          <select id="in-sensitivity" name="data_sensitivity">
            <option value="internal" selected>Internal</option>
            <option value="public">Public</option>
            <option value="confidential">Confidential</option>
            <option value="restricted">Restricted</option>
          </select>
        </div>
      </div>

      <div class="form-row-2">
        <div class="field">
          <label for="in-users">Target Users</label>
          <input id="in-users" name="target_users" placeholder="Who will use the outcome?" />
        </div>
        <div class="field">
          <label for="in-timing">Desired Timing</label>
          <input id="in-timing" name="target_timing" placeholder="e.g., 2-week bounded sprint" />
        </div>
      </div>

      <div class="field">
        <label for="in-risks">Initial Risk Indicators &amp; Dependencies</label>
        <input id="in-risks" name="risk_indicators" placeholder="Known risks, external dependencies, or unknowns" />
      </div>

      <div class="row-wrap" style="justify-content:flex-end;">
        <button type="button" class="btn" id="intake-cancel">Cancel</button>
        <button type="submit" class="btn btn-primary" id="intake-submit">Create Intake Record</button>
      </div>
    </form>
    `,
    (root) => {
      root.querySelector("#intake-cancel")?.addEventListener("click", closeModal);
      root.querySelector("#intake-form")?.addEventListener("submit", async (e) => {
        e.preventDefault();
        const btn = root.querySelector("#intake-submit");
        btn.disabled = true;
        try {
          const payload = formDataObj(e.target);
          const created = await api.post("/api/v1/projects", payload);
          closeModal();
          showToast(`Created intake ${created.code}: ${created.title}`, "success");
          if (typeof onCreated === "function") onCreated(created);
        } catch (err) {
          showToast(err.message, "error");
          btn.disabled = false;
        }
      });
    }
  );
}

export async function renderProjectsView(container, navigate) {
  container.innerHTML = `<div class="loading-state">Loading projects &amp; feature requests…</div>`;
  try {
    const resp = await api.get("/api/v1/projects");
    state.projects = resp.projects || [];
    let filter = "all";

    const renderList = () => {
      const filtered = state.projects.filter((p) => {
        if (filter === "project") return p.work_type === "project";
        if (filter === "feature") return p.work_type === "feature";
        if (filter === "halted") return p.operational_control === "paused" || p.operational_control === "stopped";
        return true;
      });

      const listHtml = filtered.length
        ? `<div class="grid-2">${filtered.map((p) => `
            <article class="card card-interactive stack-sm" data-open-project="${p.id}" tabindex="0" role="button">
              <div class="row-between">
                <div class="row-wrap">
                  <span class="mono"><strong>${esc(p.code)}</strong></span>
                  <span class="badge">${esc(p.work_type)}</span>
                  ${demoBadge(p.is_demo)}
                </div>
                <div class="row-wrap">
                  ${statusBadge(p.operational_control)}
                  ${statusBadge(p.status)}
                </div>
              </div>
              <h2 style="margin:0;">${esc(p.title)}</h2>
              <p class="text-small">${esc(p.desired_outcome)}</p>
              <div class="kv-grid">
                <div class="kv-box">
                  <div class="kv-label">Stage &amp; Priority</div>
                  <div>${esc(p.operating_stage)} • <strong>${esc(p.priority)}</strong></div>
                </div>
                <div class="kv-box">
                  <div class="kv-label">Operational Counts</div>
                  <div class="tabular">${p.requirements_count} reqs • ${p.work_item_count} tasks • ${p.pending_approvals_count} approvals</div>
                </div>
              </div>
              <div class="row-between text-small">
                <span>Requestor: ${esc(p.requestor)}</span>
                <span>Sensitivity: ${esc(p.data_sensitivity)}</span>
              </div>
            </article>
          `).join("")}</div>`
        : `<div class="empty-state">No projects match this filter.</div>`;

      container.innerHTML = `
        <div class="stack-md">
          <div class="page-header">
            <div>
              <h1>Projects &amp; Feature Intake</h1>
              <p class="text-muted">All work flows through Sirfaraz under Zak's ultimate authority.</p>
            </div>
            <div class="page-header-actions">
              <button type="button" class="btn btn-primary" id="btn-new-proj">+ New Intake</button>
            </div>
          </div>

          <div class="row-wrap">
            ${["all", "project", "feature", "halted"].map((f) => `
              <button type="button" class="btn ${filter === f ? "btn-primary" : ""}" data-filter="${f}">
                ${f === "all" ? `All (${state.projects.length})` : f === "project" ? "Projects" : f === "feature" ? "Features" : "Paused / Stopped"}
              </button>
            `).join("")}
          </div>

          ${listHtml}
        </div>
      `;

      container.querySelector("#btn-new-proj")?.addEventListener("click", () => {
        openIntakeModal((created) => navigate("project_detail", { projectId: created.id, projectTab: "brief" }));
      });
      container.querySelectorAll("[data-filter]").forEach((btn) => {
        btn.addEventListener("click", () => {
          filter = btn.dataset.filter;
          renderList();
        });
      });
      container.querySelectorAll("[data-open-project]").forEach((el) => {
        const open = () => navigate("project_detail", { projectId: Number(el.dataset.openProject), projectTab: "brief" });
        el.addEventListener("click", open);
        el.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); open(); } });
      });
    };

    renderList();
  } catch (err) {
    container.innerHTML = `<div class="alert alert-danger">Failed to load portfolio: ${esc(err.message)}</div>`;
  }
}
