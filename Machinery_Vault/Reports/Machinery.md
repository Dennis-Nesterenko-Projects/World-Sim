# Heavy machinery -- design, rules, and what is real vs ledger-only

Full design is in the header of vespera/machinery.py; this report states the same rules in run form.

## Machine classes (derived from owner work, not a brand catalogue)

- kind == mine -> extraction (digs / cuts).
- sector == Construction -> earthmoving.
- sector == Food -> agricultural (the sim's farms: backbone food enterprises).
- kind == enterprise in any other transforming sector -> plant (factory machine).
- kind == generator / distributor / energy -> NO machine (the plant itself is already a backbone entity with its own condition; a second machine would double-count it).

## Specs (build price = (metal x $5 + lumber x $3 + $100 labour) x 1.20, the vehicle formula)

- earthmoving: metal 30, lumber 10, weight 30 t, loads 2, oversize yes, speed 30 km/day, build 5 days, maint $4/day, fuel 0.15/km, repair $60, wear 0.004/day, build price $336.00
- extraction: metal 40, lumber 12, weight 45 t, loads 3, oversize yes, speed 30 km/day, build 6 days, maint $5/day, fuel 0.20/km, repair $80, wear 0.005/day, build price $403.20
- agricultural: metal 15, lumber 8, weight 12 t, loads 1, oversize no, speed 55 km/day, build 4 days, maint $2/day, fuel 0.08/km, repair $30, wear 0.003/day, build price $238.80
- plant: metal 25, lumber 8, weight 25 t, loads 2, oversize yes, speed 30 km/day, build 5 days, maint $4/day, fuel 0.12/km, repair $50, wear 0.004/day, build price $298.80

## Production, ownership, wear, delivery

- Manufacturers form per town when at least 3 eligible enterprises still need a machine (3 proto days, seed $1,000, staff 5, wage $2/day, queue max 3). Materials are procured from a layer supplier ($5 metal, $3 lumber, seed $10,000) and consumed at build start; the buyer pays the build price at completion.
- Ownership is per enterprise, individually tracked: target 1 machine, +1 per 50 workforce above 50.  Owner accounts are a layer ledger (seed $1,000 per eligible enterprise; backbone non-generator operations carry $0.00 cash, so there is no backbone cash to draw on).  Orders go first to a same-town manufacturer, then to the nearest other town's manufacturer -- cross-town ordering is what creates delivery legs.
- Wear 0.003-0.005/day by class; breakdown probability clamp((1 - condition) x 0.25, 0, 0.30) (the vehicle formula); broken machines are out 2 days, pay the class repair cost, and return at condition 0.85.  Scrap (never silent deletion) at age >= 1,000 days or condition <= 0.10, for weight x $2.00/tonne, and a scrapped machine creates replacement demand by the same target rule.
- Delivery is a leg, never instant placement: on completion the machine goes in transit from manufacturer town to buyer town, arrival = today + ceil(distance / (speed x (0.75 + 0.25 x road condition))); same-town delivery is a 1-day local haul.  While in transit a machine is not present in either town, not usable, and not resalable.  Delivery fee = loads x distance x $0.20/load-km (buyer -> haul fund); fuel = distance x fuel/km x $0.50 (haul fund -> fuel).  Roads are this layer's own segments (condition 0.90 start, -0.001 per trip/day, $20 maintenance below 0.85 for +0.05).
- Oversize = weight > 20 t (normal truck load): earthmoving 2 loads, extraction 3 loads, plant 2 loads, agricultural 1 load.  Oversize machines travel at heavy-haul speed 30 km/day.  Reference case (tests, not in-run): a 19,250 t tungsten cube needs ceil(19250/20) = 963 loads.  The cube itself is NOT hauled in-run: it is a god-mode spawned object, not a machine, and this layer owns no god-mode object registry.
- Resale: operating, age > 20 days, condition < 0.92, same town, buyer account can pay the depreciated price, with a 30-day cooldown per machine so a machine cannot churn daily between owners.  Orphaned machines (owner left backbone operations) move to the town pool and may be bought there; they are never deleted.

## What is ledger-only, and what is left open

- Machine factor per enterprise (1 + 0.05 per operating present machine, capped 1.20) is a LAYER INDEX, not a backbone write: wiring it into backbone capacity would be a backbone rule change and is not claimed here.
- All machinery cash (manufacturers, owner accounts, pools, supplier, haul fund) is this layer's ledger, seeded as documented primitives, never added to a backbone total; backbone materials and cash are never drawn.
- Settlements: machinery does NOT reach a settlement in-run, because owner enterprises are backbone operations and backbone operations exist only in Ironbridge / Lakeside / Harrowfield (the second-audit rank-2 limitation). The code iterates places() including settlements, but with no eligible enterprise there, no manufacturer forms and no machine is ordered.
- VEHICLE delivery leg: NOT done in this milestone, as a NAMED FOLLOW-ON. Exact blocker: VehiclesWorld wraps SecurityForcesWorld and is NOT in the PopulationTraitsWorld wrap chain, so its vehicles never appear in this run; and inside vespera/vehicles.py, orders are same-town-only (a manufacturer is chosen only when manufacturer.town == buyer town), so there is no cross-town vehicle order for a leg to attach to.  Fixing it means moving VehiclesWorld into the traits chain (a structural refactor of every later wrapper) or changing vehicles.py ordering + manufacturing semantics (a rule change to a different milestone's system, with its own test updates).  vespera/vehicles.py is untouched here.

## End-of-run figures

- Manufacturers operating: 3 of 3 formed.
- Machines manufactured: 54, delivered: 47, in transit at end: 7, live: 54 (operating 52, broken 2), scrapped: 0, resales: 26 ($8,020.48), scrap total $0.00, replacements ordered: 0.
- Deliveries dispatched: cross-town 22, same-town 32 (same-town is still a 1-day leg, not instant placement).
- Breakdowns: 21, repairs: 19, out-of-service days: 39.
- Haul fund: $3,928.05, supplier cash: $20,498.00, fuel consumed: 351.9 units.
- By class (live): earthmoving 9, extraction 11, agricultural 2, plant 32.
