"use client";

import * as React from "react";
import { useQuery } from "@tanstack/react-query";
import {
  ChevronDown,
  ExternalLink,
  Loader2,
  RotateCcw,
  ThumbsDown,
  ThumbsUp,
} from "lucide-react";

import { api } from "@/lib/api";
import { formatMinutes, PROVIDER_LABEL } from "@/lib/format";
import { cn } from "@/lib/utils";
import type { CareerResult, PathStep, SteerAction } from "@/lib/types";
import { Button } from "@/components/ui/button";

// ── Learning path ───────────────────────────────────────────────────────────

function PathSteps({ steps }: { steps: PathStep[] }) {
  if (steps.length === 0) {
    return (
      <p className="text-sm text-muted-foreground">
        No gaps to close for this career, so there is no path to show.
      </p>
    );
  }
  return (
    <ol className="space-y-4">
      {steps.map((step) => (
        <li key={step.gap.element_id}>
          <p className="text-sm font-medium text-foreground">
            {step.gap.element_name}
          </p>
          {step.minutes !== null && (
            <p className="text-xs text-muted-foreground mt-0.5">
              {formatMinutes(step.minutes)}, based on course length
            </p>
          )}
          {step.courses.length === 0 ? (
            <p className="text-sm text-muted-foreground mt-1">
              No courses found for this gap.
            </p>
          ) : (
            <ul className="mt-2 space-y-2">
              {step.courses.map((c) => (
                <li key={c.url}>
                  <a
                    href={c.url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex items-start gap-1.5 text-sm text-primary underline-offset-2 hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring rounded-sm"
                  >
                    <span className="user-content">{c.title}</span>
                    <ExternalLink className="h-3.5 w-3.5 mt-0.5 shrink-0" aria-hidden="true" />
                    <span className="sr-only">(opens in a new tab)</span>
                  </a>
                  <span className="text-xs text-muted-foreground ml-2">
                    {PROVIDER_LABEL[c.provider] ?? c.provider}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </li>
      ))}
    </ol>
  );
}

function LivePath({
  recommendationId,
  code,
  stored,
}: {
  recommendationId: string;
  code: string;
  stored: PathStep[] | null;
}) {
  const { data, isLoading, isError, refetch } = useQuery({
    queryKey: ["path", recommendationId, code],
    queryFn: () => api.getPath(recommendationId, code),
    initialData: stored ?? undefined,
    staleTime: Infinity,
  });

  if (isLoading) {
    return (
      <p role="status" className="flex items-center gap-2 text-sm text-muted-foreground">
        <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
        Building your learning path. The first time can take a few seconds.
      </p>
    );
  }
  if (isError || !data) {
    return (
      <div role="alert" className="text-sm">
        <p className="text-destructive">Could not build the learning path.</p>
        <Button variant="outline" size="sm" className="mt-2" onClick={() => refetch()}>
          Try again
        </Button>
      </div>
    );
  }
  return <PathSteps steps={data} />;
}

function LearningPath({
  career,
  recommendationId,
}: {
  career: CareerResult;
  recommendationId?: string;
}) {
  const [open, setOpen] = React.useState(false);
  const panelId = `path-${career.code}`;
  // Read-only pages never build paths; they show one only if it is stored.
  if (!recommendationId && career.path === null) return null;

  return (
    <div className="mt-4 border-t border-border pt-3">
      <button
        type="button"
        aria-expanded={open}
        aria-controls={panelId}
        onClick={() => setOpen((o) => !o)}
        className="flex items-center gap-1.5 text-sm font-medium text-foreground rounded-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
      >
        <ChevronDown
          className={cn("h-4 w-4 transition-transform", open && "rotate-180")}
          aria-hidden="true"
        />
        Learning path
        <span className="sr-only"> for {career.title}</span>
      </button>
      {open && (
        <div id={panelId} className="mt-3">
          {recommendationId ? (
            <LivePath
              recommendationId={recommendationId}
              code={career.code}
              stored={career.path}
            />
          ) : (
            <PathSteps steps={career.path ?? []} />
          )}
        </div>
      )}
    </div>
  );
}

// ── Card ────────────────────────────────────────────────────────────────────

interface CareerCardProps {
  career: CareerResult;
  /** Present on the owner's page only: enables steering and path building. */
  recommendationId?: string;
  onSteer?: (code: string, action: SteerAction) => void;
  busy?: boolean;
}

export function CareerCard({
  career,
  recommendationId,
  onSteer,
  busy,
}: CareerCardProps) {
  const ev = career.evidence;
  const steerable = Boolean(recommendationId && onSteer);

  return (
    <article
      aria-labelledby={`career-${career.code}`}
      className="bg-card rounded-xl border border-border shadow-sm p-5"
    >
      <h3
        id={`career-${career.code}`}
        tabIndex={-1}
        className="text-lg font-bold text-foreground leading-tight break-words focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring rounded-sm"
      >
        {career.title}
      </h3>
      <p className="mt-1 text-sm text-muted-foreground">
        {career.family}
        {ev.job_zone_label && <> &middot; {ev.job_zone_label}</>}
      </p>

      <p className="mt-3 text-sm text-foreground leading-relaxed user-content">
        {career.explanation}
      </p>

      <div className="mt-4 grid gap-4 sm:grid-cols-2">
        <div>
          <h4 className="text-sm font-semibold text-foreground">
            Your transferable skills
          </h4>
          {ev.transferable.length === 0 ? (
            <p className="mt-1 text-sm text-muted-foreground">
              None of your skills matched this career&apos;s O*NET skills.
            </p>
          ) : (
            <ul className="mt-1 space-y-1">
              {ev.transferable.map((t) => (
                <li
                  key={`${t.user_skill}-${t.element_id}`}
                  className="text-sm text-muted-foreground"
                >
                  <span className="text-foreground user-content">{t.user_skill}</span>
                  {" → "}
                  {t.element_name}
                </li>
              ))}
            </ul>
          )}
        </div>
        <div>
          <h4 className="text-sm font-semibold text-foreground">Gaps to close</h4>
          {ev.gaps.length === 0 ? (
            <p className="mt-1 text-sm text-muted-foreground">
              No gaps found in the O*NET data.
            </p>
          ) : (
            <ul className="mt-1 space-y-1">
              {ev.gaps.map((g) => (
                <li key={g.element_id} className="text-sm text-muted-foreground">
                  <span className="text-foreground">{g.element_name}</span>
                  {g.level_required !== null && (
                    <span className="block text-xs">
                      O*NET level required: {g.level_required}
                    </span>
                  )}
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>

      {steerable && (
        <div className="mt-4 flex flex-wrap gap-2">
          <Button
            variant="outline"
            size="sm"
            className="gap-1.5"
            disabled={busy}
            aria-label={`More like this: ${career.title}`}
            onClick={() => onSteer?.(career.code, "more")}
          >
            <ThumbsUp className="h-3.5 w-3.5" aria-hidden="true" />
            More like this
          </Button>
          <Button
            variant="outline"
            size="sm"
            className="gap-1.5"
            disabled={busy}
            aria-label={`Not for me: ${career.title}`}
            onClick={() => onSteer?.(career.code, "less")}
          >
            <ThumbsDown className="h-3.5 w-3.5" aria-hidden="true" />
            Not for me
          </Button>
        </div>
      )}

      <LearningPath career={career} recommendationId={recommendationId} />
    </article>
  );
}

export function DismissedRow({
  career,
  onRestore,
  busy,
}: {
  career: CareerResult;
  onRestore: (code: string) => void;
  busy?: boolean;
}) {
  return (
    <li className="flex items-center justify-between gap-3 bg-card rounded-xl border border-border px-4 py-3">
      <div className="min-w-0">
        <p className="text-sm font-medium text-foreground break-words">
          {career.title}
        </p>
        <p className="text-sm text-muted-foreground">{career.family}</p>
      </div>
      <Button
        variant="outline"
        size="sm"
        className="gap-1.5 shrink-0"
        disabled={busy}
        aria-label={`Restore ${career.title}`}
        onClick={() => onRestore(career.code)}
      >
        <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
        Restore
      </Button>
    </li>
  );
}
