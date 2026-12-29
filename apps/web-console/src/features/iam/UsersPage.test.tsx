import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import i18n from "../../app/i18n";
import { UsersPage } from "./UsersPage";
import { saveRecovery } from "./recovery";

vi.mock("../identity/session", () => ({
  useSession: () => ({ account: { principalId: "actor-a" } }),
}));

describe("P01 source-level Users journeys", () => {
  beforeEach(async () => {
    sessionStorage.clear();
    await i18n.changeLanguage("en");
  });
  afterEach(() => vi.unstubAllGlobals());
  const mount = () => render(<MemoryRouter><UsersPage /></MemoryRouter>);
  const emptyPage = { scope: { type: "platform" }, items: [], total: 0, offset: 0, limit: 25 };

  it("preserves seven sections and honest pending P02/P03 behavior", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue({ ok: true, json: async () => emptyPage }));
    mount();
    await screen.findByText("No visible identities.");
    expect(screen.getByRole("navigation", { name: "IAM sections" }).querySelectorAll("button")).toHaveLength(7);
    fireEvent.click(screen.getByRole("button", { name: /^Groups$/ }));
    expect(screen.getByText(/Not operational in P01/)).toBeTruthy();
  });

  it("reconciles a reloaded marker without replaying a creation request", async () => {
    saveRecovery("actor-a", { operationId: "op-reload", action: "identity.create", scope: { type: "platform" } });
    const fetchMock = vi.fn(async (path: string) => ({
      ok: true, json: async () => path.includes("/operations/") ? {
        operationId: "op-reload", action: "identity.create", scope: { type: "platform" },
        principalId: "person-a", version: 1, outcome: "committed",
      } : emptyPage,
    }));
    vi.stubGlobal("fetch", fetchMock);
    mount();
    fireEvent.click(await screen.findByRole("button", { name: /^Reconcile$/ }));
    await waitFor(() => expect(sessionStorage.getItem("eaag.iam.pending.actor-a")).toBeNull());
    expect(fetchMock.mock.calls.some(([path]) => path.includes("/operations/op-reload"))).toBe(true);
    expect(fetchMock.mock.calls.some(([path]) => path === "/api/v1/iam/operations")).toBe(false);
  });

  it("clears unauthorized results instead of showing an empty successful directory", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue({ ok: false, status: 404 }));
    mount();
    await screen.findByText("Unavailable or forbidden in this scope.");
    expect(screen.queryByText("Committed operation:")).toBeNull();
  });

  it("localizes its seven-section navigation without changing the product shell", async () => {
    await i18n.changeLanguage("fa");
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue({ ok: true, json: async () => emptyPage }));
    mount();
    expect(screen.getByRole("heading", { name: "کاربران و نقش‌ها" })).toBeTruthy();
    expect(screen.getByRole("navigation", { name: "بخش‌های مدیریت هویت" }).querySelectorAll("button")).toHaveLength(7);
  });
});
