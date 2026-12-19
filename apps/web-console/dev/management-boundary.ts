/** Closed development transport surface. Never grants management permission. */
export function managementMethod(raw: string, method: string | undefined): boolean {
  const [path, query = ""] = raw.split("?");
  if (raw.split("?").length > 2 || !method) return false;
  const identifier = "[a-z][a-z0-9._-]{0,127}";
  const org = new RegExp(`^/api/v1/organizations(?:/${identifier})?$`);
  const workspaces = new RegExp(`^/api/v1/organizations/${identifier}/workspaces$`);
  const workspace = new RegExp(`^/api/v1/workspaces/${identifier}$`);
  const lifecycle = new RegExp(`^/api/v1/(?:organizations|workspaces)/${identifier}/(?:suspend|reactivate)$`);
  const selectors = path === "/api/v1/management/actions";
  const listing = path === "/api/v1/organizations" || workspaces.test(path);
  if (query && (!selectors && !listing || method !== "GET")) return false;
  const params = new URLSearchParams(query);
  const seen = new Set<string>();
  for (const [key] of params) {
    if (seen.has(key) || !(selectors ? ["organizationId", "workspaceId"] : ["offset", "limit", "search"]).includes(key)) return false;
    seen.add(key);
  }
  if (selectors || path === "/api/v1/contexts") return method === "GET";
  if (lifecycle.test(path)) return !query && method === "POST";
  if (listing) return method === "GET" || (!query && method === "POST");
  return !query && (org.test(path) || workspace.test(path)) && ["GET", "PATCH"].includes(method);
}
