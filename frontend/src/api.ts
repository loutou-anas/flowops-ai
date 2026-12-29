export type Workflow = {
  id: string;
  name: string;
  description: string;
  status: "draft";
  created_at: string;
};
export type WorkflowPage = { items: Workflow[]; total: number; limit: number; offset: number };
export type Health = { status: string; service: string; version: string };

export async function request<T>(path: string, options: RequestInit = {}, timeoutMs = 8000): Promise<T> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    const response = await fetch(path, {
      ...options,
      headers: { Accept: "application/json", ...(options.body ? { "Content-Type": "application/json" } : {}), ...options.headers },
      signal: controller.signal,
    });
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
