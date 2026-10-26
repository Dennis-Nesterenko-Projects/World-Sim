# Demographics ghost-gap fix — Run Summary

Base: f927268 (Merge market/contracts/distributor, D8 step 8).
Worktree: valiant-hopper-wt-demfix, branch demographics-ghost-fix.
Fix: vespera/demographics.py only (+ tests/test_demographics_ghost.py).

## Bug (proved, see vespera-demographics-gap-investigation.md)

`DemographicsWorld.step()` reconciled settlement cohorts only for
settlements with status "operating". When New Town 4 merged into
New Town 1 on day 246, `_merge_settlement` moved its population to
the host and set it to 0.0 / "closed", but the demographics layer
never applied the shrinking delta. The cohorts stayed in
`settlement_cohorts` forever, still running `step_day()`, leaving a
residual exactly constant for the rest of the run: 358.5748 in the
10-year run, 365.2137 in a fresh replication.

## Fix (no fudge, no re-baselining, no absorbing the gap)

In `DemographicsWorld.step()`, a settlement that leaves "operating"
now goes through `_retire_settlement_cohorts` in the same step:

1. Final shrinking delta = backbone population (0.0 after
   close/merge) minus the previous day's backbone population,
   applied once via `apply_migration_delta`. The receivers' gains
   are accounted by their own deltas in the same step (host on
   merge, origins on closure), so the books stay exact.
2. The entry is deleted from `settlement_cohorts`, so `step_day()`
   stops running for it.
3. The removal is recorded in `settlement_retirements` (plain
   dicts, pickled with the world): day, settlement, closure
   reason, merged_into, closed_day, cohort total before, backbone
   population before, final delta, delta actually applied, cohort
   total at removal, cumulative births/deaths. A retired name is
   absent from live cohorts, so a later step — including after
   checkpoint/resume — finds nothing to retire: exactly once.
4. `validate()` gains a retired-not-live check (a live entry for a
   retired name is a gap). No existing check was weakened.

All other readers of `settlement_cohorts` (demographics package,
education, fertility, integration, missing gaps, safety net,
security forces) use defensive `.get()`/iteration, so a deleted
entry simply stops contributing — correct, since its people now
live in host/origin cohorts.

## Replication evidence (BailPrisonWorld, seed 20261024, day-22 coal)

| day | fixed gap | unfixed gap |
|-----|-----------|-------------|
| 245 | 0.0000 | 0.0000 |
| 246 (merge day) | 0.0000 | 365.2137 |
| 247 | 0.0000 | 365.2137 |
| 300 | 0.0000 | 365.2137 |
| 360 | 0.0000 | 365.2137 |

Retirement record, day 246: New Town 4, reason merged, into
Northfield County New Town 1, cohort total before 365.2920,
backbone population before 365.2137, final delta -365.2137,
applied -365.2137, cohort total at removal 0.0783 (= cumulative
births 0.2977 minus deaths 0.2194 — the residual identity, not
people; the entry is then deleted, so it contributes nothing
further). Per-place residuals at day 360: all live places 0.0000;
New Town 4 absent from live accounting.

## Gates

1. 360-day replication: gap 0.0000 across the merge day and every
   day after (checked days 245, 246, 247, 250, 300, 360, plus a
   move-detector on every day — no move except the merge day in
   the unfixed run).
2. Validate on a run containing a merge: at day 247, ZERO
   demographics gaps (all town/settlement/country cohort checks
   pass, retired-absent check passes). At day 360, likewise zero
   demographics gaps. STATED HONESTLY: full `validate()` returns
   False at day 247 and day 360, but only on pre-existing
   base-layer gaps that are IDENTICAL in the unfixed baseline
   run (day 247: labour-pool and workforce-reconciliation; day
   360: those plus credit balance sheet and two family-book
   gaps). The fix removes exactly the 2 demographics gaps and
   adds none. The 75-day market run validates clean (passed,
   gaps []), as at the market merge.
3. Standard 75-day market run: ops 148, capital $35,173.53,
   demographics 27,018.79, settlements 1/964.0, bail 44/14,
   prison 4 = 4 — EXACTLY the market-merge baseline, zero diff,
   as expected (no merge occurs in 75 days; retirements 0).
4. Determinism PYTHONHASHSEED 0 vs 42 (BailPrisonWorld to day
   250): identical — pop 27060.9346, births 224.4587, deaths
   163.5241, gap 0.0, identical retirement record.
   Checkpoint/resume: BailPrisonWorld to day 240, pickled,
   resumed to day 360 — identical totals to the uninterrupted
   run (pop/births/deaths to 1e-6), exactly one retirement, zero
   demographics gaps. See tests/test_demographics_ghost.py.
5. Full worktree suite: see main-agent re-gate (4 new tests).

## Out of scope, still open (not touched)

- The separate Δ33.44 deaths definitional gap (integration
  all-cause deaths 2,683.27 vs demographics deaths 2,716.71):
  different gap, untouched, still open.
- The Δ6.64 replication-vs-long-run difference (365.2137 fresh
  vs 358.5748 long run): this fix's fresh replication again
  yields 365.2137, matching the investigation's replication.
  The remaining difference is most plausibly the long run's
  segment-resume history (checkpoints across VM restarts while
  code on main moved); the vault keeps only the latest two
  checkpoints, so it cannot be traced from run artefacts. The
  mechanism is untouched by this difference, and the long-run
  checkpoint already identifies the ghost exactly. Left as an
  open minor item.
- The 5 pre-existing base-layer validate gaps at day 360 (see
  gate 2): not this fix, not investigated here.
- Old checkpoints containing ghost cohorts are artefacts of the
  bug, not data to preserve: a fixed build re-run from day 0 is
  the clean comparison, not a patched checkpoint (per the
  investigation §8).

## Limitations

- A settlement that closes with cumulative deaths exceeding
  births hits the `apply_migration_delta` clamp (counts zeroed
  rather than scaled); the record shows `delta_applied` differing
  from `final_delta` in that case, and deletion still keeps the
  identity exact. No such case fires in the replication.
- Closure (non-merge) retirement uses the same path but no
  closure fired in the replication window; the unit test covers
  the mechanism with a synthetic closed settlement.
- DemographicsWorld alone does not reproduce the merge (it lacks
  the TownsCapitalWorld growth-ready flag), so the merge tests
  run the full BailPrisonWorld chain; that is also why the test
  file takes ~3 minutes.
