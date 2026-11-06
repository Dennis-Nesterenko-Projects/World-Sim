"""Individualisation — pop landlords, tenants, individual travellers.

NEW script and NEW vault only.  It does NOT overwrite any
existing vault or run_*.py.

ONE scripted run scenario event, labelled: day-22 the iron town
coal seam thinning (300 -> 100), as in previous runs.  NO
god-mode interventions are re-applied in this run: this is
an organic run, and no landlord purchase, traveller trip,
tenant move, or individual outcome is scripted for a
specific entity.  Pop landlords form from a documented
population target, travellers generate from a documented
md5 rule per town pair per day, and tenants move out when
their documented tenancy duration ends.

Run:  python run_individualisation.py
Vault: Individualisation_Vault/
Days:  75, seed 20261024

NO real LLM call, no voting, no god-mode interventions in
this run, no rollback / branch-restore, no second country
(the first entry only).  No real person, family, or company name
is used as if it were simulated; landlords, tenants, and
travellers are identified by town and generated id only.
"""

from __future__ import annotations
import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parent.parent))
from world_sim.paths import EVIDENCE_ROOT, REPO_ROOT, RUNS_ROOT, VAULTS_ROOT

from world_sim.neutral_gen import (
    TOWN_IRON,
)

from pathlib import Path

from world_sim.individualisation import PURPOSES, IndividualisationWorld

VAULT = VAULTS_ROOT / "Individualisation_Vault"
DAYS = 75
SEED = 20261024


def _slug(text: str) -> str:
    return "".join(c if c.isalnum() else "_" for c in text).strip("_")


def run() -> None:
    world = IndividualisationWorld(seed=SEED)
    cw = world.cw
    VAULT.mkdir(exist_ok=True)
    (VAULT / "Entities").mkdir(exist_ok=True)
    (VAULT / "Reports").mkdir(exist_ok=True)
    (VAULT / "Reports" / "Days").mkdir(exist_ok=True)

    print("Day | Ops | Landlords | Tenants active | Travellers delivered")
    for day in range(1, DAYS + 1):
        if day == 22:
            try:
                world.cw.towns[TOWN_IRON].resources["coal"] = 100
            except Exception as exc:
                world.events.append(
                    f"Day {day}: labelled coal event skipped: {exc}")
            world.events.append(
                "Day 22: SCRIPTED RUN SCENARIO (labelled, not an LLM "
                "decision): the iron town coal potential 300 -> 100/day. "
                "No closure is scripted; closures follow from the "
                "starvation rule.")
        world.step()
        tot = world.totals()
        lines = [f"# Day {day}\n\n",
                 f"- Operations (backbone, organic): {len(cw.operations)}, "
                 f"construction investment capital: ${cw.capital:,.2f}, "
                 f"academia stage: {cw.academia_stage} (graduates "
                 f"{cw.graduates_total:.0f})\n",
                 f"- Pop landlords operating: {tot['landlords_operating']:.0f}, "
                 f"tenants active: {tot['tenants_active']:.0f}\n",
                 f"- Individual travellers: generated "
                 f"{tot['travellers_generated']:.0f}, delivered "
                 f"{tot['travellers_delivered']:.0f}, in transit "
                 f"{tot['travellers_in_transit']:.0f}, queued "
                 f"{tot['travellers_queued']:.0f}, cancelled "
                 f"{tot['travellers_cancelled']:.0f}\n\n"]
        for town in sorted(world.service_index_by_town):
            lines.append(
                f"- {town}: service index (layer) "
                f"{world.service_index_by_town[town]:.3f} (baseline 1.0); "
                f"layer vacant units "
                f"{world.vacant_layer_by_town.get(town, 0.0):.2f}\n")
        (VAULT / "Reports" / "Days" / f"Day_{day:03d}.md").write_text("".join(lines))
        if day % 15 == 0 or day == DAYS:
            print(f"{day} | {len(cw.operations)} | "
                  f"{tot['landlords_operating']:.0f} | "
                  f"{tot['tenants_active']:.0f} | "
                  f"{tot['travellers_delivered']:.0f}")

    passed, checks, gaps = world.validate()
    (VAULT / "Reports" / "Validation.md").write_text(
        "# Validation\n\n"
        f"- Passed: {passed}\n- Gaps: {len(gaps)}\n\n"
        "## Gaps\n\n" + ("\n".join(f"- {g}" for g in gaps) + "\n" if gaps else "- none\n") +
        "\n## Checks\n\n" + "\n".join(f"- {c}" for c in checks) + "\n")

    tot = world.totals()
    for landlord in sorted(world.landlords.values(),
                           key=lambda l: (l.town, l.landlord_id)):
        (VAULT / "Entities" / f"landlord_{_slug(landlord.landlord_id)}.md").write_text(
            f"# Pop landlord — {landlord.town} ({landlord.landlord_id})\n\n"
            f"- Status: {landlord.status}; formed day {landlord.formed_day}; "
            f"sold day {landlord.sold_day}\n"
            f"- Unit: {landlord.unit_id}; purchase ${landlord.purchase_price:,.2f}; "
            f"down payment ${landlord.down_payment:,.2f}\n"
            f"- Mortgage initial ${landlord.mortgage_initial:,.2f}; balance "
            f"${landlord.mortgage_balance:,.2f}; rate {landlord.mortgage_rate:.4f}; "
            f"paid ${landlord.mortgage_paid_total:,.2f}\n"
            f"- Rent total ${landlord.rent_total:,.2f}; personal rent tax "
            f"${landlord.tax_total:,.2f}; maintenance "
            f"${landlord.maintenance_total:,.2f}; cash ${landlord.cash:,.2f}\n"
            f"- Vacant days: {landlord.vacant_days}; distress days: "
            f"{landlord.distress_days}; tenant: {landlord.tenant_id}\n")
    for tenant in sorted(world.tenants.values(), key=lambda t: t.tenant_id):
        (VAULT / "Entities" / f"tenant_{_slug(tenant.tenant_id)}.md").write_text(
            f"# Tenant — {tenant.town} ({tenant.tenant_id})\n\n"
            f"- Landlord: {tenant.landlord_id}; status: {tenant.status}\n"
            f"- Started day {tenant.started_day}; moved day {tenant.moved_day}; "
            f"duration {tenant.duration_days} days; tenancy days "
            f"{tenant.tenancy_days}\n"
            f"- Rent paid total: ${tenant.rent_paid_total:,.2f}\n")
    for traveller in sorted(world.travellers.values(), key=lambda t: t.traveller_id):
        (VAULT / "Entities" / f"traveller_{_slug(traveller.traveller_id)}.md").write_text(
            f"# Traveller — {traveller.origin} -> {traveller.destination} "
            f"({traveller.traveller_id})\n\n"
            f"- Purpose: {traveller.purpose}; status: {traveller.status}\n"
            f"- Generated day {traveller.generated_day}; departure day "
            f"{traveller.departure_day}; arrival day {traveller.arrival_day}; "
            f"delivered day {traveller.delivered_day}; travel days "
            f"{traveller.travel_days}\n")

    first_landlord = {}
    for landlord in sorted(world.landlords.values(),
                           key=lambda l: (l.formed_day or 999, l.landlord_id)):
        if landlord.town not in first_landlord:
            first_landlord[landlord.town] = landlord.formed_day
    first_delivered = {}
    for traveller in sorted(world.travellers.values(),
                            key=lambda t: (t.delivered_day or 999, t.traveller_id)):
        if traveller.status == "delivered":
            key = (traveller.origin, traveller.destination)
            if key not in first_delivered:
                first_delivered[key] = traveller.delivered_day
    landlords_by_town = {}
    tenants_by_town = {}
    for town in world.places():
        landlords_by_town[town] = sum(
            1 for l in world.operating_landlords() if l.town == town)
        tenants_by_town[town] = sum(
            1 for t in world.tenants.values()
            if t.town == town and t.status == "active")
    delivered_by_pair = {}
    for traveller in world.travellers.values():
        if traveller.status == "delivered":
            key = f"{traveller.origin} -> {traveller.destination}"
            delivered_by_pair[key] = delivered_by_pair.get(key, 0) + 1

    elines = ["# Individualisation\n\n",
              "Pop landlords, tenants, and individual travellers are "
              "this layer's ledgers, never backbone totals.  Backbone "
              "population is read, never written.  Individual "
              "travellers are never summed with backbone transport "
              "passengers; pop landlords are never summed with family "
              "landlords or landlord companies; tenants are never "
              "summed with aggregate pop households.  No real person, "
              "family, or company name is used as if it were "
              "simulated.\n\n",
              "## Pop landlords\n\n",
              f"- Formed: {tot['landlords_formed']:.0f}; operating at end: "
              f"{tot['landlords_operating']:.0f}; sold: "
              f"{tot['landlords_sold']:.0f}\n",
              "".join(f"- First pop landlord in {town}: day {day}\n"
                      for town, day in sorted(first_landlord.items())),
              f"- Landlords by town (operating): "
              + ", ".join(f"{t} {v:.0f}" for t, v in sorted(landlords_by_town.items())) + "\n",
              f"- Rent total: ${tot['landlord_rent_total']:,.2f}; personal "
              f"rent tax total (15%, NOT corporate 21%): "
              f"${tot['landlord_tax_total']:,.2f}\n",
              f"- Mortgage paid total: ${tot['landlord_mortgage_paid']:,.2f}; "
              f"mortgage balance at end: "
              f"${tot['landlord_mortgage_balance']:,.2f} (the iron town only; "
              f"other towns pay cash, mortgage $0.00)\n",
              f"- Landlord cash (operating): ${tot['landlord_cash_total']:,.2f}\n",
              f"- Vacant landlord days: {tot['landlord_vacant_days']:.0f}\n",
              "- Formation rule: target max(1, population // 4000) per town, "
              "at most one new landlord per town per day; purchase $500.00, "
              "seed $1,000.00, rent $1.90/day, maintenance $0.10/day, "
              "personal rent tax 15%.\n",
              "\n## Tenants (third pool)\n\n",
              f"- Tenants total: {tot['tenants_total']:.0f}; active at end: "
              f"{tot['tenants_active']:.0f}; moved: {tot['tenants_moved']:.0f}\n",
              f"- Tenants by town (active): "
              + ", ".join(f"{t} {v:.0f}" for t, v in sorted(tenants_by_town.items())) + "\n",
              f"- Tenant rent paid total: ${tot['tenant_rent_total']:,.2f} "
              f"(one flow with landlord rent, never two incomes)\n",
              "- Tenancy duration: 30 + int(30 * md5_offset(tenant id)) days "
              "(30-59), a compressed sim term, not a real tenancy length; "
              "a moved-out unit is vacant until a new tenant arrives, and "
              "a vacant day earns $0.00 rent.\n",
              "\n## Individual travellers\n\n",
              f"- Generated: {tot['travellers_generated']:.0f}; delivered: "
              f"{tot['travellers_delivered']:.0f}; in transit: "
              f"{tot['travellers_in_transit']:.0f}; queued: "
              f"{tot['travellers_queued']:.0f}; cancelled: "
              f"{tot['travellers_cancelled']:.0f}\n",
              "".join(f"- Delivered {origin} -> {destination}: {day} "
                      f"(first delivery day)\n"
                      for (origin, destination), day in sorted(first_delivered.items())),
              f"- Delivered by pair: "
              + ", ".join(f"{k} {v}" for k, v in sorted(delivered_by_pair.items())) + "\n",
              "".join(f"- Purpose {purpose}: {tot[f'travellers_{purpose}']:.0f}\n"
                      for purpose in PURPOSES),
              "- Generation rule: per pair per day, in BOTH directions, "
              "md5_offset(origin:destination:day) "
              "< 0.20 -> 2 travellers, < 0.70 -> 1, otherwise 0; departures "
              "capped at 1 per pair per day (one vehicle slot), FIFO; "
              "queued more than 7 days -> cancelled.  Distances: "
              "the iron town-the grain town 120 km, the iron town-the timber town 180 km, "
              "the grain town-the timber town 90 km, other pairs 90 km proxy; travel "
              "time ceil(distance / 60) days at van speed 60 km/day.\n",
              "\n## Binding effects (layer indices, never backbone writes)\n\n",
              "- Layer vacant units per town = max(0, (population * 0.27) "
              "* 0.124 - rented pop landlord units); each operating pop "
              "landlord unit lowers layer vacancy by one.\n",
              "".join(f"- {town}: layer vacant units "
                      f"{world.vacant_layer_by_town.get(town, 0.0):.2f}\n"
                      for town in sorted(world.vacant_layer_by_town)),
              "- Layer destination service-demand index per town = 1.0 + "
              "min(0.20, 0.005 * individual-traveller arrivals in town); "
              "this is distinct from the backbone transport visitor "
              "factor and is NEVER added to it.\n",
              "".join(f"- {town}: service index "
                      f"{world.service_index_by_town.get(town, 1.0):.3f}\n"
                      for town in sorted(world.service_index_by_town)),
              ]
    (VAULT / "Reports" / "Individualisation.md").write_text("".join(elines))

    (VAULT / "Reports" / "Timeline.md").write_text(
        "# Timeline\n\n" + "\n".join(f"- {e}" for e in world.events) + "\n")

    (VAULT / "Reports" / "Run_Summary.md").write_text(
        "# Run Summary — Individualisation\n\n"
        f"- Run: {DAYS} days, seed {SEED}, towns the iron town 12,000 / "
        f"the grain town 9,000 / the timber town 6,000, single country the first entry only.\n"
        "- One labelled run-scenario event only: day-22 the iron town coal "
        "seam thinning 300 -> 100.  No god-mode interventions were "
        "re-applied in this run.\n"
        "- No landlord purchase, traveller trip, tenant move, or "
        "individual outcome was scripted for a specific entity.\n\n"
        "## Individualisation proof\n\n"
        f"- Pop landlords: {tot['landlords_formed']:.0f} formed; operating "
        f"at end: {tot['landlords_operating']:.0f}; sold: "
        f"{tot['landlords_sold']:.0f}\n"
        + "".join(f"- First pop landlord in {town}: day {day}\n"
                  for town, day in sorted(first_landlord.items()))
        + f"- Landlords by town (operating): "
        + ", ".join(f"{t} {v:.0f}" for t, v in sorted(landlords_by_town.items())) + "\n"
        + f"- Pop landlord rent total: ${tot['landlord_rent_total']:,.2f}; "
        f"personal rent tax total: ${tot['landlord_tax_total']:,.2f}; "
        f"mortgage paid: ${tot['landlord_mortgage_paid']:,.2f}; mortgage "
        f"balance: ${tot['landlord_mortgage_balance']:,.2f}\n"
        + f"- Tenants: {tot['tenants_total']:.0f} total; active at end: "
        f"{tot['tenants_active']:.0f}; moved: {tot['tenants_moved']:.0f}; "
        f"tenant rent paid: ${tot['tenant_rent_total']:,.2f}; vacant "
        f"landlord days: {tot['landlord_vacant_days']:.0f}\n"
        + f"- Individual travellers: generated {tot['travellers_generated']:.0f}; "
        f"delivered {tot['travellers_delivered']:.0f}; in transit "
        f"{tot['travellers_in_transit']:.0f}; queued "
        f"{tot['travellers_queued']:.0f}; cancelled "
        f"{tot['travellers_cancelled']:.0f}\n"
        + "".join(f"- First delivery {origin} -> {destination}: day {day}\n"
                  for (origin, destination), day in sorted(first_delivered.items()))
        + f"- Delivered by pair: "
        + ", ".join(f"{k} {v}" for k, v in sorted(delivered_by_pair.items())) + "\n"
        + "".join(f"- Purpose {purpose}: {tot[f'travellers_{purpose}']:.0f}\n"
                  for purpose in PURPOSES)
        + "\n## Construction vs innovation run\n\n"
        f"- Construction end state: {len(cw.operations)} operations, "
        f"construction investment capital ${cw.capital:,.2f}, academia "
        f"stage {cw.academia_stage} (graduates {cw.graduates_total:.0f}).\n"
        "- Innovation run (comparison): 140 operations, stage 4.\n\n"
        "## Honest caveats\n\n"
        "- Pop landlord cash, rent, tax, mortgages, tenant records, "
        "traveller records, and the three layer indices are this "
        "layer's ledgers, not backbone totals; backbone ledgers are "
        "never mutated.\n"
        "- Individual travellers are never summed with backbone "
        "transport passengers; pop landlords are never summed with "
        "family landlords or landlord companies; tenants are never "
        "summed with aggregate pop households.\n"
        "- Any landlord, traveller, tenant, or outcome that did not "
        "occur in the run is proved in tests only and reported as a "
        "zero in Individualisation.md, not filled.\n"
        "- Landlord sale is proved in tests only if sold is 0 in the "
        "run (every landlord nets positive daily in-run).\n"
        "- Tenancy durations (30-59 days) are compressed sim terms, "
        "not real tenancy lengths.\n"
        f"- Validation: passed: {passed}; gaps: {len(gaps)}\n"
        "- No LLM call, no voting, no god-mode interventions in this "
        "run, no rollback, no second country, no hardcoded ethnic "
        "identities, family names, company names, or individual names.\n")

    print(f"Validation: passed={passed}, gaps={len(gaps)}")


if __name__ == "__main__":
    run()
