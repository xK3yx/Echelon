"use client";

import * as React from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { AlertCircle, ArrowLeft, MessageCircle } from "lucide-react";

import { api } from "@/lib/api";
import {
  gapNames,
  INTEREST_NAME,
  joinWords,
  onetKind,
  entryLine,
} from "@/lib/evidence";
import { ONET_ATTRIBUTION } from "@/lib/format";
import type { CareerResult } from "@/lib/types";
import { Button } from "@/components/ui/button";
import { Vantage } from "@/components/Vantage";
import { tierName } from "@/components/results/EvidencePanel";
import { LearningPath } from "@/components/career/LearningPath";
import { RoutesSection } from "@/components/routes/RoutesSection";
import { OpeningsSection } from "@/components/routes/OpeningsSection";

// Career detail (Read mode): one career read like an atlas entry. Order, by the surface
// brief: the evidence, the gap and preparation, the learning path, Routes in, Find openings,
// Vantage. No focus accent and no motion on this page.

const section = "border-t border-rule pt-8";
const h2 = "font-serif text-2xl font-semibold leading-tight text-white";
const term = "font-serif text-sm uppercase tracking-[0.1em] text-ink-2";

function Section({
  id,
  title,
  children,
}: {
  id: string;
  title: string;
  children: React.ReactNode;
}) {
  return (
    <section aria-labelledby={id} className={section}>
      <h2 id={id} className={h2}>
        {title}
      </h2>
      <div className="mt-5 space-y-5">{children}</div>
    </section>
  );
}

function WhyItFits({ career }: { career: CareerResult }) {
  const ev = career.evidence;
  const interests = ev.interest_codes
    .map((k) => INTEREST_NAME[k])
    .filter(Boolean);
  return (
    <Section id="why-it-fits" title="Why it fits">
      <dl className="space-y-5">
        <div className="space-y-1">
          <dt className={term}>Skills that transfer</dt>
          {ev.transferable.length === 0 ? (
            <dd>
              None of your skills matched this career&apos;s O*NET skills yet.
            </dd>
          ) : (
            <dd>
              <ul className="space-y-1">
                {ev.transferable.map((t) => (
                  <li key={`${t.user_skill}-${t.element_id}`}>
                    <strong className="font-bold text-white user-content">
                      {t.user_skill}
                    </strong>
                    <span className="text-ink-2">
                      {" "}
                      · O*NET {onetKind(t.element_id)}:{" "}
                    </span>
                    {t.element_name}
                  </li>
                ))}
              </ul>
            </dd>
          )}
        </div>
        {interests.length > 0 && (
          <div className="space-y-1">
            <dt className={term}>Interests</dt>
            <dd>
              Matches your interest{interests.length > 1 ? "s" : ""},{" "}
              <strong className="font-bold text-white">
                {joinWords(interests)}
              </strong>
              .
            </dd>
          </div>
        )}
        {ev.styles_aligned.length > 0 && (
          <div className="space-y-1">
            <dt className={term}>Work styles aligned</dt>
            <dd>{ev.styles_aligned.join(", ")}</dd>
          </div>
        )}
      </dl>
    </Section>
  );
}

function TheGap({ career }: { career: CareerResult }) {
  const ev = career.evidence;
  return (
    <Section id="the-gap" title="The gap">
      <dl className="space-y-5">
        <div className="space-y-1">
          <dt className={term}>Preparation</dt>
          <dd>
            {ev.job_zone_label}
            <span className="text-ink-2"> (O*NET)</span>
          </dd>
        </div>
        <div className="space-y-1">
          <dt className={term}>To learn</dt>
          <dd>
            {ev.gaps.length === 0
              ? "No gaps found in the O*NET data."
              : gapNames(career).join(", ")}
          </dd>
        </div>
      </dl>
    </Section>
  );
}

function CareerDetail({ career, id }: { career: CareerResult; id: string }) {
  const [vantageOpen, setVantageOpen] = React.useState(false);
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
  const tier = tierName(career);
  const gated = career.routes_open === true;

  return (
    <>
      <div className="space-y-3">
        <h1 className="text-balance break-words font-serif text-[34px] font-semibold leading-[1.1] text-white md:text-[40px]">
          {career.title}
        </h1>
        <p className="text-[13px] text-ink-2">
          {tier && (
            <>
              <span className="font-serif text-[15px] italic text-ink">
                {tier}
              </span>
              {" · "}
            </>
          )}
          <span className="tnum">O*NET {career.code}</span>
          {" · "}
          {career.family}
        </p>
        {entryLine(career) && (
          <p className="text-[15px] text-ink">{entryLine(career)}</p>
        )}
        <p className="pt-3 text-[17px] text-ink user-content">
          {career.explanation}
        </p>
      </div>

      <div className="mt-12 space-y-12">
        <WhyItFits career={career} />
        <TheGap career={career} />
        <Section id="learning-path" title="Learning path">
          <LearningPath career={career} recommendationId={id} />
        </Section>
        <RoutesSection
          className={section}
          routes={routes.data}
          loading={routes.isLoading}
          error={routes.isError}
          onRetry={() => routes.refetch()}
          reason={gated ? career.routes_reason : null}
          defaultOpen={gated}
        />
        <OpeningsSection
          className={section}
          openings={openings.data}
          loading={openings.isLoading}
          error={openings.isError}
          onRetry={() => openings.refetch()}
        />
        <Section id="ask-vantage" title="Ask Vantage">
          <p>
            Ask about this career&apos;s evidence, gap or routes in. Vantage
            explains the data behind it and adds nothing to it.
          </p>
          <div>
            <Button
              variant="outline"
              className="gap-2"
              onClick={() => setVantageOpen(true)}
            >
              <MessageCircle className="h-4 w-4" aria-hidden="true" />
              Ask Vantage about {career.title}
            </Button>
          </div>
        </Section>
        <p className="border-t border-rule pt-4 text-[13px] text-ink-2">
          {ONET_ATTRIBUTION}
        </p>
      </div>

      <Vantage
        recommendationId={id}
        open={vantageOpen}
        onOpenChange={setVantageOpen}
        launcher={false}
        careerCode={career.code}
        careerTitle={career.title}
      />
    </>
  );
}

export default function CareerDetailPage() {
  const params = useParams<{ id: string; code: string }>();
  const id = params.id;
  const code = decodeURIComponent(params.code);
  const skyHref = `/results/${encodeURIComponent(id)}`;

  const {
    data: career,
    isLoading,
    isError,
    error,
  } = useQuery({
    queryKey: ["career", id, code],
    queryFn: () => api.getCareer(id, code),
  });

  return (
    <div className="min-h-screen bg-ground">
      <header className="sticky top-0 z-20 flex h-16 items-center justify-between gap-3 border-b border-rule bg-ground px-4 md:px-8">
        <Link
          href="/"
          className="font-serif text-xl uppercase tracking-[0.12em] text-white"
        >
          Echelon
        </Link>
        <Button variant="ghost" size="sm" asChild className="gap-1.5">
          <Link href={skyHref}>
            <ArrowLeft className="h-4 w-4" aria-hidden="true" />
            Back to your sky
          </Link>
        </Button>
      </header>

      <main
        id="main-content"
        className="mx-auto max-w-[68ch] px-4 pb-24 pt-10 text-[16px] leading-[1.6] text-ink md:pt-14"
      >
        {isLoading && (
          <p role="status" className="text-ink-2">
            Loading this career…
          </p>
        )}
        {isError && (
          <div role="alert" className="space-y-3">
            <p className="flex items-center gap-2 font-bold text-white">
              <AlertCircle className="h-5 w-5" aria-hidden="true" />
              Could not load this career
            </p>
            <p>
              {error instanceof Error ? error.message : "Something went wrong."}
            </p>
            <Link
              href={skyHref}
              className="text-ink underline underline-offset-4 hover:text-white"
            >
              Back to your sky
            </Link>
          </div>
        )}
        {career && <CareerDetail career={career} id={id} />}
      </main>
    </div>
  );
}
