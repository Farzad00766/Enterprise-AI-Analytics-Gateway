// @vitest-environment node
import { readFileSync, readdirSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";

describe("Velora presentation dependency boundaries", () => {
  const directory = resolve(import.meta.dirname, "../../../../packages/shared-ui/src/velora");
  it("has no app, backend, credential or tenant authority imports", () => {
    for (const name of readdirSync(directory).filter((value) => value.endsWith(".tsx"))) {
      const source = readFileSync(resolve(directory, name), "utf8");
      const imports = [...source.matchAll(/from\s+["']([^"']+)["']/g)].map((match) => match[1]);
      for (const target of imports) {
        expect(["react", "motion/react", "../lib/utils", "./motion-policy", "lucide-react",
          "@tanstack/react-table", "../components/button", "../components/dropdown-menu",
          "../components/input", "../components/select", "../components/skeleton", "../components/table"]).toContain(target);
      }
      expect(source).not.toMatch(/\b(fetch|XMLHttpRequest|WebSocket|localStorage|sessionStorage)\b/);
    }
  });
  it("retains only the explicitly selected registry artifacts and required shadcn primitives", () => {
    expect(readdirSync(resolve(directory, "upstream")).sort()).toEqual([
      "animated-beam.json", "animated-sidebar.json", "blur-fade.json", "grid-pattern.json",
      "spotlight-card.json", "stateful-button.json", "theme-toggler.json",
      "data-grid.json", "dock.json", "bento-grid.json", "card-hover-effect.json",
      "wobble-card.json", "tilt-card.json", "3d-card.json", "3d-marquee.json",
      "aurora-background.json", "background-beams.json", "background-boxes.json",
      "ripple.json", "border-beam.json", "moving-border.json", "glowing-effect.json",
      "shimmer-button.json", "number-ticker.json", "animated-list.json",
      "multi-step-loader.json", "timeline.json", "shadcn-dropdown-menu.json",
      "shadcn-select.json", "shadcn-input.json", "shadcn-table.json",
    ].sort());
  });
});
