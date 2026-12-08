import type { Apprenticeship, Routes, RoutesReason } from "@/lib/types";

// The fixed sentences of "Routes in". Mirrors backend/app/engine/routes.py exactly; nothing
// else may appear in a Routes section that does not come from the data.
export const SOURCE_NOTE = "O*NET, US data";
export const PROGRAMMES_SOURCE = "US programmes";
export const NO_EDUCATION_DATA = "No education data for this career in O*NET.";
export const FOOTER = "Based on US data (O*NET). Degree names and routes differ by country.";
export const LICENCE_NOTE =
  "Many countries require a licence or certificate for this work. Check the rules where you'll work.";
export const APPRENTICESHIP_LINE = "Apprenticeship: paid training while working";
export const APPRENTICESHIP_NOTE =
  "Apprenticeships exist in most countries under local names (for example vocational or TVET programmes).";

/** A share as the person reads it: a whole percent, or "under 1%". */
export function formatShare(share: number): string {
  return share < 1 ? "under 1%" : `${Math.round(share)}%`;
}

/** "Usually: Bachelor's · Master's" (no shares), or null with no education data. */
export function routesHeadline(routes: Routes): string | null {
  if (routes.empty || routes.levels.length === 0) return null;
  return `Usually: ${routes.levels.map((l) => l.bucket).join(" · ")}`;
}

/** Python's `{x:g}` for the small values here: 4 -> "4", 4.5 -> "4.5". */
function g(x: number): string {
  return String(Number(x.toFixed(2)));
}

/** "about 4–5 years in US programmes" (as backend `_format_years`), or null unless both ends
 * of the range are known (R12: O*NET's crosswalk carries no hours today). */
export function apprenticeshipYears(a: Apprenticeship): string | null {
  if (a.years_min == null || a.years_max == null) return null;
  const figure = a.years_min === a.years_max ? g(a.years_min) : `${g(a.years_min)}–${g(a.years_max)}`;
  return `about ${figure} years in US programmes`;
}

/** The gate tie-in line (R11). `needed_bucket` is a phrase with its own article. Mirrors
 * backend `reason_line` in app/engine/routes.py. */
export function reasonLine(reason: RoutesReason): string {
  return `This usually needs ${reason.needed_bucket}; you've told us ${reason.your_level}.`;
}
