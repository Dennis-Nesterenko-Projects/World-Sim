"""Run the vehicle backbone.

NEW script and NEW vault only.  It does NOT overwrite any
existing vault or run_*.py.

ONE scripted run scenario event, labelled: day-22 the iron town
coal seam thinning (300 -> 100), as in previous runs.  NO
vehicle purchase, breakdown, sale, manufacture, or road
opening is scripted for a specific entity: manufacturers,
operators, vehicles, breakdowns, resales, and roads all
follow the documented thresholds in world_sim/vehicles.py.

Run:  python run_vehicles.py
Vault: Vehicles_Vault/
Days:  75, seed 20261024

NO real LLM call, no voting, no god-mode interventions in
this run, no rollback / branch-restore, no second country
(the first entry only).
"""

from __future__ import annotations
import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parent.parent))
from runners.run_evidence_common import _slug
from world_sim.paths import   VAULTS_ROOT

from world_sim.neutral_gen import (
    TOWN_IRON,
    TOWN_TIMBER,
)

import math

from world_sim.vehicles import SPECS, VehiclesWorld
from runners.run_evidence_common import emit_vault_conservation

VAULT = VAULTS_ROOT / "Vehicles_Vault"
DAYS = 75
SEED = 20261024


def run() -> None:
    world = VehiclesWorld(seed=SEED)
    cw = world.cw
    VAULT.mkdir(exist_ok=True)
    (VAULT / "Entities").mkdir(exist_ok=True)
    (VAULT / "Reports").mkdir(exist_ok=True)
    (VAULT / "Reports" / "Days").mkdir(exist_ok=True)

    print("Day | Ops | Vehicles | Mfr | Operators | Breakdowns | Resales")
    for day in range(1, DAYS + 1):
        if day == 22:
            try:
                cw.towns[TOWN_IRON].resources["coal"] = 100
            except Exception as exc:
                world.events.append(
                    f"Day {day}: labelled coal event skipped: {exc}")
            world.events.append(
                "Day 22: SCRIPTED RUN SCENARIO (labelled, not an LLM "
                "decision): the iron town coal potential 300 -> 100/day. "
                "No closure is scripted; closures follow from the "
                "starvation rule.")
        world.step()
        live = [v for v in world.vehicles.values() if v.status != "scrapped"]
        lines = [f"# Day {day}\n\n",
                 f"- Operations (backbone, organic): {len(cw.operations)}, "
                 f"construction investment capital: ${cw.capital:,.2f}, "
                 f"academia stage: {cw.academia_stage} (graduates "
                 f"{cw.graduates_total:.0f})\n",
                 f"- Vehicles: {len(live)} live, manufactured "
                 f"{world.manufactured}, breakdowns {world.breakdowns}, "
                 f"repairs {world.repairs}, resales {world.resales}, "
                 f"grounded days {world.grounded_days}\n",
                 f"- Passengers delivered {world.pax_delivered:.0f}, "
                 f"goods delivered {world.goods_delivered:.0f}, "
                 f"personal delivered {world.personal_delivered:.0f}\n",
                 f"- Fuel consumed {world.fuel_consumed:.1f} units, "
                 f"fuel stocks "
                 f"{{ {', '.join(f'{t}: {world.fuel_stock.get(t, 0.0):.0f}' for t in world.places())} }}\n\n"]
        (VAULT / "Reports" / "Days" / f"Day_{day:03d}.md").write_text(
            "".join(lines))
        if day % 15 == 0 or day == DAYS:
            print(f"{day} | {len(cw.operations)} | {len(live)} | "
                  f"{len(world.operating_manufacturers)} | "
                  f"{len(world.operating_operators)} | "
                  f"{world.breakdowns} | {world.resales}")

    passed, checks, gaps = world.validate()
    emit_vault_conservation(VAULT, world)
    (VAULT / "Reports" / "Validation.md").write_text(
        "# Validation\n\n"
        f"- Passed: {passed}\n- Gaps: {len(gaps)}\n\n"
        "## Gaps\n\n" + ("\n".join(f"- {g}" for g in gaps) + "\n" if gaps else "- none\n") +
        "\n## Checks\n\n" + "\n".join(f"- {c}" for c in checks) + "\n")

    # Entities: vehicles, manufacturers, operators, roads, drivers.
    for v in world.vehicles.values():
        (VAULT / "Entities" / f"vehicle_{_slug(v.vehicle_id)}.md").write_text(
            f"# Vehicle — {v.vehicle_id}\n\n"
            f"- Spec: {v.spec} (pax {SPECS[v.spec]['pax']:.0f}, goods "
            f"{SPECS[v.spec]['goods']:.0f}, speed {SPECS[v.spec]['speed']:.0f} km/day)\n"
            f"- Owner: {v.owner_kind} {v.owner_id}; town: {v.town}; "
            f"location: {v.location}; dest: {v.dest or '-'}\n"
            f"- Status: {v.status}; condition: {v.condition:.2f}; "
            f"age: {v.age_days:.0f} days; odometer: {v.odometer_km:.0f} km; "
            f"trips: {v.trips}\n")
    for mfr in world.manufacturers.values():
        (VAULT / "Entities" / f"manufacturer_{_slug(mfr.manufacturer_id)}.md").write_text(
            f"# Manufacturer — {mfr.manufacturer_id}\n\n"
            f"- Town: {mfr.town}; status: {mfr.status}; formed day: {mfr.formed_day}\n"
            f"- Cash: ${mfr.cash:,.2f} (seed ${mfr.seed:,.0f}, sales "
            f"${mfr.sales_total:,.2f}, materials ${mfr.material_total:,.2f}, "
            f"wages ${mfr.wages_total:,.2f})\n"
            f"- Builds completed: {mfr.builds_completed}; queue: {len(mfr.queue)}\n")
    for op in world.operators.values():
        (VAULT / "Entities" / f"operator_{_slug(op.operator_id)}.md").write_text(
            f"# Operator — {op.operator_id}\n\n"
            f"- Town: {op.town}; status: {op.status}; formed day: {op.formed_day}\n"
            f"- Cash: ${op.cash:,.2f} (seed ${op.seed:,.0f}, revenue "
            f"${op.revenue_total:,.2f}, wages ${op.wages_total:,.2f}, fuel "
            f"${op.fuel_total:,.2f}, maintenance ${op.maint_total:,.2f}, "
            f"purchases ${op.purchase_total:,.2f}, sales ${op.sale_total:,.2f})\n")
    for road in world.roads.values():
        (VAULT / "Entities" / f"road_{_slug(road.a)}_{_slug(road.b)}.md").write_text(
            f"# Road — {road.a} <-> {road.b}\n\n"
            f"- Distance: {road.distance:.1f} km; condition: {road.condition:.2f}; "
            f"maintenance spend: ${road.maint_spend:,.2f}\n")

    # Vehicles.md — the full layer report.
    live = [v for v in world.vehicles.values() if v.status != "scrapped"]
    by_spec: dict = {}
    by_town: dict = {}
    for v in live:
        by_spec[v.spec] = by_spec.get(v.spec, 0) + 1
        by_town[v.location] = by_town.get(v.location, 0) + 1
    lines = ["# Vehicles\n\n",
             "This layer is SEPARATE from the backbone transport layer: "
             "its vehicles, passengers, goods, fuel, and roads are this "
             "layer's ledgers, seeded as documented primitives, and are "
             "never added to a backbone total.  Backbone transport "
             "companies keep their own fleet-sum fleets and cash.  "
             "Layer totals and backbone transport totals overlap by "
             "design (both move people and goods between the same "
             "towns) and must NEVER be summed.\n\n",
             "## Vehicles by spec (live)\n\n"]
    for spec, count in sorted(by_spec.items()):
        lines.append(f"- {spec}: {count}\n")
    lines.append("\n## Vehicles by location (live)\n\n")
    for loc, count in sorted(by_town.items()):
        lines.append(f"- {loc}: {count}\n")
    lines.append("\n## Manufacturers\n\n")
    for mfr in sorted(world.manufacturers.values(), key=lambda m: m.town):
        lines.append(f"- {mfr.town}: {mfr.status}, formed day "
                     f"{mfr.formed_day}, builds {mfr.builds_completed}, "
                     f"cash ${mfr.cash:,.2f}\n")
    lines.append("\n## Operators\n\n")
    for op in sorted(world.operators.values(), key=lambda o: o.town):
        lines.append(f"- {op.town}: {op.status}, formed day "
                     f"{op.formed_day}, revenue ${op.revenue_total:,.2f}, "
                     f"cash ${op.cash:,.2f}\n")
    lines.append("\n## Family-owned vehicles\n\n")
    fam_owned = [v for v in live if v.owner_kind == "private"
                 and v.owner_id
                 and not str(v.owner_id).startswith("pool_")]
    fam_by_town: dict = {}
    for v in fam_owned:
        fam_by_town.setdefault(v.town, []).append(v)
    for town in sorted(fam_by_town):
        owned = fam_by_town[town]
        ids = sorted({v.owner_id for v in owned})
        lines.append(f"- {town}: {len(owned)} vehicles, owner families "
                     f"{', '.join(ids)}\n")
    lines.append(f"- Family-owned total: {len(fam_owned)} of {len(live)} "
                 f"live vehicles\n")
    lines.append("\n## Drivers\n\n")
    for town in world.places():
        licensed = sum(1 for d in world.drivers.values()
                       if d.town == town and d.licensed
                       and d.status == "available")
        training = sum(1 for d in world.drivers.values()
                       if d.town == town and d.status == "training")
        lines.append(f"- {town}: licensed available {licensed}, "
                     f"in training {training}\n")
    lines.append("\n## Fuel\n\n")
    for town in world.places():
        lines.append(f"- {town}: stock {world.fuel_stock.get(town, 0.0):.1f} "
                     f"units, shortage days "
                     f"{world.fuel_shortage_days.get(town, 0)}\n")
    lines.append(f"\n- Fuel consumed total: {world.fuel_consumed:.1f} units; "
                 f"grounded days total: {world.grounded_days}\n")
    lines.append("\n## Roads\n\n")
    for road in sorted(world.roads.values(), key=lambda r: (r.a, r.b)):
        lines.append(f"- {road.a} <-> {road.b}: {road.distance:.1f} km, "
                     f"condition {road.condition:.2f}, maintenance "
                     f"${road.maint_spend:,.2f}\n")
    lines.append("\n## Measured interactions\n\n")
    total_fleet = len(live)
    present = sum(1 for v in live if v.location != "in_transit")
    lines.append(f"- Present capacity vs fleet: {present} of {total_fleet} "
                 f"live vehicles are present in a town at end of run; "
                 f"the rest are in transit and cannot carry in their "
                 f"origin town that day.\n")
    lines.append(f"- Breakdowns: {world.breakdowns}; repairs: "
                 f"{world.repairs}; out-of-service days: "
                 f"{world.out_of_service_days}\n")
    lines.append(f"- Resales: {world.resales} totalling "
                 f"${world.resale_total:,.2f}; scrapped: {world.scrapped}\n")
    from world_sim.vehicles import road_factor, travel_days as _td
    _road = world._road(TOWN_IRON, TOWN_TIMBER)
    lines.append(f"- Road travel-time effect (the iron town <-> the timber town, "
                 f"van, 180 km): base {math.ceil(180.0 / 60.0)} days at "
                 f"perfect roads, {_td('van', 180.0, _road.condition)} days "
                 f"at condition {_road.condition:.2f} "
                 f"(factor {road_factor(_road.condition):.3f}).\n")
    (VAULT / "Reports" / "Vehicles.md").write_text("".join(lines))

    (VAULT / "Reports" / "Timeline.md").write_text(
        "# Timeline\n\n" + "\n".join(f"- {e}" for e in world.events) + "\n")

    # Run_Summary.md
    by_kind = {}
    for v in live:
        by_kind[v.owner_kind] = by_kind.get(v.owner_kind, 0) + 1
    (VAULT / "Reports" / "Run_Summary.md").write_text(
        "# Run Summary — Vehicle backbone\n\n"
        f"- Run: {DAYS} days, seed {SEED}, towns the iron town 12,000 / "
        f"the grain town 9,000 / the timber town 6,000, single country the first entry only.\n"
        "- One labelled run-scenario event only: day-22 the iron town coal "
        "seam thinning 300 -> 100.\n"
        "- No vehicle purchase, breakdown, sale, manufacture, or road "
        "opening was scripted for a specific entity.\n\n"
        "## Vehicle proof\n\n"
        f"- Vehicles manufactured: {world.manufactured}; live at end: "
        f"{len(live)} (operator {by_kind.get('operator', 0)}, private "
        f"{by_kind.get('private', 0)}); scrapped: {world.scrapped}\n"
        f"- Breakdowns: {world.breakdowns}; repairs: {world.repairs}; "
        f"out-of-service days: {world.out_of_service_days}\n"
        f"- Resales: {world.resales} totalling ${world.resale_total:,.2f}\n"
        f"- Manufacturers: {len(world.operating_manufacturers)} operating; "
        f"operators: {len(world.operating_operators)} operating; "
        f"family-owned vehicles: {len(fam_owned)}\n"
        f"- Passengers delivered: {world.pax_delivered:.0f} (generated "
        f"{world.pax_generated:.0f}, in transit {world.pax_in_transit:.0f}); "
        f"goods delivered: {world.goods_delivered:.0f} (generated "
        f"{world.goods_generated:.0f}, in transit {world.goods_in_transit:.0f}); "
        f"personal delivered: {world.personal_delivered:.0f} (generated "
        f"{world.personal_generated:.0f})\n"
        f"- Fuel consumed: {world.fuel_consumed:.1f} units; grounded days: "
        f"{world.grounded_days}; fuel shortage days by town: "
        f"{dict(world.fuel_shortage_days)}\n"
        f"- Roads: {len(world.roads)} segments\n\n"
        "## Construction vs security-forces run\n\n"
        f"- Construction end state: {len(cw.operations)} operations, "
        f"construction investment capital ${cw.capital:,.2f}, academia "
        f"stage {cw.academia_stage} (graduates {cw.graduates_total:.0f}).\n"
        "- Security-forces run (comparison): 137 operations, stage 4.\n\n"
        "## Honest caveats\n\n"
        "- This layer is NOT wired into the backbone transport layer: "
        "backbone transport companies keep their fleet-sum fleets and "
        "cash, and this layer's demand is its own.  Layer totals and "
        "backbone transport totals must never be summed.\n"
        "- Family-owned vehicles belong to named families (owner_id is "
        "the family entity_id); individual private drivers are NOT claimed.\n"
        "- Manufacturer materials are a manufacturing ledger, not "
        "backbone construction materials.\n"
        "- Any vehicle element that did not occur in the run is proved "
        "in tests only and reported as a zero in Vehicles.md, not filled.\n"
        f"- Validation: {'passed' if passed else 'FAILED'}; gaps: {gaps}\n"
        "- No LLM call, no voting, no god-mode interventions in this "
        "run, no rollback, no second country, no hardcoded ethnic "
        "identities, family names, company names, or vehicle/owner names.\n")

    print(f"Validation: passed={passed}, gaps={gaps}")
    print(f"Vehicles: manufactured={world.manufactured}, live={len(live)}, "
          f"breakdowns={world.breakdowns}, resales={world.resales}, "
          f"ops={len(cw.operations)}, capital=${cw.capital:,.2f}")


if __name__ == "__main__":
    run()
