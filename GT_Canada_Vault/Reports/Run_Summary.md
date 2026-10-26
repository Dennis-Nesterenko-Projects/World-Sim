# Run Summary — Ground-truth standalone pilot: Canada (2010 era)

- Run: 75 days, seed 20261024, mode population_growth, capital = capital town (Ironbridge in engine naming, role 'capital'). ZERO labelled scenario events. No god-mode, no LLM calls, no FX, no customs/tariffs, no sea/air freight, no ports, no cross-border migration, no diplomacy, no smuggling, no conflict.
- Towns (roles, not real place names): capital Ironbridge 12,000; coastal Lakeside 9,000 (coastal flag = profile attribute only, NO port forms); agricultural Harrowfield 6,000. Total 27,000.
- County profile: thin_shell (regional-services shell: water, waste, transit). County courts/jails/police DISABLED at the county layer in the profile.
- 2010 overlay: 1995 engine + 2010 overlay, academia start stage 4 via the sanctioned hook (students/faculty/university initialised from site state; NO site built, NO capital spent — a university 'site' must not be reported from this hook). Telecom re-base NOT_REBASED (CALIB unfilled).

## Backbone end state (day 75)

- Operations: 158, construction investment capital $40,263.03.
- Demographics total: 27018.8; expansion-ledger total: 27000.0 (must be 27,000, separate ledger, never summed with demographics).
- Settlements operating: 1, settlement population 964.0.
- Bail set 41 / posted 12; prison register 2 = security 2 (gap 0).
- Validation: passed: True; gaps: 0 (pilot-layer gaps: shadow imbalance / prison gap only; ground-truth ABSENT marks are NOT validation gaps).

## Pilot layer — SHADOW figures (never summed with backbone totals)

- Payer routing (hospital fees basis): billed $819.18 shadow; provincial plan $733.99 shadow (share 0.896); residual_other $85.19 shadow — the residual is NOT a payer, it is the unallocated remainder (federal direct, private, other — not broken out in the library), carried so the identity balances. Shadow gap count: 0 (must be 0).
- Tax shadow (computed off pre-N1 revenue): cumulative tier revenue $259,485.95 shadow, relabeled under Canadian tier names. GST/HST as a separate leg is ABSENT (backbone has no consumption leg to separate).
- County-function audit divergences: 0 county-scoped forbidden activities. Backbone courts/police are town-scoped in this engine; re-scoping them to province/municipality tiers is registry-phase work, reported as a finding, not hidden.
- Banks (emergent register, never a spawn count): operating 1 at day 75, deposits $2,664.56 (reported, not gated). Few-large-bank concentration is an OUTCOME CHECK, never an input target.
- Academia (construction-world state): stage 4 at Ironbridge, 600 students, 60 faculty, uni_ironbridge. Emergent academia state is a SEPARATE state, untouched by this overlay.
- Welfare: EI entitlement-vs-flat gap UNCOMPUTABLE (no replacement rate/duration in the library). EI Feb 2010 reference: 698,840 beneficiaries nationally, ~555 scaled to a 27,000-person region (derived arithmetic, check only).
- UNFILLED CALIB (left unfilled on purpose, see Entities/calib_provenance.md): CA-deposit-cap, CA-non-core-private-share (as a rate), CA-policing-form (as a form), CA-connected-share (country granularity), CALIB:telecom-rebase-formula; PARTIAL: CA-sector-shares, CA-resource-weights, CA-tax-legs, CA-payer-shares, CA-welfare, CA-school-funding, CA-equalisation-form.
- Wage clearing and fertility NOT in this chain: no wage-differential claim, fertility is base-rate only.

## §6.3 gate evidence (75 days, seed 20261024)

- Control A (shadow off, overlay on, /tmp/gtcan_gate2.py): 0
  backbone diffs at days 15/30/45/60/75 — the shadow layer adds
  figures and never moves backbone figures. Shadow-off ledger
  entries: 0.
- Control B (everything off = pure BailPrisonWorld): day 75 ops 136,
  capital $44,469.96, demographics 27,018.8, settlements 1/964.0.
  Pilot (overlay on): ops 158, capital $40,263.03, demographics
  27,018.8, settlements 1/964.0. The ops/capital diff is the
  OVERLAY effect (academia hook: graduates from day 1 -> skilled
  supply -> permits/operations), isolated and attributed here, NOT
  a shadow leak. Bail differs likewise (41/12 vs 39/14 baseline).
- Two-seed determinism: snapshots.json byte-identical under
  PYTHONHASHSEED=0 vs 42 (diff empty). The vault currently on disk
  is the seed-42 run; its figures are identical to the seed-0 run.
