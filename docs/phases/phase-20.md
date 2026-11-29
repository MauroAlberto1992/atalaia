# Phase 20: explain the jargon in the UI

## What was done
- `Term` component (`frontend/src/Term.tsx`): a label followed by a `*` marker. The marker
  is a button, so it is reachable with Tab.
  - The explanation opens on hover (only on devices with a real pointer), on keyboard
    focus, and on tap or click.
  - Esc, or leaving the marker, closes it.
  - The explanation is always in the DOM and linked with `aria-describedby`.
- Glossary entries (`gloss.*`) are in the phase 18 dictionaries, so a missing Portuguese
  entry fails the build. The thresholds mentioned are the ones the code uses: stale after
  10 min and removed after 60; trawling-like = 70% of the last hour at 2.5–5.5 kn, depth
  ≥ 10 m, length ≤ 150 m; sensor confirmation within 2 min.
- Marked terms:
  - ship panel: MMSI, AIS class, Draught, Depth here, Speed (SOG), Course (COG), Heading,
    Behaviour, Source;
  - status bar: stale, trawling-like, dark, SIMULATED sensor, Detections, Depth;
  - alerts panel: Attention (how priority is computed).

## Decisions
- No new dependency. The component test uses React's own `renderToString`, and the
  interaction (hover, Tab, tap, Esc) was verified in a real browser on the production
  build.
- On a phone, the explanation is a strip fixed at the bottom of the screen, 16 px from
  each edge. Anchored to its marker, it ran off the right of the screen.
- The tooltip has `pointer-events: none`, so it never covers what is under it.

## Deviations from the spec (stated, with the reason)
- **Phone layout fixes outside the glossary.** The spec's acceptance requires
  explanations that stay on screen at phone width, which first needed the layout to fit:
  - The status bar had no width limit and no wrapping. With the EN | PT switch (phase 18)
    and the markers, it ran off the right of a phone screen and over the left stack. It
    now wraps whole items onto more lines, and its real height (`--status-h`, measured with
    a ResizeObserver) places the panels below it.
  - On a phone, the alerts panel and the left stack both started at the same height and
    covered each other (this was already so on main). Alerts now sit at the bottom; an open
    ship panel covers them until closed.
- `gloss.ais` was written and then removed: the spec does not list AIS as a separate term,
  and it was attached to no label.

## How to run
No dependency changes. `docker compose up --build`, then:
- hover a `*`, or Tab to it;
- on a phone (or a narrow window), tap it;
- switch EN | PT.

## Verification
- Frontend: 57 tests, tsc and eslint clean.
- Browser, production build, mocked feed:
  - desktop EN: hover, Tab focus and click, explanations inside the screen;
  - desktop PT: click;
  - iPhone 13 viewport, PT: taps on status bar and alerts markers show the bottom strip
    (16-374 px of 390); a tap elsewhere closes it.
- No page errors.

## What the agent got wrong
- The type `Key extends \`gloss.${infer T}\`` gave `never`: a conditional type only
  distributes over a union through a type parameter. Caught by tsc; fixed with a helper
  type `Gloss<K>`.
- The component test failed because `renderToString` escapes the apostrophe in "ship's".
  The test now compares with the escaped text.
- On the phone check, the first two attempts failed:
  - The status bar ran off the screen and over other panels. Not noticed in phase 18,
    which was checked only at desktop width.
  - The explanations were anchored to their markers and overflowed the screen. Fixed with
    the bottom strip.
- On touch screens a tap also triggers `:hover`, so the explanation opened under the
  finger and swallowed the tap (the Attention marker could not be toggled). Caught by the
  Playwright tap test ("term-tip intercepts pointer events"). Hover now applies only under
  `@media (hover: hover)`, and the tip has `pointer-events: none`.
