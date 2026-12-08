import { act, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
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
