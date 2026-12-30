// In production with same-origin proxy (API_PROXY_TARGET), leave NEXT_PUBLIC_API_URL blank
// so requests target relative `/api/v1/*` and cookies stay first-party over HTTPS.
// Never silently fall back to localhost in production builds.
export const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, "") ??
  (process.env.NODE_ENV === "development" ? "http://localhost:8000" : "");

function getCookie(name: string): string | null {
  if (typeof document === "undefined") return null;
  const match = document.cookie.match(new RegExp("(^| )" + name + "=([^;]+)"));
  return match ? decodeURIComponent(match[2]) : null;
}

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

let cachedCsrfToken: string | null = null;
let activeWorkspaceId: string | null = null;

export function setCsrfToken(token: string | null) {
  cachedCsrfToken = token;
}

export function setActiveWorkspaceId(id: string | null) {
  activeWorkspaceId = id;
  if (typeof window !== "undefined") {
    if (id) localStorage.setItem("ps_workspace_id", id);
    else localStorage.removeItem("ps_workspace_id");
  }
}

export function getStoredWorkspaceId(): string | null {
  if (activeWorkspaceId) return activeWorkspaceId;
  if (typeof window !== "undefined") {
    return localStorage.getItem("ps_workspace_id");
  }
  return null;
}

function buildUrl(path: string, params?: Record<string, string | number | boolean | undefined | null>) {
  const base =
    API_BASE_URL || (typeof window !== "undefined" ? window.location.origin : "http://127.0.0.1:3000");
  const url = new URL(`${base}/api/v1${path}`);
  if (params) {
    for (const [k, v] of Object.entries(params)) {
      if (v !== undefined && v !== null && v !== "") {
        url.searchParams.set(k, String(v));
      }
    }
  }
  return url.toString();
}

export async function apiRequest<T>(
  path: string,
  options: RequestInit & {
    params?: Record<string, string | number | boolean | undefined | null>;
    skipWorkspace?: boolean;
  } = {}
): Promise<T> {
  const { params, skipWorkspace, headers: initHeaders, ...rest } = options;
  const method = (rest.method || "GET").toUpperCase();
  const headers = new Headers(initHeaders || {});

  const isFormData = typeof FormData !== "undefined" && rest.body instanceof FormData;
  if (!isFormData && rest.body && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  if (["POST", "PUT", "PATCH", "DELETE"].includes(method)) {
    const csrf = getCookie("ps_csrf") || cachedCsrfToken;
    if (csrf) headers.set("X-CSRF-Token", csrf);
  }

  if (!skipWorkspace) {
    const wsId = getStoredWorkspaceId();
    if (wsId && !headers.has("X-Workspace-Id")) {
      headers.set("X-Workspace-Id", wsId);
    }
  }

  const res = await fetch(buildUrl(path, params), {
    ...rest,
    headers,
    credentials: "include",
  });

  if (!res.ok) {
    let msg = `Request failed (${res.status})`;
    try {
      const data = await res.json();
      if (typeof data?.detail === "string") msg = data.detail;
      else if (data?.detail?.message) msg = data.detail.message;
      else if (Array.isArray(data?.detail) && data.detail[0]?.msg) msg = data.detail[0].msg;
    } catch {
      // ignore json parse failure
    }
    throw new ApiError(res.status, msg);
  }

  const contentType = res.headers.get("content-type") || "";
  if (contentType.includes("application/json")) {
    return (await res.json()) as T;
  }
  return (await res.text()) as unknown as T;
}

export function formatPct(val: number | null | undefined): string {
  if (val === null || val === undefined) return "Unavailable";
  return `${(val * 100).toFixed(1)}%`;
}

export function formatNum(val: number | null | undefined, suffix = ""): string {
  if (val === null || val === undefined) return "Unavailable";
  return `${val}${suffix}`;
}

export function formatDate(iso: string | null | undefined): string {
  if (!iso) return "—";
  try {
    return new Date(iso).toLocaleDateString("en-US", {
      month: "short",
      day: "numeric",
      year: "numeric",
    });
  } catch {
    return iso;
  }
}
