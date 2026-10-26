# Policy readers

Every bargained policy, its market reader in this build,
and the enacting package where one exists. NO READER and
EXCLUDED are findings, not omissions.

| Policy | Reader | Effect | Enacting package |
|---|---|---|---|
| base_tax_rate | NEW: market transaction tax, effective-rate split by tier on every distributor/contract transfer | A bargained rise raises every market transfer's tax from the next day (one-day lag) | pkg_001 |
| local_fee | Distributor storage fee: local_fee x clearing price per unit per day, to the town treasury | A bargained fee rise raises holding cost directly | pkg_005 |
| road_policy | Handling cost per unit = $0.50 / road_factor (same-town handling only) | Better roads lower distribution cost in the niche scan | pkg_004 |
| env_standard | INDIRECT ONLY: routed-permit safety term, hence future supply, hence future scarcity/price | Lagged, permit-shaped; no direct per-unit cost | none |
| building_code | INDIRECT ONLY: construction-permit safety term | Lagged, permit-shaped | pkg_002 |
| safety_standard_floor | INDIRECT ONLY: max(gov.safety_weight, floor) in the permit score | Lagged, permit-shaped | pkg_001 |
| subsidy_threshold | INDIRECT ONLY: subsidy trigger moves grievance, which moves bargaining stances | No direct market effect; no demand multiplier invented | pkg_001 |
| sheriff_policy | NO READER: its only in-engine signal is a labelled grievance proxy | None -- inventing a market cost from a proxy would be fabrication | pkg_004 |
| tariff_schedule | EXCLUDED: named, 0%, never a bargaining candidate until the border core | None, by design | none |
| staff_target | INDIRECT ONLY: staff moves queue capacity, which moves permit timing for new premises | Lagged, permit-shaped | pkg_005 |

## Tax-rate evidence (gate 6)

Ironbridge transfers on/after day 40 (after pkg_001 and pkg_005 enacted day 39) are taxed at 0.03 + 0.03 + 0.02 + 0.005 = 0.085, vs 0.11 before; see the test test_bargained_tax_moves_market_tax_rate and the transfer log totals in figures.json.
