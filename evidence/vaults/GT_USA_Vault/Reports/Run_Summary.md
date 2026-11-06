# Run Summary — GT USA standalone pilot (2010 overlay)

- Run: 75 days, seed 20261024, mode population_growth, capital = capital town (Ironbridge, 12,000, role label only). ZERO labelled scenario events, no god-mode, no LLM calls, no voting, no rollback, no second country, no real place names.
- Wrapper: GT_USA_World over BailPrisonWorld + strong-county profile + employer-insurance-led payer shadow + federal receipt-source tax shadow + 2010 overlay (academia start stage 4 via the approved hook).

## Backbone end state

- Operations: 158, construction investment capital $40,263.03.
- Demographics total: 27018.8; expansion-ledger total: 27000.0 (must be 27,000, separate ledger, never summed with demographics).
- Settlements operating: 1, settlement population 964.0.
- Validation: passed True; pilot-layer gaps 0; prison register gap 2 = security 2.

## Pilot-layer figures (shadow figures labelled shadow)

- County-function audit divergences: 0 (strong county: must be 0).
- Shadow payer billed: $819.18 (shadow — never summed with backbone totals); payer shares at treatment: private insurance 0.401, Medicare 0.257, out-of-pocket 0.142, Medicaid/CHIP 0.104 (shares by construction from MEPS; dominance check: private largest, government pockets present — NOT government-dominated).
- Shadow tax total (federal receipt-source mix only): $259,485.95 (computed off pre-N1 revenue).
- Shadow federal-grant transfer: $19,491.28 (shape only).
- Banks operating: 1 (emergent count, never seeded), deposits $2,664.56, loans $3,226.08; deposit-insurance cap reference $250,000 (library); payout to a depositor ABSENT (row 8.3).
- Telecom nodes operating: 3; unlocked: {'broadband_internet': 42, 'mobile_internet': 64, 'smartphone_mobile': None, 'recycling_efficiency': 31}; NOT re-based (CALIB unfilled).
- Academia: stage 4, students 600, faculty 60, graduates total 1500.0 (overlay start stage 4; emergent AcademiaState untouched; beyond-stage-4 NOT represented).
- Safety-net flat paid: pension $285,137.36, unemployment $3,615.04 (engine flat rates; earnings-linked entitlement shadow NOT computed — replacement rate unfilled).
- Schools by town (cumulative allocations / enrolled-cum / per-pupil-cum): {'Ironbridge': {'schools': 2, 'allocations_total': 103936.32, 'enrolled_cum': 2626.1, 'per_pupil_cum_allocation': 39.58}, 'Lakeside': {'schools': 2, 'allocations_total': 79513.95, 'enrolled_cum': 1969.5, 'per_pupil_cum_allocation': 40.37}, 'Harrowfield': {'schools': 2, 'allocations_total': 55009.3, 'enrolled_cum': 1312.9, 'per_pupil_cum_allocation': 41.9}}; property roll ABSENT, so no property-funding correlation is claimed.
- Sector workforce shares: {'Energy': 0.0834, 'Mine': 0.1523, 'Timber Camp': 0.0427, 'Metal': 0.0717, 'Tools': 0.1128, 'Construction': 0.1367, 'Health': 0.0583, 'Furniture': 0.0361, 'Textiles': 0.0753, 'Food': 0.1247, 'Timber': 0.106}; operation kinds: {'distributor': 3, 'mine': 23, 'enterprise': 123, 'generator': 9}.
- Drawn resource mix day 1 = day 75 (potentials unchanged): {'Ironbridge': {'iron_ore': 400, 'coal': 300, 'timber': 50, 'grain': 30, 'herbs': 0, 'fibre': 20}, 'Lakeside': {'iron_ore': 20, 'coal': 20, 'timber': 100, 'grain': 400, 'herbs': 20, 'fibre': 80}, 'Harrowfield': {'iron_ore': 50, 'coal': 50, 'timber': 300, 'grain': 200, 'herbs': 100, 'fibre': 50}}.

## Gates (spec section 6.3)

1. Validation passed: True, pilot-layer gaps 0.
2. Cash/shadow identities: shadow balance gaps 0 (must be 0).
3. Prison register gap 0: 2 = 2.
4. Layer-off control exact vs bail baseline: True (diff keys: none).
5. Determinism: vault figures.json is the snapshot compared across PYTHONHASHSEED runs (see builder report; this script cannot change its own process hash seed).
6. Full suite: see builder report (worktree suite).

## Overlay diff vs bail baseline (EXPECTED, not a gate failure)

The layer-off control is exact (gate 4). The layer-ON run differs from the bail baseline BY OVERLAY DESIGN, because academia start stage 4 is a backbone state change (graduates from day 1 feed the labour pool):

- Operations: pilot 158 vs bail 136.
- Capital: pilot $40,263.03 vs bail $44,469.96.
- Graduates total: pilot 1500.0 vs bail 160.0.
- Demographics: pilot 27018.8 vs bail 27018.8.
Any other backbone difference beyond the overlay's graduate/labour path would be unexplained and would fail the pilot; none was found beyond the figures above (see acceptance.md for the row-by-row reading).

## Scope (spec section 5)

No FX, customs/tariffs, sea/air freight, ports, cross-border migration, diplomacy, smuggling, or conflict in this pilot. The coastal flag on Lakeside is a profile attribute only. Wage clearing and fertility are NOT in this chain; no wage-differential claim is made.
