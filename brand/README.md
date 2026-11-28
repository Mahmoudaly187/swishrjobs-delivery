# Brand assets for the storefront

Everything here is built from the company's **own** logo files in the main repository
(`site/assets/swishrjobs-mark-light.png`, `swishrjobs-lockup-horizontal-light.png`,
`assets/swishrjobs-logo.png`). No mark is redrawn: the scripts decode the real PNG and
reframe it, so what is published is the brand, at the right size and ratio.

| File | What it is | Where it is used |
|---|---|---|
| `profile-picture-1024.png` | the real mark, centred on the brand ink colour `#001020`, 1:1 | WURK profile picture |
| `covers/*.png` | 1600x1000 (16:10) service covers: the real mark top-left, a pictogram for the service, a deliverable panel, the green brand swish | WURK store listings |

`real_logo.py` is a PNG decoder/writer in the standard library (no imaging dependency);
`mark_compose.py` alpha-composites the mark; `make_covers.py` draws the cover ground and the
service pictograms. Regenerate with `python3 make_covers.py` then `python3 mark_compose.py`.

The pictograms (a table grid, braces, a terminal prompt, a document, a diff) are diagrams of
what the service returns, not part of the logo. The logo is only ever the decoded file.
