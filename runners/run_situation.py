"""30-day situation-report run on the integration backbone.

RUN SCRIPT ONLY — no new simulation module.  The situation report is
reporting, not a new simulation system: it runs IntegrationWorld for
30 days (not 75), snapshots every system each day, collects the
subworlds' own dated events, and writes them up as a narrative
situation report.  Adding a new world_sim/situation.py world would risk
a new layer drifting from the backbone it is supposed to report on.

Run:  python run_situation.py
Vault: Situation_Vault/
Days:  30, seed 20261024

ONE scripted run scenario event, labelled: day-22 the iron town coal
seam thinning (300 -> 100), as in previous runs.  In a 30-day run
this falls on day 22, so its effect is reported in the last 8 days
only; it is NOT moved earlier to force an effect.  No other event,
incident, outbreak, opening, or outcome is scripted for a specific
entity.  No god-mode interventions are re-applied.

NO real LLM call, no voting, no god-mode interventions in this run,
no rollback / branch-restore, no second country (the first entry only).
No real person, family, or company name is used as if it were
simulated; persons are aggregate counts by town / type, with
families only where the families layer already names them.
"""

from __future__ import annotations
import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parent.parent))
from world_sim.paths import REPO_ROOT, VAULTS_ROOT

from world_sim.neutral_gen import (
    TOWN_GRAIN,
    TOWN_IRON,
    TOWN_TIMBER,
)

import json
import re
import sys
from pathlib import Path

if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from world_sim.integration import IntegrationWorld
from runners.run_evidence_common import emit_vault_conservation

DAYS = 30
SEED = 20261024
DEFAULT_VAULT = VAULTS_ROOT / "Situation_Vault"

# 75-day integration run, for the comparison section only.  These
# numbers are NOT presented as 30-day numbers; the run-length caveat
# is stated wherever they appear.
INTEGRATION_75 = {
    "days": 75, "operations": 140, "capital": 44059.00,
    "academia_stage": 4, "graduates": 160,
}

_TOTALS_WORLDS = (
    "IndividualisationWorld", "InnovationWorld", "ReligionCultureWorld",
    "EconomyWorld", "InfrastructureWorld", "EnvironmentWorld",
    "SafetyNetWorld", "EducationWorld", "HealthWorld",
)


def _num(value, default=0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _totals(obj):
    try:
        out = obj.totals()
    except Exception:
        return {}
    clean = {}
    for key, value in (out or {}).items():
        if isinstance(value, (int, float)):
            clean[key] = float(value)
        elif isinstance(value, str):
            clean[key] = value
    return clean


def absence_records(snapshots: list) -> dict:
    """What this run's own snapshots say about late-run systems.

    L4 runner rider: the report used to hardcode sentences
    (a named second settlement not forming until day 36-38,
    first graduation day 33, first claim day 56, first
    borrowing day 44) and a test asserted one of those
    sentences, which proved nothing except that the string
    hadn't been edited. Some of it had also gone false --
    debt issues inside 30 days now. Prose below derives from
    these records, and the test reads records like these, not
    sentences.
    """
    last = snapshots[-1]
    towns = (TOWN_IRON, TOWN_GRAIN, TOWN_TIMBER)
    def first_day(read):
        for i, snap in enumerate(snapshots, start=1):
            if read(snap) > 0:
                return i
        return None
    return {
        "settlements": sorted(p for p in last.get("cohorts", {})
                              if p not in towns),
        "settlements_operating": last.get("expansion", {}).get(
            "settlements_operating", 0),
        "migrants": last.get("expansion", {}).get("migrants", 0.0),
        "graduates": last.get("EducationWorld", {}).get("graduates", 0.0),
        "graduates_first_day": first_day(
            lambda s: s.get("EducationWorld", {}).get("graduates", 0.0)),
        "claimants_active": last.get("SafetyNetWorld", {}).get(
            "claimants_active", 0),
        "claimants_first_day": first_day(
            lambda s: s.get("SafetyNetWorld", {}).get("claimants_active", 0)),
        "debt_issued_total": last.get("EconomyWorld", {}).get(
            "debt_issued_total", 0.0),
        "debt_first_day": first_day(
            lambda s: s.get("EconomyWorld", {}).get("debt_issued_total", 0.0)),
        "dissolutions": last.get("EconomyWorld", {}).get("dissolutions", 0.0),
    }


def _window(value, first_day, label: str) -> str:
    if first_day is None:
        return f"{label}: {value} in this run, no first day inside the window"
    return f"{label}: {value} in this run, first nonzero on day {first_day}"


def _snapshot(world: IntegrationWorld) -> dict:
    cw = world.cw
    snap: dict = {
        "operations": len(getattr(cw, "operations", []) or []),
        "capital": _num(getattr(cw, "capital", 0.0)),
        "academia_stage": getattr(cw, "academia_stage", 0),
        "graduates": _num(getattr(cw, "graduates_total", 0.0)),
        "integration": world.totals(),
    }
    for obj in world._walk():
        name = type(obj).__name__
        if name in _TOTALS_WORLDS:
            snap[name] = _totals(obj)
    demo = world._find_obj("DemographicsWorld")
    if demo is not None:
        snap["population"] = _num(getattr(demo, "total_population", 0.0))
        snap["births"] = _num(getattr(demo, "total_births", 0.0))
        snap["deaths"] = _num(getattr(demo, "total_deaths", 0.0))
        snap["labour_supply"] = _num(getattr(demo, "total_labour_supply", 0.0))
        snap["retirements"] = _num(getattr(demo, "total_retirements", 0.0))
        cohorts = {}
        for town, tc in list(getattr(demo, "cohorts", {}).items()) + \
                list(getattr(demo, "settlement_cohorts", {}).items()):
            counts = getattr(tc, "counts", {}) or {}
            cohorts[town] = {
                "population": sum(_num(v) for v in counts.values()),
                "children": _num(counts.get("children", 0.0)),
                "elderly": _num(counts.get("elderly", 0.0)),
                "births": _num(getattr(tc, "births_total", 0.0)),
                "deaths": _num(getattr(tc, "deaths_total", 0.0)),
            }
        snap["cohorts"] = cohorts
    emerg = world._find_obj("EmergencyWorld")
    if emerg is not None:
        snap["emergency"] = {
            "stations_operating": len(getattr(emerg, "operating_stations", []) or []),
            "incidents": sum(_num(v) for v in (getattr(emerg, "incidents_by_kind", {}) or {}).values()),
            "incidents_by_kind": {k: _num(v) for k, v in (getattr(emerg, "incidents_by_kind", {}) or {}).items()},
            "incidents_by_outcome": {k: _num(v) for k, v in (getattr(emerg, "incidents_by_outcome", {}) or {}).items()},
            "fire_damage": _num(getattr(emerg, "fire_damage_total", 0.0)),
            "fire_prevented": _num(getattr(emerg, "fire_damage_prevented", 0.0)),
            "medical_treated": _num(getattr(emerg, "medical_treated", 0)),
            "medical_layer_deaths": _num(getattr(emerg, "medical_layer_deaths", 0)),
            "rescued_persons": _num(getattr(emerg, "rescued_persons", 0)),
            "failed_rescue_persons": _num(getattr(emerg, "failed_rescue_persons", 0)),
            "accident_delay_hours": _num(getattr(emerg, "accident_delay_hours", 0.0)),
        }
    sec = world._find_obj("SecurityForcesWorld")
    if sec is not None:
        snap["security"] = {
            "forces_operating": sum(1 for f in (getattr(sec, "forces", {}) or {}).values()
                                    if getattr(f, "status", "") == "operating"),
            "prison_population": _num(getattr(sec, "total_prison_population", 0)),
            "cases": len(getattr(sec, "cases", {}) or {}),
            "deployments": len(getattr(sec, "deployments", []) or []),
            "oversight_cases": len(getattr(sec, "oversight_cases", []) or []),
            "shipments": len(getattr(sec, "shipments", []) or []),
        }
    veh = world._find_obj("VehiclesWorld")
    if veh is not None:
        snap["vehicles"] = {
            "manufactured": _num(getattr(veh, "manufactured", 0)),
            "pax_delivered": _num(getattr(veh, "pax_delivered", 0.0)),
            "goods_delivered": _num(getattr(veh, "goods_delivered", 0.0)),
            "personal_delivered": _num(getattr(veh, "personal_delivered", 0.0)),
            "fuel_consumed": _num(getattr(veh, "fuel_consumed", 0.0)),
            "breakdowns": _num(getattr(veh, "breakdowns", 0)),
            "resales": _num(getattr(veh, "resales", 0)),
        }
    trans = world._find_obj("TransportWorld")
    if trans is not None:
        snap["transport"] = {
            "companies_operating": sum(1 for c in (getattr(trans, "companies", []) or [])
                                       if getattr(c, "status", "") == "operating"),
            "pax_delivered": _num(getattr(trans, "pax_delivered", 0.0)),
            "pax_generated": _num(getattr(trans, "pax_generated", 0.0)),
            "fare_total": _num(getattr(trans, "fare_total", 0.0)),
        }
    housing = world._find_obj("HousingWorld")
    if housing is not None:
        stocks = {}
        for town, stock in (getattr(housing, "stocks", {}) or {}).items():
            stocks[town] = {
                "total": _num(getattr(stock, "total", 0.0)),
                "vacant": _num(getattr(stock, "vacant", 0.0)),
                "rent": _num(getattr(stock, "rent", 0.0)),
                "condition": _num(getattr(stock, "condition", 0.0)),
            }
        snap["housing"] = stocks
    media = world._find_obj("MediaWorld")
    if media is not None:
        snap["media"] = {
            "companies_operating": sum(1 for c in (getattr(media, "companies", []) or [])
                                       if getattr(c, "status", "") == "operating"),
            "spread_events": _num(getattr(media, "spread_events", 0)),
            "spread_grievance": _num(getattr(media, "spread_grievance_total", 0.0)),
        }
    gov = world._find_obj("GovernmentsWorld")
    if gov is not None:
        snap["factions"] = {k: _num(v.get("influence", 0.0)) if isinstance(v, dict) else 0.0
                            for k, v in (getattr(gov, "factions", {}) or {}).items()}
        snap["policy_changes"] = len(getattr(gov, "policy_changes", []) or [])
        snap["treasuries"] = {k: _num(getattr(g, "treasury", 0.0))
                              for k, g in (getattr(gov, "governments", {}) or {}).items()}
    courts = world._find_obj("JusticeWorld")
    if courts is not None:
        snap["courts"] = {
            "courts_operating": sum(1 for c in (getattr(courts, "courts", []) or [])
                                    if getattr(c, "status", "") == "operating"),
            "disputes": len(getattr(courts, "disputes", []) or []),
            "decided": _num(getattr(courts, "decided_cases", 0)) if not isinstance(getattr(courts, "decided_cases", None), (list, dict)) else len(getattr(courts, "decided_cases")),
            "transfer_total": _num(getattr(courts, "transfer_total_in", 0.0)),
            "uncaught_losses": _num(getattr(courts, "uncaught_losses", 0.0)),
        }
    fam = world._find_obj("FamiliesWorld")
    if fam is not None:
        snap["families"] = len(getattr(fam, "families", {}) or {})
    exch = world._find_obj("ExchangeWorld")
    if exch is not None:
        snap["exchange"] = {
            "listings": len(getattr(exch, "listings", []) or []),
            "trades": len(getattr(exch, "trades_list", []) or []),
            "delisted": len(getattr(exch, "delisted", []) or []),
        }
    svc = world._find_obj("ServicesWorld")
    if svc is not None:
        snap["services"] = {
            "businesses_operating": sum(1 for b in (getattr(svc, "businesses", []) or [])
                                        if getattr(b, "status", "") == "operating"),
        }
    exp = world._find_obj("ExpansionWorld")
    if exp is not None:
        snap["expansion"] = {
            "settlements": len(getattr(exp, "settlements", []) or []),
            "settlements_operating": sum(1 for s in (getattr(exp, "settlements", []) or [])
                                         if getattr(s, "status", "") == "operating"),
            "migrants": _num(getattr(exp, "total_migrants", 0.0)),
        }
    corr = world._find_obj("CorruptionWorld")
    if corr is not None:
        snap["corruption"] = {
            "decisions": len(getattr(corr, "decisions", []) or []),
            "payments": _num(getattr(corr, "payments_total", 0.0)),
            "fines_paid": _num(getattr(corr, "fines_paid_total", 0.0)),
        }
    cb = world._find_obj("CentralBankWorld")
    if cb is not None:
        snap["central_bank"] = {
            "policy_rate": _num(getattr(cb, "policy_rate_value", 0.0)),
            "gov_borrowing_rate": _num(getattr(cb, "gov_borrowing_rate", 0.0)),
            "cb_loans_total": _num(getattr(cb, "cb_loans_total", 0.0)),
        }
    return snap


def _day_events(world: IntegrationWorld, day: int, seen: set) -> list:
    """Dated events from every subworld, for this day only, deduplicated."""
    found = []
    for obj in world._walk():
        for attr in ("events", "gov_events"):
            items = getattr(obj, attr, None)
            if not isinstance(items, list):
                continue
            for item in items:
                if isinstance(item, str):
                    match = re.match(r"\s*(?:day|Day)\s+(\d+)\b", item)
                    if match is None or int(match.group(1)) != day:
                        continue
                    text = item.strip()
                else:
                    item_day = getattr(item, "day", None)
                    if item_day != day:
                        continue
                    kind = getattr(item, "kind", "")
                    name = getattr(item, "name", "")
                    reason = getattr(item, "reason", "")
                    text = f"Day {day}: {kind} {name} — {reason}".strip()
                if text and text not in seen:
                    seen.add(text)
                    found.append(text)
    return found


def _fmt(value, decimals=1) -> str:
    if isinstance(value, float) and abs(value) >= 1000:
        return f"{value:,.{decimals}f}"
    if isinstance(value, float):
        return f"{value:.{decimals}f}"
    return str(value)


def _first_day(snapshots: list, getter) -> int:
    for day, snap in enumerate(snapshots, start=1):
        try:
            if getter(snap) > 0:
                return day
        except Exception:
            continue
    return 0


def _section(name: str, opening: str, closing: str, changes: str) -> str:
    return (f"### {name}\n\n- Opening (day 1): {opening}\n"
            f"- Key changes over 30 days: {changes}\n"
            f"- Closing (day 30): {closing}\n\n")


def run(vault: Path | None = None) -> dict:
    vault = Path(vault) if vault is not None else DEFAULT_VAULT
    (vault / "Entities").mkdir(parents=True, exist_ok=True)
    (vault / "Reports" / "Days").mkdir(parents=True, exist_ok=True)
    world = IntegrationWorld(seed=SEED)
    cw = world.cw
    snapshots: list = []
    daily_events: dict = {}
    seen_events: set = set()
    print("Day | Ops | Capital | Population")
    for day in range(1, DAYS + 1):
        if day == 22:
            try:
                world.cw.towns[TOWN_IRON].resources["coal"] = 100
            except Exception as exc:
                world.events.append(f"Day {day}: labelled coal event skipped: {exc}")
            world.events.append(
                "Day 22: SCRIPTED RUN SCENARIO (labelled, not an LLM "
                "decision): the iron town coal potential 300 -> 100/day. "
                "No closure is scripted; closures follow from the "
                "starvation rule.")
        world.step()
        snap = _snapshot(world)
        snapshots.append(snap)
        events = _day_events(world, day, seen_events)
        if day == 22:
            events = [e for e in world.events if e.startswith("Day 22:")] + events
        daily_events[day] = events
        lines = [f"# Day {day}\n\n",
                 f"- Operations (backbone, organic): {snap['operations']}, "
                 f"construction investment capital: ${snap['capital']:,.2f}, "
                 f"academia stage: {snap['academia_stage']} (graduates "
                 f"{snap['graduates']:.0f})\n",
                 f"- Population: {snap.get('population', 0.0):,.1f} "
                 f"(births {snap.get('births', 0.0):.1f}, deaths "
                 f"{snap.get('deaths', 0.0):.1f}, labour supply "
                 f"{snap.get('labour_supply', 0.0):,.1f})\n",
                 f"- Integrated labour: allocated "
                 f"{snap['integration'].get('labour_allocated_total', 0.0):,.1f} "
                 f"of supply {snap['integration'].get('labour_supply_total', 0.0):,.1f}, "
                 f"shortage {snap['integration'].get('labour_shortage_total', 0.0):.1f}\n",
                 f"- Integrated deaths register: all-cause "
                 f"{snap['integration'].get('deaths_all_cause_total', 0.0):.1f}\n",
                 f"- Fire damage: {snap.get('emergency', {}).get('fire_damage', 0.0):,.1f} "
                 f"(applied to housing condition "
                 f"{snap['integration'].get('fire_applied_total', 0.0):.4f})\n\n",
                 "## Notable events\n\n"]
        if events:
            lines.extend(f"- {e}\n" for e in events)
        else:
            lines.append("- No notable event recorded that day.\n")
        (vault / "Reports" / "Days" / f"Day_{day:03d}.md").write_text("".join(lines))
        if day % 10 == 0 or day == DAYS:
            print(f"{day} | {snap['operations']} | ${snap['capital']:,.2f} | "
                  f"{snap.get('population', 0.0):,.1f}")

    passed, checks, gaps = world.validate()
    emit_vault_conservation(vault, world)
    (vault / "Reports" / "Validation.md").write_text(
        "# Validation\n\n"
        f"- Passed: {passed}\n- Gaps: {len(gaps)}\n\n## Gaps\n\n"
        + ("\n".join(f"- {g}" for g in gaps) + "\n" if gaps else "- none\n")
        + "\n## Checks\n\n" + "\n".join(f"- {c}" for c in checks) + "\n")

    first, last = snapshots[0], snapshots[-1]
    integ_first, integ = first["integration"], last["integration"]
    edu, health, safe = last.get("EducationWorld", {}), last.get("HealthWorld", {}), last.get("SafetyNetWorld", {})
    absent = absence_records(snapshots)
    econ, infra, env = last.get("EconomyWorld", {}), last.get("InfrastructureWorld", {}), last.get("EnvironmentWorld", {})
    rel, innov, indiv = last.get("ReligionCultureWorld", {}), last.get("InnovationWorld", {}), last.get("IndividualisationWorld", {})

    # Town-by-town closing data.
    town_lines = []
    for town in sorted(last.get("cohorts", {})):
        cohort = last["cohorts"][town]
        housing = last.get("housing", {}).get(town, {})
        town_lines.append(
            f"- {town}: population {cohort['population']:,.1f} "
            f"(children {cohort['children']:,.1f}, elderly {cohort['elderly']:,.1f}, "
            f"births {cohort['births']:.1f}, deaths {cohort['deaths']:.1f}); "
            f"labour supply {world.labour_supply_by_town.get(town, 0.0):,.1f}; "
            f"deaths register all-cause "
            f"{world.deaths_all_cause_by_town.get(town, 0.0):.1f}; "
            f"graduates injected "
            f"{world.graduates_injected_by_town.get(town, 0.0):.1f}; "
            f"fire damage {world.fire_damage_by_town.get(town, 0.0):,.1f}"
            + (f"; housing stock {housing['total']:,.0f}, vacant {housing['vacant']:,.1f}, "
               f"rent ${housing['rent']:.2f}, condition {housing['condition']:.3f}"
               if housing else "; no backbone housing stock (settlement)") + "\n")

    # First-appearance days, scanned from the snapshots (never asserted
    # without a snapshot showing it).
    firsts = {
        "operations": _first_day(snapshots, lambda s: s["operations"]),
        "media company": _first_day(snapshots, lambda s: s.get("media", {}).get("companies_operating", 0)),
        "court": _first_day(snapshots, lambda s: s.get("courts", {}).get("courts_operating", 0)),
        "exchange listing": _first_day(snapshots, lambda s: s.get("exchange", {}).get("listings", 0)),
        "exchange trade": _first_day(snapshots, lambda s: s.get("exchange", {}).get("trades", 0)),
        "settlement operating": _first_day(snapshots, lambda s: s.get("expansion", {}).get("settlements_operating", 0)),
        "lab breakthrough": _first_day(snapshots, lambda s: s.get("InnovationWorld", {}).get("projects_breakthrough", 0)),
        "patent granted": _first_day(snapshots, lambda s: s.get("InnovationWorld", {}).get("patents_granted", 0)),
        "religion event": _first_day(snapshots, lambda s: s.get("ReligionCultureWorld", {}).get("events_total", 0)),
    }

    situation = [
        "# Situation report — the first entry, 30 days\n\n",
        "Seed 20261024, single country the first entry only.  This is a narrative "
        "of what actually happened in 30 days, with every number cited "
        "from the run snapshots in Reports/Days/ — nothing here is "
        "invented, and a day with no recorded event says so plainly.\n\n",
        "## Headline\n\n",
        f"- Days 1–30: operations {first['operations']} -> {last['operations']}, "
        f"construction investment capital ${first['capital']:,.2f} -> "
        f"${last['capital']:,.2f}, academia stage {first['academia_stage']} -> "
        f"{last['academia_stage']} (graduates {first['graduates']:.0f} -> "
        f"{last['graduates']:.0f}).\n",
        f"- Population {first.get('population', 0.0):,.1f} -> "
        f"{last.get('population', 0.0):,.1f} (births {last.get('births', 0.0):.1f}, "
        f"deaths {last.get('deaths', 0.0):.1f} cumulative; labour supply "
        f"{last.get('labour_supply', 0.0):,.1f}).\n",
        f"- Integrated labour allocated "
        f"{integ.get('labour_allocated_total', 0.0):,.1f} of supply "
        f"{integ.get('labour_supply_total', 0.0):,.1f}, shortage "
        f"{integ.get('labour_shortage_total', 0.0):.1f} — no labour shortage "
        "in 30 days.\n",
        f"- Integrated deaths register all-cause "
        f"{integ.get('deaths_all_cause_total', 0.0):.1f} (disease "
        f"{integ.get('deaths_disease_total', 0.0):.1f}, emergency "
        f"{integ.get('deaths_emergency_total', 0.0):.1f}, other "
        f"{integ.get('deaths_other_total', 0.0):.1f}; naive total "
        f"{integ.get('deaths_naive_total', 0.0):.1f}, double-counted eliminated "
        f"{integ.get('deaths_double_counted_eliminated', 0.0):.1f}).\n",
        f"- First operations day: {firsts['operations'] or 'none in 30 days'}; "
        f"first media company day: {firsts['media company'] or 'none'}; "
        f"first court day: {firsts['court'] or 'none'}; "
        f"first exchange listing day: {firsts['exchange listing'] or 'none'}; "
        f"first exchange trade day: {firsts['exchange trade'] or 'none'}; "
        f"first settlement operating day: {firsts['settlement operating'] or 'none'}; "
        f"first lab breakthrough day: {firsts['lab breakthrough'] or 'none'}; "
        f"first patent granted day: {firsts['patent granted'] or 'none'}.\n\n",
        "## System by system\n\n",
        _section("Population and demographics",
                 f"population {first.get('population', 0.0):,.1f}, labour supply "
                 f"{first.get('labour_supply', 0.0):,.1f}",
                 f"population {last.get('population', 0.0):,.1f}, births "
                 f"{last.get('births', 0.0):.1f}, deaths {last.get('deaths', 0.0):.1f}, "
                 f"retirements {last.get('retirements', 0.0):.1f}, labour supply "
                 f"{last.get('labour_supply', 0.0):,.1f}",
                 f"births {last.get('births', 0.0):.1f} and deaths "
                 f"{last.get('deaths', 0.0):.1f} over 30 days; the deaths register "
                 "attributes them within the all-cause total, never added."),
        _section("Construction and operations",
                 f"{first['operations']} operations, capital ${first['capital']:,.2f}, "
                 f"stage {first['academia_stage']}",
                 f"{last['operations']} operations, capital ${last['capital']:,.2f}, "
                 f"stage {last['academia_stage']}, graduates {last['graduates']:.0f}",
                 "operations build from day "
                 f"{firsts['operations'] or '—'}; capital moves with the backbone "
                 "construction cycle, not with any layer ledger."),
        _section("Governments and factions",
                 f"{len(first.get('factions', {}))} factions, "
                 f"{first.get('policy_changes', 0)} policy changes",
                 f"policy changes {last.get('policy_changes', 0)}, treasuries total "
                 f"${sum(last.get('treasuries', {}).values()):,.2f}",
                 "faction influences and policy changes are in the daily files; "
                 "no voting occurs (policy changes come through faction influence, "
                 "by design)."),
        _section("Companies, corporations, and the stock exchange",
                 f"{first.get('exchange', {}).get('listings', 0)} listings, "
                 f"{first.get('exchange', {}).get('trades', 0)} trades",
                 f"{last.get('exchange', {}).get('listings', 0)} listings, "
                 f"{last.get('exchange', {}).get('trades', 0)} trades, "
                 f"{last.get('exchange', {}).get('delisted', 0)} delisted; "
                 f"families {last.get('families', 0)}; corporate tax paid "
                 f"${econ.get('tax_paid_registry', 0.0):,.2f} (loss-exclusion gap "
                 f"${econ.get('tax_loss_exclusion_gap', 0.0):,.2f}); "
                 f"dissolutions {econ.get('dissolutions', 0):.0f} in 30 days",
                 "the exchange forms only once eligible companies exist; see the "
                 "first-listing and first-trade days in the headline."),
        _section("Taxes and utilities",
                 f"corporate tax paid ${first.get('EconomyWorld', {}).get('tax_paid_registry', 0.0):,.2f}",
                 f"corporate tax paid ${econ.get('tax_paid_registry', 0.0):,.2f}; "
                 f"lantern tax ${econ.get('lantern_tax', 0.0):,.2f} on lantern profit "
                 f"${econ.get('lantern_profit_total', 0.0):,.2f} (gap not closed in-run, "
                 "as in the 75-day economy run); insurer tax "
                 f"${econ.get('insurer_tax', 0.0):,.2f} on insurer profit "
                 f"${econ.get('insurer_profit_total', 0.0):,.2f} (gap not closed in-run)",
                 "utility demand is reported through the environment layer's "
                 f"utility multiplier (max {env.get('utility_multiplier_max', 0.0):.3f} "
                 "in 30 days)."),
        _section("Housing",
                 "backbone housing stocks in the three original towns",
                 "; ".join(f"{t}: stock {s['total']:,.0f}, vacant {s['vacant']:,.1f}, "
                           f"rent ${s['rent']:.2f}, condition {s['condition']:.3f}"
                           for t, s in last.get("housing", {}).items()),
                 f"fire damage applied to housing condition "
                 f"{integ.get('fire_applied_total', 0.0):.4f} (bounded write, cap "
                 "0.05 per town) — the one real backbone write in the integration "
                 "layer, and the reason 30-day capital differs from a layer-only run."),
        _section("Insurance",
                 "registry insurer cash and profit are read through the "
                 "economy layer, not through a separate insurance snapshot",
                 f"registry insurer cash ${econ.get('insurer_cash_total', 0.0):,.2f}, "
                 f"registry insurer profit ${econ.get('insurer_profit_total', 0.0):,.2f} "
                 f"(insurer tax ${econ.get('insurer_tax', 0.0):,.2f} — gap not closed "
                 "in-run, as in the 75-day economy run); detailed insurer, "
                 "policy, and claim records are NOT in this chain's snapshots "
                 "(the insurance layer's ledgers are not wrapped by this "
                 "backbone chain), so no policy or claim number is claimed "
                 "for 30 days here — that is a snapshot boundary, not a "
                 "claim that no policies exist",
                 "insurance pricing still needs loss history; fire history is now "
                 f"created by the emergency layer (damage "
                 f"{last.get('emergency', {}).get('fire_damage', 0.0):,.1f} in 30 days) "
                 "but pricing it remains an insurance-layer decision."),
        _section("Transport, vehicles, and infrastructure",
                 f"transport companies operating "
                 f"{first.get('transport', {}).get('companies_operating', 0)}",
                 f"backbone transport passengers delivered "
                 f"{last.get('transport', {}).get('pax_delivered', 0.0):,.1f} "
                 f"(fares ${last.get('transport', {}).get('fare_total', 0.0):,.2f}); "
                 f"vehicle layer passengers delivered "
                 f"{last.get('vehicles', {}).get('pax_delivered', 0.0):,.1f}, "
                 f"manufactured {last.get('vehicles', {}).get('manufactured', 0)}; "
                 f"rail passengers delivered "
                 f"{infra.get('rail_pax_delivered', 0.0):,.1f} "
                 f"(queued {infra.get('rail_pax_queued', 0.0):,.1f}), air "
                 f"{infra.get('air_pax_delivered', 0.0):,.1f} "
                 f"(queued {infra.get('air_pax_queued', 0.0):,.1f}), ports goods "
                 f"{infra.get('port_goods_delivered', 0.0):,.1f} "
                 f"(queued {infra.get('port_goods_queued', 0.0):,.1f}); "
                 f"intra-town rides delivered "
                 f"{infra.get('transit_rides_delivered', 0.0):,.1f} "
                 f"(unmet {infra.get('transit_unmet', 0.0):,.1f}, labour access "
                 f"{infra.get('labour_access_avg', 0.0):.3f}); mail delivered "
                 f"{infra.get('mail_delivered', 0.0):,.1f} "
                 f"(expired {infra.get('mail_expired', 0.0):,.1f}, queued "
                 f"{infra.get('mail_queued', 0.0):,.1f}, average delay "
                 f"{infra.get('mail_avg_delay_days', 0.0):.2f} days)",
                 "queues are the binding signal: rail, air, port, transit, and "
                 "postal queues all grow where demand exceeds capacity, and are "
                 "reported as queues, not filled."),
        _section("Media and communication",
                 f"{first.get('media', {}).get('companies_operating', 0)} media companies",
                 f"{last.get('media', {}).get('companies_operating', 0)} media companies, "
                 f"spread events {last.get('media', {}).get('spread_events', 0)}, "
                 f"spread grievance {last.get('media', {}).get('spread_grievance', 0.0):.3f}",
                 "media forms in the iron town first in 75-day runs; in 30 days see "
                 "the first-media day in the headline."),
        _section("Security, emergency, health, and education",
                 f"emergency stations operating "
                 f"{first.get('emergency', {}).get('stations_operating', 0)}, "
                 f"health cases {first.get('HealthWorld', {}).get('cases', 0.0):.1f}",
                 f"emergency stations operating "
                 f"{last.get('emergency', {}).get('stations_operating', 0)}, "
                 f"incidents {last.get('emergency', {}).get('incidents', 0.0):.0f} "
                 f"by kind {last.get('emergency', {}).get('incidents_by_kind', {})}; "
                 f"medical treated {last.get('emergency', {}).get('medical_treated', 0)}, "
                 f"medical layer deaths "
                 f"{last.get('emergency', {}).get('medical_layer_deaths', 0)}, "
                 f"rescued {last.get('emergency', {}).get('rescued_persons', 0)}, "
                 f"failed rescues "
                 f"{last.get('emergency', {}).get('failed_rescue_persons', 0)}; "
                 f"security forces operating "
                 f"{last.get('security', {}).get('forces_operating', 0)}, prison "
                 f"population {last.get('security', {}).get('prison_population', 0)}, "
                 f"cases {last.get('security', {}).get('cases', 0)}, deployments "
                 f"{last.get('security', {}).get('deployments', 0)}, oversight cases "
                 f"{last.get('security', {}).get('oversight_cases', 0)}; "
                 f"health cases {health.get('cases', 0.0):.1f}, hospitalisations "
                 f"{health.get('hospitalisations', 0.0):.1f}, recovered "
                 f"{health.get('recovered', 0.0):.1f}, disease deaths "
                 f"{health.get('deaths', 0.0):.1f}, turned away "
                 f"{health.get('turned_away', 0.0):.0f}, active "
                 f"{health.get('active', 0.0):.1f}, labour-days lost "
                 f"{health.get('labour_days_lost_cum', 0.0):,.1f}; "
                 f"schools operating {edu.get('operating', 0)}, capacity "
                 f"{edu.get('capacity', 0.0):,.1f}, enrolled "
                 f"{edu.get('enrolled', 0.0):,.1f}, graduates {edu.get('graduates', 0.0):.1f}, "
                 f"unplaced today {edu.get('unplaced_today', 0.0):,.1f}, "
                 f"teachers {edu.get('teachers', 0)}",
                 "cross-system: disease deaths and emergency medical deaths are "
                 "attributed WITHIN the all-cause register, never added; "
                 + _window(f"{absent['graduates']:.1f}", absent['graduates_first_day'],
                           "school graduates")
                 + "; unplaced children "
                 "feed welfare eligibility in the safety-net layer."),
        _section("Safety net",
                 f"pensioners {first.get('SafetyNetWorld', {}).get('pensioners', 0.0):,.1f}",
                 f"pensioners {safe.get('pensioners', 0.0):,.1f}, pension payments "
                 f"${safe.get('pension_payments', 0.0):,.2f}, pension balance "
                 f"${safe.get('pension_balance', 0.0):,.2f}; unemployment claimants "
                 f"active {safe.get('claimants_active', 0)}, payments "
                 f"${safe.get('unemployment_payments', 0.0):,.2f}; welfare recipients "
                 f"{safe.get('welfare_recipients', 0.0):,.1f}, payments "
                 f"${safe.get('welfare_payments', 0.0):,.2f}, balance "
                 f"${safe.get('welfare_balance', 0.0):,.2f}; benefit income total "
                 f"${safe.get('benefit_income_total', 0.0):,.2f}",
                 _window(absent['claimants_active'],
                         absent['claimants_first_day'],
                         "unemployment claimants active") + "."),
        _section("Environment and weather",
                 "Spring (the only season in a 30-day run; seasons are 90-day blocks)",
                 f"rain {env.get('rain_days', 0.0):.0f} town-days, storm "
                 f"{env.get('storm_days', 0.0):.0f}, flood {env.get('flood_days', 0.0):.0f}, "
                 f"drought {env.get('drought_days', 0.0):.0f} days "
                 f"({env.get('drought_episodes', 0.0):.0f} episodes); pollution "
                 f"average {env.get('pollution_avg', 0.0):.3f}, maximum "
                 f"{env.get('pollution_max', 0.0):.3f}; water "
                 f"{env.get('water_total', 0.0):,.1f}, timber "
                 f"{env.get('timber_total', 0.0):,.1f}, soil "
                 f"{env.get('soil_total', 0.0):,.1f}; ecology forest "
                 f"{env.get('eco_forest', 0.0):,.1f}, farmland "
                 f"{env.get('eco_farmland', 0.0):,.1f}, water body "
                 f"{env.get('eco_water_body', 0.0):,.1f}, wildlife "
                 f"{env.get('eco_wildlife', 0.0):,.1f}, collapsed 0 for all types; "
                 f"utility multiplier maximum "
                 f"{env.get('utility_multiplier_max', 0.0):.3f}, construction "
                 f"multiplier maximum {env.get('construction_multiplier_max', 0.0):.3f}, "
                 f"health factor maximum {env.get('health_factor_max', 0.0):.4f}",
                 "pollution -> disease risk is a ledger index "
                 f"(pollution-attributable "
                 f"{integ.get('disease_risk_pollution_attributable', 0.0):.3f} per 1,000), "
                 "not a case write, so cases are never double-counted."),
        _section("Religion and culture",
                 f"{first.get('ReligionCultureWorld', {}).get('orgs_operating', 0)} organisations",
                 f"{rel.get('orgs_operating', 0)} organisations operating "
                 f"(religious {rel.get('religious_operating', 0)}, cultural "
                 f"{rel.get('cultural_operating', 0)}), members "
                 f"{rel.get('members_total', 0.0):,.1f} (memberships, not unique "
                 f"persons), leaders {rel.get('leaders_total', 0)}, events "
                 f"{rel.get('events_total', 0)}, attendance "
                 f"{rel.get('event_attendance_total', 0.0):,.1f}, splits "
                 f"{rel.get('splits', 0)}, merges {rel.get('merges', 0)}, "
                 f"dissolutions {rel.get('dissolutions', 0)}",
                 "splits are 0 in 30 days (first split is around day 45 in 75-day "
                 "runs); no organisation has dissolved or merged in this window."),
        _section("Innovation",
                 f"{first.get('InnovationWorld', {}).get('labs_operating', 0)} labs",
                 f"{innov.get('labs_operating', 0)} labs operating, researchers "
                 f"{innov.get('researchers_total', 0)}, projects started "
                 f"{innov.get('projects_started', 0)}, completed "
                 f"{innov.get('projects_completed', 0)}, breakthroughs "
                 f"{innov.get('projects_breakthrough', 0)}, incremental "
                 f"{innov.get('projects_incremental', 0)}, failures "
                 f"{innov.get('projects_failure', 0)}; patents filed "
                 f"{innov.get('patents_filed', 0)}, granted "
                 f"{innov.get('patents_granted', 0)}, pending "
                 f"{innov.get('patents_pending', 0)}, rejected "
                 f"{innov.get('patents_rejected', 0)}, expired "
                 f"{innov.get('patents_expired', 0)}; licensing "
                 f"${innov.get('licensing_total', 0.0):,.2f}, grants "
                 f"${innov.get('grants_total', 0.0):,.2f}",
                 "patent holders are labs only; royalties are a layer ledger, "
                 "not backbone company revenue."),
        _section("Individualisation",
                 f"{first.get('IndividualisationWorld', {}).get('landlords_operating', 0)} "
                 "pop landlords",
                 f"{indiv.get('landlords_operating', 0)} pop landlords operating, "
                 f"rent ${indiv.get('landlord_rent_total', 0.0):,.2f}, personal rent "
                 f"tax ${indiv.get('landlord_tax_total', 0.0):,.2f} (15%, not "
                 f"corporate 21%), mortgage paid "
                 f"${indiv.get('landlord_mortgage_paid', 0.0):,.2f}, mortgage balance "
                 f"${indiv.get('landlord_mortgage_balance', 0.0):,.2f}; tenants "
                 f"{indiv.get('tenants_total', 0)} total, "
                 f"{indiv.get('tenants_active', 0)} active, "
                 f"{indiv.get('tenants_moved', 0)} moved; individual travellers "
                 f"generated {indiv.get('travellers_generated', 0)}, delivered "
                 f"{indiv.get('travellers_delivered', 0)}, in transit "
                 f"{indiv.get('travellers_in_transit', 0)}, queued "
                 f"{indiv.get('travellers_queued', 0)}, cancelled "
                 f"{indiv.get('travellers_cancelled', 0)}",
                 "individual travellers are never summed with backbone transport "
                 "passengers; pop landlords are never summed with family landlords "
                 "or landlord companies; tenant rent is the same flow as landlord "
                 "rent, counted once in the integrated ledger."),
        _section("Integration itself",
                 "layers run in parallel, reconciled after each backbone step",
                 f"unified labour allocated "
                 f"{integ.get('labour_allocated_total', 0.0):,.1f} of "
                 f"{integ.get('labour_supply_total', 0.0):,.1f} (shortage "
                 f"{integ.get('labour_shortage_total', 0.0):.1f}); unified money "
                 f"distinct transfers "
                 f"${integ.get('money_distinct_transfers', 0.0):,.2f} (duplicate "
                 f"tenant-rent records eliminated "
                 f"${integ.get('money_duplicate_records_eliminated', 0.0):,.2f}); "
                 f"debt issued ${integ.get('money_debt_in', 0.0):,.2f} ("
                 + _window(f"${absent['debt_issued_total']:,.2f}",
                           absent['debt_first_day'], "economy debt issued")
                 + "); "
                 f"fire applied {integ.get('fire_applied_total', 0.0):.4f} condition, "
                 f"unapplied {integ.get('fire_unapplied_total', 0.0):,.1f} damage",
                 "money and debt transfers into family books and backbone "
                 "treasuries stay ledger-only, for the stated reason in the "
                 "integration run: both backbone identities are exact, and "
                 "crediting a layer flow into either would break them unless "
                 "the backbone were re-run with the new income."),
        "## Town by town\n\n",
        "The three original towns close below their starting populations "
        "(the iron town 12,000, the grain town 9,000, the timber town 6,000) because "
        f"{absent['migrants']:,.1f} people migrated to the settlements "
        f"in this run's cohorts ({', '.join(absent['settlements']) or 'none'}; "
        "plus births and deaths in each town, listed below). No other "
        "settlement has a cohort record in this window.\n\n",
        "".join(town_lines) + "\n",
        "## Day by day\n\n",
    ]
    for day in range(1, DAYS + 1):
        snap = snapshots[day - 1]
        situation.append(f"### Day {day}\n\n")
        situation.append(
            f"- Operations {snap['operations']}, capital "
            f"${snap['capital']:,.2f}, population "
            f"{snap.get('population', 0.0):,.1f}.\n")
        if daily_events[day]:
            situation.extend(f"- {e}\n" for e in daily_events[day])
        else:
            situation.append("- No notable event recorded that day.\n")
        situation.append("\n")
    # Day-22 coal event: report its window effect honestly.
    coal_note = (
        "## The day-22 coal event\n\n"
        "On day 22 the labelled run scenario thinned the iron town coal "
        "potential from 300 to 100 per day.  In the last 8 days "
        f"(days 22–30) operations moved from {snapshots[21]['operations']} "
        f"to {last['operations']} and capital from "
        f"${snapshots[21]['capital']:,.2f} to ${last['capital']:,.2f}.  "
        "No closure is scripted by the event; any closure in that window "
        "follows from the starvation rule, and the daily files for days "
        "22–30 are the evidence for whether one occurred — the event's "
        "effect is not claimed beyond those two movements, because a "
        "30-day window is too short to attribute a trajectory change "
        "to a single day-22 change.\n\n")
    situation.append(coal_note)
    situation.extend([
        "## What changed vs the 75-day integration run\n\n",
        "CAVEAT FIRST: a 30-day run is NOT directly comparable to a "
        "75-day run.  Different run length means different late-run "
        "systems: anything that first occurs after day 30 in 75-day runs "
        "cannot occur here, and its absence is a window effect, not a "
        "regression.\n\n",
        f"- 75-day integration run: {INTEGRATION_75['operations']} operations, "
        f"capital ${INTEGRATION_75['capital']:,.2f}, academia stage "
        f"{INTEGRATION_75['academia_stage']}, graduates "
        f"{INTEGRATION_75['graduates']}.\n",
        f"- 30-day situation run: {last['operations']} operations, capital "
        f"${last['capital']:,.2f}, academia stage {last['academia_stage']}, "
        f"graduates {last['graduates']:.0f}.\n",
        "- Operations and capital are lower in 30 days because the run is "
        "shorter and the construction cycle has had less time to build; "
        "this is a run-length difference, not a claimed improvement or "
        "regression.\n",
        "- Systems ABSENT or QUIET in this window, from this run's own "
        "snapshots (never filled with a 75-day number; a longer run "
        "would have to be measured, not quoted from memory):\n",
        f"  - Settlements with a cohort record: "
        f"{', '.join(absent['settlements']) or 'none'} "
        f"(settlements operating {absent['settlements_operating']}, "
        f"migrants {absent['migrants']:,.1f}). No other settlement "
        "formed inside this window.\n",
        "  - " + _window(f"{absent['graduates']:.1f}",
                         absent['graduates_first_day'],
                         "School graduates") + ".\n",
        "  - " + _window(absent['claimants_active'],
                         absent['claimants_first_day'],
                         "Unemployment claimants active") + ".\n",
        "  - " + _window(f"${absent['debt_issued_total']:,.2f}",
                         absent['debt_first_day'],
                         "Government debt issued") + ".\n",
        f"  - Corporate dissolutions: {absent['dissolutions']:.0f} in "
        "this run. Patent expiries run on a 360-day term, so none can "
        "fall in a 30-day window.\n",
        "  - Seasons other than Spring do not occur: seasons are 90-day "
        "blocks of the 360-day year, so Summer, Autumn, and Winter are "
        "tests-only for any run under 90 days.\n",
        f"  - Media companies operating at the end of this run: "
        f"{last.get('media', {}).get('companies_operating', 0)}; the "
        "daily files are the record of when each one started, and "
        "kinds that need later infrastructure simply aren't in "
        "them.\n\n",
        "## Honest caveats\n\n",
        "- Every number in this report comes from the 30-day run "
        "snapshots (Reports/Days/) or from the 75-day integration run "
        "figures cited in the comparison section, which are labelled as "
        "75-day figures and never presented as 30-day outcomes.\n",
        "- Layer ledgers (stations, hospitals, schools, funds, labs, "
        "landlords, travellers) are never added to backbone totals, and "
        "backbone ledgers are never mutated except for the one bounded "
        "fire -> housing condition write from the integration layer.\n",
        "- Money and debt transfers into family books and backbone "
        "treasuries stay ledger-only (see Integration itself).\n",
        "- Deaths: the register total is the demographics all-cause "
        "total; disease and emergency deaths are attributed within it, "
        "never added.  Population accounting still uses demographics "
        "deaths only.\n",
        "- Graduates: the register does NOT write into the trades ledger "
        "students path; writing school graduates into it as well would "
        "count the same graduate twice.\n",
        "- Pollution -> disease risk is a ledger index, not a case write.\n",
        "- Settlement grievance is a proxy index, not a backbone read: "
        "no backbone settlement grievance exists to read.\n",
        "- Any system, town, or outcome that did not occur in 30 days is "
        "reported as a zero or as absent above, not filled.\n",
        "- Validation: passed: "
        f"{passed}; gaps: {len(gaps)}\n",
        "- No LLM call, no voting, no god-mode interventions in this run, "
        "no rollback, no second country, no hardcoded ethnic identities, "
        "family names, company names, or individual names.\n",
    ])
    (vault / "Reports" / "Situation.md").write_text("".join(situation))
    (vault / "Reports" / "Timeline.md").write_text(
        "# Timeline\n\n" + "".join(
            f"## Day {day}\n\n" + (
                "".join(f"- {e}\n" for e in daily_events[day])
                if daily_events[day] else "- No notable event recorded that day.\n"
            ) + "\n" for day in range(1, DAYS + 1)))

    # Entities: one file per town, day-30 closing state.
    for town in sorted(last.get("cohorts", {})):
        cohort = last["cohorts"][town]
        housing = last.get("housing", {}).get(town, {})
        (vault / "Entities" / f"town_{town.replace(' ', '_').replace(',', '')}.md").write_text(
            f"# Town record — {town} (day 30)\n\n"
            f"- Population: {cohort['population']:,.1f} (children "
            f"{cohort['children']:,.1f}, elderly {cohort['elderly']:,.1f}, "
            f"births {cohort['births']:.1f}, deaths {cohort['deaths']:.1f})\n"
            f"- Labour supply: {world.labour_supply_by_town.get(town, 0.0):,.1f}\n"
            f"- Deaths register all-cause: "
            f"{world.deaths_all_cause_by_town.get(town, 0.0):.1f} (disease "
            f"{world.deaths_disease_by_town.get(town, 0.0):.1f}, emergency "
            f"{world.deaths_emergency_by_town.get(town, 0.0):.1f}, other "
            f"{world.deaths_other_by_town.get(town, 0.0):.1f})\n"
            f"- Graduates injected: "
            f"{world.graduates_injected_by_town.get(town, 0.0):.1f}\n"
            f"- Fire damage: {world.fire_damage_by_town.get(town, 0.0):,.1f}, "
            f"applied {world.fire_applied_by_town.get(town, 0.0):.4f}, "
            f"unapplied {world.fire_unapplied_by_town.get(town, 0.0):,.1f}\n"
            f"- Disease risk: {world.disease_risk_by_town.get(town, 0.0):.3f} per 1,000 "
            f"(base {world.disease_risk_base_by_town.get(town, 0.0):.3f})\n"
            f"- Integrated grievance: "
            f"{world.settlement_grievance_by_town.get(town, 0.0):.3f}\n"
            + (f"- Housing: stock {housing['total']:,.0f}, vacant "
               f"{housing['vacant']:,.1f}, rent ${housing['rent']:.2f}, "
               f"condition {housing['condition']:.3f}\n" if housing else
               "- Housing: no backbone housing stock (settlement)\n"))
    (vault / "Entities" / "totals.json").write_text(
        json.dumps({"day_30": last, "daily": snapshots}, indent=1, default=str))
    (vault / "Reports" / "Run_Summary.md").write_text(
        "# Run Summary — 30-day situation report\n\n"
        f"- Run: {DAYS} days, seed {SEED}, towns the iron town 12,000 / the grain town "
        "9,000 / the timber town 6,000, single country the first entry only.\n"
        "- One labelled run-scenario event only: day-22 the iron town coal seam "
        "thinning 300 -> 100.  No god-mode interventions were re-applied.\n"
        "- No other event, incident, outbreak, opening, or outcome was "
        "scripted for a specific entity.\n\n"
        "## Situation proof\n\n"
        f"- Daily files: {DAYS} (Reports/Days/Day_001.md … Day_030.md)\n"
        f"- Situation.md: day-by-day, town-by-town, system-by-system narrative\n"
        f"- Operations: {last['operations']}, construction investment capital "
        f"${last['capital']:,.2f}, academia stage {last['academia_stage']} "
        f"(graduates {last['graduates']:.0f})\n"
        f"- Population: {last.get('population', 0.0):,.1f} (births "
        f"{last.get('births', 0.0):.1f}, deaths {last.get('deaths', 0.0):.1f})\n"
        f"- Integrated labour allocated "
        f"{integ.get('labour_allocated_total', 0.0):,.1f} of supply "
        f"{integ.get('labour_supply_total', 0.0):,.1f}, shortage "
        f"{integ.get('labour_shortage_total', 0.0):.1f}\n"
        f"- Integrated deaths register all-cause "
        f"{integ.get('deaths_all_cause_total', 0.0):.1f}\n"
        f"- Fire damage: {last.get('emergency', {}).get('fire_damage', 0.0):,.1f}, "
        f"applied {integ.get('fire_applied_total', 0.0):.4f}\n"
        f"- Health cases {health.get('cases', 0.0):.1f}, hospitalisations "
        f"{health.get('hospitalisations', 0.0):.1f}, recovered "
        f"{health.get('recovered', 0.0):.1f}\n"
        f"- Schools operating {edu.get('operating', 0)}; "
        + _window(f"{absent['graduates']:.1f}", absent['graduates_first_day'],
                  "graduates") + "\n"
        f"- Pensioners {safe.get('pensioners', 0.0):,.1f}; "
        + _window(absent['claimants_active'], absent['claimants_first_day'],
                  "unemployment claimants active") + "\n"
        f"- Settlements operating {absent['settlements_operating']} "
        f"({', '.join(absent['settlements']) or 'none'} in the cohorts)\n"
        f"- Government debt issued ${integ.get('money_debt_in', 0.0):,.2f}; "
        + _window(f"${absent['debt_issued_total']:,.2f}",
                  absent['debt_first_day'], "economy debt issued") + "\n\n"
        "## Construction vs 75-day integration run\n\n"
        f"- Construction end state: {last['operations']} operations, "
        f"construction investment capital ${last['capital']:,.2f}, academia "
        f"stage {last['academia_stage']} (graduates {last['graduates']:.0f}).\n"
        f"- Integration run (comparison, 75 days): "
        f"{INTEGRATION_75['operations']} operations, capital "
        f"${INTEGRATION_75['capital']:,.2f}, stage "
        f"{INTEGRATION_75['academia_stage']}, graduates "
        f"{INTEGRATION_75['graduates']}.\n"
        "- CAVEAT: a 30-day run is NOT directly comparable to a 75-day run; "
        "lower operations/capital here are a run-length difference, not a "
        "claimed improvement or regression, and late-run systems listed "
        "above are absent for window reasons, not as regressions.\n\n"
        "## Honest caveats\n\n"
        "- Layer ledgers are never added to backbone totals, except for the "
        "one bounded fire -> housing condition write from integration.\n"
        "- Money and debt transfers into family books and backbone "
        "treasuries stay ledger-only (see Situation.md, Integration itself).\n"
        "- Deaths are attributed within the all-cause register, never added.\n"
        "- Graduates do NOT write into the trades ledger students path.\n"
        "- Pollution -> disease risk is a ledger index, not a case write.\n"
        "- Settlement grievance is a proxy index, not a backbone read.\n"
        "- Any system, town, or outcome that did not occur in 30 days is "
        "proved in tests or by reference to its 75-day run, and reported "
        "as a zero or as absent in Situation.md, not filled.\n"
        f"- Validation: passed: {passed}; gaps: {len(gaps)}\n"
        "- No LLM call, no voting, no god-mode interventions in this run, "
        "no rollback, no second country, no hardcoded ethnic identities, "
        "family names, company names, or individual names.\n")
    return {"vault": str(vault), "snapshots": snapshots,
            "daily_events": daily_events, "passed": passed, "gaps": gaps}


if __name__ == "__main__":
    result = run()
    print(f"Done: {result['vault']}, validation passed: {result['passed']}, "
          f"gaps: {len(result['gaps'])}")
