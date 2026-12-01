# Phase 17b: trawling-like behaviour, type mismatch, implausible static data, priority

## Done
1. **Implausible declared static data** (`implausible_static`, once per ship): declared draught
   > 25 m (the deepest ships built, the TI-class tankers, draw 24.5 m), or > 15 m for a passenger
   vessel (the largest cruise ship draws 9.25 m). Worded "declared AIS data looks wrong".
2. **Behaviour compatible with trawling** (a flag on the track, shown in the ship panel): over
   the last hour (at least 30 min of history), >= 70% of the time at 2.5-5.5 kn (Bastardie et al.,
   PLOS ONE 2016), not in water shallower than 10 m, and never for a ship declared longer than
   150 m (the largest trawler afloat is ~145 m). On the map: an orange ring around those
   ships and "N trawling-like" in the status bar (added after the developer asked how to find them).
3. **Declared type mismatch** (`type_mismatch`): a ship declared as cargo or tanker with that
   behaviour for an hour, once per ship.
4. **Priority with its reasons** (`config/priority.toml`): a base by alert kind, +20 inside a
   restricted area, +10 inside a watch area, +10 for trawling-like behaviour. The reasons are
   stored with the alert; **Attention** in the alerts panel lists the last hour, highest first.
5. **Evaluation:** `scripts/fetch_gfw.py` (GFW monthly 0.1-degree cut, kept out of Git) and
   `python -m minicop.evaluate_fishing`.

## Evaluation (developer's Mac, whole coast, 24 h of real AIS; GFW 2024)
First measurement, before the 150 m length rule (see "What the agent got wrong"). Re-measured
with the rule below.
| | Trawling-like positions | All positions |
|---|---|---|
| Positions (ships) | 838 (39) | 17 593 (455) |
| Mean GFW trawling hours in the cell | **1 753** | 219 |
| In the top 25% GFW trawling cells | **69%** | 9% |

- **Lift 8.0x:** where our flag says "trawling-like", GFW recorded eight times more trawling than
  at an average position; 69% of those positions fall in the busiest quarter of cells.
- **Implausible static data:** 1 ship of 159 with a declared draught: the Tagus ferry declaring
  24.8 m found in the 17a evaluation.
- **Limits, stated:** GFW is 2024 and ours is now, so this compares *where*, not *who*; 0.1-degree
  cells are ~11 km; the 39 ships were not checked one by one (some could be slow non-fishing craft
  in fishing grounds); speed rules work for bottom trawling, not for other gears (NOAA, Cefas, ICES).
  Why a simple "in a fishing cell" test was not used: in the Algarve 109 of 133 cells have some
  trawling, so it would be "yes" for almost any ship.

### Re-measured with the 150 m rule (developer's Mac, 2026-11-30, last 168 h)
`--hours 168`. The last 24 h held only 184 positions: Docker had been off most of the day.
The length rule uses each ship's declared length from the `ships` table, so it applies to all of a
ship's positions in the window, including those recorded before length was stored. Ships with
no declared length keep the speed-only rule.

| | Trawling-like positions | All positions |
|---|---|---|
| Positions (ships) | 2 191 (82) | 52 911 (951) |
| Mean GFW trawling hours in the cell | **1 638** | 221 |
| In the top 25% GFW trawling cells | **66%** | 9% |

- **Lift 7.4x** (8.0x before). This is a 7-day window with about 3 times the positions of the first
  24 h measurement, and it includes the length rule. The signal holds: two thirds of trawling-like
  positions fall in the busiest quarter of GFW trawling cells, against 9% of all positions.
- The two measurements cover different windows, so the 8.0x to 7.4x drop cannot be attributed
  to the length rule alone.
- **Implausible static data:** still 1 ship of 222 with a declared draught (CARNIDE, 24.8 m
  declared on a passenger vessel).

## Decisions
- **A flag, not an alert, for trawling-like behaviour:** fishing is legal; only the mismatch with
  the declared type, or a place (a restricted area), makes it worth an alert or extra priority.
- **Priority is additive and readable:** every point comes from one line in `priority.toml`, and
  the operator sees the sum.
- **GFW data never committed** (CC BY-NC 4.0); the API is not used (its terms require registering
  on behalf of an organisation); citation printed with every evaluation.

## How to run
No new dependencies.
```bash
cd backend && python scripts/fetch_gfw.py --area portugal
cd .. && docker compose up --build -d
docker compose exec backend python -m minicop.evaluate_fishing --hours 24
```

## What the agent got wrong
| Problem | How it was caught | What changed |
|---|---|---|
| **Speed alone flagged a merchant ship.** A container ship (MSC MADISON II, MMSI 636..., ~300 m class) slow-steaming north at 5.5 kn in a straight line showed "compatible with trawling". The literature warned that speed rules are limited; the rule had no guard against large ships. | The developer's live test on the map, with the new orange ring. | Declared length (AIS Dimension A + B, now parsed, kept and recorded, migration 005): ships longer than 150 m are never trawling-like. Ships with no declared length keep the speed-only rule: a stated limitation. |
| The trawling flag was only visible by opening each ship's panel: no way to find the flagged ships. | The developer asked "how do I know which one to click?". | Orange ring on the map and a count in the status bar; verified in a browser. |
| Run instructions had a shell comment (`# ~130 MB`) after a command; the Mac's zsh doesn't treat `#` as a comment at the prompt, tried to expand `~130` and stopped. | The developer's terminal. | Commands given without inline comments. |
| `Date.now()` in the alerts panel's render made the component impure. | ESLint (React rules). | The existing `useNow` hook (also moves the "last hour" window without new alerts). |
| An expected value in the evaluation integration test was miscalculated (38% instead of 240/480 = 50%). | The test itself, against the real database. | Corrected, with the arithmetic in a comment. |
