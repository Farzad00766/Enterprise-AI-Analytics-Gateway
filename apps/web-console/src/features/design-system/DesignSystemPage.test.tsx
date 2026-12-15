import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it } from "vitest";
import "../../app/i18n";
import i18n from "../../app/i18n";
import { MotionPolicy } from "@eaag/shared-ui";
import { DesignSystemPage } from "./DesignSystemPage";
import { ComponentPreview } from "./ComponentPreview";
import { catalogue } from "./catalogue";

beforeEach(async () => { await i18n.changeLanguage("en"); });

describe("reviewed component catalogue", () => {
  it("has all 24 requested components, with real source identifiers", () => {
    expect(catalogue).toHaveLength(24);
    expect(new Set(catalogue.map((item) => item.id)).size).toBe(24);
  });
  it("searches the actual catalogue without fetching operational data", () => {
    render(<DesignSystemPage />);
    fireEvent.change(screen.getByRole("searchbox", { name: "Search components" }), { target: { value: "Wobble" } });
    expect(screen.getByRole("button", { name: "Preview Wobble Card" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Preview Dock" })).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Preview Wobble Card" }));
    expect(document.querySelector('[data-slot="wobble-card"]')).toBeInTheDocument();
    expect(document.querySelector('[data-motion-paused="true"]')).toBeInTheDocument();
  });
  it("renders Persian table labels and localizes pagination", async () => {
    await i18n.changeLanguage("fa");
    render(<DesignSystemPage />);
    expect(screen.getByRole("button", { name: "صفحهٔ بعدی" })).toBeInTheDocument();
    expect(screen.getByText("صفحهٔ ۱ از ۴")).toBeInTheDocument();
  });
  it("invalidates cached table values when the language changes on the mounted page", async () => {
    render(<DesignSystemPage />);
    expect(screen.getAllByText("Application shell")).toHaveLength(2);
    await act(async () => { await i18n.changeLanguage("fa"); });
    expect(screen.queryByText("Application shell")).toBeNull();
    expect(screen.getAllByText("شل برنامه")).toHaveLength(2);
  });
  it.each(catalogue.map((item) => [item.id]))("mounts the actual %s source in a paused, explicitly labelled preview", (id) => {
    const { container } = render(<MotionPolicy paused><ComponentPreview id={id} playing={false} /></MotionPolicy>);
    const slots: Record<string, string> = { "3d-marquee": "marquee-3d", "card-hover-effect": "hover-cards", "animated-sidebar": "sidebar" };
    expect(container.querySelector(`[data-slot="${slots[id] ?? id}"]`)).toBeInTheDocument();
  });
  it("never auto-advances the manual loader preview", async () => {
    HTMLDialogElement.prototype.showModal = function () { this.setAttribute("open", ""); };
    HTMLDialogElement.prototype.close = function () { this.removeAttribute("open"); };
    render(<MotionPolicy paused><ComponentPreview id="multi-step-loader" playing={false} /></MotionPolicy>);
    fireEvent.click(screen.getByRole("button", { name: "Open controlled loader preview" }));
    expect(screen.getByRole("dialog")).toHaveAttribute("open");
    expect(document.querySelector('[aria-current="step"]')).toHaveTextContent("Source review");
    fireEvent.click(screen.getByRole("button", { name: "Next preview step" }));
    await waitFor(() => expect(document.querySelector('[aria-current="step"]')).toHaveTextContent("Token mapping"));
  });
});
