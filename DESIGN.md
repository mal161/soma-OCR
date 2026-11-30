# DESIGN.md — soma-OCR

## Overview
- **What it is:** an open-source OCR API. Its screens are the **console** at `/` (Overview) and `/playground`, built from `web/` (React, Vite, Tailwind v4, shadcn/ui), and the API docs at `/docs`. When the console has not been built, `/` falls back to the plain page in `app/home.py`.
- **Audience:** developers who open the service's address in a browser, on desktop mostly, and try a document before integrating.
- **Direction:** *the scanner's view of a page*: corner brackets that frame a found page, lines of text, a highlighter over the line being read. Exact, quiet, a little warm. The console borrows the structure of developer dashboards (Vercel's monochrome surfaces and hairlines, Supabase's left sidebar with status), not their colours.
- **Signature element:** the **highlighter** (yellow `#F2C230`): the band in the logo, the highlighted words in the Overview headline, and the bar sweeping over the line being read in the Playground. Nowhere else: not buttons, links, focus rings or the active nav item.
- **The one rich moment:** the Playground's paper sheet under the scanner's brackets, empty, reading (placeholder lines with the highlighter sweeping) or showing the text that was read. Everything around it stays neutral.

## Logo
- Files in `app/static`: `logo.svg` / `logo-dark.svg` (mark + wordmark, 262×48), `mark.svg` / `mark-dark.svg` (48×48), `favicon.svg` (ink tile, for 16–64 px).
- Mark: four corner brackets, two ink lines, one ink line on a yellow band. Wordmark "soma-OCR" is drawn with the same 3.5-unit round-capped stroke, so it needs no font.
- Use `logo-dark.svg` on dark backgrounds (`<picture>` with `prefers-color-scheme`); the yellow band and the ink line inside it never change colour.
- Minimum sizes: full logo 120 px wide (24 px tall in the console sidebar); mark 24 px; below that use `favicon.svg`. Clear space around it: the height of one bracket arm.
- Don't recolour the band, add effects or set the wordmark in a font.

## Colors (console tokens in `web/src/index.css`; shadcn's semantic names, our values)
| Token | Light | Dark | Role |
|---|---|---|---|
| `background` | `#FBFBFA` | `#0C0E0D` | page |
| `sidebar` | `#F5F6F4` | `#0F1211` | sidebar and phone header |
| `card` | `#FFFFFF` | `#121513` | panels, the instance table |
| `foreground` | `#161A18` | `#EDEFEC` | text; also `primary` (button) |
| `muted-foreground` | `#5B645F` | `#9AA39E` | secondary text, labels, meta |
| `border` / `input` | `#E3E6E2` / `#D8DCD8` | `#232826` / `#2D3330` | hairlines, field borders |
| `accent` | `#EEF0ED` | `#1B1F1D` | hover and active nav (a surface step) |
| `success` / `destructive` / `warning` | `#1D7A4B` / `#B42318` / `#9A5B0A` | `#4CC08A` / `#F97066` / `#E6A23C` | status dot, errors, low confidence only |
| `paper` / `paper-line` | `#FFFFFF` / `#DFE3DE` | `#F3F2EC` / `#D9D8CF` | the paper sheet stays light in both themes |
| `terminal` (+ `-line`, `-foreground`, `-muted`) | `#0F1211` … | same | code blocks are always dark, like a terminal |
| `highlighter` | `#F2C230` | `#F2C230` | signature only; text on it is always `highlighter-ink` `#1C2420` |
- Neutrals are graphite with a faint ink-green tint, from the logo's ink. No gradients, glows or coloured shadows.
- Contrast: body and muted text ≥ 4.5:1 on their surfaces in both themes; the focus ring (`ring` `#6B746F` / `#7D8681`) ≥ 3:1.

## Typography
- **Roboto** for the interface and **Roboto Mono** for code, keys, codes, sizes and request ids. Both are bundled from `@fontsource-variable` into the build, so the service calls no font CDN.
- Sizes: 12 (meta, hints) / 14 (UI, body in panels) / 16 (lede) / 24 (Playground title) / 30–36 (Overview headline). Weights 400 and 500, 600 for titles. No letter-spacing changes.
- Numbers (`tabular-nums`): sizes, seconds, confidence, version.

## Layout
- Console shell: 240 px sidebar from `md` up (logo, Overview, Playground, a "Reference" group with API docs and Source code, status and version at the bottom); a 56 px header with a menu sheet on phones.
- Overview: one column, max 896 px. Playground: a 360 px form beside the result from `lg`, stacked on phones (form first).
- Spacing on the 4 px grid (4 / 8 / 12 / 16 / 24 / 32 / 40 / 48 / 56); nav rows 32 px with 2 px between.
- Radius: 6 controls, 8 cards and code blocks, 12 the result panel; the paper sheet 2. Shadows only on the paper sheet (a soft, neutral lift).

## Motion
- Colour transitions only on hover/focus (no `transition-all`, no hover scaling).
- One live animation: the highlighter sweeping the line being read, 1.4 s, `cubic-bezier(0.23, 1, 0.32, 1)`, only while a document is being read; still under `prefers-reduced-motion`.

## States (Playground)
- Empty: the paper sheet with placeholder lines and "The text of your document appears here, page by page".
- Reading: the highlighter sweep, "Reading <file> · Ns", the button says "Reading…", Cancel is offered.
- Done: Text / JSON / curl tabs; page, duration and request id in mono; one confidence bar per page (warning colour under 60 %); page switcher for multi-page files; Copy page / Copy all.
- Errors: inline under the form, a title that names the problem, the next step, then the code and request id in mono. Fields keep what was typed. File type and size are checked before uploading.
- The API key lives in component memory only: never in storage, never in the curl snippet (it uses `$SOMA_KEY`).

## Do / don't
- Do keep the highlighter to its three places; use `primary` (ink/off-white) for the one primary button per view.
- Do keep chrome monochrome; colour only for meaning (status, errors, low confidence).
- Don't add icons above headings, stat cards, badges or emoji. Don't load fonts or scripts from a CDN.
