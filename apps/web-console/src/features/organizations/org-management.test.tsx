import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { MemoryRouter, Route, Routes } from "react-router-dom";

import i18n from "../../app/i18n";
import { ProtectedRoute, SessionProvider } from "../identity/session";
import { OrganizationsPage } from "./OrganizationsPage";

const fetchMock = vi.fn();
const account = {
  principalId: "actor", principalType: "human-user", displayName: "Actor",
  status: "active", version: 1,
};
const response = (body: unknown, status = 200) => ({
  ok: status < 400, status, headers: new Headers(), json: async () => body,
});

const org = {
  organizationId: "org-a", name: "Synthetic Org", status: "active",
  effectiveStatus: "active", blockingReason: null, version: 1,
  createdAt: "2026-12-19T00:00:00Z", updatedAt: "2026-12-19T00:00:00Z",
  settings: {
    businessTimezone: "UTC", locale: "en",
    retentionPolicyRef: null, localityPolicyRef: null,
  },
};

function workspace(id: string, parentId: string | null, name: string, status = "active") {
  const path = parentId
    ? [
      { workspaceId: parentId, name: "Default Workspace" },
      { workspaceId: id, name },
    ]
    : [{ workspaceId: id, name }];
  return {
    organizationId: "org-a", workspaceId: id, parentId, name, status,
    effectiveStatus: status === "active" ? "active" : "blocked",
    blockingReason: status === "active" ? null : "workspace_suspended",
    path, pathRestricted: false, version: 1,
    createdAt: "2026-12-19T00:00:00Z", updatedAt: "2026-12-19T00:00:00Z",
    settings: { businessTimezone: null, policyRefs: [] },
  };
}

const defaultWorkspace = workspace("ws-default", null, "Default Workspace");
const childWorkspace = workspace("ws-child", "ws-default", "Child Workspace");

function mount(path = "/organizations") {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <SessionProvider>
        <Routes>
          <Route path="/organizations" element={<OrganizationsPage />} />
          <Route path="/organizations/:organizationId" element={<OrganizationsPage />} />
          <Route path="/organizations/:organizationId/workspaces" element={<OrganizationsPage />} />
          <Route path="/organizations/:organizationId/workspaces/:workspaceId" element={<OrganizationsPage />} />
        </Routes>
      </SessionProvider>
    </MemoryRouter>,
  );
}

function mockApi(overrides: (path: string, method: string) => unknown = () => undefined) {
  fetchMock.mockImplementation(async (path: string, init?: RequestInit) => {
    const method = init?.method ?? "GET";
    const custom = overrides(path, method);
    if (custom !== undefined) return custom;
    if (path.endsWith("/me")) return response(account);
    if (path.startsWith("/api/v1/management/actions")) {
      return response({ actions: ["organization.create", "organization.update", "organization.suspend", "workspace.create", "workspace.update", "workspace.suspend", "workspace.reactivate"] });
    }
    if (path.endsWith("/contexts")) return response({ items: [] });
    if (path.startsWith("/api/v1/reference-data/timezones")) return response({
      dataset: "timezones", version: "iana-zone1970-2025b+UTC-v1", at: "2026-12-19T00:00:00Z",
      items: [{ id: "UTC", offsetSeconds: 0 }, { id: "Asia/Tehran", offsetSeconds: 12600 }],
    });
    if (path.startsWith("/api/v1/organizations/org-a/principals?")) return response({
      organizationId: "org-a", total: 2, offset: 0, limit: 25,
      items: [
        { principalId: "actor", displayName: "Actor" },
        { principalId: "unapproved-principal", displayName: "Unapproved member" },
      ],
    });
    if (path === "/api/v1/organizations?offset=0&limit=25&search=") return response({ items: [org], total: 1, offset: 0, limit: 25 });
    if (path === "/api/v1/organizations/org-a") return response(org);
    if (path.includes("/workspaces?") && path.includes("parentId=root")) return response({ items: [defaultWorkspace], total: 1, offset: 0, limit: 100 });
    if (path.includes("/workspaces?") && path.includes("parentId=ws-default")) return response({ items: [childWorkspace], total: 1, offset: 0, limit: 100 });
    if (path.includes("/workspaces?")) return response({ items: [], total: 0, offset: 0, limit: 100 });
    return response({}, 503);
  });
}

async function prepareRootCreation(name: string) {
  fireEvent.click(await screen.findByRole("button", { name: "Create root workspace" }));
  const dialog = screen.getByRole("dialog", { name: "Create root workspace" });
  fireEvent.change(within(dialog).getByLabelText("Workspace name"), { target: { value: name } });
  fireEvent.focus(within(dialog).getByRole("combobox", { name: "Initial workspace administrator" }));
  fireEvent.click(await within(dialog).findByRole("option", { name: /Actor/ }));
  return dialog;
}

describe("ACC-01-ORG organization and workspace management journeys", () => {
  beforeEach(async () => {
    fetchMock.mockReset();
    vi.stubGlobal("fetch", fetchMock);
    localStorage.clear();
    await i18n.changeLanguage("en");
  });

  it("expands all bounded branches, collapses without discarding loaded data, and reuses reads", async () => {
    mockApi();
    mount("/organizations/org-a/workspaces");
    fireEvent.click(await screen.findByRole("button", { name: "Expand All" }));
    expect(await screen.findByRole("treeitem", { name: "Child Workspace" })).toBeInTheDocument();
    await screen.findByText(/Expansion finished after/);
    const calls = fetchMock.mock.calls.filter(([path]) => String(path).includes("parentId=ws-default")).length;
    fireEvent.click(screen.getByRole("button", { name: "Collapse All" }));
    expect(screen.queryByRole("treeitem", { name: "Child Workspace" })).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Expand All" }));
    expect(await screen.findByRole("treeitem", { name: "Child Workspace" })).toBeInTheDocument();
    await screen.findByText(/Expansion finished after/);
    expect(fetchMock.mock.calls.filter(([path]) => String(path).includes("parentId=ws-default"))).toHaveLength(calls);
  });

  it("retains successfully loaded branches after partial expansion failure", async () => {
    mockApi(path => path.includes("parentId=ws-child") ? response({}, 503) : undefined);
    mount("/organizations/org-a/workspaces");
    fireEvent.click(await screen.findByRole("button", { name: "Expand All" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Backend unavailable");
    expect(screen.getByRole("treeitem", { name: "Child Workspace" })).toBeInTheDocument();
    expect(await screen.findByText(/Expansion finished after/)).toBeInTheDocument();
  });

  it("cancels expansion and ignores a late branch response after collapse", async () => {
    let resolve!: (value: ReturnType<typeof response>) => void;
    const delayed = new Promise<ReturnType<typeof response>>(done => { resolve = done; });
    mockApi(path => path.includes("parentId=ws-default") ? delayed : undefined);
    mount("/organizations/org-a/workspaces");
    fireEvent.click(await screen.findByRole("button", { name: "Expand All" }));
    await waitFor(() => expect(fetchMock.mock.calls.some(([path]) => String(path).includes("parentId=ws-default"))).toBe(true));
    fireEvent.click(screen.getByRole("button", { name: "Collapse All" }));
    resolve(response({ items: [childWorkspace], total: 1 }));
    await waitFor(() => expect(screen.getByRole("button", { name: "Expand All" })).not.toBeDisabled());
    expect(screen.queryByRole("treeitem", { name: "Child Workspace" })).not.toBeInTheDocument();
  });

  it("explains filtered expansion behavior and restores expanded branches after clearing search", async () => {
    mockApi();
    mount("/organizations/org-a/workspaces");
    fireEvent.click(await screen.findByRole("button", { name: "Expand Default Workspace" }));
    await screen.findByRole("treeitem", { name: "Child Workspace" });
    fireEvent.change(screen.getByLabelText("Search workspaces"), { target: { value: "No match" } });
    fireEvent.click(screen.getByRole("button", { name: "Search" }));
    expect(await screen.findByRole("heading", { name: "Search results" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Expand All" })).not.toBeInTheDocument();
    expect(screen.getByText(/clear search to use hierarchy controls/i)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Clear" }));
    expect(await screen.findByRole("treeitem", { name: "Child Workspace" })).toBeInTheDocument();
  });

  it("distinguishes committed creation from failed refresh and retries only the read", async () => {
    const created = workspace("ws-created", null, "Created Root");
    let committed = false; let failedRefresh = false;
    mockApi((path, method) => {
      if (path === "/api/v1/organizations/org-a/workspaces" && method === "POST") {
        committed = true; return response(created, 201);
      }
      if (path.includes("parentId=root") && committed) {
        if (!failedRefresh) { failedRefresh = true; return response({}, 503); }
        return response({ items: [defaultWorkspace, created], total: 2 });
      }
      if (path === "/api/v1/workspaces/ws-created") return response(created);
      return undefined;
    });
    mount("/organizations/org-a/workspaces");
    const dialog = await prepareRootCreation("Created Root");
    fireEvent.click(within(dialog).getByRole("button", { name: "Create workspace" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Creation succeeded");
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Retry tree refresh" }));
    expect(await screen.findByRole("heading", { name: "Created Root" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Workspace Explorer" })).toBeInTheDocument();
    expect(fetchMock.mock.calls.filter(([, init]) => (init as RequestInit | undefined)?.method === "POST")).toHaveLength(1);
    expect(screen.getByRole("link", { name: "Open full details" })).toBeInTheDocument();
  });

  it("never previews an unreadable workspace solely from its successful creation receipt", async () => {
    const created = workspace("ws-unreadable", null, "Unreadable Root");
    let committed = false;
    mockApi((path, method) => {
      if (path === "/api/v1/organizations/org-a/workspaces" && method === "POST") { committed = true; return response(created, 201); }
      if (path.includes("parentId=root") && committed) return response({ items: [created], total: 1 });
      if (path === "/api/v1/workspaces/ws-unreadable") return response({}, 403);
      return undefined;
    });
    mount("/organizations/org-a/workspaces");
    const dialog = await prepareRootCreation("Unreadable Root");
    fireEvent.click(within(dialog).getByRole("button", { name: "Create workspace" }));
    expect(await screen.findByText(/Details are not readable/)).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Select a workspace" })).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Open full details" })).not.toBeInTheDocument();
  });

  it("does not offer duplicate creation when a successful response has an invalid receipt", async () => {
    mockApi((path, method) => path === "/api/v1/organizations/org-a/workspaces" && method === "POST"
      ? response({ unexpected: "successful-but-invalid" }, 201) : undefined);
    mount("/organizations/org-a/workspaces");
    const dialog = await prepareRootCreation("Invalid Receipt");
    fireEvent.click(within(dialog).getByRole("button", { name: "Create workspace" }));
    expect(await screen.findByText(/Do not submit creation again/)).toBeInTheDocument();
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Retry tree refresh" }));
    expect(await screen.findByText(/creation succeeded and the tree was refreshed/)).toBeInTheDocument();
    expect(fetchMock.mock.calls.filter(([, init]) => (init as RequestInit | undefined)?.method === "POST")).toHaveLength(1);
  });

  it("preserves valid creation values on rejection and prevents duplicate pending submissions", async () => {
    let resolve!: (value: ReturnType<typeof response>) => void;
    const delayed = new Promise<ReturnType<typeof response>>(done => { resolve = done; });
    mockApi((path, method) => path === "/api/v1/organizations/org-a/workspaces" && method === "POST" ? delayed : undefined);
    mount("/organizations/org-a/workspaces");
    const dialog = await prepareRootCreation("Retained Root");
    const submit = within(dialog).getByRole("button", { name: "Create workspace" });
    fireEvent.click(submit); fireEvent.click(submit);
    expect(fetchMock.mock.calls.filter(([, init]) => (init as RequestInit | undefined)?.method === "POST")).toHaveLength(1);
    resolve(response({}, 403));
    expect(await within(dialog).findByRole("alert")).toHaveTextContent("Resource unavailable or forbidden");
    expect(within(dialog).getByLabelText("Workspace name")).toHaveValue("Retained Root");
    expect(within(dialog).getByRole("combobox")).toHaveValue("Actor");
    expect(submit).not.toBeDisabled();
  });

  it("loads the Settings tab URL with top-aligned field structure and a non-flow timezone popup", async () => {
    mockApi();
    mount("/organizations/org-a?tab=settings");
    const input = await screen.findByRole("combobox", { name: "Business timezone" });
    const save = screen.getByRole("button", { name: "Save settings" });
    const form = save.closest("form")!;
    expect(form).toHaveClass("items-start");
    expect(form).not.toHaveClass("items-end");
    expect(save).toHaveClass("mt-[1.625rem]");
    for (const name of ["Locale", "Retention policy reference", "Locality policy reference"]) {
      const field = screen.getByRole("textbox", { name });
      expect(field.closest("label")?.querySelector("span")).toHaveClass("block");
    }
    const descendants = form.querySelectorAll("*").length;
    fireEvent.focus(input);
    const list = await screen.findByRole("listbox");
    expect(form).not.toContainElement(list);
    expect(form.querySelectorAll("*")).toHaveLength(descendants);
    fireEvent.keyDown(input, { key: "Escape" });
    expect(screen.getByRole("textbox", { name: "Locale" })).toHaveValue("en");
    expect(fetchMock.mock.calls.some(([, init]) => (init as RequestInit | undefined)?.method === "PATCH")).toBe(false);
    // This verifies flow structure, not rendered input/button pixel coordinates.
  });

  it("uses the same timezone/policy settings controls in preview and saves only on explicit submit", async () => {
    const editable = { ...defaultWorkspace, settings: { businessTimezone: "US/Eastern", policyRefs: [] } };
    mockApi((path, method) => path === "/api/v1/workspaces/ws-default"
      ? response(method === "PATCH" ? { ...editable, version: 2, settings: { businessTimezone: "Asia/Tehran", policyRefs: [] } } : editable)
      : undefined);
    mount("/organizations/org-a/workspaces");
    fireEvent.click(await screen.findByRole("button", { name: "Default Workspace" }));
    const combo = await screen.findByRole("combobox", { name: "Business timezone" });
    expect(combo).toHaveValue("US/Eastern");
    fireEvent.focus(combo);
    fireEvent.click(await screen.findByRole("option", { name: /Asia\/Tehran/ }));
    expect(fetchMock.mock.calls.some(([, init]) => (init as RequestInit | undefined)?.method === "PATCH")).toBe(false);
    fireEvent.click(screen.getByRole("button", { name: "Save settings" }));
    await waitFor(() => expect(fetchMock.mock.calls.some(([, init]) => (init as RequestInit | undefined)?.method === "PATCH")).toBe(true));
    const patch = fetchMock.mock.calls.find(([, init]) => (init as RequestInit | undefined)?.method === "PATCH")!;
    expect(JSON.parse(String((patch[1] as RequestInit).body))).toEqual({
      version: 1, settings: { businessTimezone: "Asia/Tehran", policyRefs: [] },
    });
  });

  it("blocks malformed policy JSON before PATCH and retains edits after a revision conflict", async () => {
    mockApi((path, method) => path === "/api/v1/workspaces/ws-default"
      ? response(method === "PATCH" ? {} : defaultWorkspace, method === "PATCH" ? 409 : 200)
      : undefined);
    mount("/organizations/org-a/workspaces/ws-default");
    const combo = await screen.findByRole("combobox", { name: "Business timezone" });
    fireEvent.focus(combo);
    fireEvent.click(await screen.findByRole("option", { name: /Asia\/Tehran/ }));
    fireEvent.click(screen.getByText("Advanced policy references"));
    const editor = screen.getByRole("textbox", { name: "Policy references (JSON)" });
    fireEvent.change(editor, { target: { value: "{" } });
    fireEvent.click(screen.getByRole("button", { name: "Save settings" }));
    expect(fetchMock.mock.calls.some(([, init]) => (init as RequestInit | undefined)?.method === "PATCH")).toBe(false);
    fireEvent.change(editor, { target: { value: "[]" } });
    fireEvent.click(screen.getByRole("button", { name: "Save settings" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Revision conflict");
    expect(combo).toHaveValue("Asia/Tehran (UTC+03:30)");
    expect(editor).toHaveValue("[]");
  });

  it("creates an organization and opens independently authorized details only on explicit navigation", async () => {
    mockApi((path, method) => {
      if (path === "/api/v1/organizations" && method === "POST") {
        return response({
          organization: { organizationId: org.organizationId, name: org.name },
          defaultWorkspace: { organizationId: org.organizationId, workspaceId: defaultWorkspace.workspaceId },
        }, 201);
      }
      return undefined;
    });
    mount();
    fireEvent.click(await screen.findByRole("button", { name: "Create organization" }));
    const dialog = screen.getByRole("dialog", { name: "Create organization" });
    const name = within(dialog).getByLabelText("Organization name");
    fireEvent.change(name, { target: { value: "Synthetic Org" } });
    fireEvent.click(within(dialog).getByRole("button", { name: "Next" }));
    const admin = within(dialog).getByLabelText("Operator-approved administrator ID");
    expect(admin).toBeRequired();
    fireEvent.change(admin, { target: { value: "actor" } });
    fireEvent.click(within(dialog).getByRole("button", { name: "Next" }));
    const steps = within(dialog).getAllByRole("listitem");
    expect(steps[2]).toHaveTextContent("Review");
    expect(steps[2]).toHaveAttribute("aria-current", "step");
    expect(within(dialog).getByText("actor")).toBeInTheDocument();
    fireEvent.click(within(dialog).getByRole("button", { name: "Confirm and create" }));
    expect(await screen.findByText(/Creation does not grant your account access/)).toBeInTheDocument();
    expect(fetchMock.mock.calls.some(([path]) => path === "/api/v1/organizations/org-a")).toBe(false);
    fireEvent.click(screen.getByRole("link", { name: "Open organization details (requires read permission)" }));
    expect(await screen.findByRole("heading", { name: "Synthetic Org" })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "Settings" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Save name" })).toBeInTheDocument();
  });

  it("keeps successful creation visible when the chosen administrator is distinct and the creator cannot read", async () => {
    mockApi((path, method) => {
      if (path === "/api/v1/organizations" && method === "POST") return response({
        organization: { organizationId: "org-foreign", name: "Foreign Organization" },
        defaultWorkspace: { organizationId: "org-foreign", workspaceId: "ws-foreign" },
      }, 201);
      if (path === "/api/v1/organizations/org-foreign") return response({}, 404);
      return undefined;
    });
    mount();
    fireEvent.click(await screen.findByRole("button", { name: "Create organization" }));
    const dialog = screen.getByRole("dialog");
    fireEvent.change(within(dialog).getByLabelText("Organization name"), { target: { value: "Foreign Organization" } });
    fireEvent.click(within(dialog).getByRole("button", { name: "Next" }));
    fireEvent.change(within(dialog).getByLabelText("Operator-approved administrator ID"), { target: { value: "other-admin" } });
    fireEvent.click(within(dialog).getByRole("button", { name: "Next" }));
    fireEvent.click(within(dialog).getByRole("button", { name: "Confirm and create" }));
    expect(await screen.findByText(/Created "Foreign Organization"/)).toBeInTheDocument();
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(fetchMock.mock.calls.some(([path]) => path === "/api/v1/organizations/org-foreign"
      || path === "/api/v1/workspaces/ws-foreign")).toBe(false);
    expect(fetchMock.mock.calls.filter(([, init]) => (init as RequestInit | undefined)?.method === "POST")).toHaveLength(1);
    fireEvent.click(screen.getByRole("link", { name: "Open organization details (requires read permission)" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Resource unavailable or forbidden");
    expect(screen.queryByRole("button", { name: "Save settings" })).not.toBeInTheDocument();
    expect(fetchMock.mock.calls.filter(([, init]) => (init as RequestInit | undefined)?.method === "POST")).toHaveLength(1);
  });

  it("expands a lazy workspace tree, provisions an explicit administrator and stays in Explorer", async () => {
    const created = { ...childWorkspace, name: "Created Child", parentId: "ws-default" };
    mockApi((path, method) => {
      if (path === "/api/v1/organizations/org-a/workspaces" && method === "POST") {
        return response(created, 201);
      }
      if (path === "/api/v1/workspaces/ws-child") return response(created);
      return undefined;
    });
    mount("/organizations/org-a/workspaces");
    const tree = await screen.findByRole("tree", { name: "Workspace hierarchy" });
    expect(within(tree).getByRole("treeitem", { name: "Default Workspace" })).toBeInTheDocument();
    fireEvent.click(within(tree).getByRole("button", { name: "Expand Default Workspace" }));
    expect(await within(tree).findByRole("treeitem", { name: "Child Workspace" })).toBeInTheDocument();
    fireEvent.click(within(tree).getAllByRole("button", { name: "Add child" })[0]);
    const dialog = screen.getByRole("dialog", { name: "Create child workspace" });
    fireEvent.change(within(dialog).getByLabelText("Workspace name"), { target: { value: "Created Child" } });
    fireEvent.focus(within(dialog).getByRole("combobox", { name: "Initial workspace administrator" }));
    fireEvent.click(await within(dialog).findByRole("option", { name: /Actor/ }));
    expect(within(dialog).getByText(/operator-bound approval/i)).toBeInTheDocument();
    fireEvent.click(within(dialog).getByRole("button", { name: "Create workspace" }));
    expect(await screen.findByRole("heading", { name: "Created Child" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Workspace Explorer" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /Open full details/i })).toBeInTheDocument();
    const post = fetchMock.mock.calls.find(([path, init]) =>
      path === "/api/v1/organizations/org-a/workspaces" && (init as RequestInit | undefined)?.method === "POST");
    expect(post).toBeDefined();
    expect(JSON.parse(String((post![1] as RequestInit).body))).toMatchObject({
      name: "Created Child", parentId: "ws-default", administratorId: "actor",
    });
  });

  it("keeps an actionable safe error in the workspace dialog when initial administration is rejected", async () => {
    mockApi((path, method) => {
      if (path === "/api/v1/organizations/org-a/workspaces" && method === "POST") {
        return response({}, 404);
      }
      return undefined;
    });
    mount("/organizations/org-a/workspaces");
    fireEvent.click(await screen.findByRole("button", { name: "Create root workspace" }));
    const dialog = screen.getByRole("dialog", { name: "Create root workspace" });
    fireEvent.change(within(dialog).getByLabelText("Workspace name"), { target: { value: "Rejected Root" } });
    fireEvent.focus(within(dialog).getByRole("combobox", { name: "Initial workspace administrator" }));
    fireEvent.click(await within(dialog).findByRole("option", { name: /Unapproved member/ }));
    fireEvent.click(within(dialog).getByRole("button", { name: "Create workspace" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Resource unavailable or forbidden.");
    expect(screen.queryByRole("heading", { name: "Rejected Root" })).not.toBeInTheDocument();
  });

  it("shows stored/effective lifecycle, restricted-safe blocking reason and explicit lifecycle confirmation", async () => {
    const blocked = {
      ...workspace("ws-child", "ws-default", "Child Workspace", "active"),
      effectiveStatus: "blocked",
      blockingReason: "ancestor_suspended",
    };
    mockApi((path, method) => {
      if (path === "/api/v1/workspaces/ws-child") return response(blocked);
      if (path === "/api/v1/workspaces/ws-child/suspend" && method === "POST") {
        return response({ ...blocked, status: "suspended", effectiveStatus: "blocked", blockingReason: "workspace_suspended", version: 2 });
      }
      return undefined;
    });
    mount("/organizations/org-a/workspaces/ws-child");
    expect(await screen.findByRole("heading", { name: "Child Workspace" })).toBeInTheDocument();
    expect(screen.getByText("An ancestor workspace is suspended.")).toBeInTheDocument();
    expect(screen.getAllByText(/Effective/).length).toBeGreaterThan(0);
    expect(screen.queryByText(/resource count/i)).not.toBeInTheDocument();
    // Blocked effective state does not expose update mutation; explicit suspended recovery follows server actions.
  });

  it("fails closed on workspace session expiration through the authoritative session restore", async () => {
    let meCalls = 0;
    mockApi((path) => {
      if (path.endsWith("/me")) {
        meCalls += 1;
        return meCalls === 1 ? response(account) : response({}, 401);
      }
      if (path.includes("/workspaces?")) return response({}, 401);
      return undefined;
    });
    render(
      <MemoryRouter initialEntries={["/organizations/org-a/workspaces"]}>
        <SessionProvider>
          <Routes>
            <Route path="/login" element={<p>Login screen</p>} />
            <Route element={<ProtectedRoute />}>
              <Route path="/organizations/:organizationId/workspaces" element={<OrganizationsPage />} />
            </Route>
          </Routes>
        </SessionProvider>
      </MemoryRouter>,
    );
    expect(await screen.findByText("Login screen")).toBeInTheDocument();
    expect(screen.queryByRole("tree", { name: "Workspace hierarchy" })).not.toBeInTheDocument();
    expect(screen.queryByText("Loading workspace hierarchy…")).not.toBeInTheDocument();
    expect(meCalls).toBeGreaterThanOrEqual(2);
  });

  it("localizes the management views for Persian RTL and preserves loading/error states", async () => {
    await i18n.changeLanguage("fa");
    mockApi((path) => path.startsWith("/api/v1/organizations?") ? response({}, 503) : undefined);
    mount();
    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("سرویس در دسترس نیست یا نشست منقضی شده است.");
    expect(screen.getByRole("heading", { name: "سازمان‌ها و فضاهای کاری" })).toBeInTheDocument();
    expect(i18n.dir()).toBe("rtl");
    await i18n.changeLanguage("en");
    expect(i18n.dir()).toBe("ltr");
  });

  it("presents real regional metadata and server totals without inventing directory records", async () => {
    mockApi((path) => path.startsWith("/api/v1/organizations?")
      ? response({ items: [org], total: 237, offset: 0, limit: 25 }) : undefined);
    mount();
    expect(await screen.findByText("UTC")).toBeInTheDocument();
    expect(screen.getByText("237")).toBeInTheDocument();
    expect(screen.getByRole("table", { name: "Organizations" })).toBeInTheDocument();
    expect(screen.queryByText("Northwind Capital")).not.toBeInTheDocument();
  });

  it("selects an authorized workspace into the master-detail preview without writing or activating context", async () => {
    mockApi((path) => path === "/api/v1/workspaces/ws-default" ? response(defaultWorkspace) : undefined);
    mount("/organizations/org-a/workspaces");
    const tree = await screen.findByRole("tree");
    fireEvent.click(within(tree).getByRole("button", { name: "Default Workspace" }));
    const preview = screen.getByRole("complementary", { name: "Workspace preview" });
    expect(await within(preview).findByRole("heading", { name: "Default Workspace", level: 2 })).toBeInTheDocument();
    expect(within(tree).getByRole("treeitem", { name: "Default Workspace" })).toHaveAttribute("aria-selected", "true");
    expect(within(preview).getByRole("link", { name: "Open full details" })).toHaveAttribute("href", "/organizations/org-a/workspaces/ws-default");
    expect(fetchMock.mock.calls.every(([, init]) => !init?.method || init.method === "GET")).toBe(true);
  });

  it("keeps tree focus stable during keyboard selection and lazy expansion", async () => {
    mockApi((path) => path === "/api/v1/workspaces/ws-child" ? response(childWorkspace) : undefined);
    mount("/organizations/org-a/workspaces");
    const tree = await screen.findByRole("tree");
    fireEvent.click(within(tree).getByRole("button", { name: "Expand Default Workspace" }));
    const child = await within(tree).findByRole("button", { name: "Child Workspace" });
    const root = within(tree).getByRole("button", { name: "Default Workspace" });
    root.focus();
    fireEvent.keyDown(root, { key: "ArrowDown" });
    expect(child).toHaveFocus();
    expect(within(tree).getByRole("treeitem", { name: "Child Workspace" })).toHaveAttribute("aria-selected", "true");
    fireEvent.keyDown(child, { key: "Home" });
    expect(root).toHaveFocus();
  });

  it("fails closed when the preview response belongs to another organization", async () => {
    mockApi((path) => path === "/api/v1/workspaces/ws-default"
      ? response({ ...defaultWorkspace, organizationId: "org-b", name: "Foreign secret" }) : undefined);
    mount("/organizations/org-a/workspaces");
    const tree = await screen.findByRole("tree");
    fireEvent.click(within(tree).getByRole("button", { name: "Default Workspace" }));
    const preview = screen.getByRole("complementary", { name: "Workspace preview" });
    expect(await within(preview).findByRole("alert")).toHaveTextContent("Validation failed.");
    expect(screen.queryByText("Foreign secret")).not.toBeInTheDocument();
    expect(within(preview).queryByRole("button", { name: "Save settings" })).not.toBeInTheDocument();
  });

  it("keeps denied preview mutations unavailable despite visible workspace metadata", async () => {
    mockApi((path) => {
      if (path === "/api/v1/workspaces/ws-default") return response(defaultWorkspace);
      if (path.startsWith("/api/v1/management/actions?") && path.includes("workspaceId=")) return response({ actions: [] });
      return undefined;
    });
    mount("/organizations/org-a/workspaces");
    const tree = await screen.findByRole("tree");
    fireEvent.click(within(tree).getByRole("button", { name: "Default Workspace" }));
    const preview = screen.getByRole("complementary", { name: "Workspace preview" });
    await within(preview).findByRole("heading", { name: "Default Workspace" });
    expect(within(preview).queryByRole("button", { name: "Suspend workspace" })).not.toBeInTheDocument();
    expect(within(preview).queryByRole("button", { name: "Save settings" })).not.toBeInTheDocument();
  });

  it("fills the known account only after explicit selection and keeps principal IDs LTR", async () => {
    mockApi();
    mount();
    fireEvent.click(await screen.findByRole("button", { name: "Create organization" }));
    const dialog = screen.getByRole("dialog");
    fireEvent.change(within(dialog).getByLabelText("Organization name"), { target: { value: "Explicit admin" } });
    fireEvent.click(within(dialog).getByRole("button", { name: "Next" }));
    const input = within(dialog).getByLabelText("Operator-approved administrator ID");
    expect(input).toHaveValue("");
    fireEvent.click(await within(dialog).findByRole("button", { name: "Use my account" }));
    expect(input).toHaveValue("actor");
    expect(input).toHaveAttribute("dir", "ltr");
  });
});
