import { useLocation } from "react-router-dom";
import { useTranslation } from "react-i18next";

import { BrandMark, BrandWordmark, SidebarBody, SidebarLink } from "@eaag/shared-ui";

import { environments } from "./navigation";

export function Sidebar() {
  const { t } = useTranslation();
  const { pathname } = useLocation();

  return (
    <SidebarBody
      label={t("app.name")}
      title={<BrandWordmark />}
      logo={<BrandMark />}
      openLabel={t("nav.openNavigation")}
      closeLabel={t("nav.closeNavigation")}
      pinLabel={t("nav.pinNavigation")}
    >
      {environments.map((env) => (
        <section key={env.key} className="eaag-nav-section">
          <h2
            className="eaag-nav-heading px-2 pb-1 text-[10px] font-bold uppercase tracking-wide text-muted"
          >
            {t(env.labelKey)}
          </h2>
          <ul className="flex flex-col gap-0.5">
            {env.items.map((item) => {
              const Icon = item.icon;
              if (item.available) {
                return (
                  <li key={item.key}>
                    <SidebarLink href={item.route} label={t(item.labelKey)}
                      active={pathname === item.route} icon={<Icon aria-hidden />} />
                  </li>
                );
              }
              return (
                <li key={item.key}>
                  <span
                    aria-disabled="true"
                    title={`${t(item.labelKey)} · ${t("nav.unavailable")}`}
                    className="eaag-nav-unavailable flex h-10 cursor-not-allowed items-center gap-3 overflow-hidden rounded-control px-2.5 text-sm text-muted"
                  >
                    <Icon className="size-5 shrink-0" aria-hidden />
                    <span className="eaag-nav-label truncate">{t(item.labelKey)} · {t("nav.unavailable")}</span>
                  </span>
                </li>
              );
            })}
          </ul>
        </section>
      ))}
    </SidebarBody>
  );
}
