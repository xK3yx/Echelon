"use client";

import * as React from "react";
import dynamic from "next/dynamic";
import { useRouter } from "next/navigation";
import { useForm, Controller } from "react-hook-form";
import { useQuery } from "@tanstack/react-query";
import { zodResolver } from "@hookform/resolvers/zod";
import { AlertTriangle, Loader2, X } from "lucide-react";

import { profileSchema, type ProfileFormValues } from "@/lib/schemas";
import { SKILL_OPTIONS } from "@/lib/skills";
import { api, ApiError } from "@/lib/api";
import type { ExtractedProfile, ProfileCreate, RiasecArea } from "@/lib/types";
import { cn } from "@/lib/utils";

import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { Slider } from "@/components/ui/slider";
import { TagInput, type TagInputHandle } from "@/components/TagInput";
import { ResumeUploadWidget } from "@/components/ResumeUploadWidget";

// The tour (react-joyride) and its theme lookup render differently on the
// server and in the browser, which breaks hydration on this page. It only
// ever runs in the browser, so skip it during server rendering.
const OnboardingTour = dynamic(
  () => import("@/components/OnboardingTour").then((m) => m.OnboardingTour),
  { ssr: false },
);

const STEPS = ["Skills", "Interests", "Work styles", "Education"] as const;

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
  0: ["skills"],
  1: ["riasec_direct", "interest_answers"],
  2: ["work_styles"],
  3: ["education_level"],
};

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

  if (submitting) {
    return (
      <div className="min-h-screen flex flex-col items-center justify-center gap-4 text-center px-4 bg-background">
        <Loader2 className="h-10 w-10 animate-spin text-primary" />
        <p className="text-lg font-semibold text-foreground">
          Finding your matches…
        </p>
        <p className="text-sm text-muted-foreground">
          This usually takes a few seconds.
        </p>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-background flex flex-col items-center justify-center py-12 px-4">
      <div className="w-full max-w-xl">
        <div className="mb-8 text-center">
          <h1 className="text-2xl font-bold text-foreground">
            Build your profile
          </h1>
          <p className="mt-1 text-sm text-muted-foreground">
            We&apos;ll match it against O*NET occupational data to find careers that fit.
          </p>
        </div>

        <OnboardingTour step={step} />

        {/* Resume upload */}
        <div id="tour-resume">
          <ResumeUploadWidget onParsed={onResumeParsed} />
        </div>

        {/* Parse warnings */}
        {parseWarnings.length > 0 && (
          <div className="mb-6 p-3 rounded-xl border border-amber-200 dark:border-amber-800 bg-amber-50 dark:bg-amber-950 space-y-1">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-1.5 text-amber-700 dark:text-amber-300 text-xs font-semibold">
                <AlertTriangle className="h-3.5 w-3.5" />
                Some fields couldn&apos;t be filled automatically:
              </div>
              <button
                type="button"
                onClick={() => setParseWarnings([])}
                className="text-amber-500 hover:text-amber-700 dark:hover:text-amber-200"
                aria-label="Dismiss warnings"
              >
                <X className="h-3.5 w-3.5" />
              </button>
            </div>
            <ul className="list-disc list-inside space-y-0.5">
              {parseWarnings.map((w, i) => (
                <li key={i} className="text-xs text-amber-600 dark:text-amber-400">
                  {w}
                </li>
              ))}
            </ul>
          </div>
        )}

        {/* Step indicator */}
        <div id="tour-steps" className="flex items-center justify-between mb-8">
          {STEPS.map((label, i) => (
            <React.Fragment key={label}>
              <div className="flex flex-col items-center gap-1">
                <div
                  className={cn(
                    "h-8 w-8 rounded-full flex items-center justify-center text-sm font-semibold border-2 transition-colors",
                    i < step
                      ? "bg-primary border-primary text-primary-foreground"
                      : i === step
                        ? "border-primary text-primary bg-card"
                        : "border-border text-muted-foreground bg-card",
                  )}
                >
                  {i < step ? "✓" : i + 1}
                </div>
                <span
                  className={cn(
                    "text-xs font-medium hidden sm:block",
                    i <= step ? "text-foreground" : "text-muted-foreground",
                  )}
                >
                  {label}
                </span>
              </div>
              {i < STEPS.length - 1 && (
                <div
                  className={cn(
                    "flex-1 h-0.5 mx-2 mb-4 transition-colors",
                    i < step ? "bg-primary" : "bg-border",
                  )}
                />
              )}
            </React.Fragment>
          ))}
        </div>

        {/* Form card */}
        <div className="bg-card rounded-2xl border border-border shadow-sm p-6">
          <form
            onSubmit={(e) => {
              commitPendingSkill();
              return handleSubmit(onSubmit, () =>
                setSubmitError(
                  "Some answers are not valid. Go back and check each step.",
                ),
              )(e);
            }}
          >
            {/* Step 0: Skills */}
            {step === 0 && (
              <div id="tour-skills" className="space-y-3">
                <div>
                  <Label className="text-base font-semibold text-foreground">
                    What skills do you have?
                  </Label>
                  <p className="text-sm text-muted-foreground mt-0.5">
                    Type to search or pick from the list. Press Enter or comma
                    to add. Skills are matched to O*NET&apos;s own skill list.
                  </p>
                </div>
                <Controller
                  control={control}
                  name="skills"
                  render={({ field }) => (
                    <TagInput
                      ref={skillsInput}
                      value={field.value}
                      onChange={field.onChange}
                      suggestions={SKILL_OPTIONS}
                      placeholder="e.g. Python, React, SQL…"
                    />
                  )}
                />
                {errors.skills && (
                  <p className="text-sm text-destructive">
                    {errors.skills.message}
                  </p>
                )}
              </div>
            )}

            {/* Step 1: Interests */}
            {step === 1 && (
              <div id="tour-interests" className="space-y-6">
                <div>
                  <Label className="text-base font-semibold text-foreground">
                    What kind of work appeals to you?
                  </Label>
                  <p className="text-sm text-muted-foreground mt-0.5">
                    {useItems
                      ? "Say how you feel about each activity."
                      : "Rate how much each area appeals to you, from 1 (not at all) to 7 (very much)."}
                  </p>
                </div>
                {questionnaire.isError && (
                  <p role="alert" className="text-sm text-destructive">
                    Could not load the questionnaire. Refresh the page to try again.
                  </p>
                )}
                {useItems && q ? (
                  <Controller
                    control={control}
                    name="interest_answers"
                    render={({ field }) => (
                      <div className="space-y-4">
                        {q.items.map((it) => (
                          <fieldset key={it.id}>
                            <legend className="text-sm font-medium text-foreground">
                              {it.text}
                            </legend>
                            <div className="mt-2 flex gap-2">
                              {ANSWER_OPTIONS.map((o) => (
                                <label
                                  key={o.value}
                                  className={cn(
                                    "flex-1 text-center text-sm rounded-lg border-2 px-3 py-2 cursor-pointer focus-within:ring-2 focus-within:ring-ring",
                                    field.value?.[it.id] === o.value
                                      ? "border-primary bg-primary/5 text-foreground"
                                      : "border-border text-muted-foreground hover:border-primary/40",
                                  )}
                                >
                                  <input
                                    type="radio"
                                    className="sr-only"
                                    name={`answer-${it.id}`}
                                    checked={field.value?.[it.id] === o.value}
                                    onChange={() =>
                                      field.onChange({ ...field.value, [it.id]: o.value })
                                    }
                                  />
                                  {o.label}
                                </label>
                              ))}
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
                        <div className="space-y-2">
                          <div className="flex items-center justify-between">
                            <span className="text-sm font-medium text-foreground">
                              {area.name}
                            </span>
                            <span className="text-sm text-foreground tabular-nums w-8 text-right">
                              {field.value}
                            </span>
                          </div>
                          <p className="text-sm text-muted-foreground">
                            {area.description} {area.examples}
                          </p>
                          <Slider
                            min={1}
                            max={7}
                            step={1}
                            value={[field.value]}
                            onValueChange={([v]) => field.onChange(v)}
                            thumbLabel={`${area.name}: how much this appeals to you, 1 to 7`}
                            valueText={`${field.value} out of 7`}
                          />
                          <div className="flex justify-between text-xs text-muted-foreground">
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

            {/* Step 2: Work styles */}
            {step === 2 && (
              <div id="tour-styles" className="space-y-6">
                <div>
                  <Label className="text-base font-semibold text-foreground">
                    How do you like to work?
                  </Label>
                  <p className="text-sm text-muted-foreground mt-0.5">
                    Rate how much each describes you, from 1 (not at all) to 5
                    (very much).
                  </p>
                </div>
                {questionnaire.isError && (
                  <p role="alert" className="text-sm text-destructive">
                    Could not load the work styles. Refresh the page to try again.
                  </p>
                )}
                {questionnaire.isLoading && (
                  <p role="status" className="text-sm text-muted-foreground">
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
                            <div key={w.id} className="space-y-2">
                              <div className="flex items-center justify-between">
                                <span className="text-sm font-medium text-foreground">
                                  {w.name}
                                </span>
                                <span className="text-sm text-foreground tabular-nums w-8 text-right">
                                  {value}
                                </span>
                              </div>
                              <Slider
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
                              <div className="flex justify-between text-xs text-muted-foreground">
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

            {/* Step 3: Education */}
            {step === 3 && (
              <div className="space-y-3">
                <div>
                  <Label className="text-base font-semibold text-foreground">
                    Highest level of education
                  </Label>
                  <p className="text-sm text-muted-foreground mt-0.5">
                    Or your current level if still studying.
                  </p>
                </div>
                <Controller
                  control={control}
                  name="education_level"
                  render={({ field }) => (
                    <div role="radiogroup" aria-label="Highest level of education" className="grid gap-2">
                      {EDUCATION_OPTIONS.map((opt) => (
                        <label
                          key={opt.value}
                          className={cn(
                            "flex items-center gap-3 p-3 rounded-lg border-2 cursor-pointer transition-colors focus-within:ring-2 focus-within:ring-ring",
                            field.value === opt.value
                              ? "border-primary bg-primary/5"
                              : "border-border hover:border-primary/40",
                          )}
                        >
                          <input
                            type="radio"
                            className="sr-only"
                            name="education_level"
                            aria-label={opt.label}
                            value={opt.value}
                            checked={field.value === opt.value}
                            onChange={() => field.onChange(opt.value)}
                          />
                          <div
                            aria-hidden="true"
                            className={cn(
                              "h-4 w-4 rounded-full border-2 flex items-center justify-center shrink-0",
                              field.value === opt.value
                                ? "border-primary"
                                : "border-border",
                            )}
                          >
                            {field.value === opt.value && (
                              <div className="h-2 w-2 rounded-full bg-primary" />
                            )}
                          </div>
                          <span className="text-sm font-medium text-foreground">
                            {opt.label}
                          </span>
                        </label>
                      ))}
                    </div>
                  )}
                />
              </div>
            )}

            {/* Navigation */}
            <div className="flex items-center justify-between mt-8 pt-4 border-t border-border">
              <Button
                type="button"
                variant="ghost"
                onClick={back}
                disabled={step === 0}
                className="text-muted-foreground"
              >
                Back
              </Button>
              {step < STEPS.length - 1 ? (
                <Button
                  key="continue"
                  type="button"
                  onClick={next}
                  disabled={(step === 1 || step === 2) && questionnaire.isError}
                >
                  Continue →
                </Button>
              ) : (
                <Button key="submit" type="submit" disabled={questionnaire.isError}>See my results →</Button>
              )}
            </div>

            {submitError && (
              <p className="mt-3 text-sm text-center text-destructive">
                {submitError}
              </p>
            )}
          </form>
        </div>

        <p className="mt-4 text-center text-xs text-muted-foreground">
          Step {step + 1} of {STEPS.length}
        </p>
      </div>
    </div>
  );
}
