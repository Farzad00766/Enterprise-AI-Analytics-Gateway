import { describe, expect, it, vi } from "vitest";
import { managementRequest } from "../organizations/api";
import { offsetLabel, timezoneCatalogue } from "./timezones";

vi.mock("../organizations/api", async original => ({
  ...await original<typeof import("../organizations/api")>(), managementRequest: vi.fn(),
}));
const request = vi.mocked(managementRequest);
const valid = {
  dataset: "timezones", version: "iana-zone1970-2025b+UTC-v1", at: "2026-07-15T00:00:00Z",
  items: [{ id: "UTC", offsetSeconds: 0 }],
};

describe("R02 reference-data client", () => {
  it("retries failed requests, deduplicates successful default loads, and binds explicit instants", async () => {
    request.mockRejectedValueOnce(new Error("Unavailable")).mockResolvedValue(valid);
    await expect(timezoneCatalogue()).rejects.toThrow();
    const first = timezoneCatalogue();
    expect(timezoneCatalogue()).toBe(first);
    await expect(first).resolves.toMatchObject({ version: valid.version });
    expect(request).toHaveBeenCalledTimes(2);
    const instant = "2026-01-15T00:00:00+03:30";
    await timezoneCatalogue(instant);
    expect(request.mock.calls.at(-1)?.[0]).toBe(`/api/v1/reference-data/timezones?at=${encodeURIComponent(instant)}`);
  });

  it("rejects malformed, duplicate and invalid-offset catalogues", async () => {
    for (const body of [
      null, { ...valid, at: "invalid" }, { ...valid, items: null },
      { ...valid, items: [...valid.items, ...valid.items] },
      { ...valid, items: [{ id: "UTC", offsetSeconds: 86401 }] },
      { ...valid, items: [{ id: "bad id", offsetSeconds: 0 }] },
    ]) {
      request.mockResolvedValueOnce(body);
      await expect(timezoneCatalogue("2026-01-15T00:00:00Z")).rejects.toThrow();
    }
  });

  it("formats real offsets including fractional hours and historical seconds", () => {
    expect(offsetLabel(0)).toBe("UTC");
    expect(offsetLabel(12600)).toBe("UTC+03:30");
    expect(offsetLabel(-14400)).toBe("UTC−04:00");
    expect(offsetLabel(1234)).toBe("UTC+00:20:34");
  });
});
