// @vitest-environment node
import { readFileSync } from "node:fs";
import { describe, expect, it, vi } from "vitest";
import { SHARE_IMAGE, siteUrl } from "./site";

vi.mock("next/font/google", () => ({
  EB_Garamond: () => ({ variable: "--font-serif" }),
  Hanken_Grotesk: () => ({ variable: "--font-sans" }),
}));
vi.mock("@/app/providers", () => ({ Providers: () => null }));

describe("siteUrl", () => {
  it("is the Vercel production address when Vercel gives one", () => {
    expect(siteUrl("echelon.vercel.app").href).toBe("https://echelon.vercel.app/");
  });

  it("falls back to the local address", () => {
    expect(siteUrl(undefined).href).toBe("http://localhost:3000/");
    expect(siteUrl("").href).toBe("http://localhost:3000/");
  });
});

describe("link previews", () => {
  it("has a 1200x630 PNG for the picture", () => {
    const png = readFileSync(new URL("../../public/og.png", import.meta.url));
    expect(png.subarray(1, 4).toString()).toBe("PNG");
    expect([png.readUInt32BE(16), png.readUInt32BE(20)]).toEqual([1200, 630]);
    expect(SHARE_IMAGE).toMatchObject({ url: "/og.png", width: 1200, height: 630 });
  });

  it("gives every page Open Graph and Twitter tags with the picture and an absolute base", async () => {
    vi.stubEnv("VERCEL_PROJECT_PRODUCTION_URL", "echelon.vercel.app");
    vi.resetModules();
    const { metadata } = await import("@/app/layout");
    vi.unstubAllEnvs();
    expect(String(metadata.metadataBase)).toBe("https://echelon.vercel.app/");
    expect(metadata.openGraph).toMatchObject({
      title: "Echelon — Career Intelligence",
      siteName: "Echelon",
      images: [SHARE_IMAGE],
    });
    expect(metadata.twitter).toMatchObject({ card: "summary_large_image", images: [SHARE_IMAGE] });
  });

  it("gives a shared result its own words, no personal details, and keeps it out of search", async () => {
    const { metadata } = await import("@/app/r/[id]/layout");
    expect(metadata.title).toBe("A shared sky — Echelon");
    expect(metadata.robots).toMatchObject({ index: false, follow: false });
    expect(metadata.openGraph).toMatchObject({ title: metadata.title, images: [SHARE_IMAGE] });
    expect(metadata.twitter).toMatchObject({ title: metadata.title, images: [SHARE_IMAGE] });
    expect(metadata.openGraph).toHaveProperty("description", metadata.description);
  });
});
