import { act, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { api } from "@/lib/api";
import { WakeGate } from "./WakeGate";

let path = "/profile";
vi.mock("next/navigation", () => ({ usePathname: () => path }));

const ok = () => Promise.resolve({ ok: true } as Response);
const never = () => new Promise<Response>(() => {});
const app = () => (
  <WakeGate>
    <p>the app</p>
  </WakeGate>
);
const tick = (ms: number) => act(async () => void (await vi.advanceTimersByTimeAsync(ms)));
const NOTICE = /Waking up the server/;

describe("WakeGate", () => {
  beforeEach(() => {
    path = "/profile";
    sessionStorage.clear();
    vi.useFakeTimers();
  });
  afterEach(() => {
    vi.useRealTimers();
    vi.unstubAllGlobals();
  });

  it("shows the app and no notice when health answers at once", async () => {
    vi.stubGlobal("fetch", vi.fn(ok));
    render(app());
    await tick(0);
    expect(screen.getByText("the app")).toBeInTheDocument();
    await tick(5000);
    expect(screen.queryByText(NOTICE)).toBeNull();
  });

  it("shows the notice after 3 s, then the app once healthy", async () => {
    const fetchMock = vi.fn(never);
    vi.stubGlobal("fetch", fetchMock);
    render(app());
    await tick(2900);
    expect(screen.queryByText(NOTICE)).toBeNull();
    expect(screen.queryByText("the app")).toBeNull();
    await tick(200);
    expect(screen.getByText(NOTICE)).toBeInTheDocument();
    expect(screen.getByText(/this takes up to a minute/)).toBeInTheDocument();

    fetchMock.mockImplementation(ok);
    await tick(3000);
    expect(screen.getByText("the app")).toBeInTheDocument();
    expect(screen.queryByText(NOTICE)).toBeNull();
  });

  it("offers Try again after 90 s, and trying again can succeed", async () => {
    const fetchMock = vi.fn(() => Promise.resolve({ ok: false } as Response));
    vi.stubGlobal("fetch", fetchMock);
    render(app());
    await tick(90_000);
    const button = screen.getByRole("button", { name: "Try again" });
    const calls = fetchMock.mock.calls.length;
    await tick(9000);
    expect(fetchMock.mock.calls.length).toBe(calls);

    fetchMock.mockImplementation(ok);
    fireEvent.click(button);
    await tick(0);
    expect(screen.getByText("the app")).toBeInTheDocument();
  });

  it("does not ping again once this tab has seen the server awake", async () => {
    sessionStorage.setItem("echelon.awake", "1");
    const fetchMock = vi.fn(never);
    vi.stubGlobal("fetch", fetchMock);
    render(app());
    await tick(5000);
    expect(screen.getByText("the app")).toBeInTheDocument();
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("never covers the landing page, but starts waking the server from it", async () => {
    path = "/";
    const fetchMock = vi.fn(never);
    vi.stubGlobal("fetch", fetchMock);
    const view = render(app());
    await tick(5000);
    expect(screen.getByText("the app")).toBeInTheDocument();
    expect(screen.queryByText(NOTICE)).toBeNull();
    expect(fetchMock).toHaveBeenCalled();

    path = "/profile";
    view.rerender(app());
    expect(screen.getByText(NOTICE)).toBeInTheDocument();
  });
});

describe("WakeGate, after the server has dozed off again", () => {
  const SLOW = /free server is waking up/i;
  const form = () => (
    <WakeGate>
      <input aria-label="Skill" />
    </WakeGate>
  );
  const answer = { ok: true, json: () => Promise.resolve({}) } as Response;
  /** A fetch that answers only when told to. */
  const held = () => {
    let release: (res: Response) => void = () => {};
    const promise = new Promise<Response>((resolve) => (release = resolve));
    return { fetch: vi.fn(() => promise), release: () => release(answer) };
  };
  const open = async () => {
    vi.stubGlobal("fetch", vi.fn(() => Promise.resolve(answer)));
    const view = render(form());
    await tick(0);
    fireEvent.change(screen.getByLabelText("Skill"), { target: { value: "Excel" } });
    return view;
  };

  beforeEach(() => {
    path = "/profile";
    sessionStorage.clear();
    vi.useFakeTimers();
  });
  afterEach(() => {
    vi.useRealTimers();
    vi.unstubAllGlobals();
  });

  it("says so when a request is slow after 10 quiet minutes, and leaves the page as it was", async () => {
    await open();
    const input = screen.getByLabelText("Skill");
    await tick(10 * 60_000 + 1);
    const server = held();
    vi.stubGlobal("fetch", server.fetch);
    const request = api.getProfile("p");

    await tick(2900);
    expect(screen.queryByText(SLOW)).toBeNull();
    await tick(200);
    expect(screen.getByText(SLOW)).toHaveTextContent("can take a minute");
    expect(screen.getByLabelText("Skill")).toBe(input);
    expect(input).toHaveValue("Excel");

    await act(async () => {
      server.release();
      await request;
    });
    expect(screen.queryByText(SLOW)).toBeNull();
    expect(screen.getByLabelText("Skill")).toBe(input);
  });

  it("stays quiet about a slow request while the last answer is recent", async () => {
    await open();
    await tick(9 * 60_000);
    const server = held();
    vi.stubGlobal("fetch", server.fetch);
    const request = api.getProfile("p");
    await tick(20_000);
    expect(screen.queryByText(SLOW)).toBeNull();
    await act(async () => {
      server.release();
      await request;
    });
  });

  it("watches uploads and chat messages too, also after a reload", async () => {
    sessionStorage.setItem("echelon.awake", "1");
    sessionStorage.setItem("echelon.lastAnswer", String(Date.now() - 11 * 60_000));
    const server = held();
    vi.stubGlobal("fetch", server.fetch);
    render(form());
    const upload = api.parseResume(new File(["x"], "cv.txt"));
    const chat = api.sendChatMessage("r", "hi");
    await tick(3100);
    expect(screen.getByText(SLOW)).toBeInTheDocument();
    await act(async () => {
      server.release();
      await Promise.all([upload, chat]);
    });
    expect(screen.queryByText(SLOW)).toBeNull();
  });

  it("takes the notice down when the slow request fails", async () => {
    sessionStorage.setItem("echelon.awake", "1");
    sessionStorage.setItem("echelon.lastAnswer", String(Date.now() - 11 * 60_000));
    let fail: (e: Error) => void = () => {};
    vi.stubGlobal("fetch", vi.fn(() => new Promise<Response>((_, reject) => (fail = reject))));
    render(form());
    const request = api.getProfile("p").catch(() => "failed");
    await tick(3100);
    expect(screen.getByText(SLOW)).toBeInTheDocument();
    await act(async () => {
      fail(new TypeError("network"));
      await request;
    });
    expect(screen.queryByText(SLOW)).toBeNull();
  });
});
