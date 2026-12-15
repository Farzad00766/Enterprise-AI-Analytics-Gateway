import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import "../../app/i18n";
import { checkHealth } from "../../api/health";
import { SystemHealthPage } from "./SystemHealthPage";

vi.mock("../../api/health", () => ({
  checkHealth: vi.fn(),
}));

function renderPage() {
  return render(<SystemHealthPage />);
}

describe("SystemHealthPage", () => {
  it("renders the title and both probes", async () => {
    vi.mocked(checkHealth)
      .mockResolvedValueOnce({ state: "alive", responseReceived: true })
      .mockResolvedValueOnce({ state: "ready", responseReceived: true });
    renderPage();
    expect(await screen.findByText("System Health")).toBeInTheDocument();
    expect(screen.getByText("Liveness")).toBeInTheDocument();
    expect(screen.getByText("Readiness")).toBeInTheDocument();
  });

  it("shows not-ready and blocked production context", async () => {
    vi.mocked(checkHealth)
      .mockResolvedValueOnce({ state: "alive", responseReceived: true })
      .mockResolvedValueOnce({ state: "not_ready", responseReceived: true });
    renderPage();
    expect(await screen.findByText("Not ready")).toBeInTheDocument();
    expect(screen.getByText("Gate A BLOCKED")).toBeInTheDocument();
    expect(screen.getByText("Production DISABLED")).toBeInTheDocument();
  });

  it("shows the backend-unreachable banner when both probes fail", async () => {
    vi.mocked(checkHealth).mockResolvedValue({ state: "unreachable", responseReceived: false });
    renderPage();
    const matches = await screen.findAllByText("Backend unreachable");
    expect(matches.length).toBeGreaterThan(0);
  });
});
