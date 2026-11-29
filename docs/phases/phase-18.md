# Phase 18: Portuguese and English (i18n)

## What was done
- **Backend** (`minicop/i18n.py`): alerts, priority reasons and user-facing API errors
  are a template key plus flat parameters (`Msg`). They are rendered per request:
  `/alerts` and errors follow `Accept-Language`, and `/live` follows `?lang=`. The hub
  publishes one English copy, and each client re-renders it in its own language.
- **Frontend** (`src/i18n.ts`): `en` and `pt` dictionaries, with `t()`/`useT()` and an
  `api()` wrapper that sends `Accept-Language` on every `/api` call. The status bar has an
  "EN | PT" switch, kept in localStorage; on a first visit the language follows the browser.
  Changing the language reconnects `/live`, so the snapshot arrives in the new language.
  Ship type and navigational status labels are translated (they come from our tables).
- External data passes through untouched: ship, port and area names, AIS codes.

## Decisions
- `pt` is typed `Record<Key, string>`: a missing key fails `tsc -b`, so it fails the build.
  Checked by deleting a key (TS2741). A test also catches extra keys and checks that both
  languages use the same parameters.
- Numbers keep the same format in both languages (4.2 m, kn, nm), so the two texts always
  say the same numbers.
- Dark-contact popups are built when clicked, in the current language, not when the data
  arrives.
- The depth credit is rebuilt when the language changes.

## How to run
No dependency changes. `docker compose up --build`, then use EN | PT in the status bar.

## Verification
- Backend: 265 tests pass. Frontend: 55 tests pass; tsc and eslint are clean.
- Browser, against the real backend with the simulated sensor:
  - every label switches;
  - alerts arrive re-rendered in PT;
  - `/live?lang=pt` is used;
  - the choice survives a reload;
  - a browser set to `pt-PT` starts in PT.
- Ship panel checked in both languages.
- Not verified here: the Docker image (no Docker daemon in this environment).

## What the agent got wrong
- A nested message (coverage "and N more") did not survive the JSON round trip to `/live`.
  Caught by a round-trip test. Changed to flat parameters plus a separate key.
- `ruff --fix` removed an import that was still needed mid-edit. Caught by the next test
  run; the import was re-added.
- The "Recent ships" error stayed in English after switching to PT: it had been fetched
  before the switch. Caught in the browser check. An open list now refetches when the
  language changes.
- The first version of that fix called setState inside an effect. eslint caught it, and it
  became a subscription to the language store.
- The e2e browser check in CI intercepted `/live` with `/\/live$/`, which stopped matching
  once `?lang=` was added. No fake ships reached the map and the docker job failed. Caught
  by CI, and reproduced locally against the production build: 0 ship pixels before the
  fix, 181 after. A URL change needs a search for every place that matches that URL,
  tests included.
