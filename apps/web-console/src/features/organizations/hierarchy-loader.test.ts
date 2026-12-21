import { beforeEach, describe, expect, it, vi } from "vitest";
import { managementRequest } from "./api";
import { HierarchyLoader, workspacePage } from "./hierarchy-loader";

vi.mock("./api", async importOriginal => ({
  ...await importOriginal<typeof import("./api")>(),
  managementRequest: vi.fn(),
}));
const request = vi.mocked(managementRequest);
const empty = { items: [], total: 0 };
const deferred = () => {
  let resolve!: (value: unknown) => void;
  const promise = new Promise<unknown>(done => { resolve = done; });
  return { promise, resolve };
};

describe("R02 bounded hierarchy reads", () => {
  beforeEach(() => request.mockReset());

  it("deduplicates in-flight parents and reuses loaded pages", async () => {
    const pending = deferred();
    request.mockReturnValue(pending.promise);
    const loader = new HierarchyLoader("org-a");
    const first = loader.load("root-a");
    expect(loader.load("root-a")).toBe(first);
    pending.resolve(empty);
    await expect(first).resolves.toEqual({ items: [], truncated: false });
    await expect(loader.load("root-a")).resolves.toEqual({ items: [], truncated: false });
    expect(request).toHaveBeenCalledTimes(1);
  });

  it("never starts more than two reads and does not send cancelled queued work", async () => {
    const first = deferred(); const second = deferred();
    request.mockReturnValueOnce(first.promise).mockReturnValueOnce(second.promise);
    const loader = new HierarchyLoader("org-a");
    const a = loader.load("a"); const b = loader.load("b"); const c = loader.load("c");
    const settled = Promise.allSettled([a, b, c]);
    expect(request).toHaveBeenCalledTimes(2);
    loader.cancel();
    first.resolve(empty); second.resolve(empty);
    expect((await settled).every(result => result.status === "rejected")).toBe(true);
    expect(request).toHaveBeenCalledTimes(2);
  });

  it("rejects an invalidated response instead of caching stale data", async () => {
    const pending = deferred();
    request.mockReturnValueOnce(pending.promise).mockResolvedValue(empty);
    const loader = new HierarchyLoader("org-a");
    const stale = loader.load("a");
    const rejected = expect(stale).rejects.toMatchObject({ name: "AbortError" });
    loader.invalidate("a");
    pending.resolve(empty);
    await rejected;
    await loader.load("a");
    expect(request).toHaveBeenCalledTimes(2);
  });

  it("rejects malformed or oversized pages", () => {
    expect(() => workspacePage({ items: [], total: -1 }, "org-a")).toThrow();
    expect(() => workspacePage({ items: Array(101).fill({}), total: 101 }, "org-a")).toThrow();
    expect(() => workspacePage({ items: [{}], total: 1 }, "org-a")).toThrow();
  });

  it("enforces the request ceiling without sending a 129th hierarchy request", async () => {
    request.mockResolvedValue(empty);
    const loader = new HierarchyLoader("org-a");
    await Promise.all(Array.from({ length: 128 }, (_, index) => loader.load(`node-${index}`)));
    await expect(loader.load("over-budget")).rejects.toThrow();
    expect(request).toHaveBeenCalledTimes(128);
  });
});
