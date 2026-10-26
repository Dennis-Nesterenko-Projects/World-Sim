# Decisions (design s7 open decisions, adopted values)

Every value below is PROPOSED in the design and ADOPTED here; the
tribunal may override any of them without rebuilding the system.
Deviations from the design against merged market code (f927268)
are marked D- and stated with reasons; merged code governs.

| # | Decision | Adopted value |
|---|---|---|
| O1 | Backhaul wait bound | 3 days at destination before an empty return is forced |
| O2 | Empty-return share | Outbound freight x (1 + trailing-30-day empty share on that route), capped at x2 |
| O3 | Buffer capacity | 500 units per (town, good); overstock refusal above 90%; buffer-wait bound 7 days before redirection (see D-BUF) |
| O4 | Buffer holding cost | local_fee x clearing_price per unit per day, to the town treasury |
| O5 | Damage on arrival breakdown | 10% of the load damaged (quantity x clearing price recorded as shipper loss) |
| O6 | Leg driver wage | Clearing blended wage (published_blended_wage) per travel day, from operator cash, recorded separately from vehicles flat-wage totals |
| O7 | Shipment priority | Contract, then distributor, then spot; oldest staged first within a class |
| O8 | Fuel price | Existing FUEL_PRICE = 0.50 per unit, to the fuel fund |
| O9 | Settlement legs | Phase 2, conditional on settlement enterprise exposability AND a settlement labour pool; backbone towns only in Phase 1 (see D-SET) |
| O10 | Transport-company role | Passengers + generic freight only; market goods never move on transport companies |
| O11 | Per-km wear term | NONE: departure already applies condition -0.002 - dist/50000 and _age applies -0.001/day present; never both (see D-O11) |
| O12 | Shipment splitting | NO splitting: a shipment larger than any present vehicle waits; creation is sized to fleet capacity (see D-SZ1) |

## Deviations from the design (merged code governs)

- D-C1 CONTRACTS ARE SAME-TOWN. Merged market contracts form and
  deliver inside one town's market day (pair history keyed by
  (buyer, seller, good, town)). No live cross-town contract
  shipment is possible without a market change (forbidden here).
  The contract class is implemented and unit-proved with a
  synthetic cross-town contract.
- D-M1 NO MARKET-IDENTITY LEG TERM. Adding a leg term to the
  market quantity identity would require rewriting _market_day;
  market.py is untouched. Leg deliveries are leg-layer transfers
  under the same tax pattern. Market validate() is unaffected:
  it checks per-day-record identities only, with no cross-day
  backlog continuity check.
- D-S1 STAFF IDENTITY IS CONVERTED-HOLDER ONLY. Full
  register_sum == ledger_employed cannot hold in one build
  (operations employ thousands via _recruit with no per-holder
  ledger split). Proved exactly: net register ledger moves ==
  sum of ledger_moved entries per town; the remainder is the
  UN-BACKED audit list, never silently included.
- D-DR1 DRIVER POOL SHRINK APPLIES TO AVAILABLE DRIVERS ONLY.
  In-transit drivers beyond free_skilled cover are listed
  UN-BACKED (removal mid-trip would break vehicle linkage);
  available drivers beyond cover are removed. Shrink is proved
  in the tight-pool unit test.
- D-RO1 ROLES EXTENDED with "operator", "manufacturer",
  "transport" labels (roles are labels, not counts).
- D-H1 NO SEPARATE HANDLER HIRES IN PHASE 1. Loading labour is
  the driver's trip; no loading-labour model exists in the
  vehicles layer to hire handlers against. Handler role exists
  in the schema; handler hires are 0.
- D-SZ1 SHIPMENT SIZING. Creation qty is capped at the live
  fleet-max operator goods capacity (live: bus 5 units; no truck
  exists in the fleet). This is sizing, not splitting: a larger
  shipment could never load under O12.
- D-B1 BACKHAUL COVER TEST. "Freight value" is undefined in the
  design; the adopted non-circular reading is goods value: a
  backhaul load moves iff qty x destination clearing price >=
  leg cost (fuel + driver wage + maintenance share).
- D-RD1 ROAD SHARE IS $0. No per-trip road rate exists in the
  vehicles precedent (road fund maintenance is episodic $20,
  not per-trip); inventing a rate would be fabrication.
- D-O11 NO EXTRA PER-KM WEAR (see O11 above).
- D-TAX LEG TRANSFERS ARE TAXED. Merged market taxes every
  market transfer (O8 landed YES in code); leg freight and
  buffer sales follow the same split. Holding fees go untaxed
  to the town treasury (storage precedent).
- D-BUF BUFFER CAPACITY IS FLAT 500 PER (TOWN, GOOD). Merged
  market distributors form WITHOUT premises (no registry-Company
  premises path exists), so premises-based capacity has no
  holder.
- D-SET SETTLEMENT LEGS EXCLUDED (see O9 above).
- D-LAG PUBLISH PATTERN KEPT with ageing: depart_day ==
  first_published_day + 1 + aged_days. Redirect shipments depart
  leg-side the same day (their vehicle is already loaded) and
  are excluded from the lag check, stated here.
- D-WAIT WAITING VEHICLES ARE HELD. A delivered vehicle waiting
  at a non-home town carries a _leg_waiting marker excluding it
  from layer dispatch; otherwise the 3-day wait bound is
  meaningless (layer dispatch snatched all 15 first-run
  delivered vehicles before the bound). The marker is cleared
  on any leg departure.
- D-DIST1 DISTRIBUTOR STOCK IS POST-LOCAL-SALE. The leg step
  runs after the market step, and the market step sells
  distributor stock to local unfilled demand the same day it
  is bought. The leg therefore usually sees distributor stock
  0. Cross-town distributor movement needs stock exceeding
  local unfilled demand the same day. This is a sequencing
  property, not a leg bug; staging stock before local sale
  would rewrite market ordering and is out of scope.
- D-ROAD ROAD CONDITION AT DISPATCH. Travel days use the road
  condition at dispatch (vehicles _road state); the leg does
  not re-read it at confirmation (wage uses actual arrival_day
  minus depart_day, the realised trip length).

## Carried-over limitations (design s10, measured or stated)

- Operator/manufacturer ledger backing: AUDITED. Neither
  formation path moves the ledger in the code read, so both are
  converted to register hires at formation/leg-enable (shortfall
  listed un-backed). Transport companies, courts, and
  governments ARE ledger-backed in their own layers, so they
  register with no extra move.
- Settlement enterprise exposability: unverified, Phase 2 only
  (same condition as market Phase 2).
- Driver-relocation drain: reported per town per day in the
  driver_counts_log (leg_summary); the run shows drivers
  relocating to destination towns and returning only via
  backhaul/empty legs, which is the vehicles precedent, not a
  leg invention.
- Cross-ledger transfer risk: the LegTransfer bridge is proved
  per transfer class in Freight_Accounts (gross = net + tax)
  and anchored by the vehicles cash identity (freight net and
  leg wages move operator revenue_total/wages_total, so a
  missed total would gap vehicles validate()).
