import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { AnimatedSidebar, SidebarBody, SidebarLink, StatefulButton, ThemeToggler } from "@eaag/shared-ui";

describe("source-owned Velora adaptations", () => {
  it("retains accessible active link and controlled pin state", () => {
    const change = vi.fn();
    render(<AnimatedSidebar pinned={false} onPinnedChange={change}>
      <SidebarBody pinLabel="Pin" label="Navigation">
        <SidebarLink href="/system-health" label="Health" icon={<span />} active />
        <span aria-disabled="true">Unavailable</span>
      </SidebarBody>
    </AnimatedSidebar>);
    expect(screen.getAllByRole("link", { name: "Health" })[0]).toHaveAttribute("aria-current", "page");
    fireEvent.click(screen.getByRole("button", { name: "Pin" }));
    expect(change).toHaveBeenCalledWith(true);
    expect(screen.queryByRole("link", { name: "Unavailable" })).toBeNull();
  });

  it("opens a real modal drawer and restores focus on close", () => {
    HTMLDialogElement.prototype.showModal = function () { this.setAttribute("open", ""); };
    HTMLDialogElement.prototype.close = function () {
      this.removeAttribute("open");
      this.dispatchEvent(new Event("close"));
    };
    render(<AnimatedSidebar><SidebarBody label="Navigation"><SidebarLink href="/" label="Health" icon={<span />} /></SidebarBody></AnimatedSidebar>);
    const open = screen.getByRole("button", { name: "Open navigation" });
    fireEvent.click(open);
    expect(screen.getByRole("dialog")).toHaveAttribute("open");
    fireEvent.click(screen.getByRole("button", { name: "Close navigation" }));
    expect(open).toHaveFocus();
  });

  it("falls back to immediate theme application without View Transitions", () => {
    const toggle = vi.fn();
    render(<ThemeToggler isDark={false} onToggle={toggle} label="Dark" />);
    fireEvent.click(screen.getByRole("button", { name: "Dark" }));
    expect(toggle).toHaveBeenCalledOnce();
  });

  it("does not capture a View Transition when reduced motion is requested", () => {
    const previous = window.matchMedia;
    window.matchMedia = vi.fn().mockReturnValue({ matches: true });
    const capture = vi.fn();
    Object.defineProperty(document, "startViewTransition", { configurable: true, value: capture });
    const toggle = vi.fn();
    render(<ThemeToggler isDark={false} onToggle={toggle} />);
    fireEvent.click(screen.getByRole("button", { name: "Switch to dark theme" }));
    expect(toggle).toHaveBeenCalledOnce();
    expect(capture).not.toHaveBeenCalled();
    window.matchMedia = previous;
    Object.defineProperty(document, "startViewTransition", { configurable: true, value: undefined });
  });

  it("announces success only after the actual operation resolves", async () => {
    let resolve!: () => void;
    const pending = new Promise<void>((done) => { resolve = done; });
    render(<StatefulButton onClick={() => pending} successText="Checked">Refresh</StatefulButton>);
    fireEvent.click(screen.getByRole("button", { name: "Refresh" }));
    expect(screen.getByRole("button")).toHaveAttribute("aria-busy", "true");
    resolve();
    await waitFor(() => expect(screen.getByRole("status")).toHaveTextContent("Checked"));
  });

  it("announces failure rather than a fake successful refresh", async () => {
    render(<StatefulButton onClick={async () => { throw new Error("offline"); }} errorText="Failed">Refresh</StatefulButton>);
    fireEvent.click(screen.getByRole("button", { name: "Refresh" }));
    await waitFor(() => expect(screen.getByRole("status")).toHaveTextContent("Failed"));
  });
});
