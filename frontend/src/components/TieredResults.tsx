"use client";

import * as React from "react";
import { useQuery } from "@tanstack/react-query";
import { Loader2, Search, X } from "lucide-react";

import { api } from "@/lib/api";
import {
  MIN_QUERY_LENGTH,
  PLACE_LABEL,
  searchCareers,
  searchEntries,
  type SearchEntry,
} from "@/lib/careerSearch";
import { ONET_ATTRIBUTION } from "@/lib/format";
import type { CareerResult, ResultsV2, SteerAction, Tier } from "@/lib/types";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { CareerCard, DismissedRow } from "@/components/CareerCard";

type ReserveTier = Exclude<Tier, "strong">;

/** Lead line over a tier's "Show more" list. */
const MORE_LEAD: Record<ReserveTier, string> = {
  stretch:
    "Ranked by fit. Includes careers that also met the Strong bar but did not fit in the top three.",
  wildcard:
    "Ranked by fit. These also met the Wildcard bar but did not make the shortlist above.",
};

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

// A stable number per results object: the same object always gets the same number, and a new
// object (every steer returns one) gets a new number. Nothing is mutated during render.
const resultVersions = new WeakMap<ResultsV2, number>();
let nextResultVersion = 0;
function resultVersion(result: ResultsV2): number {
  let v = resultVersions.get(result);
  if (v === undefined) {
    v = ++nextResultVersion;
    resultVersions.set(result, v);
  }
  return v;
}

/** Find a career in the results; a hit with no card of its own is fetched and shown here. */
function CareerSearch({
  result,
  recommendationId,
  onSteer,
  busy,
  onReveal,
}: {
  result: ResultsV2;
  recommendationId: string;
  onSteer?: (code: string, action: SteerAction) => void;
  busy?: boolean;
  onReveal: (entry: SearchEntry) => void;
}) {
  const [query, setQuery] = React.useState("");
  const [picked, setPicked] = React.useState<string | null>(null);
  const entries = React.useMemo(() => searchEntries(result), [result]);
  const hits = React.useMemo(() => searchCareers(entries, query), [entries, query]);
  const typed = query.trim().length;

  const version = React.useMemo(() => resultVersion(result), [result]);

  const card = useQuery({
    // The results object changes on every steer, so the key moves with it and a card never
    // outlives the steering it was built under.
    queryKey: ["career", recommendationId, picked, version],
    queryFn: () => api.getCareer(recommendationId, picked as string),
    enabled: picked !== null,
    staleTime: Infinity,
  });

  // Move focus to the loaded card's heading so a screen reader announces it.
  const cardCode = card.data?.code;
  React.useEffect(() => {
    if (cardCode) document.getElementById(`career-${cardCode}`)?.focus({ preventScroll: false });
  }, [cardCode]);

  const choose = (entry: SearchEntry) => {
    if (entry.hasCard) {
      setPicked(null);
      onReveal(entry);
    } else {
      setPicked(entry.code);
    }
  };
  // A steer rewrites the results, so a card fetched before it would be out of date.
  const steer = onSteer
    ? (code: string, action: SteerAction) => {
        setPicked(null);
        onSteer(code, action);
      }
    : undefined;

  return (
    <section aria-labelledby="career-search-label">
      <label
        id="career-search-label"
        htmlFor="career-search"
        className="text-sm font-semibold text-foreground"
      >
        Find a career in your results
      </label>
      <div className="relative mt-2">
        <Search
          className="absolute left-3 top-3 h-4 w-4 text-muted-foreground"
          aria-hidden="true"
        />
        <Input
          id="career-search"
          type="search"
          autoComplete="off"
          value={query}
          placeholder="Try a job title, such as electric"
          aria-describedby="career-search-status"
          className="pl-9"
          onChange={(e) => {
            setQuery(e.target.value);
            setPicked(null);
          }}
          onKeyDown={(e) => {
            if (e.key === "Escape") {
              setQuery("");
              setPicked(null);
            }
          }}
        />
      </div>
      <p
        id="career-search-status"
        role="status"
        aria-live="polite"
        className="mt-2 text-sm text-muted-foreground"
      >
        {typed === 0
          ? "Searches every career that passed a tier, including those not shown below."
          : typed < MIN_QUERY_LENGTH
            ? `Type at least ${MIN_QUERY_LENGTH} letters.`
            : hits.length === 0
              ? "No careers match."
              : `${hits.length} ${hits.length === 1 ? "career matches" : "careers match"}`}
      </p>

      {hits.length > 0 && (
        <ul className="mt-2 divide-y divide-border rounded-xl border border-border bg-card">
          {hits.map((h) => (
            <li key={h.code}>
              <button
                type="button"
                aria-current={picked === h.code ? "true" : undefined}
                onClick={() => choose(h)}
                className="flex w-full items-baseline justify-between gap-3 px-4 py-2.5 text-left text-sm first:rounded-t-xl last:rounded-b-xl hover:bg-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              >
                <span className="min-w-0 break-words font-medium text-foreground">
                  {h.title}
                </span>
                <span className="shrink-0 text-xs text-muted-foreground">
                  {PLACE_LABEL[h.place]}
                </span>
              </button>
            </li>
          ))}
        </ul>
      )}

      {picked !== null && (
        <div className="mt-4">
          {card.isLoading && (
            <p role="status" className="flex items-center gap-2 text-sm text-muted-foreground">
              <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
              Loading this career.
            </p>
          )}
          {card.isError && (
            <div role="alert" className="text-sm">
              <p className="text-destructive">Could not load that career.</p>
              <Button variant="outline" size="sm" className="mt-2" onClick={() => card.refetch()}>
                Try again
              </Button>
            </div>
          )}
          {card.data && (
            <div className="space-y-2">
              <CareerCard
                career={card.data}
                recommendationId={recommendationId}
                onSteer={steer}
                busy={busy}
              />
              <Button
                variant="outline"
                size="sm"
                className="gap-1.5"
                onClick={() => setPicked(null)}
              >
                <X className="h-3.5 w-3.5" aria-hidden="true" />
                Close this career
              </Button>
            </div>
          )}
        </div>
      )}
    </section>
  );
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
  const [open, setOpen] = React.useState<Record<ReserveTier, boolean>>({
    stretch: false,
    wildcard: false,
  });
  const [target, setTarget] = React.useState<string | null>(null);

  // Scroll to a career chosen in the search once its list has expanded and rendered.
  React.useEffect(() => {
    if (target === null) return;
    const heading = document.getElementById(`career-${target}`);
    if (heading) {
      const calm = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
      heading.scrollIntoView({ block: "center", behavior: calm ? "auto" : "smooth" });
      heading.focus({ preventScroll: true });
    }
    setTarget(null);
  }, [target, open]);

  const reveal = (entry: SearchEntry) => {
    if (entry.place === "more-stretch") setOpen((o) => ({ ...o, stretch: true }));
    if (entry.place === "more-wildcard") setOpen((o) => ({ ...o, wildcard: true }));
    setTarget(entry.code);
  };

  return (
    <div className="space-y-10">
      {recommendationId && (
        <CareerSearch
          result={result}
          recommendationId={recommendationId}
          onSteer={onSteer}
          busy={busy}
          onReveal={reveal}
        />
      )}

      {TIERS.map(({ tier, title, blurb, empty }) => {
        const items = shown.filter((c) => c.tier === tier);
        const more =
          tier === "strong" ? [] : shown.filter((c) => !c.tier && c.reserve === tier);
        const listId = `more-${tier}`;
        return (
          <section key={tier} aria-labelledby={`tier-${tier}`}>
            <h2 id={`tier-${tier}`} className="text-xl font-bold text-foreground">
              {title}
            </h2>
            <p className="mt-1 text-sm text-muted-foreground">{blurb}</p>
            {items.length === 0 && more.length === 0 ? (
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
            {tier !== "strong" && more.length > 0 && (
              <div className="mt-4">
                <Button
                  variant="outline"
                  size="sm"
                  aria-expanded={open[tier]}
                  aria-controls={listId}
                  onClick={() => setOpen((o) => ({ ...o, [tier]: !o[tier] }))}
                >
                  {open[tier] ? "Show fewer" : `Show ${more.length} more`}
                </Button>
                <div id={listId} hidden={!open[tier]} className="mt-4">
                  {open[tier] && (
                    <>
                      <p className="text-sm text-muted-foreground">{MORE_LEAD[tier]}</p>
                      <div className="mt-4 space-y-4">
                        {more.map((c) => (
                          <CareerCard
                            key={c.code}
                            career={c}
                            recommendationId={recommendationId}
                            onSteer={onSteer}
                            busy={busy}
                          />
                        ))}
                      </div>
                    </>
                  )}
                </div>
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
