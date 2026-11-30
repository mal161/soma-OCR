# Accuracy benchmark results

Generated with `docker run --rm soma-ocr:test python bench/accuracy.py` (see `bench/accuracy.py`). CER is the character error rate against the known text (0% is perfect); "before" is the pipeline with page clean-up off, "now" is the default. Times are per page on one laptop CPU; compare columns within this run.

Options now: OcrOptions(orient=True, deskew=True, normalize=True)

| Case | CER before | CER now | Confidence before → now | Seconds before → now |
|---|---:|---:|---:|---:|
| letter (eng), clean | 0.0% | 0.0% | 96 → 96 | 0.3 → 0.8 |
| letter (eng), upside down | 87.4% | 0.0% | 46 → 96 | 0.3 → 0.8 |
| letter (eng), sideways (90) | 87.4% | 0.0% | 46 → 96 | 0.3 → 0.8 |
| letter (eng), sideways (270) | 0.0% | 0.0% | 96 → 96 | 0.3 → 0.8 |
| letter (eng), tilted 3 degrees | 0.0% | 0.0% | 95 → 96 | 0.3 → 0.9 |
| letter (eng), tilted -6 degrees | 52.9% | 0.0% | 91 → 96 | 0.2 → 0.9 |
| letter (eng), faint print | 0.0% | 0.0% | 96 → 96 | 0.3 → 0.8 |
| letter (eng), shadow | 26.8% | 0.0% | 96 → 96 | 0.3 → 0.9 |
| letter (eng), blur and noise | 0.0% | 0.0% | 96 → 96 | 0.4 → 1.0 |
| letter (eng), low resolution | 0.0% | 0.0% | 95 → 95 | 0.3 → 1.0 |
| letter (eng), small print | 0.0% | 0.0% | 96 → 96 | 0.3 → 0.8 |
| letter (eng), photocopy | 0.0% | 0.0% | 95 → 95 | 0.4 → 0.9 |
| Kiswahili (swa), clean | 0.0% | 0.0% | 96 → 96 | 0.3 → 0.8 |
| Kiswahili (swa), upside down | 88.9% | 0.0% | 31 → 96 | 0.3 → 0.8 |
| Kiswahili (swa), sideways (90) | 88.9% | 0.0% | 31 → 96 | 0.3 → 0.8 |
| Kiswahili (swa), sideways (270) | 0.0% | 0.0% | 96 → 96 | 0.3 → 0.9 |
| Kiswahili (swa), tilted 3 degrees | 0.0% | 0.0% | 96 → 96 | 0.3 → 1.0 |
| Kiswahili (swa), tilted -6 degrees | 21.5% | 0.0% | 90 → 96 | 0.3 → 0.9 |
| Kiswahili (swa), faint print | 0.0% | 0.0% | 96 → 96 | 0.3 → 0.9 |
| Kiswahili (swa), shadow | 17.4% | 0.0% | 96 → 96 | 0.3 → 0.9 |
| Kiswahili (swa), blur and noise | 0.0% | 0.0% | 96 → 96 | 0.4 → 0.9 |
| Kiswahili (swa), low resolution | 0.0% | 0.0% | 96 → 96 | 0.3 → 0.9 |
| Kiswahili (swa), small print | 0.0% | 0.0% | 96 → 96 | 0.3 → 0.8 |
| Kiswahili (swa), photocopy | 0.0% | 0.0% | 95 → 95 | 0.4 → 0.8 |
| receipt (eng), clean | 0.0% | 0.0% | 96 → 96 | 0.2 → 0.8 |
| receipt (eng), upside down | 89.4% | 0.0% | 34 → 96 | 0.3 → 0.8 |
| receipt (eng), sideways (90) | 86.3% | 0.0% | 39 → 96 | 0.3 → 0.8 |
| receipt (eng), sideways (270) | 30.4% | 0.0% | 96 → 96 | 0.3 → 0.7 |
| receipt (eng), tilted 3 degrees | 0.0% | 0.0% | 94 → 96 | 0.3 → 1.0 |
| receipt (eng), tilted -6 degrees | 31.7% | 0.0% | 92 → 95 | 0.2 → 0.6 |
| receipt (eng), faint print | 0.0% | 0.0% | 95 → 95 | 0.3 → 0.8 |
| receipt (eng), shadow | 25.5% | 0.0% | 96 → 96 | 0.3 → 0.8 |
| receipt (eng), blur and noise | 30.4% | 30.4% | 95 → 95 | 0.5 → 1.1 |
| receipt (eng), low resolution | 0.0% | 0.0% | 96 → 96 | 0.2 → 0.6 |
| receipt (eng), small print | 0.0% | 0.0% | 96 → 96 | 0.2 → 0.5 |
| receipt (eng), photocopy | 52.2% | 52.2% | 83 → 83 | 0.7 → 1.2 |

**Mean CER 22.7% → 2.3%**; clean pages 0.0% → 0.0%; mean time 0.3s → 0.9s per page.

## Not adopted, measured on the hardest two pages (receipt with blur and noise; receipt photocopy)

| Change | Result | Decision |
|---|---|---|
| Single-column layout (`--psm 4`/`6`) instead of automatic | Blurred receipt 30.4% → 0.0%; photocopy 52.2% → 36.6%. The automatic layout reads a receipt's item column and amount column as separate blocks. | Not the default: it would mis-order multi-column documents. Candidate for an opt-in layout setting. |
| Tesseract "best" models instead of "fast" | Photocopy (single column) 36.6% → 24.8%; no change with the automatic layout; about 25% slower and 15 MB larger. | Not adopted. |
| Contrast stretch on every page | Helps one case, hurts another. | Not adopted. |
