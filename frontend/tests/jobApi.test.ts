import { afterEach, describe, expect, it, vi } from "vitest";
import { submitJob, reviewJob, cancelJob, retryJob, getJob, listJobs } from "../src/jobApi";
afterEach(()=>vi.unstubAllGlobals());
describe("Background jobs API",()=>{
  it("sends only draft and ticket",async()=>{
    const fetch=vi.fn().mockResolvedValue(new Response(JSON.stringify({status:"queued"}),{status:201}));
    vi.stubGlobal("fetch",fetch);
    expect((await submitJob("draft","  My order is late.  ")).status).toBe("queued");
    expect(JSON.parse(fetch.mock.calls[0][1].body)).toEqual({workflow_id:"draft",ticket:"My order is late."});
  });
  it("sends a decision, not an arbitrary action",async()=>{
    const fetch=vi.fn().mockResolvedValue(new Response("{}"));
    vi.stubGlobal("fetch",fetch);
    await reviewJob("abc","approve");
    expect(fetch.mock.calls[0][0]).toBe("/api/v1/jobs/abc/review");
    expect(JSON.parse(fetch.mock.calls[0][1].body)).toEqual({decision:"approve"});
  });
  it("surfaces state conflicts",async()=>{
    vi.stubGlobal("fetch",vi.fn().mockResolvedValue(new Response(JSON.stringify({detail:"Job state does not allow this operation."}),{status:409})));
    await expect(reviewJob("abc","reject")).rejects.toThrow("Job state does not allow this operation.");
  });
  it("reads history and cancels or retries via explicit endpoints",async()=>{
    const fetch=vi.fn().mockImplementation(()=>Promise.resolve(new Response("{}")));
    vi.stubGlobal("fetch",fetch);
    await listJobs(10);await getJob("abc");await cancelJob("abc");await retryJob("abc"," new ticket ");
    expect(fetch.mock.calls.map(c=>c[0])).toEqual(["/api/v1/jobs?limit=10&offset=10","/api/v1/jobs/abc","/api/v1/jobs/abc/cancel","/api/v1/jobs/abc/retry"]);
    expect(JSON.parse(fetch.mock.calls[3][1].body)).toEqual({ticket:"new ticket"});
  });
});
