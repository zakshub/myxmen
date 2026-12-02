/** Human Collaboration, Justified Meetings, Action-to-Work-Item Conversion & Comms Adapters View. */

import { api } from "../api.js";
import { getRolesList, state } from "../state.js";
import { esc, fmtTime, formDataObj, statusBadge } from "../utils.js";
import { closeModal, openModal } from "../components/modal.js";
import { showToast } from "../components/toast.js";

export async function renderMeetingsView(container, navigate) {
  container.innerHTML = `<div class="loading-state">Loading meetings and communication adapters…</div>`;
  try {
    const [mtgResp, collabResp, projResp] = await Promise.all([
      api.get("/api/v1/meetings"),
      api.get("/api/v1/collaboration"),
      api.get("/api/v1/projects"),
    ]);
    state.projects = projResp.projects || [];
    const meetings = mtgResp.meetings || [];
    const adapters = collabResp.adapters || [];
    const inbox = collabResp.inbox || [];
    const roles = getRolesList().filter((r) => r.role_tier !== "OWNER");

    const openScheduleModal = () => {
      if (!state.projects.length) {
        showToast("Create a project first before scheduling a meeting.", "error");
        return;
      }
      openModal(
        "Schedule Justified Human Meeting",
        `
        <form id="mtg-create-form" class="stack-md">
          <div class="alert">
            Meetings must be justified (docs/07 §2) and never scheduled merely for appearance.
            External invites are not sent until a communication provider is authorized.
          </div>
          <div class="form-row-2">
            <div class="field">
              <label for="m-proj">Project *</label>
              <select id="m-proj" name="project_id" required>
                ${state.projects.map((p) => `<option value="${p.id}">${esc(p.code)} — ${esc(p.title)}</option>`).join("")}
              </select>
            </div>
            <div class="field">
              <label for="m-just">Meeting Justification *</label>
              <select id="m-just" name="justification_type" required>
                <option value="high_impact_decision">High-Impact Cost/Risk/Strategic Decision</option>
                <option value="ambiguous_requirements">Requirements Remain Ambiguous</option>
                <option value="stakeholder_disagreement">Stakeholder Disagreement</option>
                <option value="live_design_walkthrough">Live Design Walkthrough</option>
                <option value="release_or_incident_coordination">Release or Incident Coordination</option>
                <option value="owner_requested">Owner Requested</option>
              </select>
            </div>
          </div>
          <div class="field">
            <label for="m-title">Meeting Title *</label>
            <input id="m-title" name="title" required placeholder="e.g., Phase 1 Scope & Risk Sign-off Review" />
          </div>
          <div class="field">
            <label for="m-purpose">Decision / Outcome Required *</label>
            <input id="m-purpose" name="purpose" required placeholder="Exact decision or alignment needed from this meeting" />
          </div>
          <div class="field">
            <label for="m-agenda">Agenda *</label>
            <textarea id="m-agenda" name="agenda" required placeholder="1. Review brief\n2. Resolve open risks\n3. Confirm action owners"></textarea>
          </div>
          <div class="field">
            <label for="m-parts">Participants (one per line)</label>
            <textarea id="m-parts" name="participants">Zak (Owner - Final Decision)
Sirfaraz (Central Commander)
Shuri (Product Advisor)</textarea>
          </div>
          <div class="row-wrap" style="justify-content:flex-end;">
            <button type="button" class="btn" id="m-cancel">Cancel</button>
            <button type="submit" class="btn btn-primary">Schedule Meeting Record</button>
          </div>
        </form>
        `,
        (root) => {
          root.querySelector("#m-cancel")?.addEventListener("click", closeModal);
          root.querySelector("#mtg-create-form")?.addEventListener("submit", async (e) => {
            e.preventDefault();
            try {
              const data = formDataObj(e.target);
              const pid = data.project_id;
              delete data.project_id;
              await api.post(`/api/v1/projects/${pid}/meetings`, data);
              closeModal();
              showToast("Meeting scheduled and recorded in Local Inbox.", "success");
              renderMeetingsView(container, navigate);
            } catch (err) {
              showToast(err.message, "error");
            }
          });
        }
      );
    };

    const meetingsHtml = meetings.length
      ? meetings.map((m) => `
          <article class="card stack-sm">
            <div class="row-between">
              <div class="row-wrap">
                <strong class="mono">${esc(m.code)}</strong>
                <span class="badge">${esc(m.project_code)}</span>
                <span class="badge badge-primary">${esc(m.justification_type)}</span>
                <span class="badge">Notes: ${esc(m.notes_provenance)}</span>
              </div>
              ${statusBadge(m.status)}
            </div>
            <h3 style="margin:0;">${esc(m.title)}</h3>
            <div class="text-small"><strong>Purpose:</strong> ${esc(m.purpose)}</div>
            <div class="kv-grid">
              <div class="kv-box"><div class="kv-label">Agenda</div><div style="white-space:pre-line;">${esc(m.agenda)}</div></div>
              <div class="kv-box">
                <div class="kv-label">Discussion &amp; Decisions</div>
                <div>${esc(m.discussion_summary || "No notes recorded yet.")}</div>
                ${m.decisions_summary ? `<div style="margin-top:6px;"><strong>Decisions:</strong> ${esc(m.decisions_summary)}</div>` : ""}
                ${m.risks_objections ? `<div style="margin-top:6px;"><strong>Objections/Risks:</strong> ${esc(m.risks_objections)}</div>` : ""}
              </div>
            </div>
            ${m.confirmed_by ? `<div class="alert alert-success">Material decisions confirmed by <strong>${esc(m.confirmed_by)}</strong> on ${fmtTime(m.confirmed_at)}</div>` : ""}

            <div class="stack-sm">
              <div class="row-between">
                <strong>Action Items (${(m.actions || []).length})</strong>
                <button type="button" class="btn" data-add-action="${m.id}">+ Add Action Item</button>
              </div>
              ${(m.actions || []).length
                ? m.actions.map((act) => `
                    <div class="item-row item-row-muted row-between">
                      <div>
                        <strong>${esc(act.title)}</strong>
                        <div class="text-small">Owner: ${esc(act.owner_role_name)} ${act.due_date ? `• Due ${esc(act.due_date)}` : ""}</div>
                      </div>
                      <div class="row-wrap">
                        ${statusBadge(act.status)}
                        ${act.converted_work_item_code
                          ? `<span class="badge badge-success">Linked: ${esc(act.converted_work_item_code)}</span>`
                          : `<button type="button" class="btn btn-primary" data-convert-action="${act.id}">Convert to Work Item</button>`}
                      </div>
                    </div>
                  `).join("")
                : `<div class="text-small">No action items recorded yet.</div>`}
            </div>

            <div class="row-wrap">
              <button type="button" class="btn" data-edit-notes="${m.id}">Record Notes / Objections</button>
              ${m.status !== "confirmed" ? `<button type="button" class="btn btn-owner" data-confirm-mtg="${m.id}">Confirm Material Decisions (Zak)</button>` : ""}
              <button type="button" class="btn" data-open-proj="${m.project_id}">Open Project</button>
            </div>
          </article>
        `).join("")
      : `<div class="empty-state">No meetings recorded yet.</div>`;

    container.innerHTML = `
      <div class="stack-lg">
        <div class="page-header">
          <div>
            <h1>Human Collaboration &amp; Meetings</h1>
            <p class="text-muted">Structured meetings with explicit notes provenance, human decision confirmation, and direct action-to-task conversion.</p>
          </div>
          <div class="page-header-actions">
            <button type="button" class="btn btn-primary" id="btn-schedule-mtg">+ Schedule Meeting</button>
          </div>
        </div>

        <section class="stack-md">
          <h2>Meetings (${meetings.length})</h2>
          ${meetingsHtml}
        </section>

        <section class="grid-2">
          <div class="card stack-sm">
            <div class="card-header">
              <h2>Communication Adapters</h2>
              <span class="badge badge-demo">Zero Unapproved External Sends</span>
            </div>
            ${adapters.map((ad) => `
              <div class="item-row item-row-muted">
                <div class="row-between">
                  <strong>${esc(ad.name)}</strong>
                  ${ad.status === "active"
                    ? `<span class="badge badge-success">ACTIVE (LOCAL)</span>`
                    : `<span class="badge badge-demo">PENDING / MOCK STUB</span>`}
                </div>
                <div class="text-small">${esc(ad.description)}</div>
                <div class="text-small"><em>${esc(ad.requirements_to_enable)}</em></div>
              </div>
            `).join("")}
          </div>

          <div class="card stack-sm">
            <div class="card-header">
              <h2>Local Operational Inbox (${inbox.length})</h2>
              <span class="badge badge-success">Active Local Channel</span>
            </div>
            ${inbox.length
              ? inbox.slice(0, 12).map((msg) => `
                  <div class="item-row ${msg.is_read ? "item-row-muted" : ""}">
                    <div class="row-between">
                      <strong>${esc(msg.subject)}</strong>
                      <span class="text-small mono">${fmtTime(msg.created_at)}</span>
                    </div>
                    <div class="text-small">From ${esc(msg.sender)} → ${esc(msg.recipient)} ${msg.project_code ? `(${esc(msg.project_code)})` : ""}</div>
                    <div class="text-small" style="white-space:pre-line;">${esc(msg.body)}</div>
                    ${!msg.is_read ? `<div><button type="button" class="btn" data-mark-read="${msg.id}">Mark Read</button></div>` : ""}
                  </div>
                `).join("")
              : `<div class="empty-state">Local operational inbox is empty.</div>`}
          </div>
        </section>
      </div>
    `;

    container.querySelector("#btn-schedule-mtg")?.addEventListener("click", openScheduleModal);
    container.querySelectorAll("[data-open-proj]").forEach((b) =>
      b.addEventListener("click", () => navigate("project_detail", { projectId: Number(b.dataset.openProj), projectTab: "brief" }))
    );
    container.querySelectorAll("[data-mark-read]").forEach((b) =>
      b.addEventListener("click", async () => {
        await api.post(`/api/v1/inbox/${b.dataset.markRead}/read`);
        renderMeetingsView(container, navigate);
      })
    );

    container.querySelectorAll("[data-edit-notes]").forEach((b) => {
      b.addEventListener("click", () => {
        const mtg = meetings.find((x) => x.id === Number(b.dataset.editNotes));
        openModal(
          `Record Meeting Notes — ${mtg.code}`,
          `
          <form id="mtg-notes-form" class="stack-md">
            <div class="field">
              <label for="mn-prov">Notes Provenance (Never claim unverified summary as transcript)</label>
              <select id="mn-prov" name="notes_provenance">
                <option value="human_notes" ${mtg.notes_provenance === "human_notes" ? "selected" : ""}>Human-Recorded Notes</option>
                <option value="structured_summary_unverified" ${mtg.notes_provenance === "structured_summary_unverified" ? "selected" : ""}>Structured Summary (Unverified — Not a Transcript)</option>
              </select>
            </div>
            <div class="field">
              <label for="mn-disc">Discussion Summary *</label>
              <textarea id="mn-disc" name="discussion_summary" required>${esc(mtg.discussion_summary)}</textarea>
            </div>
            <div class="field">
              <label for="mn-dec">Material Decisions Captured</label>
              <textarea id="mn-dec" name="decisions_summary">${esc(mtg.decisions_summary)}</textarea>
            </div>
            <div class="field">
              <label for="mn-obj">Risks &amp; Objections Raised</label>
              <textarea id="mn-obj" name="risks_objections">${esc(mtg.risks_objections)}</textarea>
            </div>
            <div class="field">
              <label for="mn-unres">Unresolved Questions</label>
              <textarea id="mn-unres" name="unresolved_questions">${esc(mtg.unresolved_questions)}</textarea>
            </div>
            <div class="row-wrap" style="justify-content:flex-end;">
              <button type="button" class="btn" id="mn-cancel">Cancel</button>
              <button type="submit" class="btn btn-primary">Save Meeting Notes</button>
            </div>
          </form>
          `,
          (root) => {
            root.querySelector("#mn-cancel")?.addEventListener("click", closeModal);
            root.querySelector("#mtg-notes-form")?.addEventListener("submit", async (e) => {
              e.preventDefault();
              try {
                await api.post(`/api/v1/meetings/${mtg.id}/notes`, formDataObj(e.target));
                closeModal();
                showToast("Meeting notes saved.", "success");
                renderMeetingsView(container, navigate);
              } catch (err) {
                showToast(err.message, "error");
              }
            });
          }
        );
      });
    });

    container.querySelectorAll("[data-confirm-mtg]").forEach((b) => {
      b.addEventListener("click", () => {
        const id = Number(b.dataset.confirmMtg);
        openModal(
          "Confirm Material Meeting Decisions (Zak Only)",
          `
          <form id="mtg-confirm-form" class="stack-md">
            <div class="field">
              <label for="mc-notes">Confirmation Note *</label>
              <textarea id="mc-notes" name="confirmation_notes" required placeholder="Confirm accuracy of recorded material decisions and authorize follow-up actions."></textarea>
            </div>
            <div class="row-wrap" style="justify-content:flex-end;">
              <button type="button" class="btn" id="mc-cancel">Cancel</button>
              <button type="submit" class="btn btn-owner">Confirm Decisions</button>
            </div>
          </form>
          `,
          (root) => {
            root.querySelector("#mc-cancel")?.addEventListener("click", closeModal);
            root.querySelector("#mtg-confirm-form")?.addEventListener("submit", async (e) => {
              e.preventDefault();
              try {
                await api.post(`/api/v1/meetings/${id}/confirm`, formDataObj(e.target));
                closeModal();
                showToast("Material meeting decisions confirmed by Zak.", "success");
                renderMeetingsView(container, navigate);
              } catch (err) {
                showToast(err.message, "error");
              }
            });
          }
        );
      });
    });

    container.querySelectorAll("[data-add-action]").forEach((b) => {
      b.addEventListener("click", () => {
        const id = Number(b.dataset.addAction);
        openModal(
          "Add Accountable Meeting Action Item",
          `
          <form id="act-form" class="stack-md">
            <div class="field">
              <label for="ma-title">Action Title *</label>
              <input id="ma-title" name="title" required placeholder="Concrete follow-up action" />
            </div>
            <div class="field">
              <label for="ma-desc">Details</label>
              <textarea id="ma-desc" name="description"></textarea>
            </div>
            <div class="form-row-2">
              <div class="field">
                <label for="ma-owner">Accountable Role *</label>
                <select id="ma-owner" name="owner_role_id" required>
                  ${roles.map((r) => `<option value="${r.id}">${esc(r.display_name)} — ${esc(r.role_title)}</option>`).join("")}
                </select>
              </div>
              <div class="field">
                <label for="ma-due">Due Date</label>
                <input id="ma-due" name="due_date" type="date" />
              </div>
            </div>
            <div class="row-wrap" style="justify-content:flex-end;">
              <button type="button" class="btn" id="ma-cancel">Cancel</button>
              <button type="submit" class="btn btn-primary">Save Action Item</button>
            </div>
          </form>
          `,
          (root) => {
            root.querySelector("#ma-cancel")?.addEventListener("click", closeModal);
            root.querySelector("#act-form")?.addEventListener("submit", async (e) => {
              e.preventDefault();
              try {
                await api.post(`/api/v1/meetings/${id}/actions`, formDataObj(e.target));
                closeModal();
                showToast("Action item recorded.", "success");
                renderMeetingsView(container, navigate);
              } catch (err) {
                showToast(err.message, "error");
              }
            });
          }
        );
      });
    });

    container.querySelectorAll("[data-convert-action]").forEach((b) => {
      b.addEventListener("click", async () => {
        try {
          const res = await api.post(`/api/v1/meeting-actions/${b.dataset.convertAction}/convert`, {});
          showToast(`Converted action into Work Item ${res.work_item.code}!`, "success");
          renderMeetingsView(container, navigate);
        } catch (err) {
          showToast(err.message, "error");
        }
      });
    });
  } catch (err) {
    container.innerHTML = `<div class="alert alert-danger">Failed to load meetings: ${esc(err.message)}</div>`;
  }
}
