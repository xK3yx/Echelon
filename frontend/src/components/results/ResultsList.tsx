"use client";

/**
 * The list view: the full equivalent of the star chart for keyboard and screen-reader users.
 * Tiers in order, brightest first; each row a star marker sized by fit, the title, one line of
 * evidence and the family. The focused row carries the focused edge (coral, R20). Then "Show
 * more" per tier, the reserve search, and the dismissed careers with Restore.
 */
import * as React from "react";
import { useQuery } from "@tanstack/react-query";
import { Search, X } from "lucide-react";

import { api } from "@/lib/api";
import {
  MIN_QUERY_LENGTH,
  PLACE_LABEL,
  searchCareers,
  searchEntries,
  type SearchEntry,
} from "@/lib/careerSearch";
import { evidenceLine, isShown, reserveCareers, tierCareers } from "@/lib/evidence";
import { TIER_LABEL, TIER_ORDER } from "@/lib/families";
import type { CareerResult, ResultsV2, SteerAction, Tier } from "@/lib/types";
import { cn } from "@/lib/utils";
import { starOpacity, starRadius } from "@/components/chart/geometry";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { focusedClass } from "@/components/ui/focused";
import { EvidencePanel } from "@/components/results/EvidencePanel";

type ReserveTier = Exclude<Tier, "strong">;

const TIER_BLURB: Record<Tier, string> = {
  strong: "Your skills, interests and work style line up closely with these.",
  stretch: "A real fit with a few gaps to close.",
  wildcard: "Less obvious directions that your interests and work style point to.",
};

const TIER_EMPTY: Record<Tier, string> = {
  strong: "Nothing reached a strong fit for this profile. The careers below are still worth a look.",
  stretch: "No stretch options this time.",
  wildcard: "No wildcards this time.",
};

/** Lead line over a tier's "Show more" list. */
const MORE_LEAD: Record<ReserveTier, string> = {
  stretch:
    "Ranked by fit. Includes careers that also met the Strong bar but did not fit in the top three.",
  wildcard:
    "Ranked by fit. These also met the Wildcard bar but did not make the shortlist above.",
};

export const rowId = (code: string) => `row-${code}`;

/** The row's star: radius and brightness from fit, on the chart's own scale. Never a number. */
function StarMarker({ r, opacity, bright }: { r: number; opacity: number; bright: boolean }) {
  return (
    <svg width="16" height="16" viewBox="-8 -8 16 16" aria-hidden="true" className="shrink-0">
      <circle r={r} className={bright ? "fill-white" : "fill-ink"} style={{ opacity }} />
    </svg>
  );
}

function CareerRow({
  career,
  focused,
  scale,
  onFocus,
}: {
  career: CareerResult;
  focused: boolean;
  scale: { lo: number; hi: number };
  onFocus: (code: string) => void;
}) {
  return (
    <li className="border-b border-rule">
      <button
        type="button"
        id={rowId(career.code)}
        aria-current={focused ? "true" : undefined}
        onClick={() => onFocus(career.code)}
        className={cn(
          "grid w-full grid-cols-[16px_1fr] items-center gap-x-3 border-l-[3px] border-l-transparent py-3 pl-3 pr-2 text-left hover:bg-panel md:grid-cols-[16px_1fr_auto]",
          focusedClass(focused, "edge"),
        )}
      >
        <StarMarker
          r={starRadius(career.fit, scale.lo, scale.hi)}
          opacity={focused ? 1 : starOpacity(career.fit, scale.lo, scale.hi)}
          bright={career.tier === "strong"}
        />
        <span className="min-w-0">
          <span className="block break-words text-[15px] font-medium text-white">
            {career.title}
          </span>
          <span className="block text-[13px] text-ink-2">{evidenceLine(career)}</span>
        </span>
        <span className="col-start-2 text-[13px] text-ink-2 md:col-start-3 md:text-right">
          {career.family}
        </span>
      </button>
    </li>
  );
}

/** Find a career in the results; an index-only hit is fetched and shown here. */
function ReserveSearch({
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

  const card = useQuery({
    // A steer rewrites the results; the key moves with the shown careers so a card never
    // outlives the steering it was built under.
    queryKey: ["career", recommendationId, picked, result.careers.map((c) => c.code).join()],
    queryFn: () => api.getCareer(recommendationId, picked as string),
    enabled: picked !== null,
    staleTime: Infinity,
  });

  const cardCode = card.data?.code;
  React.useEffect(() => {
    if (cardCode) document.getElementById(`career-${cardCode}`)?.focus();
  }, [cardCode]);

  const choose = (entry: SearchEntry) => {
    if (entry.hasCard) {
      setPicked(null);
      onReveal(entry);
    } else {
      setPicked(entry.code);
    }
  };
  const steer = onSteer
    ? (code: string, action: SteerAction) => {
        setPicked(null);
        onSteer(code, action);
      }
    : undefined;

  return (
    <section aria-labelledby="career-search-label" className="space-y-3">
      <label
        id="career-search-label"
        htmlFor="career-search"
        className="block font-serif text-2xl font-semibold text-white"
      >
        Find a career in your results
      </label>
      <div className="relative max-w-md">
        <Search
          className="pointer-events-none absolute left-3 top-3.5 h-4 w-4 text-ink-2"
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
      <p id="career-search-status" role="status" aria-live="polite" className="text-[13px] text-ink-2">
        {typed === 0
          ? "Searches every career that passed a tier, including those not listed."
          : typed < MIN_QUERY_LENGTH
            ? `Type at least ${MIN_QUERY_LENGTH} letters.`
            : hits.length === 0
              ? "No careers match."
              : `${hits.length} ${hits.length === 1 ? "career matches" : "careers match"}`}
      </p>

      {hits.length > 0 && (
        <ul className="max-w-md border-t border-rule">
          {hits.map((h) => (
            <li key={h.code} className="border-b border-rule">
              <button
                type="button"
                aria-current={picked === h.code ? "true" : undefined}
                onClick={() => choose(h)}
                className="flex min-h-11 w-full items-baseline justify-between gap-3 px-3 py-2.5 text-left hover:bg-panel"
              >
                <span className="min-w-0 break-words text-[15px] text-white">{h.title}</span>
                <span className="shrink-0 font-serif text-[15px] italic text-ink-2">
                  {PLACE_LABEL[h.place]}
                </span>
              </button>
            </li>
          ))}
        </ul>
      )}

      {picked !== null && (
        <div className="border-y border-rule py-6">
          {card.isLoading && (
            <p role="status" className="text-[15px] text-ink-2">
              Loading this career…
            </p>
          )}
          {card.isError && (
            <div role="alert" className="text-[15px] text-ink">
              <p>Could not load that career.</p>
              <Button variant="outline" size="sm" className="mt-2" onClick={() => card.refetch()}>
                Try again
              </Button>
            </div>
          )}
          {card.data && (
            <EvidencePanel
              career={card.data}
              recommendationId={recommendationId}
              level={3}
              focused={false}
              onSteer={steer}
              busy={busy}
              footer={
                <Button variant="ghost" size="sm" className="gap-1.5" onClick={() => setPicked(null)}>
                  <X className="h-4 w-4" aria-hidden="true" />
                  Close this career
                </Button>
              }
            />
          )}
        </div>
      )}
    </section>
  );
}

/** Careers the person marked "Not for me", each with Restore. */
function DismissedList({
  careers,
  onSteer,
  busy,
}: {
  careers: CareerResult[];
  onSteer?: (code: string, action: SteerAction) => void;
  busy?: boolean;
}) {
  if (careers.length === 0) return null;
  return (
    <section aria-labelledby="dismissed" className="space-y-3">
      <h2 id="dismissed" className="font-serif text-2xl font-semibold text-white">
        Dismissed
      </h2>
      <p className="text-[13px] text-ink-2">
        Careers you marked &ldquo;Not for me&rdquo;. Restore one to bring it back.
      </p>
      <ul className="border-t border-rule">
        {careers.map((c) => (
          <li key={c.code} className="flex items-center justify-between gap-3 border-b border-rule py-2 pl-3">
            <span className="min-w-0">
              <span className="block break-words text-[15px] text-ink">{c.title}</span>
              <span className="block text-[13px] text-ink-2">{c.family}</span>
            </span>
            {onSteer && (
              <Button
                variant="outline"
                size="sm"
                className="shrink-0 aria-disabled:opacity-50"
                aria-disabled={busy || undefined}
                aria-label={`Restore ${c.title}`}
                onClick={() => !busy && onSteer(c.code, "restore")}
              >
                Restore
              </Button>
            )}
          </li>
        ))}
      </ul>
    </section>
  );
}

interface ResultsListProps {
  result: ResultsV2;
  recommendationId: string;
  focusedCode: string | null;
  onFocus: (code: string) => void;
  onSteer?: (code: string, action: SteerAction) => void;
  busy?: boolean;
  /** False beside the chart on desktop: only the search and the dismissed list are shown. */
  showTiers?: boolean;
  /** Whether to offer the reserve search. False on the read-only share page. */
  search?: boolean;
}

export function ResultsList({
  result,
  recommendationId,
  focusedCode,
  onFocus,
  onSteer,
  busy,
  showTiers = true,
  search = true,
}: ResultsListProps) {
  const [open, setOpen] = React.useState<Record<ReserveTier, boolean>>({
    stretch: false,
    wildcard: false,
  });
  const [target, setTarget] = React.useState<string | null>(null);
  const dismissed = result.careers.filter((c) => c.dismissed);

  // The chart's own star scale: min and max fit over the drawn (shown) careers only, so a row's
  // marker matches its star (R24b). Reserves outside that range clamp to its ends.
  const scale = React.useMemo(() => {
    const fits = result.careers.filter(isShown).map((c) => c.fit);
    if (fits.length === 0) return { lo: 0, hi: 1 };
    return { lo: Math.min(...fits), hi: Math.max(...fits) };
  }, [result]);

  // Bring a career chosen in the search into view once its list has opened.
  React.useEffect(() => {
    if (target === null) return;
    const row = document.getElementById(rowId(target));
    if (row) {
      const calm = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches ?? true;
      row.scrollIntoView?.({ block: "center", behavior: calm ? "auto" : "smooth" });
      row.focus({ preventScroll: true });
    }
    setTarget(null);
  }, [target, open]);

  const reveal = (entry: SearchEntry) => {
    if (entry.place === "more-stretch") setOpen((o) => ({ ...o, stretch: true }));
    if (entry.place === "more-wildcard") setOpen((o) => ({ ...o, wildcard: true }));
    onFocus(entry.code);
    if (showTiers) setTarget(entry.code);
  };

  // Old stored results have no reserve index: no search for them. A caller can also turn it off.
  const searchable = search && Array.isArray(result.reserve_index);

  return (
    <div className="space-y-12">
      {showTiers && (
        <section aria-labelledby="by-tier" className="space-y-10">
          <h2 id="by-tier" className="sr-only">
            Your careers by tier
          </h2>
          {TIER_ORDER.map((tier) => {
            const items = tierCareers(result.careers, tier);
            const more = tier === "strong" ? [] : reserveCareers(result.careers, tier);
            const listId = `more-${tier}`;
            return (
              <section key={tier} aria-labelledby={`tier-${tier}`}>
                <h3 id={`tier-${tier}`} className="font-serif text-2xl italic text-white">
                  {TIER_LABEL[tier]}
                </h3>
                <p className="mt-1 text-[13px] text-ink-2">{TIER_BLURB[tier]}</p>
                {items.length === 0 ? (
                  <p className="mt-3 border-t border-rule pt-3 text-[15px] text-ink-2">
                    {TIER_EMPTY[tier]}
                  </p>
                ) : (
                  <ul className="mt-3 border-t border-rule">
                    {items.map((c) => (
                      <CareerRow
                        key={c.code}
                        career={c}
                        focused={c.code === focusedCode}
                        scale={scale}
                        onFocus={onFocus}
                      />
                    ))}
                  </ul>
                )}
                {tier !== "strong" && more.length > 0 && (
                  <div className="mt-3">
                    <Button
                      variant="ghost"
                      size="sm"
                      className="-ml-3 underline underline-offset-4"
                      aria-expanded={open[tier]}
                      aria-controls={listId}
                      onClick={() => setOpen((o) => ({ ...o, [tier]: !o[tier] }))}
                    >
                      {open[tier] ? "Show fewer" : `Show ${more.length} more`}
                    </Button>
                    <div id={listId} hidden={!open[tier]}>
                      {open[tier] && (
                        <>
                          <p className="mt-2 text-[13px] text-ink-2">{MORE_LEAD[tier]}</p>
                          <ul className="mt-3 border-t border-rule">
                            {more.map((c) => (
                              <CareerRow
                                key={c.code}
                                career={c}
                                focused={c.code === focusedCode}
                                scale={scale}
                                onFocus={onFocus}
                              />
                            ))}
                          </ul>
                        </>
                      )}
                    </div>
                  </div>
                )}
              </section>
            );
          })}
        </section>
      )}

      {searchable && (
        <ReserveSearch
          result={result}
          recommendationId={recommendationId}
          onSteer={onSteer}
          busy={busy}
          onReveal={reveal}
        />
      )}

      <DismissedList careers={dismissed} onSteer={onSteer} busy={busy} />
    </div>
  );
}
