"""Media audience choice (D8 step 6, Class R) -- 75-day run.

NEW script and NEW vault only. It does NOT overwrite any existing
vault or run_*.py, it does NOT touch LongRun10Year_Vault/ or any
checkpoint file, and it does NOT attempt a 360-day pilot or a
3,600-day run.

Run:  python run_media_audience.py
Vault: MediaAudience_Vault/
Days:  75, seed 20261024, mode population_growth, capital the iron town.
Chain: BailWorld -- the backbone chain itself, no wrapper: the
audience split lives in world_sim/media.py, inside the chain.

ONE labelled run-scenario event only: day-22 the iron town coal seam
thinning 300 -> 100, as in the grievance run, so this run is
comparable to the grievance baseline (ops 145, capital $45,336.72,
demographics 27,018.8, settlements 1/964.0, bail 40/15, prison 5 = 5,
validation passed, gaps 0, media spread events 362, spread total
65.9333).

This is a CLASS R build: figures INTENTIONALLY diverge from the
grievance baseline where the audience mechanism moves them
(media-driven faction deltas re-roll permits/courts, split
subscription revenue moves outlet cash, leader-only news filing
moves spread counts). The gate is the attributed diff, not
exact-match -- exact-match is FORBIDDEN as a criterion here,
except for the audience identity itself (shares sum to the
addressable audience per town per day) and for backbone figures
the split must not move (demographics, settlements).

No god-mode interventions. No LLM calls. No voting. No rollback.
The grievance reader already points at the audited single truth
(GovernmentsWorld.town_grievance); this build does not change
that source.
"""

from __future__ import annotations
import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parent.parent))
from world_sim.paths import   VAULTS_ROOT

from world_sim.neutral_gen import (
    TOWN_IRON,
)

import json

from world_sim.bail_prison import BailWorld
from world_sim.media import MEDIUM_SPECS
from world_sim.services import TOWN_POPULATION, TOWNS
from world_sim.world_state import live_town_population
from runners.run_evidence_common import emit_vault_conservation

VAULT = VAULTS_ROOT / "MediaAudience_Vault"
DAYS = 75
SEED = 20261024
SNAP_DAYS = (15, 30, 45, 60, 75)


def media_snapshot(media):
    """Per-town outlets with split vs flat audience, plus the
    day's identity (shares sum, addressable) and faction deltas."""
    snap = {"towns": {}, "faction_delta": dict(media.faction_delta_by_faction),
            "spread_events": media.spread_events,
            "spread_total": round(media.spread_grievance_total, 4)}
    for town in TOWNS:
        day = getattr(media, "_audience_day", {}).get(town, {})
        addr = day.get("addressable", 0.0)
        fracs = day.get("fraction", {})
        auds = day.get("audience", {})
        outlets = []
        for m in media.companies:
            if m.town != town:
                continue
            flat = live_town_population(
                media.cw, town, "media",
                TOWN_POPULATION[town]) * MEDIUM_SPECS[m.medium]["penetration"]
            outlets.append({
                "name": media.registry.companies[m.company_id].name,
                "medium": m.medium, "stance": m.stance_faction,
                "status": m.status, "close_reason": m.close_reason,
                "niche": m.niche, "credibility": round(m.credibility, 4),
                "audience_split": round(auds.get(m.company_id, 0.0), 2),
                "audience_flat_old": round(flat, 2),
                "share": round(fracs.get(m.company_id, 0.0), 4),
                "low_share_days": m.low_share_days,
                "sub_total": round(m.sub_revenue_total, 2),
                "ad_total": round(m.ad_revenue_total, 2),
            })
        snap["towns"][town] = {
            "addressable": round(addr, 2),
            "share_sum": round(sum(fracs.values()), 6),
            "audience_sum": round(sum(auds.values()), 2),
            "outlets": outlets,
        }
    return snap


def run() -> None:
    world = BailWorld(seed=SEED)
    media = world._find_obj("MediaWorld")
    cw = world.cw
    VAULT.mkdir(exist_ok=True)
    (VAULT / "Reports").mkdir(exist_ok=True)
    (VAULT / "Reports" / "Days").mkdir(exist_ok=True)

    snaps = {}
    for day in range(1, DAYS + 1):
        if day == 22:
            try:
                cw.towns[TOWN_IRON].resources["coal"] = 100
            except Exception as exc:  # noqa: BLE001 - labelled event guard
                world.events.append(
                    f"Day {day}: labelled coal event skipped: {exc}")
            world.events.append(
                "Day 22: SCRIPTED RUN SCENARIO (labelled, not an LLM "
                "decision): the iron town coal potential 300 -> 100/day.")
        world.step()
        if day in SNAP_DAYS:
            snaps[day] = media_snapshot(media)
            with open(VAULT / "Reports" / "Days" / f"Day_{day:03d}.md",
                      "w") as fh:
                fh.write(f"# Day {day} media audience snapshot\n\n```json\n"
                         f"{json.dumps(snaps[day], indent=1)}\n```\n")

    passed, checks, gaps = world.validate()
    emit_vault_conservation(VAULT, world)
    totals = world.totals()
    figures = {
        "ops": len(cw.operations),
        "capital": round(cw.capital, 2),
        "demographics": totals.get("demographics_total", None),
        "settlements_operating": totals.get("settlements_operating", None),
        "settlements_population": totals.get("settlements_population", None),
        "bail_set": totals.get("bail_set", None),
        "bail_posted": totals.get("bail_posted", None),
        "prison_register": round(totals.get("register_prison", 0.0), 0),
        "prison_security": round(totals.get("security_prison", 0.0), 0),
        "validate": passed, "gaps": gaps,
        "media_companies": len(media.companies),
        "media_operating": len([m for m in media.companies
                                if m.status == "operating"]),
        "media_closed": [(media.registry.companies[m.company_id].name,
                          m.close_reason) for m in media.companies
                         if m.status == "closed"],
        "media_niche": len([m for m in media.companies if m.niche]),
        "media_spread_events": media.spread_events,
        "media_spread_total": round(media.spread_grievance_total, 4),
        "media_faction_delta": {k: round(v, 4)
                                for k, v in media.faction_delta_by_faction.items()},
        "media_influence_stock": {k: round(v, 4) for k, v in
                                  media.media_influence_stock_by_faction.items()},
        "snapshots": snaps,
    }
    with open(VAULT / "figures.json", "w") as fh:
        json.dump(figures, fh, indent=1, sort_keys=True)
    with open(VAULT / "Reports" / "Run_Summary.md", "w") as fh:
        fh.write("# Run Summary -- media audience choice (D8 step 6)\n\n"
                 f"- 75 days, seed {SEED}, BailWorld chain, day-22 coal event.\n"
                 f"- Ops: {figures['ops']}, capital: {figures['capital']}.\n"
                 f"- Demographics: {figures['demographics']}.\n"
                 f"- Settlements: {figures['settlements_operating']} / "
                 f"{figures['settlements_population']}.\n"
                 f"- Bail: {figures['bail_set']} / {figures['bail_posted']}.\n"
                 f"- Prison: {figures['prison_register']} = "
                 f"{figures['prison_security']}.\n"
                 f"- Validation: passed {passed}; gaps: {gaps}.\n"
                 f"- Media companies: {figures['media_companies']} "
                 f"({figures['media_operating']} operating, "
                 f"{len(figures['media_closed'])} closed, "
                 f"{figures['media_niche']} niche).\n"
                 f"- Media spread events: {figures['media_spread_events']}, "
                 f"total {figures['media_spread_total']}.\n")
    with open(VAULT / "Reports" / "Validation.md", "w") as fh:
        fh.write("# Validation -- media audience choice\n\n"
                 f"Passed: {passed}\n\nGaps: {gaps}\n\n"
                 "Checks (last 40):\n\n"
                 + "\n".join(f"- {c}" for c in checks[-40:]) + "\n")
    print(f"done: ops={figures['ops']} capital={figures['capital']} "
          f"validate={passed} gaps={gaps} "
          f"media={figures['media_companies']} operating={figures['media_operating']}")


if __name__ == "__main__":
    run()
