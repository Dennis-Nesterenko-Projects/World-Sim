# God-mode

God-mode is an operator API, not a simulation system. Interventions below are labelled GOD-MODE and are reported separately from organic formations, failures, and decisions; nothing forced is added to a backbone total.  Downstream effects after an intervention run organically; no cascade is scripted.

## Audit trail

- Day 25: weather in Ironbridge (storm): storm severity 0.80 for 3 days; housing condition 0.87 -> 0.83; debris +80.0 tonnes
- Day 30: spawn_object in Ironbridge (obj_0001): spawned tungsten cube side 10.0m in Ironbridge: volume 1,000 m3, mass 19,250 tonnes, site 100 m2, hauling demand 963 loads
- Day 35: transfer in Lakeside (company_0012 -> company_0021): $500.00 from Lakeside General Store (Lakeside) to Ironbridge Iron Ore-to-Iron Ore Works #1 (Ironbridge); total registry cash unchanged
- Day 40: force_policy in Ironbridge,Lakeside,Harrowfield (state_central_province:env_standard): Central Province policy env_standard 0.25 -> 0.30 (forced, not faction influence)
- Day 45: spawn_facility in Ironbridge (fac_0001): spawned warehouse facility in Ironbridge: staff 8, capacity 40, cost $2,000.00 from operator fund

## Weather (town-scoped)

- Ironbridge: 3 storm-effect days, construction factor 0.76, transport factor 0.84, utility factor 1.20, debris 80.0 tonnes
- Lakeside: 0 weather-effect days (unaffected by the forced storm)
- Harrowfield: 0 weather-effect days (unaffected by the forced storm)

## Spawned objects

- obj_0001: tungsten cube, side 10.0 m, Ironbridge, day 30, mass 19,250 tonnes, hauling demand 963 loads, remaining 963, status stored

## Forced transfers and policy

- Transfers: 1 totalling $500.00 (total registry cash unchanged by each transfer)
- Operator fund at end: $8,000.00 (seed $10,000 - facility costs $2,000.00)

## Forced vs organic

- Backbone operations at end (organic count): 137
- Spawned facilities operating at end (forced count, NOT in operations): 1
- Spawned objects (forced count, NOT backbone material): 1

## Caveats

- Weather construction/transport/utility factors are measured in this layer; the wired backbone effect is the housing-condition channel (effective rent and the housing service-demand factor on later days).  Wiring the factors into backbone multipliers would rewrite backbone ledgers that validate on their own identities.
- The spawned cube's hauling demand is reported but no hauling actually moves it in the run; hauling movement is proved in tests.
- Spawned facility staff is a ledger count, not a draw on the backbone labour pool.
- A forced policy change runs organically afterwards through backbone permit/policy scoring; its downstream effect is not claimed as a single-day outcome.
