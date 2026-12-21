import { render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { MemoryRouter } from "react-router-dom";

import i18n from "../../app/i18n";
import { checkHealth } from "../../api/health";
import { OverviewPage } from "./OverviewPage";

vi.mock("../../api/health", () => ({ checkHealth: vi.fn() }));

describe("Nexus operational Overview", () => {
  beforeEach(async () => {
    await i18n.changeLanguage("en");
  });

  it("shows actual readiness probes and honest unavailable capability status", async () => {
    vi.mocked(checkHealth)
      .mockResolvedValueOnce({ state: "alive", responseReceived: true })
      .mockResolvedValueOnce({ state: "ready", responseReceived: true });
    render(
      <MemoryRouter>
        <OverviewPage />
      </MemoryRouter>,
    );
    expect(await screen.findByRole("heading", { name: "Overview" })).toBeInTheDocument();
    expect((await screen.findAllByText("Ready")).length).toBeGreaterThan(0);
    expect(screen.getByText("Alive")).toBeInTheDocument();
    expect(screen.getAllByText("Not yet implemented")).toHaveLength(4);
    expect(screen.getByRole("link", { name: "Open Organizations & Workspaces" })).toHaveAttribute("href", "/organizations");
    expect(screen.getByRole("link", { name: "Open System Health" })).toHaveAttribute("href", "/system-health");
    expect(document.querySelectorAll('[data-slot="spotlight-card"]')).toHaveLength(3);
    expect(document.querySelector('[data-slot="stateful-button"]')).toBeInTheDocument();
  });

  it("does not fabricate availability when health probes are unreachable", async () => {
    vi.mocked(checkHealth).mockResolvedValue({ state: "unreachable", responseReceived: false });
    render(
      <MemoryRouter>
        <OverviewPage />
      </MemoryRouter>,
    );
    expect((await screen.findAllByText("Backend unreachable")).length).toBeGreaterThan(0);
  });
});
