export type Account = {
  principalId: string; principalType: "human-user"; displayName: string;
  status: "active"; version: number;
};
export class IdentityFailure extends Error {
  constructor(public kind: "denied" | "unavailable" | "invalid", public requestId?: string) {
    super(kind);
  }
}
export async function identityRequest(
  action: "login" | "me" | "logout", signal: AbortSignal,
  credentials?: { principalId: string; password: string },
): Promise<Account | null> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 6500);
  const abort = () => controller.abort();
  signal.addEventListener("abort", abort, { once: true });
  if (signal.aborted) controller.abort();
  try {
    const response = await fetch(`/api/v1/auth/${action}`, {
      method: action === "me" ? "GET" : "POST", credentials: "same-origin", cache: "no-store",
      signal: controller.signal,
      headers: action === "me" ? {} : {
        "X-EAAG-CSRF": "1", ...(action === "login" ? { "Content-Type": "application/json" } : {}),
      },
      ...(credentials ? { body: JSON.stringify(credentials) } : {}),
    });
    const id = response.headers.get("X-Request-ID") ?? undefined;
    if (response.status === 401) throw new IdentityFailure("denied", id);
    if (!response.ok) throw new IdentityFailure(response.status >= 500 ? "unavailable" : "invalid", id);
    let body: unknown;
    try { body = await response.json(); } catch { throw new IdentityFailure("invalid", id); }
    if (action === "logout") {
      if (!body || typeof body !== "object" || (body as { loggedOut?: unknown }).loggedOut !== true) throw new IdentityFailure("invalid", id);
      return null;
    }
    if (!body || typeof body !== "object") throw new IdentityFailure("invalid", id);
    const value = body as Record<string, unknown>;
    if (Object.keys(value).sort().join(",") !== "displayName,principalId,principalType,status,version"
      || typeof value.principalId !== "string" || !/^[a-z][a-z0-9._-]{0,127}(?![\s\S])/.test(value.principalId)
      || value.principalType !== "human-user" || value.status !== "active"
      || typeof value.displayName !== "string" || !value.displayName || value.displayName.length > 256
      || !Number.isSafeInteger(value.version) || Number(value.version) < 1) throw new IdentityFailure("invalid", id);
    return value as Account;
  } catch (error) {
    if (error instanceof IdentityFailure) throw error;
    if (signal.aborted) throw new DOMException("Aborted", "AbortError");
    throw new IdentityFailure("unavailable");
  } finally {
    clearTimeout(timer);
    signal.removeEventListener("abort", abort);
  }
}
