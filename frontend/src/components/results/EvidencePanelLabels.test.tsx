import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import type { CareerResult } from "@/lib/types";
import { makeCareer } from "@/test/fixtures";

vi.mock("@/lib/api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/lib/api")>()),
  api: { getRoutes: vi.fn(() => new Promise(() => {})) },
}));

import { EvidencePanel } from "@/components/results/EvidencePanel";

const LINE = "Your skills fit; your interests point elsewhere.";
const FLAT = "Picked from your skills; your interests were neutral.";

const match = (
  user_skill: string,
  element_id: string,
  element_name: string,
) => ({
  user_skill,
  element_id,
  element_name,
  importance: 4,
});

function text(career: CareerResult) {
  const { container } = render(
    <QueryClientProvider client={new QueryClient()}>
      <EvidencePanel career={career} recommendationId="rec-1" />
    </QueryClientProvider>,
  );
  return container.textContent ?? "";
}

describe("EvidencePanel labels (v2.3.1)", () => {
  it("names knowledge areas apart from skills", () => {
    const career = makeCareer({
      evidence: {
        ...makeCareer().evidence,
        transferable: [
          match("Python", "2.B.3.e", "Programming"),
          match("calculus", "2.A.1.e", "Mathematics"),
          match("quantum mechanics", "2.C.4.b", "Physics"),
        ],
      },
    });
    expect(text(career)).toContain(
      "(O*NET skill: Programming, Mathematics · O*NET knowledge: Physics)",
    );
  });

  it("says basic skills are not listed when there are no gaps", () => {
    const career = makeCareer({
      evidence: { ...makeCareer().evidence, gaps: [] },
    });
    expect(text(career)).toContain(
      "No gaps found in the O*NET data. Basic skills such as reading, speaking and critical thinking are not listed.",
    );
  });

  it("says once why a skills-led career is shown", () => {
    expect(text(makeCareer({ entry: "skills" })).split(LINE)).toHaveLength(2);
  });

  it("says interests were neutral when flat interests opened the skills door", () => {
    const flat = text(
      makeCareer({ entry: "skills", entry_reason: "flat_interests" }),
    );
    expect(flat.split(FLAT).length).toBe(2);
    expect(flat).not.toContain(LINE);
    expect(
      text(makeCareer({ entry: "skills", entry_reason: "skills" })),
    ).toContain(LINE);
  });

  it("leaves out the interest line when flat interests opened the skills door", () => {
    const flat = text(
      makeCareer({ entry: "skills", entry_reason: "flat_interests" }),
    );
    expect(flat).not.toContain("Matches your interest");
    expect(
      text(makeCareer({ entry: "skills", entry_reason: "skills" })),
    ).toContain("Matches your interest");
    expect(text(makeCareer())).toContain("Matches your interest");
  });

  it("says nothing extra for an interest-led career or a result without entry", () => {
    expect(text(makeCareer({ entry: "interest" }))).not.toContain(LINE);
    expect(text(makeCareer())).not.toContain(LINE);
  });
});
