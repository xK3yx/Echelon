"use client";

import { ChevronLeft, ChevronRight } from "lucide-react";

import type { CareerResult } from "@/lib/types";
import { Button } from "@/components/ui/button";

/**
 * "n of N" with Previous and Next, in the stepping order (Strong, Stretch, Wildcard, brightest
 * first in each). "n of N" is the position, not a score.
 *
 * A career outside the order (a reserve, or one a steer moved out) keeps Previous/Next with no
 * position: Next goes to the first career, Previous to the last (R24a).
 *
 * The ends use aria-disabled, not disabled: disabling the button that has keyboard focus would
 * drop focus to the page.
 */
export function StepNav({
  order,
  code,
  onStep,
}: {
  order: CareerResult[];
  code: string;
  onStep: (code: string) => void;
}) {
  if (order.length === 0) return null;
  const i = order.findIndex((c) => c.code === code);
  const inOrder = i >= 0;
  const prev = inOrder ? order[i - 1] : order[order.length - 1];
  const next = inOrder ? order[i + 1] : order[0];
  return (
    <nav aria-label="Step through your careers" className="flex items-center gap-2">
      <p className="tnum mr-auto text-[13px] text-ink-2" aria-live="polite">
        {inOrder ? `${i + 1} of ${order.length}` : ""}
      </p>
      <Button
        variant="outline"
        size="sm"
        aria-disabled={!prev || undefined}
        aria-label={prev ? `Previous: ${prev.title}` : "Previous"}
        onClick={() => prev && onStep(prev.code)}
        className="gap-1 aria-disabled:cursor-default aria-disabled:opacity-50"
      >
        <ChevronLeft className="h-4 w-4" aria-hidden="true" />
        Previous
      </Button>
      <Button
        variant="outline"
        size="sm"
        aria-disabled={!next || undefined}
        aria-label={next ? `Next: ${next.title}` : "Next"}
        onClick={() => next && onStep(next.code)}
        className="gap-1 aria-disabled:cursor-default aria-disabled:opacity-50"
      >
        Next
        <ChevronRight className="h-4 w-4" aria-hidden="true" />
      </Button>
    </nav>
  );
}
