"use client";

import * as React from "react";
import Joyride, {
  ACTIONS,
  type CallBackProps,
  ORIGIN,
  STATUS,
  type Step,
} from "react-joyride";

import { TOKENS } from "@/lib/tokens";

const STORAGE_PREFIX = "echelon_tour_completed";
// Set when the person turns the tour down: no step's tour opens again.
const DISMISSED_KEY = "echelon_tour_dismissed";

const INTRO: Step[] = [
  {
    target: "body",
    placement: "center",
    disableBeacon: true,
    title: "Welcome to Echelon",
    content:
      "A short tour of the profile. It takes under a minute, and you can skip it at any time.",
  },
  {
    target: "#tour-steps",
    placement: "bottom",
    disableBeacon: true,
    title: "Three steps",
    content:
      "Three steps: your skills or resume and your education, then your interests, then how you like to work. Each finished step adds a star to your sky. Choose \"See my results\" on the last step.",
  },
  {
    target: "#tour-resume",
    placement: "bottom",
    disableBeacon: true,
    title: "Import from your resume",
    content:
      "Drop a PDF, DOCX or TXT resume and Echelon fills in your skills and education. Optional: you can type them instead.",
  },
  {
    target: "#tour-skills",
    placement: "bottom",
    disableBeacon: true,
    title: "Add your skills",
    content:
      "Type your skills one at a time, or pick from the suggestions. Echelon matches them to O*NET's own skill list, so plain names work best.",
  },
  {
    target: "#tour-education",
    placement: "top",
    disableBeacon: true,
    title: "Your education",
    content:
      "Your highest level, or your current one if you are still studying. Echelon uses it to say when a career usually needs more.",
  },
];

/** The tour's steps for each profile step (0: skills or resume, and education; 1: interests;
 * 2: work style). Every profile step has its own. */
export const TOUR_STEPS: Record<number, Step[]> = {
  0: INTRO,
  1: [
    {
      target: "#tour-interests",
      placement: "top",
      disableBeacon: true,
      title: "Say what appeals to you",
      content:
        "Rate each kind of work. There are no wrong answers; this is how Echelon finds careers whose day-to-day work suits you.",
    },
  ],
  2: [
    {
      target: "#tour-styles",
      placement: "top",
      disableBeacon: true,
      title: "Describe how you work",
      content:
        "Rate how much each work style describes you, from 1 to 5. Leave the ones you are unsure about in the middle.",
    },
  ],
};

export function OnboardingTour({ step = 0 }: { step?: number }) {
  const [run, setRun] = React.useState(false);
  const [steps, setSteps] = React.useState<Step[]>([]);
  const storageKey = step === 0 ? STORAGE_PREFIX : `${STORAGE_PREFIX}_${step}`;

  React.useEffect(() => {
    if (typeof window === "undefined") return;
    setRun(false);
    const done =
      localStorage.getItem(DISMISSED_KEY) ?? localStorage.getItem(storageKey);
    // Keep only the steps whose target is on the page right now, so the tour
    // never points at something that is missing.
    const present = (TOUR_STEPS[step] ?? []).filter(
      (st) =>
        typeof st.target !== "string" || document.querySelector(st.target) !== null,
    );
    setSteps(present);
    if (!done && present.length > 0) setRun(true);
  }, [step, storageKey]);

  const handleCallback = (data: CallBackProps) => {
    const { status, type } = data;
    if (type === "error:target_not_found") return;
    // The close button and Escape turn the tour down as "Skip tour" does. A click beside
    // the tip does not: that is too easy to do by accident.
    const closed = data.action === ACTIONS.CLOSE && data.origin !== ORIGIN.OVERLAY;
    if (status === STATUS.SKIPPED || closed) {
      localStorage.setItem(DISMISSED_KEY, "1");
      setRun(false);
    } else if (status === STATUS.FINISHED) {
      localStorage.setItem(storageKey, "1");
      setRun(false);
    }
  };

  return (
    <Joyride
      key={step}
      steps={steps}
      run={run}
      continuous
      showSkipButton
      callback={handleCallback}
      styles={{
        options: {
          primaryColor: TOKENS.white,
          backgroundColor: TOKENS.panel,
          textColor: TOKENS.ink,
          arrowColor: TOKENS.panel,
          overlayColor: `${TOKENS.ground}b3`,
          zIndex: 9999,
        },
        tooltip: {
          borderRadius: 2,
          border: `1px solid ${TOKENS.edge}`,
          fontFamily: "var(--font-sans)",
          padding: 20,
        },
        tooltipTitle: {
          fontFamily: "var(--font-serif)",
          fontSize: "22px",
          fontWeight: 600,
          color: TOKENS.white,
          textAlign: "left",
          marginBottom: "6px",
        },
        tooltipContent: {
          fontSize: "15px",
          lineHeight: 1.5,
          textAlign: "left",
          padding: "4px 0",
        },
        buttonNext: {
          borderRadius: 2,
          backgroundColor: TOKENS.white,
          color: TOKENS.ground,
          fontSize: "14px",
          fontWeight: 700,
          padding: "12px 16px",
        },
        buttonBack: {
          fontSize: "14px",
          color: TOKENS.ink,
          padding: "12px 12px",
        },
        buttonSkip: {
          fontSize: "14px",
          color: TOKENS.ink2,
          padding: "12px 8px",
        },
        buttonClose: {
          color: TOKENS.ink2,
        },
      }}
      locale={{
        back: "Back",
        close: "Close",
        last: "Done",
        next: "Next",
        skip: "Skip tour",
      }}
    />
  );
}
