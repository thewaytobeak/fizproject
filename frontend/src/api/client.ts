/** Minimal fetch wrapper with JWT access/refresh handling (ТЗ 2.1). */
import type { TokenPair } from "../types";

const BASE = import.meta.env.VITE_API_BASE_URL || "/api";

const TOKEN_KEY = "fizlab.tokens";

export class ApiError extends Error {
  status: number;
  detail: string;

  constructor(status: number, detail: string) {
    super(detail);
    this.status = status;
    this.detail = detail;
  }
}

export function loadTokens(): TokenPair | null {
  try {
    const raw = localStorage.getItem(TOKEN_KEY);
    return raw ? (JSON.parse(raw) as TokenPair) : null;
  } catch {
    return null;
  }
}

export function saveTokens(tokens: TokenPair | null): void {
  if (tokens === null) {
    localStorage.removeItem(TOKEN_KEY);
  } else {
    localStorage.setItem(TOKEN_KEY, JSON.stringify(tokens));
  }
}

export function accessToken(): string | null {
  return loadTokens()?.access_token ?? null;
}

let refreshPromise: Promise<boolean> | null = null;

async function tryRefresh(): Promise<boolean> {
  // single-flight refresh
  refreshPromise ??= (async () => {
    const tokens = loadTokens();
    if (!tokens) return false;
    try {
      const response = await fetch(`${BASE}/auth/refresh`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ refresh_token: tokens.refresh_token }),
      });
      if (!response.ok) {
        saveTokens(null);
        return false;
      }
      saveTokens((await response.json()) as TokenPair);
      return true;
    } catch {
      return false;
    } finally {
      setTimeout(() => (refreshPromise = null), 0);
    }
  })();
  return refreshPromise;
}

export async function api<T>(
  path: string,
  options: { method?: string; json?: unknown } = {},
): Promise<T> {
  const headers: Record<string, string> = { Accept: "application/json" };
  const token = accessToken();
  if (token) headers.Authorization = `Bearer ${token}`;
  if (options.json !== undefined) headers["Content-Type"] = "application/json";

  const doFetch = async () =>
    fetch(`${BASE}${path}`, {
      method: options.method ?? "GET",
      headers,
      body: options.json !== undefined ? JSON.stringify(options.json) : undefined,
    });

  let response = await doFetch();
  if (response.status === 401 && token && (await tryRefresh())) {
    headers.Authorization = `Bearer ${accessToken()}`;
    response = await doFetch();
  }
  if (!response.ok) {
    let detail = `HTTP ${response.status}`;
    try {
      const payload = await response.json();
      detail = typeof payload.detail === "string" ? payload.detail : JSON.stringify(payload.detail ?? payload);
    } catch {
      /* keep default */
    }
    throw new ApiError(response.status, detail);
  }
  return (await response.json()) as T;
}

/** multipart upload (graph screenshots). */
export async function apiUpload(reportId: number, fieldKey: string, file: File): Promise<void> {
  const form = new FormData();
  form.append("field_key", fieldKey);
  form.append("file", file);
  const token = accessToken();
  const response = await fetch(`${BASE}/files/reports/${reportId}/attachments`, {
    method: "POST",
    headers: token ? { Authorization: `Bearer ${token}` } : {},
    body: form,
  });
  if (!response.ok) {
    let detail = `HTTP ${response.status}`;
    try {
      detail = (await response.json()).detail ?? detail;
    } catch {
      /* keep default */
    }
    throw new ApiError(response.status, detail);
  }
}

export function attachmentUrl(attachmentId: number): string {
  const token = accessToken();
  return `${BASE}/files/attachments/${attachmentId}${token ? `?token=${encodeURIComponent(token)}` : ""}`;
}
