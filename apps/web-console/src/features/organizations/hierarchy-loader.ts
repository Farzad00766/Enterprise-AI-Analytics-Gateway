import { managementRequest, ManagementFailure, resource, type ManagedResource } from "./api";

export type WorkspacePage = { items: ManagedResource[]; truncated: boolean };
export function workspacePage(body: unknown, organizationId: string, parent?: string | null): WorkspacePage {
  const page = body as { items?: unknown; total?: unknown };
  if (!page || !Array.isArray(page.items) || page.items.length > 100
    || !Number.isSafeInteger(page.total) || Number(page.total) < page.items.length) throw new ManagementFailure("invalid");
  const items = page.items.map(resource);
  if (new Set(items.map(item => item.workspaceId)).size !== items.length || items.some(item =>
    !item.workspaceId || item.organizationId !== organizationId
    || (parent !== undefined && item.parentId !== parent))) throw new ManagementFailure("invalid");
  return { items, truncated: Number(page.total) > items.length };
}
export const MAX_TREE_REQUESTS = 128;
export const MAX_TREE_NODES = 1000;
export const MAX_TREE_DEPTH = 8;

/** Per Organization/search-context loader. At most two active requests, deduped
 * per parent. Cancellation rejects queued work and invalidates late responses.
 * The controller never invents nodes or calls a bulk/unrestricted endpoint.
 */
export class HierarchyLoader {
  private cache = new Map<string, WorkspacePage>();
  private inflight = new Map<string, Promise<WorkspacePage>>();
  private controllers = new Map<string, AbortController>();
  private queue: { run: () => void; reject: (error: Error) => void }[] = [];
  private active = 0;
  private requests = 0;
  private epoch = 0;
  private versions = new Map<string, number>();
  constructor(private organizationId: string) {}

  invalidate(parent: string) {
    this.cache.delete(parent);
    this.versions.set(parent, (this.versions.get(parent) ?? 0) + 1);
    this.controllers.get(parent)?.abort();
    this.inflight.delete(parent);
  }
  cancel() {
    ++this.epoch;
    for (const controller of this.controllers.values()) controller.abort();
    this.controllers.clear();
    for (const task of this.queue.splice(0)) task.reject(new DOMException("Cancelled", "AbortError"));
    this.inflight.clear();
  }
  private drain() {
    while (this.active < 2 && this.queue.length) {
      this.active++; this.queue.shift()!.run();
    }
  }
  load(parent: string): Promise<WorkspacePage> {
    const cached = this.cache.get(parent);
    if (cached) return Promise.resolve(cached);
    const pending = this.inflight.get(parent);
    if (pending) return pending;
    if (this.requests >= MAX_TREE_REQUESTS) return Promise.reject(new ManagementFailure("unavailable"));
    this.requests++;
    const epoch = this.epoch; const version = this.versions.get(parent) ?? 0;
    const controller = new AbortController();
    this.controllers.set(parent, controller);
    let promise: Promise<WorkspacePage>;
    promise = new Promise<WorkspacePage>((resolve, reject) => {
      this.queue.push({ reject, run: () => {
        if (epoch !== this.epoch || version !== (this.versions.get(parent) ?? 0) || controller.signal.aborted) {
          this.active--;
          reject(new DOMException("Cancelled", "AbortError"));
          if (this.controllers.get(parent) === controller) this.controllers.delete(parent);
          if (this.inflight.get(parent) === promise) this.inflight.delete(parent);
          this.drain();
          return;
        }
        void managementRequest(
          `/api/v1/organizations/${this.organizationId}/workspaces?parentId=${encodeURIComponent(parent)}&offset=0&limit=100`,
          controller.signal,
        ).then(body => {
          if (epoch !== this.epoch || version !== (this.versions.get(parent) ?? 0) || controller.signal.aborted) throw new DOMException("Cancelled", "AbortError");
          const page = workspacePage(body, this.organizationId, parent);
          this.cache.set(parent, page); resolve(page);
        }).catch(reject).finally(() => {
          this.active--;
          if (this.controllers.get(parent) === controller) this.controllers.delete(parent);
          if (this.inflight.get(parent) === promise) this.inflight.delete(parent);
          this.drain();
        });
      } });
      this.drain();
    });
    this.inflight.set(parent, promise);
    return promise;
  }
}
