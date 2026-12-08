import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import { OpeningsSection } from "@/components/routes/OpeningsSection";
import { makeOpenings } from "@/test/fixtures";

const body = () => screen.getByRole("region", { name: "Find openings" });

describe("OpeningsSection", () => {
  it("is collapsed by default", async () => {
    render(<OpeningsSection openings={makeOpenings()} />);
    const toggle = screen.getByRole("button", { name: "Find openings" });
    expect(toggle).toHaveAttribute("aria-expanded", "false");
    expect(screen.queryByRole("link")).toBeNull();
    await userEvent.setup().click(toggle);
    expect(toggle).toHaveAttribute("aria-expanded", "true");
    expect(screen.getAllByRole("link").length).toBe(3);
  });

  it("shows the 3 titles as chips", () => {
    render(<OpeningsSection openings={makeOpenings()} defaultOpen />);
    const chips = within(
      within(body()).getByRole("list", { name: /job titles/i }),
    ).getAllByRole("listitem");
    expect(chips.map((c) => c.textContent)).toEqual([
      "Data Scientist",
      "Applied Scientist",
      "Data Analyst",
    ]);
  });

  it("groups the scoped sites as International, Remote, Regional, then the general boards last", () => {
    const scoped = [
      {
        name: "Wellfound",
        url: "https://wellfound.com/",
        search_url: null,
        scope: "international" as const,
        general: false,
      },
      {
        name: "Himalayas",
        url: "https://himalayas.app/",
        search_url: null,
        scope: "remote" as const,
        general: false,
      },
      {
        name: "Seek",
        url: "https://www.seek.com/",
        search_url: null,
        scope: "regional" as const,
        general: false,
      },
    ];
    const general = makeOpenings().sites.filter((s) => s.general);
    // LinkedIn Jobs is scope "international" but a general board: it must not head International.
    render(
      <OpeningsSection
        openings={makeOpenings({ sites: [...scoped, ...general] })}
        defaultOpen
      />,
    );
    const heads = within(body())
      .getAllByRole("heading", { level: 3 })
      .map((h) => h.textContent);
    expect(heads).toEqual([
      "International",
      "Remote",
      "Regional",
      "General job boards",
    ]);
    const names = within(body())
      .getAllByRole("link")
      .map((a) => a.textContent ?? "");
    const at = (n: string) => names.findIndex((t) => t.includes(n));
    for (const s of ["Wellfound", "Himalayas", "Seek"]) {
      expect(at("LinkedIn Jobs")).toBeGreaterThan(at(s));
      expect(at("Indeed")).toBeGreaterThan(at(s));
    }
  });

  it("with only general boards shows just the General job boards group", () => {
    render(
      <OpeningsSection
        openings={makeOpenings({
          sites: makeOpenings().sites.filter((s) => s.general),
        })}
        defaultOpen
      />,
    );
    const heads = within(body())
      .getAllByRole("heading", { level: 3 })
      .map((h) => h.textContent);
    expect(heads).toEqual(["General job boards"]);
  });

  it("labels a search link and a home-page link as the addendum words them", () => {
    render(<OpeningsSection openings={makeOpenings()} defaultOpen />);
    const search = screen.getByRole("link", {
      name: /Search “Data Scientist” on LinkedIn Jobs/,
    });
    expect(search).toHaveAttribute(
      "href",
      "https://www.linkedin.com/jobs/search/?keywords=Data%20Scientist",
    );
    const home = screen.getByRole("link", {
      name: /Himalayas: search there for “Data Scientist”/,
    });
    expect(home).toHaveAttribute("href", "https://himalayas.app/");
  });

  it("every link opens in a new tab with noopener noreferrer", () => {
    render(<OpeningsSection openings={makeOpenings()} defaultOpen />);
    const links = screen.getAllByRole("link");
    expect(links.length).toBe(3);
    for (const a of links) {
      expect(a).toHaveAttribute("target", "_blank");
      expect(a.getAttribute("rel")?.split(" ").sort()).toEqual([
        "noopener",
        "noreferrer",
      ]);
    }
  });

  it("skips a scope with no sites", () => {
    render(
      <OpeningsSection
        openings={makeOpenings({
          sites: makeOpenings().sites.filter((s) => s.scope !== "remote"),
        })}
        defaultOpen
      />,
    );
    expect(
      within(body()).queryByRole("heading", { name: "Remote" }),
    ).toBeNull();
  });

  it("no element has a coral class", () => {
    render(<OpeningsSection openings={makeOpenings()} defaultOpen />);
    for (const el of document.body.querySelectorAll("*")) {
      expect(el.getAttribute("class") ?? "").not.toMatch(/coral/);
    }
  });

  it("opens and closes with no animation classes", () => {
    render(<OpeningsSection openings={makeOpenings()} defaultOpen />);
    for (const el of document.body.querySelectorAll("*")) {
      expect(el.getAttribute("class") ?? "").not.toMatch(
        /\b(animate-|transition)/,
      );
    }
  });
});
