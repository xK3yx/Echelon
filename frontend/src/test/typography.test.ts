import { readdirSync, readFileSync, statSync } from "node:fs";
import { join, relative, sep } from "node:path";
import { describe, expect, it } from "vitest";

// R19 (revised): EB Garamond has no real small caps, so labels are real uppercase with tracking.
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

describe("no synthesised small caps", () => {
  it("uses none of small-caps, font-variant, smcp or c2sc in the source", () => {
    const offenders = files.filter((f) =>
      /small-?caps|font-?variant(?!-numeric)|fontVariant(?!Numeric)|smcp|c2sc/i.test(readFileSync(f, "utf8")),
    );
    expect(offenders.map((f) => relative(SRC, f).split(sep).join("/"))).toEqual([]);
  });

  it("Tailwind config adds no small-caps utility", () => {
    const cfg = readFileSync(join(SRC, "..", "tailwind.config.ts"), "utf8");
    expect(cfg).not.toMatch(/small-?caps|font-?variant|smcp|c2sc/i);
  });
});
