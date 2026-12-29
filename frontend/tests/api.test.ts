import { afterEach, describe, expect, it, vi } from "vitest";
import { request, createWorkflow, deleteWorkflow, listWorkflows } from "../src/api";

afterEach(() => { vi.unstubAllGlobals(); });
describe("API client", () => {
  it("reads JSON and paginates", async () => {
    const fetch = vi.fn().mockResolvedValue(new Response(JSON.stringify({ items: [], total: 0, limit: 20, offset: 20 })));
    vi.stubGlobal("fetch", fetch);
    expect((await listWorkflows(20)).offset).toBe(20);
    expect(fetch.mock.calls[0][0]).toBe("/api/v1/workflows?limit=20&offset=20");
  });
  it("sends only draft fields", async () => {
    const fetch = vi.fn().mockResolvedValue(new Response(JSON.stringify({ id: "draft" }), {status: 201}));
    vi.stubGlobal("fetch", fetch);
    await createWorkflow("Triage", "Review requests");
    expect(JSON.parse(fetch.mock.calls[0][1].body)).toEqual({ name: "Triage", description: "Review requests" });
  });
  it("reports API errors", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(JSON.stringify({ detail: "Unavailable" }), {status: 503})));
    await expect(request("/ready")).rejects.toThrow("Unavailable");
  });
  it("accepts an empty 204 response", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(null, {status: 204})));
    expect(await deleteWorkflow("draft-id")).toBeUndefined();
  });
});
