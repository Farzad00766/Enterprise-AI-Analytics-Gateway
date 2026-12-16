import { useTranslation } from "react-i18next";
import { Button, DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuLabel, DropdownMenuTrigger } from "@eaag/shared-ui";
import { useSession } from "./session";

export function AccountMenu() {
  const { t } = useTranslation();
  const { account, logout, phase } = useSession();
  if (!account || phase !== "authenticated") return null;
  return <DropdownMenu><DropdownMenuTrigger asChild>
    <Button variant="outline" aria-label={t("identity.account")}><bdi>{account.displayName}</bdi></Button>
  </DropdownMenuTrigger><DropdownMenuContent align="end">
    <DropdownMenuLabel>{t("identity.account")}</DropdownMenuLabel>
    <DropdownMenuLabel><bdi>{account.principalId}</bdi></DropdownMenuLabel>
    <DropdownMenuItem onSelect={() => { void logout().catch(() => { /* Session state reports uncertain revocation. */ }); }}>{t("identity.logout")}</DropdownMenuItem>
  </DropdownMenuContent></DropdownMenu>;
}
