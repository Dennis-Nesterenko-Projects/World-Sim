# Policy readers

| policy | leg effect |
|---|---|
| road_policy (county road_factor via vehicles road condition) | Travel time ceil(distance / (speed x road_factor)); maintenance share uses speed at road factor 1.0 by formula |
| local_fee (town) | Buffer holding fee local_fee x clearing price per unit-day, to the town treasury |
| base_tax_rate (country + state + county + town) | Leg freight and buffer sales taxed at the market effective rate, split by tier (D-TAX) |
| tariff_schedule | EXCLUDED: named, 0%, never a bargaining candidate; the leg never reads it |
| quality per enterprise | NO READER: quality moves allocation inside a town's market; it does not change freight, priority, or buffer treatment |
| sheriff_policy | NO READER: labelled grievance proxy only |
| market -> social feedback | NONE: shortage, price spikes, and backlog do not move grievance, influence, or bargaining through the leg (market O12, inherited) |

Package linkage: freight and fee changes traceable to a bargained policy carry the enacting package_id in the market policy records (market layer); the leg reads lagged policy snapshots, so a package enacted on day D moves leg costs from day D+1.

