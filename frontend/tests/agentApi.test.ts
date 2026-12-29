import { afterEach, describe, expect, it, vi } from "vitest";
import { agentStatus, analyzeTicket } from "../src/agentApi";

afterEach(() => { vi.unstubAllGlobals(); });
describe("Agent API client", () => {
  it("preserves explicit deterministic mode", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(JSON.stringify({
      provider: "demo", mode: "deterministic_demo", model: null, available: true,
    }))));
    expect((await agentStatus()).mode).toBe("deterministic_demo");
  });
  it("sends only the trimmed ticket; provider cannot be chosen by the browser", async () => {
    const fetch = vi.fn().mockResolvedValue(new Response(JSON.stringify({ provider: "ollama", mode: "local_llm" })));
    vi.stubGlobal("fetch", fetch);
    await analyzeTicket("  My order is late.  ");
    expect(fetch.mock.calls[0][0]).toBe("/api/v1/agents/triage");
    expect(JSON.parse(fetch.mock.calls[0][1].body)).toEqual({ticket: "My order is late."});
  });
  it("surfaces unavailable model errors rather than pretending success", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(
      JSON.stringify({detail: "Agent provider unavailable."}), {status: 503}
    )));
    await expect(analyzeTicket("My order is late.")).rejects.toThrow("Agent provider unavailable.");
  });
});
