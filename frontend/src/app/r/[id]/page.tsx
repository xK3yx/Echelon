"use client";

/**
 * The share page (/r/<share id>): the same sky, read-only. The chart and its list, the career
 * in focus with its evidence, Routes in and Find openings (collapsed, R9). No steering, no
 * Vantage, no reserve search, no dismissed careers. It reads by the share id only and calls
 * no owner-scoped endpoint; Routes and openings are public per career.
 */
import * as React from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { AlertCircle } from "lucide-react";

import { api } from "@/lib/api";
import { isV2, stepOrder } from "@/lib/evidence";
import { ONET_ATTRIBUTION } from "@/lib/format";
import type { CareerResult, ResultsV2 } from "@/lib/types";
import { Button } from "@/components/ui/button";
import { COMPACT_BELOW } from "@/components/chart/geometry";
import { EvidencePanel } from "@/components/results/EvidencePanel";
import { ResultsList } from "@/components/results/ResultsList";
import { Sky, useViewportWidth } from "@/components/results/Sky";
import { StepNav } from "@/components/results/StepNav";
import { RoutesSection } from "@/components/routes/RoutesSection";
import { OpeningsSection } from "@/components/routes/OpeningsSection";

const section = "border-t border-rule pt-6";

/** Routes in and Find openings for one career, from the public per-career endpoints. */
function CareerRoutes({ career }: { career: CareerResult }) {
  const routes = useQuery({
    queryKey: ["routes", career.code],
    queryFn: () => api.getRoutes(career.code),
    staleTime: Infinity,
  });
  const openings = useQuery({
    queryKey: ["openings", career.code],
    queryFn: () => api.getOpenings(career.code),
    staleTime: Infinity,
  });
  const gated = career.routes_open === true;
  return (
    <div className="space-y-6">
      <RoutesSection
        className={section}
        headingLevel={3}
        routes={routes.data}
        loading={routes.isLoading}
        error={routes.isError}
        onRetry={() => routes.refetch()}
        reason={gated ? career.routes_reason : null}
        defaultOpen={gated}
      />
      <OpeningsSection
        className={section}
        headingLevel={3}
        openings={openings.data}
        loading={openings.isLoading}
        error={openings.isError}
        onRetry={() => openings.refetch()}
      />
    </div>
  );
}

/** What a reader may see: no dismissed careers, and no reserve index (so no search). */
function readOnly(result: ResultsV2): ResultsV2 {
  return {
    ...result,
    careers: result.careers.filter((c) => !c.dismissed),
    reserve_index: undefined,
  };
}

export default function PublicSharePage() {
  // The route segment is the share id, not the recommendation id.
  const { id: shareId } = useParams<{ id: string }>();

  const { data, isLoading, isError } = useQuery({
    queryKey: ["public-recommendation", shareId],
    queryFn: () => api.getPublicRecommendation(shareId),
  });
  const current = React.useMemo(
    () => (data && isV2(data.result) ? readOnly(data.result) : null),
    [data],
  );

  const viewport = useViewportWidth();
  const isPhone = viewport !== null && viewport < COMPACT_BELOW;

  // ── Focus: the career in the panel ──
  const order = React.useMemo(() => (current ? stepOrder(current.careers) : []), [current]);
  const [focus, setFocus] = React.useState<string | null>(null);
  const careers = current?.careers ?? [];
  const activeCode =
    focus && careers.some((c) => c.code === focus) ? focus : (order[0]?.code ?? null);
  const active = careers.find((c) => c.code === activeCode) ?? null;

  // A row chosen in the list hands keyboard focus to the panel title.
  const [titleFocus, setTitleFocus] = React.useState<{ code: string } | null>(null);
  React.useEffect(() => {
    if (!titleFocus) return;
    document.getElementById(`career-${titleFocus.code}`)?.focus();
  }, [titleFocus]);
  const focusFromList = (code: string) => {
    setFocus(code);
    setTitleFocus({ code });
  };

  const total = order.length;
  const heading = current
    ? `${total} ${total === 1 ? "career" : "careers"} in their sky, brightest first`
    : "A shared sky";

  const panel = active ? (
    <>
      <EvidencePanel
        career={active}
        recommendationId={shareId}
        links={false}
        nav={<StepNav order={order} code={active.code} onStep={setFocus} />}
      />
      <CareerRoutes key={active.code} career={active} />
    </>
  ) : null;

  return (
    <div className="min-h-screen bg-ground">
      {active && (
        <a
          href={`#career-${active.code}`}
          className="sr-only focus:not-sr-only focus:fixed focus:left-[calc(1rem+env(safe-area-inset-left))] focus:top-[calc(1rem+env(safe-area-inset-top))] focus:z-[10000] focus:bg-white focus:px-4 focus:py-3 focus:text-sm focus:font-bold focus:text-ground"
        >
          Skip to the career in focus
        </a>
      )}
      <header className="sticky top-0 z-20 flex h-16 items-center justify-between gap-3 border-b border-rule bg-ground px-4 md:px-8">
        <Link href="/" className="font-serif text-xl uppercase tracking-[0.12em] text-white">
          Echelon
        </Link>
        <Button variant="outline" size="sm" asChild>
          <Link href="/profile">Find your own sky</Link>
        </Button>
      </header>

      <main
        id="main-content"
        tabIndex={-1}
        className="focus:outline-none md:grid md:grid-cols-[minmax(0,1fr)_360px]"
      >
        <div className={isPhone ? "min-w-0 px-4 pb-16 pt-6" : "min-w-0 px-4 py-8 md:px-8"}>
          <div className="space-y-2">
            <h1 className="text-balance font-serif text-[34px] font-semibold leading-tight text-white md:text-[40px]">
              {heading}
            </h1>
            <p className="max-w-prose text-[15px] text-ink-2">
              Someone shared their Echelon results with you. Placed by O*NET occupational data:
              the person is at the centre, and nearer, brighter stars fit them better.
            </p>
          </div>

          {isLoading && (
            <p role="status" className="mt-10 text-[15px] text-ink-2">
              Loading the sky…
            </p>
          )}

          {isError && (
            <div role="alert" className="mt-10 space-y-3">
              <p className="flex items-center gap-2 font-bold text-white">
                <AlertCircle className="h-5 w-5" aria-hidden="true" />
                This link is no longer available
              </p>
              <p className="text-[15px] text-ink">
                The share link may have expired or been removed.
              </p>
              <Link
                href="/profile"
                className="inline-block text-[15px] text-ink underline underline-offset-4 hover:text-white"
              >
                Build your own profile
              </Link>
            </div>
          )}

          {data && !current && (
            <p className="mt-10 max-w-prose text-[15px] text-ink">
              This analysis was made with an earlier version of Echelon and cannot be shown.
            </p>
          )}

          {current && (
            <div className="mt-6 space-y-10">
              <Sky
                result={current}
                isPhone={isPhone}
                focusedCode={activeCode}
                onFocus={setFocus}
                label="A shared sky"
              />

              {isPhone && panel && (
                <section
                  aria-label="Career in focus"
                  className="-mx-4 space-y-6 border-y border-rule bg-panel px-4 py-6"
                >
                  {panel}
                </section>
              )}

              <ResultsList
                result={current}
                recommendationId={shareId}
                focusedCode={activeCode}
                onFocus={focusFromList}
                search={false}
              />

              <div className="space-y-1 border-t border-rule pt-4 text-[13px] text-ink-2">
                <p>{ONET_ATTRIBUTION}</p>
                <p>Echelon is a portfolio project, not career advice.</p>
              </div>
            </div>
          )}
        </div>

        {!isPhone && panel && (
          <div className="border-t border-rule bg-panel md:border-l md:border-t-0">
            <section
              aria-label="Career in focus"
              className="flex flex-col gap-6 px-6 py-8 md:sticky md:top-16 md:h-[calc(100vh-4rem)] md:overflow-y-auto md:px-8"
            >
              {panel}
            </section>
          </div>
        )}
      </main>
    </div>
  );
}
