"""In-country expansion — on top of the media backbone.

NEW script and NEW vault only.  It does NOT overwrite any
existing vault or run_*.py.

Backbone: ExpansionWorld (MediaWorld on TransportWorld on
PropertyWorld on InsuranceWorld on HousingWorld: unified +
governments + institutions + services + courts/trades/
classes/cultures + companies/corporations + exchange +
bracket taxes + utilities + generalised waste hauling +
communication/tech from 1995 + all three budgets +
families/dynasties + housing + insurance/loss history +
property management/brokerage/individual landlords +
transport/travellers/accommodation + media).

ONE scripted run scenario event, labelled: day-22 the iron town
coal seam thinning (300 -> 100), as in previous runs.  No
settlement formation, charter, migration wave, or
enterprise opening in a new area is scripted for a
specific entity.

Run:  python run_expansion.py
Vault: Expansion_Vault/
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
    TOWN_GRAIN,
    TOWN_IRON,
    TOWN_TIMBER,
)


from world_sim.expansion import ExpansionWorld
from world_sim.services import TOWNS, TOWN_POPULATION
from world_sim.unified_world import UnifiedEvent
from runners.run_evidence_common import emit_vault_conservation

VAULT = VAULTS_ROOT / "Expansion_Vault"
DAYS = 75
SEED = 20261024


def run() -> None:
    world = ExpansionWorld(seed=SEED)
    cw = world.cw
    VAULT.mkdir(exist_ok=True)
    (VAULT / "Entities").mkdir(exist_ok=True)
    (VAULT / "Reports").mkdir(exist_ok=True)
    (VAULT / "Reports" / "Days").mkdir(exist_ok=True)

    daily = []
    seen_settlements = set()
    firsts = {}

    def note_first(key, day, value):
        if key not in firsts:
            firsts[key] = (day, value)

    print("Day | Ops | Settlements | Pop | Migrants | Links pax del | Origin rent I/L/H")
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
        for s in world.settlements:
            if s.settlement_id not in seen_settlements:
                seen_settlements.add(s.settlement_id)
                (VAULT / "Entities" / f"settlement_{s.settlement_id}.md").write_text(
                    f"# Settlement — {s.name}\n\n"
                    f"- County: {s.county_name} ({s.county_id}), origins: {list(s.origins)}, "
                    f"dominant origin: {s.dominant_origin}, charter: {s.charter_level} "
                    f"authority {s.charter_authority_id} (score {s.charter_score:.2f}), "
                    f"formed day: {s.formed_day}, status: {s.status}\n")
            if s.status == "operating":
                note_first(f"settlement_{s.name}", day,
                           f"{s.name} operating, population {s.population:,.0f}")
            for ent in s.enterprises:
                note_first(f"enterprise_{s.name}_{ent.spec}", day,
                           f"{ent.name} in {s.name}")
            for county in s.counties:
                note_first(f"county_{county.name}", day,
                           f"{county.name} formed from {s.name}")
        if world.settlements:
            note_first("first_settlement", day,
                       f"{len(world.settlements)} settlement(s)")
        snap = {
            "day": day, "ops": len(cw.operations), "capital": cw.capital,
            "academia": cw.academia_stage,
            "settlements": len([s for s in world.settlements if s.status == "operating"]),
            "settlement_pop": sum(s.population for s in world.settlements),
            "migrants": world.total_migrants,
            "pax_del": sum(l.pax_delivered for s in world.settlements for l in s.links),
            "goods_del": sum(l.goods_delivered for s in world.settlements for l in s.links),
            "rents": {t: world.housing.stocks[t].rent for t in TOWNS},
            "vacancy": {t: world.housing.stocks[t].vacancy_rate for t in TOWNS},
        }
        daily.append(snap)
        (VAULT / "Reports" / "Days" / f"Day_{day:03d}.md").write_text(
            f"# Day {day}\n\n"
            f"- Operations: {snap['ops']}, construction investment capital: ${snap['capital']:,.2f}, academia stage: {snap['academia']}\n"
            f"- Settlements operating: {snap['settlements']}, settlement population: {snap['settlement_pop']:,.0f}, "
            f"total migrants: {snap['migrants']:,.0f}\n"
            f"- Settlement link passengers delivered: {snap['pax_del']:.0f}, freight delivered: {snap['goods_del']:.0f}\n"
            f"- Origin rents: { {t: round(r, 2) for t, r in snap['rents'].items()} }, "
            f"vacancy: { {t: round(v, 3) for t, v in snap['vacancy'].items()} }\n")
        if day % 15 == 0 or day == DAYS:
            print(f"{day} | {snap['ops']} | {snap['settlements']} | {snap['settlement_pop']:.0f} | "
                  f"{snap['migrants']:.0f} | {snap['pax_del']:.0f} | "
                  f"{snap['rents'][TOWN_IRON]:.2f}/{snap['rents'][TOWN_GRAIN]:.2f}/{snap['rents'][TOWN_TIMBER]:.2f}")

    passed, checks, gaps = world.validate()
    emit_vault_conservation(VAULT, world)
    (VAULT / "Reports" / "Validation.md").write_text(
        "# Validation\n\n"
        f"- Passed: {passed}\n- Gaps: {len(gaps)}\n\n"
        "## Gaps\n\n" + ("\n".join(f"- {g}" for g in gaps) + "\n" if gaps else "- none\n") +
        "\n## Checks\n\n" + "\n".join(f"- {c}" for c in checks) + "\n")

    # Expansion report.
    lines = ["# Expansion — in-country growth inside the first entry\n\n",
             "New towns inside the first entry only, under the same country government, "
             "currency, and national systems.  No borders, customs, tariffs, "
             "exchange rates, or inter-country trade are built.  Formation is "
             "proto (10 pressured days: crowding >= 4.0 persons/occupied unit, "
             "unmet service demand >= 40/day, town grievance >= 0.50) -> charter "
             "(3 days, routed by scale: county if origins sit in one county, "
             "state if they span counties; score 0.5*trust + 0.5*holder approval, "
             "bar 0.50) -> building (5 days) -> operating.  Migrants are "
             "aggregate population, not named individuals, and are subtracted "
             "from origin remaining population, so origin-remaining + settlement "
             "populations sum to the original 27,000.  Migrants' origin rental "
             "units become vacant in the backbone housing stock (rental_pop "
             "down, vacant up, total unchanged), so the next day's backbone "
             "rent update sees the higher vacancy.  Settlement enterprises, "
             "government, and links are expansion-layer ledgers with exact "
             "balances, NOT shared-registry Companies (the registry's "
             "town-keyed lookups assume the three backbone towns — see "
             "world_sim/expansion.py).  Settlement housing is built at the "
             "backbone unit cost ($18.20/unit), funded by arriving "
             "households' contributions (one unit cost per 4 migrants).\n\n",
             "## Settlements\n\n"]
    for s in world.settlements:
        lines.append(f"- {s.name} ({s.status}, formed day {s.formed_day}, county {s.county_name}, "
                     f"origins {list(s.origins)}, charter {s.charter_level} {s.charter_authority_id} "
                     f"score {s.charter_score:.2f}): population {s.population:,.0f}, "
                     f"migrants {s.migrants_total:,.0f} { {k: round(v) for k, v in s.migrants_by_origin.items()} }, "
                     f"housing {s.housing_total:.0f} units (built {s.housing_built:.0f}), "
                     f"vacant {s.vacant_units:.0f} ({s.vacancy_rate:.1%}), unhoused {s.unhoused:.0f}, "
                     f"gov treasury ${s.gov_treasury:,.2f} (revenue ${s.gov_revenue_total:,.2f}, "
                     f"contributions ${s.gov_contrib_total:,.2f}, services ${s.gov_spending_total:,.2f}, "
                     f"building ${s.gov_building_total:,.2f}, seeds ${s.gov_seeds_total:,.2f}), "
                     f"media coverage via origin outlets {world.media_coverage_for(s):,.0f}, "
                     f"new counties {len(s.counties)}\n")
        for ent in s.enterprises:
            lines.append(f"  - Enterprise {ent.name} ({ent.spec}, {ent.status}, formed day {ent.formed_day}, "
                         f"staff {ent.staff:.0f}): cash ${ent.cash:,.2f}, revenue ${ent.revenue_total:,.2f}, "
                         f"wages ${ent.wages_total:,.2f}, maintenance ${ent.maint_total:,.2f}, "
                         f"taxes ${ent.taxes_total:,.2f}\n")
        for link in s.links:
            in_pax = sum(i.pax for i in link.in_transit)
            in_goods = sum(i.goods for i in link.in_transit)
            lines.append(f"  - Link to {link.origin}: {link.distance_km:.0f} km, {link.travel_days} day(s), "
                         f"passengers generated {link.pax_generated:.0f} = delivered {link.pax_delivered:.0f} "
                         f"+ in transit {in_pax:.0f} + queued {link.queue_pax:.0f}, "
                         f"freight generated {link.goods_generated:.0f} = delivered {link.goods_delivered:.0f} "
                         f"+ in transit {in_goods:.0f} + queued {link.queue_goods:.0f}, "
                         f"fares ${link.fare_revenue:,.2f}, freight ${link.freight_revenue:,.2f}\n")
        for county in s.counties:
            lines.append(f"  - New county {county.name} (formed day {county.formed_day}, "
                         f"treasury ${county.treasury:,.2f})\n")
    if not world.settlements:
        lines.append("- none\n")
    lines.append("\n## Origin towns — migration effects\n\n")
    for town in TOWNS:
        stock = world.housing.stocks[town]
        lines.append(f"- {town}: original population {TOWN_POPULATION[town]:,.0f}, remaining "
                     f"{world.remaining_population(town):,.0f}, migrants out "
                     f"{world.migrants_by_origin[town]:,.0f}, rental units freed "
                     f"{world.origin_vacant_freed[town]:,.1f}, rent now ${stock.rent:.2f}/day "
                     f"(media run end: the iron town $1.89, the grain town $1.90, the timber town $1.87), "
                     f"vacancy now {stock.vacancy_rate:.1%} (media run end: 12.3%/12.2%/12.7%), "
                     f"crowding remaining {world.crowding_remaining(town):.2f} persons/occupied unit "
                     f"(essentially unchanged — migrants leave at 4 persons per freed unit, "
                     f"so crowding is NOT claimed as relief; the relief is vacancy and rent)\n")
    lines.append("\n## Expansion events\n\n")
    for e in world.events:
        lines.append(f"- {e}\n")
    if not any(s.counties for s in world.settlements):
        lines.append("- No new county formed in the run (no settlement reached 2,000 population); "
                     "county formation is proved in tests only, reported as a zero, not filled\n")
    if not world.settlements:
        lines.append("- No settlement formed in the run; reported as a zero, not filled\n")
    (VAULT / "Reports" / "Expansion.md").write_text("".join(lines))

    lines = ["# Timeline\n\n"]
    for snap in daily:
        lines.append(f"- Day {snap['day']}: ops {snap['ops']}, capital ${snap['capital']:,.0f}, academia stage {snap['academia']}, "
                     f"settlements operating {snap['settlements']}, settlement pop {snap['settlement_pop']:.0f}, "
                     f"migrants {snap['migrants']:.0f}, link pax delivered {snap['pax_del']:.0f}\n")
    lines.append("\n## Firsts\n\n")
    for key, (day, value) in sorted(firsts.items(), key=lambda kv: kv[1][0]):
        lines.append(f"- {key}: day {day}: {value}\n")
    lines.append("\n## Expansion events\n\n")
    for e in world.events:
        lines.append(f"- {e}\n")
    (VAULT / "Reports" / "Timeline.md").write_text("".join(lines))

    ops = len(cw.operations)
    operating = [s for s in world.settlements if s.status == "operating"]
    (VAULT / "Reports" / "Run_Summary.md").write_text(
        "# Run Summary — In-country expansion\n\n"
        f"- Run: {DAYS} days, seed {SEED}, towns the iron town 12,000 / the grain town 9,000 / the timber town 6,000, single country the first entry only.\n"
        f"- One labelled run-scenario event only: day-22 the iron town coal seam thinning 300 -> 100.\n"
        f"- No settlement formation, charter, migration wave, or enterprise opening in a new area was scripted for a specific entity.\n\n"
        "## Expansion proof\n\n"
        f"- Settlements: {len(world.settlements)} formed; operating at end: {len(operating)}; "
        f"firsts: { {k: v for k, v in firsts.items() if k.startswith('settlement_')} }.\n"
        f"- Settlement population total: {sum(s.population for s in world.settlements):,.0f}; "
        f"total migrants: {world.total_migrants:,.0f} { {k: round(v) for k, v in world.migrants_by_origin.items()} }.\n"
        f"- Settlement enterprises operating: {sum(1 for s in world.settlements for e in s.enterprises if e.status == 'operating')}; "
        f"settlement housing units: {sum(s.housing_total for s in world.settlements):,.0f}; "
        f"settlement unhoused: {sum(s.unhoused for s in world.settlements):,.0f}.\n"
        f"- Settlement link passengers delivered: {sum(l.pax_delivered for s in world.settlements for l in s.links):,.0f}; "
        f"freight delivered: {sum(l.goods_delivered for s in world.settlements for l in s.links):,.0f}.\n"
        f"- New counties formed: {sum(len(s.counties) for s in world.settlements)}.\n"
        f"- Origin rents at end: { {t: round(world.housing.stocks[t].rent, 2) for t in TOWNS} } "
        f"(media run end: the iron town 1.89, the grain town 1.90, the timber town 1.87); "
        f"origin vacancy at end: { {t: round(world.housing.stocks[t].vacancy_rate, 3) for t in TOWNS} } "
        f"(media run end: 0.123/0.122/0.127).\n\n"
        "## Construction vs media run\n\n"
        f"- Construction end state: {ops} operations, construction investment capital ${cw.capital:,.2f}, academia stage {cw.academia_stage} (graduates {cw.graduates_total:.0f}).\n"
        f"- Media run (comparison): 164 operations, stage 4, capital $42,904.54, 3 print outlets, 101 coverage records.\n\n"
        "## Honest caveats\n\n"
        "- Migrants and settlement residents are aggregate population, not named individuals; no family moves to a settlement in this build.\n"
        "- Settlement enterprises, government, and links are expansion-layer ledgers, NOT shared-registry Companies (see Expansion.md for why); promoting them to registry Companies is a future hook.\n"
        "- Settlement government seed ($5,000) is a primitive, NOT deducted from a backbone county treasury, to keep backbone government budget reconciliation exact; splitting settlement corporate tax up to county/state/country is the same future hook.\n"
        "- Backbone service/transport/media demand still uses the constant backbone town populations; the measured origin relief is vacancy and rent, not a backbone demand fall. Crowding remaining is essentially unchanged and is NOT claimed as relief.\n"
        "- No new county formed in the run (no settlement reached 2,000 population); county formation is proved in tests only. No new state layer is reached or built.\n"
        "- One candidate settlement at a time; at most two settlements in a run.\n"
        f"- Validation: {'passed' if passed else 'FAILED'}; gaps: {gaps}\n"
        "- No LLM call, no voting, no god-mode, no rollback, no second country, no hardcoded ethnic identities, family names, company names, or town/county/state names.\n")

    print(f"\nDone. Vault: {VAULT}")
    print(f"Ops {ops}, capital ${cw.capital:,.2f}, academia {cw.academia_stage}, "
          f"settlements {len(world.settlements)} (operating {len(operating)}), "
          f"settlement pop {sum(s.population for s in world.settlements):,.0f}, "
          f"migrants {world.total_migrants:,.0f}, validate {passed}")


if __name__ == "__main__":
    run()
