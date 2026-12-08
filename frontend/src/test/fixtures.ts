import { FAMILIES } from "@/lib/families";
import type { CareerResult, Openings, ResultsV2, Routes } from "@/lib/types";

/** A career built from the real result types; override any field per test. */
export function makeCareer(
  overrides: Partial<CareerResult> = {},
): CareerResult {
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
      makeCareer({
        code: "15-2041.00",
        title: "Statisticians",
        tier: "stretch",
      }),
      makeCareer({
        code: "19-3051.00",
        title: "Urban and Regional Planners",
        family: FAMILIES[7],
        tier: "wildcard",
      }),
      makeCareer({
        code: "47-2111.00",
        title: "Electricians",
        tier: "stretch",
        dismissed: true,
      }),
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
      makeCareer({
        code: "15-2041.00",
        title: "Statisticians",
        fit: 0.85,
        ring: 0.2,
        angle: 35,
      }),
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
      {
        code: "47-2111.00",
        title: "Electricians",
        family: FAMILIES[6],
        reserve: "wildcard",
      },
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

// ── Routes in and Find openings ───────────────────────────────────────────────

/**
 * Routes shaped like Software Developers (15-1252.00) as the API returns them: Bachelor's in
 * the headline, a foundation step, specialisations and more fields, training lines. Data
 * Scientists has no RL data in O*NET, so a Bachelor's-led fixture stands in for it.
 */
export function makeRoutes(overrides: Partial<Routes> = {}): Routes {
  return {
    levels: [
      { bucket: "Bachelor's", share: 84.8 },
      { bucket: "Master's", share: 12.4 },
    ],
    distribution: [
      { bucket: "Secondary school", share: 3.13 },
      { bucket: "Diploma / associate degree", share: 5.07 },
      { bucket: "Bachelor's", share: 84.8 },
      { bucket: "Graduate certificate", share: 0.4 },
      { bucket: "Master's", share: 12.4 },
    ],
    ladder: [
      {
        step: "Foundation / pre-university (or equivalent school-leaving qualifications)",
        fields: null,
        specialisations: null,
        more_fields: [],
        note: "The usual entry to a bachelor's outside the US.",
      },
      {
        step: "Bachelor's",
        fields: [
          "Computer Science",
          "Data Science, General",
          "Statistics, General",
        ],
        specialisations: null,
        more_fields: ["Mathematics and Computer Science", "Informatics"],
        note: null,
      },
      {
        step: "Master's",
        fields: null,
        specialisations: [
          {
            series_title: "Computer Science",
            programs: ["Artificial Intelligence", "Data Science, General"],
          },
        ],
        more_fields: [],
        note: null,
      },
    ],
    apprenticeship: null,
    training: {
      on_the_job: "On the job: usually over 3 months, up to 6 months",
      on_site: "On-site training: usually none",
      experience: "Experience: usually 6–8 years in related work",
    },
    licence_note: false,
    source_note: "O*NET, US data",
    empty: false,
    ...overrides,
  };
}

/** Electricians (47-2111.00) as the API returns it: RAPIDS titles, no hours, licence note. */
export function makeElectriciansRoutes(): Routes {
  return {
    levels: [
      { bucket: "Vocational certificate / diploma", share: 61.71 },
      { bucket: "Secondary school", share: 32.89 },
    ],
    distribution: [
      { bucket: "Secondary school", share: 32.89 },
      { bucket: "Vocational certificate / diploma", share: 61.71 },
      { bucket: "Diploma / associate degree", share: 4.1 },
    ],
    ladder: [
      {
        step: "Secondary school",
        fields: null,
        specialisations: null,
        more_fields: [],
        note: null,
      },
      {
        step: "Vocational certificate / diploma",
        fields: null,
        specialisations: null,
        more_fields: [],
        note: null,
      },
    ],
    apprenticeship: {
      titles: ["Electrician", "Electrician, Maintenance", "Neon-Sign Servicer"],
      years_min: null,
      years_max: null,
    },
    training: { on_the_job: null, on_site: null, experience: null },
    licence_note: true,
    source_note: "O*NET, US data",
    empty: false,
  };
}

/** A career with no RL data (Data Scientists, 15-2051.00, has none in O*NET). */
export function makeEmptyRoutes(overrides: Partial<Routes> = {}): Routes {
  return {
    levels: [],
    distribution: [],
    ladder: [],
    apprenticeship: null,
    training: { on_the_job: null, on_site: null, experience: null },
    licence_note: false,
    source_note: "O*NET, US data",
    empty: true,
    fields: null,
    specialisations: null,
    more_fields: [],
    ...overrides,
  };
}

export function makeOpenings(overrides: Partial<Openings> = {}): Openings {
  return {
    titles: ["Data Scientist", "Applied Scientist", "Data Analyst"],
    sites: [
      {
        name: "Himalayas",
        url: "https://himalayas.app/",
        search_url: null,
        scope: "remote",
        general: false,
      },
      {
        name: "LinkedIn Jobs",
        url: "https://www.linkedin.com/jobs/",
        search_url:
          "https://www.linkedin.com/jobs/search/?keywords=Data%20Scientist",
        scope: "international",
        general: true,
      },
      {
        name: "Indeed",
        url: "https://www.indeed.com/worldwide",
        search_url: null,
        scope: "regional",
        general: true,
      },
    ],
    ...overrides,
  };
}
