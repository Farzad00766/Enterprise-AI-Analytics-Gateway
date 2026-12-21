import { useRef, useState } from "react";
import { Check, Copy, RefreshCw, TriangleAlert, X, Monitor, Server } from "lucide-react";
import { useTranslation } from "react-i18next";

import { AnimatedBeam, Badge, BlurFade, Button, Card, CardContent, CardHeader, CardTitle, DotPattern, Skeleton, SpotlightCard, StatefulButton } from "@eaag/shared-ui";

import type { HealthResult } from "../../api/health";
import { useSystemHealth } from "./useSystemHealth";

type StatusVariant = "success" | "warning" | "error" | "info" | "neutral" | "outline";

function statusOf(state: HealthResult["state"]): {
  variant: StatusVariant;
  labelKey: string;
  descriptionKey: string;
} {
  switch (state) {
    case "alive":
      return { variant: "success", labelKey: "health.states.alive", descriptionKey: "health.description.live" };
    case "ready":
      return { variant: "success", labelKey: "health.states.ready", descriptionKey: "health.description.ready" };
    case "not_ready":
      return { variant: "warning", labelKey: "health.states.notReady", descriptionKey: "health.description.notReady" };
    case "unavailable":
      return { variant: "warning", labelKey: "health.states.unavailable", descriptionKey: "health.description.notReady" };
    case "unreachable":
      return { variant: "error", labelKey: "health.states.unreachable", descriptionKey: "health.description.unreachable" };
    case "busy":
      return { variant: "warning", labelKey: "health.states.busy", descriptionKey: "health.states.busy" };
    case "timeout":
      return { variant: "warning", labelKey: "health.states.timeout", descriptionKey: "health.states.timeout" };
    case "invalid_response":
      return { variant: "error", labelKey: "health.states.invalidResponse", descriptionKey: "health.states.invalidResponse" };
    case "server_error":
      return { variant: "error", labelKey: "health.states.serverError", descriptionKey: "health.states.serverError" };
  }
}

interface HealthRowProps {
  title: string;
  route: string;
  result: HealthResult | null;
  checking: boolean;
  stale: boolean;
}

function HealthRow({ title, route, result, checking, stale }: HealthRowProps) {
  const { t } = useTranslation();
  const [copied, setCopied] = useState(false);

  if (checking && result === null) {
    return (
      <SpotlightCard>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            {title}
            <Skeleton className="h-4 w-24" />
          </CardTitle>
        </CardHeader>
        <CardContent>
          <Skeleton className="h-4 w-full" />
        </CardContent>
      </SpotlightCard>
    );
  }

  const meta = result ? statusOf(result.state) : null;
  const requestId = result?.requestId;

  return (
    <SpotlightCard>
      <CardHeader>
        <CardTitle className="flex flex-wrap items-center gap-2">
          {title}
          {meta ? <Badge variant={meta.variant}>{t(meta.labelKey)}</Badge> : <Badge variant="neutral">{t("health.states.idle")}</Badge>}
          {stale ? <Badge variant="warning">{t("health.staleBadge")}</Badge> : null}
        </CardTitle>
        <code className="font-mono text-xs text-muted-foreground" dir="ltr">
          {route}
        </code>
      </CardHeader>
      <CardContent className="flex flex-col gap-3">
        <p className="text-sm text-muted-foreground">
          {meta ? t(meta.descriptionKey) : t("health.checking")}
        </p>
        {requestId ? (
          <div className="flex flex-wrap items-center gap-2">
            <span className="break-all font-mono text-xs text-muted-foreground" dir="ltr">
              {t("health.requestId")} {requestId}
            </span>
            <Button
              variant="ghost"
              size="sm"
              aria-label={t("health.copyId")}
              onClick={() => {
                void navigator.clipboard?.writeText(requestId);
                setCopied(true);
                window.setTimeout(() => setCopied(false), 1200);
              }}
            >
              {copied ? <Check /> : <Copy />}
              {copied ? t("health.copied") : t("health.copyId")}
            </Button>
          </div>
        ) : null}
      </CardContent>
    </SpotlightCard>
  );
}

export function SystemHealthPage() {
  const { t, i18n } = useTranslation();
  const { live, ready, checking, stale, checkedAt, refresh } = useSystemHealth();
  const containerRef = useRef<HTMLDivElement>(null);
  const fromRef = useRef<HTMLDivElement>(null);
  const toRef = useRef<HTMLDivElement>(null);
  const connectionResult = live && live.state !== "alive" ? live : ready ?? live;
  const connectionState = checking ? t("health.checking") : connectionResult
    ? t(statusOf(connectionResult.state).labelKey) : t("health.states.idle");
  const connectionColor = checking ? "var(--primary)" :
    live?.state === "alive" && ready?.state === "ready" ? "var(--success)" :
    live?.state === "unreachable" || ready?.state === "invalid_response" ? "var(--error)" : "var(--warning)";

  const backendUnavailable = live?.state === "unreachable" && !checking;

  return (
    <div className="flex flex-col gap-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold">{t("health.title")}</h1>
          <p className="text-sm text-muted-foreground">
            {t(stale ? "health.lastVerified" : "health.lastChecked")}
            {checkedAt
              ? " · " + new Intl.DateTimeFormat(i18n.resolvedLanguage === "fa" ? "fa-IR" : "en-US", { dateStyle: "medium", timeStyle: "medium" }).format(checkedAt)
              : " · —"}
          </p>
        </div>
        <StatefulButton onClick={async () => {
          if (!await refresh()) throw new Error("Health check did not confirm readiness");
        }} disabled={checking} aria-label={t("health.refresh")}
          successText={t("health.checksUpdated")} errorText={t("health.requestFailed")}>
          <RefreshCw className={checking ? "motion-safe:animate-spin size-4" : "size-4"} />
          {checking ? t("health.checking") : t("health.refresh")}
        </StatefulButton>
      </div>

      <BlurFade>
        <SpotlightCard>
          <div className="px-5 pt-5 flex flex-wrap items-center justify-between gap-2">
            <h2 className="font-semibold">{t("health.connection")}</h2>
            <span role="status" className="text-sm font-medium" style={{ color: connectionColor }}>{t("health.backend")} · {connectionState}</span>
          </div>
          <div className="eaag-connection" ref={containerRef}>
            <DotPattern className="opacity-40" />
            <AnimatedBeam containerRef={containerRef} fromRef={fromRef} toRef={toRef}
              active={checking} duration={1} pathWidth={2}
              reverse={i18n.resolvedLanguage === "fa"}
              gradientStartColor={connectionColor} gradientStopColor={connectionColor} />
            <div className="eaag-connection-node" ref={fromRef}><Monitor aria-hidden className="size-5 text-primary" />{t("health.client")}</div>
            <div className="eaag-connection-node" ref={toRef}><Server aria-hidden className="size-5" style={{ color: connectionColor }} />{t("health.backend")}</div>
          </div>
          <p className="px-5 pb-5 text-xs text-muted-foreground">{t("health.connectionNote")}</p>
        </SpotlightCard>
      </BlurFade>
      {backendUnavailable ? (
        <SpotlightCard>
          <CardContent className="flex flex-col gap-2 pt-5">
            <div className="flex items-center gap-2 text-error">
              <TriangleAlert aria-hidden />
              <span className="font-semibold">{t("health.states.unreachable")}</span>
            </div>
            <p className="text-sm text-muted-foreground">{t("health.description.unreachable")}</p>
          </CardContent>
        </SpotlightCard>
      ) : null}

      {stale ? (
        <p role="status" className="rounded-control border border-warning bg-warning-bg p-3 text-sm text-warning">
          {t("health.staleWarning")}
        </p>
      ) : null}

      <div className="grid gap-5 lg:grid-cols-2" aria-busy={checking}>
        <HealthRow title={t("health.liveness")} route={t("health.livenessRoute")} result={live} checking={checking} stale={stale} />
        <HealthRow title={t("health.readiness")} route={t("health.readinessRoute")} result={ready} checking={checking} stale={stale} />
      </div>

      <Card>
        <CardContent className="flex flex-wrap items-center gap-2 pt-5">
          <Badge variant="info">{t("health.mode")}</Badge>
          <Badge variant="warning">
            <X className="h-3 w-3" /> {t("health.gateABlocked")}
          </Badge>
          <Badge variant="error">{t("health.productionDisabled")}</Badge>
          <span className="text-xs text-muted-foreground">{t("health.planningContext")}</span>
        </CardContent>
      </Card>
    </div>
  );
}
