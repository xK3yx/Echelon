import { act, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { FAMILIES } from "@/lib/families";
import type { CareerResult } from "@/lib/types";
import { makeCareer } from "@/test/fixtures";
import { StarChart } from "./StarChart";

function mockMatchMedia(reduced: boolean) {
  vi.stubGlobal(
    "matchMedia",
    vi.fn((query: string) => ({
      matches: reduced && query.includes("prefers-reduced-motion"),
      media: query,
      onchange: null,
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
      addListener: vi.fn(),
      removeListener: vi.fn(),
      dispatchEvent: vi.fn(),
    })),
  );
}

afterEach(() => {
  vi.unstubAllGlobals();
});

/** A sky across tiers and families, plus a dismissed career and a reserve. */
function sky(): CareerResult[] {
  return [
    makeCareer({ code: "A", title: "Data Scientists", family: FAMILIES[0], tier: "strong", fit: 0.9, ring: 0, angle: 22.5 }),
    makeCareer({ code: "B", title: "Statisticians", family: FAMILIES[0], tier: "strong", fit: 0.8, ring: 0.33, angle: 30 }),
    makeCareer({ code: "C", title: "Bioengineers", family: FAMILIES[1], tier: "stretch", fit: 0.6, ring: 0.4, angle: 67.5 }),
    makeCareer({ code: "D", title: "Urban Planners", family: FAMILIES[7], tier: "wildcard", fit: 0.4, ring: 0.8, angle: 330 }),
    makeCareer({ code: "E", title: "Electricians", family: FAMILIES[6], tier: null, dismissed: true, fit: 0.7, ring: 0, angle: 0 }),
    makeCareer({ code: "F", title: "Actuaries", family: FAMILIES[5], tier: null, reserve: "stretch", fit: 0.5, ring: 0, angle: 0 }),
  ];
}

const stars = (c: HTMLElement) => Array.from(c.querySelectorAll<SVGCircleElement>("circle[data-code]"));

describe("StarChart", () => {
  it("draws only tiered, non-dismissed, non-reserve careers as aria-hidden circles", () => {
    mockMatchMedia(true);
    const { container } = render(<StarChart careers={sky()} constellations={[]} />);
    const s = stars(container);
    expect(s.map((c) => c.dataset.code).sort()).toEqual(["A", "B", "C", "D"]);
    for (const c of s) expect(c).toHaveAttribute("aria-hidden", "true");
  });

  it("is one focusable group around an SVG image with a per-tier summary, title and desc (R6)", () => {
    mockMatchMedia(true);
    const { container } = render(<StarChart careers={sky()} constellations={[]} />);
    const group = screen.getByRole("group");
    expect(group).toHaveAttribute("tabindex", "0");
    expect(group).toHaveAttribute("aria-roledescription", "star chart");
    const img = screen.getByRole("img");
    expect(img.tagName.toLowerCase()).toBe("svg");
    expect(img.getAttribute("aria-label")).toMatch(/4 careers/);
    expect(img.getAttribute("aria-label")).toMatch(/2 Strong fit, 1 Stretch, 1 Wildcard/);
    expect(container.querySelector("svg > title")).not.toBeNull();
    expect(container.querySelector("svg > desc")).not.toBeNull();
  });

  it("names the sky with the label it is given (a sample on the landing)", () => {
    mockMatchMedia(true);
    const { container } = render(
      <StarChart careers={sky()} constellations={[]} label="Sample sky" />,
    );
    expect(screen.getByRole("group", { name: "Sample sky" })).toBeInTheDocument();
    expect(container.querySelector("svg > title")?.textContent).toBe("Sample sky");
  });

  it("defaults to naming the sky as the person's own", () => {
    mockMatchMedia(true);
    render(<StarChart careers={sky()} constellations={[]} />);
    expect(screen.getByRole("group", { name: "Your sky" })).toBeInTheDocument();
  });

  it("labels the three rings in italic serif and every family on the rim", () => {
    mockMatchMedia(true);
    const { container } = render(<StarChart careers={sky()} constellations={[]} />);
    for (const t of ["Strong fit", "Stretch", "Wildcard"]) {
      const el = Array.from(container.querySelectorAll("text")).find((e) => e.textContent === t);
      expect(el, t).toBeDefined();
      expect(el!.getAttribute("class")).toMatch(/italic/);
      expect(el!.getAttribute("class")).toMatch(/font-serif/);
    }
    const rim = Array.from(container.querySelectorAll("text[data-family]"));
    expect(rim.map((e) => e.getAttribute("data-family"))).toEqual([...FAMILIES]);
    for (const e of rim) {
      expect(e.getAttribute("class")).toMatch(/\buppercase\b/);
      expect(e.getAttribute("letter-spacing")).toBe("0.1em");
      expect((e as SVGElement).style.fontVariantCaps ?? "").toBe("");
    }
    expect(screen.getByText("You")).toBeInTheDocument();
  });

  it("marks the focused star in coral and always shows its label", () => {
    mockMatchMedia(true);
    const { container } = render(
      <StarChart careers={sky()} constellations={[]} focusedCode="D" size={390} />,
    );
    const d = container.querySelector('circle[data-code="D"]')!;
    expect(d.getAttribute("class")).toMatch(/fill-coral/);
    for (const c of stars(container).filter((c) => c.dataset.code !== "D"))
      expect(c.getAttribute("class") ?? "").not.toMatch(/coral/);
    const label = container.querySelector('text[data-label="D"]');
    expect(label).not.toBeNull();
    expect(label!.textContent).toBe("Urban Planners");
    expect(label!.getAttribute("class")).toMatch(/fill-coral/);
  });

  it("on phones labels only the focused and Strong stars; at desktop labels all", () => {
    mockMatchMedia(true);
    const small = render(<StarChart careers={sky()} constellations={[]} focusedCode="C" size={390} />);
    const labelled = (c: HTMLElement) =>
      Array.from(c.querySelectorAll("text[data-label]")).map((e) => e.getAttribute("data-label")).sort();
    expect(labelled(small.container)).toEqual(["A", "B", "C"]);
    small.unmount();
    const big = render(<StarChart careers={sky()} constellations={[]} size={840} />);
    expect(labelled(big.container)).toEqual(["A", "B", "C", "D"]);
  });

  it("follows an explicit compact prop over the chart size (R22)", () => {
    mockMatchMedia(true);
    const labelled = (c: HTMLElement) =>
      Array.from(c.querySelectorAll("text[data-label]")).map((e) => e.getAttribute("data-label")).sort();
    const a = render(<StarChart careers={sky()} constellations={[]} focusedCode="C" size={840} compact />);
    expect(labelled(a.container)).toEqual(["A", "B", "C"]);
    a.unmount();
    const b = render(<StarChart careers={sky()} constellations={[]} focusedCode="C" size={390} compact={false} />);
    expect(labelled(b.container)).toEqual(["A", "B", "C", "D"]);
  });

  it("defaults to the phone label policy below 768 px when compact is omitted (R22)", () => {
    mockMatchMedia(true);
    const labelled = (c: HTMLElement) =>
      Array.from(c.querySelectorAll("text[data-label]")).map((e) => e.getAttribute("data-label")).sort();
    const a = render(<StarChart careers={sky()} constellations={[]} focusedCode="C" size={700} />);
    expect(labelled(a.container)).toEqual(["A", "B", "C"]);
    a.unmount();
    const b = render(<StarChart careers={sky()} constellations={[]} focusedCode="C" size={768} />);
    expect(labelled(b.container)).toEqual(["A", "B", "C", "D"]);
  });

  it("gives the click to the brighter star where hit circles overlap, and to the focused star above all (R23b)", () => {
    mockMatchMedia(true);
    const onFocus = vi.fn();
    const pair = [
      makeCareer({ code: "BRIGHT", title: "Bright", family: FAMILIES[2], tier: "stretch", fit: 0.9, ring: 0.5, angle: 100 }),
      makeCareer({ code: "FAINT", title: "Faint", family: FAMILIES[2], tier: "stretch", fit: 0.3, ring: 0.5, angle: 102 }),
      makeCareer({ code: "MID", title: "Mid", family: FAMILIES[2], tier: "stretch", fit: 0.6, ring: 0.52, angle: 101 }),
    ];
    // The topmost hit circle under a point is the last one painted that contains it.
    const clickAt = (c: HTMLElement, code: string) => {
      const own = c.querySelector(`[data-hit="${code}"]`)!;
      const [x, y] = [Number(own.getAttribute("cx")), Number(own.getAttribute("cy"))];
      const hits = Array.from(c.querySelectorAll("[data-hit]")).filter(
        (h) =>
          Math.hypot(Number(h.getAttribute("cx")) - x, Number(h.getAttribute("cy")) - y) <=
          Number(h.getAttribute("r")),
      );
      fireEvent.click(hits[hits.length - 1]);
    };
    const one = render(<StarChart careers={pair} constellations={[]} focusedCode={null} onFocus={onFocus} size={840} />);
    clickAt(one.container, "FAINT");
    expect(onFocus).toHaveBeenLastCalledWith("BRIGHT");
    one.unmount();
    const two = render(<StarChart careers={pair} constellations={[]} focusedCode="FAINT" onFocus={onFocus} size={840} />);
    clickAt(two.container, "BRIGHT");
    expect(onFocus).toHaveBeenLastCalledWith("FAINT");
  });

  it("ArrowRight steps to the next-brightest star, ArrowLeft back, Home/End to the ends", () => {
    mockMatchMedia(true);
    const onFocus = vi.fn();
    const { rerender } = render(
      <StarChart careers={sky()} constellations={[]} focusedCode="A" onFocus={onFocus} />,
    );
    const group = screen.getByRole("group");
    fireEvent.keyDown(group, { key: "ArrowRight" });
    expect(onFocus).toHaveBeenLastCalledWith("B");
    rerender(<StarChart careers={sky()} constellations={[]} focusedCode="B" onFocus={onFocus} />);
    fireEvent.keyDown(group, { key: "ArrowLeft" });
    expect(onFocus).toHaveBeenLastCalledWith("A");
    fireEvent.keyDown(group, { key: "End" });
    expect(onFocus).toHaveBeenLastCalledWith("D");
    fireEvent.keyDown(group, { key: "Home" });
    expect(onFocus).toHaveBeenLastCalledWith("A");
  });

  it("announces the stepped-to career politely, with tier and family", () => {
    mockMatchMedia(true);
    render(<StarChart careers={sky()} constellations={[]} focusedCode="B" onFocus={() => {}} />);
    fireEvent.keyDown(screen.getByRole("group"), { key: "ArrowRight" });
    const live = screen.getByRole("status");
    expect(live).toHaveAttribute("aria-live", "polite");
    expect(live).toHaveTextContent("Bioengineers, Stretch, Engineering and science");
  });

  it("focuses a star on click", () => {
    mockMatchMedia(true);
    const onFocus = vi.fn();
    const { container } = render(<StarChart careers={sky()} constellations={[]} onFocus={onFocus} />);
    fireEvent.click(container.querySelector('[data-hit="C"]')!);
    expect(onFocus).toHaveBeenCalledWith("C");
  });

  it("draws dashed constellation lines between drawn stars only", () => {
    mockMatchMedia(true);
    const { container } = render(
      <StarChart careers={sky()} constellations={[["A", "B"], ["B", "C"], ["A", "E"]]} />,
    );
    const lines = container.querySelectorAll("line[data-constellation]");
    expect(lines).toHaveLength(2);
    for (const l of lines) expect(l).toHaveAttribute("stroke-dasharray", "3 4");
  });

  it("never prints a number (fit, ring and angle stay off screen)", () => {
    mockMatchMedia(true);
    const { container } = render(<StarChart careers={sky()} constellations={[]} focusedCode="A" />);
    const text = Array.from(container.querySelectorAll("text, title, desc"))
      .map((e) => e.textContent)
      .join(" ");
    const label = screen.getByRole("img").getAttribute("aria-label") ?? "";
    // Counts per tier are allowed in the summary; nothing else numeric is.
    expect(text.replace(/\b\d+ (careers?|Strong fit|Stretch|Wildcard)\b/g, "")).not.toMatch(/\d/);
    expect(label.replace(/\b\d+ (careers?|Strong fit|Stretch|Wildcard)\b/g, "")).not.toMatch(/\d/);
  });

  it("has no animate or transition class under reduced motion", () => {
    mockMatchMedia(true);
    const { container } = render(<StarChart careers={sky()} constellations={[]} focusedCode="A" />);
    expect(container.querySelector('[class*="animate"], [class*="transition"]')).toBeNull();
    expect(container.innerHTML).not.toMatch(/rotate\(-12/);
  });

  it("settles the sky from -12 degrees with a 1.2 s transition when motion is allowed", () => {
    mockMatchMedia(false);
    const { container } = render(<StarChart careers={sky()} constellations={[]} />);
    const sky_ = container.querySelector<SVGGElement>("g[data-sky]")!;
    expect(sky_.getAttribute("class")).toMatch(/transition/);
    expect(sky_.style.transitionDuration).toBe("1200ms");
  });

  it("moves stars to their new places at once on steering under reduced motion (R3)", () => {
    mockMatchMedia(true);
    const careers = sky();
    const { container, rerender } = render(<StarChart careers={careers} constellations={[]} />);
    const before = container.querySelector('circle[data-code="D"]')!.getAttribute("cx");
    const moved = careers.map((c) => (c.code === "D" ? { ...c, angle: 100, ring: 0.5 } : c));
    rerender(<StarChart careers={moved} constellations={[]} />);
    const after = container.querySelector('circle[data-code="D"]')!.getAttribute("cx");
    expect(after).not.toBe(before);
    expect(Number(after)).toBeGreaterThan(0); // 100 degrees is on the right
  });

  it("re-settles over 600 ms when positions change and motion is allowed (R3)", () => {
    vi.useFakeTimers({
      toFake: ["setTimeout", "clearTimeout", "requestAnimationFrame", "cancelAnimationFrame", "performance", "Date"],
    });
    try {
      mockMatchMedia(false);
      const careers = sky();
      const { container, rerender } = render(<StarChart careers={careers} constellations={[]} />);
      const cx = () => Number(container.querySelector('circle[data-code="D"]')!.getAttribute("cx"));
      const start = cx();
      expect(start).toBeLessThan(0); // 330 degrees, left of the axis
      const moved = careers.map((c) => (c.code === "D" ? { ...c, angle: 100 } : c));
      rerender(<StarChart careers={moved} constellations={[]} />);
      act(() => {
        vi.advanceTimersByTime(250);
      });
      const mid = cx();
      expect(mid).toBeGreaterThan(start);
      act(() => {
        vi.advanceTimersByTime(600);
      });
      const end = cx();
      expect(end).toBeGreaterThan(mid);
      act(() => {
        vi.advanceTimersByTime(200);
      });
      expect(cx()).toBe(end);
    } finally {
      vi.useRealTimers();
    }
  });

  it("does not re-settle when only the size changes (R23a)", () => {
    vi.useFakeTimers({
      toFake: ["setTimeout", "clearTimeout", "requestAnimationFrame", "cancelAnimationFrame", "performance", "Date"],
    });
    try {
      mockMatchMedia(false);
      const careers = sky();
      const { container, rerender } = render(<StarChart careers={careers} constellations={[]} size={840} />);
      act(() => {
        vi.advanceTimersByTime(2500);
      });
      const cx = () => Number(container.querySelector('circle[data-code="D"]')!.getAttribute("cx"));
      const before = cx();
      rerender(<StarChart careers={careers} constellations={[]} size={600} />);
      const now = cx();
      expect(now).not.toBe(before);
      act(() => {
        vi.advanceTimersByTime(700);
      });
      expect(cx()).toBe(now);
      // and a fresh array with the same placements is not a change either
      rerender(<StarChart careers={careers.map((c) => ({ ...c }))} constellations={[]} size={600} />);
      expect(cx()).toBe(now);
    } finally {
      vi.useRealTimers();
    }
  });

  it("keeps every star of a one-family sky inside that family's sector, with all 8 names and no overlapping labels", () => {
    mockMatchMedia(true);
    const one = Array.from({ length: 18 }, (_, k) =>
      makeCareer({
        code: `X${k}`,
        title: `Computing career ${String.fromCharCode(65 + k)}`,
        family: FAMILIES[3],
        tier: k < 5 ? "strong" : k < 12 ? "stretch" : "wildcard",
        fit: 1 - k / 20,
        ring: k < 5 ? k * 0.08 : k < 12 ? 0.34 + (k - 5) * 0.045 : 0.67 + (k - 12) * 0.06,
        angle: 135 + 6 + ((45 - 12) * (k % 9)) / 8,
      }),
    );
    const { container } = render(<StarChart careers={one} constellations={[]} size={840} />);
    const s = stars(container);
    expect(s).toHaveLength(18);
    for (const c of s) {
      const x = Number(c.getAttribute("cx"));
      const y = Number(c.getAttribute("cy"));
      const a = ((Math.atan2(x, -y) * 180) / Math.PI + 360) % 360;
      expect(a).toBeGreaterThanOrEqual(135);
      expect(a).toBeLessThanOrEqual(180);
    }
    const rim = container.querySelectorAll("text[data-family]");
    expect(rim).toHaveLength(8);
    const labels = Array.from(container.querySelectorAll<SVGTextElement>("text[data-label]"));
    expect(labels).toHaveLength(18);
    const boxes = labels.map((l) => l.dataset.box!.split(",").map(Number));
    const [vx, vy, vw, vh] = container.querySelector("svg")!.getAttribute("viewBox")!.split(" ").map(Number);
    for (const [x0, y0, x1, y1] of boxes) {
      expect(x0).toBeGreaterThanOrEqual(vx);
      expect(y0).toBeGreaterThanOrEqual(vy);
      expect(x1).toBeLessThanOrEqual(vx + vw);
      expect(y1).toBeLessThanOrEqual(vy + vh);
    }
    for (let i = 0; i < boxes.length; i++)
      for (let j = i + 1; j < boxes.length; j++) {
        const [a0, b0, a1, b1] = boxes[i];
        const [c0, d0, c1, d1] = boxes[j];
        const overlap = a0 < c1 && c0 < a1 && b0 < d1 && d0 < b1;
        expect(overlap, `${labels[i].textContent} / ${labels[j].textContent}`).toBe(false);
      }
  });
});
