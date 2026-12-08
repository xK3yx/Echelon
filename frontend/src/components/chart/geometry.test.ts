import { describe, expect, it } from "vitest";
import { FAMILIES } from "@/lib/families";
import {
  POLE,
  POLE_MIN_PX,
  RING_BOUNDARIES,
  boxesOverlap,
  chartLayout,
  labelLayout,
  plotRadius,
  polar,
  quietAxis,
  starOpacity,
  starRadius,
  type LabelInput,
} from "./geometry";

const R = 300;

describe("polar", () => {
  it("puts ring 0 at the centre for any angle", () => {
    for (const a of [0, 45, 90, 200, 359]) {
      const p = polar(0, a, R);
      expect(p.x).toBeCloseTo(0, 9);
      expect(p.y).toBeCloseTo(0, 9);
    }
  });

  it("puts ring 1 at 90 degrees on the right edge (clockwise from 12 o'clock)", () => {
    const p = polar(1, 90, R);
    expect(p.x).toBeCloseTo(R, 9);
    expect(p.y).toBeCloseTo(0, 9);
  });

  it("puts 0 degrees at 12 o'clock and 180 at 6 o'clock (SVG y grows down)", () => {
    expect(polar(1, 0, R).y).toBeCloseTo(-R, 9);
    expect(polar(1, 0, R).x).toBeCloseTo(0, 9);
    expect(polar(1, 180, R).y).toBeCloseTo(R, 9);
    expect(polar(0.5, 270, R).x).toBeCloseTo(-R / 2, 9);
  });

  it("keeps every angle of a family's sector inside that sector", () => {
    FAMILIES.forEach((_, i) => {
      for (const a of [i * 45 + 6, i * 45 + 22.5, (i + 1) * 45 - 6]) {
        const { x, y } = polar(0.5, a, R);
        const back = ((Math.atan2(x, -y) * 180) / Math.PI + 360) % 360;
        expect(back).toBeGreaterThanOrEqual(i * 45);
        expect(back).toBeLessThanOrEqual((i + 1) * 45);
      }
    });
  });
});

describe("ring boundaries and the pole (R21)", () => {
  it("draws the tier boundaries between the engine's bands", () => {
    expect(RING_BOUNDARIES.strong).toBeCloseTo(0.335, 3);
    expect(RING_BOUNDARIES.stretch).toBeCloseTo(0.665, 3);
    expect(RING_BOUNDARIES.wildcard).toBe(1);
  });

  it("maps ring 0 off the pole and ring 1 onto the rim, linearly", () => {
    expect(POLE).toBe(0.08);
    expect(plotRadius(0, R)).toBeCloseTo(POLE * R, 9);
    expect(plotRadius(1, R)).toBeCloseTo(R, 9);
    expect(plotRadius(0.5, R)).toBeCloseTo(POLE * R + (R - POLE * R) * 0.5, 9);
  });

  it("never lets the pole offset fall under the pixel floor on small charts", () => {
    expect(plotRadius(0, 90)).toBeGreaterThanOrEqual(POLE_MIN_PX);
    expect(plotRadius(1, 90)).toBeCloseTo(90, 9);
  });
});

describe("starRadius and starOpacity", () => {
  it("is linear in fit from 2.5 to 7 px", () => {
    expect(starRadius(0.2, 0.2, 0.8)).toBeCloseTo(2.5, 9);
    expect(starRadius(0.8, 0.2, 0.8)).toBeCloseTo(7, 9);
    expect(starRadius(0.5, 0.2, 0.8)).toBeCloseTo(4.75, 9);
  });

  it("draws every star at full size when all fits are equal, and clamps", () => {
    expect(starRadius(0.5, 0.5, 0.5)).toBe(7);
    expect(starRadius(2, 0, 1)).toBe(7);
    expect(starRadius(-1, 0, 1)).toBe(2.5);
  });

  it("never lets brightness drop below 0.45", () => {
    expect(starOpacity(0.2, 0.2, 0.8)).toBeCloseTo(0.45, 9);
    expect(starOpacity(0.8, 0.2, 0.8)).toBeCloseTo(1, 9);
  });
});

describe("chartLayout", () => {
  for (const size of [360, 390, 560, 720, 840, 960]) {
    it(`keeps all 8 family names inside the viewBox at ${size} px`, () => {
      const L = chartLayout(size, FAMILIES);
      expect(L.rim).toHaveLength(8);
      for (const r of L.rim) {
        expect(r.box.x0).toBeGreaterThanOrEqual(L.bounds.x0);
        expect(r.box.x1).toBeLessThanOrEqual(L.bounds.x1);
        expect(r.box.y0).toBeGreaterThanOrEqual(L.bounds.y0);
        expect(r.box.y1).toBeLessThanOrEqual(L.bounds.y1);
      }
      for (let i = 0; i < L.rim.length; i++)
        for (let j = i + 1; j < L.rim.length; j++)
          expect(boxesOverlap(L.rim[i].box, L.rim[j].box)).toBe(false);
      expect(L.width).toBe(size);
      expect(L.R).toBeGreaterThan(60);
    });
  }

  for (const size of [360, 390, 768, 1280]) {
    it(`keeps rim label boxes apart (4 px apart) at ${size} px`, () => {
      const L = chartLayout(size, FAMILIES);
      const pad = (b: typeof L.rim[number]["box"], d: number) => ({
        x0: b.x0 - d,
        x1: b.x1 + d,
        y0: b.y0 - d,
        y1: b.y1 + d,
      });
      for (let i = 0; i < L.rim.length; i++)
        for (let j = i + 1; j < L.rim.length; j++)
          expect(
            boxesOverlap(pad(L.rim[i].box, 2), pad(L.rim[j].box, 2)),
            `${L.rim[i].family} / ${L.rim[j].family}`,
          ).toBe(false);
    });
  }

  it("wraps family names tighter on charts narrower than 640 px", () => {
    expect(chartLayout(390, FAMILIES).narrow).toBe(true);
    expect(chartLayout(840, FAMILIES).narrow).toBe(false);
    expect(chartLayout(390, FAMILIES).rim.some((r) => r.lines.length > 2)).toBe(true);
  });
});

/** A crowded sky: n stars all in family 0, spread over its arc and all rings. */
function crowd(n: number, size = 840): { stars: LabelInput[]; L: ReturnType<typeof chartLayout> } {
  const L = chartLayout(size, FAMILIES);
  const stars: LabelInput[] = Array.from({ length: n }, (_, k) => {
    const angle = 6 + ((45 - 12) * k) / Math.max(1, n - 1);
    const ring = (k % 7) / 6;
    const { x, y } = polar(plotRadius(ring, L.R) / L.R, angle, L.R);
    return { code: `c${k}`, title: `Career number ${"x".repeat(k % 9)} title`, x, y, r: 5 };
  });
  return { stars, L };
}

describe("labelLayout", () => {
  it("puts labels outward: right of the axis on the right, left on the left", () => {
    const L = chartLayout(840, FAMILIES);
    const out = labelLayout(
      [
        { code: "a", title: "Right star", x: 120, y: -40, r: 5 },
        { code: "b", title: "Left star", x: -120, y: 60, r: 5 },
      ],
      { bounds: L.bounds },
    );
    expect(out[0].labelSide).toBe("right");
    expect(out[1].labelSide).toBe("left");
    expect(out[0].box!.x0).toBeGreaterThan(120);
    expect(out[1].box!.x1).toBeLessThan(-120);
  });

  it("nudges labels in a crowded single sector so none overlap and all stay in the viewBox", () => {
    for (const size of [840, 390]) {
      const { stars, L } = crowd(20, size);
      const out = labelLayout(stars, { bounds: L.bounds, obstacles: L.obstacles });
      const shown = out.filter((s) => !s.hidden);
      expect(shown.length).toBeGreaterThan(0);
      for (const s of shown) {
        expect(s.box!.x0).toBeGreaterThanOrEqual(L.bounds.x0);
        expect(s.box!.x1).toBeLessThanOrEqual(L.bounds.x1);
        expect(s.box!.y0).toBeGreaterThanOrEqual(L.bounds.y0);
        expect(s.box!.y1).toBeLessThanOrEqual(L.bounds.y1);
        for (const o of L.obstacles) expect(boxesOverlap(s.box!, o)).toBe(false);
      }
      for (let i = 0; i < shown.length; i++)
        for (let j = i + 1; j < shown.length; j++)
          expect(boxesOverlap(shown[i].box!, shown[j].box!)).toBe(false);
    }
  });

  it("labels every star of a crowded sector at desktop size", () => {
    const { stars, L } = crowd(20, 840);
    const out = labelLayout(stars, { bounds: L.bounds, obstacles: L.obstacles });
    expect(out.filter((s) => s.hidden)).toEqual([]);
  });

  it("only labels the stars asked for, and always places a forced label", () => {
    const { stars, L } = crowd(12, 390);
    const out = labelLayout(
      stars.map((s, i) => ({ ...s, show: i === 11, force: i === 11 })),
      { bounds: L.bounds, obstacles: L.obstacles },
    );
    expect(out.filter((s) => !s.hidden).map((s) => s.code)).toEqual(["c11"]);
  });
});

describe("ring names", () => {
  it("go on the 12 o'clock axis unless stars crowd it, then on the quietest cardinal axis", () => {
    expect(quietAxis([])).toBe(0);
    expect(quietAxis([100, 200, 250])).toBe(0);
    expect(quietAxis([8, 12, 350, 355, 170, 190])).toBe(90);
    expect(quietAxis([8, 12, 350, 355, 80, 100, 170, 190])).toBe(270);
  });

  it("stay on the vertical axis on phones, where a band is narrower than a ring name", () => {
    expect(quietAxis([8, 12, 350, 355, 170, 190, 175], false)).toBe(180);
    expect(quietAxis([8, 12, 350, 355, 170], false)).toBe(180);
    expect(quietAxis([8, 170, 175, 190], false)).toBe(0);
  });

  it("sit just inside their ring on the chosen axis, inside the viewBox", () => {
    for (const axis of [0, 90, 180, 270] as const) {
      const L = chartLayout(840, FAMILIES, axis);
      for (const ring of L.rings) {
        expect(L.obstacles).toContainEqual(ring.box);
        const cx = (ring.box.x0 + ring.box.x1) / 2;
        const cy = (ring.box.y0 + ring.box.y1) / 2;
        expect(Math.hypot(cx, cy)).toBeLessThan(ring.r);
        expect(Math.hypot(cx, cy)).toBeGreaterThan(ring.r - 60);
      }
    }
  });
});
