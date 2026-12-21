import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import i18n from "../../app/i18n";
import { parsePolicyReferences, PolicyReferencesEditor } from "./PolicyReferencesEditor";

describe("R02 policy-reference editing", () => {
  it("accepts empty and structurally valid policy references", () => {
    expect(parsePolicyReferences("[]")).toEqual([]);
    expect(parsePolicyReferences('[{"resourceId":"policy-a","revision":"r1"}]')).toEqual([
      { resourceId: "policy-a", revision: "r1" },
    ]);
  });

  it("rejects malformed, additional-field and over-limit values", () => {
    for (const value of [
      "{", "null", "{}", '[{"resourceId":"policy-a"}]',
      '[{"resourceId":"policy-a","revision":"r1","extra":true}]',
      '[{"resourceId":"UPPER","revision":"r1"}]',
      JSON.stringify(Array(257).fill({ resourceId: "policy-a", revision: "r1" })),
    ]) expect(() => parsePolicyReferences(value)).toThrow();
  });

  it("viewing examples never mutates the editor", async () => {
    await i18n.changeLanguage("en");
    const change = vi.fn();
    render(<PolicyReferencesEditor value="[]" onChange={change} />);
    fireEvent.click(screen.getByText("Advanced policy references"));
    fireEvent.click(screen.getByRole("button", { name: "View example" }));
    expect(screen.getByText(/Structural examples only/)).toBeInTheDocument();
    expect(change).not.toHaveBeenCalled();
  });

  it("formats without changing reference order or values", async () => {
    await i18n.changeLanguage("en");
    const change = vi.fn();
    const value = '[{"revision":"r2","resourceId":"policy-b"},{"resourceId":"policy-a","revision":"r1"}]';
    render(<PolicyReferencesEditor value={value} onChange={change} />);
    fireEvent.click(screen.getByText("Advanced policy references"));
    fireEvent.click(screen.getByRole("button", { name: "Format JSON" }));
    expect(JSON.parse(change.mock.calls[0][0])).toEqual(JSON.parse(value));
  });

  it("copies only an example and never changes the current editor contents", async () => {
    await i18n.changeLanguage("en");
    const writeText = vi.fn().mockResolvedValue(undefined);
    const previous = Object.getOwnPropertyDescriptor(navigator, "clipboard");
    Object.defineProperty(navigator, "clipboard", { configurable: true, value: { writeText } });
    try {
      const change = vi.fn();
      const value = '[{"resourceId":"real-policy","revision":"r1"}]';
      render(<PolicyReferencesEditor value={value} onChange={change} />);
      fireEvent.click(screen.getByText("Advanced policy references"));
      fireEvent.click(screen.getByRole("button", { name: "Copy example" }));
      await waitFor(() => expect(writeText).toHaveBeenCalledWith("[]"));
      expect(change).not.toHaveBeenCalled();
      expect(screen.getByRole("textbox")).toHaveValue(value);
      expect(await screen.findByRole("status")).toHaveTextContent("editor unchanged");
    } finally {
      if (previous) Object.defineProperty(navigator, "clipboard", previous);
      else Reflect.deleteProperty(navigator, "clipboard");
    }
  });

  it("keeps invalid JSON visible with an associated accessible error and never formats it", async () => {
    await i18n.changeLanguage("en");
    const change = vi.fn();
    render(<PolicyReferencesEditor value="{" onChange={change} />);
    fireEvent.click(screen.getByText("Advanced policy references"));
    const editor = screen.getByRole("textbox");
    expect(editor).toHaveAttribute("dir", "ltr");
    expect(editor).toHaveAttribute("aria-invalid", "true");
    expect(screen.getByRole("alert")).toHaveTextContent("Correct the editor before saving");
    fireEvent.click(screen.getByRole("button", { name: "Format JSON" }));
    expect(change).not.toHaveBeenCalled();
    expect(editor).toHaveValue("{");
  });
});
