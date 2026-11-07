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
The ruling allows skipping seed tests instead. These 11 tests are
deselected by the workflow. Every other test runs.

Expected remote summary: `1478 passed, 11 deselected`, 0 failed.
Collected total stays 1489. A missing summary line means FAIL.

## Skipped tests (11)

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

## Exhaustiveness proof (static, 2026-10-31)

`grep -rln "generate_earth_grid|earth_seed|seed_dir(" tests/` returns
exactly these 6 files: `test_disaster_budget.py`,
`test_earth_grid.py`, `test_earth_seed.py`, `test_land_ice.py`,
`test_named_chain_budget.py`, `test_ocean.py`. `test_earth_grid.py`
names the seed reader only inside a source-text determinism check
and never calls it, so 0 of its 13 tests are skipped. No
`conftest.py` exists. No other test file references the artifact.

## Seed bytes in this trial: zero

No fixture file is shipped. The workflow's seed guard fails the run
if any `earth-seed-v1` path or `provenance.json` file exists on the
runner. The skip list above is the whole seed handling for the trial.
