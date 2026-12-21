import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import i18n from "../../app/i18n";
import { LoginPage } from "./LoginPage";
import { identityRequest } from "./api";
import { ProtectedRoute, SessionProvider, useSession } from "./session";

const account = { principalId: "synthetic-owner", principalType: "human-user", displayName: "Synthetic Owner", status: "active", version: 1 };
const fetchMock = vi.fn();
function response(body: unknown, status = 200) {
  return { ok: status < 400, status, headers: new Headers(), json: async () => body };
}
function Controls() {
  const session = useSession();
  return <><p>{session.phase}</p><p>{session.account?.displayName}</p>
    <button onClick={() => void session.logout().catch(() => {})}>Logout test</button>
    <button onClick={() => void session.restore()}>Restore test</button></>;
}
function loginView() {
  return render(<MemoryRouter initialEntries={["/login"]}><SessionProvider>
    <Routes><Route path="/login" element={<LoginPage />} /><Route path="/system-health" element={<Controls />} /></Routes>
  </SessionProvider></MemoryRouter>);
}
beforeEach(async () => {
  vi.stubGlobal("fetch", fetchMock);
  fetchMock.mockReset();
  await i18n.changeLanguage("en");
});
describe("FP004 browser contract (mocked network, not real runtime evidence)", () => {
  it("restores only a validated Principal response, not cached account data", async () => {
    fetchMock.mockResolvedValue(response(account));
    render(<MemoryRouter><SessionProvider><Controls /></SessionProvider></MemoryRouter>);
    expect(await screen.findByText("Synthetic Owner")).toBeInTheDocument();
    expect(fetchMock.mock.calls[0][0]).toBe("/api/v1/auth/me");
    expect(fetchMock.mock.calls[0][1].credentials).toBe("same-origin");
  });
  it("rejects unknown response properties including session secrets", async () => {
    fetchMock.mockResolvedValue(response({ ...account, token: "unexpected" }));
    await expect(identityRequest("me", new AbortController().signal)).rejects.toMatchObject({ kind: "invalid" });
  });
  it("classifies malformed JSON as invalid, not as evidence of logout", async () => {
    fetchMock.mockResolvedValue({ ...response({}), json: async () => { throw new SyntaxError("invalid"); } });
    await expect(identityRequest("me", new AbortController().signal)).rejects.toMatchObject({ kind: "invalid" });
  });
  it("allows explicit reduced motion without weakening the OS preference", async () => {
    fetchMock.mockResolvedValue(response({}, 401));
    loginView();
    await screen.findByRole("alert");
    fireEvent.click(screen.getByRole("button", { name: "Reduce motion" }));
    expect(document.querySelector(".eaag-login")).toHaveAttribute("data-reduced", "true");
    await waitFor(() => expect(document.querySelector('[data-slot="blur-fade"]')).toHaveStyle({ opacity: "1" }));
  });
  it("distinguishes denied and unavailable responses", async () => {
    fetchMock.mockResolvedValueOnce(response({}, 401)).mockResolvedValueOnce(response({}, 503));
    await expect(identityRequest("me", new AbortController().signal)).rejects.toMatchObject({ kind: "denied" });
    await expect(identityRequest("me", new AbortController().signal)).rejects.toMatchObject({ kind: "unavailable" });
  });
  it("shows initialized, labelled inputs with password-manager support and visibility control", async () => {
    fetchMock.mockResolvedValue(response({}, 401));
    loginView();
    await screen.findByRole("alert");
    expect(screen.getByLabelText("Principal ID")).toHaveAttribute("autocomplete", "username");
    const password = screen.getByLabelText("Password");
    expect(password).toHaveAttribute("autocomplete", "current-password");
    expect(password).toHaveAttribute("type", "password");
    fireEvent.click(screen.getByRole("button", { name: "Show password" }));
    expect(password).toHaveAttribute("type", "text");
  });
  it("does not submit missing required fields", async () => {
    fetchMock.mockResolvedValue(response({}, 401));
    loginView();
    await screen.findByRole("alert");
    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });
  it("follows actual login Promise, prevents repeated submission and clears password", async () => {
    let finish!: (value: unknown) => void;
    fetchMock.mockResolvedValueOnce(response({}, 401))
      .mockImplementationOnce(() => new Promise((resolve) => { finish = resolve; }));
    loginView();
    await screen.findByRole("alert");
    fireEvent.change(screen.getByLabelText("Principal ID"), { target: { value: "synthetic-owner" } });
    fireEvent.change(screen.getByLabelText("Password"), { target: { value: "transient-test-input" } });
    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
    expect(fetchMock).toHaveBeenCalledTimes(2);
    await act(async () => { finish(response({}, 401)); });
    await waitFor(() => expect(screen.getByLabelText("Password")).toHaveValue(""));
    expect(screen.getByRole("alert")).toHaveTextContent("Sign-in was not confirmed");
  });
  it("login succeeds only for the server Principal and adds CSRF header", async () => {
    fetchMock.mockResolvedValueOnce(response({}, 401)).mockResolvedValueOnce(response(account));
    loginView();
    await screen.findByRole("alert");
    fireEvent.change(screen.getByLabelText("Principal ID"), { target: { value: "synthetic-owner" } });
    fireEvent.change(screen.getByLabelText("Password"), { target: { value: "transient-test-input" } });
    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
    expect(await screen.findByText("authenticated")).toBeInTheDocument();
    expect(fetchMock.mock.calls[1][1].headers["X-EAAG-CSRF"]).toBe("1");
  });
  it("backend outage is not represented as a successful logout", async () => {
    fetchMock.mockResolvedValueOnce(response(account)).mockRejectedValueOnce(new Error("network"));
    render(<MemoryRouter><SessionProvider><Controls /></SessionProvider></MemoryRouter>);
    await screen.findByText("authenticated");
    fireEvent.click(screen.getByText("Logout test"));
    expect(await screen.findByText("uncertain")).toBeInTheDocument();
    expect(screen.queryByText("Synthetic Owner")).not.toBeInTheDocument();
  });
  it("logout revokes through the server and drops account state without clearing preferences", async () => {
    localStorage.setItem("eaag.theme", "dark");
    fetchMock.mockResolvedValueOnce(response(account)).mockResolvedValueOnce(response({ loggedOut: true }));
    render(<MemoryRouter><SessionProvider><Controls /></SessionProvider></MemoryRouter>);
    await screen.findByText("authenticated");
    fireEvent.click(screen.getByText("Logout test"));
    expect(await screen.findByText("unauthenticated")).toBeInTheDocument();
    expect(localStorage.getItem("eaag.theme")).toBe("dark");
    expect(screen.queryByText("Synthetic Owner")).not.toBeInTheDocument();
  });
  it("blocks protected content while initializing and redirects denial internally", async () => {
    let finish!: (value: unknown) => void;
    fetchMock.mockImplementationOnce(() => new Promise((resolve) => { finish = resolve; }));
    render(<MemoryRouter initialEntries={["/protected?return=https://evil.example"]}><SessionProvider><Routes>
      <Route element={<ProtectedRoute />}><Route path="/protected" element={<p>Protected content</p>} /></Route>
      <Route path="/login" element={<p>Internal login route</p>} />
    </Routes></SessionProvider></MemoryRouter>);
    expect(screen.queryByText("Protected content")).not.toBeInTheDocument();
    await act(async () => { finish(response({}, 401)); });
    expect(await screen.findByText("Internal login route")).toBeInTheDocument();
  });
  it("obsolete restoration cannot restore identity after logout", async () => {
    let finish!: (value: unknown) => void;
    fetchMock.mockImplementationOnce(() => new Promise((resolve) => { finish = resolve; }))
      .mockResolvedValueOnce(response({ loggedOut: true }));
    render(<MemoryRouter><SessionProvider><Controls /></SessionProvider></MemoryRouter>);
    fireEvent.click(screen.getByText("Logout test"));
    await screen.findByText("unauthenticated");
    await act(async () => { finish(response(account)); });
    expect(screen.queryByText("Synthetic Owner")).not.toBeInTheDocument();
  });
  it("silently revalidates an authenticated session and fails closed on denial", async () => {
    let finish!: (value: unknown) => void;
    fetchMock
      .mockResolvedValueOnce(response(account))
      .mockImplementationOnce(() => new Promise((resolve) => { finish = resolve; }))
      .mockResolvedValueOnce(response({}, 401));
    render(<MemoryRouter><SessionProvider><Controls /></SessionProvider></MemoryRouter>);
    expect(await screen.findByText("authenticated")).toBeInTheDocument();
    expect(screen.getByText("Synthetic Owner")).toBeInTheDocument();
    await act(async () => { await Promise.resolve(); });
    await act(async () => { window.dispatchEvent(new Event("focus")); });
    expect(screen.getByText("authenticated")).toBeInTheDocument();
    expect(screen.getByText("Synthetic Owner")).toBeInTheDocument();
    expect(screen.queryByText("initializing")).not.toBeInTheDocument();
    await act(async () => { finish(response(account)); await Promise.resolve(); });
    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(2));
    await act(async () => { await Promise.resolve(); });
    await act(async () => { window.dispatchEvent(new Event("focus")); });
    expect(await screen.findByText("expired")).toBeInTheDocument();
    expect(screen.queryByText("Synthetic Owner")).not.toBeInTheDocument();
  });
  it("renders Persian RTL and synchronized theme controls", async () => {
    await i18n.changeLanguage("fa");
    fetchMock.mockResolvedValue(response({}, 401));
    loginView();
    expect(await screen.findByText("به ORACLE NEXUS خوش آمدید")).toBeInTheDocument();
    expect(document.documentElement.dir).toBe("rtl");
    expect(screen.getByLabelText("گذرواژه")).toHaveAttribute("type", "password");
  });
});
