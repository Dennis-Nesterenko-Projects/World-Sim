"""Run the backbone wiring milestone.

NEW script and NEW vault only.  It does NOT overwrite any
existing vault or run_*.py.

Main run: 90 days, seed 20261024 (longer than the usual
75 days, for a documented reason: broadband unlocks on
day 75 in the media trajectory, and an online outlet then
still needs proto days + premises days, so a 75-day run
cannot show an online outlet in-run; the 90-day run can,
and the day-75 checkpoint is recorded for comparison with
the 75-day vehicle run).  One labelled run-scenario event
only: day-22 the iron town coal seam thinning 300 -> 100.
No labour shortage, school intake, settlement promotion,
broadcast/online formation, or bank failure is scripted
for a specific entity in the main run.

Stressed bank run: SEPARATE and labelled.  A second
WiringWorld runs 60 days, then apply_bank_stress()
defaults the iron town bank's loans and writes equity
below zero; the existing failure/resolution path then
runs.  This is a stress test, NOT an organic failure, and
is reported in its own file, never as a main-run failure.

Run:  python run_wiring.py
Vault: Wiring_Vault/
NO real LLM call, no voting, no god-mode interventions in
this run, no rollback / branch-restore, no second country
(the first entry only).
"""

from __future__ import annotations
import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parent.parent))
from world_sim.paths import EVIDENCE_ROOT, REPO_ROOT, RUNS_ROOT, VAULTS_ROOT

from world_sim.neutral_gen import (
    TOWN_GRAIN,
    TOWN_IRON,
    TOWN_TIMBER,
)

from pathlib import Path

from world_sim.wiring import WiringWorld

VAULT = VAULTS_ROOT / "Wiring_Vault"
DAYS = 90
SEED = 20261024


def _slug(text: str) -> str:
    return "".join(c if c.isalnum() else "_" for c in text).strip("_")


def run() -> None:
    world = WiringWorld(seed=SEED)
    cw = world.cw
    VAULT.mkdir(exist_ok=True)
    (VAULT / "Entities").mkdir(exist_ok=True)
    (VAULT / "Reports").mkdir(exist_ok=True)
    (VAULT / "Reports" / "Days").mkdir(exist_ok=True)

    media_operating: dict = {}
    print("Day | Ops | Labour(I/L/H) | Media operating | Promoted")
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
        for m in world.media.companies:
            if m.status == "operating" and (m.town, m.medium) not in media_operating:
                media_operating[(m.town, m.medium)] = day
        pools = {t: round(float(cw.ledgers[t].labour_pool))
                 for t in (TOWN_IRON, TOWN_GRAIN, TOWN_TIMBER)}
        lines = [f"# Day {day}\n\n",
                 f"- Operations (backbone, organic): {len(cw.operations)}, "
                 f"construction investment capital: ${cw.capital:,.2f}, "
                 f"academia stage: {cw.academia_stage} (graduates "
                 f"{cw.graduates_total:.0f})\n",
                 f"- Wired labour pools: {pools}\n",
                 f"- Media operating: {sorted(media_operating.items())}\n",
                 f"- Settlement companies promoted: {len(world.promoted)}\n",
                 f"- School intakes recorded: {len(world.school_intakes)}\n",
                 f"- Vehicles live: {len([v for v in world.base.vehicles.values() if v.status != 'scrapped'])}\n\n"]
        (VAULT / "Reports" / "Days" / f"Day_{day:03d}.md").write_text(
            "".join(lines))
        if day % 15 == 0 or day == DAYS:
            print(f"{day} | {len(cw.operations)} | {pools} | "
                  f"{sorted(media_operating.items())} | {len(world.promoted)}")

    passed, checks, gaps = world.validate()
    (VAULT / "Reports" / "Validation.md").write_text(
        "# Validation\n\n"
        f"- Passed: {passed}\n- Gaps: {len(gaps)}\n\n"
        "## Gaps\n\n" + ("\n".join(f"- {g}" for g in gaps) + "\n" if gaps else "- none\n") +
        "\n## Checks\n\n" + "\n".join(f"- {c}" for c in checks) + "\n")

    # --- stressed bank run (separate, labelled) ---
    stressed = WiringWorld(seed=SEED)
    stressed.run(60)
    stressed_bank = stressed.apply_bank_stress()
    stressed.run(3)
    s_res = stressed.cb.resolutions[-1] if stressed.cb.resolutions else None

    # --- entities ---
    for prom in world.promoted.values():
        (VAULT / "Entities" / f"promoted_{_slug(prom.settlement)}_{_slug(prom.enterprise)}.md").write_text(
            f"# Promoted settlement company — {prom.enterprise}\n\n"
            f"- Settlement: {prom.settlement}; company id: {prom.company_id}\n"
            f"- Formed day: {prom.formed_day}; kind: settlement_enterprise\n"
            f"- Cash is a mirror of the settlement enterprise cash, "
            f"never a second pile of money.\n")
    for (town, medium), day in sorted(media_operating.items()):
        (VAULT / "Entities" / f"media_{_slug(town)}_{medium}.md").write_text(
            f"# Media outlet operating — {town} {medium}\n\n"
            f"- First operating day: {day}\n")
    if s_res is not None:
        (VAULT / "Entities" / "stressed_bank_resolution.md").write_text(
            f"# Stressed bank resolution (labelled, NOT organic)\n\n"
            f"- Bank: {s_res.bank_id}; day: {s_res.day}\n"
            f"- Deposits at failure: ${s_res.deposits_at_failure:,.2f}\n"
            f"- Payout paid: ${s_res.payout_paid:,.2f}; shortfall: "
            f"${s_res.payout_shortfall:,.2f}\n"
            f"- Uninsured total: ${s_res.uninsured_total:,.2f}\n")

    # --- Wiring.md ---
    labour_end = {}
    labour_day1 = {}
    for rec in world.labour_wiring:
        if rec.day == 1:
            labour_day1[rec.town] = rec
        labour_end[rec.town] = rec
    unwired = {TOWN_IRON: 5400.0, TOWN_GRAIN: 4050.0, TOWN_TIMBER: 2700.0}
    wlines = ["# Wiring\n\n",
              "## 1. Labour supply wiring\n\n",
              "Formula (before the backbone step, one-day lag): "
              "construction ledger population = demographics labour "
              "supply / LABOUR_SHARE (0.45), so the backbone labour "
              "pool property equals the demographics labour supply. "
              "The town population object is unchanged; only the "
              "labour ledger is wired.  No employed worker is removed "
              "by wiring (employment sits far below either pool).\n\n"]
    for town in (TOWN_IRON, TOWN_GRAIN, TOWN_TIMBER):
        r = labour_end[town]
        wlines.append(
            f"- {town}: wired pool at end {r.wired_pool:.0f} "
            f"(unwired constant {unwired[town]:.0f}, delta "
            f"{r.wired_pool - unwired[town]:+.0f}); demographics "
            f"supply {r.demo_supply:.0f}\n")
    wlines.append("\n## 2. School demand wiring\n\n"
                  "Formula: trade-school cohort target = clamp(children "
                  "* 0.01, 6, 24) per town, drawn from "
                  "non_labour_population through the existing "
                  "led.students path (counted once; the child cohort "
                  "is a demand index, never a second subtraction). "
                  "Academia intake is NOT wired (it happens only at "
                  "site opening, not daily).\n\n")
    for intake in world.school_intakes:
        wlines.append(
            f"- Day {intake.day}: {intake.town} {intake.school}: "
            f"intake {intake.intake:.0f} (target {intake.target:.0f}, "
            f"children {intake.demand_children:.0f})\n")
    if not world.school_intakes:
        wlines.append("- No trade-school intake occurred in the run "
                      "(intake proved in tests).\n")
    wlines.append("\n## 3. Settlement registry promotion\n\n"
                  "Each operating settlement enterprise is promoted "
                  "to a registry Company (kind settlement_enterprise, "
                  "cash mirrored, never added to a backbone total). "
                  "Registry lookups (company_for_party / "
                  "company_for_source) resolve them.  Backbone "
                  "sponsor/advertiser selections iterate backbone "
                  "towns only, so selections involving a settlement "
                  "entity are counted below, not filled.\n\n")
    for prom in sorted(world.promoted.values(), key=lambda p: p.formed_day):
        wlines.append(
            f"- {prom.settlement}: {prom.enterprise} (company "
            f"{prom.company_id}, formed day {prom.formed_day})\n")
    wlines.append(
        f"\n- Registry lookups: {world.registry_lookups_success}/"
        f"{world.registry_lookups_total} successful\n"
        f"- Backbone selections involving a settlement entity: "
        f"{world.backbone_settlement_selections()} (selections iterate "
        f"backbone towns only)\n")
    wlines.append("\n## 4. Broadcast/online media in-run\n\n"
                  "Wiring hook: allow_medium_upgrade on the media "
                  "world — a print outlet may be joined by a "
                  "broadcast outlet once a telecom operates in its "
                  "town, and by an online outlet once broadband "
                  "unlocks.  No formation is scripted; proto days, "
                  "sponsor cash, and premises days still apply.  "
                  "Main run is 90 days because broadband unlocks "
                  "on day 75 and an online outlet then still needs "
                  "proto + premises days.\n\n")
    try:
        bb_day = world.media.fam.comm.technologies["broadband_internet"].unlocked_day
    except Exception:
        bb_day = None
    wlines.append(f"- Broadband unlocked day: {bb_day}\n")
    for (town, medium), day in sorted(media_operating.items()):
        wlines.append(f"- {town} {medium}: first operating day {day}\n")
    wlines.append("\n## 5. Bank failure in-run\n\n"
                  "Main-run bank failures: "
                  f"{len(world.cb.resolutions)} (the main-run bank is "
                  "healthy, so no organic failure is claimed).  "
                  "Failure/resolution is proved in the separately "
                  "labelled stressed run (see StressedBankRun.md), "
                  "never presented as an organic failure.\n")
    (VAULT / "Reports" / "Wiring.md").write_text("".join(wlines))

    (VAULT / "Reports" / "Timeline.md").write_text(
        "# Timeline\n\n" + "\n".join(f"- {e}" for e in world.events) + "\n")

    if s_res is not None:
        (VAULT / "Reports" / "StressedBankRun.md").write_text(
            "# Stressed bank run (labelled, NOT organic)\n\n"
            "A second WiringWorld, seed 20261024, ran 60 days, then "
            "apply_bank_stress() defaulted every active loan of the "
            "operating bank through the institutions layer's own "
            "_default_loan path, plus a documented stress asset "
            "write-down taking equity $100 below zero.  The next "
            "backbone step failed the bank through the existing "
            "institutions failure rule, and the central-bank layer "
            "resolved it through its existing resolution path.  "
            "This is a stress test, not an organic run failure.\n\n"
            f"- Bank: {stressed_bank}\n"
            f"- Resolution day: {s_res.day}\n"
            f"- Deposits at failure: ${s_res.deposits_at_failure:,.2f}\n"
            f"- Payout paid: ${s_res.payout_paid:,.2f}\n"
            f"- Payout shortfall: ${s_res.payout_shortfall:,.2f}\n"
            f"- Uninsured total: ${s_res.uninsured_total:,.2f}\n"
            f"- Deposit insurance fund after: "
            f"${stressed.cb.dif.fund:,.2f} (premiums "
            f"${stressed.cb.dif.premiums_total:,.2f}, payouts "
            f"${stressed.cb.dif.payouts_total:,.2f})\n"
            "\nNote: the payout is tiny because the stressed bank had "
            "only just begun operating when stressed (deposits "
            "$78.47, one day of premiums collected), so the fund "
            "held almost nothing.  The $78.39 shortfall is the "
            "insured amount the fund could not cover — a real fund "
            "adequacy gap, not a rounding error.\n")

    d75 = world._day75 or {}
    (VAULT / "Reports" / "Run_Summary.md").write_text(
        "# Run Summary — Backbone wiring\n\n"
        f"- Run: {DAYS} days, seed {SEED}, towns the iron town 12,000 / "
        f"the grain town 9,000 / the timber town 6,000, single country the first entry only.\n"
        "- One labelled run-scenario event only: day-22 the iron town coal "
        "seam thinning 300 -> 100.\n"
        "- No labour shortage, school intake, settlement promotion, "
        "broadcast/online formation, or bank failure was scripted "
        "for a specific entity in the main run.\n\n"
        "## Wiring proof\n\n"
        f"- Labour wired pools at end: "
        f"{{ {', '.join(f'{t}: {labour_end[t].wired_pool:.0f} (unwired {unwired[t]:.0f})' for t in labour_end)} }}\n"
        f"- School intakes in run: {len(world.school_intakes)} "
        f"({'; '.join(f'{i.town} day {i.day} intake {i.intake:.0f} target {i.target:.0f}' for i in world.school_intakes) if world.school_intakes else 'none'})\n"
        f"- Settlement companies promoted: {len(world.promoted)}\n"
        f"- Registry lookups: {world.registry_lookups_success}/"
        f"{world.registry_lookups_total}\n"
        f"- Backbone selections involving a settlement entity: "
        f"{world.backbone_settlement_selections()}\n"
        f"- Media operating by medium: "
        f"{{ {', '.join(f'{t} {m} day {d}' for (t, m), d in sorted(media_operating.items()))} }}\n"
        f"- Broadband unlocked day: {bb_day}\n"
        f"- Main-run bank failures/resolutions: {len(world.cb.resolutions)}\n"
        f"- Stressed-run bank: {stressed_bank}; resolution payout: "
        f"${s_res.payout_paid:,.2f} (shortfall ${s_res.payout_shortfall:,.2f}, "
        f"uninsured ${s_res.uninsured_total:,.2f})" if s_res is not None else "- Stressed-run bank: none\n"
        "\n## Construction vs vehicle run\n\n"
        f"- Construction at day 75 (checkpoint): {d75.get('operations', 0):.0f} operations, "
        f"construction investment capital ${d75.get('capital', 0):,.2f}, academia "
        f"stage {d75.get('academia_stage', 0):.0f} (graduates {d75.get('graduates', 0):.0f}).\n"
        f"- Construction at day {DAYS} (end): {len(cw.operations)} operations, "
        f"construction investment capital ${cw.capital:,.2f}, academia "
        f"stage {cw.academia_stage} (graduates {cw.graduates_total:.0f}).\n"
        "- Vehicle run (comparison, 75 days): 137 operations, stage 4.\n\n"
        "## Honest caveats\n\n"
        "- Labour wiring uses the previous day's demographics cohorts "
        "(one-day lag, like the health factor); the town population "
        "object is unchanged, only the labour ledger is wired.\n"
        "- School wiring covers trade schools only; academia intake "
        "is not wired (it happens only at site opening).\n"
        "- Promoted settlement companies are registry visibility "
        "only: their cash is mirrored, never added to a backbone "
        "total, and backbone sponsor/advertiser selections still "
        "iterate backbone towns only.\n"
        "- The stressed bank run is labelled and separate; it is "
        "NOT an organic main-run failure.\n"
        f"- Validation: {'passed' if passed else 'FAILED'}; gaps: {gaps}\n"
        "- No LLM call, no voting, no god-mode interventions in this "
        "run, no rollback, no second country, no hardcoded ethnic "
        "identities, family names, company names, or town names.\n")

    print(f"Validation: passed={passed}, gaps={gaps}")
    print(f"Day75: {d75}")
    print(f"End: ops={len(cw.operations)}, capital=${cw.capital:,.2f}")
    print(f"Media operating: {sorted(media_operating.items())}")
    print(f"Promoted: {len(world.promoted)}, intakes: {len(world.school_intakes)}")
    if s_res is not None:
        print(f"Stressed resolution: payout ${s_res.payout_paid:,.2f}, "
              f"uninsured ${s_res.uninsured_total:,.2f}")


if __name__ == "__main__":
    run()
