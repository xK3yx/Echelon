/**
 * Geometry for the star chart. Pure functions, no React.
 *
 * Coordinates are SVG user units with the pole at (0, 0): x grows right, y grows
 * down. The chart's viewBox is centred on the pole and is as wide, in user units,
 * as the chart is in CSS pixels (`size`), so 13 units of type is 13 px on screen.
 */
import type { Tier } from "@/lib/types";

export interface Point {
  x: number;
  y: number;
}

/** Axis-aligned box in user units. */
export interface Box {
  x0: number;
  y0: number;
  x1: number;
  y1: number;
}

export function boxesOverlap(a: Box, b: Box): boolean {
  return a.x0 < b.x1 && b.x0 < a.x1 && a.y0 < b.y1 && b.y0 < a.y1;
}

function inside(a: Box, bounds: Box): boolean {
  return a.x0 >= bounds.x0 && a.x1 <= bounds.x1 && a.y0 >= bounds.y0 && a.y1 <= bounds.y1;
}

/**
 * The tier boundaries drawn as rings, as `ring` values. The engine places each
 * tier in a band (backend/app/engine/score.py `_RING_BANDS`: strong 0.0-0.33,
 * stretch 0.34-0.66, wildcard 0.67-1.0); a boundary sits midway between bands,
 * and the outermost is the rim.
 */
export const RING_BOUNDARIES: Record<Tier, number> = {
  strong: 0.335,
  stretch: 0.665,
  wildcard: 1,
};

/**
 * R21: the engine puts the brightest Strong career at ring 0, on the pole where
 * "You" is drawn. The chart maps ring linearly into [POLE, 1] of the radius
 * before calling `polar`, and draws the ring boundaries through the same map.
 */
export const POLE = 0.08;
/** On small charts 8% of the radius is too little: keep the pole marker clear. */
export const POLE_MIN_PX = 13;

/** Plotted distance from the pole, in user units, of an engine `ring` value. */
export function plotRadius(ring: number, R: number): number {
  const inner = Math.min(R, Math.max(POLE * R, POLE_MIN_PX));
  return inner + (R - inner) * ring;
}

/** ring 0..1 from the pole; angle in degrees, 0 at 12 o'clock, clockwise. */
export function polar(ring: number, angleDeg: number, R: number): Point {
  const t = (angleDeg * Math.PI) / 180;
  return { x: ring * R * Math.sin(t), y: -ring * R * Math.cos(t) };
}

/** Where a career's star is drawn: the engine's ring and angle, through the pole map. */
export function starPoint(ring: number, angleDeg: number, R: number): Point {
  return polar(plotRadius(ring, R) / R, angleDeg, R);
}

function unit(fit: number, minFit: number, maxFit: number): number {
  if (maxFit <= minFit) return 1;
  return Math.min(1, Math.max(0, (fit - minFit) / (maxFit - minFit)));
}

export const STAR_R_MIN = 2.5;
export const STAR_R_MAX = 7;

/** Star radius, linear in fit, 2.5 to 7 px. */
export function starRadius(fit: number, minFit: number, maxFit: number): number {
  return STAR_R_MIN + (STAR_R_MAX - STAR_R_MIN) * unit(fit, minFit, maxFit);
}

/** Star brightness, linear in fit, never below 0.45. */
export function starOpacity(fit: number, minFit: number, maxFit: number): number {
  return 0.45 + 0.55 * unit(fit, minFit, maxFit);
}

// ── Type metrics (estimates: jsdom and SSR cannot measure text) ─────────────
// Over-estimating width is safe: it only spaces labels a little further apart.

/** Star labels and "You": Hanken Grotesk 13 px. */
export const LABEL_FONT = 13;
const LABEL_CHAR = 0.52 * LABEL_FONT;
const LABEL_LINE = LABEL_FONT + 4;
/** Family names: EB Garamond uppercase 12 px, 0.1em tracking (capitals plus tracking run wider
 * than the old small caps, so the width estimate per character is larger). */
export const RIM_FONT = 12;
const RIM_CHAR = 0.8 * RIM_FONT;
export const RIM_LINE = RIM_FONT + 2;
const RIM_GAP = 12;
/** Least space kept between two family names. */
const RIM_CLEAR = 4;
/** Ring names: EB Garamond italic 13 px. */
export const RING_FONT = 13;
const RING_CHAR = 0.5 * RING_FONT;
const PAD = 6;

/**
 * R22: the phone label policy (only the focused and Strong stars labelled) follows
 * the layout, below a 768 px viewport. The chart takes it as a prop; when the prop
 * is omitted it falls back to comparing the chart's own width with this.
 */
export const COMPACT_BELOW = 768;
/** Below this chart width family names wrap tighter and ring names stay on the vertical axis. */
export const NARROW_BELOW = 640;

/** Split a family name for the rim: before " and ", then greedy to `max` chars. */
export function wrapFamily(name: string, max: number): string[] {
  const i = name.indexOf(" and ");
  const parts = i > 0 ? [name.slice(0, i), name.slice(i + 1)] : [name];
  const lines: string[] = [];
  for (const part of parts) {
    let line = "";
    for (const word of part.split(" ")) {
      if (line && (line + " " + word).length > max) {
        lines.push(line);
        line = word;
      } else line = line ? `${line} ${word}` : word;
    }
    if (line) lines.push(line);
  }
  return lines;
}

export interface RimLabel {
  family: string;
  lines: string[];
  /** x of the text anchor and the first line's baseline. */
  x: number;
  y: number;
  anchor: "start" | "end";
  box: Box;
}

export interface RingLabel {
  tier: Tier;
  /** Plotted radius of the boundary ring. */
  r: number;
  x: number;
  y: number;
  anchor: "start" | "end";
  box: Box;
}

const RING_NAME: Record<Tier, string> = { strong: "Strong fit", stretch: "Stretch", wildcard: "Wildcard" };

/** A cardinal sector line the ring names can sit beside. */
export type Axis = 0 | 90 | 180 | 270;

/**
 * The cardinal axis with the fewest stars within 20 degrees of it, so the ring
 * names are not drawn under stars. Prefers 12 o'clock, then 6, 3 and 9. With
 * `sideways` false (phones: a band is narrower than "Strong fit") only 12 and 6.
 */
export function quietAxis(angles: number[], sideways = true): Axis {
  const axes: Axis[] = sideways ? [0, 180, 90, 270] : [0, 180];
  const near = (axis: number) =>
    angles.filter((a) => {
      const d = Math.abs((((a - axis) % 360) + 540) % 360 - 180);
      return d < 20;
    }).length;
  let best = axes[0];
  for (const a of axes) if (near(a) < near(best)) best = a;
  return best;
}

export interface ChartLayout {
  width: number;
  height: number;
  /** Rim radius in user units. */
  R: number;
  /** Narrow chart: family names wrapped tighter (a geometry matter, not the label policy). */
  narrow: boolean;
  /** viewBox "x y w h", centred on the pole. */
  viewBox: string;
  /** Where labels may go (the viewBox, inset). */
  bounds: Box;
  rim: RimLabel[];
  rings: RingLabel[];
  /** Fixed things star labels must not cover: rim and ring labels, the pole marker. */
  obstacles: Box[];
}

const TIERS: Tier[] = ["strong", "stretch", "wildcard"];

/**
 * Size the chart for a width in px: the largest rim radius that keeps every
 * family name (wrapped on the rim at its sector's middle) inside the width.
 */
export function chartLayout(
  size: number,
  families: readonly string[],
  ringAxis: Axis = 0,
): ChartLayout {
  const narrow = size < NARROW_BELOW;
  const half = size / 2;
  const n = families.length || 8;
  const sector = 360 / n;
  const wrapped = families.map((f) => wrapFamily(f, narrow ? 11 : 18));
  const dims = wrapped.map((lines) => ({
    w: Math.max(...lines.map((l) => l.length)) * RIM_CHAR,
    h: lines.length * RIM_LINE,
  }));
  const trig = families.map((_, i) => {
    const t = (((i + 0.5) * sector) * Math.PI) / 180;
    return { s: Math.sin(t), c: Math.cos(t) };
  });

  // Each label's outer x edge is (R + gap)|s| + (|s|/2 + 1/2)w: solve for R.
  let R = Infinity;
  trig.forEach(({ s }, i) => {
    const a = Math.abs(s);
    if (a < 1e-6) return;
    R = Math.min(R, (half - PAD - (a / 2 + 0.5) * dims[i].w) / a - RIM_GAP);
  });
  R = Math.floor(Math.max(40, Math.min(R, half - PAD - RIM_GAP)));

  const rim: RimLabel[] = families.map((family, i) => {
    const { s, c } = trig[i];
    const { w, h } = dims[i];
    const px = (R + RIM_GAP) * s;
    const py = -(R + RIM_GAP) * c;
    // Slide the block outward along its angle so it hugs the rim without crossing it.
    const cx = px + (s * w) / 2;
    const cy = py - (c * h) / 2;
    const box = { x0: cx - w / 2, x1: cx + w / 2, y0: cy - h / 2, y1: cy + h / 2 };
    const anchor = s >= 0 ? "start" : "end";
    return {
      family,
      lines: wrapped[i],
      x: anchor === "start" ? box.x0 : box.x1,
      y: box.y0 + RIM_FONT * 0.8,
      anchor,
      box,
    };
  });

  // Neighbouring names can still touch (the width is an estimate). Push the one further from the
  // horizontal axis outward until they clear each other by RIM_CLEAR; the viewBox grows to fit.
  for (let pass = 0; pass < 8; pass++) {
    let moved = false;
    for (let i = 0; i < rim.length; i++)
      for (let j = i + 1; j < rim.length; j++) {
        const a = rim[i].box;
        const b = rim[j].box;
        const apart =
          a.x1 + RIM_CLEAR <= b.x0 || b.x1 + RIM_CLEAR <= a.x0 ||
          a.y1 + RIM_CLEAR <= b.y0 || b.y1 + RIM_CLEAR <= a.y0;
        if (apart) continue;
        const mover = Math.abs(a.y0 + a.y1) >= Math.abs(b.y0 + b.y1) ? rim[i] : rim[j];
        const other = mover === rim[i] ? b : a;
        const m = mover.box;
        const up = m.y0 + m.y1 < 0;
        const dy = up ? m.y1 + RIM_CLEAR - other.y0 : other.y1 + RIM_CLEAR - m.y0;
        const shift = up ? -dy : dy;
        m.y0 += shift;
        m.y1 += shift;
        mover.y += shift;
        moved = true;
      }
    if (!moved) break;
  }

  const halfH = Math.ceil(
    Math.max(R + PAD + 2, ...rim.map((r) => Math.max(-r.box.y0, r.box.y1) + PAD)),
  );
  const height = halfH * 2;

  const rings: RingLabel[] = TIERS.map((tier) => {
    const r = plotRadius(RING_BOUNDARIES[tier], R);
    const w = RING_NAME[tier].length * RING_CHAR;
    // Just inside its ring, beside the chosen axis line: it names the band it closes.
    let x: number;
    let y: number;
    let anchor: "start" | "end" = "start";
    if (ringAxis === 0) [x, y] = [5, -r + RING_FONT + 2];
    else if (ringAxis === 180) [x, y] = [5, r - 6];
    else if (ringAxis === 90) [x, y, anchor] = [r - 6, -5, "end"];
    else [x, y] = [-r + 6, -5];
    const x0 = anchor === "start" ? x : x - w;
    return {
      tier,
      r,
      x,
      y,
      anchor,
      box: { x0: x0 - 2, x1: x0 + w + 2, y0: y - RING_FONT * 0.8, y1: y + 4 },
    };
  });

  const bounds = { x0: -half + PAD, x1: half - PAD, y0: -halfH + PAD, y1: halfH - PAD };
  const pole = { x0: -9, x1: 9, y0: -9, y1: 9 };
  return {
    width: size,
    height,
    R,
    narrow,
    viewBox: `${-half} ${-halfH} ${size} ${height}`,
    bounds,
    rim,
    rings,
    obstacles: [...rim.map((r) => r.box), ...rings.map((r) => r.box), pole],
  };
}

// ── Labels ───────────────────────────────────────────────────────────────────

export interface LabelInput {
  code: string;
  title: string;
  x: number;
  y: number;
  /** Star radius. */
  r: number;
  /** Should this star carry a label at all (default true). */
  show?: boolean;
  /** Place this label even if nothing free is found (the focused star). */
  force?: boolean;
}

export interface LabelPlaced extends LabelInput {
  labelSide: "left" | "right";
  /** The text drawn (the title, or a shortened title when space is short). */
  text: string;
  hidden: boolean;
  /** Text anchor x and baseline y. */
  tx: number;
  ty: number;
  box: Box | null;
  /** Nudged far enough from its star to need a hairline back to it. */
  leader: boolean;
  /** Placed by `force` with no free room: it may overlap. */
  forced: boolean;
}

export interface LabelOptions {
  bounds: Box;
  obstacles?: Box[];
  /** Titles longer than this are shortened, but only when the full title finds no room. */
  maxChars?: number;
  /** How many half-line steps a label may move up or down from its star. */
  maxSteps?: number;
}

function shorten(title: string, max: number): string {
  if (title.length <= max) return title;
  const cut = title.slice(0, max - 1);
  const sp = cut.lastIndexOf(" ");
  return `${(sp > max / 2 ? cut.slice(0, sp) : cut).replace(/[ ,;:-]+$/, "")}…`;
}

/**
 * Place each star's label left or right of it (outward: the side away from the
 * 12 o'clock axis first), nudged up or down in half-line steps until it overlaps
 * no other label, no star and no obstacle, and stays inside `bounds`. Stars are
 * placed in the order given, so pass them brightest first. A label that finds no
 * room is hidden, unless `force` is set; the list view names every career.
 */
export function labelLayout(stars: LabelInput[], opts: LabelOptions): LabelPlaced[] {
  const { bounds, obstacles = [], maxChars = 26, maxSteps = 40 } = opts;
  const starBoxes = stars.map((s) => ({
    code: s.code,
    box: { x0: s.x - s.r - 1, x1: s.x + s.r + 1, y0: s.y - s.r - 1, y1: s.y + s.r + 1 },
  }));
  const placed: Box[] = [];
  const gap = 5;
  const step = LABEL_LINE / 2;

  const boxFor = (s: LabelInput, side: "left" | "right", text: string, dy: number): Box => {
    const w = text.length * LABEL_CHAR;
    const cy = s.y + dy;
    const x0 = side === "right" ? s.x + s.r + gap : s.x - s.r - gap - w;
    return { x0, x1: x0 + w, y0: cy - LABEL_LINE / 2, y1: cy + LABEL_LINE / 2 };
  };

  const free = (b: Box, code: string) =>
    inside(b, bounds) &&
    !placed.some((p) => boxesOverlap(b, p)) &&
    !obstacles.some((o) => boxesOverlap(b, o)) &&
    !starBoxes.some((sb) => sb.code !== code && boxesOverlap(b, sb.box));

  return stars.map((s) => {
    const pref: "left" | "right" = s.x >= 0 ? "right" : "left";
    const other: "left" | "right" = pref === "right" ? "left" : "right";
    const finish = (
      side: "left" | "right",
      text: string,
      dy: number,
      box: Box,
      forced = false,
    ): LabelPlaced => {
      placed.push(box);
      return {
        ...s,
        labelSide: side,
        text,
        hidden: false,
        tx: side === "right" ? box.x0 : box.x1,
        ty: (box.y0 + box.y1) / 2 + LABEL_FONT * 0.35,
        box,
        leader: Math.abs(dy) > LABEL_LINE * 0.75,
        forced,
      };
    };

    if (s.show !== false) {
      const texts = s.title.length > maxChars ? [s.title, shorten(s.title, maxChars)] : [s.title];
      for (const text of texts) {
        for (let k = 0; k <= maxSteps * 2; k++) {
          // 0, +1, -1, +2, -2 ... half-line steps
          const dy = (k % 2 === 1 ? 1 : -1) * Math.ceil(k / 2) * step;
          for (const side of [pref, other]) {
            const b = boxFor(s, side, text, dy);
            if (free(b, s.code)) return finish(side, text, dy, b);
          }
        }
      }
      if (s.force) {
        const text = shorten(s.title, maxChars);
        const b = boxFor(s, pref, text, 0);
        const w = b.x1 - b.x0;
        const x0 = Math.min(Math.max(b.x0, bounds.x0), bounds.x1 - w);
        const y0 = Math.min(Math.max(b.y0, bounds.y0), bounds.y1 - LABEL_LINE);
        return finish(pref, text, 0, { x0, x1: x0 + w, y0, y1: y0 + LABEL_LINE }, true);
      }
    }
    return { ...s, labelSide: pref, text: s.title, hidden: true, tx: s.x, ty: s.y, box: null, leader: false, forced: false };
  });
}
