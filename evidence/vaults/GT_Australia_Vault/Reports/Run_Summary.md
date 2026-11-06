# GT Australia — Run Summary (standalone pilot, 2010 era)

**Backbone and shadow figures are in separate tables. No shadow
figure is summed with a backbone total.**

## Run configuration

- Days: 75. Seed: 20261024. Mode: population_growth.
- Capital: capital slot (Ironbridge slot, 12,000).
- Labelled scenario events: NONE. God-mode: none. LLM calls: none.
- 2010 overlay: 1995 engine + 2010 overlay, academia start stage 4
  via the merged hook (pre-step field, never a bare setattr to
  academia_stage). Emergent academia state untouched. No university
  site built, no capital spent by the hook.
- Towns (role labels only — NO real place names): capital 12,000
  (Ironbridge slot), coastal 9,000 (Lakeside slot, coastal flag
  set), agricultural/service 6,000 (Harrowfield slot). Slot names
  are the fixed chain's town names, not Australian places.
- County profile: local_only — rates, waste, roads, libraries,
  community services. County courts, jails, and police DISABLED
  in the profile (audit § below reports divergences as findings).
- Wage clearing and fertility NOT in this chain (parallel
  branches). No wage-differential claim is made. Company/service
  layers still read flat $2.00/day; economy bands
  $1.50/$2.50/$4.00.

## Backbone end state (day 75)

- Operations (live construction operations): 158
- Construction investment capital: $40,263.03
- Demographics total: 27018.79
- Expansion-ledger total (separate ledger, never summed with
  demographics): 27000.00
- Settlements operating: 1, population: 964.00
- Bail set: 41, posted: 12
- Prison register: 2, security prison: 2, gap: 0.00
- Counties promoted: 0
- Courts operating (backbone, one per town): 3
- Bondsmen operating: 1
- Telecom nodes (backbone CommunicationLayer): 3
- Media companies operating (backbone): 5
- Services businesses operating (backbone): 27
- Power generators (backbone): 9, grid lines: 2
- Academia (construction-world, overlay): stage 4, students 600.0, faculty 60.0, town Ironbridge, university id uni_ironbridge
- Validation passed: True. Pilot-layer gaps: 0 (shadow balance gaps only; county divergences are §6.4 findings, not validation gaps).

## Overlay delta vs the default stage-0 BailPrisonWorld (informational, NOT a gate)

The stage-4 overlay moves backbone figures by design — this is the
overlay's effect, not a shadow-layer effect (the shadow layer-off
control is exact; see gates). Default 75-day baseline: 136 ops,
$44,469.96, demographics 27,018.79, settlements 1/964.0, bail 39/14,
prison 3 = 3, graduates 160.0. Pilot: 158 ops, $40,263.03,
demographics 27,018.79 (identical), settlements 1/964.0 (identical),
bail 41/12, prison 2 = 2, graduates 1,500.0. Mechanism: graduates
from day 1 (20/day from real site state) raise skilled supply, so
more enterprises are eligible (146 vs 126) and more operations
form, with a different mix and lower accumulated capital. Demographics
and settlements are untouched by the overlay — the delta runs
through labour and formation, not population.

## Shadow tables (pilot layer only — never summed with backbone)

### Healthcare payer routing (shadow, bill basis = hospital fees_total delta)

Billed total (shadow): $819.18.
Admissions proxy (bill / $10 fee): 81.92.
Seeking rate is reported alongside the out-of-pocket share as a
correlation only — cost-sharing deterrence is NOT simulated
(engine has no price-sensitive seeking), per spec §1.3.

| payer (shadow) | share | amount (shadow) |
|---|---|---|
| commonwealth | 0.4306 | 352.76 |
| states | 0.2621 | 214.67 |
| private_insurance | 0.0748 | 61.25 |
| individuals | 0.1763 | 144.40 |
| other | 0.0563 | 46.10 |

Private-cover-gating check: private insurance is a funding share
(0.0748 of billed); the full bill
is routed every day, so private cover never gates core access.
Turned-away counts in the engine are a capacity effect, not a
coverage effect.

### Tax (shadow table — backbone collection by tier, NOT AU leg shares)

AU leg shares are NOT computed: CALIB:AU-tax-legs is partial and
CALIB:AU-GST-redistribution-form is unfilled. The table below is
what the backbone actually collected, by tier, labelled as such,
computed off pre-N1 revenue.

| tier | collected (shadow table) |
|---|---|
| country | 104264.80 |
| county | 42816.70 |
| state | 62958.88 |
| town | 49445.57 |

Commonwealth reference ratios (library, outcome checks, not inputs):
revenue 21.8% of GDP, expenses 25.2%, fiscal balance -3.7%
(2010-11 outcome, Treasury Final Budget Outcome, accrual);
transfers to states/territories/local 13.9% of expenses (2009-10
function split, nearest year). RBA cash-rate path (reference only):
2010-06 4.50%; 2010-11-03 4.75%.

### Welfare / superannuation / award floor (shadow NOT computed)

- Earnings-linked entitlement shadow: NOT computed —
  CALIB:AU-welfare has no replacement rate/duration in the library
  (DSP 792,581 at 30 June 2010; Age Pension 2.153m, 78% of 65+,
  are stocks, not rates). The flat engine amounts ($0.80/day UI,
  $1.00/day pension) stand as backbone figures; no gap is claimed.
- Superannuation: NOT computed — CALIB:AU-super-accrual has no
  rate in the library. Entitlement-vs-fund divergence series NOT
  started. The separate-stock post-pilot decision has NO evidence
  either way from this pilot.
- Award-floor binding: NOT computed — CALIB:AU-award-floor
  unfilled (library labour §6 G11). Base band wages are
  $1.50/$2.50/$4.00; no floor is inferred from the AWE mean wage.

### Education (shadow reading)

| town (slot) | role | capacity | enrolled | allocations_total (shadow reading) |
|---|---|---|---|---|
| Ironbridge | capital | 2747.16 | 0.00 | 103936.32 |
| Lakeside | coastal | 2060.37 | 0.00 | 79513.95 |
| Harrowfield | agricultural | 1373.58 | 0.00 | 55009.30 |

Property roll: ABSENT in the engine, so no property-allocation
correlation is computed. Affiliation reference (library, outcome
check only — engine schools carry no affiliation): government
65.6%, Catholic 20.3%, independent 14.0% (2010, retrospective
2020 release); Year 12 retention 78.0%.

### Telecom (shadow reading)

- Nodes at day 75: 3.
  Signals delivered (cumulative list length at day 75):
  900.
- 1995 control signal (population x 0.01 + enterprises x 2.0),
  day 75 total: 575.07.
- Re-base status: NOT_REBASED_CALIB_UNFILLED —
  CALIB:telecom-rebase-formula unfilled and CALIB:AU-connected-share
  unfilled at country granularity (S24); no developed-nation
  average substituted.

### County-function audit (shadow finding)

## County-function audit

Profile county shape: local_only
Live county functions: rates, waste, roads, libraries, community_services
Divergences: 150 (count + value, listed not averaged)
Divergence total value: 42816.70

- day 1 Ironbridge police value 61.07 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 1 Lakeside police value 30.54 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 2 Ironbridge police value 73.45 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 2 Lakeside police value 29.27 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 3 Ironbridge police value 73.28 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 3 Lakeside police value 29.19 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 4 Ironbridge police value 273.09 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 4 Lakeside police value 29.08 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 5 Ironbridge police value 75.86 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 5 Lakeside police value 28.83 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 6 Ironbridge police value 84.27 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 6 Lakeside police value 34.61 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 7 Ironbridge police value 97.50 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 7 Lakeside police value 34.50 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 8 Ironbridge police value 97.28 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 8 Lakeside police value 34.39 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 9 Ironbridge police value 123.62 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 9 Lakeside police value 47.56 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 10 Ironbridge police value 129.49 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 10 Lakeside police value 47.44 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 11 Ironbridge police value 133.68 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 11 Lakeside police value 60.76 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 12 Ironbridge police value 124.60 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 12 Lakeside police value 62.66 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 13 Ironbridge police value 99.46 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 13 Lakeside police value 61.78 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 14 Ironbridge police value 85.52 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 14 Lakeside police value 45.70 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 15 Ironbridge police value 83.94 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 15 Lakeside police value 34.25 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 16 Ironbridge police value 83.63 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 16 Lakeside police value 34.12 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 17 Ironbridge police value 81.77 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 17 Lakeside police value 33.83 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 18 Ironbridge police value 288.42 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 18 Lakeside police value 40.96 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 19 Ironbridge police value 94.13 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 19 Lakeside police value 41.70 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 20 Ironbridge police value 96.20 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 20 Lakeside police value 41.11 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 21 Ironbridge police value 196.13 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 21 Lakeside police value 41.43 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 22 Ironbridge police value 197.28 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 22 Lakeside police value 40.83 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 23 Ironbridge police value 253.90 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 23 Lakeside police value 41.16 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 24 Ironbridge police value 320.06 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 24 Lakeside police value 44.61 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 25 Ironbridge police value 320.87 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 25 Lakeside police value 44.94 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 26 Ironbridge police value 327.36 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 26 Lakeside police value 44.34 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 27 Ironbridge police value 326.57 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 27 Lakeside police value 44.67 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 28 Ironbridge police value 280.90 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 28 Lakeside police value 44.08 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 29 Ironbridge police value 258.76 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 29 Lakeside police value 42.29 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 30 Ironbridge police value 262.52 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 30 Lakeside police value 40.74 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 31 Ironbridge police value 334.59 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 31 Lakeside police value 41.04 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 32 Ironbridge police value 334.84 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 32 Lakeside police value 40.41 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 33 Ironbridge police value 528.67 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 33 Lakeside police value 40.70 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 34 Ironbridge police value 329.35 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 34 Lakeside police value 40.07 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 35 Ironbridge police value 363.43 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 35 Lakeside police value 40.37 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 36 Ironbridge police value 416.98 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 36 Lakeside police value 37.63 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 37 Ironbridge police value 340.14 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 37 Lakeside police value 40.03 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 38 Ironbridge police value 293.43 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 38 Lakeside police value 39.41 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 39 Ironbridge police value 357.87 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 39 Lakeside police value 103.24 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 40 Ironbridge police value 343.25 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 40 Lakeside police value 39.09 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 41 Ironbridge police value 511.13 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 41 Lakeside police value 39.38 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 42 Ironbridge police value 385.23 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 42 Lakeside police value 38.77 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 43 Ironbridge police value 369.83 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 43 Lakeside police value 39.05 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 44 Ironbridge police value 375.57 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 44 Lakeside police value 38.41 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 45 Ironbridge police value 407.82 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 45 Lakeside police value 38.71 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 46 Ironbridge police value 354.98 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 46 Lakeside police value 38.10 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 47 Ironbridge police value 363.68 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 47 Lakeside police value 39.47 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 48 Ironbridge police value 571.22 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 48 Lakeside police value 38.86 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 49 Ironbridge police value 410.49 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 49 Lakeside police value 39.05 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 50 Ironbridge police value 415.30 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 50 Lakeside police value 46.79 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 51 Ironbridge police value 426.35 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 51 Lakeside police value 51.86 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 52 Ironbridge police value 467.61 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 52 Lakeside police value 51.30 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 53 Ironbridge police value 479.64 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 53 Lakeside police value 51.88 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 54 Ironbridge police value 419.74 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 54 Lakeside police value 43.92 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 55 Ironbridge police value 449.52 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 55 Lakeside police value 44.23 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 56 Ironbridge police value 485.78 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 56 Lakeside police value 43.62 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 57 Ironbridge police value 476.46 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 57 Lakeside police value 45.00 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 58 Ironbridge police value 588.67 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 58 Lakeside police value 54.01 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 59 Ironbridge police value 608.85 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 59 Lakeside police value 63.03 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 60 Ironbridge police value 639.68 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 60 Lakeside police value 78.29 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 61 Ironbridge police value 717.96 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 61 Lakeside police value 94.79 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 62 Ironbridge police value 782.22 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 62 Lakeside police value 104.33 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 63 Ironbridge police value 1101.99 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 63 Lakeside police value 127.22 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 64 Ironbridge police value 1049.74 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 64 Lakeside police value 136.72 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 65 Ironbridge police value 1083.30 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 65 Lakeside police value 141.56 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 66 Ironbridge police value 1186.55 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 66 Lakeside police value 159.00 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 67 Ironbridge police value 1213.02 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 67 Lakeside police value 168.59 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 68 Ironbridge police value 1196.66 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 68 Lakeside police value 179.48 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 69 Ironbridge police value 1240.19 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 69 Lakeside police value 297.07 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 70 Ironbridge police value 1297.64 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 70 Lakeside police value 421.78 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 71 Ironbridge police value 1251.88 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 71 Lakeside police value 461.52 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 72 Ironbridge police value 1275.43 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 72 Lakeside police value 529.60 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 73 Ironbridge police value 1342.35 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 73 Lakeside police value 553.86 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 74 Ironbridge police value 1490.36 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 74 Lakeside police value 591.28 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 75 Ironbridge police value 1442.49 backbone county government holds sheriff_policy; AU profile disables police at the county layer
- day 75 Lakeside police value 706.33 backbone county government holds sheriff_policy; AU profile disables police at the county layer

Divergence value by function:
- police: 42816.70

Roads activity is live in the local_only profile (permitted days:
150). The police divergences are
the backbone county governments holding sheriff_policy while the
AU profile disables police at the county layer — a structural
divergence between the Valdris-shaped backbone county and the
Australian local-council profile, reported, not hidden. Backbone
courts and police forces are town-level (and the military is
national), so no county-layer court/jail/police ENTITY forms;
the divergence is at the county-government policy/fiscal level.
County treasuries also exist in the backbone and receive the
2/11 county split — the AU profile has no county fiscal tier
(local rates only) — recorded here as a structural divergence,
not as a counted function entry, because the backbone split is
not labelled a property tax or a rate.

### Reference aggregates (library outcome checks, not inputs)

- Cohort mix (2011 proxy, labelled): 0-14 19.3%, 65+ 14.0%, median age 37.
- Energy mix (BREE, FY2010-11): oil 36.0%, coal 34.9%, natural_gas 24.8%, renewables 4.3%.
- School affiliation (2010, retrospective): government 65.6%, catholic 20.3%, independent 14.0%.
- Commonwealth ratios: revenue_gdp 21.8%, expenses_gdp 25.2%, fiscal_balance_gdp -3.7%, transfers_to_states_share_of_expenses 13.9%.

## §6.4 acceptance reading

| row | status | evidence |
|---|---|---|
| 1.1 mine | POPULATED | Operations exist; extraction machines reported by machinery totals. |
| 1.2 farm | PARTIAL | Backbone output does NOT feed town food stock (gap G4.1) — inherited by every pilot; food 0.0 and rising hunger reported, not hidden. |
| 1.5 fishery | ABSENT | No coast/water condition exists; the coastal flag is not a fishery. Diagnostic: Signal? Prerequisites? Threshold? Wired? Reader? — coast condition is the missing prerequisite. |
| 2.1 nine backbone transforms | POPULATED | Construction operations operating. |
| 3.1 power generator / 3.2 distributor / 3.3 lines | POPULATED | Generators + grid lines + power distributors from the construction world (see summary counts). |
| 4.2 housing stock / 4.3 property management / 4.5 individual landlord | POPULATED | Housing layer in chain; landlord role reported by earlier builds (see chain reports). |
| 5.1-5.3, 5.5, 5.6 distributor/market forms | ABSENT | Emptiest group in Valdris; ABSENT until the market build (D8 step 8) supplies niche signal, contracts, pipeline stocks. The 3 distributor operations in this run are POWER distributors (power_distribution output), not goods distributors — they do not populate this row. |
| 6.x services (meals, personal care, professional, entertainment, repair, library) | POPULATED | Services businesses operating (backbone ServicesWorld, not the settlement-layer key). |
| 7.4 accommodation | POPULATED | Via services layer; the accommodation split within services businesses is not separately counted in this pilot's vault. |
| 8.1 bank / 8.2 central bank / 8.5 exchange | POPULATED | CentralBankWorld present with policy rate; exchange layer in chain. |
| 8.7 court | POPULATED | Backbone courts operating (one per town at day 75); the settlement-layer court key is a different count and is not used here. |
| 8.8 bail bondsman | POPULATED | Bondsman forms only at >= 10 bail set in town in 30 days; 0 at day 75 is a threshold finding, not a silent absence. |
| 8.11 tax brackets (structure only) | PARTIAL | Structure exists (flat 21% corporate + graduated personal); operations are the N1 arrears gap. |
| 9.1 transport company | POPULATED | Transport layer in chain. |
| 9.2 vehicle manufacturer (fuel element ~, not P) | POPULATED | Vehicle manufacturing in chain; fuel appears from a fund, not a stocked chain (research re-mark suggestion, pending vault evidence). |
| 10.1 police/military (tier per §2.2) | POPULATED | Police per town + national military in SecurityForcesWorld; county-layer police is the audit divergence, not a formation claim. |
| 10.2 prison (register reconciles exactly) | POPULATED | Register vs security prison counts. |
| 10.4 emergency station / 10.5 hospital | POPULATED | Hospitals operating: 4 (3 backbone towns + 1 settlement hospital). |
| 10.7 school | POPULATED | Schools operating: 8. |
| 10.11 safety-net fund | POPULATED | Safety-net layer in chain. |
| 11.1 media outlet | POPULATED | Media companies operating (backbone MediaWorld, not the settlement-layer key). |
| 11.4 telecom node | POPULATED | Telecom nodes at day 75: 3 (CommunicationLayer nodes). |
| 11.8 innovation lab | POPULATED | Innovation layer in chain. |
| 12.1 family / 12.2 pop-produced family / 12.3 dynasty | POPULATED | Families layer in chain (see demo_pkg family totals). |
| 12.5 emergent pop group / 12.6 emergent culture | POPULATED | Population-groups layer in chain; formation by trigger class in totals. |
| 9.3 cross-town vehicle delivery leg | ABSENT (must be absent) | Same-town orders only; delivery leg not built. Correctly absent in a standalone pilot. |
| 9.4 real fleet / 9.5 port with coast condition | ABSENT (must be absent) | Spec rows only; coastal flag is a profile attribute, not a port. |
| FX rate / customs / tariff revenue / cross-border migration / diplomacy / smuggling / conflict ladder | ABSENT (must be absent) | Trio-phase mechanisms; none simulated, none approximated, in this pilot. |
| AU failure: private cover gating core access | NOT EXHIBITED (pass) | Full hospital bill routed every day; private insurance share is a funding share, never a gate. |
| AU failure: county courts/jails/police forming at county layer | EXHIBITED AS AUDIT FINDING (see county audit) | No county-layer court/jail/police entity forms (backbone courts/police are town-level); the finding is the backbone county government holding sheriff_policy — recorded as police divergences, not hidden. |
| AU failure: GST revenue spent federally instead of redistributed | NOT EXHIBITED (pass, by absence of mechanism) | No GST mechanism exists in the pilot (CALIB:AU-GST-redistribution-form unfilled); nothing is spent federally as GST because no GST is computed. This is an absence, not a redistribution proof. |

## What this pilot does NOT do (spec §5)

No interaction with other pilots; no FX; no customs/tariffs; no
sea/air freight; no cross-border migration; no diplomacy index;
no smuggling; no conflict escalation. The coastal flag is a
profile attribute awaiting the coast-condition build (row 9.5
ABSENT). Payer/tax/welfare figures above are SHADOW computations
on backbone-measured quantities, computed off pre-N1 revenue,
never summed with backbone totals.
