import { managementRequest, ManagementFailure } from "../organizations/api";

export type TimezoneEntry = { id: string; offsetSeconds: number };
type Catalogue = { at: string; version: string; items: TimezoneEntry[] };
let cache: { expires: number; promise: Promise<Catalogue> } | undefined;

export function timezoneCatalogue(at?: string): Promise<Catalogue> {
  if (!at && cache && cache.expires > Date.now()) return cache.promise;
  const promise = managementRequest(
    `/api/v1/reference-data/timezones${at ? `?at=${encodeURIComponent(at)}` : ""}`, new AbortController().signal,
  ).then(body => {
    const value = body as Partial<Catalogue> & { dataset?: unknown };
    if (!value || value.dataset !== "timezones" || typeof value.at !== "string" || !Number.isFinite(Date.parse(value.at))
      || typeof value.version !== "string" || !value.version || !Array.isArray(value.items)
      || !value.items.length || value.items.length > 600
      || new Set(value.items.map(item => item?.id)).size !== value.items.length
      || value.items.some(item =>
        !item || typeof item.id !== "string" || !/^[A-Za-z0-9._+-]+(?:\/[A-Za-z0-9._+-]+)*$/.test(item.id)
        || !Number.isInteger(item.offsetSeconds)
        || Math.abs(item.offsetSeconds) > 86400)) throw new ManagementFailure("invalid");
    return { at: value.at, version: value.version, items: value.items };
  });
  if (!at) {
    cache = { expires: Date.now() + 60_000, promise };
    void promise.catch(() => { if (cache?.promise === promise) cache = undefined; });
  }
  return promise;
}

export function offsetLabel(seconds: number) {
  const value = Math.abs(seconds);
  const parts = [Math.floor(value / 3600), Math.floor(value % 3600 / 60)];
  if (value % 60) parts.push(value % 60);
  return seconds === 0 ? "UTC" : `UTC${seconds < 0 ? "−" : "+"}${parts.map(part => String(part).padStart(2, "0")).join(":")}`;
}
