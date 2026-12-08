import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import { RoutesSection } from "@/components/routes/RoutesSection";
import {
  makeElectriciansRoutes,
  makeEmptyRoutes,
  makeRoutes,
} from "@/test/fixtures";
import type { Routes } from "@/lib/types";

const FOOTER = "Based on US data (O*NET). Degree names and routes differ by country.";
const FOUNDATION = "Foundation / pre-university (or equivalent school-leaving qualifications)";
const EMPTY = "No education data for this career in O*NET.";
const LICENCE =
  "Many countries require a licence or certificate for this work. Check the rules where you'll work.";
const LOCAL_NAMES =
  "Apprenticeships exist in most countries under local names (for example vocational or TVET programmes).";

/** Renders Routes open, so every line is in the document. */
function renderOpen(routes: Routes) {
  return render(<RoutesSection routes={routes} defaultOpen />);
}

/** The region holding the Routes body. */
const body = () => screen.getByRole("region", { name: "Routes in" });

/** Expand every inner disclosure ("Every level", "more fields"). */
async function expandAll() {
  const user = userEvent.setup();
  for (const b of screen.queryAllByRole("button", { expanded: false })) {
    await user.click(b);
  }
}

describe("RoutesSection", () => {
  it("shows the foundation step first, then the bachelor's fields (Bachelor's-led fixture)", () => {
    renderOpen(makeRoutes());
    const steps = within(body()).getAllByRole("listitem", { name: /./ });
    expect(steps[0]).toHaveAccessibleName(FOUNDATION);
    expect(steps[1]).toHaveAccessibleName("Bachelor's");
    expect(within(steps[0]).getByText("The usual entry to a bachelor's outside the US.")).toBeInTheDocument();
    expect(within(steps[1]).getByText(/Computer Science · Data Science, General · Statistics, General/)).toBeInTheDocument();
  });

  it("sets step names in real uppercase with tracking, not small caps", () => {
    renderOpen(makeRoutes());
    const name = within(body()).getByText("Bachelor's", { selector: "p" });
    expect(name.className).toMatch(/\buppercase\b/);
    expect(name.className).toMatch(/tracking-\[0\.1em\]/);
    expect(name.className).not.toMatch(/small-caps/);
  });

  it("shows the headline levels with their shares and source", () => {
    renderOpen(makeRoutes());
    const usual = within(body()).getByText(/^Usually:/).closest("[data-source]") as HTMLElement;
    expect(usual).toHaveTextContent("Usually: Bachelor's (85%) · Master's (12%)");
    expect(usual).toHaveTextContent("O*NET, US data");
  });

  it("keeps shares under 10% out of the headline but lists them in the expanded view", async () => {
    renderOpen(makeRoutes());
    expect(within(body()).queryByText(/Secondary school/)).toBeNull();
    const toggle = within(body()).getByRole("button", { name: /every level/i });
    expect(toggle).toHaveAttribute("aria-expanded", "false");
    await userEvent.setup().click(toggle);
    expect(toggle).toHaveAttribute("aria-expanded", "true");
    const all = within(body()).getByRole("list", { name: /every level/i });
    expect(all).toHaveTextContent("Secondary school (3%)");
    expect(all).toHaveTextContent("Graduate certificate (under 1%)");
  });

  it("groups specialisations under their series", () => {
    renderOpen(makeRoutes());
    const masters = within(body()).getByRole("listitem", { name: "Master's" });
    expect(masters).toHaveTextContent("Computer Science · specialisations: Artificial Intelligence · Data Science, General");
  });

  it("a later step with the same fields as an earlier one keeps them behind a toggle", async () => {
    const routes = makeRoutes();
    routes.ladder[2] = { ...routes.ladder[1], step: "Master's" };
    renderOpen(routes);
    const masters = within(body()).getByRole("listitem", { name: "Master's" });
    expect(masters).not.toHaveTextContent(/Computer Science/);
    const toggle = within(masters).getByRole("button", { name: /fields of study/i });
    expect(toggle).toHaveAttribute("aria-expanded", "false");
    await userEvent.setup().click(toggle);
    expect(masters).toHaveTextContent("Computer Science · Data Science, General · Statistics, General");
  });

  it("puts the rest of the fields behind a 'more' control", async () => {
    renderOpen(makeRoutes());
    expect(screen.queryByText(/Informatics/)).toBeNull();
    await userEvent.setup().click(screen.getByRole("button", { name: /2 more fields/i }));
    expect(screen.getByText(/Mathematics and Computer Science · Informatics/)).toBeInTheDocument();
  });

  it("Electricians: apprenticeship titles and the licence note, with no year line", () => {
    renderOpen(makeElectriciansRoutes());
    const b = body();
    expect(within(b).getByText("Apprenticeship: paid training while working")).toBeInTheDocument();
    expect(b).toHaveTextContent("Electrician · Electrician, Maintenance · Neon-Sign Servicer");
    expect(within(b).getByText(LOCAL_NAMES)).toBeInTheDocument();
    expect(within(b).getByText(LICENCE)).toBeInTheDocument();
    expect(b).not.toHaveTextContent(/years in US programmes/);
  });

  it("shows the apprenticeship years next to the 'US programmes' label when both are known", () => {
    const routes = makeElectriciansRoutes();
    routes.apprenticeship = { ...routes.apprenticeship!, years_min: 4, years_max: 5 };
    renderOpen(routes);
    const line = screen.getByText("about 4–5 years in US programmes");
    expect(line.closest("[data-source]")).toHaveAttribute("data-source", "US programmes");
  });

  it("omits the year line when only one end of the range is known", () => {
    const routes = makeElectriciansRoutes();
    routes.apprenticeship = { ...routes.apprenticeship!, years_min: 4, years_max: null };
    renderOpen(routes);
    expect(body()).not.toHaveTextContent(/years in US programmes/);
  });

  it("shows no licence note when the flag is false", () => {
    renderOpen(makeRoutes());
    expect(screen.queryByText(LICENCE)).toBeNull();
  });

  it("shows the training lines with their source", () => {
    renderOpen(makeRoutes());
    const line = screen.getByText("Experience: usually 6–8 years in related work");
    expect(line.closest("[data-source]")).toHaveAttribute("data-source", "O*NET, US data");
    expect(screen.getByText("On the job: usually over 3 months, up to 6 months")).toBeInTheDocument();
  });

  it("empty: shows the empty sentence and the footer, and no levels or ladder", () => {
    renderOpen(makeEmptyRoutes());
    const b = body();
    expect(within(b).getByText(EMPTY)).toBeInTheDocument();
    expect(within(b).getByText(FOOTER)).toBeInTheDocument();
    expect(b).not.toHaveTextContent(/Usually:/);
    expect(within(b).queryByRole("list", { name: /ladder/i })).toBeNull();
  });

  it("empty with CIP links: keeps the empty sentence, then lists fields of study with no degree level", () => {
    renderOpen(
      makeEmptyRoutes({
        fields: ["Computer Science", "Statistics, General"],
        more_fields: ["Data Analytics, General"],
        apprenticeship: { titles: ["Data Scientist"], years_min: null, years_max: null },
      }),
    );
    const b = body();
    expect(within(b).getByText(EMPTY)).toBeInTheDocument();
    expect(within(b).getByRole("heading", { name: "Fields of study that lead here" })).toBeInTheDocument();
    expect(b).toHaveTextContent("Computer Science · Statistics, General");
    expect(within(b).getByRole("button", { name: "1 more fields" })).toBeInTheDocument();
    expect(b).not.toHaveTextContent(/Bachelor|Master|ladder|Usually:/i);
    expect(within(b).getByText("Data Scientist")).toBeInTheDocument(); // apprenticeship still shows
    expect(within(b).getByText(FOOTER)).toBeInTheDocument();
  });

  it("empty with CIP links across series: groups specialisations under the series", () => {
    renderOpen(
      makeEmptyRoutes({
        specialisations: [
          { series_title: "Artificial Intelligence", programs: ["Artificial Intelligence", "Information Technology"] },
          { series_title: "Computer Science", programs: ["Computer Science"] },
        ],
      }),
    );
    const b = body();
    expect(b).toHaveTextContent("Artificial Intelligence · specialisations: Information Technology");
    expect(within(b).getByText("Computer Science")).toBeInTheDocument();
    expect(within(b).getByText(FOOTER)).toBeInTheDocument();
  });

  it("empty with no CIP links shows no fields heading", () => {
    renderOpen(makeEmptyRoutes());
    expect(within(body()).queryByRole("heading", { name: /fields of study/i })).toBeNull();
  });

  it("every render includes the footer", () => {
    for (const routes of [makeRoutes(), makeElectriciansRoutes(), makeEmptyRoutes()]) {
      const { unmount } = renderOpen(routes);
      expect(within(body()).getByText(FOOTER)).toBeInTheDocument();
      unmount();
    }
  });

  it("is collapsed by default and opens with no animation classes", async () => {
    render(<RoutesSection routes={makeRoutes()} />);
    const toggle = screen.getByRole("button", { name: "Routes in" });
    expect(toggle).toHaveAttribute("aria-expanded", "false");
    expect(screen.queryByText(FOOTER)).toBeNull();
    await userEvent.setup().click(toggle);
    expect(toggle).toHaveAttribute("aria-expanded", "true");
    expect(screen.getByText(FOOTER)).toBeInTheDocument();
    for (const el of document.body.querySelectorAll("*")) {
      expect(el.getAttribute("class") ?? "").not.toMatch(/\b(animate-|transition)/);
    }
  });

  it("a gated career renders open with the reason line in Text, not coral", () => {
    render(
      <RoutesSection
        routes={makeRoutes()}
        defaultOpen
        reason={{ needed_bucket: "a bachelor's degree", your_level: "a diploma" }}
      />,
    );
    expect(screen.getByRole("button", { name: "Routes in" })).toHaveAttribute("aria-expanded", "true");
    const reason = screen.getByText("This usually needs a bachelor's degree; you've told us a diploma.");
    expect(reason).toHaveClass("text-ink");
    // The reason line starts the section.
    expect(body().firstElementChild).toBe(reason);
  });

  it("no element has a coral class", async () => {
    const routes = makeRoutes({
      apprenticeship: { titles: ["Data Analyst"], years_min: 2, years_max: 3 },
      licence_note: true,
    });
    render(
      <RoutesSection
        routes={routes}
        defaultOpen
        reason={{ needed_bucket: "a bachelor's degree", your_level: "a diploma" }}
      />,
    );
    await expandAll();
    for (const el of document.body.querySelectorAll("*")) {
      expect(el.getAttribute("class") ?? "").not.toMatch(/coral/);
    }
  });

  it("every percentage and year sits next to its source label", async () => {
    const routes = makeRoutes({
      apprenticeship: { titles: ["Data Analyst"], years_min: 2, years_max: 3 },
    });
    renderOpen(routes);
    await expandAll();
    const numbered = Array.from(body().querySelectorAll("*")).filter((el) =>
      Array.from(el.childNodes).some(
        (n) =>
          n.nodeType === Node.TEXT_NODE &&
          /\d\s*%|\d%|under 1%|\d\s*(–\s*\d+)?\s*years?\b/.test(n.textContent ?? ""),
      ),
    );
    expect(numbered.length).toBeGreaterThanOrEqual(5);
    for (const el of numbered) {
      const group = el.closest("[data-source]");
      expect(group, el.textContent ?? "").not.toBeNull();
      const label = group!.getAttribute("data-source")!;
      expect(["O*NET, US data", "US programmes"]).toContain(label);
      expect(group).toHaveTextContent(label);
    }
  });

  it("shows a loading line and an error with retry", async () => {
    const { rerender } = render(<RoutesSection defaultOpen loading />);
    expect(screen.getByRole("status")).toHaveTextContent(/Loading/);
    let retried = 0;
    rerender(<RoutesSection defaultOpen error onRetry={() => retried++} />);
    expect(screen.getByRole("alert")).toHaveTextContent(/Could not load/);
    await userEvent.setup().click(screen.getByRole("button", { name: /try again/i }));
    expect(retried).toBe(1);
  });
});
