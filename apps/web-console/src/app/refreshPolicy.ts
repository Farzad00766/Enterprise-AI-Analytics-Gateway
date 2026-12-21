/** Centralized, bounded frontend refresh policy. Security revalidation stays explicit. */
export const REFRESH_POLICY = {
  sessionRevalidationMs: 60_000,
  systemHealthMs: 15_000,
  overviewReadinessMs: 30_000,
  management: "mutation_or_manual",
} as const;

export type HealthRefreshPurpose = "system-health" | "overview-readiness";

export function healthRefreshInterval(purpose: HealthRefreshPurpose): number {
  return purpose === "system-health"
    ? REFRESH_POLICY.systemHealthMs
    : REFRESH_POLICY.overviewReadinessMs;
}

export function backgroundRefreshAllowed(doc: Pick<Document, "visibilityState"> = document): boolean {
  return doc.visibilityState === "visible";
}
