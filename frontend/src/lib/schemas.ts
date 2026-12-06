import { z } from "zod";

const area = z.number().int().min(1).max(7);

/** Mirrors backend ProfileV2: direct RIASEC ratings (1-7), work styles (1-5). */
export const profileSchema = z.object({
  skills: z
    .array(z.string().trim().min(1).max(80))
    .max(60, "Use at most 60 skills"),
  riasec_direct: z.object({
    R: area,
    I: area,
    A: area,
    S: area,
    E: area,
    C: area,
  }),
  // Used only if the questionnaire ever returns items (0 dislike, 1 not sure, 2 like).
  interest_answers: z.record(z.number().int().min(0).max(2)).optional(),
  work_styles: z.record(z.number().int().min(1).max(5)),
  education_level: z.enum([
    "high_school",
    "diploma",
    "bachelors",
    "masters",
    "phd",
  ]),
});

export type ProfileFormValues = z.infer<typeof profileSchema>;
