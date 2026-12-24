/** Where the site lives and the picture a shared link shows. */

/** Vercel gives the production host, without a protocol, as VERCEL_PROJECT_PRODUCTION_URL. */
export function siteUrl(productionHost: string | undefined): URL {
  return new URL(productionHost ? `https://${productionHost}` : "http://localhost:3000");
}

/** A star chart of the made-up sample profile: no real person's data. */
export const SHARE_IMAGE = {
  url: "/og.png",
  width: 1200,
  height: 630,
  alt: "Echelon: a star chart of careers placed around you by how well they fit.",
};
