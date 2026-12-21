import { useTranslation } from "react-i18next";

import { Brand } from "@eaag/shared-ui";

export function AppLoading({ labelKey = "app.loading" }: { labelKey?: string }) {
  const { t } = useTranslation();
  return (
    <div
      role="status"
      aria-live="polite"
      aria-busy="true"
      className="flex min-h-full w-full flex-col items-center justify-center gap-3 bg-background p-6 text-foreground"
    >
      <Brand variant="full" className="text-base" />
      <p className="text-sm text-muted-foreground">{t(labelKey)}</p>
      <span className="h-1 w-20 rounded-full bg-border" aria-hidden />
    </div>
  );
}
