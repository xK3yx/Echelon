import { describe, expect, it } from "vitest";

import { reasonLine } from "@/lib/routes";

// The backend (app/engine/routes.py reason_line) builds the same sentence from the same phrases.
describe("reasonLine", () => {
  it("reads correctly for an RL bucket's phrase, article included", () => {
    expect(reasonLine({ needed_bucket: "a master's degree", your_level: "a diploma" })).toBe(
      "This usually needs a master's degree; you've told us a diploma.",
    );
    expect(reasonLine({ needed_bucket: "postdoctoral research", your_level: "a PhD" })).toBe(
      "This usually needs postdoctoral research; you've told us a PhD.",
    );
  });

  it("reads correctly for a job-zone phrase", () => {
    expect(reasonLine({ needed_bucket: "a graduate degree", your_level: "high school" })).toBe(
      "This usually needs a graduate degree; you've told us high school.",
    );
  });
});
