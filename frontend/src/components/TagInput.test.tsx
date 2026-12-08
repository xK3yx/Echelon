import { useState } from "react";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import { TagInput } from "@/components/TagInput";

const SUGGESTIONS = ["Python", "Pytest", "Pandas", "Photoshop"];

function Harness({ initial = [] as string[] }) {
  const [value, setValue] = useState<string[]>(initial);
  return <TagInput value={value} onChange={setValue} suggestions={SUGGESTIONS} id="skills" />;
}

describe("TagInput hit targets", () => {
  it("keeps chips and the text box at 44px (min-h-11) at every size", () => {
    render(<Harness initial={["Go"]} />);
    const chip = screen.getByRole("button", { name: "Remove Go" });
    const input = screen.getByRole("combobox");
    for (const el of [chip, input]) {
      expect(el.className).toMatch(/(^|\s)min-h-11(\s|$)/);
      expect(el.className).not.toMatch(/min-h-8/);
    }
  });
});

describe("TagInput combobox", () => {
  it("points aria-activedescendant at the active option, starting with the first", async () => {
    const user = userEvent.setup();
    render(<Harness />);
    const input = screen.getByRole("combobox");
    await user.type(input, "p");
    const options = screen.getAllByRole("option");
    expect(options.length).toBeGreaterThan(1);
    expect(input).toHaveAttribute("aria-activedescendant", options[0].id);
    expect(options[0]).toHaveAttribute("aria-selected", "true");
  });

  it("moves between options with ArrowDown and ArrowUp, and Enter adds the active one", async () => {
    const user = userEvent.setup();
    render(<Harness />);
    const input = screen.getByRole("combobox");
    await user.type(input, "p");
    const options = screen.getAllByRole("option");
    await user.keyboard("{ArrowDown}");
    expect(input).toHaveAttribute("aria-activedescendant", options[1].id);
    expect(options[1]).toHaveAttribute("aria-selected", "true");
    expect(options[0]).toHaveAttribute("aria-selected", "false");
    await user.keyboard("{ArrowDown}{ArrowUp}");
    expect(input).toHaveAttribute("aria-activedescendant", options[1].id);
    await user.keyboard("{Enter}");
    expect(screen.getByRole("button", { name: `Remove ${options[1].textContent}` })).toBeInTheDocument();
  });

  it("wraps at the ends and has no active descendant when the list is closed", async () => {
    const user = userEvent.setup();
    render(<Harness />);
    const input = screen.getByRole("combobox");
    expect(input).not.toHaveAttribute("aria-activedescendant");
    await user.type(input, "p");
    const options = screen.getAllByRole("option");
    await user.keyboard("{ArrowUp}");
    expect(input).toHaveAttribute("aria-activedescendant", options[options.length - 1].id);
    await user.keyboard("{Escape}");
    expect(input).not.toHaveAttribute("aria-activedescendant");
  });
});
