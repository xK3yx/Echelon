---
version: 1
slug: "profile"
primary_target: "frontend/src/app/profile/page.tsx"
related_targets: ["frontend/src/components/ResumeUploadWidget.tsx", "frontend/src/components/TagInput.tsx", "frontend/src/components/OnboardingTour.tsx"]
---

# Profile flow

**Mode: Operate.** The person completes a three-step form in about five minutes. Clarity, labels, validation and keyboard flow come first; the world shows in precise details and the forming sky.

World, palette, type, coral rules and motion budget: see `.impeccable/surfaces/results.md`, section "World contract".

## Direction contract

THESIS: Filling in a profile is drawing your own sky: each completed step adds a faint star to a small chart beside the form, so the person sees their input becoming the thing they came for. It refuses the default of a long wizard with a percentage progress bar.

OWN-WORLD: As `results.md` "World contract". Inputs and chips use Control edge `#5b6e8f` outlines on the ground; selected chips and selected ratings show in Emphasis white (fill or 2 px white edge), never coral. Step names in EB Garamond tracked uppercase; helper text in Secondary.

STORY: The person understands what each step asks and why, gives skills (typed or from a resume) and education, interests, and work style, sees their sky forming, and submits to reach their results.

FIRST VIEWPORT: A step header ("Step 1 of 3" in tracked uppercase with the step name in EB Garamond 600), the step's inputs in a single reading column (max ~640 px), and the forming sky (a small polar outline, ~200 px, rings and pole only) to the right on desktop, above the header at a compact size on phones. Back/Next sit at the end of the column; Next is white-filled.

FORM: Three-step form with a forming sky; seed: none (pinned) — "Profile flow: three steps (skills or resume, interests, work style), each adding visibly to a forming sky; it can be finished in about 5 minutes." (spec, Phase 3 surfaces).

FINISH: unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance

## Surface strategy

- Steps (R8): every existing input stays, including Education. Education folds into step 1, "Skills or resume, and education", so the flow is three steps: 1) skills or resume, and education; 2) interests; 3) work style.
- The regression test for dotted work-style ids must keep passing; the flow still submits the same payload.
- Forming sky: one faint star (Text colour, low opacity) fades in when a step is completed; three stars by the end. These stars are not careers and are not placed by data; they are labelled in the sky's `aria-label` as progress ("2 of 3 steps done"). This is the surface's one motion (≤ 400 ms opacity), off under reduced motion.
- Resume upload: restyled (Control edge dropzone, Secondary helper text); errors in words with `role="alert"`, not coloured.
- OnboardingTour: restyled into Panel and Text; it still covers every step.
- Works at 360 px; labels always visible (no placeholder-only labels); hit targets ≥ 44 px.
- Coral never appears in this flow.
