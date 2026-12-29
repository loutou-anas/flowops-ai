import { afterEach, expect, it, vi } from "vitest";
import { login } from "../src/authApi";
import { request, setAccessToken, setUnauthorizedHandler } from "../src/api";
afterEach(()=>{setAccessToken(null);setUnauthorizedHandler(undefined);vi.unstubAllGlobals();});
it("sends credentials in JSON without old authorization",async()=>{
  setAccessToken("old");
  const fetch=vi.fn().mockResolvedValue(new Response("{}"));
  vi.stubGlobal("fetch",fetch);
  await login("reviewer","test-password");
  expect(JSON.parse(fetch.mock.calls[0][1].body)).toEqual({username:"reviewer",password:"test-password"});
  expect(fetch.mock.calls[0][1].headers.Authorization).toBeUndefined();
});
it("authenticates only local API calls",async()=>{
  setAccessToken("token");
  const fetch=vi.fn().mockImplementation(()=>Promise.resolve(new Response("{}")));
  vi.stubGlobal("fetch",fetch);
  await request("/api/v1/jobs");
  await request("/health");
  expect(fetch.mock.calls[0][1].headers.Authorization).toBe("Bearer token");
  expect(fetch.mock.calls[1][1].headers.Authorization).toBeUndefined();
});
it("clears current token on 401",async()=>{
  setAccessToken("token");
  const callback=vi.fn();setUnauthorizedHandler(callback);
  const fetch=vi.fn().mockImplementation(()=>Promise.resolve(new Response("{}",{status:401})));
  vi.stubGlobal("fetch",fetch);
  await expect(request("/api/v1/jobs")).rejects.toThrow();
  expect(callback).toHaveBeenCalledTimes(1);
  await expect(request("/api/v1/jobs")).rejects.toThrow();
  expect(fetch.mock.calls[1][1].headers.Authorization).toBeUndefined();
});
