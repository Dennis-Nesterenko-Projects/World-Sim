# Quick-start mode (separate from the organic main run)

## What quick-start is
An optional generation path, in addition to (not instead of) slow organic emergence.  It runs the SAME generic trait-drift rule in compressed form (50 steps, see trades.CultureEngine.quick_start_compressed) and creates courts/trade schools only where the documented thresholds are already close (see courts.CourtsWorld.quick_start and trades.TradesWorld.quick_start).  After quick-start, organic evolution takes over unchanged: quick-started cultures can grow, split, merge, or dissolve; quick-started courts/schools can gain/lose legitimacy, backlog, or close; class tiers still move with role changes.

## Demonstration in this script (separate world, 10 days, then quick_start())
- Cultures by town after quick-start: {'Harrowfield': 1, 'Ironbridge': 1, 'Lakeside': 1}
- Courts created by quick-start: 1
- Trade schools created by quick-start: 6
- Quick-started entities recorded: 10
- Every quick-started entity is marked quick_started=True in its entity record and in quick_started_entities (see CourtsWorld.quick_start).

## Proof in tests (not in this vault run)
- tests/test_trades.py::test_quick_start_produces_nonempty_world_and_differs_by_seed: quick-start after 10 days produces at least one culture per town (Ironbridge, Lakeside, Harrowfield) and at least one trade school (at most 2 per town), and a different seed produces a different set of cultures/schools (names or centroids differ).
- tests/test_courts.py::test_quick_start_court_and_organic_mode_still_works: quick_start() is optional; a fresh world with no quick_start() call has no courts or schools until they emerge.
- Main 75-day run in this vault used ORGANIC mode (no quick_start() call), so its cultures/courts/schools are emergence proofs, not quick-start proofs.

## Which primitives each seeded thing came from
- Cultures: a general community unit per town seeded from town population (2% of population, sector 'General', seed-dependent traits), plus existing sector workforce, via the generic trait-drift rule in compressed form; the normal clustering rule then recognises whatever clusters form (at least one per town in the demonstration).
- Trade schools: town operations for that trade, unmet skilled demand >= 10, or town geological resources (iron_ore/timber/fibre primitives) for that trade, capped at 2 schools per town for the highest-resource trades, as documented in trades.TradesWorld.quick_start.
- Courts: town dispute count >= 3, or population >= 9,000 and operations >= 5, as documented in courts.CourtsWorld.quick_start.
