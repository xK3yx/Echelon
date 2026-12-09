export type EducationLevel =
  | "high_school"
  | "diploma"
  | "bachelors"
  | "masters"
  | "phd";

export type RiasecArea = "R" | "I" | "A" | "S" | "E" | "C";

// ── Profiles ────────────────────────────────────────────────────────────────

export interface WorkStyleItem {
  id: string;
  name: string;
}

export interface Questionnaire {
  /** "direct" means six 1-7 ratings; otherwise `items` hold Like/Not sure/Dislike questions. */
  source: string;
  items: Array<{ id: string; text: string }>;
  work_styles: WorkStyleItem[];
}

export interface ProfileCreate {
  skills: string[];
  riasec_direct?: Record<RiasecArea, number>;
  interest_answers?: Record<string, number>;
  work_styles: Record<string, number>;
  education_level: EducationLevel;
}

export interface ProfileRead {
  id: string;
  skills: string[];
  riasec: Record<string, number>;
  interest_answers: Record<string, number> | null;
  work_styles: Record<string, number>;
  education_level: EducationLevel;
  created_at: string;
}

// ── Results (v2) ────────────────────────────────────────────────────────────

export type Tier = "strong" | "stretch" | "wildcard";

export interface SkillMatch {
  user_skill: string;
  element_id: string;
  element_name: string;
  importance: number;
}

export interface Gap {
  element_id: string;
  element_name: string;
  kind: string;
  importance: number;
  level_required: number | null;
}

export interface Evidence {
  transferable: SkillMatch[];
  interest_codes: string[];
  styles_aligned: string[];
  gaps: Gap[];
  job_zone: number;
  job_zone_label: string;
  unmatched_skills: string[];
}

export interface Course {
  title: string;
  url: string;
  provider: string;
  thumbnail: string | null;
  channel: string;
  description: string;
  relevance_score: number;
  rationale: string;
  duration_minutes: number | null;
}

export interface PathStep {
  gap: Gap;
  courses: Course[];
  minutes: number | null;
}

export interface CareerResult {
  code: string;
  title: string;
  family: string;
  tier: Tier | null;
  /** Passed a tier's rules but cut by its cap. Absent from results stored before this existed. */
  reserve?: "stretch" | "wildcard" | null;
  /** "skills": in Stretch for its skills fit, not the interest rules. Absent from results
   * stored before this existed. */
  entry?: "interest" | "skills";
  /** Why a skills-led career is shown: "flat_interests" when interests said nothing. Absent
   * from results stored before this existed. */
  entry_reason?: "skills" | "flat_interests" | null;
  // components and confidence exist on the wire too; the UI never shows them.
  // fit, ring and angle are read only to draw the star chart (size, brightness,
  // position) and are never printed: no number on screen unless it is evidence.
  fit: number;
  /** 0..1 from the pole, by tier band (backend score.py `_RING_BANDS`). */
  ring: number;
  /** Degrees, 0 at 12 o'clock, clockwise; family i owns [i*45, (i+1)*45]. */
  angle: number;
  evidence: Evidence;
  explanation: string;
  explanation_source: "llm" | "template";
  dismissed: boolean;
  path: PathStep[] | null;
  /** Stretch because the education gate blocked Strong: Routes opens by default. Absent on
   * results stored before this existed. */
  routes_open?: boolean;
  routes_reason?: RoutesReason | null;
}

/** Why a gated career's Routes open (R11). */
export interface RoutesReason {
  /** A phrase with its own article: "a bachelor's degree", "postdoctoral research". */
  needed_bucket: string;
  /** The profile's education, in plain words. */
  your_level: string;
}

/** A reserve career past the "more" cards: listed and searchable, its card built on demand. */
export interface ReserveEntry {
  code: string;
  title: string;
  family: string;
  reserve: "stretch" | "wildcard";
}

export interface ResultsV2 {
  version: 2;
  release: string;
  careers: CareerResult[];
  /** Pairs of career codes that share transferable skills: the chart's dashed lines. */
  constellations: [string, string][];
  unmatched_skills: string[];
  // Optional: results stored before this field existed lack it.
  profile_hints?: ProfileHint[];
  reserve_index?: ReserveEntry[];
  /** `unsure`: degraded because the matcher's answer was not believed, not a failed call. */
  normalised_skills?: { raw: string; matched: boolean; degraded?: boolean; unsure?: boolean }[];
  /** Some skills could not be matched because the skill matcher gave nothing usable. They are
   * not in `unmatched_skills`; re-running later may match them. */
  normalisation_degraded?: boolean;
}

export type ProfileHint = "few_skills" | "flat_interests";

export interface RecommendationRead {
  id: string;
  profile_id: string;
  result: ResultsV2;
  model_used: string;
  is_public: boolean;
  /** The public page's id, set once the owner shares. Never the recommendation id. */
  share_id: string | null;
  created_at: string;
}

/** A shared result. Carries no id that unlocks an owner endpoint. */
export interface RecommendationPublic {
  result: ResultsV2;
  model_used: string;
  created_at: string;
}

export type SteerAction = "more" | "less" | "restore";

// ── Routes in and Find openings ────────────────────────────────────────────
// Mirrors backend/app/schemas/routes.py and openings.py.

export interface RouteLevel {
  bucket: string;
  /** Percent of workers, from O*NET. */
  share: number;
}

export interface Specialisation {
  series_title: string;
  programs: string[];
}

export interface LadderStep {
  step: string;
  fields?: string[] | null;
  specialisations?: Specialisation[] | null;
  more_fields: string[];
  note?: string | null;
}

export interface Apprenticeship {
  titles: string[];
  /** Years at 2,000 hours a year; null when no linked programme has hours. */
  years_min: number | null;
  years_max: number | null;
}

export interface Routes {
  /** The headline: the top 2 buckets at 10% or more. */
  levels: RouteLevel[];
  /** Every bucket above 0, in level order (the expanded view). */
  distribution: RouteLevel[];
  ladder: LadderStep[];
  apprenticeship?: Apprenticeship | null;
  training: {
    on_the_job: string | null;
    on_site: string | null;
    experience: string | null;
  };
  licence_note: boolean;
  source_note: string;
  empty: boolean;
  /** Fields of study when `empty` (no education data) and the career has CIP links; same shape
   * as a ladder step's. Absent or empty otherwise. */
  fields?: string[] | null;
  specialisations?: Specialisation[] | null;
  more_fields?: string[];
}

export type OpeningScope = "international" | "remote" | "regional";

export interface OpeningSite {
  name: string;
  url: string;
  /** The site's search for the first title; null where only the home page is linked. */
  search_url: string | null;
  scope: OpeningScope;
  /** A big general board (LinkedIn Jobs, Indeed): shown last, after the scoped groups. */
  general: boolean;
}

export interface Openings {
  titles: string[];
  sites: OpeningSite[];
}

// ── Resume parsing ─────────────────────────────────────────────────────────

export interface ExtractedProfile {
  name: string | null;
  email: string | null;
  skills: string[];
  education_level: EducationLevel | null;
  interests: string[];
  years_experience: number | null;
  summary: string | null;
}

export interface ResumeParseResponse {
  extracted: ExtractedProfile;
  confidence: number;
  warnings: string[];
}

// ── Vantage chatbot ─────────────────────────────────────────────────────────

export type ChatRole = "user" | "assistant";
export type AttachmentKind = "pdf" | "docx" | "txt" | "image";

export interface ChatMessage {
  id: string;
  recommendation_id: string;
  role: ChatRole;
  content: string;
  attachment_kind: AttachmentKind | null;
  attachment_name: string | null;
  attachment_excerpt: string | null;
  created_at: string;
}

export interface ChatHistoryResponse {
  messages: ChatMessage[];
}
