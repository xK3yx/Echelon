import { FAMILIES } from "@/lib/families";
import type { CareerResult, ResultsV2 } from "@/lib/types";

/** A career built from the real result types; override any field per test. */
export function makeCareer(overrides: Partial<CareerResult> = {}): CareerResult {
  return {
    code: "15-2051.00",
    title: "Data Scientists",
    family: FAMILIES[0],
    tier: "strong",
    reserve: null,
    fit: 0.8,
    ring: 0,
    angle: 22.5,
    evidence: {
      transferable: [
        {
          user_skill: "Python",
          element_id: "2.B.3.e",
          element_name: "Programming",
          importance: 4.1,
        },
      ],
      interest_codes: ["I"],
      styles_aligned: ["Analytical Thinking"],
      gaps: [
        {
          element_id: "2.A.1.a",
          element_name: "Reading Comprehension",
          kind: "skill",
          importance: 3.9,
          level_required: 4.5,
        },
      ],
      job_zone: 4,
      job_zone_label: "Considerable preparation",
      unmatched_skills: [],
    },
    explanation: "Your Python work carries straight over.",
    explanation_source: "template",
    dismissed: false,
    path: [],
    ...overrides,
  };
}

/** A small results object across all three tiers, with one dismissed career. */
export function makeResult(overrides: Partial<ResultsV2> = {}): ResultsV2 {
  return {
    version: 2,
    release: "31.0",
    careers: [
      makeCareer(),
      makeCareer({ code: "15-2041.00", title: "Statisticians", tier: "stretch" }),
      makeCareer({
        code: "19-3051.00",
        title: "Urban and Regional Planners",
        family: FAMILIES[7],
        tier: "wildcard",
      }),
      makeCareer({ code: "47-2111.00", title: "Electricians", tier: "stretch", dismissed: true }),
    ],
    constellations: [],
    unmatched_skills: ["Juggling"],
    profile_hints: [],
    reserve_index: [],
    ...overrides,
  };
}

/**
 * A results object with every optional field the current engine writes: two Strong, two
 * Stretch, one Wildcard, a "more" reserve, a dismissed career, an index-only reserve and
 * a sparse-profile hint.
 */
export function makeRichResult(overrides: Partial<ResultsV2> = {}): ResultsV2 {
  return {
    version: 2,
    release: "31.0",
    careers: [
      makeCareer({ fit: 0.9, ring: 0.1, angle: 20 }),
      makeCareer({ code: "15-2041.00", title: "Statisticians", fit: 0.85, ring: 0.2, angle: 35 }),
      makeCareer({
        code: "19-1029.01",
        title: "Bioinformatics Scientists",
        family: FAMILIES[1],
        tier: "stretch",
        fit: 0.7,
        ring: 0.45,
        angle: 70,
      }),
      makeCareer({
        code: "15-2031.00",
        title: "Operations Research Analysts",
        tier: "stretch",
        fit: 0.65,
        ring: 0.5,
        angle: 10,
      }),
      makeCareer({
        code: "19-3051.00",
        title: "Urban and Regional Planners",
        family: FAMILIES[7],
        tier: "wildcard",
        fit: 0.5,
        ring: 0.8,
        angle: 330,
      }),
      makeCareer({
        code: "15-2011.00",
        title: "Actuaries",
        family: FAMILIES[5],
        tier: null,
        reserve: "stretch",
        fit: 0.6,
        ring: 0.5,
        angle: 230,
      }),
      makeCareer({
        code: "15-1254.00",
        title: "Web Developers",
        tier: "stretch",
        fit: 0.6,
        ring: 0.55,
        angle: 15,
        dismissed: true,
      }),
    ],
    constellations: [["15-2051.00", "15-2041.00"]],
    unmatched_skills: ["Juggling"],
    profile_hints: ["few_skills"],
    reserve_index: [
      { code: "47-2111.00", title: "Electricians", family: FAMILIES[6], reserve: "wildcard" },
    ],
    normalised_skills: [
      { raw: "Python", matched: true },
      { raw: "Juggling", matched: false },
    ],
    ...overrides,
  };
}

/** A result stored before reserves and hints existed: none of the optional fields. */
export function makeOldResult(): ResultsV2 {
  const careers = makeResult().careers.map((c) => {
    const { reserve: _reserve, ...rest } = c;
    return rest as CareerResult;
  });
  return {
    version: 2,
    release: "29.0",
    careers,
    constellations: [],
    unmatched_skills: [],
  };
}
