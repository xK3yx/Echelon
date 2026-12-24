import { TIER_ORDER } from "@/lib/families";
import type { CareerResult, ResultsV2, Tier } from "@/lib/types";

const BASIC_NOTE =
  "Basic skills such as reading, speaking and critical thinking are not listed.";

/** Basic skills are never listed as gaps, so an empty list says so. */
export const NO_GAPS = `No gaps found in the O*NET data. ${BASIC_NOTE}`;
export const NO_PATH = `No gaps to close for this career, so there is no path to show. ${BASIC_NOTE}`;

/** RIASEC codes as the person read them in the profile flow. */
export const INTEREST_NAME: Record<string, string> = {
  R: "Realistic",
  I: "Investigative",
  A: "Artistic",
  S: "Social",
  E: "Enterprising",
  C: "Conventional",
};

/** A stored result made by the O*NET engine (version 2); older results cannot be shown. */
export function isV2(result: unknown): result is ResultsV2 {
  return (
    typeof result === "object" &&
    result !== null &&
    (result as { version?: number }).version === 2
  );
}

/** Careers drawn on the chart: tiered, not dismissed, not a reserve. */
export function isShown(c: CareerResult): boolean {
  return c.tier !== null && !c.dismissed && !c.reserve;
}

const byFit = (a: CareerResult, b: CareerResult) =>
  b.fit - a.fit || a.code.localeCompare(b.code);

/** The stepping order: tier by tier (Strong, Stretch, Wildcard), brightest first in each. */
export function stepOrder(careers: CareerResult[]): CareerResult[] {
  const shown = careers.filter(isShown);
  return TIER_ORDER.flatMap((t) =>
    shown.filter((c) => c.tier === t).sort(byFit),
  );
}

/** Shown careers of one tier, brightest first. */
export function tierCareers(
  careers: CareerResult[],
  tier: Tier,
): CareerResult[] {
  return careers.filter((c) => isShown(c) && c.tier === tier).sort(byFit);
}

/** "More" reserves of a tier (passed its rules, cut by its cap), brightest first. */
export function reserveCareers(
  careers: CareerResult[],
  tier: "stretch" | "wildcard",
): CareerResult[] {
  return careers
    .filter((c) => !c.dismissed && !c.tier && c.reserve === tier)
    .sort(byFit);
}

/** Shown on a skills-led career, so its place in Stretch is not a puzzle. */
export const SKILLS_LED_LINE =
  "Your skills fit; your interests point elsewhere.";
export const FLAT_INTERESTS_LINE =
  "Picked from your skills; your interests were neutral.";

/** The line for a skills-led career, by why the skills door opened; null for any other career. */
export function entryLine(
  career: Pick<CareerResult, "entry" | "entry_reason">,
): string | null {
  if (career.entry !== "skills") return null;
  return career.entry_reason === "flat_interests"
    ? FLAT_INTERESTS_LINE
    : SKILLS_LED_LINE;
}

/** What O*NET calls an element: 2.C.* are knowledge areas, 2.A.* and 2.B.* are skills. */
export function onetKind(elementId: string): "skill" | "knowledge" {
  return elementId.startsWith("2.C.") ? "knowledge" : "skill";
}

/** "O*NET skill: a, b · O*NET knowledge: c", each name once, at most `limit` names. */
export function onetSummary(c: CareerResult, limit: number): string {
  const named = new Map(
    c.evidence.transferable.map((t) => [
      `${onetKind(t.element_id)}:${t.element_name}`,
      t,
    ]),
  );
  const picked = Array.from(named.values()).slice(0, limit);
  return (["skill", "knowledge"] as const)
    .map((kind) => {
      const names = picked.filter((t) => onetKind(t.element_id) === kind);
      return names.length
        ? `O*NET ${kind}: ${names.map((t) => t.element_name).join(", ")}`
        : "";
    })
    .filter(Boolean)
    .join(" · ");
}

/** The person's own skills that carry over, each once, in evidence order. */
export function transferredSkills(c: CareerResult): string[] {
  return Array.from(new Set(c.evidence.transferable.map((t) => t.user_skill)));
}

/** Plain words joined as a list: "a", "a and b", "a, b and c". */
export function joinWords(words: string[]): string {
  if (words.length <= 1) return words.join("");
  return `${words.slice(0, -1).join(", ")} and ${words[words.length - 1]}`;
}

/** The interests to say a career matches. None for a career picked while interests were
 * neutral: "matches your interests" would contradict that. */
export function interestNames(
  career: Pick<CareerResult, "evidence" | "entry_reason">,
): string[] {
  if (career.entry_reason === "flat_interests") return [];
  return career.evidence.interest_codes
    .map((k) => INTEREST_NAME[k])
    .filter(Boolean);
}

/** One line of evidence for a list row. Counts of evidence only; never a score. */
export function evidenceLine(c: CareerResult): string {
  const parts: string[] = [];
  const skills = transferredSkills(c);
  if (skills.length > 0) {
    parts.push(
      `${skills.length} of your skills ${skills.length === 1 ? "transfers" : "transfer"}`,
    );
  }
  const interest = interestNames(c)[0];
  if (interest) parts.push(`${interest} match`);
  if (parts.length < 2 && c.evidence.gaps.length > 0) {
    parts.push(`Gap: ${c.evidence.gaps[0].element_name}`);
  }
  if (parts.length === 0) return c.evidence.job_zone_label;
  return parts.join(" · ");
}

/** Gap names as a person reads them: O*NET can list a skill and a knowledge area under the same
 * name ("Mathematics"), and saying it twice reads like a bug. */
export function gapNames(c: CareerResult): string[] {
  return Array.from(new Set(c.evidence.gaps.map((g) => g.element_name)));
}
