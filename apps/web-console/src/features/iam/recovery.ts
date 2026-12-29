/** Reconciliation routing only: never a command, subject, password or session.
 * The server independently reauthenticates actor/scope/original-action authority.
 */
import { tenantScope } from "../organizations/api";
import type { Scope } from "./api";

export type Recovery = { operationId: string; action: string; scope: Scope };
const actions = new Set([
  "identity.create", "identity.update", "identity.suspend", "identity.reactivate",
  "identity.sessions.revoke", "membership.add", "membership.suspend",
  "membership.reactivate", "membership.revoke",
]);
function parse(value: unknown): Recovery {
  if (!value || typeof value !== "object" || Array.isArray(value)) throw new Error("invalid recovery");
  const row = value as Record<string, unknown>;
  if (Object.keys(row).sort().join(",") !== "action,operationId,scope"
    || typeof row.operationId !== "string" || !/^[a-z][a-z0-9._-]{0,127}$/.test(row.operationId)
    || typeof row.action !== "string" || !actions.has(row.action)) throw new Error("invalid recovery");
  return { operationId: row.operationId, action: row.action, scope: tenantScope(row.scope) };
}
const key = (actor: string) => `eaag.iam.pending.${actor}`;
export function loadRecovery(actor: string): Recovery | null {
  if (!actor) return null;
  try {
    const raw = sessionStorage.getItem(key(actor));
    return raw ? parse(JSON.parse(raw)) : null;
  } catch { return null; }
}
export function saveRecovery(actor: string, value: Recovery | null): boolean {
  if (!actor) return false;
  try {
    if (value) sessionStorage.setItem(key(actor), JSON.stringify(parse(value)));
    else sessionStorage.removeItem(key(actor));
    return true;
  } catch { return false; }
}
