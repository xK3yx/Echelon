import * as React from "react";

import { ONET_ATTRIBUTION } from "@/lib/format";
import type { CareerResult, ResultsV2, SteerAction, Tier } from "@/lib/types";
import { CareerCard, DismissedRow } from "@/components/CareerCard";

const TIERS: Array<{ tier: Tier; title: string; blurb: string; empty: string }> = [
  {
    tier: "strong",
    title: "Strong fit",
    blurb: "Your skills, interests and work style line up closely with these.",
    empty:
      "Nothing reached a strong fit for this profile. The careers below are still worth a look.",
  },
  {
    tier: "stretch",
    title: "Stretch",
    blurb: "A real fit with a few gaps to close.",
    empty: "No stretch options this time.",
  },
  {
    tier: "wildcard",
    title: "Wildcard",
    blurb: "Less obvious directions that your interests and work style point to.",
    empty: "No wildcards this time.",
  },
];

export function isV2(result: unknown): result is ResultsV2 {
  return (
    typeof result === "object" &&
    result !== null &&
    (result as { version?: number }).version === 2
  );
}

interface TieredResultsProps {
  result: ResultsV2;
  recommendationId?: string;
  onSteer?: (code: string, action: SteerAction) => void;
  /** True while any steer request is in flight; disables every steer button. */
  busy?: boolean;
  /** Show the owner's dismissed careers (never on the public page). */
  showDismissed?: boolean;
}

export function TieredResults({
  result,
  recommendationId,
  onSteer,
  busy,
  showDismissed,
}: TieredResultsProps) {
  const shown = result.careers.filter((c) => !c.dismissed);
  const dismissed: CareerResult[] = result.careers.filter((c) => c.dismissed);

  return (
    <div className="space-y-10">
      {TIERS.map(({ tier, title, blurb, empty }) => {
        const items = shown.filter((c) => c.tier === tier);
        return (
          <section key={tier} aria-labelledby={`tier-${tier}`}>
            <h2 id={`tier-${tier}`} className="text-xl font-bold text-foreground">
              {title}
            </h2>
            <p className="mt-1 text-sm text-muted-foreground">{blurb}</p>
            {items.length === 0 ? (
              <p className="mt-3 text-sm text-muted-foreground border border-dashed border-border rounded-xl p-4">
                {empty}
              </p>
            ) : (
              <div className="mt-4 space-y-4">
                {items.map((c) => (
                  <CareerCard
                    key={c.code}
                    career={c}
                    recommendationId={recommendationId}
                    onSteer={onSteer}
                    busy={busy}
                  />
                ))}
              </div>
            )}
          </section>
        );
      })}

      {showDismissed && dismissed.length > 0 && (
        <section aria-labelledby="dismissed">
          <h2 id="dismissed" className="text-xl font-bold text-foreground">
            Dismissed
          </h2>
          <p className="mt-1 text-sm text-muted-foreground">
            Careers you marked &ldquo;Not for me&rdquo;. Restore one to bring it back.
          </p>
          <ul className="mt-4 space-y-2">
            {dismissed.map((c) => (
              <DismissedRow
                key={c.code}
                career={c}
                busy={busy}
                onRestore={(code) => onSteer?.(code, "restore")}
              />
            ))}
          </ul>
        </section>
      )}

      {result.unmatched_skills.length > 0 && (
        <section aria-labelledby="unmatched">
          <h2 id="unmatched" className="text-xl font-bold text-foreground">
            Not matched to O*NET
          </h2>
          <p className="mt-1 text-sm text-muted-foreground">
            These skills could not be placed on O*NET&apos;s skill list, so they did not
            count towards any match.
          </p>
          <ul className="mt-3 flex flex-wrap gap-2">
            {result.unmatched_skills.map((s) => (
              <li
                key={s}
                className="px-2.5 py-1 rounded-full border border-border text-sm text-foreground user-content"
              >
                {s}
              </li>
            ))}
          </ul>
        </section>
      )}

      <p className="text-xs text-muted-foreground text-center pt-4 border-t border-border">
        {ONET_ATTRIBUTION}
      </p>
    </div>
  );
}
