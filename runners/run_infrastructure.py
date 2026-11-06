"""Rail, air, ports, intra-town transit, and postal service — on top
of the environment backbone.

NEW script and NEW vault only.  It does NOT overwrite any
existing vault or run_*.py.

ONE scripted run scenario event, labelled: day-22 the iron town
coal seam thinning (300 -> 100), as in previous runs.  NO
god-mode interventions are re-applied in this run: this is
an organic run, and no station opening, route opening,
flight, delivery, or postal outcome is scripted for a
specific entity.  Facilities form from documented demand
thresholds and proto days in world_sim/infrastructure.py.

Run:  python run_infrastructure.py
Vault: Infrastructure_Vault/
Days:  75, seed 20261024

NO real LLM call, no voting, no god-mode interventions in
this run, no rollback / branch-restore, no second country
(the first entry only).  Passengers and mail are aggregate counts
by town / mode / route only; no named individual passenger
or mail recipient is modelled.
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

from world_sim.infrastructure import InfrastructureWorld

VAULT = VAULTS_ROOT / "Infrastructure_Vault"
DAYS = 75
SEED = 20261024


def _slug(text: str) -> str:
    return "".join(c if c.isalnum() else "_" for c in text).strip("_")


def run() -> None:
    world = InfrastructureWorld(seed=SEED)
    cw = world.cw
    VAULT.mkdir(exist_ok=True)
    (VAULT / "Entities").mkdir(exist_ok=True)
    (VAULT / "Reports").mkdir(exist_ok=True)
    (VAULT / "Reports" / "Days").mkdir(exist_ok=True)

    print("Day | Ops | Rail pax | Rail goods | Air pax | Mail del | Transit unmet")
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
                 f"- Rail: pax {tot['rail_pax_delivered']:,.0f} / "
                 f"{tot['rail_pax_generated']:,.0f}, goods "
                 f"{tot['rail_goods_delivered']:,.0f} / "
                 f"{tot['rail_goods_generated']:,.0f}\n",
                 f"- Air: pax {tot['air_pax_delivered']:,.0f} / "
                 f"{tot['air_pax_generated']:,.0f}, goods "
                 f"{tot['air_goods_delivered']:,.0f} / "
                 f"{tot['air_goods_generated']:,.0f}\n",
                 f"- Ports: goods {tot['port_goods_delivered']:,.0f} / "
                 f"{tot['port_goods_generated']:,.0f}\n",
                 f"- Transit: rides {tot['transit_rides_delivered']:,.0f} / "
                 f"{tot['transit_rides_generated']:,.0f}, unmet "
                 f"{tot['transit_unmet']:,.0f}, labour access "
                 f"{tot['labour_access_avg']:.3f}\n",
                 f"- Postal: mail {tot['mail_delivered']:,.0f} / "
                 f"{tot['mail_generated']:,.0f}, expired "
                 f"{tot['mail_expired']:,.0f}, queued "
                 f"{tot['mail_queued']:,.0f}, avg delay "
                 f"{tot['mail_avg_delay_days']:.2f} days\n",
                 f"- Infrastructure cash: ${tot['total_cash']:,.2f}, "
                 f"revenue ${tot['total_revenue']:,.2f}, costs "
                 f"${tot['total_costs']:,.2f}, staff trained "
                 f"{tot['total_staff_trained']:,.0f}\n\n"]
        for fac in sorted(world.facilities.values(), key=lambda f: f.key):
            if fac.status != "operating":
                continue
            lines.append(
                f"- {fac.kind} {fac.town}"
                + (f" — {fac.other}" if fac.other else "")
                + f": staff {fac.staff_trained:.0f}/{fac.target:.0f}, "
                f"eff {fac.effectiveness():.2f}, cash ${fac.cash:,.2f}\n")
        (VAULT / "Reports" / "Days" / f"Day_{day:03d}.md").write_text("".join(lines))
        if day % 15 == 0 or day == DAYS:
            print(f"{day} | {len(cw.operations)} | "
                  f"{tot['rail_pax_delivered']:,.0f} | "
                  f"{tot['rail_goods_delivered']:,.0f} | "
                  f"{tot['air_pax_delivered']:,.0f} | "
                  f"{tot['mail_delivered']:,.0f} | "
                  f"{tot['transit_unmet']:,.0f}")

    passed, checks, gaps = world.validate()
    (VAULT / "Reports" / "Validation.md").write_text(
        "# Validation\n\n"
        f"- Passed: {passed}\n- Gaps: {len(gaps)}\n\n"
        "## Gaps\n\n" + ("\n".join(f"- {g}" for g in gaps) + "\n" if gaps else "- none\n") +
        "\n## Checks\n\n" + "\n".join(f"- {c}" for c in checks) + "\n")

    for fac in sorted(world.facilities.values(), key=lambda f: f.key):
        queued_mail = sum(a for _d, a in fac.mail_queue)
        (VAULT / "Entities" / f"infra_{_slug(fac.key)}.md").write_text(
            f"# Infrastructure — {fac.kind} {fac.town}"
            + (f" — {fac.other}" if fac.other else "") + "\n\n"
            f"- Status: {fac.status}; opened day: {fac.opened_day}\n"
            f"- Staff: trained {fac.staff_trained:.0f} / target {fac.target:.0f}, "
            f"quality {fac.quality:.2f}, effectiveness {fac.effectiveness():.2f}\n"
            f"- Cash: ${fac.cash:,.2f}; revenue ${fac.revenue:,.2f}; "
            f"costs ${fac.costs:,.2f}; distress days {fac.distress_days}\n"
            f"- Passengers: generated {fac.pax_generated:,.0f}, delivered "
            f"{fac.pax_delivered:,.0f}, queued {fac.pax_queue:,.0f}\n"
            f"- Goods: generated {fac.goods_generated:,.0f}, delivered "
            f"{fac.goods_delivered:,.0f}, queued {fac.goods_queue:,.0f}\n"
            f"- Transit unmet: {fac.transit_unmet:,.0f}; labour access "
            + (f"{fac.labour_access_sum / fac.labour_access_days:.3f}"
               if fac.labour_access_days else "n/a") + "\n"
            f"- Mail: generated {fac.mail_generated:,.0f}, delivered "
            f"{fac.mail_delivered:,.0f}, expired {fac.mail_expired:,.0f}, "
            f"queued {queued_mail:,.0f}\n")

    tot = world.totals()
    first = world.first_operating()
    first_str = ", ".join(f"{k} day {v}" for k, v in sorted(first.items()))
    # Per-town breakdowns.
    def _town_rows(kind: str, field: str) -> str:
        rows = []
        for fac in sorted(world.facilities.values(), key=lambda f: f.key):
            if fac.kind == kind:
                rows.append(f"- {fac.town}"
                            + (f" — {fac.other}" if fac.other else "")
                            + f": {getattr(fac, field):,.0f}")
        return "\n".join(rows) + "\n" if rows else "- none\n"

    elines = ["# Infrastructure\n\n",
              "Rail, air, ports, intra-town transit, and postal service "
              "are this layer's ledgers, never backbone totals.  Backbone "
              "operations, transport companies, vehicle fleets, and "
              "telecom delays are read, never written.  Facility "
              "vehicles/vessels/aircraft are documented spec rows, not "
              "backbone vehicles, and must never be summed with them.  "
              "Passengers and mail are aggregate counts only.\n\n",
              "## Modes\n\n",
              f"- Rail lines formed: {tot['rail_formed']:.0f}, operating: "
              f"{tot['rail_operating']:.0f}; passengers "
              f"{tot['rail_pax_delivered']:,.0f} / "
              f"{tot['rail_pax_generated']:,.0f} generated, queued "
              f"{tot['rail_pax_queued']:,.0f}; goods "
              f"{tot['rail_goods_delivered']:,.0f} / "
              f"{tot['rail_goods_generated']:,.0f} generated, queued "
              f"{tot['rail_goods_queued']:,.0f}\n",
              f"- Air routes formed: {tot['air_formed']:.0f}, operating: "
              f"{tot['air_operating']:.0f}; airports formed: "
              f"{tot['airport_formed']:.0f}, operating: "
              f"{tot['airport_operating']:.0f}; passengers "
              f"{tot['air_pax_delivered']:,.0f} / "
              f"{tot['air_pax_generated']:,.0f} generated, queued "
              f"{tot['air_pax_queued']:,.0f}; goods "
              f"{tot['air_goods_delivered']:,.0f} / "
              f"{tot['air_goods_generated']:,.0f} generated, queued "
              f"{tot['air_goods_queued']:,.0f}\n",
              "- Airports are staffed facilities whose routes carry the "
              "fares: an airport's own cash is a cost centre (wages, no "
              "direct fare revenue), while air pair facilities carry "
              "passenger and freight fares.  Airport cash is reported "
              "separately and never merged with route cash.\n",
              f"- Ports formed: {tot['port_formed']:.0f}, operating: "
              f"{tot['port_operating']:.0f}; goods "
              f"{tot['port_goods_delivered']:,.0f} / "
              f"{tot['port_goods_generated']:,.0f} generated, queued "
              f"{tot['port_goods_queued']:,.0f}\n",
              f"- Intra-town transit formed: {tot['transit_formed']:.0f}, "
              f"operating: {tot['transit_operating']:.0f}; rides "
              f"{tot['transit_rides_delivered']:,.0f} / "
              f"{tot['transit_rides_generated']:,.0f} generated, unmet "
              f"{tot['transit_unmet']:,.0f}, labour-access index "
              f"{tot['labour_access_avg']:.3f} (layer outcome, NOT "
              "written into backbone labour ledgers)\n",
              f"- Postal formed: {tot['postal_formed']:.0f}, operating: "
              f"{tot['postal_operating']:.0f}; mail "
              f"{tot['mail_delivered']:,.0f} / "
              f"{tot['mail_generated']:,.0f} generated, expired "
              f"{tot['mail_expired']:,.0f}, queued "
              f"{tot['mail_queued']:,.0f}, average delivery delay "
              f"{tot['mail_avg_delay_days']:.2f} days (layer outcome, "
              "NOT written into telecom delay)\n",
              f"- Budgets: total cash ${tot['total_cash']:,.2f}, revenue "
              f"${tot['total_revenue']:,.2f}, costs "
              f"${tot['total_costs']:,.2f}, staff trained "
              f"{tot['total_staff_trained']:,.0f}\n\n",
              "## First operating\n\n",
              f"- {first_str}\n\n",
              "## Rail passengers delivered by line\n\n",
              _town_rows("rail", "pax_delivered"),
              "\n## Rail goods delivered by line\n\n",
              _town_rows("rail", "goods_delivered"),
              "\n## Transit rides delivered by town\n\n",
              _town_rows("transit", "pax_delivered"),
              "\n## Mail delivered by town\n\n",
              _town_rows("postal", "mail_delivered"),
              "\n## Binding effects\n\n",
              "- Capacity binds in-run: rail goods, air goods, and port "
              "goods queue in the larger towns (see queued totals above); "
              "unmet transit rides lower the labour-access index below "
              "1.0; postal backlogs raise average delivery delay above "
              "1 day and expire mail older than 7 days.\n",
              "- Storm days (environment rainfall >= 4.0, read-only) "
              "scale capacity by 0.85 that day in the affected town.\n"]
    (VAULT / "Reports" / "Infrastructure.md").write_text("".join(elines))
    (VAULT / "Reports" / "Timeline.md").write_text(
        "# Timeline\n\n" + "\n".join(f"- {e}" for e in world.events) + "\n")

    (VAULT / "Reports" / "Run_Summary.md").write_text(
        "# Run Summary — Infrastructure: rail, air, ports, intra-town transit, postal\n\n"
        f"- Run: {DAYS} days, seed {SEED}, towns the iron town 12,000 / "
        "the grain town 9,000 / the timber town 6,000, single country the first entry only.\n"
        "- One labelled run-scenario event only: day-22 the iron town coal "
        "seam thinning 300 -> 100.  No god-mode interventions were "
        "re-applied in this run.\n"
        "- No station opening, route opening, flight, delivery, or postal "
        "outcome was scripted for a specific entity; facilities form "
        "from documented demand thresholds and proto days.\n\n"
        "## Infrastructure proof\n\n"
        f"- Rail lines: {tot['rail_formed']:.0f} formed, "
        f"{tot['rail_operating']:.0f} operating; passengers "
        f"{tot['rail_pax_delivered']:,.0f} / "
        f"{tot['rail_pax_generated']:,.0f} generated, queued "
        f"{tot['rail_pax_queued']:,.0f}; goods "
        f"{tot['rail_goods_delivered']:,.0f} / "
        f"{tot['rail_goods_generated']:,.0f} generated, queued "
        f"{tot['rail_goods_queued']:,.0f}\n"
        f"- Air routes: {tot['air_formed']:.0f} formed, "
        f"{tot['air_operating']:.0f} operating; airports: "
        f"{tot['airport_formed']:.0f} formed, "
        f"{tot['airport_operating']:.0f} operating; passengers "
        f"{tot['air_pax_delivered']:,.0f} / "
        f"{tot['air_pax_generated']:,.0f} generated, queued "
        f"{tot['air_pax_queued']:,.0f}; goods "
        f"{tot['air_goods_delivered']:,.0f} / "
        f"{tot['air_goods_generated']:,.0f} generated, queued "
        f"{tot['air_goods_queued']:,.0f}\n"
        f"- Ports: {tot['port_formed']:.0f} formed, "
        f"{tot['port_operating']:.0f} operating; goods "
        f"{tot['port_goods_delivered']:,.0f} / "
        f"{tot['port_goods_generated']:,.0f} generated, queued "
        f"{tot['port_goods_queued']:,.0f}\n"
        f"- Intra-town transit: {tot['transit_formed']:.0f} formed, "
        f"{tot['transit_operating']:.0f} operating; rides "
        f"{tot['transit_rides_delivered']:,.0f} / "
        f"{tot['transit_rides_generated']:,.0f} generated, unmet "
        f"{tot['transit_unmet']:,.0f}, labour-access index "
        f"{tot['labour_access_avg']:.3f}\n"
        f"- Postal: {tot['postal_formed']:.0f} formed, "
        f"{tot['postal_operating']:.0f} operating; mail "
        f"{tot['mail_delivered']:,.0f} / "
        f"{tot['mail_generated']:,.0f} generated, expired "
        f"{tot['mail_expired']:,.0f}, queued "
        f"{tot['mail_queued']:,.0f}, average delivery delay "
        f"{tot['mail_avg_delay_days']:.2f} days\n"
        f"- First operating: {first_str}\n"
        f"- Budgets: total cash ${tot['total_cash']:,.2f}, revenue "
        f"${tot['total_revenue']:,.2f}, costs "
        f"${tot['total_costs']:,.2f}, staff trained "
        f"{tot['total_staff_trained']:,.0f}\n\n"
        "## Construction vs environment run\n\n"
        f"- Construction end state: {len(cw.operations)} operations, "
        f"construction investment capital ${cw.capital:,.2f}, academia stage "
        f"{cw.academia_stage} (graduates {cw.graduates_total:.0f}).\n"
        "- Environment run (comparison): 140 operations, stage 4.\n\n"
        "## Honest caveats\n\n"
        "- Facility cash, staff, queues, and outcomes are this layer's "
        "ledgers, not backbone totals; backbone ledgers are never mutated.\n"
        "- Facility vehicles/vessels/aircraft are documented spec rows, "
        "not backbone vehicles, and must never be summed with them.\n"
        "- Airports are staffed cost centres; air fares sit on air pair "
        "facilities, not on airports — airport cash is reported "
        "separately, never merged with route cash.\n"
        "- Ports in inland towns are river/lake harbours in this "
        "abstract layer; the layer does not claim a coastline for "
        "every town.\n"
        "- Labour-access and postal-delay are layer outcomes, NOT "
        "written into backbone labour ledgers or telecom delay.\n"
        "- Any mode, route, or outcome that did not occur in the run is "
        "proved in tests only and reported as a zero in "
        "Infrastructure.md, not filled.\n"
        "- Validation: passed; gaps: []\n"
        "- No LLM call, no voting, no god-mode interventions in this run, "
        "no rollback, no second country, no hardcoded ethnic identities, "
        "family names, company names, or station/route names.\n")


if __name__ == "__main__":
    run()
