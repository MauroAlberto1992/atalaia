# Phase 18 spec: Portuguese and English (i18n)

## Goal
The operator chooses the interface language: English (default) or Portuguese.
Everything we write is translated; data from outside sources is shown as it comes.

## Rules (from the developer)
- **Never translated:** data from external sources: ship names, AIS fields and codes,
  port names (OpenStreetMap), names of areas the operator typed, EMODnet/GFW credits.
- **Translated:** our own texts: frontend labels, buttons, hints, popups, empty states;
  and the backend's own messages (alerts, priority reasons, API errors shown to the user).
- **The backend renders its own messages in the language each request asks for.**

## Scope
1. **Frontend strings:** a small dictionary per language (`en`, `pt`) in typed TS files,
   a `t(key, params)` function, no new dependency. Missing keys fail the type check
   (the `pt` dictionary must have every `en` key). Ship-type labels (Cargo, Fishing...)
   and navigational status labels are ours (from a table), so they are translated too.
2. **Language switch:** "EN | PT" in the status bar; the choice is kept in localStorage;
   first visit follows the browser language (`pt*` -> Portuguese, else English).
3. **Backend messages:** alerts are stored as a template key plus their parameters
   (numbers, names) instead of a finished English sentence; the text is rendered when sent,
   in the requested language. Same for the priority reasons and for user-facing API errors
   (e.g. area validation, login). Rendering lives in one module with both languages.
4. **Language on every request:** the frontend sends `Accept-Language` on HTTP requests and
   `?lang=` on `/live` (WebSockets can't set headers); the backend picks `pt` or `en`
   (default `en`). Changing the language re-renders what is on screen (the snapshot and
   later messages arrive in the new language after a reconnect).
5. **Tests:** every alert kind renders in both languages with the same numbers; no key
   missing in `pt` (type check + a test); the language rules (header, `?lang`, default);
   external names pass through untouched. Verified in a browser in both languages.

## Out of scope
- The hover explanations for technical labels (separate note; they will use this dictionary).
- More languages; translating documentation, code or logs (they stay English).
- Translating recorded history or anything already stored except through the template keys.

## Acceptance
- Switching EN/PT changes every label, button and hint, and the alert texts and reasons,
  without changing any ship, port or area name.
- A missing Portuguese translation is a build error.
- The API answers in the requested language; without one, in English.
- Guardrails pass; verified in a real browser and in the Docker image.
