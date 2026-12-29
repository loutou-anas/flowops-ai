import { afterEach, describe, expect, it, vi } from "vitest";
import { getExecution, listExecutions, runWorkflow } from "../src/executionApi";
afterEach(() => vi.unstubAllGlobals());
describe("Execution API", () => {
  it("passes only the draft identifier and trimmed fictional ticket", async () => {
    const fetch = vi.fn().mockResolvedValue(new Response(JSON.stringify({ status: "completed" }), { status: 201 }));
    vi.stubGlobal("fetch", fetch);
    await runWorkflow("draft-id", "  Check my order.  ");
    expect(fetch.mock.calls[0][0]).toBe("/api/v1/executions");
    expect(JSON.parse(fetch.mock.calls[0][1].body)).toEqual({ workflow_id: "draft-id", ticket: "Check my order." });
  });
  it("loads bounded history and individual executions", async () => {
    const fetch = vi.fn().mockImplementation(() => Promise.resolve(new Response("{}")));
    vi.stubGlobal("fetch", fetch);
    await listExecutions(20);
    await getExecution("abc");
    expect(fetch.mock.calls.map(call => call[0])).toEqual(["/api/v1/executions?limit=10&offset=20", "/api/v1/executions/abc"]);
  });
  it("does not treat a saved failed run as a completed result", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(JSON.stringify({ status: "failed", result: null }), { status: 201 })));
    const result = await runWorkflow("draft-id", "Check my order.");
    expect(result.status).toBe("failed");
    expect(result.result).toBeNull();
  });
});
