import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import i18n from "../../app/i18n";
import { ProtectedRoute, SessionProvider } from "../identity/session";
import { availableActions } from "./api";
import { OrganizationsPage } from "./OrganizationsPage";

const fetchMock = vi.fn();
const account = { principalId: "actor", principalType: "human-user", displayName: "Actor", status: "active", version: 1 };
const reply = (value: unknown, status = 200) => ({ ok: status < 400, status, json: async () => value, headers: new Headers() });
const mount = () => render(
  <MemoryRouter initialEntries={["/organizations"]}>
    <SessionProvider>
      <Routes>
        <Route element={<ProtectedRoute />}>
          <Route path="/organizations" element={<OrganizationsPage />} />
        </Route>
      </Routes>
    </SessionProvider>
  </MemoryRouter>,
);
beforeEach(async () => {
  fetchMock.mockReset(); vi.stubGlobal("fetch", fetchMock); await i18n.changeLanguage("en");
});
describe("ACC-01 console mocked-network contracts — no durable/runtime claim", () => {
  it("rejects unknown, duplicate or authority-bearing action projections", () => {
    expect(availableActions({ actions: [] })).toEqual([]);
    for (const value of [
      { actions: ["organization.create", "organization.create"] },
      { actions: ["users.grant-admin"] }, { actions: [], role: "admin" }, null,
    ]) expect(() => availableActions(value)).toThrow();
  });
  it("hides mutation forms when current server projection allows none", async () => {
    fetchMock.mockImplementation(async (path: string) => reply(path.endsWith("/me") ? account
      : path.includes("/management/actions") ? { actions: [] }
      : path.endsWith("/contexts") ? { items: [] } : { items: [], total: 0 }));
    mount();
    expect(await screen.findByRole("button", { name: "Search" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Create" })).not.toBeInTheDocument();
    expect(screen.queryByLabelText("Operator-approved administrator ID")).not.toBeInTheDocument();
  });
  it("sends search to server, not a local filter over one authorized page", async () => {
    fetchMock.mockImplementation(async (path: string) => reply(path.endsWith("/me") ? account
      : path.includes("/management/actions") ? { actions: [] }
      : path.endsWith("/contexts") ? { items: [] } : { items: [], total: 0 }));
    mount();
    fireEvent.change(await screen.findByLabelText("Search permitted resources"), { target: { value: "A & B" } });
    fireEvent.click(screen.getByRole("button", { name: "Search" }));
    await waitFor(() => expect(fetchMock.mock.calls.some(([path]) =>
      path === "/api/v1/organizations?offset=0&limit=25&search=A%20%26%20B")).toBe(true));
  });
  it("keeps the search box accessible and typed with the native form convention", async () => {
    fetchMock.mockImplementation(async (path: string) => reply(path.endsWith("/me") ? account
      : path.includes("/management/actions") ? { actions: [] }
      : path.endsWith("/contexts") ? { items: [] } : { items: [], total: 0 }));
    mount();
    const search = await screen.findByRole("textbox", { name: "Search permitted resources" });
    expect(search).toHaveValue("");
    fireEvent.change(search, { target: { value: "A & B" } });
    expect(search).toHaveValue("A & B");
  });
  it("clears forms when action availability is unavailable, rather than assuming grants", async () => {
    fetchMock.mockImplementation(async (path: string) => path.includes("/management/actions")
      ? reply({}, 503) : reply(path.endsWith("/me") ? account : { items: [], total: 0 }));
    mount();
    expect(await screen.findByRole("alert")).toHaveTextContent("Backend unavailable");
    expect(screen.queryByRole("button", { name: "Create" })).not.toBeInTheDocument();
  });
});
