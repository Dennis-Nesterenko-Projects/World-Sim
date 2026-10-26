# Transport-leg run summary (D8 step 9)

Standard evidence run: 75 days, seed 20261024, day-22 Ironbridge
coal seam thinning 300 -> 100 (the single labelled scenario event,
as in the step-8 baseline). Chain: TransportLegWorld over
MarketWorld over BailPrisonWorld.

## Headline figures

- Operations: 148 (baseline 148)
- Construction capital: $34,585.93 (baseline $35,173.53)
- Demographics: 27018.792938123803 (baseline 27018.79)
- Settlements operating/population: 1.0/964.0 (baseline 1/964.0)
- Bail set/posted: 44.0/15.0 (baseline 44/14)
- Prison register/security: 4.0 = 4.0 (baseline 4 = 4)
- Market contracts: 30.0 shipments total (baseline contracts 5)

## Leg figures

- Shipments created: 30 (contract/distributor/spot/empty split in Leg_Register)
- Quantity shipped: 75.0 units; delivered from buffer: 75.0; damaged: 0.0
- Freight gross: $358.73 (tax $32.29, net $326.45)
- Buffer sales: $781.32; holding fees to town treasuries: $0.37
- Spoiled in buffer: 0.00 units; leg wages: $212.37; leg shadow deliveries: $0.00
- Empty returns: 15 departed, 15 completed
- Layer-goods backhaul loads: 0 (0.0 units)
- Redirects: 0; broken on arrival: 0
- Staff register entries: 80; un-backed claims listed: 9
- Buffer stock-out days (all town/good pairs): 30
- Vehicles in fleet: 49

## Backbone diffs vs step-8 baseline

Capital, ops, demographics, settlements, bail, and prison are
compared in the vault figures.json; every move is attributed in
the main-agent merge report, not here. Expected movers: shipper
company cash (freight + buffer sales + holding fees), operator
layer cash (freight net minus leg wages and fuel), town treasury
receipts (freight tax split + holding fees), and driver-pool
conversion hires (employed_skilled, small vs town pools).
Layer cash and backbone cash are never summed; the LegTransfer
records in Freight_Accounts are the bridge, audited per class.

## What the run did NOT show (stated, not hidden)

- No cross-town contract shipments: merged market contracts are
  same-town by construction (D-C1). The contract class is
  implemented and unit-proved with a synthetic cross-town
  contract; the live run must not be claimed to show one.
- No loaded backhaul in the standard run: no covering load was
  found in any 3-day wait window (see Backhaul_Log for the
  scan evidence). Empty returns are live and priced. Loaded
  backhaul mechanics are unit-proved; the 150-day demonstration
  run is the longer observation window under identical rules.
- No distributor cross-town movement: distributor stock sells
  out locally in the market step before the leg step reads it
  (D-DIST1). The distributor shipment class is implemented and
  unit-proved with synthetic stock.
- No buffer overstock refusal/redirection live: buffers drain
  to huge backlogs the same day they fill, so nothing sits
  overnight (holding fees $0.00, spoilage 0.0 in-run). Overstock
  refusal and redirection are unit-proved.
