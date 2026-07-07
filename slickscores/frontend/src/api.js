const BASE = "/api";

// In-memory auth (survives view changes, resets on reload; a real session
// cookie would be the production approach).
let auth = null;

export function getAuth() { return auth; }
export function setAuth(a) { auth = a; }
export function clearAuth() { auth = null; }

export async function api(path, options = {}) {
  const headers = { "Content-Type": "application/json", ...(options.headers || {}) };
  if (auth?.token) headers["Authorization"] = `Bearer ${auth.token}`;
  const res = await fetch(BASE + path, { ...options, headers });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.error || `Request failed (${res.status})`);
  return data;
}
