import type { Metadata } from "next";
import { SHARE_IMAGE } from "@/lib/site";

// The same words for every shared result: a preview never carries anything about its owner.
const title = "A shared sky — Echelon";
const description =
  "Someone shared their career sky: careers placed by how well they fit, with the evidence for each.";

export const metadata: Metadata = {
  title,
  description,
  robots: { index: false, follow: false },
  // Next replaces these objects rather than merging them, so the picture is named again.
  openGraph: { title, description, siteName: "Echelon", type: "website", images: [SHARE_IMAGE] },
  twitter: { card: "summary_large_image", title, description, images: [SHARE_IMAGE] },
};

export default function SharedLayout({ children }: { children: React.ReactNode }) {
  return children;
}
