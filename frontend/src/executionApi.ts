import { request } from "./api";
import type { Result, Status } from "./agentApi";

export type TraceStep = {
  node: "intake" | "classify" | "authorize" | "tool" | "skip" | "blocked" | "recommend";
  status: "ok" | "skipped" | "blocked" | "error";
  detail: string;
  duration_ms: number;
};
export type Execution = Omit<Status, "available"> & {
  id: string;
  workflow_id: string | null;
  workflow_name: string;
  status: "running" | "completed" | "failed";
  result: Result | null;
  trace: TraceStep[];
  error: string | null;
  latency_ms: number | null;
  created_at: string;
  finished_at: string | null;
};
export type ExecutionPage = { items: Execution[]; total: number; limit: number; offset: number };
export const listExecutions = (offset = 0) =>
  request<ExecutionPage>(`/api/v1/executions?limit=10&offset=${offset}`);
export const getExecution = (id: string) =>
  request<Execution>(`/api/v1/executions/${encodeURIComponent(id)}`);
export const runWorkflow = (workflowId: string, ticket: string) =>
  request<Execution>("/api/v1/executions", {
    method: "POST",
    body: JSON.stringify({ workflow_id: workflowId, ticket: ticket.trim() }),
  }, 150000);
