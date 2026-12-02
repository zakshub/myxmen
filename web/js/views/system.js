/** System Diagnostics (Doctor), SQLite Backup & Restore, Demo Controls, and Honest Disclosure View. */

import { api } from "../api.js";
import { esc, fmtTime, statusBadge } from "../utils.js";
import { showToast } from "../components/toast.js";

export async function renderSystemView(container, navigate) {
  container.innerHTML = `<div class="loading-state">Running MYXMEN system diagnostics…</div>`;
  try {
    const [doctor, bakResp] = await Promise.all([
      api.get("/api/v1/system/doctor"),
      api.get("/api/v1/system/backups"),
    ]);
    const backups = bakResp.backups || [];

    container.innerHTML = `
      <div class="stack-lg">
        <div class="page-header">
          <div>
            <h1>System Diagnostics, Backup &amp; Operations</h1>
            <p class="text-muted">Local SQLite WAL persistence, verified hot backups, demo dataset controls, and transparent capability status.</p>
          </div>
          <div class="page-header-actions">
            <button type="button" class="btn btn-primary" id="btn-create-backup">+ Create Verified Backup</button>
            <button type="button" class="btn" id="btn-rerun-doctor">Re-run Doctor</button>
          </div>
        </div>

        <section class="card stack-sm">
          <div class="card-header">
            <h2>MYXMEN Doctor Diagnostics</h2>
            ${statusBadge(doctor.ok ? "passed" : "failed")}
          </div>
          <div class="kv-grid">
            <div class="kv-box"><div class="kv-label">Runtime Environment</div><div class="mono">${esc(doctor.runtime_environment)}</div></div>
            <div class="kv-box"><div class="kv-label">Bind Address &amp; Auth</div><div class="mono">${esc(doctor.host)}:${doctor.port} (${doctor.pin_required ? "PIN Protected" : "Loopback Local Owner"})</div></div>
            <div class="kv-box"><div class="kv-label">Database Path</div><div class="mono" style="word-break:break-all;">${esc(doctor.db_path)}</div></div>
            <div class="kv-box"><div class="kv-label">Backup Directory</div><div class="mono" style="word-break:break-all;">${esc(doctor.backup_dir)}</div></div>
          </div>
          <div class="stack-sm" style="margin-top:8px;">
            ${doctor.checks.map((ch) => `
              <div class="item-row item-row-muted row-between">
                <div>
                  <strong>${esc(ch.name)}</strong>
                  <div class="text-small">${esc(ch.detail)}</div>
                </div>
                ${statusBadge(ch.status)}
              </div>
            `).join("")}
          </div>
        </section>

        <section class="card stack-sm">
          <div class="card-header">
            <h2>Local SQLite Hot Backups &amp; Verified Restore (${backups.length})</h2>
            <span class="badge">Restore requires Zak (Owner)</span>
          </div>
          <p class="text-small">Backups use SQLite's online backup API with SHA-256 checksums. Restoring automatically creates a pre-restore safety snapshot first.</p>
          ${backups.length
            ? backups.map((b) => `
                <div class="item-row item-row-muted row-between">
                  <div>
                    <strong class="mono">${esc(b.filename)}</strong>
                    <div class="text-small">
                      ${fmtTime(b.created_at_utc)} • ${(b.size_bytes / 1024).toFixed(1)} KB •
                      SHA-256: <code>${esc((b.sha256 || "").slice(0, 16))}…</code>
                    </div>
                  </div>
                  <button type="button" class="btn btn-owner" data-restore="${esc(b.filename)}">Verify &amp; Restore</button>
                </div>
              `).join("")
            : `<div class="empty-state">No backups created yet. Click "+ Create Verified Backup" to snapshot the database.</div>`}
        </section>

        <section class="card stack-sm">
          <div class="card-header">
            <h2>Demo Dataset Controls</h2>
            <span class="badge badge-demo">Clearly Marked DEMO DATA</span>
          </div>
          <p class="text-small">Demo projects are tagged <code>is_demo = 1</code>. Clearing demo data removes only demo records and preserves all live owner projects.</p>
          <div class="row-wrap">
            <button type="button" class="btn btn-primary" id="btn-seed-demo">Seed Demo Dataset</button>
            <button type="button" class="btn btn-danger" id="btn-clear-demo">Clear Only [DEMO DATA] Projects</button>
          </div>
        </section>

        <section class="card stack-sm">
          <div class="card-header">
            <h2>Honest Implementation &amp; Pending Capabilities Matrix</h2>
            <span class="badge">Zero Fabricated Autonomy</span>
          </div>
          <div class="table-wrap">
            <table>
              <thead>
                <tr><th>Capability</th><th>Status</th><th>Honest Description</th></tr>
              </thead>
              <tbody>
                <tr><td>Core Control Plane, Governance, SQLite WAL Persistence</td><td><span class="badge badge-success">Implemented</span></td><td>Full end-to-end intake, requirements, milestones, work items, decisions, approvals, risks, quality gates, releases, handover, and hash-chained audit trail.</td></tr>
                <tr><td>Zak &amp; Sirfaraz Authority Enforcement</td><td><span class="badge badge-success">Implemented</span></td><td>Singleton Owner/Commander SQL indexes, reviewer independence CHECK constraint, Zak-reserved approval/pause/stop/closure enforcement.</td></tr>
                <tr><td>Manual Specialist Workflow &amp; Context Packaging</td><td><span class="badge badge-success">Implemented</span></td><td>Sirfaraz context package export (Markdown/JSON), structured output submission, independent review/revision cycles, escalation and retry.</td></tr>
                <tr><td>Deterministic Local Specialist Analyzers (Beast, Daredevil, Winter Soldier, War Machine, Living Tribunal)</td><td><span class="badge badge-primary">Local Non-LLM</span></td><td>Real local Python rule-based analyzers inspecting live DB records (badged <code>LOCAL ANALYZER (Non-LLM)</code>).</td></tr>
                <tr><td>Mock Failure / Timeout / Retry Drill</td><td><span class="badge badge-demo">Mock Harness</span></td><td>Deterministic simulator strictly badged <code>MOCK DRILL</code> for testing timeout/failure recovery workflows.</td></tr>
                <tr><td>External OpenAI-Compatible / Ollama LLM Adapter</td><td><span class="badge">Disabled ($0.00)</span></td><td>Clean optional adapter in <code>adapters/specialist_engine.py</code>; strictly off by default until configured in <code>.env</code>.</td></tr>
                <tr><td>WhatsApp, Microsoft Teams &amp; Email Adapters</td><td><span class="badge badge-demo">Pending Stub</span></td><td>Local Operational Inbox is active; external messaging providers require explicit owner credentials and authorization.</td></tr>
              </tbody>
            </table>
          </div>
        </section>
      </div>
    `;

    container.querySelector("#btn-rerun-doctor")?.addEventListener("click", () => renderSystemView(container, navigate));
    container.querySelector("#btn-create-backup")?.addEventListener("click", async () => {
      try {
        const res = await api.post("/api/v1/system/backups", { label: "ui" });
        showToast(`Backup created: ${res.filename}`, "success");
        renderSystemView(container, navigate);
      } catch (err) { showToast(err.message, "error"); }
    });
    container.querySelectorAll("[data-restore]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const fname = btn.dataset.restore;
        if (!window.confirm(`Verify SHA-256 checksum and restore database from ${fname}? A pre-restore safety snapshot will be created automatically.`)) {
          return;
        }
        try {
          const res = await api.post("/api/v1/system/restore", { filename: fname });
          showToast(`Restored from ${res.restored_from} (safety backup: ${res.pre_restore_snapshot}).`, "success");
          renderSystemView(container, navigate);
        } catch (err) { showToast(err.message, "error"); }
      });
    });
    container.querySelector("#btn-seed-demo")?.addEventListener("click", async () => {
      try {
        const res = await api.post("/api/v1/system/demo/seed");
        showToast(res.message || "Demo dataset seeded.", "success");
        navigate("command");
      } catch (err) { showToast(err.message, "error"); }
    });
    container.querySelector("#btn-clear-demo")?.addEventListener("click", async () => {
      try {
        const res = await api.post("/api/v1/system/demo/clear");
        showToast(`Cleared ${res.removed_count} demo project(s).`, "success");
        navigate("command");
      } catch (err) { showToast(err.message, "error"); }
    });
  } catch (err) {
    container.innerHTML = `<div class="alert alert-danger">Failed to run diagnostics: ${esc(err.message)}</div>`;
  }
}
