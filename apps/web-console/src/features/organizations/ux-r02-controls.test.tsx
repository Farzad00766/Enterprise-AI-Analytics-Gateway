import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { SearchableSelect } from "@eaag/shared-ui";
import i18n from "../../app/i18n";
import { PrincipalSelect } from "./PrincipalSelect";
import { TimezoneSelect } from "../reference-data/TimezoneSelect";
import { timezoneCatalogue } from "../reference-data/timezones";
import { managementRequest, ManagementFailure } from "./api";
import { MemoryRouter } from "react-router-dom";
import { WorkspaceExplorerView } from "./WorkspaceExplorer";
import { Dialog } from "./Dialog";

vi.mock("./api", async original => ({
  ...await original<typeof import("./api")>(), managementRequest: vi.fn(),
}));
vi.mock("../reference-data/timezones", async original => ({
  ...await original<typeof import("../reference-data/timezones")>(), timezoneCatalogue: vi.fn(),
}));
const restore = vi.fn();
vi.mock("../identity/session", () => ({
  useSession: () => ({ account: { principalId: "actor" }, restore }),
}));
const request = vi.mocked(managementRequest);
const catalogue = vi.mocked(timezoneCatalogue);
const page = (organizationId = "org-a") => ({
  organizationId, total: 2, offset: 0, limit: 25, items: [
    { principalId: "actor", displayName: "Human Actor" },
    { principalId: "member-b", displayName: "Another Human" },
  ],
});
const dataset = {
  at: "2026-07-15T00:00:00Z", version: "iana-zone1970-2025b+UTC-v1",
  items: [{ id: "UTC", offsetSeconds: 0 }, { id: "Asia/Tehran", offsetSeconds: 12600 }],
};
function deferred<T>() {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>(done => { resolve = done; });
  return { promise, resolve };
}
beforeEach(async () => {
  request.mockReset(); catalogue.mockReset(); restore.mockReset();
  await i18n.changeLanguage("en");
  catalogue.mockResolvedValue(dataset);
  request.mockResolvedValue(page());
});

describe("R02 searchable controls", () => {
  it("keeps the form subtree stable while options are portaled and the trigger is input-integrated", async () => {
    const change = vi.fn();
    render(<form aria-label="Settings">
      <SearchableSelect label="Business timezone" value="UTC" options={[
        { value: "UTC", label: "UTC" }, { value: "Asia/Tehran", label: "Tehran" },
      ]} onValueChange={change} placeholder="Search" emptyText="No match" loadingText="Loading" />
      <label>Locale<input aria-label="Locale" defaultValue="en" /></label>
      <button type="submit">Save settings</button>
    </form>);
    const form = screen.getByRole("form", { name: "Settings" });
    const before = form.querySelectorAll("*").length;
    const save = screen.getByRole("button", { name: "Save settings" });
    const input = screen.getByRole("combobox");
    const trigger = screen.getByRole("button", { name: "Business timezone" });
    expect(trigger).toHaveClass("absolute");
    expect(trigger.parentElement).toBe(input.parentElement);
    fireEvent.focus(input);
    const list = await screen.findByRole("listbox");
    expect(form).not.toContainElement(list);
    expect(list).toHaveClass("eaag-searchable-options");
    expect(list.closest("[data-radix-popper-content-wrapper]")).not.toBeNull();
    expect(form.querySelectorAll("*")).toHaveLength(before);
    expect(screen.getByRole("button", { name: "Save settings" })).toBe(save);
    fireEvent.keyDown(input, { key: "Escape" });
    await waitFor(() => expect(screen.queryByRole("listbox")).not.toBeInTheDocument());
    expect(form.querySelectorAll("*")).toHaveLength(before);
    expect(change).not.toHaveBeenCalled();
    // DOM flow/identity assertions only: jsdom cannot prove pixel stability.
  });

  it("keeps search focus and the popup within an RTL modal, dismissing the list before the dialog", async () => {
    const close = vi.fn(); const change = vi.fn();
    render(<div dir="rtl" data-theme="dark"><Dialog open title="Select principal" onClose={close}>
      <SearchableSelect label="Member" value="" options={[
        { value: "human-a", label: "کاربر" }, { value: "human-b", label: "Another" },
      ]} onValueChange={change} placeholder="Search" emptyText="No match" loadingText="Loading" />
    </Dialog></div>);
    const input = screen.getByRole("combobox");
    fireEvent.focus(input);
    const list = await screen.findByRole("listbox");
    expect(screen.getByRole("dialog")).toContainElement(list);
    expect(list).toHaveAttribute("dir", "rtl");
    expect(list).toHaveAttribute("data-theme", "dark");
    fireEvent.change(input, { target: { value: "کاربر" } });
    fireEvent.keyDown(input, { key: "ArrowDown" });
    fireEvent.keyDown(input, { key: "Enter" });
    expect(change).toHaveBeenCalledWith("human-a");
    expect(input).toHaveFocus();
    fireEvent.keyDown(input, { key: "ArrowDown" });
    await screen.findByRole("listbox");
    fireEvent.keyDown(input, { key: "Escape" });
    expect(close).not.toHaveBeenCalled();
    fireEvent.keyDown(input, { key: "Escape" });
    expect(close).toHaveBeenCalledOnce();
  });

  it("dismisses on outside pointer without changing the selected value", async () => {
    const change = vi.fn();
    render(<><SearchableSelect label="Zone" value="UTC" options={[{ value: "UTC", label: "UTC" }]}
      onValueChange={change} placeholder="Search" emptyText="No match" loadingText="Loading" />
      <button>Outside popup</button></>);
    fireEvent.focus(screen.getByRole("combobox"));
    await screen.findByRole("listbox");
    // Radix installs the outside-pointer listener after mount.
    await new Promise(resolve => setTimeout(resolve, 0));
    fireEvent.pointerDown(screen.getByRole("button", { name: "Outside popup" }), { pointerType: "mouse" });
    await waitFor(() => expect(screen.queryByRole("listbox")).not.toBeInTheDocument());
    expect(change).not.toHaveBeenCalled();
  });

  it("supports arrows, Home/End, Enter, Escape and external blur without implicit selection", () => {
    const change = vi.fn();
    render(<><SearchableSelect label="Timezone" value="" options={[
      { value: "UTC", label: "UTC" }, { value: "Asia/Tehran", label: "Tehran" },
    ]} onValueChange={change} placeholder="Search" emptyText="No match" loadingText="Loading" /><button>Outside</button></>);
    const input = screen.getByRole("combobox", { name: "Timezone" });
    fireEvent.focus(input);
    expect(change).not.toHaveBeenCalled();
    fireEvent.keyDown(input, { key: "End" });
    expect(document.getElementById(input.getAttribute("aria-activedescendant")!)).toHaveTextContent("Tehran");
    fireEvent.keyDown(input, { key: "Home" });
    fireEvent.keyDown(input, { key: "ArrowDown" });
    fireEvent.keyDown(input, { key: "ArrowUp" });
    fireEvent.keyDown(input, { key: "Enter" });
    expect(change).toHaveBeenCalledWith("UTC");
    fireEvent.keyDown(input, { key: "ArrowDown" });
    fireEvent.keyDown(input, { key: "Escape" });
    expect(input).toHaveAttribute("aria-expanded", "false");
    fireEvent.focus(input);
    fireEvent.blur(input, { relatedTarget: screen.getByRole("button", { name: "Outside" }) });
    expect(screen.queryByRole("listbox")).not.toBeInTheDocument();
  });

  it("searches label/identifier, handles no matches and prevents selection while loading or disabled", () => {
    const change = vi.fn();
    const props = { label: "Zone", value: "", options: [{ value: "Asia/Tehran", label: "Tehran" }],
      onValueChange: change, placeholder: "Search", emptyText: "No match", loadingText: "Loading" };
    const view = render(<SearchableSelect {...props} />);
    const input = screen.getByRole("combobox");
    fireEvent.change(input, { target: { value: "Asia/" } });
    expect(screen.getByRole("option", { name: "Tehran" })).toBeInTheDocument();
    fireEvent.change(input, { target: { value: "missing" } });
    expect(screen.getByText("No match")).toBeInTheDocument();
    view.rerender(<SearchableSelect {...props} loading />);
    fireEvent.keyDown(input, { key: "Enter" });
    expect(change).not.toHaveBeenCalled();
    expect(input).not.toHaveAttribute("aria-activedescendant");
    view.rerender(<SearchableSelect {...props} disabled />);
    expect(input).toBeDisabled();
    expect(screen.queryByRole("listbox")).not.toBeInTheDocument();
  });

  it("keeps unset and stored timezone aliases unchanged until explicit choice", async () => {
    const change = vi.fn();
    const view = render(<TimezoneSelect label="Business timezone" value="US/Eastern" onChange={change} allowUnset />);
    await waitFor(() => expect(catalogue).toHaveBeenCalled());
    const input = screen.getByRole("combobox");
    expect(input).toHaveValue("US/Eastern");
    expect(change).not.toHaveBeenCalled();
    fireEvent.focus(input);
    fireEvent.click(await screen.findByRole("option", { name: /^Not set/ }));
    expect(change).toHaveBeenCalledWith(null);
    view.rerender(<TimezoneSelect label="Business timezone" value={null} onChange={change} allowUnset />);
    expect(input).toHaveValue("Not set");
    fireEvent.focus(input);
    fireEvent.change(input, { target: { value: "Tehran" } });
    fireEvent.click(await screen.findByRole("option", { name: /Asia\/Tehran.*03:30/ }));
    expect(change).toHaveBeenLastCalledWith("Asia/Tehran");
  });

  it("ignores an obsolete reference instant response and retains stored values on failure", async () => {
    const old = deferred<typeof dataset>(); const next = deferred<typeof dataset>();
    catalogue.mockReturnValueOnce(old.promise).mockReturnValueOnce(next.promise);
    const change = vi.fn();
    const view = render(<TimezoneSelect label="Zone" value="UTC" at="2026-01-15T00:00:00Z" onChange={change} />);
    view.rerender(<TimezoneSelect label="Zone" value="UTC" at="2026-07-15T00:00:00Z" onChange={change} />);
    next.resolve(dataset);
    fireEvent.focus(screen.getByRole("combobox"));
    expect(await screen.findByRole("option", { name: /Asia\/Tehran/ })).toBeInTheDocument();
    old.resolve({ ...dataset, items: [{ id: "Europe/London", offsetSeconds: 0 }] });
    await waitFor(() => expect(screen.queryByRole("option", { name: /Europe\/London/ })).not.toBeInTheDocument());
    catalogue.mockRejectedValueOnce(new Error("Unavailable"));
    view.rerender(<TimezoneSelect label="Zone" value="UTC" at="2026-08-15T00:00:00Z" onChange={change} />);
    expect(await screen.findByRole("button", { name: "Retry" })).toBeInTheDocument();
    expect(change).not.toHaveBeenCalled();
  });

  it("localizes timezone labels and preserves RTL/LTR without hardcoded product styling", async () => {
    await i18n.changeLanguage("fa");
    render(<div dir="rtl" data-theme="dark"><TimezoneSelect label="منطقهٔ زمانی" value={null} onChange={vi.fn()} allowUnset /></div>);
    fireEvent.focus(screen.getByRole("combobox", { name: "منطقهٔ زمانی" }));
    expect(await screen.findByRole("option", { name: /^تعیین نشده/ })).toBeInTheDocument();
    expect(screen.getByRole("combobox").closest("[dir]")).toHaveAttribute("dir", "rtl");
  });
});

describe("R02 organization principal selection", () => {
  it("loads bounded minimal candidates but assigns nobody until explicitly selected", async () => {
    const change = vi.fn();
    render(<PrincipalSelect organizationId="org-a" value="" onChange={change} />);
    fireEvent.focus(screen.getByRole("combobox"));
    fireEvent.click(await screen.findByRole("option", { name: /Another Human/ }));
    expect(change).toHaveBeenCalledOnce();
    expect(change).toHaveBeenCalledWith("member-b");
    expect(request.mock.calls[0][0]).toContain("offset=0&limit=25&search=");
  });

  it("uses the current account only after explicit discovery and choice", async () => {
    const change = vi.fn();
    render(<PrincipalSelect organizationId="org-a" value="" onChange={change} />);
    await waitFor(() => expect(screen.getByRole("button", { name: "Use my account" })).not.toBeDisabled());
    expect(change).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: "Use my account" }));
    await waitFor(() => expect(change).toHaveBeenCalledWith("actor"));
    expect(request.mock.calls.at(-1)?.[0]).toContain("search=actor");
  });

  it("does not accept cross-tenant projections or auto-fill on denied discovery", async () => {
    request.mockResolvedValueOnce(page("org-b"));
    const change = vi.fn();
    render(<PrincipalSelect organizationId="org-a" value="" onChange={change} />);
    fireEvent.focus(screen.getByRole("combobox"));
    expect(await screen.findByRole("alert")).toHaveTextContent("unavailable or forbidden");
    expect(screen.queryByRole("option")).not.toBeInTheDocument();
    expect(change).not.toHaveBeenCalled();
  });

  it("ignores stale search results and aborts work when unmounted", async () => {
    const old = deferred<unknown>();
    request.mockReturnValueOnce(old.promise).mockResolvedValue(page());
    const change = vi.fn();
    const view = render(<PrincipalSelect organizationId="org-a" value="" onChange={change} />);
    fireEvent.focus(screen.getByRole("combobox"));
    await waitFor(() => expect(request).toHaveBeenCalledOnce());
    fireEvent.change(screen.getByRole("combobox"), { target: { value: "Human" } });
    expect(await screen.findByRole("option", { name: /Another Human/ })).toBeInTheDocument();
    old.resolve(page("org-b"));
    expect(change).not.toHaveBeenCalled();
    view.unmount();
    expect(request.mock.calls.at(-1)?.[1]?.aborted).toBe(true);
  });

  it("restores expired sessions and supports retry without silently choosing a principal", async () => {
    request.mockRejectedValueOnce(new ManagementFailure("expired")).mockResolvedValue(page());
    const change = vi.fn();
    render(<PrincipalSelect organizationId="org-a" value="" onChange={change} />);
    fireEvent.focus(screen.getByRole("combobox"));
    fireEvent.click(await screen.findByRole("button", { name: "Retry discovery" }));
    expect(await screen.findByRole("option", { name: /Human Actor/ })).toBeInTheDocument();
    expect(restore).toHaveBeenCalledOnce();
    expect(change).not.toHaveBeenCalled();
  });

  it("requests the next bounded page without changing an explicit existing selection", async () => {
    request.mockResolvedValueOnce({ ...page(), total: 26, items: Array.from({ length: 25 }, (_, index) => ({
      principalId: `member-${String(index).padStart(2, "0")}`, displayName: `Human ${index}`,
    })) }).mockResolvedValueOnce({ organizationId: "org-a", total: 26, offset: 25, limit: 25,
      items: [{ principalId: "member-25", displayName: "Human 25" }] });
    const change = vi.fn();
    render(<PrincipalSelect organizationId="org-a" value="" onChange={change} />);
    fireEvent.focus(screen.getByRole("combobox"));
    await screen.findByRole("option", { name: /Human 0\s*member-00$/ });
    fireEvent.click(screen.getByRole("button", { name: "More members" }));
    expect(await screen.findByRole("option", { name: /Human 25/ })).toBeInTheDocument();
    expect(request.mock.calls.at(-1)?.[0]).toContain("offset=25&limit=25");
    expect(change).not.toHaveBeenCalled();
    expect(screen.queryByRole("button", { name: "More members" })).not.toBeInTheDocument();
  });
});

describe("R02 stale organization protection", () => {
  it("never inserts late hierarchy results into a newly selected organization", async () => {
    const old = deferred<unknown>();
    request.mockImplementation((path) => {
      if (path.startsWith("/api/v1/management/actions")) return Promise.resolve({ actions: [] });
      if (path.includes("/organizations/org-a/")) return old.promise;
      return Promise.resolve({ items: [], total: 0 });
    });
    const view = render(<MemoryRouter><WorkspaceExplorerView organizationId="org-a" /></MemoryRouter>);
    await waitFor(() => expect(request.mock.calls.some(([path]) => path.includes("/organizations/org-a/"))).toBe(true));
    view.rerender(<MemoryRouter><WorkspaceExplorerView organizationId="org-b" /></MemoryRouter>);
    await screen.findByText("No authorized root workspaces are visible.");
    old.resolve({ items: [{
      organizationId: "org-a", workspaceId: "old-workspace", parentId: null,
      name: "Old tenant workspace", status: "active", version: 1,
      createdAt: "2026-07-15T00:00:00Z", updatedAt: "2026-07-15T00:00:00Z",
      settings: { businessTimezone: null, policyRefs: [] },
    }], total: 1 });
    await waitFor(() => expect(screen.queryByText("Old tenant workspace")).not.toBeInTheDocument());
    expect(screen.getByRole("link", { name: "Organization details" })).toHaveAttribute("href", "/organizations/org-b");
  });
});
