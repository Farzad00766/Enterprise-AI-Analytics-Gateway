import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import i18n from "../../app/i18n";
import { SessionProvider } from "../identity/session";
import { managementRequest, resource, tenantScope } from "./api";
import { OrganizationsPage } from "./OrganizationsPage";

const fetchMock = vi.fn();
const account = { principalId: "synthetic-owner", principalType: "human-user", displayName: "Owner", status: "active", version: 1 };
const org = { organizationId: "org-a", name: "Synthetic Org", status: "active", version: 1, createdAt: "2026-12-16T00:00:00Z", updatedAt: "2026-12-16T00:00:00Z", settings: { businessTimezone: "UTC", locale: "en", retentionPolicyRef: null, localityPolicyRef: null } };
const response = (body: unknown, status = 200) => ({ ok: status < 400, status, headers: new Headers(), json: async () => body });
const actions = { actions: ["organization.create", "organization.update", "organization.suspend", "workspace.create"] };
beforeEach(async () => { fetchMock.mockReset(); vi.stubGlobal("fetch", fetchMock); await i18n.changeLanguage("en"); });
function view(path = "/organizations") {
  return render(<MemoryRouter initialEntries={[path]}><SessionProvider><Routes>
    <Route path="/organizations" element={<OrganizationsPage />} />
    <Route path="/organizations/:organizationId" element={<OrganizationsPage />} />
  </Routes></SessionProvider></MemoryRouter>);
}
describe("FP005 browser components — mocked network, not HTTP runtime evidence", () => {
  it("uses same-origin/no-store/CSRF without an authority header", async () => {
    fetchMock.mockResolvedValue(response(org));
    await managementRequest("/api/v1/organizations/org-a", new AbortController().signal, "PATCH", { name: "A", version: 1 });
    expect(fetchMock.mock.calls[0][1]).toMatchObject({ credentials: "same-origin", cache: "no-store", headers: { "X-EAAG-CSRF": "1" } });
    expect(fetchMock.mock.calls[0][1].headers).not.toHaveProperty("Authorization");
  });
  it("rejects foreign URL before network access", async () => {
    await expect(managementRequest("https://example.test/organizations", new AbortController().signal)).rejects.toMatchObject({ kind: "invalid" });
    expect(fetchMock).not.toHaveBeenCalled();
  });
  it("rejects malformed or secret-bearing resource/context responses", () => {
    expect(() => resource({ ...org, password: "unexpected" })).toThrow();
    expect(() => resource({ ...org, version: 0 })).toThrow();
    expect(() => tenantScope({ type: "platform", organizationId: "org-a" })).toThrow();
    expect(() => tenantScope({ type: "workspace", organizationId: "org-a" })).toThrow();
    expect(() => tenantScope({ type: "organization", organizationId: "org-a", role: "admin" })).toThrow();
  });
  it("distinguishes forbidden, expired, conflict and unavailable", async () => {
    for (const [status, kind] of [[404, "forbidden"], [401, "expired"], [409, "conflict"], [503, "unavailable"]] as const) {
      fetchMock.mockResolvedValueOnce(response({}, status));
      await expect(managementRequest("/api/v1/organizations", new AbortController().signal)).rejects.toMatchObject({ kind });
    }
  });
  it("renders only actual supplied rows with shared grid and explicit operator subject input", async () => {
    fetchMock.mockImplementation(async (path: string) => response(path.endsWith("/me") ? account : path.startsWith("/api/v1/management/actions") ? actions : path.endsWith("/contexts") ? { items: [] } : { items: [org], total: 1 }));
    view();
    expect(await screen.findByText("Synthetic Org")).toBeInTheDocument();
    expect(screen.getByLabelText("Operator-approved administrator ID")).toBeRequired();
    expect(screen.getByRole("table")).toBeInTheDocument();
  });
  it("shows unavailable without operational fallback", async () => {
    fetchMock.mockImplementation(async (path: string) => path.endsWith("/me") ? response(account) : response({}, 503));
    view();
    expect(await screen.findByRole("alert")).toHaveTextContent("Backend unavailable");
    expect(screen.queryByText("Synthetic Org")).not.toBeInTheDocument();
  });
  it("does not display detail for mismatched owning organization", async () => {
    fetchMock.mockImplementation(async (path: string) => response(path.endsWith("/me") ? account : path.startsWith("/api/v1/management/actions") ? actions : path.endsWith("/contexts") ? { items: [] } : { ...org, organizationId: "org-b" }));
    view("/organizations/org-a");
    expect(await screen.findByRole("alert")).toHaveTextContent("Validation failed");
    expect(screen.queryByText("Synthetic Org")).not.toBeInTheDocument();
  });
  it("clears previous route rows during context switch", async () => {
    fetchMock.mockImplementation(async (path: string) => response(path.endsWith("/me") ? account : path.startsWith("/api/v1/management/actions") ? actions : path.endsWith("/contexts") ? { items: [] } : path.includes("?") ? { items: [org], total: 1 } : org));
    view();
    fireEvent.click(await screen.findByText("Synthetic Org"));
    await waitFor(() => expect(screen.getByRole("button", { name: "Save name" })).toBeInTheDocument());
    expect(screen.queryByRole("table")).not.toBeInTheDocument();
  });
});
