import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";

vi.mock("next/font/google", () => ({
  EB_Garamond: () => ({ variable: "--font-serif" }),
  Hanken_Grotesk: () => ({ variable: "--font-sans" }),
}));
vi.mock("./providers", () => ({
  Providers: ({ children }: { children: React.ReactNode }) => <>{children}</>,
}));

import RootLayout from "./layout";

describe("RootLayout", () => {
  it("pads the shell by the left and right safe-area insets so landscape content clears the notch", () => {
    const html = renderToStaticMarkup(<RootLayout>x</RootLayout>);
    expect(html).toContain("pl-[env(safe-area-inset-left)]");
    expect(html).toContain("pr-[env(safe-area-inset-right)]");
  });

  it("offsets the focus-only skip link by the top and left safe-area insets (it is fixed, so body padding does not reach it)", () => {
    const html = renderToStaticMarkup(<RootLayout>x</RootLayout>);
    expect(html).toContain("focus:left-[calc(1rem+env(safe-area-inset-left))]");
    expect(html).toContain("focus:top-[calc(1rem+env(safe-area-inset-top))]");
  });
});
