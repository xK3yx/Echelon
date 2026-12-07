"use client";

/**
 * The landing's live sample sky: the results StarChart drawn from the committed
 * sample result, at one of two fixed plate sizes.
 *
 * Client-only by design. The chart's one motion (the sky turning into place) starts
 * when it mounts; server-rendering it would paint a still sky that then jumps when
 * hydration starts the turn. So the chart is loaded with next/dynamic (ssr: false,
 * which also keeps its code out of the landing's first bundle), and the server
 * renders a box of exactly the chart's size in its place: the plate size is chosen
 * by the same breakpoint in CSS (box) and in JS (chart), and the box's aspect ratio
 * comes from the chart's own layout, so nothing moves when the sky arrives.
 */
import dynamic from "next/dynamic";
import { useEffect, useState } from "react";
import { chartLayout } from "@/components/chart/geometry";
import { FAMILIES } from "@/lib/families";
import { SAMPLE } from "@/lib/sample";

const StarChart = dynamic(
  () => import("@/components/chart/StarChart").then((m) => m.StarChart),
  { ssr: false },
);

/** Phone plate: a 390 px screen less the page gutters; compact (phone) labels. */
export const PHONE_SIZE = 358;
/** Tablet and desktop plate. */
export const WIDE_SIZE = 720;
/** Tailwind `md`: the chart's phone label policy holds below it (COMPACT_BELOW). */
const WIDE_QUERY = "(min-width: 768px)";

function plate(size: number) {
  const { height } = chartLayout(size, FAMILIES);
  return { width: size, aspectRatio: `${size} / ${height}` };
}

const PHONE = plate(PHONE_SIZE);
const WIDE = plate(WIDE_SIZE);

/** Which plate the viewport takes, or null before the first client read. */
function useWide(): boolean | null {
  const [wide, setWide] = useState<boolean | null>(null);
  useEffect(() => {
    if (typeof window.matchMedia !== "function") {
      setWide(window.innerWidth >= 768);
      return;
    }
    const mq = window.matchMedia(WIDE_QUERY);
    const read = () => setWide(mq.matches);
    read();
    mq.addEventListener?.("change", read);
    return () => mq.removeEventListener?.("change", read);
  }, []);
  return wide;
}

export function SampleSky({ className }: { className?: string }) {
  const wide = useWide();
  const chart = (size: number, compact: boolean) => (
    <StarChart
      careers={SAMPLE.careers}
      constellations={SAMPLE.constellations}
      size={size}
      compact={compact}
      label="Sample sky"
      // A block, not inline: no line-box gap under the plate.
      className="block"
    />
  );
  // Two boxes, one per plate, switched by CSS so the server's box is already right;
  // the chart fills whichever one is showing. Narrower than a plate, both scale down.
  return (
    <div className={className}>
      <div
        data-plate="phone"
        style={{ aspectRatio: PHONE.aspectRatio, width: PHONE.width }}
        className="mx-auto max-w-full md:hidden"
      >
        {wide === false && chart(PHONE_SIZE, true)}
      </div>
      <div
        data-plate="wide"
        style={{ aspectRatio: WIDE.aspectRatio, width: WIDE.width }}
        className="mx-auto hidden max-w-full md:block"
      >
        {wide === true && chart(WIDE_SIZE, false)}
      </div>
    </div>
  );
}
