"use client";

import * as React from "react";
import { ChevronDown } from "lucide-react";

import { cn } from "@/lib/utils";

interface DisclosureProps {
  /** The section's anchor (e.g. "routes-in"); a link to `#id` opens it and scrolls to it. */
  id: string;
  title: string;
  defaultOpen?: boolean;
  headingLevel?: 2 | 3;
  className?: string;
  children: React.ReactNode;
}

/**
 * A section that opens and closes with a button in its heading (`aria-expanded`), and a
 * labelled region for its body. No open/close animation, by the world's motion budget.
 */
export function Disclosure({
  id,
  title,
  defaultOpen = false,
  headingLevel = 2,
  className,
  children,
}: DisclosureProps) {
  const [open, setOpen] = React.useState(defaultOpen);
  const ref = React.useRef<HTMLElement>(null);
  const H = headingLevel === 2 ? "h2" : "h3";
  const buttonId = `${id}-toggle`;
  const panelId = `${id}-panel`;

  // Arriving from a "Routes in" link (…#routes-in) opens the section and brings it into view.
  React.useEffect(() => {
    if (typeof window === "undefined" || window.location.hash !== `#${id}`) return;
    setOpen(true);
    ref.current?.scrollIntoView();
  }, [id]);

  return (
    <section ref={ref} id={id} className={cn("scroll-mt-20", className)}>
      <H className="font-serif text-2xl font-semibold leading-tight text-white">
        <button
          id={buttonId}
          type="button"
          aria-expanded={open}
          aria-controls={panelId}
          onClick={() => setOpen((o) => !o)}
          className="flex min-h-11 w-full items-center justify-between gap-4 text-left hover:text-ink"
        >
          {title}
          <ChevronDown
            aria-hidden="true"
            className={cn("h-5 w-5 shrink-0 text-ink-2", open && "rotate-180")}
          />
        </button>
      </H>
      {open && (
        <div id={panelId} role="region" aria-labelledby={buttonId} className="mt-5 space-y-8">
          {children}
        </div>
      )}
    </section>
  );
}
