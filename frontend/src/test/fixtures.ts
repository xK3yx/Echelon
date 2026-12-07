import type { CareerResult, ResultsV2 } from "@/lib/types";

/** A career built from the real result types; override any field per test. */
export function makeCareer(overrides: Partial<CareerResult> = {}): CareerResult {
  return {
    code: "15-2051.00",
    title: "Data Scientists",
    family: "Computer and maths",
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
        family: "Planning",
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
