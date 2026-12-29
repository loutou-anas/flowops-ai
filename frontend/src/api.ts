export type Workflow = {
  id: string;
  name: string;
  description: string;
  status: "draft";
  created_at: string;
};
export type WorkflowPage = { items: Workflow[]; total: number; limit: number; offset: number };
export type Health = { status: string; service: string; version: string };

let accessToken: string | null = null;
let onUnauthorized: (() => void) | undefined;
export const setAccessToken = (token: string | null) => { accessToken = token; };
export const setUnauthorizedHandler = (callback: (() => void) | undefined) => { onUnauthorized = callback; };

export async function request<T>(path: string, options: RequestInit = {}, timeoutMs = 8000): Promise<T> {
  const token = path.startsWith("/api/") && path !== "/api/v1/auth/login" ? accessToken : null;
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    const response = await fetch(path, {
      ...options,
      redirect: "error",
      headers: { Accept: "application/json", ...(options.body ? { "Content-Type": "application/json" } : {}), ...options.headers, ...(token ? { Authorization: `Bearer ${token}` } : {}) },
      signal: controller.signal,
    });
    if (response.status === 401 && token && token === accessToken) {
      accessToken = null;
      onUnauthorized?.();
    }
    if (!response.ok) {
      const payload = await response.json().catch(() => ({}));
      throw new Error(typeof payload.detail === "string" ? payload.detail : `Request failed (${response.status}).`);
    }
    return response.status === 204 ? undefined as T : await response.json() as T;
  } finally {
    clearTimeout(timer);
  }
}

export const listWorkflows = (offset = 0) => request<WorkflowPage>(`/api/v1/workflows?limit=20&offset=${offset}`);
export const createWorkflow = (name: string, description: string) =>
  request<Workflow>("/api/v1/workflows", { method: "POST", body: JSON.stringify({ name, description }) });
export const deleteWorkflow = (id: string) => request<void>(`/api/v1/workflows/${encodeURIComponent(id)}`, { method: "DELETE" });
