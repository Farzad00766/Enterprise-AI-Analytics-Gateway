import { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { Navigate } from "react-router-dom";
import { BlurFade, Brand, Button, DotPattern, MotionPolicy, SpotlightCard, StatefulButton } from "@eaag/shared-ui";
import { AuroraBackground, BackgroundBeams, BorderBeam, GlowingEffect } from "@eaag/shared-ui/velora-catalogue";
import { PRODUCT_DESCRIPTION } from "@eaag/shared-ui";
import { LanguageToggle, ThemeToggle } from "../../app/PresentationControls";
import { applyTheme, storedTheme } from "../../app/theme";
import { useSession } from "./session";
import "./identity.css";

export function LoginPage() {
  const { t, i18n } = useTranslation();
  const session = useSession();
  const [id, setId] = useState("");
  const [password, setPassword] = useState("");
  const [visible, setVisible] = useState(false);
  const [failed, setFailed] = useState(false);
  const [reduced, setReduced] = useState(false);
  const form = useRef<HTMLFormElement>(null);
  const submitting = useRef(false);
  useEffect(() => {
    document.documentElement.lang = i18n.language;
    document.documentElement.dir = i18n.language === "fa" ? "rtl" : "ltr";
    applyTheme(storedTheme());
  }, [i18n.language]);
  if (session.phase === "authenticated") return <Navigate to="/system-health" replace />;
  const busy = session.phase === "authenticating" || session.phase === "initializing" || session.phase === "logging-out";
  const problem = ["unavailable", "invalid", "expired", "uncertain"].includes(session.phase) ? session.phase : failed ? "denied" : null;
  const submit = async () => {
    if (submitting.current || !form.current?.reportValidity()) return;
    submitting.current = true;
    setFailed(false);
    try {
      await session.login(id, password);
    } catch (error) {
      setFailed(true);
      throw error;
    } finally {
      setPassword(""); setVisible(false); submitting.current = false;
    }
  };
  return <MotionPolicy paused={reduced}><div data-reduced={reduced} className="eaag-login relative flex min-h-full flex-col overflow-hidden bg-background">
    <AuroraBackground intensity="subtle" />
    <BackgroundBeams count={3} />
    <DotPattern className="opacity-40" />
    <header className="relative z-10 flex min-h-16 items-center gap-3 border-b border-border bg-panel/70 px-5 backdrop-blur">
      <Brand variant="full" className="text-base" />
      <div className="ms-auto flex flex-wrap gap-2">
        <Button size="sm" variant="ghost" aria-pressed={reduced} onClick={() => setReduced((old) => !old)}>{t("identity.reduce")}</Button>
        <ThemeToggle /><LanguageToggle />
      </div>
    </header>
    <main className="relative z-10 mx-auto grid w-full max-w-5xl flex-1 content-center items-center gap-8 px-5 py-10 md:grid-cols-2">
      <section className="space-y-5">
        <p className="text-sm font-semibold uppercase tracking-wide text-primary">{PRODUCT_DESCRIPTION}</p>
        <h1 className="text-3xl font-bold tracking-tight">{t("identity.title")}</h1>
        <p className="text-xl text-muted-foreground">{t("identity.subtitle")}</p>
        <p className="max-w-md text-sm text-muted-foreground">{t("identity.description")}</p>
        <p className="text-xs text-muted-foreground">{t("identity.privacy")}</p>
      </section>
      <BlurFade>
        <div className="relative rounded-2xl">
          <BorderBeam duration={8} size={48} />
          <GlowingEffect halo={false} />
          <SpotlightCard className="border-border/60">
            <form ref={form} className="space-y-5 p-6 sm:p-8" onSubmit={(event) => { event.preventDefault(); form.current?.querySelector<HTMLButtonElement>('button[type="submit"]')?.click(); }}>
              <h2 className="text-lg font-semibold">{t("identity.session")}</h2>
              <label className="block space-y-2"><span>{t("identity.identifier")}</span>
                <input name="username" autoComplete="username" dir="ltr" required maxLength={128}
                  className="flex h-11 w-full rounded-control border border-border-control bg-panel px-3 text-foreground"
                  value={id} onChange={(event) => setId(event.target.value)} disabled={busy} /></label>
              <label className="block space-y-2"><span>{t("identity.password")}</span>
                <input name="password" autoComplete="current-password" required maxLength={1024}
                  type={visible ? "text" : "password"}
                  className="flex h-11 w-full rounded-control border border-border-control bg-panel px-3 text-foreground"
                  value={password} onChange={(event) => setPassword(event.target.value)} disabled={busy} /></label>
              <Button type="button" variant="ghost" size="sm" aria-pressed={visible} onClick={() => setVisible((old) => !old)}>{t(visible ? "identity.hide" : "identity.show")}</Button>
              {problem && <p role="alert" className="rounded-control border border-error bg-error-bg p-3 text-sm text-error">{t(`identity.${problem}`)}</p>}
              {busy && <p role="status" className="text-sm">{t(session.phase === "authenticating" ? "identity.authenticating" : "identity.checking")}</p>}
              <div className="flex flex-wrap gap-3">
                <StatefulButton type="submit" disabled={busy} className="min-w-36"
                  successText={t("identity.signedIn")} errorText={t("identity.failed")}
                  onClick={(event) => { event.preventDefault(); return submit(); }}>{t("identity.login")}</StatefulButton>
                <Button type="button" variant="outline" disabled={busy} onClick={() => void session.restore()}>{t("identity.restore")}</Button>
              </div>
            </form>
          </SpotlightCard>
        </div>
      </BlurFade>
    </main>
    <footer className="relative z-10 px-5 pb-6 text-center text-xs text-muted-foreground">{t("identity.controlled")}</footer>
  </div></MotionPolicy>;
}
