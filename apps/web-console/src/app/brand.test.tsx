import { render } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { Brand, PRODUCT_DESCRIPTION, PRODUCT_NAME, PRODUCT_SHORT_NAME } from "@eaag/shared-ui";
import { en } from "./locales/en";
import { fa } from "./locales/fa";

describe("ORACLE NEXUS product brand (BRAND-001)", () => {
  it("uses the canonical product identity constants", () => {
    expect(PRODUCT_NAME).toBe("ORACLE NEXUS");
    expect(PRODUCT_SHORT_NAME).toBe("NEXUS");
    expect(PRODUCT_DESCRIPTION).toBe("Enterprise AI Data Access & Security Gateway");
  });

  it("renders the full wordmark emphasizing NEXUS and stays Latin-ordered", () => {
    const { container } = render(<Brand />);
    expect(container.querySelector('[dir="ltr"]')).toBeInTheDocument();
    expect(container.textContent).toContain("ORACLE");
    expect(container.textContent).toContain("NEXUS");
  });

  it("renders the compact short name", () => {
    const { container } = render(<Brand variant="compact" />);
    expect(container.textContent).toContain("NEXUS");
    expect(container.textContent).not.toContain("ORACLE");
  });

  it("keeps localized application names on the canonical brand", () => {
    expect(en.app.name).toBe("ORACLE NEXUS");
    expect(fa.app.name).toBe("ORACLE NEXUS");
  });

  it("does not expose EAAG as the user-facing product brand", () => {
    const surface = [
      en.app.name, fa.app.name,
      en.design.title, fa.design.title,
      en.nav.designSystem, fa.nav.designSystem,
    ];
    for (const value of surface) expect(value).not.toMatch(/\bEAAG\b/);
  });
});
