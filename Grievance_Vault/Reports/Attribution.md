# Attribution — grievance audit vs trust baseline (75 days, seed 20261024)

Gate: attributed diff, not exact-match (Class R). Exact-match is FORBIDDEN
here except for the figures the audit must not move, which are listed first.

## Unmoved (must not move, and did not)

- Operations 145, capital $45,336.72, demographics 27,018.8, settlements 1/964.0.
- Bail set 40 / posted 15, prison register 5 = security 5.
- Backbone-town grievance, every town, every snapshot: gov and cw identical to
  the trust baseline (Ironbridge 0.8245/0.8695, Lakeside 0.955/1.0,
  Harrowfield 0.955/1.0).
- Trust: all seven governments identical at day 75 (see Run_Summary.md).
- Convictions: 12 standalone + 2 settlement, identical.
- Validation passed, gaps 0 — including the new equality check.

## Moved, each attributed

1. Settlement grievance, operative vintage: 0.5101 (integration proxy) →
   0.0088 at day 75 (migration measured, lagged). Mechanism: deletion of the
   0.50 baseline + pass-through. Day-30 formation spike 0.3298, day-45 0.0413,
   day-60 0.0052 — the measured series, not a proxy series.
2. trait_grievance_mean 0.81115 → 0.685825. Arithmetic: (0.81115 − 0.685825) ×
   4 towns = 0.5013 = exactly the settlement drop (0.5101 − 0.0088). The mean
   moves only because the settlement town's stored grievance moved; backbone
   towns' stored grievances are unchanged (see snapshot backbone values).
3. trait_fear_mean 0.48825 → 0.48715; trait_radicalisation_pressure_mean
   0.37855 → 0.37330; trait_corruption_index_mean 0.124725 → 0.119125;
   trait_media_multiplier_mean 1.3496 → 1.348725; trait_rescue_bonus_mean
   0.069925 → 0.06975; trait_risk_index_mean 1.139875 → 1.1395;
   trait_threshold_shift_mean −0.0696 → −0.069425, max −0.0365 → −0.0358.
   Mechanism: all are traits-formula outputs fed by the settlement town's
   grievance (rad_gain loses the 0.02 × (grievance − 0.50) term entirely once
   grievance falls below 0.50; fear/corruption/risk/multiplier follow).
4. trait_stimulus_incidents 337 → 333. Mechanism: emergency incident
   generation for the settlement town reads the measured grievance (and,
   pre-formation, the labelled 0.0 fallback) instead of the 0.5 fallback, so
   the settlement's emergency risk term is lower and four fewer incident
   stimuli accumulate over 75 days. Contained: no incident, case, or
   backbone total outside the traits stimulus counters moved.

## Money identities

None expected, none found: grievance touches no money path directly.
Corruption detection's grievance term (0.04 × grievance, already 0.0 fallback)
is unchanged for backbone towns; for the settlement town the migration
layer's own corruption detection already read the measured value before
this audit, so its term is unchanged too. No cash identity was re-proved
because no cash flow changed — the identical ops/capital/bail figures are
the evidence.

## What was NOT changed (design §2.4)

- Backbone grievance formula (G0) — reported, not re-tuned (see
  Grievance_Decomposition.md).
- Media news threshold (0.50), traits radicalisation threshold (0.50),
  security crackdown/relief gates — untouched.
- Housing grievance (G10) — recorded as unwired, not wired in.
- No new grievance index, service, or layer. No grievance writer changed.
- Trust state-machine code untouched except: nothing. Zero lines of trust
  code changed in this build (verified by diff: no trust file is in the
  changed set except corruption.py's fallback labelling, which is
  read-only labelling, not a rule change).
