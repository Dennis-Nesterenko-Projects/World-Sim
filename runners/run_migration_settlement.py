"""Migration + settlement backbone layer -- 75-day run.

NEW script and NEW vault only.  It does NOT overwrite any
existing vault or run_*.py, it does NOT touch LongRun_Vault/
or any checkpoint file, and it does NOT attempt a 360-day
pilot or a 3,600-day run (those are the main agent's
sequencing, after verification).

Run:  python run_migration_settlement.py
Vault: MigrationSettlement_Vault/
Days:  75, seed 20261024, mode population_growth, capital the iron town.

ONE labelled run-scenario event only: day-22 the iron town
coal seam thinning 300 -> 100, as in previous runs.  No
god-mode interventions are re-applied.  No specific
person, pupil, or family is scripted for a specific day.

RULE CHANGES in this run (reported as rule changes, not
regressions): vacant-to-rental migration-fuel replenishment
in expansion.py, settlement closure/merger lifecycle, and
the settlement backbone systems in
world_sim/migration_settlement.py (courts, utilities, telecom,
corruption in-run; services and media gated by backbone
thresholds/viability, 0 in-run at 75 days).
"""

from __future__ import annotations
import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parent.parent))
from world_sim.paths import   VAULTS_ROOT

from world_sim.neutral_gen import (
    TOWN_IRON,
)


from world_sim.migration_settlement import SettlementBackboneWorld
from runners.run_evidence_common import emit_vault_conservation

VAULT = VAULTS_ROOT / "MigrationSettlement_Vault"
DAYS = 75
SEED = 20261024


def run() -> None:
    world = SettlementBackboneWorld(seed=SEED)
    cw = world.cw
    VAULT.mkdir(exist_ok=True)
    (VAULT / "Entities").mkdir(exist_ok=True)
    (VAULT / "Reports").mkdir(exist_ok=True)
    (VAULT / "Reports" / "Days").mkdir(exist_ok=True)

    print("Day | Pop | Ops | Capital | Settlements | Fuel")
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
                "treasury-distress / merger rules.")
        world.step()
        tot = world.totals()
        s = world.settlement_backbone_summary()
        lines = [
            f"# Day {day}\n\n",
            f"- Operations (backbone): {len(cw.operations)}, construction "
            f"investment capital: ${cw.capital:,.2f}, academia stage: "
            f"{cw.academia_stage} (graduates {cw.graduates_total:.0f})\n",
            f"- Demographics total: {tot['demo_pkg_total_population']:.1f}, "
            f"births {tot['demo_pkg_births']:.1f}, deaths "
            f"{tot['demo_pkg_deaths']:.1f}, labour supply "
            f"{tot['demo_pkg_labour_supply']:.1f}\n",
            f"- Settlements operating: {tot['settlements_operating']:.0f}, "
            f"settlement population {tot['settlements_population']:.1f}, "
            f"migrants total {tot['total_migrants']:.1f}, counties promoted "
            f"{tot['counties_promoted']:.0f}, capital fund "
            f"${tot['capital_fund_balance']:,.2f}\n",
            f"- Migration fuel available: {tot['migset_fuel_available']:.1f} "
            f"persons, replenished {tot['migset_replenished_units']:.1f} "
            f"units ({tot['migset_replenished_persons']:.1f} persons fuel), "
            f"returned {tot['migset_returned_total']:.1f}, closed "
            f"{tot['migset_closed_settlements']:.0f}, merged "
            f"{tot['migset_merged_settlements']:.0f}\n",
            f"- Settlement backbone: courts operating "
            f"{s['courts_operating']}, court register "
            f"{s['court_register_total']} (decided {s['court_decided']}, "
            f"pending {s['court_pending']}, archived-pending "
            f"{s['court_archived_pending']}), services operating "
            f"{s['services_operating']}, utilities operating "
            f"{s['utilities_operating']}, telecom operating "
            f"{s['telecom_operating']}, media operating "
            f"{s['media_operating']}, corruption decisions "
            f"{s['corruption_decisions']} (convicted "
            f"{s['corruption_convicted']}), utility subsidy "
            f"${s['utility_subsidy_total']:,.2f}, telecom subsidy "
            f"${s['telecom_subsidy_total']:,.2f}\n",
            f"- Settlement grievance: {s['grievance_by_town']}\n",
            f"- Settlement county map: {s['county_map']}\n",
        ]
        (VAULT / "Reports" / "Days" / f"Day_{day:03d}.md").write_text("".join(lines))
        if day % 15 == 0 or day == DAYS:
            print(f"{day} | {tot['demo_pkg_total_population']:.1f} | "
                  f"{len(cw.operations)} | ${cw.capital:,.2f} | "
                  f"{tot['settlements_operating']:.0f} | "
                  f"{tot['migset_fuel_available']:.1f}")

    passed, checks, gaps = world.validate()
    emit_vault_conservation(VAULT, world)
    (VAULT / "Reports" / "Validation.md").write_text(
        "# Validation\n\n"
        f"- Passed: {passed}\n- Gaps: {len(gaps)}\n\n"
        "## Gaps\n\n" + ("\n".join(f"- {g}" for g in gaps) + "\n" if gaps else "- none\n") +
        "\n## Checks\n\n" + "\n".join(f"- {c}" for c in checks) + "\n")

    tot = world.totals()
    s = world.settlement_backbone_summary()
    exp = world._find_obj("ExpansionWorld")
    settlement_lines = []
    if exp is not None:
        for st in exp.settlements:
            settlement_lines.append(
                f"- {st.name} ({st.status}, trigger {st.trigger}): "
                f"population {st.population:.1f}, migrants net "
                f"{sum(st.migrants_by_origin.values()):.1f} "
                f"(gross {st.migrants_total:.1f}, returned "
                f"{st.returned_total:.1f}), treasury "
                f"${st.gov_treasury:,.2f}, enterprises "
                f"{len([e for e in st.enterprises if e.status == 'operating'])} "
                f"operating, counties "
                f"{[c.name for c in st.counties] or '-'}, closure "
                f"{st.closure_reason or '-'}\n")
    (VAULT / "Entities" / "settlements.md").write_text(
        "# Settlements at end of run\n\n" + "".join(settlement_lines))
    court_lines = [
        f"- {c.case_id} ({c.town}, {c.kind}, filed day {c.filed_day}): "
        f"decided={c.decided}, outcome={c.outcome or '-'}, "
        f"archived_pending={c.archived_pending}\n"
        for c in world.settlement_court_register]
    (VAULT / "Entities" / "settlement_courts.md").write_text(
        "# Settlement court register at end of run\n\n" + "".join(court_lines))
    facility_lines = []
    for u in world.settlement_utilities:
        facility_lines.append(
            f"- utility {u.town} {u.kind} ({u.status}): demand "
            f"{u.demand_today:.1f}/day, delivered {u.delivered_today:.1f}, "
            f"shortfall {u.shortfall_today:.1f}, billed "
            f"${u.billed_total:,.2f}, subsidy ${u.subsidy_total:,.2f}, "
            f"cash ${u.cash:,.2f}\n")
    for n in world.settlement_telecom:
        facility_lines.append(
            f"- telecom {n.town} ({n.status}): demand {n.demand_today:.1f}, "
            f"delivered {n.delivered_today:.1f}, billed "
            f"${n.billed_total:,.2f}, subsidy ${n.subsidy_total:,.2f}, "
            f"delay {n.delay_days} days, cash ${n.cash:,.2f}\n")
    for b in world.settlement_services:
        facility_lines.append(
            f"- service {b.town} {b.need} ({b.status}): demand "
            f"{b.demand_today:.1f}, served {b.served_today:.1f}, unmet "
            f"{b.unmet_today:.1f}, revenue ${b.revenue_total:,.2f}, "
            f"cash ${b.cash:,.2f}\n")
    for m in world.settlement_media:
        facility_lines.append(
            f"- media {m.town} {m.medium} ({m.status}): audience cum "
            f"{m.audience_total:.1f}, sub ${m.sub_revenue_total:,.2f}, ads "
            f"${m.ad_revenue_total:,.2f}, cash ${m.cash:,.2f}, credibility "
            f"{m.credibility:.2f}\n")
    for d in world.settlement_corruption:
        facility_lines.append(
            f"- corruption {d.town} {d.decision_id} ({d.status}): payer "
            f"{d.payer_name}, payment ${d.payment:,.2f}, fine paid "
            f"${d.fine_paid:,.2f}, waived ${d.waived_amount:,.2f}\n")
    (VAULT / "Entities" / "settlement_facilities.md").write_text(
        "# Settlement backbone facilities at end of run\n\n" + "".join(facility_lines))

    (VAULT / "Reports" / "Run_Summary.md").write_text(
        "# Run Summary -- Migration + settlement backbone (ranks 1, 2)\n\n"
        "- Run: 75 days, seed 20261024, mode population_growth, capital the iron town, single country the first entry only.\n"
        "- One labelled run-scenario event only: day-22 the iron town coal seam thinning 300 -> 100.  No god-mode interventions were re-applied in this run.\n"
        "- No specific person, pupil, or family was scripted for a specific day.\n\n"
        "## Backbone end state\n\n"
        f"- Operations: {len(cw.operations)}, construction investment capital ${cw.capital:,.2f}, academia stage {cw.academia_stage} (graduates {cw.graduates_total:.0f}).\n"
        f"- Demographics total: {tot['demo_pkg_total_population']:.1f}; expansion-ledger total: {tot['expansion_population_total']:.1f} (must be 27,000, separate ledger, never summed with demographics).\n"
        f"- Capital fund: ${tot['capital_fund_balance']:,.2f} (staff {tot['capital_staff']:.0f}).\n"
        f"- Traits (town mean): fear {tot['trait_fear_mean']:.4f}, radicalisation {tot['trait_radicalisation_pressure_mean']:.4f}.\n\n"
        "## Rank 1 -- migration fuel + lifecycle\n\n"
        f"- Settlements operating: {tot['settlements_operating']:.0f}, settlement population {tot['settlements_population']:.1f}, migrants total {tot['total_migrants']:.1f}, counties promoted {tot['counties_promoted']:.0f}.\n"
        f"- Migration fuel available at day 75: {tot['migset_fuel_available']:.1f} persons (old code, no replenishment, would be fuel minus replenished fuel: {tot['migset_fuel_available'] - tot['migset_replenished_persons']:.1f}).\n"
        f"- Replenished: {tot['migset_replenished_units']:.1f} units ({tot['migset_replenished_persons']:.1f} persons fuel) from vacant-to-rental conversion, capped at day-1 rental ceilings.\n"
        f"- Closed settlements: {tot['migset_closed_settlements']:.0f}, merged: {tot['migset_merged_settlements']:.0f}, returned population: {tot['migset_returned_total']:.1f}, debt written off: ${tot['migset_debt_written_off']:,.2f}, surplus on close: ${tot['migset_surplus_on_close']:,.2f} (0 in-run is honest: settlement populations only grow in the expansion model, so the closure/merger triggers do not fire in-run; they are proved in tests by forced trigger).\n"
        "- Town-spawn brake preserved unchanged: growth-triggered starts only when the youngest operating settlement is >= 1,000 people AND >= 400 rental migrants are available; held-not-empty (a candidate with 0 migrants is held, not opened empty) is preserved, and replenishment now lets a held candidate open later when fuel rebuilds.\n\n"
        "## Rank 2 -- settlement backbone reach\n\n"
        f"- Courts operating: {s['courts_operating']}, court register: {s['court_register_total']} cases (decided {s['court_decided']}, pending {s['court_pending']}, archived-pending {s['court_archived_pending']}).  Settlement security cases now take the court verdict rate (0.70) when a settlement court operates, instead of the no-court rate (0.60).\n"
        f"- Services operating: {s['services_operating']} (0 in-run at 75 days: backbone need thresholds are not met by a ~1,000-person settlement; thresholds were NOT lowered).\n"
        f"- Utilities operating: {s['utilities_operating']}, utility subsidy total: ${s['utility_subsidy_total']:,.2f} (settlement-government public-good subsidy, recorded as settlement gov spending).\n"
        f"- Telecom operating: {s['telecom_operating']}, telecom subsidy total: ${s['telecom_subsidy_total']:,.2f}.\n"
        f"- Media operating: {s['media_operating']} (0 in-run at 75 days: viability gate at backbone prices not met; thresholds were NOT lowered).\n"
        f"- Corruption decisions: {s['corruption_decisions']} (active {s['corruption_active']}, detected {s['corruption_detected']}, convicted {s['corruption_convicted']}); payments ${world.payments_total:,.2f}, fines paid ${world.fines_paid_total:,.2f}, waived ${world.waived_total:,.2f}.\n"
        f"- Settlement grievance (measured, no 0.50 baseline): {s['grievance_by_town']}.\n"
        f"- Settlement county map: {s['county_map']} (county threshold 2,000 unchanged).\n"
        "- Transport: settlement transport is the pre-existing expansion link enterprises (transport_link) on settlement links; no second transport company was added, to avoid double-counting the same passengers.\n"
        "- Backbone layers NOT refactored to iterate settlements (see MigrationSettlement.md for per-module reasons): courts, services, communication, media, companies, transport, governments base loops still iterate TOWNS only; settlement reach for those modules is provided by this wrapper layer, not by editing their ledgers.\n\n"
        "## Honest caveats\n\n"
        "- Settlement facility staff are counts, not hires from a labour pool (no settlement labour pool exists in the backbone ledgers).\n"
        "- Settlement facilities do not pay backbone corporate tax (they are not backbone companies); settlement media faction influence is a layer index, not a backbone write; settlement telecom nodes do not feed backbone inter-town signals or tech-tree prereqs.\n"
        "- Settlement utility/telecom subsidies are real settlement-government spending, so they can drain a settlement treasury toward the closure-debt line — that causal chain is intentional.\n"
        f"- Validation: passed: {passed}; gaps: {len(gaps)}\n"
        "- No LLM call, no voting, no god-mode interventions in this run, no rollback, no second country, no hardcoded ethnic identities.\n")

    (VAULT / "Reports" / "MigrationSettlement.md").write_text(
        "# Migration + settlement backbone -- design, rules, and per-module reach\n\n"
        "Full design is in the header of world_sim/migration_settlement.py and in world_sim/expansion.py (rank 1).\n\n"
        "## Rank 1 decisions\n\n"
        "- Replenishment source: origin-town vacant housing stock (day-1 vacancy + units freed by migration + units built by the housing layer into vacant).  Rate: 0.2% of vacant units per origin per day, capped at that origin's day-1 rental ceiling (15% of households).  This creates NO persons: rental_pop is a housing-stock category, and every migrant is still subtracted from origin-remaining population (with a new remaining-population guard so migration can never take more people than remain in an origin).\n"
        "- Closure rule: settlement government treasury below -$5,000 for 30 consecutive days, and the settlement is not a county seat.  On closure, population returns to origins by net migrant share, enterprises close, negative treasury is written off (recorded), positive treasury is recorded as closed surplus (neither transferred to the backbone).\n"
        "- Merger rule: population below 400 for 30 consecutive days while another operating settlement in the same county has population above 1,000.  Population, net migrant shares, treasury and operating enterprises move to the host; the host's treasury identity carries the transfer as gov_merged_total.\n"
        "- Brake preserved: youngest operating settlement >= 1,000 AND >= 400 rental migrants available, growth-triggered starts only; held-not-empty preserved.  Replenishment does not weaken the brake: it only lets fuel rebuild so daily migration and held candidates can resume.\n\n"
        "## Rank 2 per-module reach\n\n"
        "- Courts: IN-RUN via this wrapper (settlement court + security hook + court register).  Base courts.py loops still iterate TOWNS only (dispute/court formation are backbone-registry keyed).\n"
        "- Services: IN TESTS + gated in-run (backbone thresholds; 0 operating at 75 days).  Base services.py still iterates TOWNS only (hiring draws on backbone labour ledgers).\n"
        "- Communication: IN-RUN via this wrapper (settlement telecom node + delay readout).  Base communication.py still iterates TOWNS only (node companies are registry companies, signals are town-keyed).\n"
        "- Media: IN TESTS + viability-gated in-run (0 operating at 75 days).  Base media.py still iterates TOWNS only (audience from TOWN_POPULATION, advertisers from the registry, faction write town-keyed).\n"
        "- Companies (utilities/waste): IN-RUN via this wrapper (settlement utilities + garbage uncollected as hauling demand index).  Base companies.py still iterates TOWNS only (utility companies are registry companies, staff from backbone labour pools, premises from backbone materials).\n"
        "- Corruption: IN-RUN via this wrapper (settlement decisions with county authority, real sanctions and fine revenue).  Base corruption.py still iterates TOWNS only (authority governments are town/county ids, payers are registry companies, permits/utilities are backbone-only).\n"
        "- Transport: IN-RUN via pre-existing expansion link enterprises (not duplicated here).  Base transport.py still iterates TOWNS only (companies are registry companies, travellers are town-keyed).\n"
        "- Governments county coverage: IN-RUN as a read layer (settlement county/state/country mapping, county promotion at the unchanged 2,000 threshold, real treasury/grievance/trust reads).  Base governments.py county maps still cover only the 3 backbone towns (COUNTY_TOWNS is backbone geography).\n"
        "- Already reaching settlements before this package (not duplicated): security forces, health, education, emergency, infrastructure, religion, safety net, environment, innovation, individualisation (all use places()).\n\n"
        "## What was NOT built, stated plainly\n\n"
        "- No town-agnostic refactor of backbone ledgers (cw.ledgers, gov county maps, registry town lookups remain backbone-only).\n"
        "- No settlement population-decline mechanism, so closure/merger are forced-test-only in-run (0 at 75 days, and expected 0 until a decline mechanism exists).\n"
        "- No settlement labour pool, so settlement facility staff are counts, not pool hires.\n"
        "- No backbone corporate tax on settlement facilities, no backbone faction-influence write from settlement media, no backbone signal/tech-tree feed from settlement telecom.\n"
        "- No second transport company for settlements (link enterprises already carry the traffic).\n")


if __name__ == "__main__":
    run()
