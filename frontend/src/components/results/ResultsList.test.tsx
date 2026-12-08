import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { ResultsList } from "@/components/results/ResultsList";
import { makeRichResult } from "@/test/fixtures";

function renderList(props: { search?: boolean } = {}) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <ResultsList
        result={makeRichResult()}
        recommendationId="r1"
        focusedCode={null}
        onFocus={vi.fn()}
        {...props}
      />
    </QueryClientProvider>,
  );
}

describe("ResultsList search prop", () => {
  it("shows the reserve search by default when the result has a reserve index", () => {
    renderList();
    expect(screen.getByRole("searchbox")).toBeInTheDocument();
  });

  it("renders no ReserveSearch at all with search={false}, whatever the data says", () => {
    expect(makeRichResult().reserve_index?.length).toBeGreaterThan(0);
    const { container } = renderList({ search: false });
    expect(screen.queryByRole("searchbox")).toBeNull();
    expect(container.querySelector("#career-search")).toBeNull();
  });
});
