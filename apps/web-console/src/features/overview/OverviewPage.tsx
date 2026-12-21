import { Activity, Bot, Building2, Database, RefreshCw, Share2, ShieldCheck } from "lucide-react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";

import { Badge, Button, CardContent, CardHeader, CardTitle, SpotlightCard, StatefulButton } from "@eaag/shared-ui";

import type { HealthResult } from "../../api/health";
import { useSystemHealth } from "../system-health/useSystemHealth";

function stateKey(result: HealthResult | null): string {
  if (!result) return "health.states.idle";
  switch (result.state) {
    case "alive": return "health.states.alive";
    case "ready": return "health.states.ready";
    case "not_ready":
    case "unavailable": return "health.states.notReady";
    case "busy": return "health.states.busy";
    case "timeout": return "health.states.timeout";
    case "unreachable": return "health.states.unreachable";
    case "invalid_response": return "health.states.invalidResponse";
    case "server_error": return "health.states.serverError";
  }
}

function stateVariant(result: HealthResult | null): "success" | "warning" | "error" | "neutral" {
  if (!result) return "neutral";
  if (result.state === "alive" || result.state === "ready") return "success";
  if (result.state === "unreachable" || result.state === "invalid_response" || result.state === "server_error") return "error";
  return "warning";
}

export function OverviewPage() {
  const { t, i18n } = useTranslation();
  const { live, ready, checking, stale, checkedAt, refresh } = useSystemHealth("overview-readiness");
  const futureCapabilities = [
    { key: "dataSourcesStatus", icon: Database },
    { key: "aiConsumersStatus", icon: Bot },
    { key: "publishedToolsStatus", icon: Share2 },
    { key: "securityEventsStatus", icon: ShieldCheck },
  ] as const;

  return (
    <div className="flex flex-col gap-5">
      <header>
        <h1 className="text-2xl font-bold">{t("overview.title")}</h1>
        <p className="text-sm text-muted-foreground">{t("overview.description")}</p>
      </header>

      <div className="grid gap-5 lg:grid-cols-2">
        <SpotlightCard data-overview="readiness">
          <CardHeader>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <CardTitle>{t("overview.readinessTitle")}</CardTitle>
              <Badge variant={stale ? "warning" : stateVariant(ready ?? live)}>
                {stale ? t("overview.staleBadge") : t(stateKey(ready ?? live))}
              </Badge>
            </div>
            <p className="text-sm text-muted-foreground">{t("overview.readinessDescription")}</p>
          </CardHeader>
          <CardContent className="space-y-4">
            {stale ? (
              <p role="status" className="rounded-control border border-warning bg-warning-bg p-3 text-xs text-warning">
                {t("overview.staleWarning")}
              </p>
            ) : null}
            <dl className="grid gap-3 sm:grid-cols-2">
              <div className="rounded-control border border-border bg-background p-3">
                <dt className="flex items-center gap-2 text-xs font-semibold text-muted-foreground">
                  <Activity className="size-4" aria-hidden />
                  {t("overview.liveness")}
                </dt>
                <dd className="mt-1 text-sm font-medium">{t(stateKey(live))}{stale ? <span className="ms-1 text-xs font-normal text-warning">({t("overview.lastVerifiedShort")})</span> : null}</dd>
              </div>
              <div className="rounded-control border border-border bg-background p-3">
                <dt className="flex items-center gap-2 text-xs font-semibold text-muted-foreground">
                  <Activity className="size-4" aria-hidden />
                  {t("overview.readiness")}
                </dt>
                <dd className="mt-1 text-sm font-medium">{t(stateKey(ready))}{stale ? <span className="ms-1 text-xs font-normal text-warning">({t("overview.lastVerifiedShort")})</span> : null}</dd>
              </div>
            </dl>
            <p className="text-xs text-muted-foreground">
              {t(stale ? "overview.lastVerified" : "overview.lastChecked")}
              {checkedAt
                ? " · " + new Intl.DateTimeFormat(i18n.resolvedLanguage === "fa" ? "fa-IR" : "en-US", { dateStyle: "medium", timeStyle: "medium" }).format(checkedAt)
                : " · —"}
            </p>
            <StatefulButton
              type="button"
              className="h-9"
              disabled={checking}
              aria-label={t("overview.refresh")}
              successText={t("overview.checksUpdated")}
              errorText={t("overview.checkFailed")}
              onClick={async () => {
                if (!await refresh()) throw new Error("Readiness check did not confirm readiness");
              }}
            >
              <RefreshCw className={checking ? "size-4 motion-safe:animate-spin" : "size-4"} aria-hidden />
              {checking ? t("overview.checking") : t("overview.refresh")}
            </StatefulButton>
          </CardContent>
        </SpotlightCard>

        <SpotlightCard data-overview="shortcuts">
          <CardHeader>
            <CardTitle>{t("overview.organizationsTitle")}</CardTitle>
            <p className="text-sm text-muted-foreground">{t("overview.organizationsDescription")}</p>
          </CardHeader>
          <CardContent className="space-y-3">
            <Button asChild variant="outline" size="sm">
              <Link to="/organizations">
                <Building2 className="size-4" aria-hidden />
                {t("overview.openOrganizations")}
              </Link>
            </Button>
            <div className="border-t border-border pt-3">
              <p className="text-sm font-semibold">{t("overview.healthTitle")}</p>
              <p className="mb-2 text-sm text-muted-foreground">{t("overview.healthDescription")}</p>
              <Button asChild variant="ghost" size="sm">
                <Link to="/system-health">
                  <Activity className="size-4" aria-hidden />
                  {t("overview.openSystemHealth")}
                </Link>
              </Button>
            </div>
          </CardContent>
        </SpotlightCard>
      </div>

      <SpotlightCard data-overview="capabilities">
        <CardHeader>
          <CardTitle>{t("overview.capabilitiesTitle")}</CardTitle>
          <p className="text-sm text-muted-foreground">{t("overview.capabilitiesDescription")}</p>
        </CardHeader>
        <CardContent>
          <ul className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            {futureCapabilities.map(({ key, icon: Icon }) => (
              <li key={key} className="flex items-center justify-between gap-2 rounded-control border border-border bg-background p-3">
                <span className="flex items-center gap-2 text-sm font-medium">
                  <Icon className="size-4 text-muted-foreground" aria-hidden />
                  {t(`overview.${key}`)}
                </span>
                <Badge variant="neutral">{t("overview.notImplemented")}</Badge>
              </li>
            ))}
          </ul>
        </CardContent>
      </SpotlightCard>
    </div>
  );
}
