import Link from "next/link";
import { Button } from "@/components/ui/button";
import { SampleSky } from "@/components/landing/SampleSky";
import { TIER_LABEL, TIER_ORDER } from "@/lib/families";
import { SAMPLE } from "@/lib/sample";

/** How it works, in three plain sentences: the profile, the sky, the evidence. */
const HOW = [
  {
    term: "Your profile",
    text: "List your skills or upload a resume, add your education, rate your interests and say how you like to work.",
  },
  {
    term: "Your sky",
    text: "Echelon scores every occupation in O*NET against that profile and places the best around you: the nearer and brighter a star, the better it fits.",
  },
  {
    term: "The evidence",
    text: "Each career shows why it is there: the skills that transfer, the interests and work styles that match, and the gaps. An AI explains it, but only from that data.",
  },
];

/** The careers the chart draws, brightest first (the chart's own stepping order). */
const SHOWN = SAMPLE.careers
  .filter((c) => c.tier !== null && !c.dismissed && !c.reserve)
  .sort((a, b) => b.fit - a.fit || a.code.localeCompare(b.code));

const linkClass ="text-ink underline hover:text-white";

export default function HomePage() {
  return (
    <div>
      <header className="border-b border-rule">
        <div className="mx-auto flex h-16 max-w-[1280px] items-center justify-between px-4 sm:px-6 lg:px-12">
          <span
            className="font-serif text-2xl text-white"
            style={{ fontVariantCaps: "all-small-caps", letterSpacing: "0.04em" }}
          >
            Echelon
          </span>
          <a
            href="https://github.com/xK3yx/Echelon"
            target="_blank"
            rel="noopener noreferrer"
            className={`inline-flex min-h-11 items-center text-sm ${linkClass}`}
          >
            Source on GitHub
          </a>
        </div>
      </header>

      <main id="main-content" tabIndex={-1} className="focus:outline-none">
        {/* The promise and Start, then the sample sky: side by side from xl, stacked below. */}
        <section className="mx-auto grid max-w-[1280px] items-center gap-x-12 gap-y-10 px-4 pb-16 pt-8 sm:px-6 md:pt-12 lg:px-12 xl:grid-cols-[minmax(0,1fr)_minmax(0,2fr)] xl:pb-12 xl:pt-10">
          <div className="max-w-xl">
            <h1 className="text-balance font-serif text-[32px] font-semibold leading-[1.1] text-white md:text-5xl xl:text-[52px]">
              See where you could thrive, and why.
            </h1>
            <p className="mt-5 max-w-[60ch] text-base leading-relaxed text-ink md:text-lg">
              Echelon places real careers around you by how well they fit your
              skills, interests and way of working, with the evidence for each.
            </p>
            <div className="mt-8 flex flex-wrap items-center gap-x-5 gap-y-3">
              <Button asChild size="lg" className="text-base">
                <Link href="/profile">Start</Link>
              </Button>
              <span className="text-sm text-ink-2">
                No account needed. Your profile is stored anonymously.
              </span>
            </div>
          </div>

          <figure className="min-w-0">
            <SampleSky />
            <figcaption className="mt-3 text-center text-[13px] leading-snug text-ink-2">
              {SAMPLE.label}
            </figcaption>
          </figure>

          {/* The sky's names. Phones label only the Strong stars, so the list shows there;
              wider, every star is labelled and the list stays for screen readers. */}
          <div className="md:sr-only xl:col-start-2">
            <ul aria-label="Careers in the sample sky" className="grid gap-5 sm:grid-cols-3">
              {TIER_ORDER.map((tier) => (
                <li key={tier}>
                  <p id={`sample-${tier}`} className="font-serif text-lg italic text-white">
                    {TIER_LABEL[tier]}
                  </p>
                  <ul aria-labelledby={`sample-${tier}`} className="mt-1 space-y-1 text-[15px] text-ink">
                    {SHOWN.filter((c) => c.tier === tier).map((c) => (
                      <li key={c.code}>{c.title}</li>
                    ))}
                  </ul>
                </li>
              ))}
            </ul>
          </div>
        </section>

        <section aria-labelledby="how" className="border-t border-rule">
          <div className="mx-auto max-w-[1280px] px-4 py-16 sm:px-6 lg:px-12">
            <h2 id="how" className="font-serif text-2xl font-semibold text-white">
              How it works
            </h2>
            <dl className="mt-6 max-w-3xl divide-y divide-rule border-y border-rule">
              {HOW.map((h) => (
                <div key={h.term} className="grid gap-1 py-5 sm:grid-cols-[11rem_minmax(0,1fr)] sm:gap-6">
                  <dt
                    className="font-serif text-lg text-white"
                    style={{ fontVariantCaps: "all-small-caps", letterSpacing: "0.08em" }}
                  >
                    {h.term}
                  </dt>
                  <dd className="max-w-[65ch] leading-relaxed text-ink">{h.text}</dd>
                </div>
              ))}
            </dl>
          </div>
        </section>
      </main>

      <footer className="border-t border-rule">
        <div className="mx-auto max-w-[1280px] space-y-2 px-4 py-6 text-sm leading-relaxed text-ink-2 sm:px-6 lg:px-12">
          <p>
            Echelon v2.3, a portfolio project by xK3yx.{" "}
            <a
              href="https://github.com/xK3yx/Echelon"
              target="_blank"
              rel="noopener noreferrer"
              className={linkClass}
            >
              View source
            </a>
          </p>
          <p className="max-w-[75ch]">
            This product uses data from{" "}
            <a
              href="https://www.onetonline.org/"
              target="_blank"
              rel="noopener noreferrer"
              className={linkClass}
            >
              O*NET OnLine
            </a>{" "}
            by the U.S. Department of Labor, Employment and Training Administration
            (USDOL/ETA), used under CC BY 4.0. O*NET® is a trademark of USDOL/ETA.
          </p>
        </div>
      </footer>
    </div>
  );
}
