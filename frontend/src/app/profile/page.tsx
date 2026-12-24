"use client";

import * as React from "react";
import dynamic from "next/dynamic";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useForm, Controller } from "react-hook-form";
import { useQuery } from "@tanstack/react-query";
import { zodResolver } from "@hookform/resolvers/zod";
import { AlertCircle, AlertTriangle, X } from "lucide-react";

import { profileSchema, type ProfileFormValues } from "@/lib/schemas";
import { SKILL_OPTIONS } from "@/lib/skills";
import { api, ApiError } from "@/lib/api";
import type { ExtractedProfile, ProfileCreate, RiasecArea } from "@/lib/types";
import { cn } from "@/lib/utils";

import { Button } from "@/components/ui/button";
import { Slider } from "@/components/ui/slider";
import { TagInput, type TagInputHandle } from "@/components/TagInput";
import { ResumeUploadWidget } from "@/components/ResumeUploadWidget";
import { FormingSky } from "@/components/profile/FormingSky";

// The tour (react-joyride) and its theme lookup render differently on the
// server and in the browser, which breaks hydration on this page. It only
// ever runs in the browser, so skip it during server rendering.
const OnboardingTour = dynamic(
  () => import("@/components/OnboardingTour").then((m) => m.OnboardingTour),
  { ssr: false },
);

// R8: three steps; Education folds into the first, so every input is kept.
const STEPS = ["Skills or resume, and education", "Interests", "Work style"] as const;

const STEP_LEDE: Record<number, string> = {
  0: "Type your skills or import them from a resume, then tell us your education. We match both against O*NET occupational data.",
  1: "What kind of work appeals to you. This is how Echelon finds careers whose day-to-day work suits you.",
  2: "How you like to work. It helps tell apart careers that ask for the same skills.",
};

const EDUCATION_OPTIONS = [
  { value: "high_school", label: "High School" },
  { value: "diploma", label: "Diploma / Associate's" },
  { value: "bachelors", label: "Bachelor's Degree" },
  { value: "masters", label: "Master's Degree" },
  { value: "phd", label: "Doctorate / PhD" },
] as const;

const RIASEC_AREAS: Array<{
  key: RiasecArea;
  name: string;
  description: string;
  examples: string;
}> = [
  {
    key: "R",
    name: "Realistic",
    description: "Hands-on work with tools, machines, materials or the outdoors.",
    examples: "Fixing equipment, building things, working outdoors.",
  },
  {
    key: "I",
    name: "Investigative",
    description: "Figuring out how things work through study and analysis.",
    examples: "Running experiments, analysing data, researching a problem.",
  },
  {
    key: "A",
    name: "Artistic",
    description: "Creating and expressing ideas in original ways.",
    examples: "Designing, writing, making music, performing.",
  },
  {
    key: "S",
    name: "Social",
    description: "Helping, teaching and working closely with people.",
    examples: "Teaching, counselling, caring for others, coaching.",
  },
  {
    key: "E",
    name: "Enterprising",
    description: "Leading, persuading and taking initiative.",
    examples: "Starting a venture, selling, managing a team.",
  },
  {
    key: "C",
    name: "Conventional",
    description: "Organised, detailed work that follows clear procedures.",
    examples: "Keeping records, managing budgets, checking accuracy.",
  },
];

const ANSWER_OPTIONS = [
  { value: 2, label: "Like" },
  { value: 1, label: "Not sure" },
  { value: 0, label: "Dislike" },
] as const;

const STEP_FIELDS: Record<number, Array<keyof ProfileFormValues>> = {
  0: ["skills", "education_level"],
  1: ["riasec_direct", "interest_answers"],
  2: ["work_styles"],
};

// Shared classes: a choice outlined in Control edge; the chosen one takes a 2 px white edge.
const choice =
  "flex min-h-11 cursor-pointer items-center border px-3 text-[15px] focus-within:outline focus-within:outline-2 focus-within:outline-offset-2 focus-within:outline-white";
const chosen = "border-2 border-white text-white";
const unchosen = "border-edge text-ink hover:border-white";
const fieldTitle = "block text-[17px] font-bold text-white";
const help = "mt-1 text-[15px] text-ink-2";

// After this long, say that it is still working and why it is slow.
const SLOW_AFTER_MS = 15_000;

function WaitingNote() {
  const [slow, setSlow] = React.useState(false);
  React.useEffect(() => {
    const timer = window.setTimeout(() => setSlow(true), SLOW_AFTER_MS);
    return () => window.clearTimeout(timer);
  }, []);

  return (
    <div role="status" className="space-y-1">
      <p className="font-serif text-[28px] font-semibold text-white">Finding your matches…</p>
      <p className="text-[15px] text-ink-2">This usually takes under half a minute.</p>
      {slow && (
        <p className="pt-2 text-[15px] text-ink">
          Still working. The free AI service is busy, so this is taking longer than usual.
        </p>
      )}
    </div>
  );
}

export default function ProfilePage() {
  const router = useRouter();
  const [step, setStep] = React.useState(0);
  const [submitting, setSubmitting] = React.useState(false);
  const [submitError, setSubmitError] = React.useState<string | null>(null);
  const [parseWarnings, setParseWarnings] = React.useState<string[]>([]);

  const questionnaire = useQuery({
    queryKey: ["questionnaire"],
    queryFn: () => api.getQuestionnaire(),
    staleTime: Infinity,
  });
  const q = questionnaire.data;
  const useItems = Boolean(q && q.source !== "direct" && q.items.length > 0);

  const {
    control,
    handleSubmit,
    trigger,
    setValue,
    getValues,
    formState: { errors },
  } = useForm<ProfileFormValues>({
    resolver: zodResolver(profileSchema),
    defaultValues: {
      skills: [],
      riasec_direct: { R: 4, I: 4, A: 4, S: 4, E: 4, C: 4 },
      interest_answers: {},
      work_styles: {},
      education_level: "bachelors",
    },
  });

  // Start every work style at the midpoint once the list is known.
  React.useEffect(() => {
    if (!q) return;
    const current = getValues("work_styles");
    const filled: Record<string, number> = {};
    for (const w of q.work_styles) filled[w.id] = current[w.id] ?? 3;
    setValue("work_styles", filled);
  }, [q, getValues, setValue]);

  /** Called when the resume widget successfully parses a file. */
  const onResumeParsed = (extracted: ExtractedProfile, warnings: string[]) => {
    if (extracted.skills.length > 0) {
      setValue("skills", extracted.skills, { shouldValidate: true });
    }
    if (extracted.education_level) {
      setValue("education_level", extracted.education_level, { shouldValidate: true });
    }
    setParseWarnings(warnings);
    // Jump to Skills step so user can review pre-filled data
    setStep(0);
  };

  // Text typed into the skills box but not yet added with Enter or comma still counts.
  const skillsInput = React.useRef<TagInputHandle>(null);
  const commitPendingSkill = () => {
    const skills = skillsInput.current?.commitPending();
    if (skills) setValue("skills", skills);
  };

  const next = async () => {
    if ((step === 1 || step === 2) && questionnaire.isError) return;
    if (step === 0) commitPendingSkill();
    const valid = await trigger(STEP_FIELDS[step]);
    if (!valid) {
      setSubmitError(
        "Some answers on this step are not valid. Check the step and try again.",
      );
      return;
    }
    if (step === 1 && useItems && q) {
      const answers = getValues("interest_answers") ?? {};
      if (q.items.some((it) => answers[it.id] === undefined)) {
        setSubmitError("Please answer every question to continue.");
        return;
      }
    }
    setSubmitError(null);
    setStep((s) => s + 1);
  };

  const back = () => setStep((s) => s - 1);

  // A new step starts at its header: scroll to the top and move focus to the step's name, so
  // keyboard and screen-reader users land on the step they just reached.
  const stepHeading = React.useRef<HTMLHeadingElement>(null);
  const firstStep = React.useRef(true);
  React.useEffect(() => {
    if (firstStep.current) {
      firstStep.current = false;
      return;
    }
    window.scrollTo?.({ top: 0 });
    stepHeading.current?.focus({ preventScroll: true });
  }, [step]);

  const onSubmit = async (data: ProfileFormValues) => {
    setSubmitting(true);
    setSubmitError(null);
    try {
      const body: ProfileCreate = {
        skills: data.skills,
        work_styles: data.work_styles,
        education_level: data.education_level,
        ...(useItems
          ? { interest_answers: data.interest_answers }
          : { riasec_direct: data.riasec_direct }),
      };
      const profile = await api.createProfile(body);
      const recommendation = await api.createRecommendation(profile.id);
      router.push(`/results/${recommendation.id}`);
    } catch (err) {
      setSubmitError(
        err instanceof ApiError
          ? err.message
          : "Something went wrong. Please try again.",
      );
      setSubmitting(false);
    }
  };

  const header = (
    <header className="flex h-16 items-center border-b border-rule px-4 md:px-8">
      <Link href="/" className="font-serif text-xl uppercase tracking-[0.12em] text-white">
        Echelon
      </Link>
    </header>
  );

  if (submitting) {
    return (
      <div className="min-h-screen bg-ground">
        {header}
        <main
          id="main-content"
          tabIndex={-1}
          className="flex flex-col items-center gap-6 px-4 py-16 text-center focus:outline-none"
        >
          <FormingSky done={STEPS.length} className="w-[200px]" />
          <WaitingNote />
        </main>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-ground">
      {header}
      <OnboardingTour step={step} />
      <main
        id="main-content"
        tabIndex={-1}
        className="mx-auto grid max-w-[920px] grid-cols-1 gap-x-16 gap-y-6 px-4 pb-20 pt-8 focus:outline-none md:grid-cols-[minmax(0,640px)_200px] md:pt-14"
      >
        {/* The forming sky: above the step on phones, beside the column on desktop. */}
        <div className="md:col-start-2 md:row-start-1">
          <div className="md:sticky md:top-10">
            <FormingSky done={step} className="w-28 md:w-[200px]" />
          </div>
        </div>

        <div className="min-w-0 md:col-start-1 md:row-start-1">
          <div id="tour-steps" className="space-y-2">
            <p className="font-serif text-sm uppercase tracking-[0.1em] text-ink-2">
              Step {step + 1} of {STEPS.length}
            </p>
            <h1
              ref={stepHeading}
              tabIndex={-1}
              className="text-balance font-serif text-[34px] font-semibold leading-tight text-white md:text-[40px] focus:outline-none">
              {STEPS[step]}
            </h1>
            <p className="max-w-prose text-[16px] text-ink-2">{STEP_LEDE[step]}</p>
          </div>

          <form
            className="mt-10"
            noValidate
            onSubmit={(e) => {
              commitPendingSkill();
              return handleSubmit(onSubmit, () =>
                setSubmitError(
                  "Some answers are not valid. Go back and check each step.",
                ),
              )(e);
            }}
          >
            {/* Step 1: skills or resume, and education */}
            {step === 0 && (
              <div className="space-y-10">
                <div id="tour-resume">
                  <ResumeUploadWidget onParsed={onResumeParsed} />
                </div>

                {parseWarnings.length > 0 && (
                  <div role="status" className="space-y-2 border-y border-rule py-4">
                    <div className="flex items-start justify-between gap-3">
                      <p className="flex items-center gap-2 text-[15px] font-bold text-white">
                        <AlertTriangle className="h-4 w-4 shrink-0" aria-hidden="true" />
                        Some fields could not be filled from your resume
                      </p>
                      <button
                        type="button"
                        onClick={() => setParseWarnings([])}
                        className="-mr-3 -mt-3 inline-flex h-11 w-11 shrink-0 items-center justify-center text-ink-2 hover:text-white"
                        aria-label="Dismiss these notes"
                      >
                        <X className="h-4 w-4" aria-hidden="true" />
                      </button>
                    </div>
                    <ul className="list-disc space-y-1 pl-5 text-[15px] text-ink">
                      {parseWarnings.map((w, i) => (
                        <li key={i}>{w}</li>
                      ))}
                    </ul>
                  </div>
                )}

                <div id="tour-skills">
                  <label htmlFor="skills-input" className={fieldTitle}>
                    Your skills
                  </label>
                  <p id="skills-help" className={help}>
                    Type to search or pick from the list; press Enter or a comma to add each
                    one. Skills are matched to O*NET&apos;s own skill list.
                  </p>
                  <Controller
                    control={control}
                    name="skills"
                    render={({ field }) => (
                      <TagInput
                        ref={skillsInput}
                        id="skills-input"
                        aria-describedby={errors.skills ? "skills-help skills-error" : "skills-help"}
                        aria-invalid={Boolean(errors.skills)}
                        className="mt-3"
                        value={field.value}
                        onChange={field.onChange}
                        suggestions={SKILL_OPTIONS}
                        placeholder="For example Python, bookkeeping, welding"
                      />
                    )}
                  />
                  {errors.skills && (
                    <p id="skills-error" role="alert" className="mt-2 text-[15px] text-white">
                      {errors.skills.message}
                    </p>
                  )}
                </div>

                <div id="tour-education">
                  <p id="education-label" className={fieldTitle}>
                    Highest level of education
                  </p>
                  <p className={help}>Or your current level if you are still studying.</p>
                  <Controller
                    control={control}
                    name="education_level"
                    render={({ field }) => (
                      <div
                        role="radiogroup"
                        aria-labelledby="education-label"
                        className="mt-3 grid gap-2 sm:grid-cols-2"
                      >
                        {EDUCATION_OPTIONS.map((opt) => {
                          const on = field.value === opt.value;
                          return (
                            <label key={opt.value} className={cn(choice, "gap-3", on ? chosen : unchosen)}>
                              <input
                                type="radio"
                                className="sr-only"
                                name="education_level"
                                aria-label={opt.label}
                                value={opt.value}
                                checked={on}
                                onChange={() => field.onChange(opt.value)}
                              />
                              <span
                                aria-hidden="true"
                                className={cn(
                                  "flex h-4 w-4 shrink-0 items-center justify-center rounded-full border",
                                  on ? "border-white" : "border-edge",
                                )}
                              >
                                {on && <span className="h-2 w-2 rounded-full bg-white" />}
                              </span>
                              {opt.label}
                            </label>
                          );
                        })}
                      </div>
                    )}
                  />
                </div>
              </div>
            )}

            {/* Step 2: interests */}
            {step === 1 && (
              <div id="tour-interests" className="space-y-8">
                <p className={help}>
                  {useItems
                    ? "Say how you feel about each activity."
                    : "Rate how much each area appeals to you, from 1 (not at all) to 7 (very much)."}
                </p>
                {questionnaire.isError && (
                  <p role="alert" className="flex items-center gap-2 text-[15px] text-white">
                    <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
                    Could not load the questionnaire. Refresh the page to try again.
                  </p>
                )}
                {useItems && q ? (
                  <Controller
                    control={control}
                    name="interest_answers"
                    render={({ field }) => (
                      <div className="space-y-6">
                        {q.items.map((it) => (
                          <fieldset key={it.id}>
                            <legend className="text-[15px] font-medium text-white">{it.text}</legend>
                            <div className="mt-2 grid grid-cols-3 gap-2">
                              {ANSWER_OPTIONS.map((o) => {
                                const on = field.value?.[it.id] === o.value;
                                return (
                                  <label
                                    key={o.value}
                                    className={cn(choice, "justify-center", on ? chosen : unchosen)}
                                  >
                                    <input
                                      type="radio"
                                      className="sr-only"
                                      name={`answer-${it.id}`}
                                      checked={on}
                                      onChange={() =>
                                        field.onChange({ ...field.value, [it.id]: o.value })
                                      }
                                    />
                                    {o.label}
                                  </label>
                                );
                              })}
                            </div>
                          </fieldset>
                        ))}
                      </div>
                    )}
                  />
                ) : (
                  RIASEC_AREAS.map((area) => (
                    <Controller
                      key={area.key}
                      control={control}
                      name={`riasec_direct.${area.key}`}
                      render={({ field }) => (
                        <div className="space-y-2 border-t border-rule pt-5">
                          <div className="flex items-baseline justify-between gap-4">
                            <span className="text-[17px] font-bold text-white">{area.name}</span>
                            <span className="tnum text-[15px] text-white">
                              {field.value}
                              <span className="text-ink-2"> of 7</span>
                            </span>
                          </div>
                          <p className="text-[15px] text-ink-2">
                            {area.description} {area.examples}
                          </p>
                          <Slider
                            className="py-2"
                            min={1}
                            max={7}
                            step={1}
                            value={[field.value]}
                            onValueChange={([v]) => field.onChange(v)}
                            thumbLabel={`${area.name}: how much this appeals to you, 1 to 7`}
                            valueText={`${field.value} out of 7`}
                          />
                          <div className="flex justify-between text-[13px] text-ink-2">
                            <span>Not at all</span>
                            <span>Very much</span>
                          </div>
                        </div>
                      )}
                    />
                  ))
                )}
              </div>
            )}

            {/* Step 3: work style */}
            {step === 2 && (
              <div id="tour-styles" className="space-y-8">
                <p className={help}>
                  Rate how much each describes you, from 1 (not at all) to 5 (very much).
                </p>
                {questionnaire.isError && (
                  <p role="alert" className="flex items-center gap-2 text-[15px] text-white">
                    <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
                    Could not load the work styles. Refresh the page to try again.
                  </p>
                )}
                {questionnaire.isLoading && (
                  <p role="status" className="text-[15px] text-ink-2">
                    Loading…
                  </p>
                )}
                {q && (
                  // One controller for the whole record: O*NET ids contain dots,
                  // which react-hook-form would treat as nested field paths.
                  <Controller
                    control={control}
                    name="work_styles"
                    render={({ field }) => (
                      <div className="space-y-6">
                        {q.work_styles.map((w) => {
                          const value = field.value?.[w.id] ?? 3;
                          return (
                            <div key={w.id} className="space-y-2 border-t border-rule pt-5">
                              <div className="flex items-baseline justify-between gap-4">
                                <span className="text-[17px] font-bold text-white">{w.name}</span>
                                <span className="tnum text-[15px] text-white">
                                  {value}
                                  <span className="text-ink-2"> of 5</span>
                                </span>
                              </div>
                              <Slider
                                className="py-2"
                                min={1}
                                max={5}
                                step={1}
                                value={[value]}
                                onValueChange={([v]) =>
                                  field.onChange({ ...field.value, [w.id]: v })
                                }
                                thumbLabel={`${w.name}: how much this describes you, 1 to 5`}
                                valueText={`${value} out of 5`}
                              />
                              <div className="flex justify-between text-[13px] text-ink-2">
                                <span>Not at all</span>
                                <span>Very much</span>
                              </div>
                            </div>
                          );
                        })}
                      </div>
                    )}
                  />
                )}
              </div>
            )}

            {submitError && (
              <p role="alert" className="mt-8 flex items-start gap-2 text-[15px] text-white">
                <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
                {submitError}
              </p>
            )}

            {/* Back and Next sit at the end of the column. */}
            <div className="mt-10 flex items-center justify-between gap-3 border-t border-rule pt-6">
              {step > 0 ? (
                <Button type="button" variant="outline" onClick={back}>
                  Back
                </Button>
              ) : (
                <span />
              )}
              {step < STEPS.length - 1 ? (
                <Button
                  key="next"
                  type="button"
                  onClick={next}
                  disabled={(step === 1 || step === 2) && questionnaire.isError}
                >
                  Next
                </Button>
              ) : (
                <Button key="submit" type="submit" disabled={questionnaire.isError}>
                  See my results
                </Button>
              )}
            </div>
          </form>
        </div>
      </main>
    </div>
  );
}
