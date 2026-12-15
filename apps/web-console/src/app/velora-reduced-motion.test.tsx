import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { BlurFade, MotionPolicy } from "@eaag/shared-ui";

describe("reduced-motion entrance", () => {
  it("shows meaningful content immediately, without an invisible entrance frame", () => {
    const previous = window.matchMedia;
    window.matchMedia = vi.fn().mockImplementation((query: string) => ({
      matches: query.includes("prefers-reduced-motion"),
      media: query, addListener() {}, removeListener() {},
      addEventListener() {}, removeEventListener() {},
    }));
    try {
      render(<BlurFade><p>Actual health connection</p></BlurFade>);
      const wrapper = screen.getByText("Actual health connection").parentElement;
      expect(wrapper).toHaveAttribute("data-slot", "blur-fade");
      expect(wrapper).toHaveStyle({ opacity: "1", filter: "blur(0px)" });
    } finally {
      window.matchMedia = previous;
    }
  });
  it("does not allow an inner MotionPolicy to weaken a paused parent", () => {
    render(<MotionPolicy paused><MotionPolicy paused={false}><BlurFade><p>Inherited reduced motion</p></BlurFade></MotionPolicy></MotionPolicy>);
    const wrapper = screen.getByText("Inherited reduced motion").parentElement;
    expect(wrapper).toHaveAttribute("data-slot", "blur-fade");
    expect(wrapper).toHaveStyle({ opacity: "1", filter: "blur(0px)" });
  });
});
