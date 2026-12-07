"use client";

import * as React from "react";
import Link from "next/link";
import { useParams, usePathname, useRouter, useSearchParams } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertCircle,
  Check,
  Download,
  MessageCircle,
  RefreshCw,
  Share2,
  UserRound,
} from "lucide-react";

import { api } from "@/lib/api";
import { stepOrder } from "@/lib/evidence";
import { ONET_ATTRIBUTION } from "@/lib/format";
import type { ProfileHint, RecommendationRead, ResultsV2, SteerAction } from "@/lib/types";
import { Button } from "@/components/ui/button";
import { Vantage } from "@/components/Vantage";
import { isV2 } from "@/components/TieredResults";
import { StarChart } from "@/components/chart/StarChart";
import { COMPACT_BELOW } from "@/components/chart/geometry";
import { EvidencePanel, careerHref } from "@/components/results/EvidencePanel";
import { ResultsList, rowId } from "@/components/results/ResultsList";
import { StepNav } from "@/components/results/StepNav";
import { ViewToggle, type ResultsViewMode } from "@/components/results/ViewToggle";

// ── Viewport and column measurement ──────────────────────────────────────────

/** The window's width, or null before the first client measurement. */
function useViewportWidth(): number | null {
  const [width, setWidth] = React.useState<number | null>(null);
  React.useEffect(() => {
    const read = () => setWidth(window.innerWidth);
    read();
    window.addEventListener("resize", read);
    return () => window.removeEventListener("resize", read);
  }, []);
  return width;
}

/** An element's content width in CSS px, kept current with a ResizeObserver. */
function useElementWidth<T extends HTMLElement>(): [React.RefCallback<T>, number] {
  const [width, setWidth] = React.useState(0);
  const observer = React.useRef<ResizeObserver | null>(null);
  const ref = React.useCallback((node: T | null) => {
    observer.current?.disconnect();
    observer.current = null;
    if (!node) return;
    setWidth(node.clientWidth);
    if (typeof ResizeObserver === "undefined") return;
    observer.current = new ResizeObserver(([entry]) =>
      setWidth(Math.floor(entry.contentRect.width)),
    );
    observer.current.observe(node);
  }, []);
  React.useEffect(() => () => observer.current?.disconnect(), []);
  return [ref, width];
}

// ── Notices ───────────────────────────────────────────────────────────────────

const SKILL_WORDS = ["no skills", "only one skill", "only two skills"];

function reasonFor(hint: ProfileHint, skillCount?: number): string {
  if (hint === "few_skills") {
    const words = skillCount !== undefined ? SKILL_WORDS[skillCount] : undefined;
    return `you listed ${words ?? "fewer than three skills"}`;
  }
  return "you rated your interests about the same";
}
const HINT_ADVICE: Record<ProfileHint, string> = {
  few_skills: "Add more skills",
  flat_interests: "rate the interests you care about higher or lower",
};

/** A plain notice between hairlines: said in words, never in colour. */
function Notice({
  id,
  title,
  children,
}: {
  id: string;
  title: string;
  children: React.ReactNode;
}) {
  return (
    <section aria-labelledby={id} className="border-y border-rule py-4">
      <h2 id={id} className="text-[15px] font-bold text-white">
        {title}
      </h2>
      <div className="mt-1 max-w-prose text-[15px] text-ink">{children}</div>
    </section>
  );
}

function SparseNotice({ hints, skillCount }: { hints: ProfileHint[]; skillCount?: number }) {
  const reasons = hints.map((h) => reasonFor(h, skillCount)).join(" and ");
  const advice = hints.map((h) => HINT_ADVICE[h]).join(", or ");
  const sentence = advice.charAt(0).toUpperCase() + advice.slice(1);
  return (
    <Notice id="sparse-notice-title" title="Your results are broad">
      <p>
        They are broad because {reasons}. {sentence} for sharper matches.{" "}
        <Link href="/profile" className="text-ink underline underline-offset-4 hover:text-white">
          Start a new profile
        </Link>
      </p>
    </Notice>
  );
}

/** Some skills went unmatched because the skill matcher failed, not because O*NET lacks them. */
function DegradedNotice({
  skills,
  onRerun,
  rerunning,
}: {
  skills: string[];
  onRerun: () => void;
  rerunning: boolean;
}) {
  return (
    <Notice id="degraded-notice-title" title="Some skills could not be matched right now">
      <p>
        Our skill matcher was unavailable, so{" "}
        {skills.length > 0 ? (
          <span className="text-white user-content">{skills.join(", ")}</span>
        ) : (
          "some of your skills"
        )}{" "}
        did not count towards any match yet. This is not a sign they are missing from O*NET.
        Re-running later may help.
      </p>
      <Button variant="outline" size="sm" className="mt-3" onClick={onRerun} disabled={rerunning}>
        {rerunning ? "Re-running…" : "Re-run now"}
      </Button>
    </Notice>
  );
}

function UnmatchedSkills({ skills }: { skills: string[] }) {
  if (skills.length === 0) return null;
  return (
    <section aria-labelledby="unmatched" className="space-y-3">
      <h2 id="unmatched" className="font-serif text-2xl font-semibold text-white">
        Not matched to O*NET
      </h2>
      <p className="max-w-prose text-[13px] text-ink-2">
        These skills could not be placed on O*NET&apos;s skill list, so they did not count towards
        any match.
      </p>
      <ul className="flex flex-wrap gap-2">
        {skills.map((s) => (
          <li key={s} className="border border-rule px-2.5 py-1 text-[13px] text-ink user-content">
            {s}
          </li>
        ))}
      </ul>
    </section>
  );
}

// ── The results surface ───────────────────────────────────────────────────────

function Sky({
  result,
  isPhone,
  focusedCode,
  onFocus,
}: {
  result: ResultsV2;
  isPhone: boolean;
  focusedCode: string | null;
  onFocus: (code: string) => void;
}) {
  const [ref, width] = useElementWidth<HTMLDivElement>();
  // Before the column is measured (and in tests, where nothing lays out), fall back to the window.
  const measured = width > 0 ? width : Math.min(typeof window === "undefined" ? 720 : window.innerWidth - 32, 720);
  // Desktop: the whole sky fits under the header and heading at the viewport's height.
  const tall = typeof window === "undefined" ? 820 : Math.max(520, window.innerHeight - 220);
  const size = Math.max(280, Math.min(measured, isPhone ? measured : Math.min(820, tall)));
  return (
    <div ref={ref} className="flex justify-center">
      <StarChart
        careers={result.careers}
        constellations={result.constellations}
        focusedCode={focusedCode}
        onFocus={onFocus}
        size={size}
        compact={isPhone}
      />
    </div>
  );
}

function ResultsPageInner() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();
  const queryClient = useQueryClient();

  const [rerunning, setRerunning] = React.useState(false);
  const [sharing, setSharing] = React.useState(false);
  const [shared, setShared] = React.useState(false);
  const [vantageOpen, setVantageOpen] = React.useState(false);

  const viewport = useViewportWidth();
  const isPhone = viewport !== null && viewport < COMPACT_BELOW;

  // The view lives in the URL (?view=list); local state answers at once, the URL follows.
  const urlView: ResultsViewMode = searchParams.get("view") === "list" ? "list" : "chart";
  const [view, setView] = React.useState<ResultsViewMode>(urlView);
  React.useEffect(() => setView(urlView), [urlView]);
  const changeView = (next: ResultsViewMode) => {
    setView(next);
    router.replace(next === "list" ? `${pathname}?view=list` : pathname, { scroll: false });
  };

  const { data, isLoading, isError, error } = useQuery({
    queryKey: ["recommendation", id],
    queryFn: () => api.getRecommendation(id),
  });
  const current = data && isV2(data.result) ? data.result : null;

  // ── Focus: the career in the panel ──
  const order = React.useMemo(() => (current ? stepOrder(current.careers) : []), [current]);
  const [focus, setFocus] = React.useState<string | null>(null);
  const live = current?.careers.filter((c) => !c.dismissed) ?? [];
  const activeCode =
    focus && live.some((c) => c.code === focus) ? focus : (order[0]?.code ?? null);
  const active = live.find((c) => c.code === activeCode) ?? null;

  // A row chosen in the list hands keyboard focus to the panel title (career-<code>), so the
  // evidence, Previous/Next and steering are the next Tab stops, on desktop and phones alike.
  const [titleFocus, setTitleFocus] = React.useState<{ code: string } | null>(null);
  React.useEffect(() => {
    if (!titleFocus) return;
    document.getElementById(`career-${titleFocus.code}`)?.focus();
  }, [titleFocus]);
  const focusFromList = (code: string) => {
    setFocus(code);
    setTitleFocus({ code });
  };

  // ── Steering ──
  const steer = useMutation({
    mutationFn: ({ code, action }: { code: string; action: SteerAction }) =>
      api.steer(id, code, action),
    onSuccess: (fresh: RecommendationRead) => {
      queryClient.setQueryData(["recommendation", id], fresh);
    },
  });
  const onSteer = (code: string, action: SteerAction) => {
    // "Not for me" on the career in focus: focus moves on to the next one in order (or back).
    let after: string | null = null;
    if (action === "less" && code === activeCode) {
      const i = order.findIndex((c) => c.code === code);
      after = order[i + 1]?.code ?? order[i - 1]?.code ?? null;
    }
    steer.mutate(
      { code, action },
      {
        onSuccess: () => {
          if (after !== null) setFocus(after);
          if (action === "restore") {
            // The Restore button has gone with its row: the restored career takes focus, and
            // keyboard focus follows to its list row (or, beside the chart, the panel title).
            setFocus(code);
            requestAnimationFrame(() =>
              (document.getElementById(rowId(code)) ?? document.getElementById(`career-${code}`))?.focus(),
            );
          }
        },
      },
    );
  };

  // ── Header actions ──
  const apiBase = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000/api";
  const pdfHref = data ? `${apiBase}/recommendations/${data.id}/pdf` : "#";

  const handleShare = async () => {
    if (!data || sharing) return;
    setSharing(true);
    try {
      const sharedRec = await api.shareRecommendation(id);
      if (!sharedRec.share_id) return;
      // The link carries the share id only: the recommendation id would unlock steering.
      const shareUrl = `${window.location.origin}/r/${encodeURIComponent(sharedRec.share_id)}`;
      await navigator.clipboard.writeText(shareUrl);
      setShared(true);
      setTimeout(() => setShared(false), 3000);
    } catch {
      // clipboard may be denied: the result is still public, just no confirmation
    } finally {
      setSharing(false);
    }
  };

  const handleRerun = async () => {
    if (!data || rerunning) return;
    setRerunning(true);
    try {
      const fresh = await api.createRecommendation(data.profile_id, true);
      router.push(`/results/${fresh.id}`);
    } catch {
      setRerunning(false);
    }
  };

  const total = order.length;
  const heading = current
    ? `${total} ${total === 1 ? "career" : "careers"} in your sky, brightest first`
    : "Your sky";

  const panel =
    current && active ? (
      <EvidencePanel
        career={active}
        recommendationId={id}
        onSteer={onSteer}
        busy={steer.isPending}
        nav={<StepNav order={order} code={active.code} onStep={setFocus} />}
        className="md:flex-1"
      />
    ) : null;

  const list = current ? (
    <ResultsList
      result={current}
      recommendationId={id}
      focusedCode={activeCode}
      onFocus={focusFromList}
      onSteer={onSteer}
      busy={steer.isPending}
      showTiers={isPhone || view === "list"}
    />
  ) : null;

  const iconOnly = isPhone ? "sr-only" : undefined;

  return (
    <div className="min-h-screen bg-ground">
      {active && (
        <a
          href={`#career-${active.code}`}
          className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-[10000] focus:bg-white focus:px-4 focus:py-3 focus:text-sm focus:font-bold focus:text-ground"
        >
          Skip to the career in focus
        </a>
      )}
      <header className="sticky top-0 z-20 flex h-16 items-center justify-between gap-3 border-b border-rule bg-ground px-4 md:px-8">
        <Link href="/" className="small-caps text-2xl tracking-[0.04em] text-white">
          Echelon
        </Link>
        <div className="flex items-center gap-1 sm:gap-2">
          {current && !isPhone && <ViewToggle value={view} onChange={changeView} />}
          {data && !isPhone && (
            <Button variant="ghost" size="sm" className="gap-1.5" onClick={() => setVantageOpen(true)}>
              <MessageCircle className="h-4 w-4" aria-hidden="true" />
              Ask Vantage
            </Button>
          )}
          <Button
            variant="ghost"
            size="sm"
            onClick={handleShare}
            disabled={!data || sharing}
            className="gap-1.5"
            title="Copy a link to share these results"
          >
            {shared ? (
              <Check className="h-4 w-4" aria-hidden="true" />
            ) : (
              <Share2 className="h-4 w-4" aria-hidden="true" />
            )}
            <span className={iconOnly}>{shared ? "Link copied" : "Share"}</span>
          </Button>
          <Button variant="ghost" size="sm" asChild className="gap-1.5">
            <a href={pdfHref} download aria-label="Download PDF report">
              <Download className="h-4 w-4" aria-hidden="true" />
              <span className={iconOnly}>PDF</span>
            </a>
          </Button>
          <Button
            variant="ghost"
            size="sm"
            onClick={handleRerun}
            disabled={!data || rerunning}
            className="gap-1.5"
            aria-label="Re-run these results"
          >
            <RefreshCw className="h-4 w-4" aria-hidden="true" />
            <span className={iconOnly}>{rerunning ? "Re-running…" : "Re-run"}</span>
          </Button>
          <Button variant="ghost" size="sm" asChild className="gap-1.5">
            <Link href="/profile" aria-label="Start a new profile">
              <UserRound className="h-4 w-4" aria-hidden="true" />
              <span className={iconOnly}>New profile</span>
            </Link>
          </Button>
        </div>
      </header>

      <main
        id="main-content"
        tabIndex={-1}
        className="focus:outline-none md:grid md:grid-cols-[minmax(0,1fr)_360px]"
      >
        <div className={isPhone ? "min-w-0 px-4 pb-28 pt-6" : "min-w-0 px-4 py-8 md:px-8"}>
          <div className="space-y-2">
            <h1 className="text-balance font-serif text-[34px] font-semibold leading-tight text-white md:text-[40px]">
              {heading}
            </h1>
            <p className="max-w-prose text-[15px] text-ink-2">
              Placed by O*NET occupational data. You are at the centre; nearer and brighter
              stars fit you better, and each one shows the evidence behind it.
            </p>
          </div>

          {isLoading && (
            <p role="status" className="mt-10 text-[15px] text-ink-2">
              Loading your sky…
            </p>
          )}

          {isError && (
            <div role="alert" className="mt-10 space-y-3">
              <p className="flex items-center gap-2 font-bold text-white">
                <AlertCircle className="h-5 w-5" aria-hidden="true" />
                Could not load these results
              </p>
              <p className="text-[15px] text-ink">
                {error instanceof Error ? error.message : "Something went wrong."}
              </p>
              <Button variant="outline" onClick={() => router.push("/profile")}>
                Start over
              </Button>
            </div>
          )}

          {data && !current && (
            <p className="mt-10 max-w-prose text-[15px] text-ink">
              These results were made with an earlier version of Echelon and cannot be shown.
              Build a new profile to see them on the O*NET engine.
            </p>
          )}

          {current && (
            <div className="mt-6 space-y-10">
              {(steer.isError ||
                current.normalisation_degraded ||
                (current.profile_hints?.length ?? 0) > 0) && (
                <div className="space-y-4">
                  {steer.isError && (
                    <p role="alert" className="flex items-center gap-2 text-[15px] text-white">
                      <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
                      {steer.error instanceof Error
                        ? steer.error.message
                        : "Could not update your results. Try again."}
                    </p>
                  )}
                  {current.normalisation_degraded && (
                    <DegradedNotice
                      skills={(current.normalised_skills ?? [])
                        .filter((n) => n.degraded)
                        .map((n) => n.raw)}
                      onRerun={handleRerun}
                      rerunning={rerunning}
                    />
                  )}
                  {current.profile_hints && current.profile_hints.length > 0 && (
                    <SparseNotice
                      hints={current.profile_hints}
                      skillCount={current.normalised_skills?.length}
                    />
                  )}
                </div>
              )}

              {(isPhone || view === "chart") && (
                <Sky
                  result={current}
                  isPhone={isPhone}
                  focusedCode={activeCode}
                  onFocus={setFocus}
                />
              )}

              {isPhone && panel && (
                <section
                  aria-label="Career in focus"
                  className="-mx-4 scroll-mt-4 border-y border-rule bg-panel px-4 py-6"
                >
                  {panel}
                </section>
              )}

              {list}

              <UnmatchedSkills skills={current.unmatched_skills} />

              <p className="border-t border-rule pt-4 text-[13px] text-ink-2">{ONET_ATTRIBUTION}</p>
            </div>
          )}
        </div>

        {!isPhone && panel && (
          <div className="border-t border-rule bg-panel md:border-l md:border-t-0">
            <section
              aria-label="Career in focus"
              className="flex flex-col px-6 py-8 md:sticky md:top-16 md:h-[calc(100vh-4rem)] md:overflow-y-auto md:px-8"
            >
              {panel}
            </section>
          </div>
        )}
      </main>

      {isPhone && active && (
        <section
          aria-label="Quick actions"
          className="fixed inset-x-0 bottom-0 z-30 flex gap-3 border-t border-rule bg-panel px-4 py-3"
        >
          <Button variant="outline" className="shrink-0" onClick={() => setVantageOpen(true)}>
            Ask Vantage
          </Button>
          <Button asChild className="min-w-0 flex-1">
            <Link href={careerHref(id, active.code)}>
              <span className="truncate">Open {active.title}</span>
            </Link>
          </Button>
        </section>
      )}

      {data && (
        <Vantage
          recommendationId={data.id}
          open={vantageOpen}
          onOpenChange={setVantageOpen}
          launcher={false}
        />
      )}
    </div>
  );
}

export default function ResultsPage() {
  return (
    <React.Suspense fallback={null}>
      <ResultsPageInner />
    </React.Suspense>
  );
}
