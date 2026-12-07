import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { TieredResults } from "@/components/TieredResults";
import { makeResult } from "@/test/fixtures";

function renderWithQuery(ui: React.ReactElement) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(<QueryClientProvider client={client}>{ui}</QueryClientProvider>);
}

describe("TieredResults", () => {
  it("renders <TieredResults> with a fixture result", () => {
    renderWithQuery(
      <TieredResults result={makeResult()} recommendationId="rec-1" showDismissed />,
    );

    for (const tier of ["Strong fit", "Stretch", "Wildcard"]) {
      expect(screen.getByRole("heading", { level: 2, name: tier })).toBeInTheDocument();
    }
    expect(screen.getByRole("heading", { level: 3, name: "Data Scientists" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { level: 3, name: "Statisticians" })).toBeInTheDocument();
    expect(
      screen.getByRole("heading", { level: 3, name: "Urban and Regional Planners" }),
    ).toBeInTheDocument();
    // Dismissed careers leave the tiers and appear under Dismissed.
    expect(screen.getByRole("heading", { level: 2, name: "Dismissed" })).toBeInTheDocument();
    expect(screen.queryByRole("heading", { level: 3, name: "Electricians" })).toBeNull();
    expect(screen.getByText("Electricians")).toBeInTheDocument();
    expect(screen.getByText("Juggling")).toBeInTheDocument();
    expect(screen.getByRole("searchbox", { name: "Find a career in your results" })).toBeInTheDocument();
  });
});
