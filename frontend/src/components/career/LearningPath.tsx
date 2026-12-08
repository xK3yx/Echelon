"use client";

import * as React from "react";
import { useQuery } from "@tanstack/react-query";
import { ExternalLink } from "lucide-react";

import { api } from "@/lib/api";
import { formatMinutes, PROVIDER_LABEL } from "@/lib/format";
import type { CareerResult, PathStep } from "@/lib/types";
import { Button } from "@/components/ui/button";

/**
 * Courses for each gap. A course's length shows only as its provider gives it; there is no
 * total time to close a gap and no week count (the world's no-invented-durations rule).
 */
function PathSteps({ steps }: { steps: PathStep[] }) {
  // A skill and a knowledge area can share a name ("Mathematics"); qualify those by kind.
  const counts = new Map<string, number>();
  for (const s of steps) counts.set(s.gap.element_name, (counts.get(s.gap.element_name) ?? 0) + 1);
  const heading = (g: PathStep["gap"]) =>
    (counts.get(g.element_name) ?? 0) > 1 ? `${g.element_name} (${g.kind})` : g.element_name;
  return (
    <ol className="space-y-6">
      {steps.map((step) => (
        <li key={step.gap.element_id} className="space-y-2">
          <h3 className="font-serif text-[15px] font-normal uppercase tracking-[0.1em] leading-snug text-white">{heading(step.gap)}</h3>
          {step.courses.length === 0 ? (
            <p className="text-ink-2">No courses found for this gap.</p>
          ) : (
            <ul className="space-y-3">
              {step.courses.map((c) => {
                const provider = PROVIDER_LABEL[c.provider] ?? c.provider;
                return (
                  <li key={c.url}>
                    <a
                      href={c.url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="inline-flex items-start gap-1.5 text-ink underline underline-offset-4 hover:text-white"
                    >
                      <span className="user-content">{c.title}</span>
                      <ExternalLink className="mt-1.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                      <span className="sr-only"> (opens in a new tab)</span>
                    </a>
                    <p className="text-[13px] text-ink-2">
                      {provider}
                      {c.duration_minutes != null && ` · ${formatMinutes(c.duration_minutes)}`}
                    </p>
                  </li>
                );
              })}
            </ul>
          )}
        </li>
      ))}
    </ol>
  );
}

export function LearningPath({
  career,
  recommendationId,
}: {
  career: CareerResult;
  recommendationId: string;
}) {
  const hasGaps = career.evidence.gaps.length > 0;
  const { data, isLoading, isError, refetch } = useQuery({
    queryKey: ["path", recommendationId, career.code],
    queryFn: () => api.getPath(recommendationId, career.code),
    initialData: career.path ?? undefined,
    staleTime: Infinity,
    enabled: hasGaps,
  });

  if (!hasGaps) {
    return <p>No gaps to close for this career, so there is no path to show.</p>;
  }
  if (data && data.length === 0) {
    return <p className="text-ink-2">No courses found for these gaps right now.</p>;
  }
  if (isLoading) {
    return (
      <p role="status" className="text-ink-2">
        Finding courses for each gap. The first time can take a few seconds.
      </p>
    );
  }
  if (isError || !data) {
    return (
      <div role="alert" className="space-y-3">
        <p>Could not build the learning path.</p>
        <Button variant="outline" onClick={() => refetch()}>
          Try again
        </Button>
      </div>
    );
  }
  return <PathSteps steps={data} />;
}
