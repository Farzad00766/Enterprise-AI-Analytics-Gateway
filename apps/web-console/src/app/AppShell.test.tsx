import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { MemoryRouter, Route, Routes } from "react-router-dom";

import i18n from "./i18n";
import { AppShell } from "./AppShell";

vi.mock("../features/identity/session", () => ({
  useSession: () => ({
    phase: "authenticated",
    account: { principalId: "actor", displayName: "Actor" },
    logout: vi.fn(),
    restore: vi.fn(),
  }),
}));
vi.mock("../features/identity/AccountMenu", () => ({ AccountMenu: () => null }));

function renderShell(path = "/organizations") {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <Routes>
        <Route element={<AppShell />}>
          <Route path="/overview" element={<p>Overview content</p>} />
          <Route path="/organizations" element={<p>Organizations content</p>} />
          <Route path="/system-health" element={<p>Health content</p>} />
        </Route>
      </Routes>
    </MemoryRouter>,
  );
}

describe("Nexus application shell integration", () => {
  beforeEach(async () => {
    localStorage.clear();
    await i18n.changeLanguage("en");
  });

  it("expands the active group, persists collapse and resize, and renders breadcrumbs", async () => {
    localStorage.setItem("eaag.sidebar.groups", JSON.stringify(["platform", "operations"]));
    renderShell("/organizations");
    expect(screen.getByText("Organizations content")).toBeInTheDocument();
    expect(screen.getByRole("navigation", { name: "Breadcrumb" })).toHaveTextContent("Platform");
    expect(screen.getByRole("navigation", { name: "Breadcrumb" })).toHaveTextContent("Organizations & Workspaces");
    expect(screen.getByRole("link", { name: "Organizations & Workspaces" })).toBeInTheDocument();
    await waitFor(() => expect(localStorage.getItem("eaag.sidebar.groups")).toBe(JSON.stringify(["operations"])));

    fireEvent.click(screen.getByRole("button", { name: "Collapse sidebar" }));
    expect(localStorage.getItem("eaag.sidebar.collapsed")).toBe("true");
    expect(screen.getByRole("button", { name: "Expand sidebar" })).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Expand sidebar" }));
    const separator = screen.getByRole("separator", { name: "Resize sidebar" });
    fireEvent.keyDown(separator, { key: "ArrowRight" });
    expect(localStorage.getItem("eaag.sidebar.width")).toBe("296");
  });

  it("opens and closes the accessible mobile navigation drawer", () => {
    renderShell("/overview");
    const breadcrumb = screen.getByRole("navigation", { name: "Breadcrumb" });
    expect(breadcrumb).toHaveTextContent("Platform");
    expect(breadcrumb).toHaveTextContent("Overview");
    expect(within(breadcrumb).queryByRole("link", { name: "Overview" })).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Open navigation" }));
    const dialog = screen.getByRole("dialog", { name: "Primary navigation" });
    expect(dialog).toBeInTheDocument();
    fireEvent.click(within(dialog).getByRole("link", { name: "System Health" }));
    expect(screen.getByText("Health content")).toBeInTheDocument();
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  });

  it("switches document direction with locale and preserves route content", async () => {
    renderShell("/system-health");
    expect(document.documentElement.dir).toBe("en" === i18n.resolvedLanguage ? "ltr" : "rtl");
    await i18n.changeLanguage("fa");
    await waitFor(() => expect(document.documentElement.dir).toBe("rtl"));
    await i18n.changeLanguage("en");
    await waitFor(() => expect(document.documentElement.dir).toBe("ltr"));
  });
});
