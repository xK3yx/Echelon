import { afterEach, describe, expect, it, vi } from "vitest";

import { api } from "@/lib/api";

afterEach(() => vi.unstubAllGlobals());

function stubFetch(body: unknown) {
  const fetchMock = vi.fn().mockResolvedValue({ ok: true, json: () => Promise.resolve(body) });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

describe("api: routes, openings and career-scoped chat", () => {
  it("getRoutes and getOpenings call the career endpoints", async () => {
    const fetchMock = stubFetch({});
    await api.getRoutes("15-1252.00");
    await api.getOpenings("15-1252.00");
    expect(fetchMock.mock.calls[0][0]).toMatch(/\/careers\/15-1252\.00\/routes$/);
    expect(fetchMock.mock.calls[1][0]).toMatch(/\/careers\/15-1252\.00\/openings$/);
  });

  it("sendChatMessage adds career_code to the form only when given", async () => {
    const fetchMock = stubFetch({});
    await api.sendChatMessage("rec-1", "hi", null, "47-2111.00");
    await api.sendChatMessage("rec-1", "hi");
    const first = fetchMock.mock.calls[0][1].body as FormData;
    const second = fetchMock.mock.calls[1][1].body as FormData;
    expect(first.get("career_code")).toBe("47-2111.00");
    expect(second.has("career_code")).toBe(false);
  });
});
