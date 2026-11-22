"""Transport-leg evidence run (D8 step 9, Class R).

NEW script and NEW vault only. It does NOT overwrite any existing
vault or run_*.py, it does NOT touch LongRun10Year_Vault/ or any
checkpoint file, and it does NOT attempt a 360-day pilot or a
3,600-day run.

Run:  python run_transport_leg.py [--days N] [--vault DIR]
       python run_transport_leg.py --resume-from TransportLeg_Vault/checkpoints
              --days 75 --vault TransportLeg_Vault_ResumeProof
Vault: TransportLeg_Vault/ (default)
Days: 75 (default), seed 20261024, mode population_growth, capital
       the iron town.
Chain: TransportLegWorld wrapping MarketWorld over BailWorld.
       AcquisitionsWorld is a parallel branch and is NOT stacked.

ONE labelled run-scenario event only: day-22 the iron town coal seam
thinning 300 -> 100, as in the market baseline, so this run is
comparable to the step-8 baseline (ops 148 / capital $35,173.53 /
demographics 27,018.79 / settlements 1/964.0 / bail 44/14 /
prison 4 = 4, 5 contracts).

This is a CLASS R build: figures INTENTIONALLY diverge from the
step-8 baseline where leg transfers move them (shipper company
cash, operator layer cash, town treasury fees/taxes, driver-pool
conversion hires). The gate is the attributed diff, not
exact-match -- exact-match is FORBIDDEN as a criterion here,
except for the layer-off control (TransportLegWorld disabled ==
market baseline exactly, proved in tests) and the leg identities
themselves (freight, fleet, staff, buffer, transfer -- all
gap $0.00 / 0.00 units).

No god-mode interventions. No LLM calls. No voting. No rollback.
Tariff_schedule is never read. Quality has NO leg reader.
"""

from __future__ import annotations
import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parent.parent))
from world_sim.paths import   VAULTS_ROOT

from world_sim.neutral_gen import (
    TOWN_IRON,
)

import argparse
import json
from pathlib import Path

from world_sim.transport_leg import TransportLegWorld
from runners.run_evidence_common import emit_vault_conservation

SEED = 20261024
SNAP_DAYS = (15, 30, 45, 60, 75)

# Step-8 baseline, from Market_Vault/Reports/Run_Summary.md
# (run_market.py, 75 days, seed 20261024, day-22 coal event).
BASELINE = {
    "ops": 148, "capital": 35173.53, "demographics": 27018.79,
    "settlements": "1/964.0", "bail": "44/14", "prison": "4 = 4",
    "contracts": 5,
}


def _snapshot(world):
    s = world.leg_summary()
    return {
        "day": world.day,
        "leg": s,
        "ops": len(world.cw.operations),
        "capital": round(world.cw.capital, 2),
    }


def _route_demand_table(world):
    """Per-route demand table, measured from market state (design
    s10 -- never invented): destination backlog, destination
    shortage signal, origin unsold flow (latest day), distributor
    stock, for every backbone pair and good."""
    lines = ["# Per-route demand table (measured, day "
             f"{world.day})", "",
             "Backlog = destination unfilled demand (units). Signal = "
             "destination 30-day shortage signal (unmet >= 10/30 and "
             "mean unfilled >= 5% of mean demand). Unsold = origin "
             "latest-day unsold flow. Distributor stock = operating "
             "distributor stock in origin town.", "",
             "| dest | good | backlog | signal | origin | unsold | "
             "dist_stock |", "|---|---|---|---|---|---|---|"]
    from world_sim.transport_leg import TOWNS_BACKBONE, REF_PRICE
    for dest in TOWNS_BACKBONE:
        for good in REF_PRICE:
            backlog = world._backlog_total(dest, good)
            signal = world._shortage_signal(dest, good)
            for origin in TOWNS_BACKBONE:
                if origin == dest:
                    continue
                unsold = 0.0
                for r in reversed(world.base.day_records):
                    if r.town == origin and r.good == good:
                        unsold = round(float(r.unsold_flow), 1)
                        break
                stock = 0.0
                for d in world.base.distributors.values():
                    if d.town == origin and d.good == good \
                            and d.status == "operating":
                        stock = round(float(d.stock), 1)
                lines.append(
                    f"| {dest} | {good} | {backlog:.1f} | {signal} | "
                    f"{origin} | {unsold} | {stock} |")
    return "\n".join(lines) + "\n"


def run(days: int, vault: Path, resume_from=None) -> None:
    vault.mkdir(exist_ok=True)
    (vault / "Reports").mkdir(exist_ok=True)
    (vault / "Reports" / "Days").mkdir(exist_ok=True)
    (vault / "checkpoints").mkdir(exist_ok=True)

    if resume_from is not None:
        from world_sim.checkpoint import (
            load_checkpoint,
            resolve_resume_path,
            verify_config,
        )
        pkl = resolve_resume_path(resume_from)
        world, _harness, meta = load_checkpoint(pkl)
        verify_config(meta, seed=SEED, expansion_mode="population_growth",
                      capital_town=TOWN_IRON)
        start_day = world.day
        print(f"resumed from day {start_day} ({pkl})")
    else:
        world = TransportLegWorld(seed=SEED)
        start_day = 0

    snaps = {}
    ckpt_info = None
    for day in range(start_day + 1, days + 1):
        if day == 22:
            try:
                world.cw.towns[TOWN_IRON].resources["coal"] = 100
            except Exception as exc:  # noqa: BLE001 - labelled event guard
                world.events.append(
                    f"Day {day}: labelled coal event skipped: {exc}")
            world.events.append(
                "Day 22: SCRIPTED RUN SCENARIO (labelled, not an LLM "
                "decision): the iron town coal potential 300 -> 100/day.")
        world.step()
        if day == 30 and resume_from is None:
            from world_sim.checkpoint import save_checkpoint
            ckpt_info = save_checkpoint(
                vault / "checkpoints", world, {"run": "transport_leg"})
        if day in SNAP_DAYS and day <= days:
            snaps[day] = _snapshot(world)
            with open(vault / "Reports" / "Days" / f"Day_{day:03d}.md",
                      "w") as fh:
                fh.write(f"# Day {day} leg snapshot\n\n```json\n"
                         f"{json.dumps(snaps[day], indent=1, default=str)}\n```\n")

    passed, checks, gaps = world.validate()
    emit_vault_conservation(vault, world)
    totals = world.totals()
    base_totals = world.base.totals()
    figures = {
        "days": days,
        "ops": len(world.cw.operations),
        "capital": round(world.cw.capital, 2),
        "demographics": base_totals.get("demographics_total"),
        "settlements_operating": base_totals.get("settlements_operating"),
        "settlements_population": base_totals.get("settlements_population"),
        "bail_set": base_totals.get("bail_set"),
        "bail_posted": base_totals.get("bail_posted"),
        "register_prison": base_totals.get("register_prison"),
        "security_prison": base_totals.get("security_prison"),
        "leg": totals,
        "validation_passed": passed,
        "validation_gaps": gaps,
        "checkpoint_day30": ckpt_info,
        "resumed_from_day": start_day if resume_from is not None else None,
    }
    with open(vault / "figures.json", "w") as fh:
        json.dump(figures, fh, indent=1, default=str)

    with open(vault / "Reports" / "Run_Summary.md", "w") as fh:
        fh.write(_run_summary(world, figures, days))
    with open(vault / "Reports" / "Validation.md", "w") as fh:
        fh.write("# Transport-leg validation\n\nPassed: "
                 f"{passed}\n\nGaps: {gaps}\n\n## Checks\n\n"
                 + "\n".join(f"- {c}" for c in checks) + "\n")
    with open(vault / "Reports" / "Leg_Register.md", "w") as fh:
        fh.write(_leg_register(world))
    with open(vault / "Reports" / "Staff_Register.md", "w") as fh:
        fh.write(_staff_register(world))
    with open(vault / "Reports" / "Buffers.md", "w") as fh:
        fh.write(_buffers(world))
    with open(vault / "Reports" / "Backhaul_Log.md", "w") as fh:
        fh.write(_backhaul_log(world))
    with open(vault / "Reports" / "Freight_Accounts.md", "w") as fh:
        fh.write(_freight_accounts(world))
    with open(vault / "Reports" / "Policy_Readers.md", "w") as fh:
        fh.write(_policy_readers(world))
    with open(vault / "Reports" / "Decisions.md", "w") as fh:
        fh.write(_decisions())
    with open(vault / "Reports" / "Route_Demand.md", "w") as fh:
        fh.write(_route_demand_table(world))
    print(f"done: days={days} ops={figures['ops']} "
          f"capital={figures['capital']} validate={passed} gaps={gaps} "
          f"shipments={totals['shipments']} "
          f"delivered={totals['delivered_qty']}")


def _run_summary(world, figures, days):
    t = figures["leg"]
    return f"""# Transport-leg run summary (D8 step 9)

Standard evidence run: {days} days, seed {SEED}, day-22 the iron town
coal seam thinning 300 -> 100 (the single labelled scenario event,
as in the step-8 baseline). Chain: TransportLegWorld over
MarketWorld over BailWorld.

## Headline figures

- Operations: {figures['ops']} (baseline {BASELINE['ops']})
- Construction capital: ${figures['capital']:,.2f} (baseline ${BASELINE['capital']:,.2f})
- Demographics: {figures['demographics']} (baseline {BASELINE['demographics']})
- Settlements operating/population: {figures['settlements_operating']}/{figures['settlements_population']} (baseline {BASELINE['settlements']})
- Bail set/posted: {figures['bail_set']}/{figures['bail_posted']} (baseline {BASELINE['bail']})
- Prison register/security: {figures['register_prison']} = {figures['security_prison']} (baseline {BASELINE['prison']})
- Market contracts: {figures['leg']['shipments']} shipments total (baseline contracts {BASELINE['contracts']})

## Leg figures

- Shipments created: {t['shipments']:.0f} (contract/distributor/spot/empty split in Leg_Register)
- Quantity shipped: {t['shipped_qty']:.1f} units; delivered from buffer: {t['delivered_qty']:.1f}; damaged: {t['damaged_qty']:.1f}
- Freight gross: ${t['freight_gross']:,.2f} (tax ${t['freight_tax']:,.2f}, net ${t['freight_net']:,.2f})
- Buffer sales: ${t['buffer_sales']:,.2f}; holding fees to town treasuries: ${t['holding_fees']:,.2f}
- Spoiled in buffer: {t['spoiled']:.2f} units; leg wages: ${t['leg_wages']:,.2f}; leg shadow deliveries: ${t['leg_shadow']:,.2f}
- Empty returns: {t['empty_returns']:.0f} departed, {t['empty_completed']:.0f} completed
- Layer-goods backhaul loads: {t['layer_backhaul_loads']:.0f} ({t['layer_backhaul_qty']:.1f} units)
- Redirects: {t['redirects']:.0f}; broken on arrival: {t['broken_arrivals']:.0f}
- Staff register entries: {t['register_entries']:.0f}; un-backed claims listed: {t['unbacked_claims']:.0f}
- Buffer stock-out days (all town/good pairs): {t['stockout_days']:.0f}
- Vehicles in fleet: {t['vehicles']:.0f}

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
"""


def _leg_register(world):
    lines = ["# Leg register (per shipment)", "",
             "| id | kind | good | qty | origin -> dest | status | "
             "vehicle | freight gross | delivered | damaged |",
             "|---|---|---|---|---|---|---|---|---|"]
    for s in world.shipments.values():
        lines.append(
            f"| {s.shipment_id} | {s.kind} | {s.good} | {s.qty:.1f} | "
            f"{s.origin} -> {s.dest} | {s.status} | {s.vehicle_id} | "
            f"${s.freight_gross:.2f} | {s.delivered_qty:.1f} | "
            f"{s.damaged_qty:.1f} |")
    return "\n".join(lines) + "\n"


def _staff_register(world):
    reg = world._register()
    lines = ["# Staff register (per town per holder)", "",
             "Register entries are the ONLY staff totals in this "
             "vault. Company workforce fields are views of "
             "ledger-employed people and are never summed with "
             "register entries (double-counting, forbidden).", "",
             "| holder | town | lab | skilled | role | source | "
             "ledger_move |", "|---|---|---|---|---|---|---|"]
    for (h, t), e in sorted(reg.entries.items()):
        lines.append(
            f"| {h} | {t} | {e['lab']:.1f} | {e['skilled']:.1f} | "
            f"{e['role']} | {e['source']} | {e['ledger_move']} |")
    lines.append("")
    lines.append("## Un-backed claims (listed, never counted)")
    lines.append("")
    lines.append("| holder | town | claimed lab | claimed skilled | reason |")
    lines.append("|---|---|---|---|---|")
    for u in reg.unbacked:
        lines.append(
            f"| {u['holder']} | {u['town']} | {u['claimed_lab']:.1f} | "
            f"{u['claimed_skilled']:.1f} | {u['reason']} |")
    lines.append("")
    lines.append("## Converted-holder identity (D-S1)")
    lines.append("")
    lines.append("Net ledger moves made by this register == sum of "
                 "ledger_moved entries, per town (proved in validate()). "
                 "Full register_sum == ledger_employed is NOT claimed: "
                 "operations employ thousands via _recruit with no "
                 "per-holder ledger split, so no one-build register "
                 "can cover every employed person. The un-backed list "
                 "above is the audit remainder.")
    return "\n".join(lines) + "\n"


def _buffers(world):
    lines = ["# Buffers (per town per good)", "",
             "Capacity 500 units per (town, good) (D-BUF). Refusal "
             "above 90% (450). Holding fee local_fee x clearing price "
             "per unit-day to the town treasury. Spoilage food 2%/day, "
             "medicine 1%/day.", "",
             "| town | good | inbound stock | outbound staged | "
             "stock-out days |", "|---|---|---|---|---|"]
    from world_sim.transport_leg import TOWNS_BACKBONE, REF_PRICE
    for town in TOWNS_BACKBONE:
        for good in REF_PRICE:
            in_stock = world._inbound_stock(town, good)
            out_stock = sum(q for _sid, q in
                            world.outbound.get((town, good), []))
            so = world.stockout_days.get((town, good), 0)
            if in_stock > 0 or out_stock > 0 or so > 0:
                lines.append(
                    f"| {town} | {good} | {in_stock:.1f} | {out_stock:.1f} "
                    f"| {so} |")
    lines.append("")
    lines.append("Pairs with zero stock and zero stock-out days are "
                 "omitted: no buffer activity, not a hidden zero.")
    return "\n".join(lines) + "\n"


def _backhaul_log(world):
    lines = ["# Backhaul log", "",
             f"Layer-taken vehicles (left on layer business before "
             f"the wait bound): {world.layer_taken}",
             f"Empty returns departed: {world.empty_returns:.0f}, "
             f"completed: {world.empty_completed:.0f}",
             f"Layer-goods backhaul loads: "
             f"{world.layer_backhaul_loads:.0f} "
             f"({world.layer_backhaul_qty:.1f} units)",
             f"Redirects: {world.redirects:.0f} (extended waits: "
             f"{world.redirect_extended:.0f})", "",
             "## Empty returns (priced, charged to the outbound "
             "shipment's freight account)", "",
             "| empty id | outbound id | origin -> home | cost |",
             "|---|---|---|---|"]
    for s in world.shipments.values():
        if s.kind == "empty":
            lines.append(
                f"| {s.shipment_id} | {s.backhaul_of} | {s.origin} -> "
                f"{s.dest} | see outbound empty_cost |")
    lines.append("")
    lines.append("## Outbound shipments and their empty-return cost")
    lines.append("")
    lines.append("| outbound id | origin -> dest | empty_cost |")
    lines.append("|---|---|---|")
    for s in world.shipments.values():
        if s.kind != "empty" and s.empty_cost > 0:
            lines.append(
                f"| {s.shipment_id} | {s.origin} -> {s.dest} | "
                f"${s.empty_cost:.2f} |")
    lines.append("")
    lines.append("## Loaded backhaul shipments")
    lines.append("")
    for s in world.shipments.values():
        if s.backhaul_of:
            lines.append(
                f"- {s.shipment_id} ({s.kind} {s.good} {s.qty:.1f} "
                f"{s.origin} -> {s.dest}, status {s.status}, "
                f"returning from {s.backhaul_of})")
    if not any(s.backhaul_of for s in world.shipments.values()):
        lines.append("None in this run: no covering load was found in "
                     "any 3-day wait window. The scan evidence is the "
                     "per-route demand table (Route_Demand.md): "
                     "destination backlogs are huge, but origin "
                     "surplus on wait days and layer-queue quantities "
                     "were below the goods-value cover test, or no "
                     "driver was available for the return dispatch. "
                     "Loaded backhaul mechanics are unit-proved in "
                     "tests/test_transport_leg.py.")
    return "\n".join(lines) + "\n"


def _freight_accounts(world):
    lines = ["# Freight accounts (per transfer class)", "",
             "Layer cash and backbone cash are never summed. Each "
             "LegTransfer moves shipper Company cash to operator "
             "layer cash (freight, taxed) or buyer Company cash to "
             "shipper Company cash (buffer sale, taxed). Holding "
             "fees go untaxed to the town treasury.", "",
             "| class | transfers | gross | tax | net |",
             "|---|---|---|---|---|"]
    kinds = sorted({t["kind"] for t in world.transfers})
    for kind in kinds:
        ts = [t for t in world.transfers if t["kind"] == kind]
        lines.append(
            f"| {kind} | {len(ts)} | ${sum(t['gross'] for t in ts):,.2f} "
            f"| ${sum(t['tax'] for t in ts):,.2f} | "
            f"${sum(t['net'] for t in ts):,.2f} |")
    lines.append("")
    lines.append("## Transfer records")
    lines.append("")
    for t in world.transfers:
        lines.append(
            f"- day {t['day']}: {t['kind']} shipment {t['shipment']}: "
            f"shipper {t['shipper']} -> operator {t['operator'] or '-'}: "
            f"gross ${t['gross']:.2f}, tax ${t['tax']:.2f}, "
            f"net ${t['net']:.2f}")
    return "\n".join(lines) + "\n"


def _policy_readers(world):
    lines = ["# Policy readers", "",
             "| policy | leg effect |",
             "|---|---|",
             "| road_policy (county road_factor via vehicles road condition) | Travel time ceil(distance / (speed x road_factor)); maintenance share uses speed at road factor 1.0 by formula |",
             "| local_fee (town) | Buffer holding fee local_fee x clearing price per unit-day, to the town treasury |",
             "| base_tax_rate (country + state + county + town) | Leg freight and buffer sales taxed at the market effective rate, split by tier (D-TAX) |",
             "| tariff_schedule | EXCLUDED: named, 0%, never a bargaining candidate; the leg never reads it |",
             "| quality per enterprise | NO READER: quality moves allocation inside a town's market; it does not change freight, priority, or buffer treatment |",
             "| sheriff_policy | NO READER: labelled grievance proxy only |",
             "| market -> social feedback | NONE: shortage, price spikes, and backlog do not move grievance, influence, or bargaining through the leg (market O12, inherited) |",
             "",
             "Package linkage: freight and fee changes traceable to "
             "a bargained policy carry the enacting package_id in "
             "the market policy records (market layer); the leg "
             "reads lagged policy snapshots, so a package enacted "
             "on day D moves leg costs from day D+1.",
             ""]
    return "\n".join(lines) + "\n"


def _decisions():
    return """# Decisions (design s7 open decisions, adopted values)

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
"""


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=75)
    ap.add_argument("--vault", type=str, default=VAULTS_ROOT / "TransportLeg_Vault")
    ap.add_argument("--resume-from", type=str, default=None)
    args = ap.parse_args()
    run(args.days, VAULTS_ROOT / args.vault, resume_from=args.resume_from)


if __name__ == "__main__":
    main()
