"""Religion and culture institutions — emergent congregations and
cultural organisations, events, cohesion/grievance/trust indices.

NEW script and NEW vault only.  It does NOT overwrite any
existing vault or run_*.py.

ONE scripted run scenario event, labelled: day-22 the iron town
coal seam thinning (300 -> 100), as in previous runs.  NO
god-mode interventions are re-applied in this run: this is
an organic run, and no congregation forming, festival,
schism, conversion, or religious outcome is scripted
for a specific entity.  Congregations and organisations
form from documented conditions (population, town
grievance, unmet school need), grow, split, merge, or
dissolve from documented rules in world_sim/religion.py.

Run:  python run_religion.py
Vault: Religion_Vault/
Days:  75, seed 20261024

NO real LLM call, no voting, no god-mode interventions in
this run, no rollback / branch-restore, no second country
(the first entry only).  No real religion, culture, or festival
name is used as if it were simulated; kinds are only
"religious" and "cultural".  Members and leaders are
aggregate counts by town, never named individuals.
"""

from __future__ import annotations
import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parent.parent))
from runners.run_evidence_common import _slug
from world_sim.paths import   VAULTS_ROOT

from world_sim.neutral_gen import (
    TOWN_IRON,
)


from world_sim.religion import FORMATION_DEMAND_THRESHOLD, ReligionCultureWorld
from runners.run_evidence_common import emit_vault_conservation

VAULT = VAULTS_ROOT / "Religion_Vault"
DAYS = 75
SEED = 20261024


def run() -> None:
    world = ReligionCultureWorld(seed=SEED)
    cw = world.cw
    VAULT.mkdir(exist_ok=True)
    (VAULT / "Entities").mkdir(exist_ok=True)
    (VAULT / "Reports").mkdir(exist_ok=True)
    (VAULT / "Reports" / "Days").mkdir(exist_ok=True)

    print("Day | Ops | Orgs | Members | Events | Splits | Merges")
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
                 
                 f"academia stage: {cw.academia_stage} (graduates "
                 f"{cw.graduates_total:.0f})\n",
                 f"- Organisations operating: {tot['orgs_operating']:.0f}, "
                 f"members: {tot['members_total']:,.0f}\n",
                 f"- Events cumulative: {tot['events_total']:.0f}, "
                 f"splits: {tot['splits']:.0f}, merges: "
                 f"{tot['merges']:.0f}, dissolutions: "
                 f"{tot['dissolutions']:.0f}\n\n"]
        for town in sorted(world.cohesion_by_town):
            lines.append(
                f"- {town}: cohesion {world.cohesion_by_town[town]:.3f}, "
                f"grievance (layer) "
                f"{world.grievance_layer_by_town[town]:.3f} "
                f"(backbone "
                f"{world.grievance_backbone_by_town[town]:.3f}), trust "
                f"(layer) {world.trust_layer_by_town[town]:.3f}\n")
        (VAULT / "Reports" / "Days" / f"Day_{day:03d}.md").write_text("".join(lines))
        if day % 15 == 0 or day == DAYS:
            print(f"{day} | {len(cw.operations)} | "
                  f"{tot['orgs_operating']:.0f} | "
                  f"{tot['members_total']:,.0f} | "
                  f"{tot['events_total']:.0f} | {tot['splits']:.0f} | "
                  f"{tot['merges']:.0f}")

    passed, checks, gaps = world.validate()
    emit_vault_conservation(VAULT, world)
    (VAULT / "Reports" / "Validation.md").write_text(
        "# Validation\n\n"
        f"- Passed: {passed}\n- Gaps: {len(gaps)}\n\n"
        "## Gaps\n\n" + ("\n".join(f"- {g}" for g in gaps) + "\n" if gaps else "- none\n") +
        "\n## Checks\n\n" + "\n".join(f"- {c}" for c in checks) + "\n")

    tot = world.totals()
    # L4 runner rider, found on the way: this runner didn't run
    # at all on the parent, because it read cw.capital and the
    # capital pool was replaced lanes ago. The figure is gone
    # rather than printed as a fake zero; there's no single
    # construction capital to report any more.
    # Formation prose comes from this run's own
    # records. The old text hardcoded demand ~19.1 for a named
    # settlement and a 0.50 grievance fallback that D8 deleted
    # (measured demand far lower, fallback 0.0 flagged), so it
    # printed false numbers to a human reader.
    demand_by_place = {t: world._formation_demand(t)
                       for t in world.places()}
    orgs_by_place = {t: sum(1 for o in world.orgs.values() if o.town == t)
                     for t in world.places()}
    formation_lines = "".join(
        f"- {t}: formation demand {demand_by_place[t]:.3f} against "
        f"threshold {FORMATION_DEMAND_THRESHOLD:.0f}, organisations "
        f"formed in this run {orgs_by_place[t]}\n"
        for t in sorted(demand_by_place))
    fallback_towns = list(getattr(world, "grievance_fallback_towns", []) or [])
    fallback_note = (
        "the grievance fallback is 0.0 with a flag (D8), never a "
        "silent 0.50; this run "
        + (f"used it for {', '.join(sorted(fallback_towns))}"
           if fallback_towns else "did not use it for any place"))
    formed_records = [c for c in world.changes if c.change == "formed"]
    # Entities: one file per organisation, plus changes and events.
    for org in sorted(world.orgs.values(),
                      key=lambda o: (o.town, o.kind, o.org_id)):
        (VAULT / "Entities" / f"org_{_slug(org.org_id)}.md").write_text(
            f"# Organisation — {org.kind} in {org.town} ({org.org_id})\n\n"
            f"- Status: {org.status}; formed day {org.formed_day}; "
            f"operating day {org.operating_day}\n"
            f"- Capacity: {org.capacity:.0f}; members: {org.members:.0f} "
            f"(cumulative growth {org.members_cum:.0f})\n"
            f"- Leaders trained: {org.leaders_trained:.0f} (target "
            f"{org.leaders_target:.0f}, graduates "
            f"{org.leaders_graduates}, effectiveness "
            f"{org.leader_effectiveness():.3f})\n"
            f"- Cash: ${org.cash:,.2f} (seed ${org.seed:,.2f}, donations "
            f"${org.donations_total:,.2f}, event donations "
            f"${org.event_donations_total:,.2f}, merge-in "
            f"${org.merge_in_total:,.2f}, wages "
            f"${org.wages_total:,.2f}, maintenance "
            f"${org.maint_total:,.2f}, split-out "
            f"${org.split_out_total:,.2f})\n"
            f"- Events held: {org.events_count}; distress days: "
            f"{org.distress_days}\n"
            + (f"- Split from: {org.split_from}\n" if org.split_from else ""))
    (VAULT / "Entities" / "changes.md").write_text(
        "# Formations, splits, merges, dissolutions\n\n"
        + ("".join(
            f"- Day {c.day}: {c.change} {c.kind} in {c.town} "
            f"({c.org_id}): {c.detail}\n" for c in world.changes)
           if world.changes else "- none\n"))
    (VAULT / "Entities" / "events.md").write_text(
        "# Events\n\n"
        + ("".join(
            f"- Day {e.day}: {e.event_type} ({e.kind}) in {e.town}, "
            f"attendance {e.attendance:.0f}, donations "
            f"${e.donations:,.2f}\n" for e in world.rel_events)
           if world.rel_events else "- none\n"))

    first_operating = {}
    for org in sorted(world.orgs.values(),
                      key=lambda o: (o.operating_day or 999, o.org_id)):
        key = (org.town, org.kind)
        if key not in first_operating and org.operating_day is not None:
            first_operating[key] = org.operating_day
    members_by_town = {}
    for town in world.places():
        members_by_town[town] = sum(
            o.members for o in world.operating() if o.town == town)
    elines = ["# Religion and culture institutions\n\n",
              "Congregations and cultural organisations are this "
              "layer's ledgers, never backbone totals.  Backbone "
              "grievance, population, and school unplaced counts "
              "are read, never written.  Members and leaders are "
              "aggregate counts by town, never named individuals.  "
              "No real religion, culture, or festival name is used "
              "as if it were simulated.\n\n",
              "## Organisations\n\n",
              f"- Formed: {tot['formations']:.0f}; operating at end: "
              f"{tot['orgs_operating']:.0f}; closed: "
              f"{tot['orgs_closed']:.0f}; merged away: "
              f"{tot['orgs_merged']:.0f}\n",
              f"- Religious operating: {tot['religious_operating']:.0f}, "
              f"members {tot['religious_members']:,.0f}; cultural "
              f"operating: {tot['cultural_operating']:.0f}, members "
              f"{tot['cultural_members']:,.0f}\n",
              "".join(
                  f"- First operating {kind} in {town}: day {day}\n"
                  for (town, kind), day in sorted(first_operating.items())),
              f"- Members by town: "
              + ", ".join(f"{t} {v:,.0f}" for t, v in sorted(members_by_town.items())) + "\n",
              f"- Leaders trained (operating): {tot['leaders_total']:,.0f}; "
              f"leader graduates (all): {tot['leaders_graduates']:.0f}\n",
              f"- Cash (operating): ${tot['cash_total']:,.2f}; donations "
              f"${tot['donations_total']:,.2f}; event donations "
              f"${tot['event_donations_total']:,.2f}\n",
              "\n## Events\n\n",
              f"- Events total: {tot['events_total']:.0f} (religious "
              f"{tot['religious_events']:.0f}, cultural "
              f"{tot['cultural_events']:.0f}); attendance total "
              f"{tot['event_attendance_total']:,.0f}\n",
              "- Events are held every 15 days by each operating "
              "organisation: attendance is 50% of members, "
              "donations $0.10 per attendee.\n",
              "\n## Emergence and change\n\n",
              f"- Splits: {tot['splits']:.0f}; merges: {tot['merges']:.0f}; "
              f"dissolutions: {tot['dissolutions']:.0f}\n",
              "- Split rule: members >= 200 and >= 90% of capacity, "
              "then the organisation halves (members, cash, "
              "leaders) and a second operating organisation with "
              "its own premises at the parent's capacity is "
              "created with the split half as its seed, so both "
              "halves sit at ~45% of capacity and do not re-split "
              "immediately.\n",
              "- Merge rule: two operating organisations of the "
              "same kind in the same town, both below 20% of "
              "capacity, merge into the first (members capped at "
              "capacity, cash recorded as merge-in).\n",
              "- Dissolution rule: 10 consecutive days of negative "
              "cash closes an organisation.\n",
              "\n## Binding effects (layer indices)\n\n",
              "- Cohesion = 0.50 + 0.30*member_share + "
              "0.05*min(1, events/10); grievance (layer) = backbone "
              "grievance - 0.05*member_share - 0.002*events; trust "
              "(layer) = 0.60 + 0.03*member_share + 0.001*events, "
              "where member_share is town members / population.\n",
              "".join(
                  f"- {town}: cohesion "
                  f"{world.cohesion_by_town.get(town, 0.0):.3f}, "
                  f"grievance layer "
                  f"{world.grievance_layer_by_town.get(town, 0.0):.3f} "
                  f"vs backbone "
                  f"{world.grievance_backbone_by_town.get(town, 0.0):.3f}, "
                  f"trust layer "
                  f"{world.trust_layer_by_town.get(town, 0.0):.3f}\n"
                  for town in sorted(world.cohesion_by_town)),
              "\n## Formation conditions\n\n",
              "- Demand = population*0.01 + grievance*population*0.01 "
              f"+ unplaced children*0.05; formation at demand >= "
              f"{FORMATION_DEMAND_THRESHOLD:.0f}. Settlement grievance "
              "reads the migration layer's measured value where one "
              f"exists; {fallback_note}. A place under the threshold "
              "forms nothing — reported below from this run's records, "
              "not filled, and the threshold was not lowered to make "
              "it form. Members are memberships per organisation, not "
              "unique persons. \n",
              formation_lines,
              "Capacity is 10% of population (religious) or 8% "
              "(cultural); premises take 3 days; leaders train "
              "in 5 days; member growth is 8% of the capacity gap "
              "per day scaled by leader effectiveness (0.5 + "
              "0.5*effectiveness), plus 1 per day.\n"]
    (VAULT / "Reports" / "Religion.md").write_text("".join(elines))
    (VAULT / "Reports" / "Timeline.md").write_text(
        "# Timeline\n\n" + "\n".join(f"- {e}" for e in world.events) + "\n")

    (VAULT / "Reports" / "Run_Summary.md").write_text(
        "# Run Summary — Religion and culture institutions\n\n"
        "- Run: 75 days, seed 20261024, towns the iron town 12,000 / "
        "the grain town 9,000 / the timber town 6,000, single country the first entry only.\n"
        "- One labelled run-scenario event only: day-22 the iron town "
        "coal seam thinning 300 -> 100.  No god-mode interventions "
        "were re-applied in this run.\n"
        "- No congregation forming, festival, schism, conversion, "
        "or religious outcome was scripted for a specific entity.\n\n"
        "## Religion/culture proof\n\n"
        f"- Organisations formed: {tot['formations']:.0f}; operating at "
        f"end: {tot['orgs_operating']:.0f}; closed: "
        f"{tot['orgs_closed']:.0f}; merged away: "
        f"{tot['orgs_merged']:.0f}\n"
        f"- Religious operating: {tot['religious_operating']:.0f}, "
        f"members {tot['religious_members']:,.0f}; cultural operating: "
        f"{tot['cultural_operating']:.0f}, members "
        f"{tot['cultural_members']:,.0f}\n"
        f"- Members total (operating): {tot['members_total']:,.0f}; "
        f"leaders trained: {tot['leaders_total']:,.0f}; leader "
        f"graduates: {tot['leaders_graduates']:.0f}\n"
        f"- Events: {tot['events_total']:.0f} (religious "
        f"{tot['religious_events']:.0f}, cultural "
        f"{tot['cultural_events']:.0f}); attendance "
        f"{tot['event_attendance_total']:,.0f}\n"
        f"- Splits: {tot['splits']:.0f}; merges: {tot['merges']:.0f}; "
        f"dissolutions: {tot['dissolutions']:.0f}\n"
        + "".join(
            f"- First operating {kind} in {town}: day {day}\n"
            for (town, kind), day in sorted(first_operating.items()))
        + "".join(
            f"- {town}: cohesion {world.cohesion_by_town.get(town, 0.0):.3f}, "
            f"grievance layer "
            f"{world.grievance_layer_by_town.get(town, 0.0):.3f} vs backbone "
            f"{world.grievance_backbone_by_town.get(town, 0.0):.3f}, trust "
            f"layer {world.trust_layer_by_town.get(town, 0.0):.3f}\n"
            for town in sorted(world.cohesion_by_town))
        + "\n## Construction vs economy run\n\n"
        f"- Construction end state: {len(cw.operations)} operations, "
        f"academia "
        f"stage {cw.academia_stage} (graduates {cw.graduates_total:.0f}).\n"
        "- Economy run (comparison): 140 operations, stage 4.\n\n"
        "## Honest caveats\n\n"
        "- Organisation cash, donations, members, leaders, events, "
        "and the cohesion/grievance/trust indices are this layer's "
        "ledgers, not backbone totals; backbone ledgers are never "
        "mutated.\n"
        + formation_lines
        + f"- Formation records in this run: {len(formed_records)} "
        + ("(" + "; ".join(
            f"day {c.day} {c.kind} in {c.town}, {c.detail}"
            for c in formed_records) + ").\n" if formed_records
           else "(none).\n")
        + "- Places under the formation threshold formed nothing in "
        "this run.  That zero is reported from the records above, "
        "not filled; the threshold was not lowered to make "
        "anything form.\n"
        f"- Settlement grievance: {fallback_note}. Layer "
        "grievance/trust indices for a place that used the "
        "fallback are fallback-based, not a real settlement "
        "grievance read.\n"
        "- Members are memberships per organisation; a town's "
        "total is the sum across organisations and kinds, not a "
        "count of unique persons (one person may hold two "
        "memberships).\n"
        "- Layer grievance/trust are indices computed from layer "
        "members and events and the backbone grievance read; they "
        "are NOT backbone government grievance or trust, which "
        "are read, never written.\n"
        "- Members and leaders are aggregate counts by town, "
        "never named individuals.\n"
        "- Any organisation, event type, split, merge, or "
        "dissolution that did not occur in the run is proved in "
        "tests only and reported as a zero in Religion.md, not "
        "filled.\n"
        f"- Validation: passed: {passed}; gaps: {len(gaps)}\n"
        "- No LLM call, no voting, no god-mode interventions in "
        "this run, no rollback, no second country, no hardcoded "
        "ethnic identities, family names, company names, or "
        "congregation/organisation names, and no real religion, "
        "culture, or festival name used as if it were simulated.\n")
    print(f"Validation passed: {passed}, gaps: {len(gaps)}")


if __name__ == "__main__":
    run()
