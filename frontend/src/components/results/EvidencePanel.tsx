"use client";

import * as React from "react";
import Link from "next/link";

import { TIER_LABEL } from "@/lib/families";
import {
  entryLine,
  gapNames,
  INTEREST_NAME,
  joinWords,
  onetSummary,
  transferredSkills,
} from "@/lib/evidence";
import type { CareerResult, SteerAction } from "@/lib/types";
import { cn } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { focusedClass } from "@/components/ui/focused";
import { RoutesHeadline } from "@/components/routes/RoutesHeadline";

/** Where a career's full page lives (Task 8 builds it). */
export function careerHref(recommendationId: string, code: string): string {
  return `/results/${encodeURIComponent(recommendationId)}/career/${encodeURIComponent(code)}`;
}

/** The tier as the person reads it ("Strong fit", or "More in Stretch" for a reserve). */
export function tierName(c: CareerResult): string | null {
  if (c.tier) return TIER_LABEL[c.tier];
  if (c.reserve) return `More in ${TIER_LABEL[c.reserve]}`;
  return null;
}

/** The evidence for one career, as lines a person reads. No scores. */
function EvidenceLines({ career }: { career: CareerResult }) {
  const ev = career.evidence;
  const skills = transferredSkills(career);
  const interests = ev.interest_codes
    .map((k) => INTEREST_NAME[k])
    .filter(Boolean);
  const gaps = gapNames(career).slice(0, 3);
  const onet = onetSummary(career, 4);

  return (
    <ul className="space-y-3 text-[15px] leading-normal text-ink">
      <li>
        {skills.length === 0 ? (
          "None of your skills matched this career's O*NET skills yet."
        ) : (
          <>
            Skills that transfer:{" "}
            <strong className="font-bold text-white user-content">
              {joinWords(skills)}
            </strong>
            {onet && <span className="text-ink-2"> ({onet})</span>}.
          </>
        )}
      </li>
      {interests.length > 0 && (
        <li>
          Matches your interest{interests.length > 1 ? "s" : ""},{" "}
          <strong className="font-bold text-white">
            {joinWords(interests)}
          </strong>
          .
        </li>
      )}
      {ev.styles_aligned.length > 0 && (
        <li>
          Work styles aligned:{" "}
          <strong className="font-bold text-white">
            {ev.styles_aligned.slice(0, 3).join(", ")}
          </strong>
          .
        </li>
      )}
      <li>
        {gaps.length === 0 ? (
          "No gaps found in the O*NET data."
        ) : (
          <>
            The gap:{" "}
            <strong className="font-bold text-white">{gaps.join(", ")}</strong>.
          </>
        )}
      </li>
    </ul>
  );
}

interface EvidencePanelProps {
  career: CareerResult;
  recommendationId: string;
  /** The heading level for the title: 2 in the page's panel, 3 inside the list. */
  level?: 2 | 3;
  /** Present on the owner's page: enables steering. */
  onSteer?: (code: string, action: SteerAction) => void;
  busy?: boolean;
  /** The career is the one in focus (its tier name takes the focused mark). */
  focused?: boolean;
  /** Slot for StepNav, above the steering buttons. */
  nav?: React.ReactNode;
  /** Extra controls after the steering buttons (e.g. "Close this career"). */
  footer?: React.ReactNode;
  /** Links to the owner's career page ("Open", "Routes in"). Off on the share page, which
   * shows Routes in itself and must not point at an owner-scoped page. */
  links?: boolean;
  className?: string;
}

/**
 * The focused career's evidence: tier, O*NET code and family; skills that transfer, interest
 * match, styles aligned and the gap; the explanation; steering; the link to the full page.
 */
export function EvidencePanel({
  career,
  recommendationId,
  level = 2,
  onSteer,
  busy,
  focused = true,
  nav,
  footer,
  links = true,
  className,
}: EvidencePanelProps) {
  const H = level === 2 ? "h2" : "h3";
  const tier = tierName(career);
  return (
    <div className={cn("flex flex-col gap-6", className)}>
      <div>
        <H
          id={`career-${career.code}`}
          tabIndex={-1}
          className="scroll-mt-20 text-balance break-words font-serif text-[34px] font-semibold leading-[1.1] text-white md:text-[40px]"
        >
          {career.title}
        </H>
        <p className="mt-2 text-[13px] text-ink-2">
          {tier && (
            <>
              <span
                className={cn(
                  "font-serif text-[15px] italic text-ink",
                  focusedClass(focused),
                )}
              >
                {tier}
              </span>
              {" · "}
            </>
          )}
          <span className="tnum">O*NET {career.code}</span>
          {" · "}
          {career.family}
        </p>
        {entryLine(career) && (
          <p className="mt-2 text-[15px] leading-normal text-ink">
            {entryLine(career)}
          </p>
        )}
      </div>

      <EvidenceLines career={career} />

      <p className="text-[15px] leading-normal text-ink-2 user-content">
        {career.explanation}
      </p>

      {links && (
        <RoutesHeadline
          code={career.code}
          href={careerHref(recommendationId, career.code)}
          before={
            <Link
              href={careerHref(recommendationId, career.code)}
              className="text-[15px] text-ink underline underline-offset-4 hover:text-white"
            >
              Open {career.title}
            </Link>
          }
        />
      )}

      {(nav || onSteer || footer) && (
        <div className="mt-auto space-y-4 border-t border-rule pt-4">
          {nav}
          {onSteer && (
            <div className="flex flex-wrap gap-2">
              <Button
                variant="steer"
                aria-disabled={busy || undefined}
                aria-label={`More like this: ${career.title}`}
                onClick={() => !busy && onSteer(career.code, "more")}
                className="aria-disabled:opacity-50"
              >
                More like this
              </Button>
              <Button
                variant="outline"
                aria-disabled={busy || undefined}
                aria-label={`Not for me: ${career.title}`}
                onClick={() => !busy && onSteer(career.code, "less")}
                className="aria-disabled:opacity-50"
              >
                Not for me
              </Button>
            </div>
          )}
          {footer}
        </div>
      )}
    </div>
  );
}
