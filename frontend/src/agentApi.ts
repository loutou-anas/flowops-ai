import { request } from "./api";

export type Status = { provider: "demo" | "ollama"; mode: "deterministic_demo" | "local_llm"; model: string | null; available: boolean };
export type Result = Omit<Status, "available"> & {
  intent: string;
  priority: "low" | "normal" | "high";
  tool: { name: string; status: string; evidence: Record<string, string> };
  recommendation: string;
  latency_ms: number;
  requires_human_review: true;
};

export const agentStatus = () => request<Status>("/api/v1/agents/status");
export const analyzeTicket = (ticket: string) => request<Result>("/api/v1/agents/triage", {
  method: "POST",
  body: JSON.stringify({ ticket: ticket.trim() }),
}, 150000);
