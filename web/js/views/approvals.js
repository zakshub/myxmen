/** Owner Approval Queue & Executive Controls View (8-Point Decision-Ready Briefs per docs/07 §5). */

import { api } from "../api.js";
import { state } from "../state.js";
import { esc, fmtTime, statusBadge } from "../utils.js";
import { closeModal, openModal } from "../components/modal.js";
import { showToast } from "../components/toast.js";

export async function renderApprovalsView(container, navigate) {
  container.innerHTML = `<div class="loading-state">Loading human approval queue…</div>`;
  try {
    const resp = await api.get("/api/v1/approvals");
    const approvals = resp.approvals || [];
    const pending = approvals.filter((a) => a.status === "pending");
    const resolved = approvals.filter((a) => a.status !== "pending");
    const isZak = state.session?.actor?.role_tier === "OWNER";

    const renderCard = (a) => `
      <article class="card stack-sm">
        <div class="row-between">
          <div class="row-wrap">
            <span class="mono"><strong>APR-${a.id}</strong></span>
            <span class="badge">${esc(a.project_code)}</span>
            <span class="badge badge-owner">Required: ${esc(a.required_tier)}</span>
            <span class="badge">${esc(a.approval_type)}</span>
          </div>
          ${statusBadge(a.status)}
        </div>
        <h3 style="margin:0;">${esc(a.title)}</h3>
        <div class="kv-grid">
          <div class="kv-box"><div class="kv-label">1. Decision Needed</div><div>${esc(a.what_is_needed)}</div></div>
          <div class="kv-box"><div class="kv-label">2. Why Now</div><div>${esc(a.why_now)}</div></div>
          <div class="kv-box"><div class="kv-label">3. Options</div><div>${esc(a.options_summary)}</div></div>
          <div class="kv-box"><div class="kv-label">4. Tradeoffs</div><div>${esc(a.tradeoffs)}</div></div>
          <div class="kv-box"><div class="kv-label">5. Supporting Evidence</div><div>${esc(a.supporting_evidence)}</div></div>
          <div class="kv-box"><div class="kv-label">6. Delay Impact</div><div>${esc(a.delay_impact)}</div></div>
          <div class="kv-box"><div class="kv-label">7. Option Risks</div><div>${esc(a.option_risks)}</div></div>
          <div class="kv-box"><div class="kv-label">8. Exact Authorization</div><div><strong>${esc(a.exact_authorization)}</strong></div></div>
        </div>
        <div class="row-between text-small">
          <span>Requested by ${esc(a.requested_by)} • ${fmtTime(a.created_at)}</span>
          ${a.resolved_by ? `<span>Resolved by <strong>${esc(a.resolved_by)}</strong> (${fmtTime(a.resolved_at)}): ${esc(a.resolution_notes)}</span>` : ""}
        </div>
        <div class="row-wrap">
          <button type="button" class="btn" data-open-proj="${a.project_id}">Open Project</button>
          ${a.status === "pending" ? `
            <button type="button" class="btn btn-success" data-resolve="${a.id}" data-action="approve">Approve</button>
            <button type="button" class="btn btn-owner" data-resolve="${a.id}" data-action="request_clarification">Request Clarification</button>
            <button type="button" class="btn btn-danger" data-resolve="${a.id}" data-action="reject">Reject</button>
          ` : ""}
        </div>
      </article>
    `;

    container.innerHTML = `
      <div class="stack-lg">
        <div class="page-header">
          <div>
            <h1>Owner Approval Queue</h1>
            <p class="text-muted">Decision-ready briefs requiring Zak (Owner) or Sirfaraz authorization. Authority is enforced server-side.</p>
          </div>
        </div>

        ${!isZak ? `
          <div class="alert alert-owner">
            You are currently operating as <strong>${esc(state.session.actor.name)} (${esc(state.session.actor.role_tier)})</strong>.
            Owner-reserved approvals (<code>Required: OWNER</code>) can only be resolved by <strong>Zak</strong>; attempting to approve them as another persona will be blocked by the governance guard (HTTP 403).
          </div>
        ` : ""}

        <section class="stack-md">
          <h2>Pending Approvals (${pending.length})</h2>
          ${pending.length ? pending.map(renderCard).join("") : `<div class="empty-state">No pending approvals. All decision gates are clear.</div>`}
        </section>

        <section class="stack-md">
          <h2>Approval History (${resolved.length})</h2>
          ${resolved.length ? resolved.map(renderCard).join("") : `<div class="empty-state">No resolved approvals yet.</div>`}
        </section>
      </div>
    `;

    container.querySelectorAll("[data-open-proj]").forEach((btn) => {
      btn.addEventListener("click", () => navigate("project_detail", { projectId: Number(btn.dataset.openProj), projectTab: "decisions" }));
    });

    container.querySelectorAll("[data-resolve]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const id = Number(btn.dataset.resolve);
        const action = btn.dataset.action;
        const label = action === "approve" ? "Approve Request" : action === "reject" ? "Reject Request" : "Request Clarification";
        openModal(
          `${label} (APR-${id})`,
          `
          <form id="resolve-apr-form" class="stack-md">
            <div class="field">
              <label for="apr-notes">Mandatory Decision Rationale / Notes *</label>
              <textarea id="apr-notes" name="notes" required placeholder="Record the reasoning, conditions, or clarification questions for the audit log..."></textarea>
            </div>
            <div class="row-wrap" style="justify-content:flex-end;">
              <button type="button" class="btn" id="apr-cancel">Cancel</button>
              <button type="submit" class="btn ${action === "approve" ? "btn-success" : action === "reject" ? "btn-danger" : "btn-owner"}">${label}</button>
            </div>
          </form>
          `,
          (root) => {
            root.querySelector("#apr-cancel")?.addEventListener("click", closeModal);
            root.querySelector("#resolve-apr-form")?.addEventListener("submit", async (e) => {
              e.preventDefault();
              try {
                const notes = root.querySelector("#apr-notes").value;
                await api.post(`/api/v1/approvals/${id}/resolve`, { action, notes });
                closeModal();
                showToast(`Approval APR-${id} updated (${action}).`, "success");
                renderApprovalsView(container, navigate);
              } catch (err) {
                showToast(err.message, "error");
              }
            });
          }
        );
      });
    });
  } catch (err) {
    container.innerHTML = `<div class="alert alert-danger">Failed to load approvals: ${esc(err.message)}</div>`;
  }
}
