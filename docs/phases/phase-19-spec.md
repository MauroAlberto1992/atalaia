# Phase 19 spec: favicon

## Goal
The browser tab shows a Mini-COP icon. Today there is none, and `/favicon.ico` falls
through nginx's SPA fallback: it returns `index.html` with a 200.

## Design
An original radar scope, drawn by hand as SVG:
- a dark round screen with a faint green grid (range rings and a cross);
- a sweep wedge;
- two or three blips, one in the ship colour of the map (#38bdf8).

Generic radar imagery only; not a copy of any existing radar design. Readable at 16×16
(few, thick shapes).

## Scope
1. `frontend/public/favicon.svg`, plus a `favicon.ico` (16 and 32 px) generated from it
   once and committed, for browsers without SVG favicons. No new dependency: generated
   here with the already-installed Playwright/Chromium, and the script is kept in
   `scripts/` for reproducibility.
2. `<link rel="icon">` tags in `frontend/index.html`.
3. nginx: exact locations for `/favicon.svg` and `/favicon.ico` with `try_files $uri =404`,
   so a missing icon is a 404, never index.html.
4. Smoke test: both icons answer 200 with an image content type. The 404 path is checked
   once by hand against an image built without the icon (stated in phase-19.md).

## Out of scope
- App manifest, Apple touch icons, an animated icon.

## Acceptance
- The tab shows the radar in a real browser, in the Docker image.
- `/favicon.ico` and `/favicon.svg` are 200 with image types; when missing, a 404.
- Guardrails pass.
