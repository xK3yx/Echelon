# Echelon mockups

Source of the boards on the "Echelon directions" design canvas (claude.ai/artifact/3avcG5odbWdML2qMe7c6NN). They are static mockups in the Design canvas format; open them as reference, not as code to ship. All results shown are sample data.

## Chosen: direction B, polar star chart

- `Starchart.dc.html`: results, desktop (1280×800). Left: the chart. You are the pole at the centre; three rings are tier boundaries (Strong fit, Stretch, Wildcard) labelled in italic EB Garamond; six (to become eight) family sectors named in small caps around the rim; careers are white stars sized by fit; the focused career is coral (#ff8a70); dashed constellation lines join careers that share the person's skills. Right: a 360px evidence panel for the focused career (tier, O*NET code, family, skills that transfer, interest match, the gap) with "More like this" (coral, filled) and "Not for me".
- `StarchartList.dc.html`: the same results as a list (Chart/List toggle in the header). Grouped by tier, brightest first; each row has a star marker sized by fit, the title, one line of evidence and the family. The focused row has a coral left edge. The evidence panel gains "1 of 8" and Previous/Next stepping.
- `StarchartPhone.dc.html`: phone (390×844). Chart above, list below, sticky bottom bar with "Ask Vantage" and "Open <career>".

Palette: ground #0e1f3a, panel #0b1930, rules #2a3d5e, ring strokes #3c5278, secondary text #aab6c8, text #dce3ec, white for emphasis, coral #ff8a70 only for focus and steering. Type: EB Garamond (chart labels, headings), Hanken Grotesk (reading).

Note: the "about 2 months" gap times in the mockups are illustrative. They must not ship unless derived from data (design doc, section 5.4).

## Not chosen (kept for reference)

- `Main.dc.html`: A, typographic prospectus.
- `Binding.dc.html`: C, exposed binding.
- `Canon.dc.html`: the standard career-platform look.
