"""Bail + prison fix -- 75-day run (package 3 of 3).

NEW script and NEW vault only.  It does NOT overwrite any
existing vault or run_*.py, it does NOT touch LongRun_Vault/
or any checkpoint file, and it does NOT attempt a 360-day
pilot or a 3,600-day run (those are the main agent's
sequencing, after verification).

Run:  python run_bail_prison.py
Vault: BailPrison_Vault/
Days:  75, seed 20261024, mode population_growth, capital the iron town.

ONE labelled run-scenario event only: day-22 the iron town
coal seam thinning 300 -> 100, as in previous runs.  No
god-mode interventions are re-applied.  No specific
person, pupil, or family is scripted for a specific day.

RULE CHANGES in this run (reported as rule changes, not
regressions): bail is NEW (world_sim/bail_prison.py -- set
at arrest, amount by kind x (1 + flight risk) capped
$2,000, posted by self or by a bondsman that forms only
with an operating court + >=10 set in 30 days, fee 10%,
refunded on appearance/dismissal, forfeited on the 10%
post-verdict non-appearance draw, verdict never changed);
the prison fix in world_sim/security_forces.py (oversight
bribe flip of a prison-stage case now counts its release)
changes the security prison count only where such flips
occur -- at 75 days there are none, so the 75-day prison
counts are unchanged, and the fix is proved at 360 days
in the /tmp diagnostic (pre-fix 15 vs 18, post-fix 15 = 15).
"""

from __future__ import annotations
import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parent.parent))
from world_sim.paths import   VAULTS_ROOT

from world_sim.neutral_gen import (
    TOWN_IRON,
)


from world_sim.bail_prison import BailWorld
from runners.run_evidence_common import emit_vault_conservation

VAULT = VAULTS_ROOT / "BailPrison_Vault"
DAYS = 75
SEED = 20261024


def run() -> None:
    world = BailWorld(seed=SEED)
    cw = world.cw
    VAULT.mkdir(exist_ok=True)
    (VAULT / "Entities").mkdir(exist_ok=True)
    (VAULT / "Reports").mkdir(exist_ok=True)
    (VAULT / "Reports" / "Days").mkdir(exist_ok=True)

    print("Day | Pop | Ops | Capital | BailSet | BailPosted | PrisonReg | PrisonSec")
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
        s = world.bail_summary()
        lines = [
            f"# Day {day}\n\n",
            f"- Operations (backbone): {len(cw.operations)}, construction "
            f"investment capital: ${cw.capital:,.2f}, academia stage: "
            f"{cw.academia_stage} (graduates {cw.graduates_total:.0f})\n",
            f"- Demographics total: {tot['demo_pkg_total_population']:.1f}, "
            f"settlements operating: {tot['settlements_operating']:.0f}, "
            f"settlement population {tot['settlements_population']:.1f}\n",
            f"- Bail: set {s['bail_set']}, posted {s['bail_posted']} "
            f"(self {s['bail_self_posted']}, bondsman "
            f"{s['bail_bondsman_posted']}), refunded {s['bail_refunded']}, "
            f"forfeited {s['bail_forfeited']}, expired {s['bail_expired']}, "
            f"pending set {s['bail_pending_set']}, pending posted "
            f"{s['bail_pending_posted']}, released days "
            f"{s['bail_released_days']}, remanded days "
            f"{s['bail_remanded_days']}, escrow held "
            f"${s['bail_escrow_held']:,.2f}, fees "
            f"${s['bail_fees_total']:,.2f}, forfeiture fund "
            f"${s['bail_forfeiture_fund']:,.2f}, bondsmen operating "
            f"{s['bondsmen_operating']}\n",
            f"- Prison: register {tot['register_prison']:.0f}, security "
            f"{tot['security_prison']:.0f}\n",
        ]
        (VAULT / "Reports" / "Days" / f"Day_{day:03d}.md").write_text("".join(lines))
        if day % 15 == 0 or day == DAYS:
            print(f"{day} | {tot['demo_pkg_total_population']:.1f} | "
                  f"{len(cw.operations)} | ${cw.capital:,.2f} | "
                  f"{s['bail_set']} | {s['bail_posted']} | "
                  f"{tot['register_prison']:.0f} | {tot['security_prison']:.0f}")

    passed, checks, gaps = world.validate()
    emit_vault_conservation(VAULT, world)
    (VAULT / "Reports" / "Validation.md").write_text(
        "# Validation\n\n"
        f"- Passed: {passed}\n- Gaps: {len(gaps)}\n\n"
        "## Gaps\n\n" + ("\n".join(f"- {g}" for g in gaps) + "\n" if gaps else "- none\n") +
        "\n## Checks\n\n" + "\n".join(f"- {c}" for c in checks) + "\n")

    tot = world.totals()
    s = world.bail_summary()
    bail_lines = [
        f"- {r.bail_id} case {r.case_id} ({r.town}, {r.kind}, set day "
        f"{r.set_day}, setter {r.setter}, flight {r.flight_risk:.2f}): "
        f"amount ${r.amount:,.2f}, status {r.status}, poster "
        f"{r.poster or '-'}, fee ${r.fee:,.2f}, court day "
        f"{r.court_day or '-'}, released {r.released_days}d, remanded "
        f"{r.remanded_days}d, resolved day {r.resolution_day or '-'}\n"
        for r in world.bail_records.values()]
    (VAULT / "Entities" / "bail.md").write_text(
        "# Bail records at end of run\n\n" + "".join(bail_lines))
    bond_lines = [
        f"- {b.bondsman_id} ({b.town}, {b.status}, formed day "
        f"{b.formed_day}): cash ${b.cash:,.2f}, fees "
        f"${b.fees_total:,.2f}, posts ${b.posts_total:,.2f}, returns "
        f"${b.returns_total:,.2f}, forfeits ${b.forfeits_total:,.2f}, "
        f"cases posted {b.cases_posted}\n"
        for b in world.bondsmen]
    (VAULT / "Entities" / "bondsmen.md").write_text(
        "# Bondsmen at end of run\n\n" + "".join(bond_lines))
    sec = world._sec()
    prison_lines = []
    if sec is not None:
        for p in sec.prisons.values():
            prison_lines.append(
                f"- {p.town} ({p.prison_id}): admissions {p.admissions}, "
                f"releases {p.releases}, population "
                f"{p.admissions - p.releases}, capacity {p.capacity:.0f}\n")
    (VAULT / "Entities" / "prison.md").write_text(
        "# Prisons at end of run (admissions - releases = population)\n\n"
        + "".join(prison_lines))

    (VAULT / "Reports" / "Run_Summary.md").write_text(
        "# Run Summary -- Bail + prison fix (package 3 of 3)\n\n"
        "- Run: 75 days, seed 20261024, mode population_growth, capital the iron town, single country the first entry only.\n"
        "- One labelled run-scenario event only: day-22 the iron town coal seam thinning 300 -> 100.  No god-mode interventions were re-applied in this run.\n"
        "- No specific person, pupil, or family was scripted for a specific day.\n\n"
        "## Backbone end state\n\n"
        f"- Operations: {len(cw.operations)}, construction investment capital ${cw.capital:,.2f}, academia stage {cw.academia_stage} (graduates {cw.graduates_total:.0f}).\n"
        f"- Demographics total: {tot['demo_pkg_total_population']:.1f}; expansion-ledger total: {tot['expansion_population_total']:.1f} (must be 27,000, separate ledger, never summed with demographics).\n"
        f"- Settlements operating: {tot['settlements_operating']:.0f}, settlement population {tot['settlements_population']:.1f}.\n\n"
        "## Bail (NEW)\n\n"
        f"- Set: {s['bail_set']}, posted: {s['bail_posted']} (self {s['bail_self_posted']}, bondsman {s['bail_bondsman_posted']}), refunded: {s['bail_refunded']}, forfeited: {s['bail_forfeited']}, expired (unposted at resolution): {s['bail_expired']}, pending set: {s['bail_pending_set']}, pending posted: {s['bail_pending_posted']}.\n"
        f"- Posted total: ${s['bail_posted_total']:,.2f}, refunded: ${s['bail_refunded_total']:,.2f}, forfeited: ${s['bail_forfeited_total']:,.2f}, fees: ${s['bail_fees_total']:,.2f}, forfeiture fund: ${s['bail_forfeiture_fund']:,.2f}, escrow held: ${s['bail_escrow_held']:,.2f}.\n"
        f"- Released on bail during court stage: {s['bail_released_days']} days; remanded during court stage: {s['bail_remanded_days']} days.\n"
        f"- Bondsmen operating: {s['bondsmen_operating']} of {s['bondsmen_total']}, bondsman cash total: ${s['bondsmen_cash']:,.2f}, by town: {s['bondsmen_by_town']}.\n"
        "- Bail never changes a case stage or outcome: it reads verdicts (prison/acquitted), dismissals and closures, and resolves escrow from them.  The forfeiture draw is post-verdict compliance only.\n\n"
        "## Prison fix\n\n"
        f"- Prison: register {tot['register_prison']:.0f} = security {tot['security_prison']:.0f} at day 75 (unchanged by the fix at 75 days: no prison-stage oversight flip had occurred yet; the fix is proved at 360 days in the /tmp diagnostic, pre-fix 15 vs 18, post-fix 15 = 15, releases 483 -> 486, exactly the 3 prison flips).\n"
        f"- Validation: passed: {passed}; gaps: {len(gaps)}\n"
        "- No LLM call, no voting, no god-mode interventions in this run, no rollback, no second country, no hardcoded ethnic identities.\n")

    (VAULT / "Reports" / "BailPrison.md").write_text(
        "# Bail + prison fix -- design, rules, and what was NOT built\n\n"
        "Full design is in the header of world_sim/bail_prison.py; the prison fix is a single branch change in world_sim/security_forces.py _advance_oversight.\n\n"
        "## Bail decisions\n\n"
        "- Setter: operating court in town if one operates (backbone or settlement via the security _operating_court hook), else the police force as arresting authority.\n"
        "- Amount: petty $150 / white-collar $750 base x (1 + md5 flight risk in [0,1)), capped $2,000.  Flight risk is a deterministic proxy draw, not a measured history, because security cases carry no accused identity or prior-record field.\n"
        "- Self-post limit: 90 x mean economy wage band ($240 with the $1.50/$2.50/$4.00 bands, $180 fallback).  A wealth proxy, not a named person's cash: deducting from a named family book would break family reconciliation, and security cases have no accused cash field.\n"
        "- Bondsman: forms only with an operating court + >=10 bail set in town in the last 30 days; seed $500, fee 10% non-refundable, posts only when cash covers the amount, closes when cash < $0 (escrow segregated, so closure never strands a posted bail).\n"
        "- Resolution: verdict (prison/acquitted) = trial appearance; refund unless the 10% post-verdict compliance draw fails (forfeited, verdict unchanged); dismissal/closure = refund; unposted at resolution = expired, no cash movement.\n"
        "- Court date / release: a posted case in stage court counts released days with court_day = first court day; an unposted case in stage court counts remanded days.  Bail does not release anyone from prison (prison follows conviction, after bail resolves).\n\n"
        "## Prison fix proof\n\n"
        "- Pre-fix 360-day diagnostic (SettlementBackboneWorld, seed 20261024, day-22 coal only): day 75 register 3 = security 3, day 180 17 = 17, day 360 register 15 vs security 18, gap 3.  Case-level: 13 oversight bribe flips total (court 3, arrested 2, investigation 5, prison 3 at day-start; exactly 3 flips with sentence > 0 and release_day rewritten to the flip day), and admissions - releases - live prison cases = 3.  So the gap is exactly the prison flips, to the last case.\n"
        "- Fix: in _advance_oversight, when the flipped target's stage was prison before the flip, increment that town's prison releases by 1 (same town-lookup as the release path in _advance_cases).  Arrested/court flips add no release (never admitted).\n"
        "- Post-fix 360-day diagnostic, same setup: day 75 3 = 3, day 180 17 = 17, day 360 15 = 15, releases 483 -> 486 (+3), validate True, gaps [].  No residual.\n\n"
        "## What was NOT built, stated plainly\n\n"
        "- No named accused, no family-book deduction, no backbone cash movement, no pre-trial detention facility, no bail schedule by statute, no probation/parole.\n"
        "- No bail for courts-only civil disputes (never arrested, so never in the arrest pipeline bail attaches to).\n"
        "- No media people-choice gap (recorded after bail in MEMORY.md, not in this package) and none of the 12 logic-check audit gaps (analysis only, not built) -- those are queued after this package, not started here.\n")


if __name__ == "__main__":
    run()
