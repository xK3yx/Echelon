/**
 * The profile flow's forming sky: a small polar outline (the results chart's rings and pole)
 * that gains one faint star per completed step. Its stars are decorative: they are not
 * careers and are not placed by data, so they are hidden from assistive tech and the sky is
 * labelled once, as progress. The fade is the surface's one motion, off under reduced motion.
 */
import { RING_BOUNDARIES, plotRadius, polar } from "@/components/chart/geometry";
import { cn } from "@/lib/utils";

const R = 88;
/** Fixed, decorative places: one star in each tier's band, spread round the sky. */
const STARS: Array<{ ring: number; angle: number; r: number }> = [
  { ring: 0.18, angle: 58, r: 4 },
  { ring: 0.5, angle: 196, r: 3.4 },
  { ring: 0.82, angle: 304, r: 2.8 },
];

export const SKY_STEPS = STARS.length;

export function FormingSky({ done, className }: { done: number; className?: string }) {
  const lit = Math.max(0, Math.min(done, SKY_STEPS));
  return (
    <svg
      role="img"
      aria-label={`Your sky is forming: ${lit} of ${SKY_STEPS} steps done`}
      viewBox="-100 -100 200 200"
      className={cn("block h-auto", className)}
    >
      <g aria-hidden="true" fill="none" className="stroke-ringline" strokeWidth={1}>
        {Object.values(RING_BOUNDARIES).map((edge) => (
          <circle key={edge} r={plotRadius(edge, R)} />
        ))}
      </g>
      <circle aria-hidden="true" r={2.5} className="fill-ink" />
      <g aria-hidden="true">
        {STARS.map((s, i) => {
          const p = polar(plotRadius(s.ring, R) / R, s.angle, R);
          const on = i < lit;
          return (
            <circle
              key={i}
              data-sky-star=""
              data-lit={on ? "true" : "false"}
              cx={p.x}
              cy={p.y}
              r={s.r}
              className={cn(
                "fill-ink motion-safe:transition-opacity motion-safe:duration-[400ms] motion-safe:ease-out",
                on ? "opacity-70" : "opacity-0",
              )}
            />
          );
        })}
      </g>
    </svg>
  );
}
