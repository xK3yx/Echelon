"""The PDF report's static star chart, drawn server-side as inline SVG.

The same geometry as the screen (frontend/src/components/chart/geometry.ts): the person is the
pole; `ring` maps linearly into [POLE, 1] of the radius (R21) and `angle` is degrees from 12
o'clock, clockwise; the tier boundaries are rings and the eight families are sectors. Stars are
sized (2.5-7) and toned (opacity 0.45-1) by fit, which is never printed. Every ring, sector and
star is labelled. Inked for paper: no coral, there is no focus or steering on paper.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from html import escape
from typing import Any

from app.engine.families import FAMILIES

# Paper inks (.impeccable/surfaces/pdf.md).
INK = "#0e1f3a"
INK_2 = "#4a5b78"
LINE = "#8494ad"
HAIRLINE = "#c9d2de"

POLE = 0.08
POLE_MIN = 13.0
RING_BOUNDARIES = (("strong", "Strong fit", 0.335), ("stretch", "Stretch", 0.665))
RIM = ("wildcard", "Wildcard", 1.0)
STAR_R_MIN = 2.5
STAR_R_MAX = 7.0

WIDTH = 680.0
R = 200.0
LABEL_FONT = 12.0
LABEL_CHAR = 0.53 * LABEL_FONT
LABEL_LINE = LABEL_FONT + 4
RIM_FONT = 10.5
RIM_CHAR = 0.78 * RIM_FONT  # upper case, tracked
RIM_LINE = RIM_FONT + 3
RIM_GAP = 12.0
RING_FONT = 12.0
MAX_CHARS = 30

Box = tuple[float, float, float, float]  # x0, y0, x1, y1


def plot_radius(ring: float, r: float) -> float:
    """Plotted distance from the pole of an engine `ring` value (R21)."""
    inner = min(r, max(POLE * r, POLE_MIN))
    return inner + (r - inner) * ring


def polar(ring: float, angle_deg: float, r: float) -> tuple[float, float]:
    """ring 0..1 from the pole; angle in degrees, 0 at 12 o'clock, clockwise; y grows down."""
    t = math.radians(angle_deg)
    return ring * r * math.sin(t), -ring * r * math.cos(t)


def star_point(ring: float, angle_deg: float, r: float) -> tuple[float, float]:
    return polar(plot_radius(ring, r) / r, angle_deg, r)


def _unit(fit: float, lo: float, hi: float) -> float:
    if hi <= lo:
        return 1.0
    return min(1.0, max(0.0, (fit - lo) / (hi - lo)))


def star_radius(fit: float, lo: float, hi: float) -> float:
    return STAR_R_MIN + (STAR_R_MAX - STAR_R_MIN) * _unit(fit, lo, hi)


def star_opacity(fit: float, lo: float, hi: float) -> float:
    return 0.45 + 0.55 * _unit(fit, lo, hi)


def _overlap(a: Box, b: Box) -> bool:
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def _inside(a: Box, bounds: Box) -> bool:
    return a[0] >= bounds[0] and a[2] <= bounds[2] and a[1] >= bounds[1] and a[3] <= bounds[3]


def wrap_family(name: str, max_chars: int = 16) -> list[str]:
    """Split a family name for the rim: before " and ", then greedy to `max_chars`."""
    i = name.find(" and ")
    parts = [name[:i], name[i + 1 :]] if i > 0 else [name]
    lines: list[str] = []
    for part in parts:
        line = ""
        for word in part.split(" "):
            if line and len(f"{line} {word}") > max_chars:
                lines.append(line)
                line = word
            else:
                line = f"{line} {word}" if line else word
        if line:
            lines.append(line)
    return lines


def _shorten(title: str, max_chars: int) -> str:
    if len(title) <= max_chars:
        return title
    cut = title[: max_chars - 1]
    sp = cut.rfind(" ")
    return (cut[:sp] if sp > max_chars / 2 else cut).rstrip(" ,;:-") + "…"


def _quiet_axis(angles: Iterable[float]) -> int:
    """The cardinal axis with the fewest stars within 20 degrees (12, then 6, 3 and 9 o'clock)."""
    angles = list(angles)

    def near(axis: int) -> int:
        return sum(1 for a in angles if abs(((a - axis) % 360 + 540) % 360 - 180) < 20)

    return min((0, 180, 90, 270), key=near)


@dataclass
class _Star:
    code: str
    title: str
    tier: str
    x: float
    y: float
    r: float
    opacity: float


def _field(c: Any, name: str) -> Any:
    return c.get(name) if isinstance(c, Mapping) else getattr(c, name, None)


def _drawn(careers: Sequence[Any]) -> list[Any]:
    """Shown careers only: tiered, not dismissed, not a reserve."""
    return [
        c
        for c in careers
        if _field(c, "tier") is not None and not _field(c, "dismissed") and not _field(c, "reserve")
    ]


def render_svg(careers: Sequence[Any], constellations: Iterable[Sequence[str]]) -> str:
    """The chart as an inline SVG string. `careers` are CareerResult models or dicts."""
    drawn = _drawn(careers)
    fits = [float(_field(c, "fit")) for c in drawn]
    lo, hi = (min(fits), max(fits)) if fits else (0.0, 1.0)
    stars = []
    for c in drawn:
        x, y = star_point(float(_field(c, "ring")), float(_field(c, "angle")), R)
        fit = float(_field(c, "fit"))
        stars.append(
            _Star(
                code=_field(c, "code"),
                title=_field(c, "title"),
                tier=_field(c, "tier"),
                x=x,
                y=y,
                r=star_radius(fit, lo, hi),
                opacity=star_opacity(fit, lo, hi),
            )
        )
    by_code = {s.code: s for s in stars}

    # ── Rim labels: family names in tracked capitals at each sector's middle ──
    rim: list[tuple[list[str], float, float, str]] = []
    rim_boxes: list[Box] = []
    for i, family in enumerate(FAMILIES):
        mid = i * 45 + 22.5
        lines = [ln.upper() for ln in wrap_family(family)]
        x, y = polar((R + RIM_GAP) / R, mid, R)
        anchor = "start" if mid < 180 else "end"
        w = max(len(ln) for ln in lines) * RIM_CHAR
        h = len(lines) * RIM_LINE
        top = y - h + RIM_FONT * 0.3 if y < 0 else y + RIM_FONT * 0.2
        first = top + RIM_FONT
        x0 = x if anchor == "start" else x - w
        rim.append((lines, x, first, anchor))
        rim_boxes.append((x0, top, x0 + w, top + h))

    # ── Ring labels: set on each ring where it crosses the quietest cardinal axis, on a paper
    # knockout, as contour labels on a map ──
    axis = _quiet_axis(_field(c, "angle") for c in drawn)
    rings: list[tuple[str, float, float, Box]] = []
    ring_boxes: list[Box] = []
    for _, name, edge in (*RING_BOUNDARIES, RIM):
        cx, cy = polar(plot_radius(edge, R) / R, axis, R)
        w = len(name) * RING_FONT * 0.44 + 6
        h = RING_FONT + 2
        box = (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)
        rings.append((name, cx, cy + RING_FONT * 0.32, box))
        ring_boxes.append(box)

    # ── The plate's extent ──
    every = rim_boxes + [(-R, -R, R, R)]
    y_top = min(b[1] for b in every) - 8
    y_bottom = max(b[3] for b in every) + 8
    bounds: Box = (-WIDTH / 2 + 4, y_top, WIDTH / 2 - 4, y_bottom)
    height = y_bottom - y_top

    # ── Star labels: brightest first, beside the star, nudged until clear; always placed ──
    pole_box: Box = (-14.0, 4.0, 14.0, 4.0 + LABEL_LINE)
    obstacles = rim_boxes + ring_boxes + [pole_box]
    star_boxes = {
        s.code: (s.x - s.r - 1, s.y - s.r - 1, s.x + s.r + 1, s.y + s.r + 1) for s in stars
    }
    placed: list[Box] = []
    labels: list[tuple[_Star, str, float, float, str, bool]] = []
    gap = 5.0
    step = LABEL_LINE / 2
    order = sorted(stars, key=lambda s: -s.opacity)

    def box_for(s: _Star, side: str, text: str, dy: float) -> Box:
        w = len(text) * LABEL_CHAR
        cy = s.y + dy
        x0 = s.x + s.r + gap if side == "right" else s.x - s.r - gap - w
        return (x0, cy - LABEL_LINE / 2, x0 + w, cy + LABEL_LINE / 2)

    def free(b: Box, code: str) -> bool:
        return (
            _inside(b, bounds)
            and not any(_overlap(b, p) for p in placed)
            and not any(_overlap(b, o) for o in obstacles)
            and not any(c != code and _overlap(b, sb) for c, sb in star_boxes.items())
        )

    for s in order:
        pref = "right" if s.x >= 0 else "left"
        other = "left" if pref == "right" else "right"
        texts = [s.title] if len(s.title) <= MAX_CHARS else [_shorten(s.title, MAX_CHARS)]
        found = None
        for text in texts:
            for k in range(0, 81):
                dy = (1 if k % 2 == 1 else -1) * math.ceil(k / 2) * step
                for side in (pref, other):
                    b = box_for(s, side, text, dy)
                    if free(b, s.code):
                        found = (side, text, dy, b)
                        break
                if found:
                    break
            if found:
                break
        if found is None:  # forced: nothing on paper goes unlabelled
            text = texts[-1]
            b = box_for(s, pref, text, 0.0)
            w = b[2] - b[0]
            x0 = min(max(b[0], bounds[0]), bounds[2] - w)
            found = (pref, text, 0.0, (x0, b[1], x0 + w, b[3]))
        side, text, dy, b = found
        placed.append(b)
        tx = b[0] if side == "right" else b[2]
        ty = (b[1] + b[3]) / 2 + LABEL_FONT * 0.35
        labels.append((s, text, tx, ty, "start" if side == "right" else "end", abs(dy) > 12))

    # ── Draw ──
    def n(v: float) -> str:
        return f"{v:.2f}".rstrip("0").rstrip(".")

    out: list[str] = []
    title = "Your sky: " + ", ".join(
        f"{sum(1 for s in stars if s.tier == t)} {name}" for t, name, _ in (*RING_BOUNDARIES, RIM)
    )
    out.append(
        f'<svg class="sky" xmlns="http://www.w3.org/2000/svg" role="img" '
        f'viewBox="{n(-WIDTH / 2)} {n(y_top)} {n(WIDTH)} {n(height)}" '
        f'width="{n(WIDTH)}" height="{n(height)}" aria-label="{escape(title)}">'
    )
    out.append(f"<title>{escape(title)}</title>")
    # Sector lines from the pole to the rim.
    inner = plot_radius(0.0, R)
    for i in range(8):
        x1, y1 = polar(inner / R, i * 45, R)
        x2, y2 = polar(1.0, i * 45, R)
        out.append(
            f'<line x1="{n(x1)}" y1="{n(y1)}" x2="{n(x2)}" y2="{n(y2)}" '
            f'stroke="{HAIRLINE}" stroke-width="0.75"/>'
        )
    # Tier rings and the rim.
    for _, _, edge in (*RING_BOUNDARIES, RIM):
        out.append(
            f'<circle cx="0" cy="0" r="{n(plot_radius(edge, R))}" fill="none" '
            f'stroke="{LINE}" stroke-width="{1 if edge == 1.0 else 0.75}"/>'
        )
    # Constellation lines, only between drawn stars.
    for pair in constellations:
        a, b = (by_code.get(pair[0]), by_code.get(pair[1]))
        if a is None or b is None:
            continue
        out.append(
            f'<line class="constellation" x1="{n(a.x)}" y1="{n(a.y)}" x2="{n(b.x)}" '
            f'y2="{n(b.y)}" stroke="{LINE}" stroke-width="0.75" stroke-dasharray="3 4"/>'
        )
    # The pole.
    out.append(f'<circle cx="0" cy="0" r="2.5" fill="{INK}"/>')
    out.append(
        f'<text x="0" y="{n(4 + LABEL_FONT)}" text-anchor="middle" font-family="Hanken Grotesk" '
        f'font-size="{n(LABEL_FONT)}" fill="{INK}">You</text>'
    )
    # Ring names, italic serif, on a paper knockout over the ring line.
    for name, x, y, box in rings:
        out.append(
            f'<rect x="{n(box[0])}" y="{n(box[1])}" width="{n(box[2] - box[0])}" '
            f'height="{n(box[3] - box[1])}" fill="#ffffff"/>'
        )
        out.append(
            f'<text x="{n(x)}" y="{n(y)}" text-anchor="middle" font-family="EB Garamond" '
            f'font-style="italic" font-size="{n(RING_FONT)}" fill="{INK_2}">{escape(name)}</text>'
        )
    # Family names on the rim.
    for lines, x, first, anchor in rim:
        for k, line in enumerate(lines):
            out.append(
                f'<text x="{n(x)}" y="{n(first + k * RIM_LINE)}" text-anchor="{anchor}" '
                f'font-family="EB Garamond" font-size="{n(RIM_FONT)}" letter-spacing="0.8" '
                f'fill="{INK_2}">{escape(line)}</text>'
            )
    # Stars, faintest first so the brightest sits on top.
    for s in sorted(stars, key=lambda s: s.opacity):
        out.append(
            f'<circle class="star" cx="{n(s.x)}" cy="{n(s.y)}" r="{n(s.r)}" fill="{INK}" '
            f'fill-opacity="{n(s.opacity)}"/>'
        )
    # Star labels, with a leader where a label was nudged away from its star.
    for s, text, tx, ty, anchor, leader in labels:
        if leader:
            out.append(
                f'<line x1="{n(s.x)}" y1="{n(s.y)}" x2="{n(tx)}" y2="{n(ty - LABEL_FONT * 0.35)}" '
                f'stroke="{LINE}" stroke-width="0.5"/>'
            )
        x0 = tx if anchor == "start" else tx - len(text) * LABEL_CHAR
        out.append(
            f'<rect x="{n(x0 - 1.5)}" y="{n(ty - LABEL_FONT * 0.85)}" '
            f'width="{n(len(text) * LABEL_CHAR + 3)}" height="{n(LABEL_FONT * 1.15)}" '
            f'fill="#ffffff" fill-opacity="0.85"/>'
        )
        weight = ' font-weight="500"' if s.tier == "strong" else ""
        out.append(
            f'<text x="{n(tx)}" y="{n(ty)}" text-anchor="{anchor}" font-family="Hanken Grotesk" '
            f'font-size="{n(LABEL_FONT)}"{weight} fill="{INK}">{escape(text)}</text>'
        )
    out.append("</svg>")
    return "".join(out)
