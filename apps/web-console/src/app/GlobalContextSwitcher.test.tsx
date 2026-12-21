import { fireEvent, render, screen, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { MemoryRouter, Route, Routes } from "react-router-dom";

import i18n from "./i18n";
import { GlobalContextSwitcher } from "./GlobalContextSwitcher";

const fetchMock = vi.fn();
const response = (body: unknown) => ({
  ok: true, status: 200, headers: new Headers(), json: async () => body,
});
const org = {
  organizationId: "org-a", name: "Synthetic Org", status: "active",
  effectiveStatus: "active", blockingReason: null, version: 1,
  createdAt: "2026-12-19T00:00:00Z", updatedAt: "2026-12-19T00:00:00Z",
  settings: { businessTimezone: "UTC", locale: "en", retentionPolicyRef: null, localityPolicyRef: null },
};
const workspace = {
  organizationId: "org-a", workspaceId: "ws-a", parentId: null, name: "Default Workspace",
  status: "active", effectiveStatus: "active", blockingReason: null,
  path: [{ workspaceId: "ws-a", name: "Default Workspace" }], pathRestricted: false,
  version: 1, createdAt: "2026-12-19T00:00:00Z", updatedAt: "2026-12-19T00:00:00Z",
  settings: { businessTimezone: null, policyRefs: [] },
};

describe("Global management context switcher", () => {
  beforeEach(async () => {
    fetchMock.mockReset();
    vi.stubGlobal("fetch", fetchMock);
    await i18n.changeLanguage("en");
    fetchMock.mockImplementation(async (path: string) => {
      if (path === "/api/v1/contexts") {
        return response({
          items: [
            { type: "organization", organizationId: "org-a" },
            { type: "workspace", organizationId: "org-a", workspaceId: "ws-a" },
          ],
        });
      }
      if (path.startsWith("/api/v1/organizations?")) {
        return response({ items: [org], total: 1, offset: 0, limit: 100 });
      }
      if (path.includes("/workspaces?")) {
        return response({ items: [workspace], total: 1, offset: 0, limit: 100 });
      }
      return response({ items: [] });
    });
  });

  it("shows human-readable authorized contexts and navigates management inspection routes only", async () => {
    render(
      <MemoryRouter initialEntries={["/organizations"]}>
        <Routes>
          <Route path="/organizations" element={<GlobalContextSwitcher />} />
          <Route path="/organizations/:organizationId" element={<p>Organization route</p>} />
          <Route path="/organizations/:organizationId/workspaces/:workspaceId" element={<p>Workspace route</p>} />
        </Routes>
      </MemoryRouter>,
    );
    fireEvent.click(screen.getByRole("button", { name: "Management context switcher" }));
    const dialog = await screen.findByRole("dialog", { name: "Management context switcher" });
    expect(within(dialog).getByText(/Management inspection only/i)).toBeInTheDocument();
    const organizationOption = await within(dialog).findByRole("option", { name: /Synthetic Org.*Organization/ });
    expect(organizationOption).toHaveTextContent("Synthetic Org");
    expect(organizationOption).toHaveTextContent("Organization");
    const workspaceOption = await within(dialog).findByRole("option", { name: /Default Workspace/ });
    expect(workspaceOption).toHaveTextContent("Default Workspace");
    expect(workspaceOption).toHaveTextContent("Synthetic Org");
    expect(workspaceOption).not.toHaveTextContent("ws-a");
    fireEvent.change(within(dialog).getByLabelText("Search authorized contexts"), { target: { value: "Default" } });
    expect(within(dialog).queryByRole("option", { name: /Synthetic Org.*Organization/ })).not.toBeInTheDocument();
    expect(within(dialog).getByRole("option", { name: /Default Workspace/ })).toBeInTheDocument();
    fireEvent.click(within(dialog).getByRole("option", { name: /Default Workspace/ }));
    expect(screen.getByText("Workspace route")).toBeInTheDocument();
  });

  it("fails closed with an unavailable message when authorized contexts cannot be loaded", async () => {
    fetchMock.mockRejectedValue(new Error("unavailable"));
    render(
      <MemoryRouter initialEntries={["/organizations"]}>
        <GlobalContextSwitcher />
      </MemoryRouter>,
    );
    fireEvent.click(screen.getByRole("button", { name: "Management context switcher" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Authorized contexts are unavailable.");
  });
});
