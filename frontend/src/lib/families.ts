import type { Tier } from "@/lib/types";

/**
 * The eight career families, in sector order. Family i owns the chart sector
 * [i * 45°, (i + 1) * 45°], 0° at 12 o'clock, clockwise. Mirrors
 * backend/app/engine/families.py FAMILIES; the order is the engine's contract.
 */
export const FAMILIES = [
  "Computing and maths",
  "Engineering and science",
  "Health",
  "Education and social",
  "Arts, design and media",
  "Business and finance",
  "Trades, services and technical",
  "Public service and law",
] as const;

/** Tier names as the person reads them (always set in italic serif). */
export const TIER_LABEL: Record<Tier, string> = {
  strong: "Strong fit",
  stretch: "Stretch",
  wildcard: "Wildcard",
};

export const TIER_ORDER: readonly Tier[] = ["strong", "stretch", "wildcard"];
