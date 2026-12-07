import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { RecommendationRead, ResultsV2 } from "@/lib/types";
import { makeCareer, makeOldResult, makeRichResult } from "@/test/fixtures";

// ── Mocks: the router and the API ─────────────────────────────────────────────

const nav = vi.hoisted(() => ({
  search: "",
  replace: vi.fn(),
  push: vi.fn(),
}));

vi.mock("next/navigation", () => ({
  useParams: () => ({ id: "rec-1" }),
  useRouter: () => ({ replace: nav.replace, push: nav.push }),
  usePathname: () => "/results/rec-1",
  useSearchParams: () => new URLSearchParams(nav.search),
}));

const apiMock = vi.hoisted(() => ({
  getRecommendation: vi.fn(),
  steer: vi.fn(),
  getCareer: vi.fn(),
  getChatHistory: vi.fn(),
  shareRecommendation: vi.fn(),
  createRecommendation: vi.fn(),
}));

vi.mock("@/lib/api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/lib/api")>()),
  api: apiMock,
}));

import ResultsPage from "@/app/results/[id]/page";

function rec(result: ResultsV2): RecommendationRead {
  return {
    id: "rec-1",
    profile_id: "prof-1",
    result,
    model_used: "test",
    is_public: false,
    share_id: null,
    created_at: "2026-12-07T00:00:00Z",
  };
}

function renderPage(result: ResultsV2 = makeRichResult()) {
  apiMock.getRecommendation.mockResolvedValue(rec(result));
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <ResultsPage />
    </QueryClientProvider>,
  );
}

function setWidth(w: number) {
  Object.defineProperty(window, "innerWidth", { configurable: true, value: w });
  window.dispatchEvent(new Event("resize"));
}

/** The evidence panel's title: the career in focus. */
const panelTitle = () =>
  within(screen.getByRole("region", { name: "Career in focus" })).getByRole("heading", {
    level: 2,
  });

beforeEach(() => {
  nav.search = "";
  setWidth(1280);
});
afterEach(() => {
  vi.clearAllMocks();
});

describe("results page", () => {
  it("starts on the brightest Strong career, with the chart", async () => {
    renderPage();
    expect(await screen.findByRole("group", { name: "Your sky" })).toBeInTheDocument();
    expect(panelTitle()).toHaveTextContent("Data Scientists");
    expect(screen.getByText("1 of 5")).toBeInTheDocument();
  });

  it("the toggle switches views and updates ?view", async () => {
    const user = userEvent.setup();
    renderPage();
    await screen.findByRole("group", { name: "Your sky" });

    await user.click(screen.getByRole("button", { name: "List" }));
    expect(nav.replace).toHaveBeenLastCalledWith("/results/rec-1?view=list", { scroll: false });
    expect(screen.queryByRole("group", { name: "Your sky" })).toBeNull();
    expect(screen.getByRole("button", { name: "List" })).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByRole("heading", { level: 3, name: "Strong fit" })).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Chart" }));
    expect(nav.replace).toHaveBeenLastCalledWith("/results/rec-1", { scroll: false });
    expect(screen.getByRole("group", { name: "Your sky" })).toBeInTheDocument();
  });

  it("opens in the list view when the URL says ?view=list", async () => {
    nav.search = "view=list";
    renderPage();
    expect(await screen.findByRole("heading", { level: 3, name: "Stretch" })).toBeInTheDocument();
    expect(screen.queryByRole("group", { name: "Your sky" })).toBeNull();
  });

  it("Next from the last Strong goes to the first Stretch", async () => {
    const user = userEvent.setup();
    renderPage();
    await screen.findByRole("group", { name: "Your sky" });

    await user.click(screen.getByRole("button", { name: /^Next/ }));
    expect(panelTitle()).toHaveTextContent("Statisticians");
    await user.click(screen.getByRole("button", { name: /^Next/ }));
    expect(panelTitle()).toHaveTextContent("Bioinformatics Scientists");
    expect(screen.getByText("3 of 5")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /^Previous/ }));
    expect(panelTitle()).toHaveTextContent("Statisticians");
  });

  it("'Not for me' calls steer 'less' and moves the career to Dismissed; Restore calls 'restore'", async () => {
    const user = userEvent.setup();
    const before = makeRichResult();
    const after: ResultsV2 = {
      ...before,
      careers: before.careers.map((c) =>
        c.code === "15-2051.00" ? { ...c, tier: null, dismissed: true } : c,
      ),
    };
    apiMock.steer.mockResolvedValueOnce(rec(after)).mockResolvedValueOnce(rec(before));
    renderPage(before);
    await screen.findByRole("group", { name: "Your sky" });

    const notForMe = screen.getByRole("button", { name: "Not for me: Data Scientists" });
    await user.click(notForMe);
    expect(apiMock.steer).toHaveBeenCalledWith("rec-1", "15-2051.00", "less");

    const dismissed = await screen.findByRole("region", { name: "Dismissed" });
    expect(within(dismissed).getByText("Data Scientists")).toBeInTheDocument();
    // Focus moves to the next career in order, and keyboard focus stays on the button.
    expect(panelTitle()).toHaveTextContent("Statisticians");
    expect(document.activeElement).toBe(
      screen.getByRole("button", { name: "Not for me: Statisticians" }),
    );

    await user.click(within(dismissed).getByRole("button", { name: "Restore Data Scientists" }));
    expect(apiMock.steer).toHaveBeenLastCalledWith("rec-1", "15-2051.00", "restore");
    // The restored career comes back into focus.
    await waitFor(() => expect(panelTitle()).toHaveTextContent("Data Scientists"));
    expect(
      within(screen.getByRole("region", { name: "Dismissed" })).queryByText("Data Scientists"),
    ).toBeNull();
  });

  it("'More like this' calls steer 'more' and keeps focus on the same career", async () => {
    const user = userEvent.setup();
    const before = makeRichResult();
    apiMock.steer.mockResolvedValueOnce(rec({ ...before, careers: [...before.careers] }));
    renderPage(before);
    await screen.findByRole("group", { name: "Your sky" });
    await user.click(screen.getByRole("button", { name: /^Next/ }));
    await user.click(screen.getByRole("button", { name: "More like this: Statisticians" }));
    expect(apiMock.steer).toHaveBeenCalledWith("rec-1", "15-2041.00", "more");
    await waitFor(() => expect(apiMock.steer).toHaveBeenCalledTimes(1));
    expect(panelTitle()).toHaveTextContent("Statisticians");
  });

  it("the reserve search finds Electricians and opens its card", async () => {
    const user = userEvent.setup();
    apiMock.getCareer.mockResolvedValue(
      makeCareer({
        code: "47-2111.00",
        title: "Electricians",
        tier: null,
        reserve: "wildcard",
        explanation: "Your hands-on work carries over.",
      }),
    );
    nav.search = "view=list";
    renderPage();
    const box = await screen.findByRole("searchbox", { name: "Find a career in your results" });
    await user.type(box, "electric");
    const hit = await screen.findByRole("button", { name: /Electricians/ });
    await user.click(hit);
    expect(apiMock.getCareer).toHaveBeenCalledWith("rec-1", "47-2111.00");
    expect(await screen.findByText("Your hands-on work carries over.")).toBeInTheDocument();
  });

  it("Show more reveals the reserve careers of a tier", async () => {
    const user = userEvent.setup();
    nav.search = "view=list";
    renderPage();
    const more = await screen.findByRole("button", { name: "Show 1 more" });
    expect(screen.queryByText("Actuaries")).toBeNull();
    await user.click(more);
    expect(screen.getByText("Actuaries")).toBeInTheDocument();
  });

  it("marks the focused list row and lets a row take focus", async () => {
    const user = userEvent.setup();
    nav.search = "view=list";
    renderPage();
    const row = await screen.findByRole("button", { name: /^Statisticians/ });
    await user.click(row);
    expect(row).toHaveAttribute("aria-current", "true");
    // R20: the focused row carries the 3 px focused (coral) left edge.
    expect(row.className).toContain("border-l-[3px]");
    expect(row.className).toMatch(/border-l-coral/);
    expect(panelTitle()).toHaveTextContent("Statisticians");
  });

  it("shows the sparse notice only when profile_hints is non-empty", async () => {
    const { unmount } = renderPage(makeRichResult());
    expect(await screen.findByText("Your results are broad")).toBeInTheDocument();
    unmount();
    renderPage(makeRichResult({ profile_hints: [] }));
    await screen.findByRole("group", { name: "Your sky" });
    expect(screen.queryByText("Your results are broad")).toBeNull();
  });

  it("renders an old-shape result (no reserves, hints or index) without search or notice", async () => {
    renderPage(makeOldResult());
    expect(await screen.findByRole("group", { name: "Your sky" })).toBeInTheDocument();
    expect(panelTitle()).toHaveTextContent("Data Scientists");
    expect(screen.queryByRole("searchbox")).toBeNull();
    expect(screen.queryByText("Your results are broad")).toBeNull();
  });

  it("never prints a fit score", async () => {
    renderPage();
    await screen.findByRole("group", { name: "Your sky" });
    expect(document.body.textContent).not.toMatch(/\b0\.\d+|\d+\s?%/);
  });

  it("on a phone (360 px) shows the chart above the list and a sticky bar", async () => {
    setWidth(360);
    renderPage();
    const sky = await screen.findByRole("group", { name: "Your sky" });
    const bar = screen.getByRole("region", { name: "Quick actions" });
    expect(within(bar).getByRole("button", { name: "Ask Vantage" })).toBeInTheDocument();
    expect(within(bar).getByRole("link", { name: "Open Data Scientists" })).toHaveAttribute(
      "href",
      "/results/rec-1/career/15-2051.00",
    );
    // The list sits beneath the chart, and the toggle is not offered.
    const strongHead = screen.getByRole("heading", { level: 3, name: "Strong fit" });
    expect(sky.compareDocumentPosition(strongHead) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(screen.queryByRole("button", { name: "List" })).toBeNull();
  });

  it("no sticky bar on desktop", async () => {
    renderPage();
    await screen.findByRole("group", { name: "Your sky" });
    expect(screen.queryByRole("region", { name: "Quick actions" })).toBeNull();
  });

  it("'Ask Vantage' in the phone bar opens Vantage", async () => {
    const user = userEvent.setup();
    apiMock.getChatHistory.mockResolvedValue({ messages: [] });
    setWidth(360);
    renderPage();
    await screen.findByRole("group", { name: "Your sky" });
    await act(async () => {
      await user.click(screen.getByRole("button", { name: "Ask Vantage" }));
    });
    expect(screen.getByRole("button", { name: "Close Vantage" })).toBeInTheDocument();
  });
});
