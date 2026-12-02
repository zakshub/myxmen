/** Utility helpers for MYXMEN UI — strict HTML escaping and honest status formatting. */

export function esc(value) {
  if (value === null || value === undefined) return "";
  return String(value)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

export function fmtTime(iso) {
  if (!iso) return "—";
  try {
    const d = new Date(iso);
    if (Number.isNaN(d.getTime())) return esc(iso);
    return d.toLocaleString(undefined, {
      year: "numeric",
      month: "short",
      day: "2-digit",
      hour: "2-digit",
      minute: "2-digit",
    });
  } catch {
    return esc(iso);
  }
}

export function statusBadge(status) {
  const s = String(status || "");
  const lower = s.toLowerCase();
  let cls = "badge";
  if (["verified", "accepted", "approved", "passed", "released", "delivered", "active", "confirmed", "validated", "ready"].includes(lower)) {
    cls = "badge badge-success";
  } else if (["blocked", "failed", "rejected", "stopped", "timed_out", "escalated", "critical", "invalidated"].includes(lower)) {
    cls = "badge badge-danger";
  } else if (["awaiting approval", "pending", "paused", "changes requested", "changes_requested", "needs clarification", "clarification_requested", "in_review", "in review", "high"].includes(lower)) {
    cls = "badge badge-owner";
  } else if (["in progress", "planned", "packaged", "submitted", "running", "held", "scheduled"].includes(lower)) {
    cls = "badge badge-primary";
  }
  return `<span class="${cls}">${esc(s)}</span>`;
}

export function executionModeBadge(mode) {
  switch (mode) {
    case "manual":
      return `<span class="badge">MANUAL (Human-Operated)</span>`;
    case "deterministic_local":
      return `<span class="badge badge-primary">LOCAL ANALYZER (Non-LLM)</span>`;
    case "mock_demo":
      return `<span class="badge badge-demo">MOCK DRILL (Simulated)</span>`;
    case "openai_compatible":
      return `<span class="badge badge-dark">EXTERNAL LLM ADAPTER</span>`;
    case "human_authority":
      return `<span class="badge badge-owner">HUMAN AUTHORITY</span>`;
    default:
      return `<span class="badge">${esc(mode)}</span>`;
  }
}

export function demoBadge(isDemo) {
  return isDemo ? `<span class="badge badge-demo">DEMO DATA</span>` : "";
}

export async function copyText(text) {
  if (navigator.clipboard && navigator.clipboard.writeText) {
    await navigator.clipboard.writeText(text);
    return true;
  }
  const ta = document.createElement("textarea");
  ta.value = text;
  document.body.appendChild(ta);
  ta.select();
  document.execCommand("copy");
  document.body.removeChild(ta);
  return true;
}

export function formDataObj(form) {
  const fd = new FormData(form);
  const obj = {};
  for (const [k, v] of fd.entries()) {
    obj[k] = typeof v === "string" ? v : "";
  }
  return obj;
}
