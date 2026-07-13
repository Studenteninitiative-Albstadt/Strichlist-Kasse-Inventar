import axios from "axios";

/**
 * Central axios instance.
 *
 * - `withCredentials` so the httpOnly session cookie is sent.
 * - Echoes the `csrftoken` cookie as the `X-CSRFToken` header on unsafe methods
 *   (Django's CSRF contract for a same-origin SPA — see docs/auth.md).
 */
function getCookie(name: string): string | null {
  const match = document.cookie.match(
    new RegExp("(^|;\\s*)" + name + "=([^;]*)"),
  );
  return match ? decodeURIComponent(match[2]) : null;
}

const api = axios.create({
  baseURL: import.meta.env.VITE_API_BASE ?? "/api",
  withCredentials: true,
  headers: { "Content-Type": "application/json" },
});

api.interceptors.request.use((config) => {
  const method = (config.method ?? "get").toLowerCase();
  if (["post", "put", "patch", "delete"].includes(method)) {
    const token = getCookie("csrftoken");
    if (token) {
      config.headers.set("X-CSRFToken", token);
    }
  }
  // Let the browser set multipart/form-data (with boundary) for file uploads.
  if (config.data instanceof FormData) {
    config.headers.delete("Content-Type");
  }
  return config;
});

api.interceptors.response.use(
  (response) => response,
  (error) => {
    // Session expired mid-use -> hard redirect to login (resets all stores).
    // Auth endpoints are excluded: the router guard handles the initial
    // hydrate, and a failed login must surface its error in the form.
    const status: number | undefined = error?.response?.status;
    const url: string = error?.config?.url ?? "";
    if (
      status === 401 &&
      !url.includes("/auth/") &&
      !window.location.pathname.startsWith("/login")
    ) {
      window.location.assign("/login");
    }
    return Promise.reject(error);
  },
);

export default api;
