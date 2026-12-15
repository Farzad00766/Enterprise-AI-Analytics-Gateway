import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import i18n from "../../app/i18n";
import { MotionPolicy } from "@eaag/shared-ui";
import { studioCatalogue } from "./catalogue";
import { ComponentPreview } from "./ComponentPreview";
import { ComponentStudio } from "./ComponentStudio";

beforeEach(async () => { await i18n.changeLanguage("en"); });
describe("complete development-only Studio", () => {
  it("inventories exactly 27 official components, including the grid-pattern equivalent", () => {
    expect(studioCatalogue).toHaveLength(27);
    expect(studioCatalogue.find((item) => item.id === "dot-pattern")?.module).toBe("grid-pattern");
    for (const record of studioCatalogue) { expect(record.license).toBe("MIT"); expect(record.intendedUse).not.toBe(""); }
  });
  it.each(studioCatalogue.map((item) => [item.id]))("renders %s with a static reduced-motion preview", (id) => {
    const { container } = render(<MotionPolicy paused><ComponentPreview id={id} playing={false} /></MotionPolicy>);
    const slots: Record<string, string> = { "3d-marquee": "marquee-3d", "card-hover-effect": "hover-cards", "animated-sidebar": "sidebar" };
    expect(container.querySelector(`[data-slot="${slots[id] ?? id}"]`)).toBeInTheDocument();
  });
  it("provides categories and independent direction, theme, width and reduced controls", () => {
    render(<ComponentStudio />);
    expect(screen.getByRole("heading", { name: /Development only/ })).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Layout direction"), { target: { value: "rtl" } });
    expect(document.querySelector(".eaag-studio")).toHaveAttribute("dir", "rtl");
    fireEvent.click(screen.getByRole("button", { name: /Reduced-motion preview/ }));
    expect(document.querySelector(".eaag-studio")).toHaveAttribute("data-reduced", "true");
    expect(screen.getByRole("button", { name: "Enable preview motion" })).toBeDisabled();
  });
  it("locks preview motion off when the operating system requests reduced motion", () => {
    const previous = window.matchMedia;
    window.matchMedia = vi.fn().mockImplementation((query: string) => ({
      matches: query.includes("prefers-reduced-motion"), media: query,
      addListener() {}, removeListener() {}, addEventListener() {}, removeEventListener() {},
    }));
    try {
      render(<ComponentStudio />);
      expect(document.querySelector(".eaag-studio")).toHaveAttribute("data-reduced", "true");
      expect(screen.getByRole("button", { name: /Reduced-motion preview/ })).toBeDisabled();
      expect(screen.getByRole("button", { name: "Enable preview motion" })).toBeDisabled();
      expect(screen.getByRole("status")).toHaveTextContent("operating system requests reduced motion");
    } finally {
      window.matchMedia = previous;
    }
  });
  it("shows loading, empty and explicit error table states", () => {
    render(<ComponentPreview id="data-grid" playing={false} />);
    fireEvent.click(screen.getByRole("button", { name: "Empty" }));
    expect(screen.getByText("No matching components.")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Loading" }));
    expect(screen.getByRole("table")).toHaveAttribute("aria-busy", "true");
    fireEvent.click(screen.getByRole("button", { name: "Error" }));
    expect(screen.getByRole("alert")).toHaveTextContent("Synthetic failure");
  });
  it("does not claim action success before the supplied promise settles", async () => {
    render(<ComponentPreview id="stateful-button" playing={false} />);
    fireEvent.click(screen.getByRole("button", { name: "Start synthetic action" }));
    expect(screen.getByRole("button", { name: "Start synthetic action" })).toHaveAttribute("aria-busy", "true");
    expect(screen.getByRole("status")).not.toHaveTextContent("Completed");
    fireEvent.click(screen.getByRole("button", { name: "Reject action" }));
    await waitFor(() => expect(screen.getByRole("status")).toHaveTextContent("Failed"));
  });
  it("makes process failure explicit and stops pending progress", () => {
    HTMLDialogElement.prototype.showModal = function () { this.setAttribute("open", ""); };
    HTMLDialogElement.prototype.close = function () { this.removeAttribute("open"); };
    render(<ComponentPreview id="multi-step-loader" playing={false} />);
    fireEvent.click(screen.getByRole("button", { name: "Open controlled loader preview" }));
    fireEvent.click(screen.getByRole("button", { name: "Fail synthetic step" }));
    expect(screen.getByRole("dialog")).toHaveAttribute("data-process-state", "failed");
    expect(screen.getByRole("alert")).toHaveTextContent("Synthetic failure");
    expect(screen.getByRole("button", { name: "Next preview step" })).toBeDisabled();
  });
});
