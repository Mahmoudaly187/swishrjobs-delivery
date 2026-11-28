# Brand thumbnails

Storefront and listing thumbnails for SwishrJobs services, drawn in code by `make_icons.py`
(pure Python, no imaging library). Palette is the company's measured one
(`docs/BRAND_ASSETS.md` in the main repository): ink `#001020`, accent `#00b050`, light `#f0f0f0`.

| File | Used for |
|---|---|
| `brand.png` | the company mark (profile picture / general) |
| `csv-to-json.png` | CSV to JSON conversion |
| `json-to-csv.png` | JSON to CSV conversion |
| `csv-validate.png` | CSV validation before import |
| `json-schema.png` | JSON Schema validation |
| `python-tool.png` | small Python tool builds |
| `openapi-docs.png` | OpenAPI 3 documentation |
| `diff-review.png` | two-version change review |
| `research-brief.png` | cited research briefs |
| `payment-verify.png` | on-chain USDC payment verification |

Every icon is 512x512 PNG, 6-16 KB. Regenerate with `python3 make_icons.py` (writes `out/`).
