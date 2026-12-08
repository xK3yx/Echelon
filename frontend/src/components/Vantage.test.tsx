import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

vi.mock("@/lib/api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/lib/api")>()),
  api: { getChatHistory: vi.fn().mockResolvedValue({ messages: [] }), sendChatMessage: vi.fn() },
}));

import { Vantage } from "@/components/Vantage";

describe("Vantage", () => {
  it("the floating launcher clears the home indicator and the right-hand notch", () => {
    const client = new QueryClient();
    render(
      <QueryClientProvider client={client}>
        <Vantage recommendationId="rec-1" />
      </QueryClientProvider>,
    );
    const launcher = screen.getByRole("button", { name: "Open Vantage career assistant" });
    expect(launcher.className).toContain("env(safe-area-inset-bottom)");
    expect(launcher.className).toContain("env(safe-area-inset-right)");
  });

  it("the open panel's phone width subtracts both side insets", async () => {
    const client = new QueryClient();
    render(
      <QueryClientProvider client={client}>
        <Vantage recommendationId="rec-1" />
      </QueryClientProvider>,
    );
    await userEvent.setup().click(screen.getByRole("button", { name: "Open Vantage career assistant" }));
    const panel = screen.getByRole("button", { name: "Close Vantage" }).closest("div.fixed");
    expect(panel?.className).toContain("env(safe-area-inset-left)");
    expect(panel?.className).toContain("env(safe-area-inset-right)");
    expect(panel?.className).toContain("100vw-2rem-env(safe-area-inset-left)-env(safe-area-inset-right)");
  });
});
