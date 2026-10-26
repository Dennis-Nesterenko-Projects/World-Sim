# Decisions (O1-O12 adopted as provisional, for Dennis/tribunal override)

Every value below is the design's proposed value, adopted as tabled.
Adoption in this build does not make any of them Dennis's decision.

- O1 Storage fee: local_fee x clearing_price per unit per day, to the town treasury.
- O2 Spoilage: food 2%/day, medicine 1%/day, others 0%/day, on distributor stock.
- O3 Contract terms: 60-day term; 50% minimum order commitment; 10% shortfall fee;
  10% breach fee; 3 breaches -> termination right; 20% renegotiation-decline band;
  7-day unused-share rollover: NOT IMPLEMENTED (deviation, tabled) -- unused share
  does not carry to the next 30-day window; at window close the shortfall fee
  applies to the 50% commitment of that window's ordered share. The 7-day cap
  would need a carry-forward field; it was not built rather than half-built.
- O4 Niche thresholds: >=10 unmet days / 30; mean unfilled >= 5% of mean daily
  demand; spread >= storage cost x holding days + handling fee; PLUS (fix build,
  owner decision) condition 4: >= 1 backlog-clearing day in the trailing-30
  window -- a day with demand > 0 whose flow covers all carried backlog plus all
  of that day's demand (history tuples carry backlog_open at index 7 for this).
  Flow-surplus days alone, and transient windows while downstream demand is
  still 0, never form a distributor on their own.
- O5 Distributor seed: $500 from the largest producer of the niche good, as an
  investment transfer; formation waits if no producer holds >= $500 spare.
- O6 Distributor staff: 1 per 200 units/day handled, minimum 2, from the town
  skilled pool (employed_skilled), wages at the clearing blended wage.
- O7 Household expenditure: shadow ledger only; wiring into budgets is a follow-up.
- O8 Market transaction tax: YES -- the market layer computes effective-rate tax
  on its own transfers, split by tier; companies._levy_taxes untouched.
- O9 Quality formula: start 0.85 +/- 0.05 (md5 per enterprise); drift 5%/day toward
  0.50 + 0.50 x town competence (traits).
- O10 Clearing price: asks = reference x (0.9 + 0.2 x quality); bids = reference x
  (1 + scarcity premium, capped x2); clearing = volume-weighted matched mean of
  asks and bid, halved; allocation by ask / quality, lowest first.
- O11 Settlement markets: Phase 2, after backbone proof; trigger conditional on a
  settlement enterprise register existing (it does not today: spec rows only).
- O12 Market -> social feedback: NONE in this build.

## Build-time resolutions (design section 10)

- LIVE SOURCE: the design cited emergent_generation supply/demand, but that module
  is not in the live chain. The market reads ConstructionWorld operations
  (cw.local_supply / cw.final_demand) and intermediate demand as the
  live-operation form of the emergent formula (sum over town operations of
  effective_capacity x op.inputs[good]). The projected formula (final demand of
  downstream goods x input qty) was NOT used: it assumes all final demand is
  produced locally, which the run disproves by an order of magnitude.
- INTERMEDIATE CONSUMPTION: no backbone step consumes intermediate inputs
  (operations are capacity flows; the lantern chain consumes, but it is not the
  backbone). Market allocations are quantity allocations of the day's flow. The
  missing backbone consumption step is itself a gap to log, not filled here.
- DISTRIBUTOR PREMISES: no premises path exists for a registry Company
  (premises belong to service businesses/facilities). A distributor forms WITHOUT
  a premises grant, stated -- it does not proceed "on an assumed grant", it
  proceeds with no grant at all. Premises-via-construction-permit is a follow-up.
- REGISTRY PATH: resolved, not a gap. Company.kind already includes
  "distributor", and CompaniesWorld creates a Company for every operation, so
  producer/downstream companies exist for every enterprise.
- SUBSIDY RECIPIENT: not traced; the market does not touch the subsidy and no
  report claims a subsidy effect on demand.
- EXCHANGE FEE SINK: not used; market fees use named sinks only.
- SETTLEMENT REGISTER: spec rows only; Phase 2 conditional.
- DEMAND SCALE: at day 75, supply is ~4-35% of demand for final goods in every
  town; surplus days are zero for every (town, good) in the trailing 30 at day 75.
  The niche spread test is therefore unmeasurable on most pairs in a 75-day run.
  The one formation (Ironbridge metal, day 49) passes the fix build's condition
  4 with 5 backlog-clearing days in its window -- it was NOT a pure
  zero-demand artifact -- while 16 other scans in the run pass conditions 1-3
  without condition 4 and do not form, which is the strict rule biting as
  designed. See Distributors.md.
- HOLDING DAYS: undefined in the design before any distributor exists. Defined
  here as measured, not invented: the mean gap in days from a surplus day to the
  next shortage day inside the trailing-30 window. If no surplus day is followed
  by a shortage day, the spread test FAILS (never defaults to a pass).
- BASE HANDLING: undefined in the design. Adopted and tabled: $0.50/unit, so
  handling cost = $0.50 / road_factor. Tribunal may override.
- SPOT "ORDERED": a spot market has no per-seller orders. For pair history,
  ordered = min(buyer demand that day, seller capacity that day) -- the servable
  amount. Reliability = fulfilled / ordered on that definition.
- QUANTITY IDENTITY: the design section 5 headline formula as literally written
  does not balance when backlog moves (backlog is demand-side, not a physical
  outflow). This build proves four exact identities instead: flow (supply =
  to_buyers + to_distributor + to_distributor_contract + unsold), stock
  (closing = opening + bought - sold_from_stock - spoiled), demand (items
  demand + backlog_open = filled_today + filled_backlog + backlog_close), and
  the distributor stock conservation behind them. All hold at 1e-6.
- BUYER CREDIT: no affordability constraint is enforced on any market purchase;
  a company buyer may go negative (machinery precedent). Credit/arrears is a
  follow-up build.
- CONTRACT IDENTITY AND TERMINATION: the three-term identity cannot survive a
  termination or clean expiry, which forfeit remaining volume. A fourth field,
  `released`, carries forfeited volume, so contracted = delivered + outstanding
  + breached + released always, and the three-term form holds exactly for every
  LIVE contract. No history is rewritten.
- POLICY LAG: a package enacted on day D changes market costs from day D+1: the
  market step uses the policy snapshot taken at the end of the previous day's
  market step (day 1 uses current values).
- DISTRIBUTOR CASH OWNERSHIP: the market layer does NOT own a distributor
  company's cash exclusively -- backbone layers move it (insurance premiums are
  the observed case). Validate() therefore proves the market-step window
  identity (cash delta across the market step alone equals ledger delta), and
  backbone moves are reported as a measured interaction, not hidden.
- BACKLOG PRIORITY (FIX BUILD -- the old rule below is REVERSED by owner
  decision, and this paragraph replaces it): ordering is (1) contract
  deliveries, (2) distributor buys of the flow surplus ABOVE TODAY'S remaining
  demand, even while backlog remains, (3) spot allocation with backlog lots
  before today's orders from remaining flow, (4) distributor stock sales to
  still-unfilled items, backlog lots first. Backlog therefore keeps priority
  for the units it claims in allocation order, not as a veto on buying.
  Economic reasoning: the buy is bounded to surplus above today's demand
  (today's buyers keep exactly their demand in remaining flow), capped by
  staff handling capacity and cash affordability, bought at the clearing
  price -- and bought stock is resold into the same backlog on shortage
  days. The distributor time-shifts units from surplus days to shortage
  days; it does not remove them from the market. The old rule (supply must
  beat backlog + today before any buy) made buying impossible in a
  permanent-shortage world and starved formed distributors to death with
  zero revenue; keeping backlog priority in allocation order instead of
  as a buying veto is what lets a distributor function without letting it
  capture today's demand itself.
- TARIFF: never read. SHERIFF: no reader (labelled proxy only).
