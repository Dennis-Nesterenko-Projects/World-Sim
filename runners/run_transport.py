"""Transport, travellers, and accommodation — on top of the property backbone.

NEW script and NEW vault only.  It does NOT overwrite any
existing vault or run_*.py.

Backbone: TransportWorld (PropertyWorld on InsuranceWorld
on HousingWorld: unified + governments + institutions +
services + courts/trades/classes/cultures + companies/
corporations + exchange + bracket taxes + utilities +
generalised waste hauling + communication/tech from 1995
+ all three budgets + families/dynasties + housing +
insurance/loss history + property management/brokerage/
individual landlords).

ONE scripted run scenario event, labelled: day-22 the iron town
coal seam thinning (300 -> 100), as in previous runs.  No
transport company formation, route opening, traveller trip,
accommodation opening, or vehicle failure is scripted for
a specific entity.

Run:  python run_transport.py
Vault: Transport_Vault/
Days:  75, seed 20261024

NO real LLM call, no voting, no god-mode force/spawn notes,
no rollback, no second country (the first entry only), no ageing.
"""

from __future__ import annotations
import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parent.parent))
from world_sim.paths import   VAULTS_ROOT

from world_sim.neutral_gen import (
    TOWN_IRON,
)


from world_sim.transport import TransportWorld, ROUTE_DISTANCE, VEHICLE_SPECS
from world_sim.services import TOWNS
from world_sim.unified_world import UnifiedEvent
from runners.run_evidence_common import emit_vault_conservation

VAULT = VAULTS_ROOT / "Transport_Vault"
DAYS = 75
SEED = 20261024


def run() -> None:
    world = TransportWorld(seed=SEED)
    cw = world.cw
    VAULT.mkdir(exist_ok=True)
    (VAULT / "Entities").mkdir(exist_ok=True)
    (VAULT / "Reports").mkdir(exist_ok=True)
    (VAULT / "Reports" / "Days").mkdir(exist_ok=True)

    daily = []
    seen_companies = set()
    seen_accom = set()
    firsts = {}

    def note_first(key, day, value):
        if key not in firsts:
            firsts[key] = (day, value)

    print("Day | Ops | Transport cos | Accom | Pax delivered | Goods delivered | Arrivals today")
    for day in range(1, DAYS + 1):
        if day == 22:
            world.cw.towns[TOWN_IRON].resources["coal"] = 100
            uw = world.prop.ins.housing.fam.comp.base.uw
            uw.events.append(UnifiedEvent(
                day, "resource_event", "the iron town coal seam thinning",
                "SCRIPTED RUN SCENARIO (labelled, not an LLM decision): "
                "the iron town coal potential 300 -> 100/day. No closure "
                "is scripted; closures follow from the starvation rule.",
                TOWN_IRON))
        world.step()
        for tc in world.companies:
            if tc.company_id not in seen_companies:
                seen_companies.add(tc.company_id)
                comp = world.registry.companies[tc.company_id]
                (VAULT / "Entities" / f"transport_{tc.company_id}.md").write_text(
                    f"# Transport company — {comp.name}\n\n"
                    f"- Company: `{tc.company_id}`, town: {tc.town}, status: {tc.status}, "
                    f"seed capital: ${tc.seed_capital:,.2f}, formed day: {tc.formed_day}, "
                    f"failed day: {tc.failed_day}, staff: {comp.staff:.0f}, "
                    f"fleet: {len(tc.vehicles)} vehicles\n")
            if tc.status == "operating":
                note_first(f"transport_{tc.town}", day,
                           f"{world.registry.companies[tc.company_id].name} in {tc.town}")
            if tc.status == "closed":
                note_first(f"transport_closed_{tc.town}", day,
                           f"{world.registry.companies[tc.company_id].name} in {tc.town}")
        for acc in world.accommodations:
            if acc.company_id not in seen_accom:
                seen_accom.add(acc.company_id)
                comp = world.registry.companies[acc.company_id]
                (VAULT / "Entities" / f"accom_{acc.company_id}.md").write_text(
                    f"# Accommodation — {comp.name}\n\n"
                    f"- Company: `{acc.company_id}`, town: {acc.town}, status: {acc.status}, "
                    f"seed capital: ${acc.seed_capital:,.2f}, formed day: {acc.formed_day}, "
                    f"failed day: {acc.failed_day}, staff: {comp.staff:.0f}, rooms: {acc.rooms:.0f}\n")
            if acc.status == "operating":
                note_first(f"accom_{acc.town}", day,
                           f"{world.registry.companies[acc.company_id].name} in {acc.town}")
        if world.pax_delivered > 0:
            note_first("first_passenger", day, f"{world.pax_delivered:,.0f} passengers delivered cumulative")
        if world.goods_delivered > 0:
            note_first("first_goods", day, f"{world.goods_delivered:,.0f} freight units delivered cumulative")
        snap = {
            "day": day, "ops": len(cw.operations), "capital": cw.capital,
            "academia": cw.academia_stage,
            "trans_op": len([c for c in world.companies if c.status == "operating"]),
            "trans_total": len(world.companies),
            "accom_op": len([a for a in world.accommodations if a.status == "operating"]),
            "accom_total": len(world.accommodations),
            "pax_delivered": world.pax_delivered,
            "goods_delivered": world.goods_delivered,
            "pax_queued": sum(sum(q.values()) for q in world.pax_queue.values()),
            "goods_queued": sum(world.goods_queue.values()),
            "in_transit_pax": sum(e.pax for e in world.in_transit),
            "in_transit_goods": sum(e.goods for e in world.in_transit),
            "arrivals_today": sum(world.arrivals_yesterday.values()),
            "room_delivered": sum(a.room_nights_delivered for a in world.accommodations),
            "room_unmet": sum(a.room_nights_unmet for a in world.accommodations),
        }
        daily.append(snap)
        (VAULT / "Reports" / "Days" / f"Day_{day:03d}.md").write_text(
            f"# Day {day}\n\n"
            f"- Operations: {snap['ops']}, construction investment capital: ${snap['capital']:,.2f}, academia stage: {snap['academia']}\n"
            f"- Transport companies operating: {snap['trans_op']} (total formed {snap['trans_total']}), "
            f"accommodations operating: {snap['accom_op']} (total formed {snap['accom_total']})\n"
            f"- Passengers delivered cumulative: {snap['pax_delivered']:,.0f}, freight delivered: {snap['goods_delivered']:,.0f}\n"
            f"- Queued: {snap['pax_queued']:,.0f} passengers, {snap['goods_queued']:,.0f} freight; "
            f"in transit: {snap['in_transit_pax']:,.0f} passengers, {snap['in_transit_goods']:,.0f} freight\n"
            f"- Arrivals today: {snap['arrivals_today']:,.0f}; room-nights delivered: {snap['room_delivered']:,.0f}, unmet: {snap['room_unmet']:,.0f}\n")
        if day % 15 == 0 or day == DAYS:
            print(f"{day} | {snap['ops']} | {snap['trans_op']} | {snap['accom_op']} | "
                  f"{snap['pax_delivered']:,.0f} | {snap['goods_delivered']:,.0f} | {snap['arrivals_today']:,.0f}")

    passed, checks, gaps = world.validate()
    emit_vault_conservation(VAULT, world)
    (VAULT / "Reports" / "Validation.md").write_text(
        "# Validation\n\n"
        f"- Passed: {passed}\n- Gaps: {len(gaps)}\n\n"
        "## Gaps\n\n" + ("\n".join(f"- {g}" for g in gaps) + "\n" if gaps else "- none\n") +
        "\n## Checks\n\n" + "\n".join(f"- {c}" for c in checks) + "\n")

    # Transport report.
    lines = ["# Transport\n\n",
             "Transport, travellers, and accommodation as general markets, not preset lists. "
             "Vehicle specs are rows (van/bus/truck by capacity, speed, cost, maintenance); "
             "routes are every town pair with a documented distance; travel time is "
             "ceil(distance / speed) days; prices move with demand/capacity and are clamped. "
             "General freight here is reconciled separately from the lantern supply-chain "
             "transport links and is NOT added to the construction materials stock. "
             "Visitors raise destination service demand via the visitor factor hook "
             "(1 + min(0.20, arrivals_yesterday * 0.005)); work trips are day trips and do "
             "NOT move the workforce ledger. Travellers are aggregate pools by origin, "
             "destination, and purpose — individual traveller identities are NOT claimed.\n\n",
             "## Routes\n\n"]
    for (a, b), dist in sorted(ROUTE_DISTANCE.items()):
        lines.append(f"- {a} <-> {b}: {dist:.0f} km; travel days by vehicle: "
                     + ", ".join(f"{spec} {max(1, -(-int(dist) // int(VEHICLE_SPECS[spec]['speed'])))}"
                                  for spec in ("van", "bus", "truck")) + "\n")
    lines.append("\n## Transport companies\n\n")
    for tc in world.companies:
        comp = world.registry.companies[tc.company_id]
        fleet = ", ".join(f"{v.spec}" for v in tc.vehicles) or "none"
        lines.append(f"- {comp.name} ({tc.town}, {tc.status}, formed day {tc.formed_day}, "
                     f"failed day {tc.failed_day}, staff {comp.staff:.0f}): cash ${comp.cash:,.2f}, "
                     f"seed ${tc.seed_capital:,.2f}, revenue ${tc.revenue_total:,.2f}, "
                     f"wages ${tc.wages_total:,.2f}, maintenance ${tc.maint_total:,.2f}, "
                     f"fuel ${tc.fuel_total:,.2f}, vehicle costs ${tc.vehicle_cost_total:,.2f}, "
                     f"taxes ${tc.taxes_total:,.2f}, fleet [{fleet}], "
                     f"trips {tc.trips_total}, passengers {tc.pax_carried:,.0f}, freight {tc.goods_carried:,.0f}\n")
    if not world.companies:
        lines.append("- none\n")
    lines.append("\n## Passengers and freight by route (cumulative, directed)\n\n")
    # Route totals are not stored per route in the layer, so report
    # the end-state queues/in-transit plus cumulative totals, and
    # arrivals by town/purpose, which are the reconciled totals.
    lines.append(f"- Passengers generated: {world.pax_generated:,.0f}, delivered: {world.pax_delivered:,.0f}, "
                 f"in transit: {sum(e.pax for e in world.in_transit):,.0f}, "
                 f"queued: {sum(sum(q.values()) for q in world.pax_queue.values()):,.0f}\n")
    lines.append(f"- Freight generated: {world.goods_generated:,.0f}, delivered: {world.goods_delivered:,.0f}, "
                 f"in transit: {sum(e.goods for e in world.in_transit):,.0f}, "
                 f"queued: {sum(world.goods_queue.values()):,.0f}\n")
    lines.append("\n## Arrivals by town and purpose\n\n")
    for town in TOWNS:
        lines.append(f"- {town}: arrivals {world.arrivals_by_town[town]:,.0f}, "
                     f"freight delivered {world.goods_delivered_by_town[town]:,.0f}, "
                     f"visitor factor today {1.0 + min(0.20, world.arrivals_yesterday.get(town, 0.0) * 0.005):.3f}\n")
    for purpose in ("work", "trade", "family", "tourism"):
        lines.append(f"- Purpose {purpose}: arrivals {world.arrivals_by_purpose[purpose]:,.0f}, "
                     f"stay nights { {'work': 0, 'trade': 1, 'family': 1, 'tourism': 2}[purpose] }\n")
    lines.append("\n## Queues at end (by directed route)\n\n")
    for (a, b), q in sorted(world.pax_queue.items()):
        lines.append(f"- {a} -> {b}: passengers queued {sum(q.values()):,.0f} "
                     f"(work {q['work']:.0f}, trade {q['trade']:.0f}, family {q['family']:.0f}, tourism {q['tourism']:.0f}), "
                     f"freight queued {world.goods_queue[(a, b)]:,.0f}\n")
    lines.append("\n## Accommodation\n\n")
    for acc in world.accommodations:
        comp = world.registry.companies[acc.company_id]
        occ = (acc.room_nights_delivered / max(1.0, acc.room_nights_delivered + acc.room_nights_unmet)) if (acc.room_nights_delivered + acc.room_nights_unmet) > 0 else 0.0
        lines.append(f"- {comp.name} ({acc.town}, {acc.status}, formed day {acc.formed_day}, "
                     f"failed day {acc.failed_day}, staff {comp.staff:.0f}): cash ${comp.cash:,.2f}, "
                     f"seed ${acc.seed_capital:,.2f}, revenue ${acc.revenue_total:,.2f}, "
                     f"wages ${acc.wages_total:,.2f}, maintenance ${acc.maint_total:,.2f}, "
                     f"taxes ${acc.taxes_total:,.2f}, rooms {acc.rooms:.0f}, "
                     f"room-nights delivered {acc.room_nights_delivered:,.0f}, unmet {acc.room_nights_unmet:,.0f}, "
                     f"demanded {acc.room_nights_demanded:,.0f}, occupancy on demanded nights {occ:.2%}\n")
    if not world.accommodations:
        lines.append("- none\n")
    for town in TOWNS:
        if not any(a.town == town for a in world.accommodations):
            unmet = world._accom_proto.get(f"{town}_unmet", 0.0)
            lines.append(f"- {town}: no accommodation formed; unmet room-nights recorded before formation "
                         f"signal: {unmet:,.0f} (reported as a zero, not filled)\n")
    lines.append("\n## Transport events\n\n")
    for e in world.events:
        lines.append(f"- {e}\n")
    (VAULT / "Reports" / "Transport.md").write_text("".join(lines))

    lines = ["# Timeline\n\n"]
    for snap in daily:
        lines.append(f"- Day {snap['day']}: ops {snap['ops']}, capital ${snap['capital']:,.0f}, academia stage {snap['academia']}, "
                     f"transport operating {snap['trans_op']}, accommodation operating {snap['accom_op']}, "
                     f"passengers delivered {snap['pax_delivered']:,.0f}, freight delivered {snap['goods_delivered']:,.0f}, "
                     f"arrivals today {snap['arrivals_today']:,.0f}, room-nights delivered {snap['room_delivered']:,.0f}\n")
    lines.append("\n## Firsts\n\n")
    for key, (day, value) in sorted(firsts.items(), key=lambda kv: kv[1][0]):
        lines.append(f"- {key}: day {day}: {value}\n")
    lines.append("\n## Transport events\n\n")
    for e in world.events:
        lines.append(f"- {e}\n")
    (VAULT / "Reports" / "Timeline.md").write_text("".join(lines))

    ops = len(cw.operations)
    trans_op = len([c for c in world.companies if c.status == "operating"])
    accom_op = len([a for a in world.accommodations if a.status == "operating"])
    (VAULT / "Reports" / "Run_Summary.md").write_text(
        "# Run Summary — Transport, travellers, and accommodation\n\n"
        f"- Run: {DAYS} days, seed {SEED}, towns the iron town 12,000 / the grain town 9,000 / the timber town 6,000, single country the first entry only.\n"
        f"- One labelled run-scenario event only: day-22 the iron town coal seam thinning 300 -> 100.\n"
        f"- No transport company formation, route opening, traveller trip, accommodation opening, or vehicle failure was scripted for a specific entity.\n\n"
        "## Transport proof\n\n"
        f"- Transport companies: {len(world.companies)} formed; operating at end: {trans_op}; "
        f"firsts: { {k: v for k, v in firsts.items() if k.startswith('transport_')} }.\n"
        f"- Passengers: generated {world.pax_generated:,.0f}, delivered {world.pax_delivered:,.0f}, "
        f"in transit {sum(e.pax for e in world.in_transit):,.0f}, queued {sum(sum(q.values()) for q in world.pax_queue.values()):,.0f}.\n"
        f"- Freight: generated {world.goods_generated:,.0f}, delivered {world.goods_delivered:,.0f}, "
        f"in transit {sum(e.goods for e in world.in_transit):,.0f}, queued {sum(world.goods_queue.values()):,.0f}.\n"
        f"- Arrivals by town: { {t: round(world.arrivals_by_town[t]) for t in TOWNS} }; "
        f"by purpose: { {p: round(world.arrivals_by_purpose[p]) for p in ('work', 'trade', 'family', 'tourism')} }.\n"
        f"- Accommodation: {len(world.accommodations)} formed; operating at end: {accom_op}; "
        f"room-nights delivered {sum(a.room_nights_delivered for a in world.accommodations):,.0f}, "
        f"unmet {sum(a.room_nights_unmet for a in world.accommodations):,.0f}.\n"
        f"- Fares/freight revenue: fares ${world.fare_total:,.2f}, freight ${world.freight_total:,.2f} (gross, before wages/maintenance/fuel/tax).\n\n"
        "## Construction vs property run\n\n"
        f"- Construction end state: {ops} operations, construction investment capital ${cw.capital:,.2f}, academia stage {cw.academia_stage} (graduates {cw.graduates_total:.0f}).\n"
        f"- Property run (comparison): 159 operations, stage 4, capital $18,539.57, 3 management firms, 1 realtor, 1 individual landlord unit, 3 insurers.\n\n"
        "## Honest caveats\n\n"
        "- Travellers are aggregate pools by origin/destination/purpose, not named individuals; individual traveller identities are NOT claimed.\n"
        "- One transport company per home town and one accommodation per town at a time in this build (documented simplifications); a replacement may form if the first closes.\n"
        "- Vehicles are reusable the next day after departing (fleet rotation abstracted); passengers/freight spend travel_days in transit, but the vehicle does not. Vehicles are scrapped at $0 on closure.\n"
        "- General freight here is NOT the lantern supply-chain transport and is NOT added to the construction materials stock, to avoid double-counting.\n"
        "- Work trips are day trips and do NOT move the workforce ledger; the binding transport interaction is the visitor factor on destination service demand (plus freight delivered and room-nights), not migration.\n"
        "- Any route, company, or accommodation type that did not form in the run is proved in tests only and reported as a zero in Transport.md, not filled.\n"
        f"- Validation: {'passed' if passed else 'FAILED'}; gaps: {gaps}\n"
        "- No LLM call, no voting, no god-mode, no rollback, no second country, no hardcoded ethnic identities, family names, company names, vehicle lists, or route lists.\n")

    print(f"\nDone. Vault: {VAULT}")
    print(f"Ops {ops}, capital ${cw.capital:,.2f}, academia {cw.academia_stage}, "
          f"transport {len(world.companies)} (operating {trans_op}), "
          f"accommodation {len(world.accommodations)} (operating {accom_op}), "
          f"passengers delivered {world.pax_delivered:,.0f}, freight delivered {world.goods_delivered:,.0f}, "
          f"validate {passed}")


if __name__ == "__main__":
    run()
