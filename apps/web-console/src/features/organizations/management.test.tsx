import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import i18n from "../../app/i18n";
import { SessionProvider } from "../identity/session";
import { managementRequest, organizationCreationReceipt, resource, tenantScope } from "./api";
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
  it("accepts only minimal matching creation receipts and never treats them as read authority", () => {
    const receipt = {
      organization: { organizationId: "org-a", name: "Synthetic Org" },
      defaultWorkspace: { organizationId: "org-a", workspaceId: "ws-a" },
    };
    expect(organizationCreationReceipt(receipt)).toEqual(receipt);
    for (const invalid of [
      { ...receipt, token: "unexpected" },
      { ...receipt, organization: org },
      { ...receipt, defaultWorkspace: { ...receipt.defaultWorkspace, settings: { policyRefs: [] } } },
      { ...receipt, defaultWorkspace: { ...receipt.defaultWorkspace, organizationId: "org-b" } },
    ]) expect(() => organizationCreationReceipt(invalid)).toThrow();
    expect(() => resource(receipt.organization)).toThrow();
  });
  it("uses same-origin/no-store/CSRF without an authority header", async () => {
    fetchMock.mockResolvedValue(response(org));
    await managementRequest("/api/v1/organizations/org-a", new AbortController().signal, "PATCH", { name: "A", version: 1 });
    expect(fetchMock.mock.calls[0][1]).toMatchObject({ credentials: "same-origin", cache: "no-store", headers: { "X-EAAG-CSRF": "1" } });
    expect(fetchMock.mock.calls[0][1].headers).not.toHaveProperty("Authorization");
  });
  it("allows only the exact read-only timezone reference endpoint", async () => {
    fetchMock.mockResolvedValue(response({ items: [] }));
    const signal = new AbortController().signal;

    for (const path of [
      "/api/v1/reference-data/timezones",
      "/api/v1/reference-data/timezones?at=2026-01-15T12%3A00%3A00Z",
    ]) {
      await managementRequest(path, signal);
      expect(fetchMock).toHaveBeenLastCalledWith(path, expect.objectContaining({
        method: "GET",
        credentials: "same-origin",
        cache: "no-store",
        headers: {},
      }));
    }

    expect(fetchMock).toHaveBeenCalledTimes(2);
  });

  it("rejects unapproved reference paths and timezone mutations before fetch", async () => {
    const signal = new AbortController().signal;

    for (const path of [
      "/api/v1/reference-data",
      "/api/v1/reference-data/currencies",
      "/api/v1/reference-data/timezones/",
      "/api/v1/reference-data/timezones/extra",
      "/api/v1/reference-data/timezones-extra",
      "/api/v1/reference-data/timezones/../currencies",
      "//example.test/api/v1/reference-data/timezones",
      "https://example.test/api/v1/reference-data/timezones",
    ]) {
      await expect(managementRequest(path, signal))
        .rejects.toMatchObject({ kind: "invalid" });
    }

    for (const method of ["POST", "PATCH", "PUT", "DELETE"]) {
      await expect(managementRequest("/api/v1/reference-data/timezones", signal, method))
        .rejects.toMatchObject({ kind: "invalid" });
    }

    await expect(managementRequest(
      "/api/v1/reference-data/timezones", signal, "GET", {},
    )).rejects.toMatchObject({ kind: "invalid" });

    expect(fetchMock).not.toHaveBeenCalled();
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
  it("renders only actual supplied rows and collects the explicit operator-approved subject in the creation dialog", async () => {
    fetchMock.mockImplementation(async (path: string) => response(path.endsWith("/me") ? account : path.startsWith("/api/v1/management/actions") ? actions : path.endsWith("/contexts") ? { items: [] } : { items: [org], total: 1 }));
    view();
    expect(await screen.findByText("Synthetic Org")).toBeInTheDocument();
    expect(screen.getByRole("table")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Next page" })).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Next" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Create organization" }));
    const dialog = screen.getByRole("dialog", { name: "Create organization" });
    fireEvent.change(within(dialog).getByLabelText("Organization name"), { target: { value: "New Org" } });
    fireEvent.click(within(dialog).getByRole("button", { name: "Next" }));
    expect(within(dialog).getByLabelText("Operator-approved administrator ID")).toBeRequired();
  });
  it("preserves the explicit initial loading state until the list is ready", async () => {
    let finishList!: (value: unknown) => void;
    fetchMock.mockImplementation((path: string) => {
      if (path.endsWith("/me")) return Promise.resolve(response(account));
      if (path.startsWith("/api/v1/management/actions")) return Promise.resolve(response(actions));
      if (path.startsWith("/api/v1/organizations?")) {
        return new Promise((resolve) => { finishList = resolve; });
      }
      return Promise.resolve(response({}));
    });
    view();
    expect(await screen.findByRole("status")).toHaveTextContent("Loading…");
    expect(screen.getByRole("button", { name: "Search" })).toBeDisabled();
    expect(screen.queryByRole("table")).not.toBeInTheDocument();
    await act(async () => {
      finishList(response({ items: [], total: 0, offset: 0, limit: 25 }));
      await Promise.resolve();
    });
    await waitFor(() => expect(screen.getByRole("button", { name: "Search" })).toBeEnabled());
    expect(screen.queryByRole("status")).not.toBeInTheDocument();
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
