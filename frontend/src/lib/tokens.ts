/** The one fixed night palette. No light mode. Tailwind reads this too. */
export const TOKENS = {
  /** Page ground. */
  ground: "#0e1f3a",
  /** Evidence panel, sticky bars, popovers. */
  panel: "#0b1930",
  /** 1 px hairlines. Decorative only, never the sole boundary of a control. */
  rule: "#2a3d5e",
  /** Ring strokes and constellation lines. Decorative, always labelled. */
  ringline: "#3c5278",
  /** Control outlines (WCAG 1.4.11, 3:1 against ground and panel). */
  edge: "#5b6e8f",
  /** Secondary text. */
  ink2: "#aab6c8",
  /** Reading text. */
  ink: "#dce3ec",
  /** Headings, titles, strongest stars. */
  white: "#ffffff",
  /** The career in focus and the person's own steering action only. */
  coral: "#ff8a70",
} as const;

function channel(v: number): number {
  const c = v / 255;
  return c <= 0.03928 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4);
}

/** WCAG 2.x relative luminance of a #rrggbb colour. */
export function luminance(hex: string): number {
  const h = hex.replace("#", "");
  const r = parseInt(h.slice(0, 2), 16);
  const g = parseInt(h.slice(2, 4), 16);
  const b = parseInt(h.slice(4, 6), 16);
  return 0.2126 * channel(r) + 0.7152 * channel(g) + 0.0722 * channel(b);
}

/** WCAG contrast ratio between two #rrggbb colours, 1 to 21. */
export function contrast(a: string, b: string): number {
  const la = luminance(a);
  const lb = luminance(b);
  const [hi, lo] = la >= lb ? [la, lb] : [lb, la];
  return (hi + 0.05) / (lo + 0.05);
}
