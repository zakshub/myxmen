/** REST API client for MYXMEN with structured error reporting and PIN lock detection. */

let onAuthRequired = () => {};

export function setAuthRequiredHandler(fn) {
  onAuthRequired = fn;
}

export async function apiRequest(path, { method = "GET", body = null } = {}) {
  const headers = { Accept: "application/json" };
  const opts = { method, headers, credentials: "same-origin" };
  if (body !== null) {
    headers["Content-Type"] = "application/json";
    opts.body = JSON.stringify(body);
  }
  const resp = await fetch(path, opts);
  const contentType = resp.headers.get("Content-Type") || "";
  const data = contentType.includes("application/json") ? await resp.json() : await resp.text();

  if (!resp.ok) {
    if (resp.status === 401) {
      onAuthRequired();
    }
    const msg =
      (data && data.error && data.error.message) ||
      (typeof data === "string" && data) ||
      `Request failed (${resp.status})`;
    const err = new Error(msg);
    err.status = resp.status;
    err.code = data?.error?.code || "API_ERROR";
    err.details = data?.error?.details || {};
    throw err;
  }
  return data;
}

export const api = {
  get: (p) => apiRequest(p, { method: "GET" }),
  post: (p, body = {}) => apiRequest(p, { method: "POST", body }),
  patch: (p, body = {}) => apiRequest(p, { method: "PATCH", body }),
};
