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

### Second measurement (developer's Mac, 2026-11-30, last 168 h): rule only partly applied
`--hours 168`. The last 24 h held only 184 positions: Docker had been off most of the day.
**This is not a clean "with the 150 m rule" measurement.** Declared length is only stored since
phase 17b. The evaluation applies the rule using each ship's stored length, so ships seen only
before that have no length and were judged by speed alone. Most of the window predates the rule,
and how many ships that affects was not measured.

| | Trawling-like positions | All positions |
|---|---|---|
| Positions (ships) | 2 191 (82) | 52 911 (951) |
| Mean GFW trawling hours in the cell | **1 638** | 221 |
| In the top 25% GFW trawling cells | **66%** | 9% |

- **Lift 7.4x** over a 7-day window, about 3 times the positions of the first measurement. The
  signal holds: two thirds of trawling-like positions fall in the busiest quarter of GFW cells,
  against 9% of all positions. It says nothing yet about the length rule's effect.
- **Implausible static data:** still 1 ship of 222 with a declared draught (CARNIDE).
- `evaluate_fishing` now prints how many trawling-like ships have a recorded length.
  `--known-length` restricts it to those ships, where the rule really applies.

### Third measurement, with the 150 m rule (developer's Mac, last 24 h)
`--hours 24 --known-length`. All 371 ships in the window have a recorded length, so the rule
applies to every position counted. The 24 h of recording were continuous, with the Mac kept
awake.

| | Trawling-like positions | All positions |
|---|---|---|
| Positions (ships) | 1 056 (41) | 18 748 (371) |
| Mean GFW trawling hours in the cell | **1 046** | 180 |
| In the top 25% GFW trawling cells | **46%** | 7% |

- **Lift 5.8x**, with the rule fully applied: where the flag says "trawling-like", GFW recorded
  almost six times more trawling than at an average position.
- This is lower than the first measurement (8.0x, 24 h, no rule). The two days differ: which
  ships were at sea, and where.

### Effect of the 150 m rule, same window (`--known-length`, with and without `--no-length-rule`)
| | Without the rule | **With the rule** |
|---|---|---|
| Trawling-like positions (ships) | 1 137 (45) | 1 058 (41) |
| Mean GFW trawling hours in the cell | 976 | **1 048** |
| Lift | 5.41x | **5.81x** |
| In the top 25% GFW trawling cells | 43% | **46%** |

- The rule removes 4 ships (79 positions), and the remaining positions sit in busier trawling
  cells: lift goes from 5.4x to 5.8x. So the rule helps, as intended.
- The drop from the first measurement (8.0x) to this one is therefore the day, not the rule:
  on the same data the rule raises the lift.
- The two runs were made one after the other: 18 778 positions in both.

### Same comparison over 72 h (developer's Mac, 2026-12-03)
Positions per day (`positions` table): 20 931 (1 Dec), 16 786 (2 Dec), 16 082 (3 Dec, partial):
continuous recording. 30 Nov has only 834, so the window is mostly full days.

| 72 h, 49 418 positions, 595 ships (all with a length) | Without the rule | **With the rule** |
|---|---|---|
| Trawling-like positions (ships) | 2 334 (85) | 2 236 (80) |
| Mean GFW trawling hours in the cell | 1 168 | **1 219** |
| Lift | 7.23x | **7.55x** |
| In the top 25% GFW trawling cells | 45% | **47%** |

- Same direction as the 24 h comparison: the rule removes 5 ships and raises the lift.
- **7.5x over 3 days** is the figure to quote; single days varied (5.8x and 8.0x).
- Implausible static data: still only CARNIDE (1 of 440 with a draught).
- **Implausible static data:** 1 ship of 307 with a declared draught (CARNIDE).

## What the agent got wrong (re-measurement)
- The 168 h result was first written up, and opened as a PR, as "with the 150 m rule". Most of
  the window predates the rule, and ships with no stored length fall back to speed alone. Caught by
  the developer ("at 168 h the rule did not exist yet"). The text was corrected, and the script
  now reports the length coverage and has `--known-length`.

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
