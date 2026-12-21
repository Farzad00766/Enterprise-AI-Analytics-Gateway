import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";

import { Badge, Button, CardContent, CardHeader, SpotlightCard } from "@eaag/shared-ui";

import { findNavItemById } from "../../app/navigation";

export function CapabilityPlaceholderPage({ itemId }: { itemId: string }) {
  const { t } = useTranslation();
  const item = findNavItemById(itemId);
  if (!item) {
    return (
      <SpotlightCard>
        <CardContent className="pt-5">
          <p role="alert" className="text-sm text-error">{t("notFound.description")}</p>
        </CardContent>
      </SpotlightCard>
    );
  }
  const Icon = item.icon;
  return (
    <div className="mx-auto max-w-3xl space-y-4" data-placeholder={item.id}>
      <p className="text-xs font-semibold uppercase tracking-wide text-primary">{t("placeholder.eyebrow")}</p>
      <SpotlightCard>
        <CardHeader>
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div className="flex items-center gap-3">
              <span className="grid size-10 place-items-center rounded-control bg-selection text-primary">
                <Icon className="size-5" aria-hidden />
              </span>
              <div>
                <h1 className="text-2xl font-bold">{t(item.labelKey)}</h1>
                <p className="text-sm text-muted-foreground">{t(item.purposeKey)}</p>
              </div>
            </div>
            <Badge variant="warning">{t("placeholder.status")}</Badge>
          </div>
        </CardHeader>
        <CardContent className="space-y-4">
          <p className="text-sm text-muted-foreground">{t("placeholder.description")}</p>
          <p className="rounded-control border border-border bg-background p-3 text-xs text-muted-foreground">
            {t("placeholder.scope")}
          </p>
          <Button asChild variant="outline" size="sm">
            <Link to="/overview">{t("placeholder.backToOverview")}</Link>
          </Button>
        </CardContent>
      </SpotlightCard>
    </div>
  );
}
