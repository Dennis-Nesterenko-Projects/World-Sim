# Validation — Grievance-truth audit (D8 step 4)

- 75-day run validation: passed True, gaps [].
- New check (migration validate, design O10): grievance three-reader
  equality at 4 decimals — integration pass-through and traits stored
  grievance equal migration prev vintage; security hook equals migration
  current. Present in the check list, passing at every snapshot.
- Prison register 5 = security 5 (gap 0).
- Determinism: PYTHONHASHSEED=0 vs =42 75-day runs byte-identical on
  totals, validate result, and all grievance snapshots (pilot
  /tmp/grv_det.py, mode det).
- Checkpoint/resume: day-30 checkpoint via vespera/checkpoint.py, new
  process, resume to 75 — byte-identical to uninterrupted 75 on totals,
  validate, and grievance snapshots (pilot /tmp/grv_det.py, modes
  ckpt30/resume). Pre-audit checkpoint compatibility simulated by
  deleting settlement_grievance_prev_by_town (a pre-audit pickle has
  no prev dict): validate passes with no gap before the first
  post-resume step (check skipped, not gapped), and the equality
  check is active and passing after one step.
- Checkpoint/resume: grievance state is NOT separately checkpointed —
  grievance values are recomputed each step from live layers (gov/cw
  formulas, migration measured series, hook dicts), and the fallback
  flags are diagnostics, not rule state. A world unpickled from a
  pre-audit checkpoint gets the new reader code with flag attributes
  at defaults via __init__/getattr (integration uses getattr for the
  per-town fallback dict; all other layers initialise flags in
  __init__). No retroactive grievance is asserted for pre-audit days.
- Money identities: no cash flow changed (see Attribution.md); no
  re-proof required beyond the identical ops/capital/bail figures.
- Limitations: settlement grievance formula still lacks food/displaced/
  applicant components (O6, open); backbone grievance stays saturated
  (G0, O7 open); fallback flags are sticky "fired at least once" and
  do not record the day of firing; fertility re-validation after
  trust + audit is owed at D8 step 5 (fertility is a parallel branch
  and was not run here — its trust/cohesion inputs move via traits
  for the settlement town only, and that movement is contained in
  the trait means reported in Attribution.md).
