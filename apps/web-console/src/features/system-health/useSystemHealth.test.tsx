import { act, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { checkHealth, type HealthResult } from "../../api/health";
import "../../app/i18n";
import i18n from "../../app/i18n";
import { REFRESH_POLICY, healthRefreshInterval } from "../../app/refreshPolicy";
import { SystemHealthPage } from "./SystemHealthPage";
import { useSystemHealth } from "./useSystemHealth";

vi.mock("../../api/health", () => ({ checkHealth: vi.fn() }));

function deferred<T>() {
  let resolve!: (value: T) => void;
  let reject!: (reason?: unknown) => void;
  const promise = new Promise<T>((res, rej) => { resolve = res; reject = rej; });
  return { promise, resolve, reject };
}

const alive: HealthResult = { state: "alive", responseReceived: true };
const ready: HealthResult = { state: "ready", responseReceived: true };
const failed: HealthResult = { state: "unreachable", responseReceived: false };

function Harness({ purpose = "system-health" }: { purpose?: "system-health" | "overview-readiness" }) {
  const health = useSystemHealth(purpose);
  return (
    <div>
      <output data-testid="health-state">
        {`${health.live?.state ?? "none"}|${health.ready?.state ?? "none"}|${health.stale ? "stale" : "fresh"}|${health.checking ? "checking" : "idle"}|${health.revalidating ? "revalidating" : "idle"}|${health.checkedAt?.getTime() ?? "none"}`}
      </output>
      <button type="button" onClick={() => void health.refresh()}>manual-refresh</button>
      <button type="button" onClick={() => void health.revalidate()}>background-refresh</button>
    </div>
  );
}

async function flush() {
  await Promise.resolve();
  await Promise.resolve();
}

describe("silent health background revalidation", () => {
  beforeEach(async () => {
    vi.useFakeTimers();
    vi.mocked(checkHealth).mockReset();
    await i18n.changeLanguage("en");
  });
  afterEach(() => {
    vi.useRealTimers();
    vi.restoreAllMocks();
  });

  it("shows an initial loading state and keeps existing data during background refresh", async () => {
    const initialLive = deferred<HealthResult>();
    const initialReady = deferred<HealthResult>();
    const nextLive = deferred<HealthResult>();
    const nextReady = deferred<HealthResult>();
    vi.mocked(checkHealth)
      .mockReturnValueOnce(initialLive.promise)
      .mockReturnValueOnce(initialReady.promise)
      .mockReturnValueOnce(nextLive.promise)
      .mockReturnValueOnce(nextReady.promise);
    render(<Harness />);
    expect(screen.getByTestId("health-state")).toHaveTextContent("none|none|fresh|checking|idle|none");
    await act(async () => {
      initialLive.resolve(alive);
      initialReady.resolve(ready);
      await flush();
    });
    expect(screen.getByTestId("health-state")).toHaveTextContent("alive|ready|fresh|idle|idle|");
    const verifiedAt = screen.getByTestId("health-state").textContent?.split("|").at(-1);

    await act(async () => { await vi.advanceTimersByTimeAsync(REFRESH_POLICY.systemHealthMs); });
    expect(vi.mocked(checkHealth)).toHaveBeenCalledTimes(4);
    expect(screen.getByTestId("health-state")).toHaveTextContent("alive|ready|fresh|idle|revalidating|" + verifiedAt);
    expect(screen.getByTestId("health-state")).not.toHaveTextContent("checking");

    await act(async () => {
      nextLive.resolve(alive);
      nextReady.resolve(ready);
      await flush();
    });
    expect(screen.getByTestId("health-state")).toHaveTextContent("alive|ready|fresh|idle|idle|");
    expect(screen.getByTestId("health-state")).not.toHaveTextContent("checking");
  });

  it("marks stale data on background failure, never presents it as current, and recovers automatically", async () => {
    vi.mocked(checkHealth)
      .mockResolvedValueOnce(alive).mockResolvedValueOnce(ready)
      .mockResolvedValueOnce(failed).mockResolvedValueOnce(failed)
      .mockResolvedValueOnce(alive).mockResolvedValueOnce(ready);
    render(<Harness />);
    await act(async () => { await flush(); });
    const verifiedAt = screen.getByTestId("health-state").textContent?.split("|").at(-1);
    expect(screen.getByTestId("health-state")).toHaveTextContent("alive|ready|fresh|idle|idle|");

    await act(async () => { await vi.advanceTimersByTimeAsync(REFRESH_POLICY.systemHealthMs); });
    await act(async () => { await flush(); });
    expect(screen.getByTestId("health-state")).toHaveTextContent(`alive|ready|stale|idle|idle|${verifiedAt}`);

    await act(async () => { await vi.advanceTimersByTimeAsync(REFRESH_POLICY.systemHealthMs); });
    await act(async () => { await flush(); });
    expect(screen.getByTestId("health-state")).toHaveTextContent("alive|ready|fresh|idle|idle|");
    expect(vi.mocked(checkHealth)).toHaveBeenCalledTimes(6);
  });

  it("uses the 30-second overview policy and prevents overlapping background requests", async () => {
    const pendingLive = deferred<HealthResult>();
    const pendingReady = deferred<HealthResult>();
    vi.mocked(checkHealth)
      .mockResolvedValueOnce(alive).mockResolvedValueOnce(ready)
      .mockReturnValueOnce(pendingLive.promise).mockReturnValueOnce(pendingReady.promise);
    render(<Harness purpose="overview-readiness" />);
    await act(async () => { await flush(); });
    expect(healthRefreshInterval("overview-readiness")).toBe(30_000);

    await act(async () => { await vi.advanceTimersByTimeAsync(REFRESH_POLICY.overviewReadinessMs - 1); });
    expect(vi.mocked(checkHealth)).toHaveBeenCalledTimes(2);
    await act(async () => { await vi.advanceTimersByTimeAsync(1); });
    expect(vi.mocked(checkHealth)).toHaveBeenCalledTimes(4);
    expect(screen.getByTestId("health-state")).toHaveTextContent("alive|ready|fresh|idle|revalidating|");

    fireEvent.click(screen.getByRole("button", { name: "background-refresh" }));
    await act(async () => { await vi.advanceTimersByTimeAsync(REFRESH_POLICY.overviewReadinessMs); });
    expect(vi.mocked(checkHealth)).toHaveBeenCalledTimes(4);
    await act(async () => {
      pendingLive.resolve(alive);
      pendingReady.resolve(ready);
      await flush();
    });
  });

  it("keeps manual refresh on the localized control and preserves data while pending", async () => {
    const nextLive = deferred<HealthResult>();
    const nextReady = deferred<HealthResult>();
    vi.mocked(checkHealth)
      .mockResolvedValueOnce(alive).mockResolvedValueOnce(ready)
      .mockReturnValueOnce(nextLive.promise).mockReturnValueOnce(nextReady.promise);
    render(<Harness />);
    await act(async () => { await flush(); });
    fireEvent.click(screen.getByRole("button", { name: "manual-refresh" }));
    expect(screen.getByTestId("health-state")).toHaveTextContent("alive|ready|fresh|checking|idle|");
    await act(async () => {
      nextLive.resolve(alive);
      nextReady.resolve(ready);
      await flush();
    });
    expect(screen.getByTestId("health-state")).toHaveTextContent("alive|ready|fresh|idle|idle|");
  });

  it("skips polling while hidden and cleans up timers and pending requests on unmount", async () => {
    const visibility = Object.getOwnPropertyDescriptor(document, "visibilityState");
    let state = "hidden";
    Object.defineProperty(document, "visibilityState", {
      configurable: true, get: () => state,
    });
    try {
      vi.mocked(checkHealth).mockResolvedValue(alive);
      const { unmount } = render(<Harness />);
      await act(async () => { await flush(); });
      expect(vi.mocked(checkHealth)).toHaveBeenCalledTimes(2);
      await act(async () => { await vi.advanceTimersByTimeAsync(REFRESH_POLICY.systemHealthMs); });
      expect(vi.mocked(checkHealth)).toHaveBeenCalledTimes(2);

      state = "visible";
      await act(async () => { document.dispatchEvent(new Event("visibilitychange")); });
      await act(async () => { await vi.advanceTimersByTimeAsync(REFRESH_POLICY.systemHealthMs); });
      expect(vi.mocked(checkHealth)).toHaveBeenCalledTimes(4);
      unmount();
      await act(async () => { await vi.advanceTimersByTimeAsync(REFRESH_POLICY.systemHealthMs * 3); });
      expect(vi.mocked(checkHealth)).toHaveBeenCalledTimes(4);
    } finally {
      if (visibility) Object.defineProperty(document, "visibilityState", visibility);
      else Reflect.deleteProperty(document, "visibilityState");
    }
  });

  it("shows a non-disruptive stale warning and recovers in System Health", async () => {
    vi.mocked(checkHealth)
      .mockResolvedValueOnce(alive).mockResolvedValueOnce(ready)
      .mockResolvedValueOnce(failed).mockResolvedValueOnce(failed)
      .mockResolvedValueOnce(alive).mockResolvedValueOnce(ready);
    render(<SystemHealthPage />);
    await act(async () => { await flush(); });
    expect(screen.queryByText(/Background health refresh failed/)).not.toBeInTheDocument();

    await act(async () => { await vi.advanceTimersByTimeAsync(REFRESH_POLICY.systemHealthMs); });
    await act(async () => { await flush(); });
    expect(screen.getByText(/Background health refresh failed/)).toHaveAttribute("role", "status");
    expect(screen.getByText(/Background health refresh failed/)).toHaveTextContent(/current readiness is unverified/i);
    expect(screen.getAllByText("Stale — last verified")).toHaveLength(2);
    expect(screen.queryByText("Checking…")).not.toBeInTheDocument();

    await act(async () => { await vi.advanceTimersByTimeAsync(REFRESH_POLICY.systemHealthMs); });
    await act(async () => { await flush(); });
    expect(screen.queryByText(/Background health refresh failed/)).not.toBeInTheDocument();
    expect(screen.queryByText("Stale — last verified")).not.toBeInTheDocument();
  });
});
