import { act, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { MemoryRouter, Route, Routes } from "react-router-dom";

import { ProtectedRoute, SessionProvider } from "../features/identity/session";
import { AppLoading } from "./AppLoading";
import i18n, { storedLocale } from "./i18n";
import { applyTheme, storedTheme } from "./theme";

const account = {
  principalId: "synthetic-owner", principalType: "human-user",
  displayName: "Synthetic Owner", status: "active", version: 1,
};
const fetchMock = vi.fn();
function response(body: unknown, status = 200) {
  return { ok: status < 400, status, headers: new Headers(), json: async () => body };
}

describe("application initialization and direct-route loading", () => {
  beforeEach(async () => {
    vi.stubGlobal("fetch", fetchMock);
    fetchMock.mockReset();
    localStorage.clear();
    await i18n.changeLanguage("en");
    applyTheme("light");
    document.documentElement.dir = "ltr";
  });

  it("shows a stable branded loading state while delayed session restoration preserves the direct route", async () => {
    let finish!: (value: unknown) => void;
    fetchMock.mockImplementationOnce(() => new Promise((resolve) => { finish = resolve; }));
    render(
      <MemoryRouter initialEntries={["/overview"]}>
        <SessionProvider>
          <Routes>
            <Route element={<ProtectedRoute />}>
              <Route path="/overview" element={<p>Overview route</p>} />
            </Route>
            <Route path="/login" element={<p>Login route</p>} />
            <Route path="*" element={<p>Page not found route</p>} />
          </Routes>
        </SessionProvider>
      </MemoryRouter>,
    );
    expect(screen.getByRole("status")).toHaveTextContent("Verifying server session");
    expect(screen.queryByText("Overview route")).not.toBeInTheDocument();
    expect(screen.queryByText("Page not found route")).not.toBeInTheDocument();
    await act(async () => { finish(response(account)); });
    expect(await screen.findByText("Overview route")).toBeInTheDocument();
    expect(screen.queryByText("Login route")).not.toBeInTheDocument();
    expect(screen.queryByText("Page not found route")).not.toBeInTheDocument();
  });

  it("preserves a direct protected route only after session verification and fails closed on denial", async () => {
    let finish!: (value: unknown) => void;
    fetchMock.mockImplementationOnce(() => new Promise((resolve) => { finish = resolve; }));
    render(
      <MemoryRouter initialEntries={["/system-health"]}>
        <SessionProvider>
          <Routes>
            <Route element={<ProtectedRoute />}>
              <Route path="/system-health" element={<p>Health route</p>} />
            </Route>
            <Route path="/login" element={<p>Login route</p>} />
          </Routes>
        </SessionProvider>
      </MemoryRouter>,
    );
    expect(screen.getByRole("status")).toBeInTheDocument();
    await act(async () => { finish(response({}, 401)); });
    expect(await screen.findByText("Login route")).toBeInTheDocument();
    expect(screen.queryByText("Health route")).not.toBeInTheDocument();
  });

  it("applies initialized theme and localized loading state without unthemed layout", async () => {
    localStorage.setItem("eaag.theme", "dark");
    localStorage.setItem("eaag.locale", "fa");
    expect(storedTheme()).toBe("dark");
    expect(storedLocale()).toBe("fa");
    applyTheme(storedTheme());
    document.documentElement.dir = storedLocale() === "fa" ? "rtl" : "ltr";
    await i18n.changeLanguage(storedLocale());
    render(<AppLoading />);
    expect(document.documentElement).toHaveClass("dark");
    expect(document.documentElement.dir).toBe("rtl");
    expect(screen.getByRole("status")).toHaveTextContent("در حال بارگذاری Oracle Nexus");
    applyTheme("light");
    localStorage.clear();
    document.documentElement.dir = "ltr";
    await waitFor(() => expect(document.documentElement).not.toHaveClass("dark"));
  });

  it("falls back safely when browser storage access is unavailable", () => {
    const getter = vi.spyOn(Storage.prototype, "getItem").mockImplementation(() => {
      throw new Error("storage unavailable");
    });
    try {
      expect(storedTheme()).toBe("light");
    } finally {
      getter.mockRestore();
    }
  });
});
