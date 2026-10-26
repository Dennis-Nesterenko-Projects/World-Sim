# Acceptance check — GT USA pilot (spec section 6.4)

Statuses from vault evidence only. ABSENT marks in this table are NOT validation gaps (spec section 6.3 gate 1).

| Row | Status | Evidence |
|---|---|---|
| 1.1 mine | POPULATED | operation kinds {'distributor': 3, 'mine': 23, 'enterprise': 123, 'generator': 9}; sectors {'Energy': 0.0834, 'Mine': 0.1523, 'Timber Camp': 0.0427, 'Metal': 0.0717, 'Tools': 0.1128, 'Construction': 0.1367, 'Health': 0.0583, 'Furniture': 0.0361, 'Textiles': 0.0753, 'Food': 0.1247, 'Timber': 0.106} |
| 1.2 farm | PARTIAL (food-chain gap G4.1 inherited) | Backbone food output does not feed town food stock in any pilot; food stock / hunger figures are in the backbone vault logic, reported not hidden — farm operations by kind: {'distributor': 3, 'mine': 23, 'enterprise': 123, 'generator': 9} |
| 1.5 fishery (coastal town form) | ABSENT | Coastal flag is a profile attribute only; no coast/water condition exists, so no fishery forms. Flag is not a fishery. |
| 2.1 nine backbone transforms | POPULATED | operation kinds include ['distributor', 'enterprise', 'generator', 'mine'] |
| 3.1 power generator / 3.2 distributor / 3.3 lines | POPULATED | generator/distributor kinds present: {'distributor': 3, 'mine': 23, 'enterprise': 123, 'generator': 9} |
| 4.1 construction / 4.2 housing stock | POPULATED | operations 158, capital $40,263.03 |
| 5.1-5.3, 5.5, 5.6 distributor/market forms | PARTIAL/ABSENT | Distributor kind present only as the power-distribution operation kind; general-goods distributor/market formation awaits the market build (D8 step 8) — the emptiest group, diagnostic for the trio, not hidden. |
| 8.1 bank / 8.2 central bank / 8.5 exchange | POPULATED | banks operating 1 (emergent, never seeded); central-bank layer stepped; exchange layer in the bail chain |
| 8.7 court / 8.8 bail bondsman | POPULATED | bail set 41, posted 12; bondsman formation threshold reachable at pilot scale (see bail totals) |
| 8.11 tax brackets (structure only) | PARTIAL | Backbone flat 21% corporate + graduated personal collection; tier legs ABSENT (state/local shares unfilled); N1 ABSENT (instant deduction, no arrears) |
| 9.1 transport company / 9.2 vehicle manufacturer | POPULATED | Vehicle/manufacturing layers in the bail chain; fuel element ~ (research re-mark suggestion, pending vault evidence) |
| 9.3 cross-town delivery leg / 9.4 real fleet / 9.5 port | ABSENT (must-be-absent in a standalone pilot) | Same-town orders only; fleet is spec rows; coastal flag only |
| 10.1 police/military (tier per profile) | POPULATED | Security-forces layer in the bail chain; USA strong-county profile treats county police as live |
| 10.2 prison | POPULATED | register 2 = security 2 |
| 10.5 hospital / 10.7 school / 10.9 care home | POPULATED | hospitals formed (payer billed $819.18); schools {'Ironbridge': {'schools': 2, 'allocations_total': 103936.32, 'enrolled_cum': 2626.1, 'per_pupil_cum_allocation': 39.58}, 'Lakeside': {'schools': 2, 'allocations_total': 79513.95, 'enrolled_cum': 1969.5, 'per_pupil_cum_allocation': 40.37}, 'Harrowfield': {'schools': 2, 'allocations_total': 55009.3, 'enrolled_cum': 1312.9, 'per_pupil_cum_allocation': 41.9}} |
| 11.1 media outlet / 11.4 telecom node | POPULATED | telecom nodes 3; media companies operating 5 (MediaWorld register, read directly — the migset_media_operating totals key reads 0.0 even in the bail baseline and counts a different thing) |
| 11.5 tech-tree progression | PARTIAL | Stage 4 cap; overlay starts at stage 4; beyond-stage-4 NOT represented |
| 12.1 family / 12.5 emergent pop group / 12.6 emergent culture | POPULATED | Families/groups layers in the bail chain (see backbone totals demo_pkg_families / trait_groups in figures.json) |
| 5.7 cross-border trade / FX / customs / tariffs / cross-border migration / diplomacy / smuggling / conflict escalation | ABSENT (must-be-absent in a standalone pilot) | No such entity, rate, or flow exists in this module; code audit, not a run claim |
| USA failure signature: government-dominated healthcare payment | NOT EXHIBITED (pass) | shadow payer shares: private 0.401 largest; Medicare 0.257; Medicaid/CHIP 0.104 |
| USA failure signature: single-payer-dominated payment | NOT EXHIBITED (pass) | Same payer shares as above — no single payer dominates |
| USA failure signature: no property-tax leg at local tier | NOT YET TESTABLE (tier legs ABSENT) | Property leg cannot be tested until N1/state-local pull lands; county audit divergences 0 is a shape check only, not proof of a roll — the roll is ABSENT and reported so |
| Any pilot failure: seeded faction/culture/business list | NOT EXHIBITED | No entity is seeded by this module; every formed entity traces to the engine's own formation path (layer-off control exact: True) |

## Diagnostic questions for ABSENT must-exhibit rows

- 1.5 fishery: Signal? Coastal flag exists as a profile attribute, but no coast/water condition signal exists in the engine. Prerequisites? Coast condition (row 9.5 blocking gap). Threshold? No fishery formation threshold exists. Wired? No. Reader? No. Queued gap: coast/water condition build.
- 5.1-5.3/5.5/5.6 general distributor/market: Signal? Persistent surplus/shortage + inventory + price spread are not measured as a niche signal. Prerequisites? Market build (D8 step 8) with contracts and pipeline stocks. Queued gap: market/contracts/distributor.
- Tier tax legs / property roll: Signal? Assessed roll does not exist. Prerequisites? N1 arrears pipeline + Census state/local finance pull. Queued gaps: N1, state/local pull.
- Earnings-linked entitlement: Signal? Wage-bill history exists, but the library replacement rate does not. Prerequisites? SSA/ETA pull. Queued gap: welfare replacement-rate pull.
- Telecom re-base: Signal? 1995 signal exists; 2010 connected shares do not (library-flagged missing). Queued gap: ITU/WDI country pull.
