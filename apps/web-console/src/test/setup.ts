import "@testing-library/jest-dom/vitest";
import { vi } from "vitest";

if (typeof window !== "undefined") Object.defineProperty(window, "matchMedia", {
  writable: true,
  value: vi.fn().mockImplementation((query: string) => ({
    matches: false, media: query, onchange: null,
    addListener: vi.fn(), removeListener: vi.fn(),
    addEventListener: vi.fn(), removeEventListener: vi.fn(), dispatchEvent: vi.fn(),
  })),
});
globalThis.ResizeObserver = class {
  observe() {}
  unobserve() {}
  disconnect() {}
};
globalThis.IntersectionObserver = class {
  readonly root = null;
  readonly rootMargin = "";
  readonly thresholds = [0];
  private targets = new Set<Element>();
  constructor(private callback: IntersectionObserverCallback) {}
  observe(element: Element) {
    this.targets.add(element);
    queueMicrotask(() => {
      if (this.targets.has(element)) this.callback([{ isIntersecting: true, intersectionRatio: 1, target: element } as IntersectionObserverEntry], this);
    });
  }
  unobserve(element: Element) { this.targets.delete(element); }
  disconnect() { this.targets.clear(); }
  takeRecords() { return []; }
};
