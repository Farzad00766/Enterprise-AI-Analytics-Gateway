import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { checkHealth } from "./health";

function jsonResponse(body: unknown, status: number, requestId?: string) {
  return new Response(JSON.stringify(body), {
    status,
    headers: {
      "Content-Type": "application/json",
      ...(requestId ? { "X-Request-ID": requestId } : {}),
    },
  });
}

describe("checkHealth", () => {
  beforeEach(() => {
    vi.stubGlobal("fetch", vi.fn());
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("reports alive for a 200 liveness response", async () => {
    vi.mocked(fetch).mockResolvedValue(jsonResponse({ status: "alive" }, 200));
    const result = await checkHealth("live", new AbortController().signal);
    expect(result).toEqual({ state: "alive", responseReceived: true });
  });

  it("reports not_ready for a 503 readiness response", async () => {
    vi.mocked(fetch).mockResolvedValue(jsonResponse({ status: "not_ready" }, 503));
    const result = await checkHealth("ready", new AbortController().signal);
    expect(result).toEqual({ state: "not_ready", responseReceived: true });
  });

  it("extracts a UUIDv4 X-Request-ID header", async () => {
    vi.mocked(fetch).mockResolvedValue(
      jsonResponse({ status: "ready" }, 200, "a61d27e4-0000-4000-8000-000000000000")
    );
    const result = await checkHealth("ready", new AbortController().signal);
    expect(result).toMatchObject({
      state: "ready",
      requestId: "a61d27e4-0000-4000-8000-000000000000",
    });
  });

  it("reports unreachable when the fetch rejects", async () => {
    vi.mocked(fetch).mockRejectedValue(new TypeError("network down"));
    const result = await checkHealth("live", new AbortController().signal);
    expect(result).toEqual({ state: "unreachable", responseReceived: false });
  });

  it("reports invalid_response for an unexpected body", async () => {
    vi.mocked(fetch).mockResolvedValue(jsonResponse({ unexpected: true }, 200));
    const result = await checkHealth("ready", new AbortController().signal);
    expect(result).toEqual({ state: "invalid_response", responseReceived: true });
  });

  it("reports unreachable for a 502 backend_unavailable proxy error without a correlation ID", async () => {
    vi.mocked(fetch).mockResolvedValue(
      jsonResponse({ error: { code: "backend_unavailable", message: "Backend unavailable." } }, 502)
    );
    const result = await checkHealth("live", new AbortController().signal);
    expect(result).toEqual({ state: "unreachable", responseReceived: true });
  });

  it.each([
    [503, { error: { code: "busy", message: "Busy" } }, "busy"],
    [504, { error: { code: "request_timeout", message: "Timeout" } }, "timeout"],
    [200, { status: "not_ready" }, "invalid_response"],
  ])("distinguishes HTTP %s negative contract states", async (status, body, state) => {
    vi.mocked(fetch).mockResolvedValue(jsonResponse(body, status));
    expect(await checkHealth("ready", new AbortController().signal)).toMatchObject({ state });
  });

  it("cancels a superseded request instead of publishing a fake error", async () => {
    const controller = new AbortController();
    vi.mocked(fetch).mockImplementation((_input, init) => new Promise((_resolve, reject) => {
      init?.signal?.addEventListener("abort", () => reject(new DOMException("Aborted", "AbortError")));
    }));
    const pending = checkHealth("live", controller.signal);
    controller.abort();
    await expect(pending).rejects.toMatchObject({ name: "AbortError" });
  });

  it("distinguishes a real client deadline from an unreachable host", async () => {
    vi.mocked(fetch).mockImplementation((_input, init) => new Promise((_resolve, reject) => {
      init?.signal?.addEventListener("abort", () => reject(new DOMException("Timed out", "TimeoutError")));
    }));
    expect(await checkHealth("live", new AbortController().signal, 10)).toEqual({ state: "timeout", responseReceived: false });
  });
});
