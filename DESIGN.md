# DESIGN.md — soma-OCR

## Overview
- **What it is:** an open-source OCR API. The only screens are the home page at `/` (what this instance is and how to call it) and the API docs at `/docs`.
- **Audience:** developers who open the service's address in a browser, on desktop mostly.
- **Direction:** *the scanner's view of a page* — corner brackets that frame a found page, lines of text, a highlighter over the line being read. Plain, technical, quiet.
- **Signature element:** the **highlighter** (yellow `#F2C230`): the highlighted line in the mark and the highlighted words in the home headline. Nowhere else.

## Logo
- Files in `app/static`: `logo.svg` / `logo-dark.svg` (mark + wordmark, 262×48), `mark.svg` / `mark-dark.svg` (48×48), `favicon.svg` (ink tile, for 16–64 px).
- Mark: four corner brackets, two ink lines, one ink line on a yellow band. Wordmark "soma-OCR" is drawn with the same 3.5-unit round-capped stroke, so it needs no font.
- Use `logo-dark.svg` on dark backgrounds (`<picture>` with `prefers-color-scheme`); the yellow band and the ink line inside it never change colour.
- Minimum sizes: full logo 120 px wide; mark 24 px; below that use `favicon.svg`. Clear space around it: the height of one bracket arm.
- Don't recolour the band, add effects or set the wordmark in a font.

## Colors
| Token | Light | Dark | Role |
|---|---|---|---|
| `ink` | `#1C2420` | `#ECEFEA` | text, logo strokes, primary button |
| `paper` | `#F6F7F4` | `#141A17` | page background |
| `muted` | `#55605A` | `#A9B3AD` | secondary text |
| `rule` | `#DDE2DC` | `#2E3833` | dividers |
| `mark` | `#F2C230` | `#F2C230` | the highlighter only; text on it is always `#1C2420` |

## Typography
- System UI sans for text and system monospace for code, on purpose: a self-hosted service should not call a font CDN.
- Sizes 14 (code, footer) / 16 (body) / 18 (lede, section titles) / 30 (headline). Weights 400 and 700.

## Layout
- One column, max 720 px, 16 px side gutter, spacing from 8 / 12 / 16 / 24 / 32 / 48 / 64.
- Radius 6 (button), 8 (code block). No shadows, no motion.
