import { describe, expect, it } from "vitest";

import { evidenceLine, gapNames } from "@/lib/evidence";
import { makeCareer } from "@/test/fixtures";

const gap = (id: string, name: string, kind = "skill") => ({
  element_id: id,
  element_name: name,
  kind,
  importance: 4,
  level_required: 4,
});

const withGaps = (...gaps: ReturnType<typeof gap>[]) =>
  makeCareer({ evidence: { ...makeCareer().evidence, gaps } });

describe("gapNames", () => {
  it("shows an exact-name duplicate once", () => {
    const c = withGaps(
      gap("a", "Mathematics"),
      gap("b", "Mathematics", "knowledge"),
    );
    expect(gapNames(c)).toEqual(["Mathematics"]);
  });

  it("keeps the order of first appearance", () => {
    const c = withGaps(
      gap("a", "Writing"),
      gap("b", "Mathematics"),
      gap("c", "Writing", "knowledge"),
    );
    expect(gapNames(c)).toEqual(["Writing", "Mathematics"]);
  });

  it("leaves distinct names untouched", () => {
    const c = withGaps(
      gap("a", "Writing"),
      gap("b", "Mathematics"),
      gap("c", "Biology", "knowledge"),
    );
    expect(gapNames(c)).toEqual(["Writing", "Mathematics", "Biology"]);
  });

  it("is empty without gaps", () => {
    expect(gapNames(withGaps())).toEqual([]);
  });
});

describe("evidenceLine for a flat-interest career (v2.3.4)", () => {
  it("names the interest match only when interests were not neutral", () => {
    expect(evidenceLine(makeCareer())).toContain("match");
    const flat = makeCareer({
      entry: "skills",
      entry_reason: "flat_interests",
    });
    expect(evidenceLine(flat)).not.toMatch(/Investigative|Realistic|match$/);
  });
});
