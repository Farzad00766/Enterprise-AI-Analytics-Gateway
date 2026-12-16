import { useEffect, useRef, useState } from "react";
import { Activity, Palette, PanelLeft } from "lucide-react";
import { useTranslation } from "react-i18next";
import {
  AnimatedBeam, AnimatedSidebar, Button, SidebarBody, SidebarLink, SpotlightCard, ThemeToggler,
} from "@eaag/shared-ui";
import {
  AuroraBackground, BackgroundBeams,
  BackgroundBoxes, BentoCard, BentoGrid, BorderBeam, Card3D, Card3DItem,
  Dock, DockIcon, GlowingEffect, HoverCards, Marquee3D, MovingBorder,
  Ripple, TiltCard, WobbleCard,
} from "@eaag/shared-ui/velora-catalogue";
import { applyTheme, persistTheme, storedTheme } from "../../app/theme";
import { BlurDemo, DataDisplayDemo, DotDemo, ListDemo, ProcessDemo, ShimmerDemo, StatefulDemo, TickerDemo, TimelineDemo } from "./StudioDemos";

function BeamPreview({ playing }: { playing: boolean }) {
  const { t } = useTranslation();
  const containerRef = useRef<HTMLDivElement>(null);
  const fromRef = useRef<HTMLDivElement>(null);
  const toRef = useRef<HTMLDivElement>(null);
  return <div ref={containerRef} className="relative flex min-h-44 items-center justify-between gap-10 p-8">
    <AnimatedBeam containerRef={containerRef} fromRef={fromRef} toRef={toRef} active={playing} />
    <div ref={fromRef} className="relative z-10 rounded-control border border-border bg-panel p-3">{t("design.component")}</div>
    <div ref={toRef} className="relative z-10 rounded-control border border-border bg-panel p-3">{t("design.preview")}</div>
  </div>;
}

export function ComponentPreview({ id, playing }: { id: string; playing: boolean }) {
  const { t, i18n } = useTranslation();
  const [theme, setTheme] = useState(storedTheme);
  const [clicks, setClicks] = useState(0);
  useEffect(() => {
    const update = () => setTheme(storedTheme());
    window.addEventListener("eaag-theme-change", update);
    return () => window.removeEventListener("eaag-theme-change", update);
  }, []);
  const toggleTheme = () => {
    const next = theme === "dark" ? "light" : "dark";
    persistTheme(next); applyTheme(next); setTheme(next);
  };
  const interactive = <Button onClick={() => setClicks((value) => value + 1)}>{t("design.try")} · {new Intl.NumberFormat(i18n.language).format(clicks)}</Button>;
  const content = <div className="space-y-3 p-6"><Palette aria-hidden className="size-6" /><h3 className="font-semibold">{t("design.sampleTitle")}</h3><p className="text-sm">{t("design.sampleDescription")}</p>{interactive}</div>;
  const background = (effect: React.ReactNode) => <div className="relative min-h-60 overflow-hidden rounded-panel">{effect}<div className="pointer-events-none relative z-10 p-8"><h3 className="font-semibold">{t("design.sampleTitle")}</h3><p className="mt-2 text-sm text-muted-foreground">{t("design.decorative")}</p></div></div>;
  switch (id) {
    case "animated-sidebar": return <AnimatedSidebar className="h-72">
      <SidebarBody title="NEXUS" logo={<PanelLeft aria-hidden />} label={t("design.preview")}
        pinLabel={t("nav.pinNavigation")} openLabel={t("nav.openNavigation")} closeLabel={t("nav.closeNavigation")}>
        <SidebarLink href="/system-health" label={t("health.title")} icon={<Activity aria-hidden />} />
      </SidebarBody><div className="min-w-0 flex-1 p-6">{t("design.shellNote")}</div>
    </AnimatedSidebar>;
    case "theme-toggler": return <div className="flex items-center gap-4 p-8"><ThemeToggler isDark={theme === "dark"} onToggle={toggleTheme} label={t(theme === "dark" ? "nav.lightTheme" : "nav.darkTheme")} /><p>{t("design.themeNote")}</p></div>;
    case "dock": return <div className="p-8"><Dock baseSize={44} magnification={52}><DockIcon label={t("health.title")} href="/system-health"><Activity aria-hidden /></DockIcon><DockIcon label={t("design.title")} onClick={() => setClicks((value) => value + 1)}><Palette aria-hidden /></DockIcon></Dock><p role="status" className="mt-4 text-center text-sm">{t("design.interactions")} · {new Intl.NumberFormat(i18n.language).format(clicks)}</p></div>;
    case "bento-grid": return <BentoGrid className="auto-rows-[14rem] md:grid-cols-2"><BentoCard name={t("health.title")} description={t("design.healthNote")} icon={<Activity aria-hidden />} href="/system-health" cta={t("design.open")} /><BentoCard name={t("design.title")} description={t("design.sampleDescription")} icon={<Palette aria-hidden />} background={<AuroraBackground intensity="subtle" />} /></BentoGrid>;
    case "spotlight-card": return <SpotlightCard>{content}</SpotlightCard>;
    case "card-hover-effect": return <HoverCards columns={2} items={[{ title: t("health.title"), description: t("design.healthNote"), href: "/system-health", icon: <Activity /> }, { title: t("studio.title"), description: t("design.sampleDescription"), href: "/__dev/components", icon: <Palette /> }]} />;
    case "wobble-card": return <WobbleCard strength={4} grain={false} contentClassName="p-0">{content}</WobbleCard>;
    case "tilt-card": return <div className="p-8"><TiltCard maxTilt={4} className="rounded-panel border border-border">{content}</TiltCard></div>;
    case "3d-card": return <div className="p-8"><Card3D maxTilt={4} cardClassName="rounded-panel border border-border bg-panel"><Card3DItem depth={12}>{content}</Card3DItem></Card3D></div>;
    case "3d-marquee": return <Marquee3D columns={3} images={Array(3).fill(theme === "dark" ? "/design/token-pattern-dark.svg" : "/design/token-pattern.svg")} />;
    case "aurora-background": return background(<AuroraBackground intensity="subtle" />);
    case "background-beams": return background(<BackgroundBeams count={3} />);
    case "background-boxes": return background(<BackgroundBoxes rows={12} cols={12} />);
    case "ripple": return background(<Ripple circles={4} baseSize={60} />);
    case "border-beam": return <div className="relative m-6 rounded-panel border border-border">{content}<BorderBeam duration={8} /></div>;
    case "moving-border": return <div className="p-8"><MovingBorder radius={6} onClick={() => setClicks((value) => value + 1)}>{t("design.try")} · {new Intl.NumberFormat(i18n.language).format(clicks)}</MovingBorder></div>;
    case "glowing-effect": return <div className="relative m-6 rounded-panel border border-border"><GlowingEffect halo={false} />{content}</div>;
    case "animated-beam": return <BeamPreview playing={playing} />;
    case "shimmer-button": return <ShimmerDemo />;
    case "number-ticker": return <TickerDemo />;
    case "animated-list": return <ListDemo playing={playing} />;
    case "multi-step-loader": return <ProcessDemo />;
    case "timeline": return <TimelineDemo />;
    case "data-grid": return <DataDisplayDemo />;
    case "stateful-button": return <StatefulDemo />;
    case "blur-fade": return <BlurDemo />;
    case "dot-pattern": return <DotDemo />;
    default: return null;
  }
}
