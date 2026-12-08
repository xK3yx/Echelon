"use client";

/**
 * The results sky at the width of its column: shared by the owner's results page and the
 * read-only share page.
 */
import * as React from "react";

import type { ResultsV2 } from "@/lib/types";
import { StarChart } from "@/components/chart/StarChart";

// ── Viewport and column measurement ──────────────────────────────────────────

/** The window's width, or null before the first client measurement. */
export function useViewportWidth(): number | null {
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

export function Sky({
  result,
  isPhone,
  focusedCode,
  onFocus,
  label,
}: {
  result: ResultsV2;
  isPhone: boolean;
  focusedCode: string | null;
  onFocus: (code: string) => void;
  /** The chart's accessible name; StarChart's default is "Your sky". */
  label?: string;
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
        label={label}
      />
    </div>
  );
}

