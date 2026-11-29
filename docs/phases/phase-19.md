# Phase 19: favicon

## What was done
- `frontend/public/favicon.svg`: an original radar scope, drawn by hand. It has a dark
  screen with a green grid, a sweep wedge, and blips (one in the map's ship colour).
  The design is generic radar imagery and copies no existing radar design.
- `frontend/public/favicon.ico` (16 and 32 px) is generated from the SVG by
  `scripts/make_favicon.cjs`. The script uses the Playwright/Chromium already used for
  browser checks, so there is no new dependency. Re-run it after changing the SVG.
- `index.html` links both icons.
- nginx serves `/favicon.(ico|svg)` with `try_files $uri =404`. A missing icon is a 404,
  not index.html.
- The smoke test checks that both icons are served with image content types.

## How to run
No dependency changes. `docker compose up --build`, then look at the browser tab.
To check the 404 path by hand:

    docker compose exec frontend rm /usr/share/nginx/html/favicon.ico
    curl -sI http://localhost:8080/favicon.ico

The first line of the answer must be `HTTP/1.1 404 Not Found`. Then run
`docker compose up --build` again to restore the file.

## Verification
- Rendered at 16, 32 and 64 px, plus the .ico, and checked by eye: readable at 16 px.
- Production build (`vite preview`): both `<link rel="icon">` tags are present and
  `/favicon.ico` is 200 `image/x-icon`.
- Not verified here: the nginx rule and the 404 path. There is no Docker or nginx in
  this environment. CI's docker job runs the smoke test, and the 404 check above is
  for the developer.

## What the agent got wrong
(nothing in this phase)
