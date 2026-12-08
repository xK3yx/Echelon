"use client";

import * as React from "react";

import {
  APPRENTICESHIP_LINE,
  APPRENTICESHIP_NOTE,
  FIELDS_ONLY_LABEL,
  FOOTER,
  LICENCE_NOTE,
  NO_EDUCATION_DATA,
  PROGRAMMES_SOURCE,
  SOURCE_NOTE,
  apprenticeshipYears,
  formatShare,
  reasonLine,
} from "@/lib/routes";
import type { LadderStep, RouteLevel, Routes, RoutesReason } from "@/lib/types";
import { Button } from "@/components/ui/button";
import { Disclosure } from "@/components/routes/Disclosure";

// Routes and Openings never take the focus accent (world rule); links and controls are Text.

const subhead = "font-serif text-xl font-semibold leading-snug text-white";
const source = "text-[13px] text-ink-2";
const inlineToggle =
  "min-h-11 py-2 text-[15px] text-ink underline underline-offset-4 hover:text-white";

/** A level name, set in italic serif. */
function Level({ children }: { children: React.ReactNode }) {
  return <i className="font-serif text-[17px] text-white">{children}</i>;
}

function LevelWithShare({ level }: { level: RouteLevel }) {
  return (
    <>
      <Level>{level.bucket}</Level> ({formatShare(level.share)})
    </>
  );
}

/** A button that shows more inside the section, with `aria-expanded`; no animation. */
function InlineToggle({
  label,
  open,
  onToggle,
  controls,
}: {
  label: string;
  open: boolean;
  onToggle: () => void;
  controls: string;
}) {
  return (
    <button
      type="button"
      aria-expanded={open}
      aria-controls={controls}
      onClick={onToggle}
      className={inlineToggle}
    >
      {label}
    </button>
  );
}

function UsualLevel({ routes }: { routes: Routes }) {
  const [all, setAll] = React.useState(false);
  const listId = React.useId();
  return (
    <div data-source={SOURCE_NOTE} className="space-y-2">
      <h3 className={subhead}>Usual level</h3>
      <p>
        Usually:{" "}
        {routes.levels.map((l, i) => (
          <React.Fragment key={l.bucket}>
            {i > 0 && " · "}
            <LevelWithShare level={l} />
          </React.Fragment>
        ))}
      </p>
      <p className={source}>Share of workers, {SOURCE_NOTE}</p>
      {routes.distribution.length > routes.levels.length && (
        <>
          <InlineToggle
            label={all ? "Hide every level" : "Every level"}
            open={all}
            onToggle={() => setAll((a) => !a)}
            controls={listId}
          />
          {all && (
            <ul id={listId} aria-label={`Every level (${SOURCE_NOTE})`} className="space-y-1">
              {routes.distribution.map((l) => (
                <li key={l.bucket}>
                  <LevelWithShare level={l} />
                </li>
              ))}
            </ul>
          )}
        </>
      )}
    </div>
  );
}

function MoreFields({ fields }: { fields: string[] }) {
  const [open, setOpen] = React.useState(false);
  const id = React.useId();
  return (
    <div>
      <InlineToggle
        label={open ? "Fewer fields" : `${fields.length} more fields`}
        open={open}
        onToggle={() => setOpen((o) => !o)}
        controls={id}
      />
      {open && (
        <p id={id} className="text-[15px] text-ink">
          {fields.join(" · ")}
        </p>
      )}
    </div>
  );
}

/** A step's fields of study, as a flat list or grouped by CIP series. */
function Fields({ step }: { step: Pick<LadderStep, "fields" | "specialisations" | "more_fields"> }) {
  return (
    <>
      {step.fields && step.fields.length > 0 && (
        <p>
          <span className="text-ink-2">Fields of study: </span>
          {step.fields.join(" · ")}
        </p>
      )}
      {step.specialisations && step.specialisations.length > 0 && (
        <div>
          <p className="text-ink-2">Fields of study:</p>
          <ul className="space-y-1">
            {step.specialisations.map((s) => {
              const programs = s.programs.filter((p) => p !== s.series_title);
              return (
                <li key={s.series_title}>
                  <span className="text-white">{s.series_title}</span>
                  {programs.length > 0 && ` · specialisations: ${programs.join(" · ")}`}
                </li>
              );
            })}
          </ul>
        </div>
      )}
      {step.more_fields && step.more_fields.length > 0 && <MoreFields fields={step.more_fields} />}
    </>
  );
}

const hasFields = (s: LadderStep) =>
  Boolean(s.fields?.length || s.specialisations?.length || s.more_fields.length);

/** Two steps list the same fields (master's and PhD reuse the bachelor's). */
const fieldsKey = (s: LadderStep) =>
  JSON.stringify([s.fields ?? null, s.specialisations ?? null, s.more_fields]);

/** Fields a later step repeats from an earlier one stay behind a toggle, so the ladder reads
 * as steps rather than the same list three times. */
function RepeatedFields({ step }: { step: LadderStep }) {
  const [open, setOpen] = React.useState(false);
  const id = React.useId();
  return (
    <div>
      <InlineToggle
        label={open ? "Hide fields of study" : "Show fields of study"}
        open={open}
        onToggle={() => setOpen((o) => !o)}
        controls={id}
      />
      {open && (
        <div id={id} className="space-y-1.5">
          <Fields step={step} />
        </div>
      )}
    </div>
  );
}

function Step({ step, repeated }: { step: LadderStep; repeated: boolean }) {
  const nameId = React.useId();
  return (
    <li aria-labelledby={nameId} className="relative space-y-1.5">
      {/* The step's mark on the ladder's rule. */}
      <span
        aria-hidden="true"
        className="absolute -left-[28px] top-[9px] h-[7px] w-[7px] rounded-full bg-ink"
      />
      <p id={nameId} className="font-serif text-[15px] uppercase leading-snug tracking-[0.1em] text-white">
        {step.step}
      </p>
      {step.note && <p className="text-[15px] text-ink-2">{step.note}</p>}
      {hasFields(step) && (repeated ? <RepeatedFields step={step} /> : <Fields step={step} />)}
    </li>
  );
}

function Ladder({ steps }: { steps: LadderStep[] }) {
  const headId = React.useId();
  const seen = new Set<string>();
  return (
    <div className="space-y-3">
      <h3 id={headId} className={subhead}>
        The ladder
      </h3>
      <ol aria-labelledby={headId} className="space-y-5 border-l border-ringline pl-6">
        {steps.map((s) => {
          const key = fieldsKey(s);
          const repeated = hasFields(s) && seen.has(key);
          if (hasFields(s)) seen.add(key);
          return <Step key={s.step} step={s} repeated={repeated} />;
        })}
      </ol>
    </div>
  );
}

function RoutesBody({ routes }: { routes: Routes }) {
  const a = routes.apprenticeship;
  const years = a ? apprenticeshipYears(a) : null;
  const training = [routes.training.on_the_job, routes.training.on_site, routes.training.experience]
    .filter((t): t is string => Boolean(t));
  const fieldsOnly = Boolean(
    routes.fields?.length || routes.specialisations?.length || routes.more_fields?.length,
  );
  return (
    <>
      {routes.empty ? (
        <>
          <p>{NO_EDUCATION_DATA}</p>
          {fieldsOnly && (
            <div className="space-y-1.5">
              <h3 className={subhead}>{FIELDS_ONLY_LABEL}</h3>
              <Fields step={{ ...routes, more_fields: routes.more_fields ?? [] }} />
            </div>
          )}
        </>
      ) : (
        <>
          {routes.levels.length > 0 && <UsualLevel routes={routes} />}
          {routes.ladder.length > 0 && <Ladder steps={routes.ladder} />}
        </>
      )}
      {a && (
        <div className="space-y-2">
          <h3 className={subhead}>{APPRENTICESHIP_LINE}</h3>
          {a.titles.length > 0 && <p>{a.titles.join(" · ")}</p>}
          {years && (
            <p data-source={PROGRAMMES_SOURCE} className="text-ink">
              {years}
            </p>
          )}
          <p className="text-[15px] text-ink-2">{APPRENTICESHIP_NOTE}</p>
        </div>
      )}
      {training.length > 0 && (
        <div data-source={SOURCE_NOTE} className="space-y-2">
          <h3 className={subhead}>Training and experience</h3>
          <ul className="space-y-1">
            {training.map((t) => (
              <li key={t}>{t}</li>
            ))}
          </ul>
          <p className={source}>{SOURCE_NOTE}</p>
        </div>
      )}
      {routes.licence_note && <p>{LICENCE_NOTE}</p>}
    </>
  );
}

interface RoutesSectionProps {
  routes?: Routes;
  loading?: boolean;
  error?: boolean;
  onRetry?: () => void;
  /** The gate tie-in (R11): starts the section when the career is gated. */
  reason?: RoutesReason | null;
  defaultOpen?: boolean;
  id?: string;
  headingLevel?: 2 | 3;
  className?: string;
}

/**
 * Routes in: how people usually get into a career, in the addendum's order (usual level,
 * ladder, apprenticeship, training, licence note), then the footer. Only data-backed lines
 * and the fixed sentences in `lib/routes.ts`; every number carries its source.
 */
export function RoutesSection({
  routes,
  loading,
  error,
  onRetry,
  reason,
  defaultOpen = false,
  id = "routes-in",
  headingLevel = 2,
  className,
}: RoutesSectionProps) {
  return (
    <Disclosure
      id={id}
      title="Routes in"
      defaultOpen={defaultOpen}
      headingLevel={headingLevel}
      className={className}
    >
      {reason && <p className="text-[17px] text-ink">{reasonLine(reason)}</p>}
      {loading && (
        <p role="status" className="text-ink-2">
          Loading the routes in…
        </p>
      )}
      {error && (
        <div role="alert" className="space-y-3">
          <p>Could not load the routes in for this career.</p>
          {onRetry && (
            <Button variant="outline" onClick={onRetry}>
              Try again
            </Button>
          )}
        </div>
      )}
      {routes && <RoutesBody routes={routes} />}
      <p className="border-t border-rule pt-4 text-[13px] text-ink-2">{FOOTER}</p>
    </Disclosure>
  );
}
