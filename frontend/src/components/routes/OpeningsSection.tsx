"use client";

import * as React from "react";
import { ExternalLink } from "lucide-react";

import type { OpeningScope, OpeningSite, Openings } from "@/lib/types";
import { Button } from "@/components/ui/button";
import { Disclosure } from "@/components/routes/Disclosure";

// Routes and Openings never take the focus accent (world rule); links are Text, underlined.

const SCOPES: { scope: OpeningScope; label: string }[] = [
  { scope: "international", label: "International" },
  { scope: "remote", label: "Remote" },
  { scope: "regional", label: "Regional" },
];

// The groups in order: the scoped sites first, the big general boards last (R16).
type Group = { key: string; label: string; sites: OpeningSite[] };
function groupSites(sites: OpeningSite[]): Group[] {
  const groups: Group[] = SCOPES.map(({ scope, label }) => ({
    key: scope,
    label,
    sites: sites.filter((s) => !s.general && s.scope === scope),
  }));
  groups.push({
    key: "general",
    label: "General job boards",
    sites: sites.filter((s) => s.general),
  });
  return groups.filter((g) => g.sites.length > 0);
}

/** "Search “<title>” on <site>" where the site has a search URL, else
 * "<site>: search there for “<title>”" on its home page. */
function linkFor(
  site: OpeningSite,
  title: string | undefined,
): { href: string; label: string } {
  if (site.search_url) {
    return {
      href: site.search_url,
      label: title
        ? `Search “${title}” on ${site.name}`
        : `Search on ${site.name}`,
    };
  }
  return {
    href: site.url,
    label: title ? `${site.name}: search there for “${title}”` : site.name,
  };
}

function OpeningsBody({ openings }: { openings: Openings }) {
  const titlesId = React.useId();
  const first = openings.titles[0];
  return (
    <>
      <p className="text-[15px] text-ink-2">
        Links to each site&apos;s own search. Nothing about you is sent.
      </p>
      {openings.titles.length > 0 && (
        <div className="space-y-2">
          <p id={titlesId} className="text-ink">
            Job titles to search
          </p>
          <ul aria-labelledby={titlesId} className="flex flex-wrap gap-2">
            {openings.titles.map((t) => (
              <li
                key={t}
                className="border border-rule px-3 py-1.5 text-[15px] leading-tight text-white"
              >
                {t}
              </li>
            ))}
          </ul>
        </div>
      )}
      {openings.sites.length === 0 ? (
        <p>No job sites are listed for this career yet.</p>
      ) : (
        groupSites(openings.sites).map(({ key, label, sites }) => {
          return (
            <div key={key} className="space-y-1">
              <h3 className="font-serif text-[15px] uppercase leading-snug tracking-[0.1em] text-ink">
                {label}
              </h3>
              <ul>
                {sites.map((site) => {
                  const { href, label: text } = linkFor(site, first);
                  return (
                    <li key={site.name}>
                      <a
                        href={href}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="inline-flex min-h-11 items-center gap-1.5 py-2 text-ink underline underline-offset-4 hover:text-white"
                      >
                        <span>{text}</span>
                        <ExternalLink
                          className="h-3.5 w-3.5 shrink-0"
                          aria-hidden="true"
                        />
                        <span className="sr-only"> (opens in a new tab)</span>
                      </a>
                    </li>
                  );
                })}
              </ul>
            </div>
          );
        })
      )}
    </>
  );
}

interface OpeningsSectionProps {
  openings?: Openings;
  loading?: boolean;
  error?: boolean;
  onRetry?: () => void;
  defaultOpen?: boolean;
  id?: string;
  headingLevel?: 2 | 3;
  className?: string;
}

/**
 * Find openings: the career's reported job titles as chips and job sites grouped as
 * International, Remote and Regional, then the general boards last. Links only, each in a new tab; collapsed by default.
 */
export function OpeningsSection({
  openings,
  loading,
  error,
  onRetry,
  defaultOpen = false,
  id = "find-openings",
  headingLevel = 2,
  className,
}: OpeningsSectionProps) {
  return (
    <Disclosure
      id={id}
      title="Find openings"
      defaultOpen={defaultOpen}
      headingLevel={headingLevel}
      className={className}
    >
      {loading && (
        <p role="status" className="text-ink-2">
          Loading job sites…
        </p>
      )}
      {error && (
        <div role="alert" className="space-y-3">
          <p>Could not load the job sites for this career.</p>
          {onRetry && (
            <Button variant="outline" onClick={onRetry}>
              Try again
            </Button>
          )}
        </div>
      )}
      {openings && <OpeningsBody openings={openings} />}
    </Disclosure>
  );
}
