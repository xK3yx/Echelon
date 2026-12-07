"use client";

import { ChevronLeft, ChevronRight } from "lucide-react";

import type { CareerResult } from "@/lib/types";
import { Button } from "@/components/ui/button";

/**
 * "n of N" with Previous and Next, in the stepping order (Strong, Stretch, Wildcard, brightest
 * first in each). "n of N" is the position, not a score.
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
  const i = order.findIndex((c) => c.code === code);
  if (i < 0) return null;
  const prev = order[i - 1];
  const next = order[i + 1];
  return (
    <nav aria-label="Step through your careers" className="flex items-center gap-2">
      <p className="tnum mr-auto text-[13px] text-ink-2" aria-live="polite">
        {i + 1} of {order.length}
      </p>
      <Button
        variant="outline"
        size="sm"
        disabled={!prev}
        aria-label={prev ? `Previous: ${prev.title}` : "Previous"}
        onClick={() => prev && onStep(prev.code)}
        className="gap-1"
      >
        <ChevronLeft className="h-4 w-4" aria-hidden="true" />
        Previous
      </Button>
      <Button
        variant="outline"
        size="sm"
        disabled={!next}
        aria-label={next ? `Next: ${next.title}` : "Next"}
        onClick={() => next && onStep(next.code)}
        className="gap-1"
      >
        Next
        <ChevronRight className="h-4 w-4" aria-hidden="true" />
      </Button>
    </nav>
  );
}
