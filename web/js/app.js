/** MYXMEN Progressive Web App Entrypoint — Router, Auth Gate, Persona Switcher & Shell Sync. */

import { api, setAuthRequiredHandler } from "./api.js";
import { getActorKey, state } from "./state.js";
import { closeModal, initModal, openModal } from "./components/modal.js";
import { showToast } from "./components/toast.js";
import { renderCommandView } from "./views/command.js";
import { openIntakeModal, renderProjectsView } from "./views/projects.js";
import { renderProjectDetailView } from "./views/project_detail.js";
import { renderApprovalsView } from "./views/approvals.js";
import { renderMeetingsView } from "./views/meetings.js";
import { renderOrganizationView } from "./views/organization.js";
import { renderSystemView } from "./views/system.js";

const ROUTE_TITLES = {
  command: "Command Center",
  projects: "Projects & Intake",
  project_detail: "Project Workspace",
  approvals: "Owner Approval Queue",
  meetings: "Meetings & Collaboration",
  organization: "Organization & Roles (33)",
  system: "System, Diagnostics & Backups",
};

function showPinGate() {
  document.getElementById("pin-gate")?.classList.remove("hidden");
  document.getElementById("pin-input")?.focus();
}

function hidePinGate() {
  document.getElementById("pin-gate")?.classList.add("hidden");
}

function updateNavIndicators() {
  const activeRoute = state.route === "project_detail" ? "projects" : state.route;

  document.querySelectorAll("#desktop-nav .nav-btn").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.route === activeRoute);
  });
  document.querySelectorAll("#mobile-nav .mnav-btn").forEach((btn) => {
    const match = btn.dataset.route === activeRoute ||
      (btn.dataset.route === "more" && (activeRoute === "organization" || activeRoute === "system"));
    btn.classList.toggle("active", match);
  });

  const crumb = document.getElementById("topbar-breadcrumb");
  if (crumb) crumb.textContent = ROUTE_TITLES[state.route] || "MYXMEN";

  if (state.overview?.counts) {
    const c = state.overview.counts;
    const bp = document.getElementById("badge-projects");
    const ba = document.getElementById("badge-approvals");
    const bm = document.getElementById("badge-meetings");
    const mba = document.getElementById("mbadge-approvals");
    if (bp) bp.textContent = String(c.projects_total);
    if (ba) ba.textContent = String(c.approvals_awaiting_zak);
    if (bm) bm.textContent = String(c.meetings_total);
    if (mba) mba.classList.toggle("hidden", c.approvals_awaiting_zak === 0);
  }
}

async function refreshBadges() {
  try {
    const overview = await api.get("/api/v1/overview");
    state.overview = overview;
    updateNavIndicators();
  } catch {
    // Non-fatal background refresh
  }
}

export async function navigate(route, params = {}) {
  if (route === "more") {
    openModal(
      "MYXMEN Workspace Navigation",
      `
      <div class="stack-sm">
        <button type="button" class="btn btn-full" id="more-org">Organization &amp; Marvel Role Registry (33 Roles)</button>
        <button type="button" class="btn btn-full" id="more-sys">System Diagnostics, Backups &amp; Demo Controls</button>
      </div>
      `,
      (root) => {
        root.querySelector("#more-org")?.addEventListener("click", () => { closeModal(); navigate("organization"); });
        root.querySelector("#more-sys")?.addEventListener("click", () => { closeModal(); navigate("system"); });
      }
    );
    return;
  }

  state.route = route;
  if (params.projectId !== undefined) state.projectId = params.projectId;
  if (params.projectTab !== undefined) state.projectTab = params.projectTab;

  updateNavIndicators();
  const main = document.getElementById("main-content");
  if (!main) return;

  const triggerIntake = () =>
    openIntakeModal((created) => navigate("project_detail", { projectId: created.id, projectTab: "brief" }));

  if (route === "command") {
    await renderCommandView(main, navigate, triggerIntake);
  } else if (route === "projects") {
    await renderProjectsView(main, navigate);
  } else if (route === "project_detail" && state.projectId) {
    await renderProjectDetailView(main, state.projectId, state.projectTab, navigate);
  } else if (route === "approvals") {
    await renderApprovalsView(main, navigate);
  } else if (route === "meetings") {
    await renderMeetingsView(main, navigate);
  } else if (route === "organization") {
    await renderOrganizationView(main);
  } else if (route === "system") {
    await renderSystemView(main, navigate);
  } else {
    await renderCommandView(main, navigate, triggerIntake);
  }

  refreshBadges();
}

async function loadBootstrapData() {
  const [health, vocabs, org, projResp, overview] = await Promise.all([
    api.get("/api/v1/health"),
    api.get("/api/v1/vocabularies"),
    api.get("/api/v1/organization"),
    api.get("/api/v1/projects"),
    api.get("/api/v1/overview"),
  ]);
  state.health = health;
  state.vocabularies = vocabs;
  state.organization = org;
  state.projects = projResp.projects || [];
  state.overview = overview;

  const hp = document.getElementById("sidebar-health-pill");
  if (hp) hp.textContent = health.ok ? `SQLite WAL Healthy • v${health.version}` : "System Degraded";
  const lp = document.getElementById("sidebar-llm-pill");
  if (lp) lp.textContent = health.llm_enabled ? "LLM Adapter: Enabled" : "LLM: Disabled ($0.00)";

  updateNavIndicators();
}

async function boot() {
  initModal();
  setAuthRequiredHandler(showPinGate);

  // Register PWA Service Worker safely
  if ("serviceWorker" in navigator) {
    navigator.serviceWorker.register("/sw.js").catch(() => {});
  }

  // Wire navigation controls
  document.querySelectorAll("#desktop-nav .nav-btn, #mobile-nav .mnav-btn").forEach((btn) => {
    btn.addEventListener("click", () => navigate(btn.dataset.route));
  });

  document.getElementById("btn-quick-intake")?.addEventListener("click", () => {
    openIntakeModal((created) => navigate("project_detail", { projectId: created.id, projectTab: "brief" }));
  });

  // Wire active operator persona switcher (Zak / Sirfaraz / Specialist)
  const actorSelect = document.getElementById("actor-select");
  actorSelect?.addEventListener("change", async (e) => {
    try {
      const res = await api.post("/api/v1/session/actor", { actor: e.target.value });
      state.session.actor = res.actor;
      showToast(`Active operator switched to ${res.actor.name} (${res.actor.role_tier}).`, "success");
      navigate(state.route, { projectId: state.projectId, projectTab: state.projectTab });
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  // Wire PIN unlock form
  document.getElementById("pin-form")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const errEl = document.getElementById("pin-error");
    errEl.classList.add("hidden");
    try {
      const pin = document.getElementById("pin-input").value;
      const actor = document.getElementById("pin-actor").value;
      const res = await api.post("/api/v1/session/login", { pin, actor });
      state.session.authenticated = true;
      state.session.actor = res.actor;
      if (actorSelect) actorSelect.value = getActorKey();
      hidePinGate();
      await loadBootstrapData();
      await navigate("command");
    } catch (err) {
      errEl.textContent = err.message;
      errEl.classList.remove("hidden");
    }
  });

  // Check session status first
  try {
    const sess = await api.get("/api/v1/session");
    state.session = sess;
    if (actorSelect) actorSelect.value = getActorKey();
    if (!sess.authenticated) {
      showPinGate();
      return;
    }
    hidePinGate();
    await loadBootstrapData();
    await navigate("command");
  } catch (err) {
    document.getElementById("main-content").innerHTML =
      `<div class="alert alert-danger">Unable to reach MYXMEN local API server: ${err.message}</div>`;
  }
}

boot();
