import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { makeCareer, makeElectriciansRoutes, makeEmptyRoutes, makeRoutes } from "@/test/fixtures";

const apiMock = vi.hoisted(() => ({ getRoutes: vi.fn() }));
vi.mock("@/lib/api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/lib/api")>()),
  api: apiMock,
}));

import { EvidencePanel } from "@/components/results/EvidencePanel";

function renderPanel() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <EvidencePanel career={makeCareer()} recommendationId="rec-1" />
    </QueryClientProvider>,
  );
}

afterEach(() => vi.clearAllMocks());

describe("EvidencePanel: Routes (R7)", () => {
  it("shows only the Routes headline and a link to the detail page", async () => {
    apiMock.getRoutes.mockResolvedValue(
      makeRoutes({
        apprenticeship: { titles: ["Data Analyst"], years_min: 2, years_max: 3 },
        licence_note: true,
      }),
    );
    renderPanel();
    const headline = await screen.findByText(/^Usually:/);
    expect(headline).toHaveTextContent("Usually: Bachelor's · Master's");
    expect(apiMock.getRoutes).toHaveBeenCalledWith("15-2051.00");

    const link = screen.getByRole("link", { name: "Routes in" });
    expect(link).toHaveAttribute("href", "/results/rec-1/career/15-2051.00#routes-in");

    const text = document.body.textContent ?? "";
    expect(text).not.toMatch(/%/);
    expect(text).not.toMatch(/Based on US data/);
    expect(text).not.toMatch(/Foundation/);
    expect(text).not.toMatch(/Apprenticeship/);
    expect(text).not.toMatch(/On the job|Experience:/);
    expect(text).not.toMatch(/licence/);
    expect(text).not.toMatch(/Computer Science/);
  });

  it("with no education data shows only the link", async () => {
    apiMock.getRoutes.mockResolvedValue(makeEmptyRoutes());
    renderPanel();
    await waitFor(() => expect(apiMock.getRoutes).toHaveBeenCalled());
    expect(await screen.findByRole("link", { name: "Routes in" })).toBeInTheDocument();
    expect(screen.queryByText(/^Usually:/)).toBeNull();
  });

  it("uses the headline levels only, never the ladder", async () => {
    apiMock.getRoutes.mockResolvedValue(makeElectriciansRoutes());
    renderPanel();
    expect(await screen.findByText(/^Usually:/)).toHaveTextContent(
      "Usually: Vocational certificate / diploma · Secondary school",
    );
  });
});
