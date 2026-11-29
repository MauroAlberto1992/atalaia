# Phase 20 spec: explain the jargon in the UI

## Goal
An operator, or a recruiter who is not from the maritime world, can find out what a
technical label means without leaving the map. Each such label gets a small marker and
a short explanation, in both languages.

## Scope
1. **A `Term` component:** it shows the label, followed by a small superscript `*`.
   - Hover shows a short explanation.
   - Keyboard focus shows it too: the marker can be reached with Tab.
   - On touch screens, a tap toggles it, and a tap elsewhere or Esc closes it.
   - The explanation is linked with `aria-describedby`, so screen readers read it.
   - Plain CSS, no new dependency.
2. **Glossary:** one entry per term, in the phase 18 dictionaries (`gloss.<term>`), so a
   missing Portuguese entry fails the build. Each entry is one or two sentences and
   neutral. A threshold is mentioned only where the code uses one (e.g. stale = no report
   for 10 min).
3. **Terms and where they appear:**
   - Ship panel labels: MMSI, AIS class (Class A/B), Draught, Depth here (EMODnet), SOG
     (Speed), COG (Course), Heading, Behaviour (trawling-like), Source (sensor fusion).
   - Status bar: stale, trawling-like, dark, SIMULATED sensor, Detections, Depth.
   - Alerts panel: Attention (how the priority is computed, in one line).
   - Ship and area names, and alert texts, are not marked.
4. **Tests:**
   - every glossary key exists in both languages (already enforced by type);
   - a component test: the explanation is in the DOM, linked by `aria-describedby`, and
     opens on focus and on click;
   - a browser check: hover, Tab focus and a phone-sized viewport, in EN and PT.

## Out of scope
- A separate glossary page or help screen.
- Explanations inside alert messages.
- Changing any label's wording.

## Acceptance
- Every listed term shows `*` and its explanation on hover, focus and tap, in both
  languages.
- A missing Portuguese explanation is a build error.
- At phone width, the explanations stay inside the screen.
- Guardrails pass; verified in a real browser and in the Docker image (CI smoke test).
