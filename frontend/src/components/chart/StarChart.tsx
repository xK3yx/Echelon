"use client";

/**
 * The star chart: the person is the pole, tiers are rings, families are sectors,
 * and each career is a star exactly where the engine placed it (ring, angle).
 *
 * Coral marks only the focused star, its halo and its label (R1; the coral grep
 * test in src/test/contrast.test.ts allowlists this file for that).
 */
import {
  useEffect,
  useId,
  useLayoutEffect,
  useMemo,
  useRef,
  useState,
  type KeyboardEvent,
} from "react";
import { FAMILIES, TIER_LABEL, TIER_ORDER } from "@/lib/families";
import type { CareerResult, Tier } from "@/lib/types";
import { cn } from "@/lib/utils";
import {
  LABEL_FONT,
  RIM_FONT,
  RIM_LINE,
  RING_FONT,
  COMPACT_BELOW,
  NARROW_BELOW,
  chartLayout,
  quietAxis,
  labelLayout,
  plotRadius,
  starOpacity,
  starPoint,
  starRadius,
  type LabelInput,
  type LabelPlaced,
  type Point,
} from "./geometry";

/** The career fields the chart reads: a full CareerResult, or the landing's chart-only sample. */
export type ChartCareer = Pick<
  CareerResult,
  "code" | "title" | "family" | "tier" | "fit" | "ring" | "angle" | "dismissed" | "reserve"
>;

export interface StarChartProps {
  /** All careers of a result; only tiered, shown ones (not dismissed, not reserve) are drawn. */
  careers: ChartCareer[];
  /** Pairs of career codes joined by dashed lines (ResultsV2.constellations). */
  constellations: [string, string][];
  /** Family names in sector order. Defaults to the engine's eight. */
  families?: readonly string[];
  /** The career in focus. Leave undefined to let the chart keep its own focus. */
  focusedCode?: string | null;
  /** Called when the person steps (arrow keys, Home/End) or clicks to a star. */
  onFocus?: (code: string) => void;
  /**
   * Rendered width in CSS px. The viewBox is this many units wide, so type is
   * always true size; measure the container and pass its width. The phone
   * label policy (only the focused and Strong stars are labelled; the list beneath names every
   * career) is `compact`, which defaults to `size < 768`.
   */
  size?: number;
  /**
   * Phone label policy (R22): label only the focused and Strong stars; the list
   * beneath names every career. Pass it from the layout (viewport < 768 px).
   * Omitted, it defaults to `size < 768`.
   */
  compact?: boolean;
  /** The chart's accessible name and SVG title. "Your sky" on results; the landing names its sample. */
  label?: string;
  className?: string;
}

const SKY_MS = 1200;
const RESETTLE_MS = 600;
const FADE_MS = 900;
const FADE_DELAY: Record<Tier, number> = {
  strong: 0,
  stretch: 300,
  wildcard: 600,
};
const EASE_OUT = "cubic-bezier(0.16, 1, 0.3, 1)";

const useIsoLayoutEffect =
  typeof window === "undefined" ? useEffect : useLayoutEffect;

type Phase = "static" | "start" | "settling" | "live";

/**
 * Motion state. "static" renders final values with no transition classes: used
 * before we know the preference (SSR, first render) and under reduced motion.
 * Otherwise the sky mounts at -12 degrees ("start"), turns into place
 * ("settling") and then stays "live" for the 600 ms re-settle on steering.
 */
function useSkyMotion(): Phase {
  const [phase, setPhase] = useState<Phase>("static");
  useIsoLayoutEffect(() => {
    if (typeof window.matchMedia !== "function") return;
    const mq = window.matchMedia("(prefers-reduced-motion: reduce)");
    let raf = 0;
    let timer: ReturnType<typeof setTimeout> | undefined;
    const run = () => {
      cancelAnimationFrame(raf);
      clearTimeout(timer);
      if (mq.matches) {
        setPhase("static");
        return;
      }
      setPhase("start");
      // Two frames: let the browser paint the -12 degree sky before turning it.
      raf = requestAnimationFrame(() => {
        raf = requestAnimationFrame(() => setPhase("settling"));
      });
      timer = setTimeout(
        () => setPhase("live"),
        SKY_MS + FADE_DELAY.wildcard + 100,
      );
    };
    run();
    const onChange = () =>
      mq.matches
        ? (cancelAnimationFrame(raf), clearTimeout(timer), setPhase("static"))
        : undefined;
    mq.addEventListener?.("change", onChange);
    return () => {
      cancelAnimationFrame(raf);
      clearTimeout(timer);
      mq.removeEventListener?.("change", onChange);
    };
  }, []);
  return phase;
}

/** A star's place as the engine gave it. */
interface Place {
  ring: number;
  angle: number;
}

/**
 * R3: stars ease to their new places over 600 ms when the engine moves them.
 * The tween runs in placement space (ring, angle), not pixels, so a resize (a new
 * `size`, hence a new radius) redraws at once and never restarts the re-settle
 * (R23a). Angles travel the short way round.
 */
function useTweened(
  target: Record<string, Place>,
  animate: boolean,
): Record<string, Place> {
  const [shown, setShown] = useState(target);
  const shownRef = useRef(target);
  const targetRef = useRef(target);
  targetRef.current = target;
  const key = Object.entries(target)
    .map(([k, p]) => `${k}:${p.ring},${p.angle}`)
    .join("|");

  useEffect(() => {
    const to = targetRef.current;
    const from = shownRef.current;
    const moves = Object.keys(to).some(
      (k) =>
        from[k] &&
        (from[k].ring !== to[k].ring || from[k].angle !== to[k].angle),
    );
    if (!animate || !moves) {
      shownRef.current = to;
      setShown(to);
      return;
    }
    const start = performance.now();
    let raf = 0;
    const tick = () => {
      const t = Math.min(1, (performance.now() - start) / RESETTLE_MS);
      const e = 1 - Math.pow(1 - t, 3);
      const next: Record<string, Place> = {};
      for (const k of Object.keys(to)) {
        const f = from[k] ?? to[k];
        const turn = ((((to[k].angle - f.angle) % 360) + 540) % 360) - 180;
        next[k] =
          t >= 1
            ? to[k]
            : {
                ring: f.ring + (to[k].ring - f.ring) * e,
                angle: f.angle + turn * e,
              };
      }
      shownRef.current = next;
      setShown(next);
      if (t < 1) raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [key, animate]);

  if (!animate) return target;
  // A star that just appeared has no previous place: draw it where it belongs.
  const out: Record<string, Place> = {};
  for (const k of Object.keys(target)) out[k] = shown[k] ?? target[k];
  return out;
}

/** Pixel positions of placed stars on a chart of rim radius R. */
function toPixels(
  places: Record<string, Place>,
  R: number,
): Record<string, Point> {
  const out: Record<string, Point> = {};
  for (const [k, p] of Object.entries(places))
    out[k] = starPoint(p.ring, p.angle, R);
  return out;
}

const r2 = (n: number) => Math.round(n * 100) / 100;

interface Star {
  career: ChartCareer;
  tier: Tier;
  r: number;
  opacity: number;
}

export function StarChart({
  careers,
  constellations,
  families = FAMILIES,
  focusedCode,
  onFocus,
  size = 720,
  compact,
  label = "Your sky",
  className,
}: StarChartProps) {
  const phoneLabels = compact ?? size < COMPACT_BELOW;
  const phase = useSkyMotion();
  const moving = phase !== "static";
  const [ownFocus, setOwnFocus] = useState<string | null>(null);
  const focused = focusedCode !== undefined ? focusedCode : ownFocus;
  const [announcement, setAnnouncement] = useState("");
  const hintId = useId();

  // Brightest first: the stepping order, the label priority and the paint order (faint on top
  // would hide bright stars, so the array is painted reversed).
  const stars: Star[] = useMemo(() => {
    const drawn = careers.filter(
      (c) => c.tier !== null && !c.dismissed && !c.reserve,
    );
    const fits = drawn.map((c) => c.fit);
    const lo = Math.min(...fits);
    const hi = Math.max(...fits);
    return drawn
      .slice()
      .sort((a, b) => b.fit - a.fit || a.code.localeCompare(b.code))
      .map((c) => ({
        career: c,
        tier: c.tier as Tier,
        r: starRadius(c.fit, lo, hi),
        opacity: starOpacity(c.fit, lo, hi),
      }));
  }, [careers]);

  const axis = quietAxis(
    stars.map((s) => s.career.angle),
    size >= NARROW_BELOW,
  );
  const L = useMemo(
    () => chartLayout(size, families, axis),
    [size, families, axis],
  );

  const places = useMemo(() => {
    const t: Record<string, Place> = {};
    for (const s of stars)
      t[s.career.code] = { ring: s.career.ring, angle: s.career.angle };
    return t;
  }, [stars]);
  const shownPlaces = useTweened(places, moving);
  const target = useMemo(() => toPixels(places, L.R), [places, L.R]);
  const pos = toPixels(shownPlaces, L.R);

  // Paint order, shared by the stars and their hit circles (R23b): faintest first so
  // bright stars sit on top and win the click where they overlap; the focused star last.
  const painted = stars
    .slice()
    .reverse()
    .sort(
      (a, b) =>
        Number(a.career.code === focused) - Number(b.career.code === focused),
    );

  // Labels are laid out on the final positions and travel with their star while it moves.
  const labels = useMemo(() => {
    const you: LabelInput = {
      code: "",
      title: "You",
      x: 0,
      y: 0,
      r: 8,
      force: true,
    };
    const inputs: LabelInput[] = stars.map((s) => ({
      code: s.career.code,
      title: s.career.title,
      x: target[s.career.code].x,
      y: target[s.career.code].y,
      r: s.r,
      show: !phoneLabels || s.tier === "strong" || s.career.code === focused,
      force: s.career.code === focused,
    }));
    const opts = {
      bounds: L.bounds,
      obstacles: L.obstacles,
      maxChars: phoneLabels ? 20 : 28,
    };
    let out = labelLayout([you, ...inputs], opts);
    // The focused label is always shown; if it had no room in fit order, give it first pick.
    if (out.some((l) => l.forced && l.code !== "")) {
      const f = inputs.find((i) => i.code === focused)!;
      const rest = inputs.filter((i) => i.code !== focused);
      const firstPick = labelLayout([you, f, ...rest], opts);
      out = [
        firstPick[0],
        ...inputs.map((i) => firstPick.find((l) => l.code === i.code)!),
      ];
    }
    return out;
  }, [stars, target, L, focused, phoneLabels]);
  const youLabel = labels[0];
  const starLabels = new Map<string, LabelPlaced>(
    labels.slice(1).map((l) => [l.code, l]),
  );

  const counts = TIER_ORDER.map(
    (t) => stars.filter((s) => s.tier === t).length,
  );
  const total = stars.length;
  const summary =
    `Star chart of ${total} ${total === 1 ? "career" : "careers"}: ` +
    TIER_ORDER.map((t, i) => `${counts[i]} ${TIER_LABEL[t]}`).join(", ") +
    ".";
  const focusedStar = stars.find((s) => s.career.code === focused);

  const select = (s: Star) => {
    if (focusedCode === undefined) setOwnFocus(s.career.code);
    onFocus?.(s.career.code);
    setAnnouncement(
      `${s.career.title}, ${TIER_LABEL[s.tier]}, ${s.career.family}`,
    );
  };

  const onKeyDown = (e: KeyboardEvent<HTMLDivElement>) => {
    if (!stars.length) return;
    const i = stars.findIndex((s) => s.career.code === focused);
    let next: number;
    switch (e.key) {
      case "ArrowRight":
        next = i < 0 ? 0 : Math.min(i + 1, stars.length - 1);
        break;
      case "ArrowLeft":
        next = i < 0 ? 0 : Math.max(i - 1, 0);
        break;
      case "Home":
        next = 0;
        break;
      case "End":
        next = stars.length - 1;
        break;
      default:
        return;
    }
    e.preventDefault();
    if (next !== i) select(stars[next]);
  };

  const skyStyle =
    phase === "static"
      ? undefined
      : {
          transform: phase === "start" ? "rotate(-12deg)" : "rotate(0deg)",
          transformOrigin: "0px 0px",
          transitionDuration: `${SKY_MS}ms`,
          transitionTimingFunction: EASE_OUT,
        };

  const starStyle = (s: Star, focusedNow: boolean) => {
    const opacity = focusedNow ? 1 : s.opacity;
    if (phase === "static") return { opacity };
    if (phase === "live")
      return { opacity, transitionDuration: `${RESETTLE_MS}ms` };
    return {
      opacity: phase === "start" ? opacity * 0.15 : opacity,
      transitionDuration: `${FADE_MS}ms`,
      transitionDelay: `${FADE_DELAY[s.tier]}ms`,
      transitionTimingFunction: EASE_OUT,
    };
  };
  const fade = moving ? "transition-opacity" : undefined;

  const sectorAngle = 360 / families.length;
  const inner = plotRadius(0, L.R) - 4;

  return (
    <div
      role="group"
      tabIndex={0}
      aria-roledescription="star chart"
      aria-label={label}
      aria-describedby={hintId}
      onKeyDown={onKeyDown}
      className={cn(
        "relative inline-block max-w-full outline-none focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-white",
        className,
      )}
    >
      <svg
        role="img"
        aria-label={summary}
        viewBox={L.viewBox}
        width={L.width}
        height={L.height}
        className="block h-auto max-w-full select-none"
      >
        <title>{label}</title>
        <desc>
          {`You are at the centre. The rings mark the tiers: Strong fit nearest, then Stretch, then Wildcard. The sectors are the career families, named on the rim. Larger, brighter stars fit you better.`}
          {focusedStar ? ` In focus: ${focusedStar.career.title}.` : ""}
        </desc>

        <g
          data-sky=""
          className={cn(moving && "transition-transform")}
          style={skyStyle}
        >
          {/* Sectors: one hairline per family boundary, from the pole's edge to a tick past the rim. */}
          <g className="stroke-rule" strokeWidth={1}>
            {families.map((f, i) => {
              const a = starAngle(i * sectorAngle);
              return (
                <line
                  key={f}
                  x1={r2(a.x * inner)}
                  y1={r2(a.y * inner)}
                  x2={r2(a.x * L.R)}
                  y2={r2(a.y * L.R)}
                />
              );
            })}
          </g>
          <g className="stroke-edge" strokeWidth={1}>
            {families.map((f, i) => {
              const a = starAngle(i * sectorAngle);
              return (
                <line
                  key={f}
                  x1={r2(a.x * L.R)}
                  y1={r2(a.y * L.R)}
                  x2={r2(a.x * (L.R + 7))}
                  y2={r2(a.y * (L.R + 7))}
                />
              );
            })}
          </g>

          {/* The tier boundaries: a measured scale, each ring named in italic serif. */}
          <g fill="none" className="stroke-ringline">
            {L.rings.map((ring) => (
              <circle
                key={ring.tier}
                cx={0}
                cy={0}
                r={r2(ring.r)}
                strokeWidth={ring.tier === "wildcard" ? 1.25 : 1}
              />
            ))}
          </g>
          {L.rings.map((ring) => (
            <text
              key={ring.tier}
              x={r2(ring.x)}
              y={r2(ring.y)}
              textAnchor={ring.anchor}
              fontSize={RING_FONT}
              className="fill-ink-2 stroke-ground font-serif italic"
              strokeWidth={3}
              paintOrder="stroke"
              strokeLinejoin="round"
            >
              {TIER_LABEL[ring.tier]}
            </text>
          ))}

          {/* Family names on the rim, in small caps. */}
          {L.rim.map((rim) => (
            <text
              key={rim.family}
              data-family={rim.family}
              x={r2(rim.x)}
              y={r2(rim.y)}
              textAnchor={rim.anchor}
              fontSize={RIM_FONT}
              className="fill-ink font-serif"
              style={{
                fontVariantCaps: "all-small-caps",
                letterSpacing: "0.08em",
              }}
            >
              {rim.lines.map((line, k) => (
                <tspan key={k} x={r2(rim.x)} dy={k === 0 ? 0 : RIM_LINE}>
                  {line}
                </tspan>
              ))}
            </text>
          ))}

          {/* Constellations: careers that share your transferable skills. */}
          <g className="stroke-ringline" strokeWidth={1} fill="none">
            {constellations
              .filter(([a, b]) => pos[a] && pos[b])
              .map(([a, b]) => (
                <line
                  key={`${a}-${b}`}
                  data-constellation=""
                  x1={r2(pos[a].x)}
                  y1={r2(pos[a].y)}
                  x2={r2(pos[b].x)}
                  y2={r2(pos[b].y)}
                  strokeDasharray="3 4"
                />
              ))}
          </g>

          {/* The pole: you. */}
          <circle cx={0} cy={0} r={3.5} className="fill-white" />
          <circle
            cx={0}
            cy={0}
            r={7}
            fill="none"
            className="stroke-white"
            strokeWidth={1}
          />
          {youLabel.box && (
            <text
              x={r2(youLabel.tx)}
              y={r2(youLabel.ty)}
              textAnchor={youLabel.labelSide === "right" ? "start" : "end"}
              fontSize={LABEL_FONT + 2}
              className="fill-white stroke-ground font-serif italic"
              strokeWidth={3}
              paintOrder="stroke"
              strokeLinejoin="round"
            >
              You
            </text>
          )}

          {/* Stars, faintest painted first so bright ones sit on top; the focused star last. */}
          <g aria-hidden="true">
            {painted.map((s) => {
              const code = s.career.code;
              const isFocused = code === focused;
              const p = pos[code];
              return (
                <g key={code}>
                  {isFocused && (
                    <circle
                      cx={r2(p.x)}
                      cy={r2(p.y)}
                      r={s.r + 4}
                      fill="none"
                      className="stroke-coral"
                      strokeWidth={1}
                      aria-hidden="true"
                    />
                  )}
                  <circle
                    data-code={code}
                    aria-hidden="true"
                    cx={r2(p.x)}
                    cy={r2(p.y)}
                    r={r2(s.r)}
                    className={cn(
                      isFocused
                        ? "fill-coral"
                        : s.tier === "strong"
                          ? "fill-white"
                          : "fill-ink",
                      fade,
                    )}
                    style={starStyle(s, isFocused)}
                  />
                </g>
              );
            })}
          </g>

          {/* Star labels: every star at desktop, focused + Strong on phones; focused always. */}
          <g aria-hidden="true">
            {stars.map((s) => {
              const code = s.career.code;
              const l = starLabels.get(code);
              if (!l || !l.box) return null;
              const dx = pos[code].x - target[code].x;
              const dy = pos[code].y - target[code].y;
              const isFocused = code === focused;
              const edge = l.labelSide === "right" ? l.box.x0 : l.box.x1;
              return (
                <g
                  key={code}
                  transform={
                    dx || dy ? `translate(${r2(dx)} ${r2(dy)})` : undefined
                  }
                >
                  {l.leader && (
                    <line
                      x1={r2(l.x)}
                      y1={r2(l.y)}
                      x2={r2(edge + (l.labelSide === "right" ? -2 : 2))}
                      y2={r2((l.box.y0 + l.box.y1) / 2)}
                      className="stroke-rule"
                      strokeWidth={1}
                    />
                  )}
                  <text
                    data-label={code}
                    data-box={[l.box.x0, l.box.y0, l.box.x1, l.box.y1]
                      .map(r2)
                      .join(",")}
                    x={r2(l.tx)}
                    y={r2(l.ty)}
                    textAnchor={l.labelSide === "right" ? "start" : "end"}
                    fontSize={LABEL_FONT}
                    className={cn(
                      "stroke-ground font-sans",
                      isFocused
                        ? "fill-coral"
                        : s.tier === "strong"
                          ? "fill-white"
                          : "fill-ink",
                    )}
                    strokeWidth={3}
                    paintOrder="stroke"
                    strokeLinejoin="round"
                  >
                    {l.text}
                  </text>
                </g>
              );
            })}
          </g>

          {/* Pointer targets, larger than the stars, on top of everything, in paint order. */}
          <g aria-hidden="true" fill="transparent">
            {painted.map((s) => {
              const p = pos[s.career.code];
              return (
                <circle
                  key={s.career.code}
                  data-hit={s.career.code}
                  cx={r2(p.x)}
                  cy={r2(p.y)}
                  r={Math.max(12, s.r + 6)}
                  className="cursor-pointer"
                  onClick={() => select(s)}
                />
              );
            })}
          </g>
        </g>
      </svg>
      <p id={hintId} className="sr-only">
        Left and right arrow keys step through careers, brightest first. Home
        and End jump to the brightest and the faintest.
      </p>
      <p role="status" aria-live="polite" className="sr-only">
        {announcement}
      </p>
    </div>
  );
}

/** Unit vector for an angle (0 at 12 o'clock, clockwise). */
function starAngle(deg: number): Point {
  const t = (deg * Math.PI) / 180;
  return { x: Math.sin(t), y: -Math.cos(t) };
}
