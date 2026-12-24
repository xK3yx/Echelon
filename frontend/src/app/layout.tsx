import type { Metadata, Viewport } from "next";
import { EB_Garamond, Hanken_Grotesk } from "next/font/google";
import "@/styles/globals.css";
import { Providers } from "./providers";
import { SHARE_IMAGE, siteUrl } from "@/lib/site";

// Variable fonts, self-hosted by next/font at build time: no runtime request
// to Google. EB Garamond carries headings, tier names (italic) and small caps.
const serif = EB_Garamond({
  subsets: ["latin"],
  style: ["normal", "italic"],
  variable: "--font-serif",
  display: "swap",
});

const sans = Hanken_Grotesk({
  subsets: ["latin"],
  variable: "--font-sans",
  display: "swap",
});

/** viewport-fit=cover lets env(safe-area-inset-bottom) clear the phone bar of the home indicator. */
export const viewport: Viewport = { viewportFit: "cover" };

const title = "Echelon — Career Intelligence";
const description = "Career recommendations from O*NET occupational data, with the evidence for each.";

export const metadata: Metadata = {
  metadataBase: siteUrl(process.env.VERCEL_PROJECT_PRODUCTION_URL),
  title,
  description,
  openGraph: { title, description, siteName: "Echelon", type: "website", images: [SHARE_IMAGE] },
  twitter: { card: "summary_large_image", title, description, images: [SHARE_IMAGE] },
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en" className={`${serif.variable} ${sans.variable}`}>
      <body className="min-h-screen bg-ground pl-[env(safe-area-inset-left)] pr-[env(safe-area-inset-right)] font-sans text-ink">
        <a
          href="#main-content"
          className="sr-only focus:not-sr-only focus:fixed focus:left-[calc(1rem+env(safe-area-inset-left))] focus:top-[calc(1rem+env(safe-area-inset-top))] focus:z-[10000] focus:bg-white focus:px-4 focus:py-3 focus:text-sm focus:font-bold focus:text-ground"
        >
          Skip to main content
        </a>
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}
