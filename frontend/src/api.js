// Small wrapper around fetch for the AccessPath REST API.
// The token from /api/auth/login/ is kept in localStorage and sent on every request.

const TOKEN_KEY = "accesspath_token";

export const tokenStore = {
  get: () => { try { return localStorage.getItem(TOKEN_KEY); } catch { return null; } },
  set: (t) => { try { localStorage.setItem(TOKEN_KEY, t); } catch { /* ignore */ } },
  clear: () => { try { localStorage.removeItem(TOKEN_KEY); } catch { /* ignore */ } },
};

export class ApiError extends Error {
  constructor(message, status, data) {
    super(message);
    this.status = status;
    this.data = data || {};
  }
  // field -> first message, for showing errors under each input
  field(name) {
    const v = this.data?.[name];
    return Array.isArray(v) ? v[0] : v || "";
  }
}

function readableError(data) {
  if (!data) return "Something went wrong. Check your connection and try again.";
  if (typeof data === "string") return data;
  if (data.detail) return data.detail;
  const first = Object.values(data)[0];
  return Array.isArray(first) ? first[0] : String(first || "Please check the form.");
}

async function request(method, url, body, { form = false } = {}) {
  const headers = { Accept: "application/json" };
  const token = tokenStore.get();
  if (token) headers.Authorization = `Token ${token}`;
  if (body !== undefined && !form) headers["Content-Type"] = "application/json";
  const res = await fetch(url, { method, headers, body: body === undefined ? undefined : form ? body : JSON.stringify(body) });
  if (res.status === 204) return null;
  const data = await res.json().catch(() => null);
  if (!res.ok) {
    if (res.status === 429) throw new ApiError("Too many attempts. Wait a minute and try again.", 429, data);
    throw new ApiError(readableError(data), res.status, data);
  }
  return data;
}

export const api = {
  // routing (anyone)
  searchLocations: (q) => request("GET", `/api/locations/?q=${encodeURIComponent(q)}`),
  layers: () => request("GET", "/api/layers/"),
  layer: (id) => request("GET", `/api/layers/${id}/`),
  route: (body) => request("POST", "/api/routes/", body),
  obstacles: () => request("GET", "/api/obstacles/"),
  reportTargets: () => request("GET", "/api/report-targets/"),
  // auth
  register: (body) => request("POST", "/api/auth/register/", body),
  login: (body) => request("POST", "/api/auth/login/", body),
  logout: () => request("POST", "/api/auth/logout/"),
  me: () => request("GET", "/api/auth/me/"),
  updateMe: (fields) => {
    const fd = new FormData();
    Object.entries(fields).forEach(([k, v]) => fd.append(k, v ?? ""));
    return request("PATCH", "/api/auth/me/", fd, { form: true });
  },
  deleteAccount: () => request("DELETE", "/api/auth/me/"),
  changePassword: (body) => request("POST", "/api/auth/password/change/", body),
  requestReset: (email) => request("POST", "/api/auth/password/reset/", { email }),
  confirmReset: (body) => request("POST", "/api/auth/password/reset/confirm/", body),
  // registered user
  profile: () => request("GET", "/api/profile/"),
  saveProfile: (body) => request("PUT", "/api/profile/", body),
  favourites: () => request("GET", "/api/favourites/"),
  addFavourite: (node_id, label = "") => request("POST", "/api/favourites/", { node_id, label }),
  removeFavourite: (id) => request("DELETE", `/api/favourites/${id}/`),
  savedRoutes: () => request("GET", "/api/saved-routes/"),
  saveRoute: (body) => request("POST", "/api/saved-routes/", body),
  removeSavedRoute: (id) => request("DELETE", `/api/saved-routes/${id}/`),
  openSavedRoute: (id) => request("GET", `/api/saved-routes/${id}/route/`),
  reports: () => request("GET", "/api/reports/"),
  submitReport: (body) => request("POST", "/api/reports/", body),
  // admin dashboard
  adminStats: () => request("GET", "/api/admin/stats/"),
  adminReports: (status = "") => request("GET", `/api/admin/reports/${status ? `?status=${status}` : ""}`),
  reviewReport: (id, action, merge = true) => request("POST", `/api/admin/reports/${id}/${action}/`, { merge }),
  adminObstacles: () => request("GET", "/api/admin/obstacles/"),
  createObstacle: (body) => request("POST", "/api/admin/obstacles/", body),
  resolveObstacle: (id) => request("POST", `/api/obstacles/${id}/resolve/`),
  adminUsers: () => request("GET", "/api/admin/users/"),
  updateUser: (id, body) => request("POST", `/api/admin/users/${id}/`, body),
};
