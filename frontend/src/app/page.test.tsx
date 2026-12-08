import { render, screen, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { SAMPLE } from "@/lib/sample";
import HomePage from "./page";

function mockMatchMedia(width: number) {
  vi.stubGlobal(
    "matchMedia",
    vi.fn((query: string) => {
      const min = /min-width:\s*(\d+)px/.exec(query);
      return {
        matches: min ? width >= Number(min[1]) : false,
        media: query,
        onchange: null,
        addEventListener: vi.fn(),
        removeEventListener: vi.fn(),
        addListener: vi.fn(),
        removeListener: vi.fn(),
        dispatchEvent: vi.fn(),
      };
    }),
  );
}

beforeEach(() => mockMatchMedia(390));
afterEach(() => vi.unstubAllGlobals());

const follows = (a: Node, b: Node) =>
  Boolean(a.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING);

describe("landing (Persuade)", () => {
  it("offers Start as a link to /profile", () => {
    render(<HomePage />);
    const start = screen.getByRole("link", { name: "Start" });
    expect(start).toHaveAttribute("href", "/profile");
  });

  it("says no account is needed and that the profile is stored anonymously, beside Start", () => {
    render(<HomePage />);
    const note = screen.getByText(/No account needed\./);
    expect(note).toHaveTextContent(
      "Your profile is stored anonymously and deleted after 180 days (365 if you share your results).",
    );
    const start = screen.getByRole("link", { name: "Start" });
    expect(note.parentElement).toBe(start.parentElement);
  });

  it("puts the promise, one sentence and Start first, with no tall hero above them (390x844)", () => {
    const { container } = render(<HomePage />);
    const main = container.querySelector("main")!;
    const h1 = within(main).getByRole("heading", { level: 1 });
    const start = within(main).getByRole("link", { name: "Start" });
    const figure = within(main).getByRole("figure");

    // DOM order: promise, then Start, then the sample chart (which may run past the fold).
    expect(follows(h1, start)).toBe(true);
    expect(follows(start, figure)).toBe(true);

    // Before Start in main: only the promise and one sentence. No image, figure or svg.
    const before = Array.from(main.querySelectorAll("*")).filter(
      (el) => follows(el, start) && !el.contains(start),
    );
    expect(before.filter((el) => /^(img|svg|figure|picture|video)$/i.test(el.tagName))).toEqual([]);
    const texts = before.filter((el) => /^(h1|h2|p)$/i.test(el.tagName));
    expect(texts.map((el) => el.tagName.toLowerCase())).toEqual(["h1", "p"]);

    // No screen-tall hero or big top padding on the way down to Start. Unprefixed
    // classes are the ones that apply at 390 px.
    let el: HTMLElement | null = start;
    while (el && el !== container) {
      expect(el.className).not.toMatch(
        /(?:^|\s)(min-h-screen|h-screen|min-h-\[\d+vh\]|pt-(1[2-9]|[2-9]\d))(?=\s|$)/,
      );
      el = el.parentElement;
    }
  });

  it("labels the sample chart with the sample profile", () => {
    render(<HomePage />);
    const figure = screen.getByRole("figure");
    expect(SAMPLE.label).toMatch(/^Sample profile: \S/);
    expect(within(figure).getByText(SAMPLE.label)).toBeInTheDocument();
  });

  it("names every drawn sample career by tier, brightest first (phones label only Strong stars)", () => {
    render(<HomePage />);
    const list = screen.getByRole("list", { name: /careers in the sample sky/i });
    const shown = SAMPLE.careers
      .filter((c) => c.tier && !c.dismissed && !c.reserve)
      .sort((a, b) => b.fit - a.fit);
    for (const c of shown) expect(within(list).getByText(c.title)).toBeInTheDocument();
    // Reserves are not drawn, so they are not listed either.
    const reserve = SAMPLE.careers.find((c) => c.reserve && !shown.some((s) => s.title === c.title));
    if (reserve) expect(within(list).queryByText(reserve.title)).toBeNull();
    const strong = within(list).getByRole("list", { name: "Strong fit" });
    const titles = within(strong).getAllByRole("listitem").map((li) => li.textContent);
    expect(titles).toEqual(shown.filter((c) => c.tier === "strong").map((c) => c.title));
  });

  it("draws the sample sky from the committed sample result", async () => {
    render(<HomePage />);
    const chart = await screen.findByRole("group", { name: /sample/i });
    const shown = SAMPLE.careers.filter((c) => c.tier && !c.dismissed && !c.reserve);
    expect(chart.querySelectorAll("circle[data-code]")).toHaveLength(shown.length);
    // Rings and families stay labelled.
    expect(within(chart).getAllByText("Strong fit").length).toBeGreaterThan(0);
    expect(chart.querySelector('[data-family="Business and finance"]')).not.toBeNull();
  });

  it("prints no fit values", async () => {
    const { container } = render(<HomePage />);
    await screen.findByRole("group", { name: /sample/i });
    // Fits are 0..1 and never printed; the footer's version (v2.3) is not a fit.
    expect(container.textContent).not.toMatch(/\b0\.\d|%/);
  });
});
