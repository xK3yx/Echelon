import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeAll, beforeEach, describe, expect, it, vi } from "vitest";

import type { Questionnaire } from "@/lib/types";

// ── Mocks: the router, the API and the tour (react-joyride does not run in jsdom) ──

const nav = vi.hoisted(() => ({ push: vi.fn() }));
vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: nav.push, replace: vi.fn() }),
}));

const apiMock = vi.hoisted(() => ({
  getQuestionnaire: vi.fn(),
  createProfile: vi.fn(),
  createRecommendation: vi.fn(),
  parseResume: vi.fn(),
}));
vi.mock("@/lib/api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/lib/api")>()),
  api: apiMock,
}));

vi.mock("next/dynamic", () => ({ default: () => () => null }));

import ProfilePage from "@/app/profile/page";
import { TOUR_STEPS } from "@/components/OnboardingTour";

// O*NET work-style ids contain dots; react-hook-form must not read them as nested paths.
const QUESTIONNAIRE: Questionnaire = {
  source: "direct",
  items: [],
  work_styles: [
    { id: "1.D.1.a", name: "Achievement/Effort" },
    { id: "1.D.2.c", name: "Cooperation" },
  ],
};

beforeAll(() => {
  // Radix Slider measures its thumb.
  globalThis.ResizeObserver ??= class {
    observe() {}
    unobserve() {}
    disconnect() {}
  } as unknown as typeof ResizeObserver;
});

beforeEach(() => {
  apiMock.getQuestionnaire.mockResolvedValue(QUESTIONNAIRE);
  apiMock.createProfile.mockResolvedValue({ id: "prof-1" });
  apiMock.createRecommendation.mockResolvedValue({ id: "rec-1" });
});
afterEach(() => vi.clearAllMocks());

function renderPage() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <ProfilePage />
    </QueryClientProvider>,
  );
}

const sky = () => screen.getByRole("img", { name: /steps done/ });
const next = () => screen.getByRole("button", { name: "Next" });

describe("profile flow (R8: three steps, every input kept)", () => {
  it("step 1 holds skills, the resume upload and education", async () => {
    renderPage();
    expect(screen.getByText("Step 1 of 3")).toBeInTheDocument();
    expect(
      screen.getByRole("heading", { level: 1, name: "Skills or resume, and education" }),
    ).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Upload resume file" })).toBeInTheDocument();
    expect(screen.getByLabelText("Your skills")).toBeInTheDocument();
    expect(screen.getByRole("radiogroup", { name: "Highest level of education" })).toBeInTheDocument();
  });

  it("steps through interests and work style, then submits the same payload with dotted ids", async () => {
    const user = userEvent.setup();
    renderPage();

    await user.type(screen.getByLabelText("Your skills"), "Underwater welding");
    await user.click(screen.getByRole("radio", { name: "Master's Degree" }));
    await user.click(next());

    expect(await screen.findByText("Step 2 of 3")).toBeInTheDocument();
    // A new step starts at its name: focus moves there.
    expect(screen.getByRole("heading", { level: 1, name: "Interests" })).toHaveFocus();
    await user.click(next());

    expect(await screen.findByText("Step 3 of 3")).toBeInTheDocument();
    expect(screen.getByRole("heading", { level: 1, name: "Work style" })).toBeInTheDocument();
    expect(screen.getByRole("slider", { name: /Cooperation/ })).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "See my results" }));

    await waitFor(() => expect(apiMock.createProfile).toHaveBeenCalledTimes(1));
    expect(apiMock.createProfile).toHaveBeenCalledWith({
      skills: ["Underwater welding"],
      work_styles: { "1.D.1.a": 3, "1.D.2.c": 3 },
      education_level: "masters",
      riasec_direct: { R: 4, I: 4, A: 4, S: 4, E: 4, C: 4 },
    });
    await waitFor(() => expect(nav.push).toHaveBeenCalledWith("/results/rec-1"));
  });

  it("Back returns to the previous step with its answers", async () => {
    const user = userEvent.setup();
    renderPage();
    await user.click(screen.getByRole("radio", { name: "Doctorate / PhD" }));
    await user.click(next());
    await user.click(await screen.findByRole("button", { name: "Back" }));
    expect(screen.getByText("Step 1 of 3")).toBeInTheDocument();
    expect(screen.getByRole("radio", { name: "Doctorate / PhD" })).toBeChecked();
  });
});

describe("the forming sky", () => {
  it("adds one star per completed step, labelled as a whole, its stars hidden", async () => {
    const user = userEvent.setup();
    const { container } = renderPage();
    expect(sky()).toHaveAccessibleName("Your sky is forming: 0 of 3 steps done");
    const stars = container.querySelectorAll("[data-sky-star]");
    expect(stars).toHaveLength(3);
    stars.forEach((s) => expect(s.closest("[aria-hidden='true']")).not.toBeNull());
    expect(container.querySelectorAll("[data-sky-star][data-lit='true']")).toHaveLength(0);

    await user.click(next());
    expect(await screen.findByText("Step 2 of 3")).toBeInTheDocument();
    expect(sky()).toHaveAccessibleName("Your sky is forming: 1 of 3 steps done");
    expect(container.querySelectorAll("[data-sky-star][data-lit='true']")).toHaveLength(1);
  });

  it("fades its stars only when motion is allowed", () => {
    const { container } = renderPage();
    const star = container.querySelector("[data-sky-star]") as Element;
    const cls = star.getAttribute("class") ?? "";
    expect(cls).toMatch(/motion-safe:transition-opacity/);
    expect(cls).not.toMatch(/(^|\s)transition/);
  });
});

describe("onboarding tour", () => {
  it("covers every step, and each of its targets is on that step's page", async () => {
    const user = userEvent.setup();
    const { container } = renderPage();
    expect(Object.keys(TOUR_STEPS).map(Number).sort()).toEqual([0, 1, 2]);
    for (const step of [0, 1, 2]) {
      expect(await screen.findByText(`Step ${step + 1} of 3`)).toBeInTheDocument();
      for (const t of TOUR_STEPS[step]) {
        if (typeof t.target === "string" && t.target !== "body") {
          expect(container.querySelector(t.target), `${t.target} on step ${step + 1}`).not.toBeNull();
        }
      }
      if (step < 2) await user.click(next());
    }
    // The intro names all three steps.
    const intro = TOUR_STEPS[0].map((s) => String(s.content)).join(" ");
    expect(intro).toMatch(/three steps/i);
    expect(within(container).queryByText(/four steps/i)).toBeNull();
  });
});

describe("waiting screen", () => {
  afterEach(() => vi.useRealTimers());

  it("says after 15 seconds that it is still working", async () => {
    apiMock.createRecommendation.mockReturnValue(new Promise(() => {}));
    vi.useFakeTimers({ shouldAdvanceTime: true });
    const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime });
    renderPage();
    await user.type(screen.getByLabelText("Your skills"), "Welding");
    await user.click(next());
    await screen.findByText("Step 2 of 3");
    await user.click(next());
    await screen.findByText("Step 3 of 3");
    await user.click(screen.getByRole("button", { name: "See my results" }));

    const waiting = await screen.findByRole("status");
    expect(waiting).toHaveTextContent("This usually takes about 15 seconds.");
    expect(waiting).not.toHaveTextContent("Still working");
    await act(() => vi.advanceTimersByTimeAsync(15_000));
    expect(waiting).toHaveTextContent(
      "Still working. The free AI service is busy, so this is taking longer than usual.",
    );
  });
});
