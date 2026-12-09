import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { RecommendationRead, ResultsV2 } from "@/lib/types";
import { starRadius } from "@/components/chart/geometry";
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
  getRoutes: vi.fn(() =>
    Promise.resolve({
      levels: [{ bucket: "Bachelor's", share: 70 }],
      distribution: [{ bucket: "Bachelor's", share: 70 }],
      ladder: [],
      apprenticeship: null,
      training: { on_the_job: null, on_site: null, experience: null },
      licence_note: false,
      source_note: "O*NET, US data",
      empty: false,
    }),
  ),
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
  it("offers the PDF only once the results exist, never as a dead '#' link", async () => {
    renderPage();
    // Before the data arrives there is no link at all.
    expect(screen.queryByRole("link", { name: "Download PDF report" })).toBeNull();
    const pdf = await screen.findByRole("link", { name: "Download PDF report" });
    expect(pdf.getAttribute("href")).toMatch(/\/recommendations\/rec-1\/pdf$/);
  });

  it("the phone bar clears the home indicator (safe-area inset)", async () => {
    setWidth(390);
    renderPage();
    const bar = await screen.findByRole("region", { name: "Quick actions" });
    expect(bar.className).toContain("env(safe-area-inset-bottom)");
  });

  it("the phone bar clears the side notches in landscape (fixed, so body padding does not reach it)", async () => {
    setWidth(390);
    renderPage();
    const bar = await screen.findByRole("region", { name: "Quick actions" });
    expect(bar.className).toContain("env(safe-area-inset-left)");
    expect(bar.className).toContain("env(safe-area-inset-right)");
  });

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

describe("results page: keyboard and stepping (fix round 1)", () => {
  it("activating a list row with the keyboard moves focus to the panel title (desktop)", async () => {
    const user = userEvent.setup();
    nav.search = "view=list";
    renderPage();
    const row = await screen.findByRole("button", { name: /^Statisticians/ });
    row.focus();
    await user.keyboard("{Enter}");
    await waitFor(() => expect(document.activeElement).toBe(panelTitle()));
    expect(panelTitle()).toHaveTextContent("Statisticians");
    expect(panelTitle()).toHaveAttribute("id", "career-15-2041.00");
  });

  it("offers a skip link to the career in focus", async () => {
    renderPage();
    await screen.findByRole("group", { name: "Your sky" });
    const skip = screen.getByRole("link", { name: "Skip to the career in focus" });
    expect(skip).toHaveAttribute("href", "#career-15-2051.00");
  });

  it("offsets the skip link by the top and left safe-area insets", async () => {
    renderPage();
    await screen.findByRole("group", { name: "Your sky" });
    const skip = screen.getByRole("link", { name: "Skip to the career in focus" });
    expect(skip.className).toContain("focus:left-[calc(1rem+env(safe-area-inset-left))]");
    expect(skip.className).toContain("focus:top-[calc(1rem+env(safe-area-inset-top))]");
  });

  it("Next onto the last career keeps focus on the Next button", async () => {
    const user = userEvent.setup();
    renderPage();
    await screen.findByRole("group", { name: "Your sky" });
    const next = screen.getByRole("button", { name: /^Next/ });
    next.focus();
    for (let i = 0; i < 4; i++) await user.keyboard("{Enter}");
    expect(panelTitle()).toHaveTextContent("Urban and Regional Planners");
    expect(screen.getByText("5 of 5")).toBeInTheDocument();
    expect(document.activeElement).toBe(next);
    expect(next).toHaveAttribute("aria-disabled", "true");
    // Pressing it again does nothing.
    await user.keyboard("{Enter}");
    expect(panelTitle()).toHaveTextContent("Urban and Regional Planners");
  });

  it("R24a: a focused reserve keeps Previous/Next, with no position; Next goes to the first, Previous to the last", async () => {
    const user = userEvent.setup();
    nav.search = "view=list";
    renderPage();
    await user.click(await screen.findByRole("button", { name: "Show 1 more" }));
    await user.click(screen.getByRole("button", { name: /^Actuaries/ }));
    expect(panelTitle()).toHaveTextContent("Actuaries");
    expect(screen.queryByText(/of 5/)).toBeNull();
    await user.click(screen.getByRole("button", { name: /^Next/ }));
    expect(panelTitle()).toHaveTextContent("Data Scientists");

    await user.click(screen.getByRole("button", { name: /^Actuaries/ }));
    await user.click(screen.getByRole("button", { name: /^Previous/ }));
    expect(panelTitle()).toHaveTextContent("Urban and Regional Planners");
  });

  it("R24b: a low-fit reserve does not change a shown career's marker size", async () => {
    const rich = makeRichResult();
    const withLow = {
      ...rich,
      careers: [
        ...rich.careers,
        makeCareer({ code: "99-0000.00", title: "Faint Reserve", tier: null, reserve: "wildcard", fit: 0.1 }),
      ],
    };
    nav.search = "view=list";
    renderPage(withLow);
    const row = await screen.findByRole("button", { name: /^Statisticians/ });
    const r = Number(row.querySelector("circle")?.getAttribute("r"));
    // Shown careers span fit 0.5..0.9, exactly as the chart scales them.
    expect(r).toBeCloseTo(starRadius(0.85, 0.5, 0.9), 5);
  });
});

describe("results page: degraded skills (v2.3.3)", () => {
  const skill = (raw: string, unsure?: boolean) => ({ raw, matched: false, degraded: true, unsure });
  const show = (skills: ReturnType<typeof skill>[]) =>
    renderPage(makeRichResult({ normalisation_degraded: true, normalised_skills: skills }));

  it("says the matcher was unavailable only when its call failed", async () => {
    show([skill("coaching")]);
    expect(await screen.findByText(/Our skill matcher was unavailable/)).toBeInTheDocument();
    expect(screen.queryByText(/confidently/)).toBeNull();
  });

  it("says plainly when it could not match a skill confidently", async () => {
    show([skill("information retrieval", true)]);
    const line = await screen.findByText(/We could not match/);
    expect(line).toHaveTextContent("We could not match information retrieval confidently");
    expect(screen.queryByText(/unavailable|right now/)).toBeNull();
  });

  it("keeps the two cases apart when both happen", async () => {
    show([skill("coaching"), skill("information retrieval", true)]);
    const down = await screen.findByText(/Our skill matcher was unavailable/);
    expect(down).toHaveTextContent("coaching");
    expect(down).not.toHaveTextContent("information retrieval");
    expect(screen.getByText(/We could not match/)).toHaveTextContent("information retrieval");
  });
});
