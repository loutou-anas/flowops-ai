import { request } from "./api";
import type { Result } from "./agentApi";
import type { TraceStep } from "./executionApi";

export type JobStatus = "queued" | "running" | "pending_review" | "approved" | "rejected" | "failed" | "cancelled";
export type Job = {
  id: string; workflow_id: string | null; workflow_name: string; status: JobStatus;
  attempt: number; retry_of: string | null; result: Result | null; trace: TraceStep[];
  error: string | null; simulated_action: "record_reviewed_recommendation" | null;
  submitted_by?: string | null; reviewed_by?: string | null;
  created_at: string; updated_at: string; started_at: string | null; reviewed_at: string | null;
};
export type JobDetail = Job & { events: {status: JobStatus; created_at: string; actor?: string | null}[] };
export type JobPage = { items: Job[]; total: number; limit: number; offset: number };
const base = "/api/v1/jobs";
export const listJobs = (offset = 0) => request<JobPage>(`${base}?limit=10&offset=${offset}`);
export const getJob = (id: string) => request<JobDetail>(`${base}/${encodeURIComponent(id)}`);
export const submitJob = (workflowId: string, ticket: string) => request<JobDetail>(base,{
  method:"POST",body:JSON.stringify({workflow_id:workflowId,ticket:ticket.trim()}),
},15000);
export const reviewJob = (id: string, decision: "approve" | "reject") =>
  request<JobDetail>(`${base}/${encodeURIComponent(id)}/review`,{method:"POST",body:JSON.stringify({decision})});
export const cancelJob = (id: string) =>
  request<JobDetail>(`${base}/${encodeURIComponent(id)}/cancel`,{method:"POST"});
export const retryJob = (id: string, ticket: string) =>
  request<JobDetail>(`${base}/${encodeURIComponent(id)}/retry`,{method:"POST",body:JSON.stringify({ticket:ticket.trim()})},15000);
