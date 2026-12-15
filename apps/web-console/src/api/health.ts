type HealthRoute = "live" | "ready";

export type HealthState =
  | "alive" | "unavailable" | "ready" | "not_ready"
  | "busy" | "timeout" | "unreachable" | "invalid_response" | "server_error";

export interface HealthResult {
  state: HealthState;
  /** false only when the fetch itself rejected (no HTTP response was received). */
  responseReceived: boolean;
  /** Present only for real backend responses that supplied a UUIDv4 correlation ID. */
  requestId?: string;
}

const paths = {
  live: "/api/v1/health/live",
  ready: "/api/v1/health/ready",
} as const;

const uuid4 = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/;

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function classify(route: HealthRoute, status: number, body: unknown): HealthState {
  const expected = route === "live" ? "alive" : "ready";
  const unavailable = route === "live" ? "unavailable" : "not_ready";
  if (isRecord(body)) {
    if (status === 200 && body.status === expected) return expected;
    if (status === 503 && body.status === unavailable) return unavailable;
    if (isRecord(body.error) && typeof body.error.message === "string") {
      if (status === 502 && body.error.code === "backend_unavailable") return "unreachable";
      if (status === 503 && body.error.code === "busy") return "busy";
      if (status === 504 && body.error.code === "request_timeout") return "timeout";
      if (status >= 400 && typeof body.error.code === "string") return "server_error";
    }
  }
  // 502 Bad Gateway is a development-proxy or gateway signal, never an application response.
  if (status === 502) return "unreachable";
  if (status === 503 && body === undefined) return "busy";
  if (status === 504 && body === undefined) return "timeout";
  return "invalid_response";
}

export async function checkHealth(
  route: HealthRoute,
  signal: AbortSignal,
  timeoutMs = 7000,
): Promise<HealthResult> {
  const timeout = AbortSignal.timeout(timeoutMs);
  const request = AbortSignal.any([signal, timeout]);
  signal.throwIfAborted();
  let response: Response;
  try {
    response = await fetch(paths[route], {
      method: "GET",
      cache: "no-store",
      credentials: "omit",
      redirect: "error",
      signal: request,
      headers: { Accept: "application/json" },
    });
  } catch {
    signal.throwIfAborted();
    return { state: timeout.aborted ? "timeout" : "unreachable", responseReceived: false };
  }

  const correlation = response.headers.get("X-Request-ID");
  const requestId = correlation && uuid4.test(correlation) ? correlation : undefined;
  let body: unknown;
  const contentType = response.headers.get("Content-Type")?.split(";", 1)[0].trim();
  if (contentType?.toLowerCase() === "application/json") {
    try {
      body = await response.json();
    } catch {
      signal.throwIfAborted();
      return {
        state: timeout.aborted ? "timeout" : "invalid_response",
        responseReceived: true,
        ...(requestId ? { requestId } : {}),
      };
    }
  } else {
    await response.body?.cancel().catch(() => undefined);
  }
  signal.throwIfAborted();
  const state = classify(route, response.status, body);
  return { state, responseReceived: true, ...(requestId ? { requestId } : {}) };
}
