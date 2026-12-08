import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { RecommendationPublic, ResultsV2 } from "@/lib/types";
import { makeOpenings, makeResult, makeRichResult, makeRoutes } from "@/test/fixtures";

vi.mock("next/navigation", () => ({
  useParams: () => ({ id: "share-abc" }),
  useRouter: () => ({ replace: vi.fn(), push: vi.fn() }),
}));

// Every API method the app has is a spy, so the test can say which ones the page may call.
const apiMock = vi.hoisted(() => ({
  getPublicRecommendation: vi.fn(),
  getRoutes: vi.fn(),
  getOpenings: vi.fn(),
  getRecommendation: vi.fn(),
  getCareer: vi.fn(),
  getPath: vi.fn(),
  steer: vi.fn(),
  shareRecommendation: vi.fn(),
  getChatHistory: vi.fn(),
  sendChatMessage: vi.fn(),
  createRecommendation: vi.fn(),
}));
vi.mock("@/lib/api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/lib/api")>()),
  api: apiMock,
}));

import SharePage from "@/app/r/[id]/page";

/** The rich fixture, with a stored learning path that has a per-gap total (R26a). */
function sharedResult(): ResultsV2 {
  const r = makeRichResult();
  const gap = r.careers[0].evidence.gaps[0];
  r.careers[0] = {
    ...r.careers[0],
    path: [
      {
        gap,
        minutes: 90,
        courses: [
          {
            title: "Reading for work",
            url: "https://www.youtube.com/playlist?list=x",
            provider: "youtube",
            thumbnail: null,
            channel: "Channel",
            description: "d",
            relevance_score: 0.9,
            rationale: "r",
            duration_minutes: 90,
          },
        ],
      },
    ],
  };
  return r;
}

function renderPage(result: ResultsV2 = sharedResult()) {
  const pub: RecommendationPublic = {
    result,
    model_used: "test",
    created_at: "2026-12-07T00:00:00Z",
  };
  apiMock.getPublicRecommendation.mockResolvedValue(pub);
  apiMock.getRoutes.mockResolvedValue(makeRoutes());
  apiMock.getOpenings.mockResolvedValue(makeOpenings());
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <SharePage />
    </QueryClientProvider>,
  );
}

beforeEach(() => {
  Object.defineProperty(window, "innerWidth", { configurable: true, value: 1280 });
});
afterEach(() => vi.clearAllMocks());

const panel = () => screen.getByRole("region", { name: "Career in focus" });
/** The shared result has arrived: the career in focus is on screen. */
const loaded = () => screen.findByRole("region", { name: "Career in focus" });

describe("share page: the same sky, read-only", () => {
  it("reads by the share id and shows the chart, the list and the career in focus", async () => {
    renderPage();
    await loaded();
    expect(screen.getByText(/shared their Echelon results/i)).toBeInTheDocument();
    expect(apiMock.getPublicRecommendation).toHaveBeenCalledWith("share-abc");
    expect(screen.getByRole("group", { name: /sky/i })).toHaveAttribute(
      "aria-roledescription",
      "star chart",
    );
    expect(screen.getByRole("heading", { level: 3, name: "Strong fit" })).toBeInTheDocument();
    expect(within(panel()).getByRole("heading", { level: 2 })).toHaveTextContent(
      "Data Scientists",
    );
  });

  it("offsets the skip link by the top and left safe-area insets", async () => {
    renderPage();
    await loaded();
    const skip = screen.getByRole("link", { name: "Skip to the career in focus" });
    expect(skip.className).toContain("focus:left-[calc(1rem+env(safe-area-inset-left))]");
    expect(skip.className).toContain("focus:top-[calc(1rem+env(safe-area-inset-top))]");
  });

  it("has no steering, no Vantage, no search and no dismissed careers", async () => {
    renderPage();
    await loaded();
    for (const name of [/more like this/i, /not for me/i, /restore/i, /vantage/i, /share/i]) {
      expect(screen.queryByRole("button", { name })).toBeNull();
    }
    expect(screen.queryByRole("searchbox")).toBeNull();
    expect(screen.queryByText("Web Developers")).toBeNull(); // dismissed
    expect(screen.queryByRole("heading", { name: "Dismissed" })).toBeNull();
  });

  it("shows Routes in for the career in focus and Find openings collapsed", async () => {
    renderPage();
    const routes = await screen.findByRole("button", { name: "Routes in" });
    expect(apiMock.getRoutes).toHaveBeenCalledWith("15-2051.00");
    const openings = screen.getByRole("button", { name: "Find openings" });
    expect(openings).toHaveAttribute("aria-expanded", "false");
    await userEvent.setup().click(routes);
    expect(
      await screen.findByText(
        "Based on US data (O*NET). Degree names and routes differ by country.",
      ),
    ).toBeInTheDocument();
  });

  it("steps to another career from the list, with its own Routes", async () => {
    const user = userEvent.setup();
    renderPage();
    await loaded();
    const list = screen.getByRole("region", { name: "Your careers by tier" });
    await user.click(within(list).getByRole("button", { name: /Statisticians/ }));
    expect(within(panel()).getByRole("heading", { level: 2 })).toHaveTextContent("Statisticians");
    expect(apiMock.getRoutes).toHaveBeenCalledWith("15-2041.00");
  });

  it("calls no owner-scoped endpoint and links to no owner page", async () => {
    const { container } = renderPage();
    await loaded();
    await screen.findByRole("button", { name: "Routes in" });
    for (const owner of [
      apiMock.getRecommendation,
      apiMock.getCareer,
      apiMock.getPath,
      apiMock.steer,
      apiMock.shareRecommendation,
      apiMock.getChatHistory,
    ]) {
      expect(owner).not.toHaveBeenCalled();
    }
    const hrefs = Array.from(container.querySelectorAll("a")).map((a) => a.getAttribute("href"));
    expect(hrefs.some((h) => h?.startsWith("/results/"))).toBe(false);
  });

  it("shows no per-gap time total (no invented durations, R26a)", async () => {
    renderPage();
    await loaded();
    expect(screen.queryByText(/based on course length/i)).toBeNull();
    expect(screen.queryByText(/1 h 30 min/)).toBeNull();
  });

  it("says so when the link is gone", async () => {
    apiMock.getPublicRecommendation.mockRejectedValue(new Error("not found"));
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={client}>
        <SharePage />
      </QueryClientProvider>,
    );
    expect(await screen.findByRole("alert")).toHaveTextContent(/no longer available/i);
  });

  it("never renders the reserve search, even for a result that carries a reserve index", async () => {
    renderPage(makeRichResult());
    await loaded();
    expect(screen.queryByRole("searchbox")).toBeNull();
  });
});

describe("share page: older stored results", () => {
  it("renders the plain v2 fixture without crashing", async () => {
    renderPage(makeResult());
    await loaded();
    expect(screen.getByRole("group", { name: /sky/i })).toBeInTheDocument();
    expect(screen.queryByRole("searchbox")).toBeNull();
  });

  it("says a version 1 result cannot be shown, and does not crash", async () => {
    renderPage({ ...makeResult(), version: 1 } as unknown as ResultsV2);
    expect(await screen.findByText(/earlier version of Echelon/i)).toBeInTheDocument();
    expect(screen.queryByRole("group", { name: /sky/i })).toBeNull();
  });
});
