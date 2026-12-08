import { readdirSync, readFileSync, statSync } from "node:fs";
import { join, relative, sep } from "node:path";
import { describe, expect, it } from "vitest";
import { TOKENS, contrast } from "@/lib/tokens";

describe("night palette contrast (WCAG)", () => {
  it("meets AA for every text pair", () => {
    expect(contrast(TOKENS.ink, TOKENS.ground)).toBeGreaterThanOrEqual(4.5);
    expect(contrast(TOKENS.ink, TOKENS.panel)).toBeGreaterThanOrEqual(4.5);
    expect(contrast(TOKENS.ink2, TOKENS.ground)).toBeGreaterThanOrEqual(4.5);
    expect(contrast(TOKENS.ink2, TOKENS.panel)).toBeGreaterThanOrEqual(4.5);
    expect(contrast(TOKENS.white, TOKENS.ground)).toBeGreaterThanOrEqual(4.5);
  });

  it("coral is a mark and large-text colour: 3:1 on ground, and ground text on coral is AA", () => {
    // Coral never carries small body text; it marks the focused star and the
    // steer button. The steer button's label is ground text on a coral fill.
    expect(contrast(TOKENS.coral, TOKENS.ground)).toBeGreaterThanOrEqual(3);
    expect(contrast(TOKENS.ground, TOKENS.coral)).toBeGreaterThanOrEqual(4.5);
  });

  it("control edge meets 3:1 on ground and panel (WCAG 1.4.11)", () => {
    expect(contrast(TOKENS.edge, TOKENS.ground)).toBeGreaterThanOrEqual(3);
    expect(contrast(TOKENS.edge, TOKENS.panel)).toBeGreaterThanOrEqual(3);
  });

  it("computes the WCAG ratio", () => {
    expect(contrast("#000000", "#ffffff")).toBeCloseTo(21, 5);
    expect(contrast("#ffffff", "#ffffff")).toBeCloseTo(1, 5);
  });
});

// ---------------------------------------------------------------------------
// R1: coral is allowed in exactly these files. Later tasks add their file here
// (Task 6: the chart's focused star; Task 7: the list's focused row) by editing
// this one list. Nothing else may use coral.
const CORAL_ALLOWLIST = [
  "components/ui/button.tsx", // variant="steer"
  "components/ui/focused.ts", // the `focused` state
  "components/chart/StarChart.tsx", // the chart's focused star, its halo and label (T6)
  "components/results/ResultsList.tsx", // the list's focused row: 3 px left edge via focusedClass (T7, R20)
];
// ---------------------------------------------------------------------------

function walk(dir: string, out: string[] = []): string[] {
  for (const name of readdirSync(dir)) {
    const p = join(dir, name);
    if (statSync(p).isDirectory()) walk(p, out);
    else if (/\.(tsx?|css)$/.test(name)) out.push(p);
  }
  return out;
}

const SRC = join(__dirname, "..");
const files = walk(SRC).filter((f) => !/\.test\.tsx?$/.test(f));
const rel = (f: string) => relative(SRC, f).split(sep).join("/");

describe("coral discipline (R1)", () => {
  it("uses coral only in allowlisted files", () => {
    const offenders = files
      .filter((f) => !CORAL_ALLOWLIST.includes(rel(f)))
      .filter((f) => {
        const text = readFileSync(f, "utf8");
        // tailwind classes (bg-coral, text-coral/80 ...), the hex, or var(--coral)
        return /\bcoral\b|#ff8a70|--coral/i.test(text);
      })
      .map(rel)
      // tokens.ts defines the value; it is the palette, not a use.
      .filter((f) => f !== "lib/tokens.ts");
    expect(offenders).toEqual([]);
  });

  it("button variant=steer carries the coral class", () => {
    const text = readFileSync(join(SRC, "components/ui/button.tsx"), "utf8");
    expect(text).toMatch(/steer:\s*"[^"]*bg-coral/);
  });

  it("allowlisted files actually exist", () => {
    for (const a of CORAL_ALLOWLIST) {
      expect(files.map(rel)).toContain(a);
    }
  });
});

describe("light mode removal (R2)", () => {
  it("leaves no theme machinery or dark: classes in src", () => {
    const offenders = files.filter((f) =>
      /next-themes|useTheme|ThemeToggle|ThemeProvider|\bdark:/.test(readFileSync(f, "utf8")),
    );
    expect(offenders.map(rel)).toEqual([]);
  });
});
