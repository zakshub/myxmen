/** Organization, 8 Departments, and 33 Marvel Role Registry View. */

import { api } from "../api.js";
import { state } from "../state.js";
import { esc, executionModeBadge } from "../utils.js";

export async function renderOrganizationView(container) {
  container.innerHTML = `<div class="loading-state">Loading MYXMEN organization &amp; role registry…</div>`;
  try {
    const org = await api.get("/api/v1/organization");
    state.organization = org;
    let selectedDept = "all";

    const draw = () => {
      const depts = org.departments || [];
      const filteredDepts = selectedDept === "all" ? depts : depts.filter((d) => d.slug === selectedDept);

      container.innerHTML = `
        <div class="stack-lg">
          <div class="page-header">
            <div>
              <h1>Organization &amp; Marvel Role Registry</h1>
              <p class="text-muted">Fixed command hierarchy enforced at database and service layers. Character identities are organizational role labels, not claims of 31 separate autonomous LLM agents.</p>
            </div>
          </div>

          <section class="hierarchy-banner" aria-label="Fixed command chain">
            <div style="font-weight:700; letter-spacing:0.04em; text-transform:uppercase; font-size:0.8rem; color:#fbbf24;">Non-Negotiable Command Hierarchy</div>
            <div class="hierarchy-nodes">
              <div class="hierarchy-node">
                <strong>${esc(org.owner?.display_name || "Zak")}</strong><br />
                <span style="color:#aeb6c4; font-size:0.8rem;">${esc(org.owner?.marvel_identity || "The One Above All")} • Ultimate Authority</span>
              </div>
              <span class="hierarchy-arrow" aria-hidden="true">→</span>
              <div class="hierarchy-node">
                <strong>${esc(org.commander?.display_name || "Sirfaraz")}</strong><br />
                <span style="color:#aeb6c4; font-size:0.8rem;">${esc(org.commander?.marvel_identity || "Nick Fury")} • Sole Central Commander</span>
              </div>
              <span class="hierarchy-arrow" aria-hidden="true">→</span>
              <div class="hierarchy-node">
                <strong>8 Departments (31 Roles)</strong><br />
                <span style="color:#aeb6c4; font-size:0.8rem;">All report through Sirfaraz • Living Tribunal = Oversight Only</span>
              </div>
            </div>
            <div style="font-size:0.86rem; color:#d1d5db;">${esc(org.hierarchy_rule)}</div>
          </section>

          <div class="row-wrap">
            <button type="button" class="btn ${selectedDept === "all" ? "btn-primary" : ""}" data-dept="all">All Departments (${depts.length})</button>
            ${depts.map((d) => `
              <button type="button" class="btn ${selectedDept === d.slug ? "btn-primary" : ""}" data-dept="${esc(d.slug)}">
                ${esc(d.name)} (${d.roles.length})
              </button>
            `).join("")}
          </div>

          ${filteredDepts.map((d) => `
            <section class="card stack-md">
              <div class="card-header">
                <div>
                  <h2>${esc(d.name)}</h2>
                  <div class="text-small">${esc(d.purpose)}</div>
                </div>
                <span class="badge">${d.roles.length} roles</span>
              </div>
              <div class="grid-3">
                ${d.roles.map((r) => `
                  <article class="item-row item-row-muted">
                    <div class="row-between">
                      <strong>${esc(r.display_name)}</strong>
                      <span class="badge ${r.role_tier === "COMMANDER" ? "badge-owner" : r.role_tier === "OVERSIGHT" ? "badge-dark" : ""}">${esc(r.role_tier)}</span>
                    </div>
                    <div class="text-small"><strong>${esc(r.role_title)}</strong> ${r.marvel_identity !== r.display_name ? `(${esc(r.marvel_identity)})` : ""}</div>
                    <div>${executionModeBadge(r.execution_capability)}</div>
                    <div class="text-small"><strong>Responsibilities:</strong> ${esc(r.responsibilities)}</div>
                    <div class="text-small"><strong>Boundaries:</strong> ${esc(r.boundaries)}</div>
                    <div class="text-small"><strong>Prohibited:</strong> ${esc(r.prohibited_actions)}</div>
                    <div class="row-between text-small" style="padding-top:6px; border-top:1px solid var(--border-subtle);">
                      <span>Reports to: <strong>${esc(r.reports_to_name || "Ultimate Owner")}</strong></span>
                      <span class="tabular">Owned: ${r.active_owned_items} • Review: ${r.active_review_items}</span>
                    </div>
                  </article>
                `).join("")}
              </div>
            </section>
          `).join("")}
        </div>
      `;

      container.querySelectorAll("[data-dept]").forEach((btn) => {
        btn.addEventListener("click", () => {
          selectedDept = btn.dataset.dept;
          draw();
        });
      });
    };

    draw();
  } catch (err) {
    container.innerHTML = `<div class="alert alert-danger">Failed to load organization: ${esc(err.message)}</div>`;
  }
}
