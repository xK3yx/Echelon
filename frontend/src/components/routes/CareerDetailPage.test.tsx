import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { CareerResult } from "@/lib/types";
import { makeCareer, makeOpenings, makeRoutes } from "@/test/fixtures";

vi.mock("next/navigation", () => ({
  useParams: () => ({ id: "rec-1", code: "15-2051.00" }),
  useRouter: () => ({ replace: vi.fn(), push: vi.fn() }),
}));

const apiMock = vi.hoisted(() => ({
  getCareer: vi.fn(),
  getPath: vi.fn(),
  getRoutes: vi.fn(),
  getOpenings: vi.fn(),
  getChatHistory: vi.fn(),
  sendChatMessage: vi.fn(),
}));
vi.mock("@/lib/api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/lib/api")>()),
  api: apiMock,
}));

import CareerDetailPage from "@/app/results/[id]/career/[code]/page";

const GAPPED = makeCareer({
  path: null,
  evidence: {
    ...makeCareer().evidence,
    gaps: [
      {
        element_id: "2.A.1.a",
        element_name: "Reading Comprehension",
        kind: "skill",
        importance: 3.9,
        level_required: 4.5,
      },
    ],
  },
});

function renderPage(career: CareerResult = GAPPED, emptyPath = false) {
  apiMock.getCareer.mockResolvedValue(career);
  apiMock.getRoutes.mockResolvedValue(makeRoutes());
  apiMock.getOpenings.mockResolvedValue(makeOpenings());
  apiMock.getChatHistory.mockResolvedValue({ messages: [] });
  apiMock.getPath.mockResolvedValue(
    emptyPath
      ? []
      : [
          {
            gap: career.evidence.gaps[0],
            minutes: 4200,
            courses: [
              {
                title: "Reading research papers",
                url: "https://example.org/course",
                provider: "youtube",
                thumbnail: null,
                channel: "A channel",
                description: "",
                relevance_score: 0.9,
                rationale: "",
                duration_minutes: 42,
              },
            ],
          },
        ],
  );
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={client}>
      <CareerDetailPage />
    </QueryClientProvider>,
  );
}

beforeEach(() => {
  Element.prototype.scrollIntoView = vi.fn();
});
afterEach(() => vi.clearAllMocks());

describe("Career detail page", () => {
  it("reads in order: evidence, the gap, learning path, Routes in, Find openings, Vantage", async () => {
    renderPage();
    expect(
      await screen.findByRole("heading", { level: 1, name: "Data Scientists" }),
    ).toBeInTheDocument();
    const heads = screen
      .getAllByRole("heading", { level: 2 })
      .map((h) => h.textContent);
    expect(heads).toEqual([
      "Why it fits",
      "The gap",
      "Learning path",
      "Routes in",
      "Find openings",
      "Ask Vantage",
    ]);
    expect(apiMock.getCareer).toHaveBeenCalledWith("rec-1", "15-2051.00");
  });

  it("shows the preparation level in plain words and no score", async () => {
    renderPage();
    await screen.findByRole("heading", { level: 1 });
    expect(screen.getByText(/Considerable preparation/)).toBeInTheDocument();
    expect(document.body.textContent).not.toMatch(/0\.8|80%/);
  });

  it("links back to the sky", async () => {
    renderPage();
    const back = await screen.findByRole("link", { name: /back to your sky/i });
    expect(back).toHaveAttribute("href", "/results/rec-1");
  });

  it("learning path: course length as the provider gives it, no total time and no week counts", async () => {
    renderPage();
    const course = await screen.findByRole("link", {
      name: /Reading research papers/,
    });
    expect(course).toHaveAttribute("target", "_blank");
    expect(course).toHaveAttribute("rel", "noopener noreferrer");
    expect(screen.getByText(/42 min/)).toBeInTheDocument();
    const text = document.body.textContent ?? "";
    expect(text).not.toMatch(/70 h/); // the gap's total (4200 min) is never shown
    expect(text).not.toMatch(/week/i);
  });

  it("says basic skills are not listed when there is nothing to close", async () => {
    renderPage(
      makeCareer({ path: null, evidence: { ...makeCareer().evidence, gaps: [] } }),
    );
    expect(
      await screen.findByText(/No gaps to close.*Basic skills.*not listed/),
    ).toBeTruthy();
    expect(
      screen.getByText(/No gaps found in the O\*NET data\. Basic skills/),
    ).toBeTruthy();
  });

  it("says so when the gaps have no courses yet, instead of 'no gaps to close'", async () => {
    renderPage(GAPPED, true);
    expect(
      await screen.findByText("No courses found for these gaps right now."),
    ).toBeInTheDocument();
    expect(screen.queryByText(/No gaps to close/)).toBeNull();
  });

  it("names a gap once when two O*NET elements share a name", async () => {
    renderPage(
      makeCareer({
        evidence: {
          ...GAPPED.evidence,
          gaps: [
            {
              element_id: "2.A.1.e",
              element_name: "Mathematics",
              kind: "skill",
              importance: 4,
              level_required: 4,
            },
            {
              element_id: "2.C.4.a",
              element_name: "Mathematics",
              kind: "knowledge",
              importance: 4,
              level_required: 4,
            },
            {
              element_id: "2.A.2.a",
              element_name: "Critical Thinking",
              kind: "skill",
              importance: 4,
              level_required: 4,
            },
          ],
        },
      }),
    );
    await screen.findByRole("heading", { level: 1 });
    expect(
      screen.getByText("Mathematics, Critical Thinking"),
    ).toBeInTheDocument();
  });

  it("learning path: qualifies headings when two steps share a name, keeps both steps", async () => {
    const math = {
      element_id: "2.A.1.e",
      element_name: "Mathematics",
      kind: "skill",
      importance: 4,
      level_required: 4,
    };
    const mathK = {
      element_id: "2.C.4.a",
      element_name: "Mathematics",
      kind: "knowledge",
      importance: 4,
      level_required: 4,
    };
    const crit = {
      element_id: "2.A.2.a",
      element_name: "Critical Thinking",
      kind: "skill",
      importance: 4,
      level_required: 4,
    };
    const career = makeCareer({
      path: null,
      evidence: { ...GAPPED.evidence, gaps: [math, mathK, crit] },
    });
    apiMock.getCareer.mockResolvedValue(career);
    apiMock.getRoutes.mockResolvedValue(makeRoutes());
    apiMock.getOpenings.mockResolvedValue(makeOpenings());
    apiMock.getChatHistory.mockResolvedValue({ messages: [] });
    apiMock.getPath.mockResolvedValue([
      { gap: math, minutes: null, courses: [] },
      { gap: mathK, minutes: null, courses: [] },
      { gap: crit, minutes: null, courses: [] },
    ]);
    const client = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    });
    render(
      <QueryClientProvider client={client}>
        <CareerDetailPage />
      </QueryClientProvider>,
    );
    expect(
      await screen.findByRole("heading", {
        level: 3,
        name: "Mathematics (skill)",
      }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("heading", {
        level: 3,
        name: "Mathematics (knowledge)",
      }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("heading", { level: 3, name: "Critical Thinking" }),
    ).toBeInTheDocument();
  });

  it("the open Vantage panel clears the safe-area insets", async () => {
    renderPage();
    const user = userEvent.setup();
    await user.click(
      await screen.findByRole("button", { name: /Ask Vantage about/ }),
    );
    const panel = screen
      .getByRole("button", { name: "Close Vantage" })
      .closest("div.fixed");
    expect(panel?.className).toContain("env(safe-area-inset-bottom)");
    expect(panel?.className).toContain("env(safe-area-inset-right)");
  });

  it("Routes is collapsed when the career is not gated; Find openings is collapsed", async () => {
    renderPage();
    await screen.findByRole("heading", { level: 1 });
    expect(screen.getByRole("button", { name: "Routes in" })).toHaveAttribute(
      "aria-expanded",
      "false",
    );
    expect(
      screen.getByRole("button", { name: "Find openings" }),
    ).toHaveAttribute("aria-expanded", "false");
  });

  it("a gated career renders Routes open with the reason line", async () => {
    renderPage(
      makeCareer({
        tier: "stretch",
        routes_open: true,
        routes_reason: {
          needed_bucket: "a bachelor's degree",
          your_level: "a diploma",
        },
      }),
    );
    const toggle = await screen.findByRole("button", { name: "Routes in" });
    expect(toggle).toHaveAttribute("aria-expanded", "true");
    const region = await screen.findByRole("region", { name: "Routes in" });
    expect(
      within(region).getByText(
        "This usually needs a bachelor's degree; you've told us a diploma.",
      ),
    ).toBeInTheDocument();
    expect(await within(region).findByText(/^Usually:/)).toBeInTheDocument();
  });

  it("works with a result stored before routes_open existed", async () => {
    const { routes_open: _o, routes_reason: _r, ...old } = makeCareer();
    renderPage(old as CareerResult);
    expect(
      await screen.findByRole("button", { name: "Routes in" }),
    ).toHaveAttribute("aria-expanded", "false");
  });

  it("Vantage on this page sends the career's code (R4)", async () => {
    apiMock.sendChatMessage.mockResolvedValue({});
    renderPage();
    const user = userEvent.setup();
    await user.click(
      await screen.findByRole("button", {
        name: /Ask Vantage about Data Scientists/,
      }),
    );
    await user.type(
      await screen.findByRole("textbox"),
      "How do people get in?",
    );
    await user.click(screen.getByRole("button", { name: "Send message" }));
    expect(apiMock.sendChatMessage).toHaveBeenCalledWith(
      "rec-1",
      "How do people get in?",
      null,
      "15-2051.00",
    );
  });

  it("says so when the career cannot be loaded", async () => {
    apiMock.getCareer.mockRejectedValue(new Error("Career not found"));
    const client = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    });
    render(
      <QueryClientProvider client={client}>
        <CareerDetailPage />
      </QueryClientProvider>,
    );
    expect(await screen.findByRole("alert")).toHaveTextContent(
      /Could not load this career/,
    );
  });
});

describe("Career detail labels (v2.3.1)", () => {
  const LINE = "Your skills fit; your interests point elsewhere.";
  const withPhysics = makeCareer({
    ...GAPPED,
    evidence: {
      ...GAPPED.evidence,
      transferable: [
        {
          user_skill: "Python",
          element_id: "2.B.3.e",
          element_name: "Programming",
          importance: 4,
        },
        {
          user_skill: "mechanics",
          element_id: "2.C.4.b",
          element_name: "Physics",
          importance: 4,
        },
      ],
    },
  });

  it("labels each transferred element as a skill or a knowledge area", async () => {
    renderPage(withPhysics);
    await screen.findByRole("heading", { name: "Why it fits" });
    expect(screen.getByText("Python").closest("li")).toHaveTextContent(
      "O*NET skill: Programming",
    );
    expect(screen.getByText("mechanics").closest("li")).toHaveTextContent(
      "O*NET knowledge: Physics",
    );
    expect(screen.queryByText(LINE)).toBeNull();
  });

  it("says once why a skills-led career is shown", async () => {
    renderPage({ ...withPhysics, entry: "skills" });
    await screen.findByRole("heading", { name: "Why it fits" });
    expect(screen.getAllByText(LINE)).toHaveLength(1);
  });

  it("leaves out the interest line when flat interests opened the skills door", async () => {
    renderPage({
      ...withPhysics,
      entry: "skills",
      entry_reason: "flat_interests",
    });
    await screen.findByRole("heading", { name: "Why it fits" });
    expect(document.body.textContent).not.toContain("Matches your interest");
  });

  it("keeps the interest line for other careers", async () => {
    renderPage(withPhysics);
    await screen.findByRole("heading", { name: "Why it fits" });
    expect(document.body.textContent).toContain("Matches your interest");
  });

  it("says interests were neutral when flat interests opened the skills door", async () => {
    renderPage({
      ...withPhysics,
      entry: "skills",
      entry_reason: "flat_interests",
    });
    await screen.findByRole("heading", { name: "Why it fits" });
    expect(
      screen.getAllByText(
        "Picked from your skills; your interests were neutral.",
      ),
    ).toHaveLength(1);
    expect(screen.queryByText(LINE)).toBeNull();
  });
});
