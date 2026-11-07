# CI trial seed-test skip list

Authority: SE panel ruling 2026-10-31, Q4/Q6.
Remote runners never see the real seed artifact
(`~/workspace/earth-seed-v1`, 6.1 GB, never leaves the VM).
A synthetic fixture was REJECTED for this trial, for a verified
reason: `tests/test_land_ice.py::test_initial_mask_counts_real_grid`
asserts exact real-geography counts (Greenland 620 cells, Antarctica
6088, mountain 512, total 65.767 m SLE) that only the real
mask/elevation arrays produce, and the fixture could not be verified
without running the suite, which the trial setup is forbidden to do.
The ruling allows skipping seed tests instead. These 29 tests are
deselected by the workflow. Every other test runs.

Expected remote summary: `1460 passed, 29 deselected`, 0 failed.
Collected total stays 1489. A missing summary line means FAIL.

## Skipped tests (29)

File-by-file enumeration. Each test reads the seed artifact through
`world_sim.earth_seed` (sole reader) or a file inside the artifact dir.

### tests/test_earth_seed.py (3)

1. `test_seed_artifact_provenance_and_derived_complete` — reads
   `provenance.json`, `validation.json`, `derived/grid_1deg.json`;
   asserts derived array lengths and the land-fraction band.
2. `test_leg_a_dynamic_seed_rename_byte_identical` — generates two
   grids from the artifact, copies and renames the artifact copy,
   steps 30 days, compares hashes.
3. `test_leg_b_no_climate_labels` — generates a grid from the
   artifact, asserts no baseline attribute and mechanics-only fields.

Not skipped in this file (6 tests, run remotely, need no artifact):
`test_leg_a_static_sole_reader`, `test_leg_a_import_graph`,
`test_step4_ocean_noise_field_removed`,
`test_leg_b_no_hand_placed_towns`, `test_leg_b_no_frozen_fields`,
`test_leg_b_no_scripted_real_events`. They read repo source files
or pure functions only.

### tests/test_ocean.py (1)

4. `test_a9_power_bands` — generates a grid from the artifact and
   reads `derived/power_1deg.json` (`PRECTOTCORR`, `T2M` annual
   means); asserts the T2M-vs-|latitude| correlation. All 27 other
   tests in this file run remotely.

### tests/test_land_ice.py (3)

5. `test_initial_mask_counts_real_grid` — generates a grid from the
   artifact; asserts exact ice-cell counts and 65.767 m SLE.
6. `test_named_chain_budget_total_with_land_ice` — builds the named
   chain from a grid generated from the artifact (via `_build_chain`).
7. `test_named_chain_budget_field_layer_with_land_ice` — same chain
   builder as 6. All 12 other tests in this file run remotely.

### tests/test_disaster_budget.py (2)

8. `test_disaster_chain_budget_total` — builds EconomyWorld plus a
   grid generated from the artifact (via `_build`).
9. `test_disaster_chain_budget_field_layer` — same builder as 8.
   Both tests in this file are skipped; no other tests exist in it.

### tests/test_named_chain_budget.py (2)

10. `test_named_chain_budget_total` — builds EconomyWorld plus a grid
    generated from the artifact (via `_build`).
11. `test_named_chain_budget_field_layer` — same builder as 10.
    Both tests in this file are skipped; no other tests exist in it.

## Trial-2 correction (2026-11-07): 18 more (12-29)

Trial-2 run 42357604170 FAILED: 1460 passed, 18 failed in 971.28s.
All 18 failures are the same seed-artifact error, verified live in
suite.log: `ValueError: seed artifact missing provenance.json` at
`/home/runner/workspace/earth-seed-v1`. The runner holds no real seed
artifact by design. The 2026-10-31 static proof missed these 18
because it grepped test files only: none of the 18 names the artifact
in its own text. The dependency is one call deep, in production code:
each one builds or steps the Earth chain through
`world_sim.earth_chain.build_earth_chain`, which calls
`earth_seed.generate_earth_grid` (earth_chain.py:94), and
`earth_seed.py:83` raises ValueError when `provenance.json` is
absent. The D20 harness tests reach the same call through the D20
runner. These 18 are now deselected too.

### tests/test_d20_harness.py (7)

12. `test_build_chain_seeds_fixture_cohorts_and_land_ice`
13. `test_check_cohorts_reads_fixture_store_not_cohorts`
14. `test_sea_level_invariant_assert_fires_on_tampered_value`
15. `test_step_days_propagates_value_error_uncaught`
16. `test_run_marks_partial_vault_fail_on_step_error`
17. `test_run_marks_partial_vault_void_on_invariant_breach`
18. `test_d20_smoke_three_days_live`

All seven exercise the D20 harness, which builds the Earth chain
from the artifact before stepping days.

### tests/test_earth_chain_builder.py (5)

19. `test_build_order_manifest_attach_seed_assert`
20. `test_single_seed_guard_second_attempt_raises_loudly`
21. `test_assert_reads_fixture_store_only`
22. `test_land_ice_attached_before_day_1_f2_file`
23. `test_stepping_smoke_three_days_cohorts_conserve`

All five call `build_earth_chain` directly.

### tests/test_f1_land_ice_attach.py (2)

24. `test_land_ice_attached_before_day_1`
25. `test_stepping_three_days_invariant_within_1e_12`

Both call `build_earth_chain` and step the chain three days.

### tests/test_fixture_conservation.py (4)

26. `test_three_days_rows_within_tolerance`
27. `test_csv_writer_round_trips_exact_diff`
28. `test_tampered_total_fails_verdict_with_exact_diff`
29. `test_empty_store_yields_no_rows_and_false_verdict`

All four exercise the fixture-conservation writer over the Earth
chain. Each of the 18 failed in trial-2 with the same ValueError
above; that failure set is the evidence for this section, not the
static grep.

## Exhaustiveness proof (static, 2026-10-31, corrected 2026-11-07)

`grep -rln "generate_earth_grid|earth_seed|seed_dir(" tests/` returns
exactly these 6 files: `test_disaster_budget.py`,
`test_earth_grid.py`, `test_earth_seed.py`, `test_land_ice.py`,
`test_named_chain_budget.py`, `test_ocean.py`. `test_earth_grid.py`
names the seed reader only inside a source-text determinism check
and never calls it, so 0 of its 13 tests are skipped. No
`conftest.py` exists. No other test file references the artifact
by name. That proof was incomplete: it missed tests whose artifact
dependency is indirect, through `build_earth_chain` in production
code. Trial-2 proved the gap empirically (18 failures, all the same
ValueError). The skip list is now grounded in the trial-2 failure
set as well as the static grep.

## Seed bytes in this trial: zero

No fixture file is shipped. The workflow's seed guard fails the run
if any `earth-seed-v1` path or `provenance.json` file exists on the
runner. The skip list above is the whole seed handling for the trial.
