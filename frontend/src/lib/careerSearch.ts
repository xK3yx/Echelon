import type { ResultsV2, Tier } from "@/lib/types";

/** Searches start at this many characters; a single letter matches almost everything. */
export const MIN_QUERY_LENGTH = 2;

/** Where a career that passed a tier's rules sits in the results. */
export type Place = Tier | "more-stretch" | "more-wildcard";

export const PLACE_LABEL: Record<Place, string> = {
  strong: "Strong fit",
  stretch: "Stretch",
  wildcard: "Wildcard",
  "more-stretch": "More in Stretch",
  "more-wildcard": "More in Wildcard",
};

export interface SearchEntry {
  code: string;
  title: string;
  place: Place;
  /** False for a career that is only in the index: its card is fetched when chosen. */
  hasCard: boolean;
}

/**
 * Every career that passed a tier's rules, in reading order: the shown tiers, then the "more"
 * cards, then the index. Dismissed careers are left out; they did not stay in the results.
 */
export function searchEntries(result: ResultsV2): SearchEntry[] {
  const live = result.careers.filter((c) => !c.dismissed);
  const shown = (["strong", "stretch", "wildcard"] as const).flatMap((tier) =>
    live
      .filter((c) => c.tier === tier)
      .map((c): SearchEntry => ({ code: c.code, title: c.title, place: tier, hasCard: true })),
  );
  const more = (["stretch", "wildcard"] as const).flatMap((kind) =>
    live
      .filter((c) => !c.tier && c.reserve === kind)
      .map(
        (c): SearchEntry => ({
          code: c.code,
          title: c.title,
          place: `more-${kind}`,
          hasCard: true,
        }),
      ),
  );
  const indexed = (result.reserve_index ?? []).map(
    (e): SearchEntry => ({
      code: e.code,
      title: e.title,
      place: `more-${e.reserve}`,
      hasCard: false,
    }),
  );
  return [...shown, ...more, ...indexed];
}

/** Title substring match, ignoring case. Titles that start with the query come first. */
export function searchCareers(entries: SearchEntry[], query: string): SearchEntry[] {
  const q = query.trim().toLowerCase();
  if (q.length < MIN_QUERY_LENGTH) return [];
  const hits = entries.filter((e) => e.title.toLowerCase().includes(q));
  const starts = (e: SearchEntry) => (e.title.toLowerCase().startsWith(q) ? 0 : 1);
  return hits
    .map((e, i) => ({ e, i }))
    .sort((a, b) => starts(a.e) - starts(b.e) || a.i - b.i)
    .map(({ e }) => e);
}
