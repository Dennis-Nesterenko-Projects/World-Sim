"""Corruption as a modelled system — on top of the expansion backbone.

NEW script and NEW vault only.  It does NOT overwrite any
existing vault or run_*.py.

Backbone: CorruptionWorld (ExpansionWorld on MediaWorld on
TransportWorld on PropertyWorld on InsuranceWorld on
HousingWorld: unified + governments + institutions +
services + courts/trades/classes/cultures +
companies/corporations + exchange + bracket taxes +
utilities + generalised waste hauling + communication/tech
from 1995 + all three budgets + families/dynasties +
housing + insurance/loss history + property management/
brokerage/individual landlords + transport/travellers/
accommodation + media + in-country expansion).

ONE scripted run scenario event, labelled: day-22 the iron town
coal seam thinning (300 -> 100), as in previous runs.  No
bribe, corrupt decision, detection, or punishment is
scripted for a specific entity.

Run:  python run_corruption.py
Vault: Corruption_Vault/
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


from world_sim.corruption import CorruptionWorld
from world_sim.services import TOWNS, TOWN_POPULATION
from world_sim.unified_world import UnifiedEvent
from runners.run_evidence_common import emit_vault_conservation

VAULT = VAULTS_ROOT / "Corruption_Vault"
DAYS = 75
SEED = 20261024


def run() -> None:
    world = CorruptionWorld(seed=SEED)
    cw = world.cw
    VAULT.mkdir(exist_ok=True)
    (VAULT / "Entities").mkdir(exist_ok=True)
    (VAULT / "Reports").mkdir(exist_ok=True)
    (VAULT / "Reports" / "Days").mkdir(exist_ok=True)

    daily = []
    seen_decisions = set()
    firsts = {}
    first_decision = None

    def note_first(key, day, value):
        if key not in firsts:
            firsts[key] = (day, value)

    print("Day | Ops | Decisions | Convicted | Payments | Fines paid | Waived")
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
        for dec in world.decisions:
            if first_decision is None:
                first_decision = (day, f"{dec.kind} in {dec.town}: "
                                  f"${dec.payment:,.2f} from {dec.payer_name} "
                                  f"to {dec.holder_name}")
            if dec.decision_id not in seen_decisions:
                seen_decisions.add(dec.decision_id)
                (VAULT / "Entities" / f"decision_{dec.decision_id}.md").write_text(
                    f"# Corrupt decision — {dec.decision_id}\n\n"
                    f"- Day: {dec.day}, town: {dec.town}, kind: {dec.kind}\n"
                    f"- Payer: {dec.payer_name} ({dec.payer_company_id}), "
                    f"payment: ${dec.payment:,.2f}, payer cash "
                    f"${dec.payer_cash_before:,.2f} -> ${dec.payer_cash_after:,.2f}\n"
                    f"- Authority: {dec.authority_id}, holder: {dec.holder_name}\n"
                    f"- Status: {dec.status}\n"
                    f"- Detail: {dec.outcome_detail}\n")
            note_first(f"decision_{dec.kind}", day,
                       f"{dec.kind} in {dec.town}: ${dec.payment:,.2f} "
                       f"from {dec.payer_name} to {dec.holder_name}")
            if dec.status == "convicted":
                note_first(f"conviction_{dec.kind}", day,
                           f"{dec.kind} in {dec.town}: fine paid "
                           f"${dec.fine_paid:,.2f}, unpaid ${dec.fine_unpaid:,.2f}")
        by_kind = world.decisions_by_kind()
        snap = {
            "day": day, "ops": len(cw.operations), "capital": cw.capital,
            "academia": cw.academia_stage,
            "decisions": len(world.decisions),
            "convicted": sum(1 for d in world.decisions if d.status == "convicted"),
            "detected": sum(1 for d in world.decisions if d.status in ("detected", "convicted")),
            "payments": world.payments_total,
            "fines_paid": world.fines_paid_total,
            "waived": world.waived_total,
            "outcome_changed": sum(1 for d in world.decisions if d.outcome_changed),
        }
        daily.append(snap)
        (VAULT / "Reports" / "Days" / f"Day_{day:03d}.md").write_text(
            f"# Day {day}\n\n"
            f"- Operations: {snap['ops']}, construction investment capital: ${snap['capital']:,.2f}, academia stage: {snap['academia']}\n"
            f"- Corrupt decisions: {snap['decisions']} (outcome-changed {snap['outcome_changed']}, "
            f"detected {snap['detected']}, convicted {snap['convicted']})\n"
            f"- Payments: ${snap['payments']:,.2f}, fines paid: ${snap['fines_paid']:,.2f}, tax waived: ${snap['waived']:,.2f}\n")
        if day % 15 == 0 or day == DAYS:
            print(f"{day} | {snap['ops']} | {snap['decisions']} | {snap['convicted']} | "
                  f"${snap['payments']:,.0f} | ${snap['fines_paid']:,.0f} | ${snap['waived']:,.0f}")

    passed, checks, gaps = world.validate()
    emit_vault_conservation(VAULT, world)
    (VAULT / "Reports" / "Validation.md").write_text(
        "# Validation\n\n"
        f"- Passed: {passed}\n- Gaps: {len(gaps)}\n\n"
        "## Gaps\n\n" + ("\n".join(f"- {g}" for g in gaps) + "\n" if gaps else "- none\n") +
        "\n## Checks\n\n" + "\n".join(f"- {c}" for c in checks) + "\n")

    by_kind = world.decisions_by_kind()
    lines = ["# Corruption — payments, decisions, detection, consequences\n\n",
             "Corruption is a general mechanism, not a preset scandal list: an "
             "interested company pays an office-holder with discretion over a "
             "decision (permit, utility privatisation, corporate tax), the "
             "decision changes in the payer's favour, detection is a daily "
             "draw whose probability moves with oversight, media credibility, "
             "court legitimacy, and grievance, and conviction (after a "
             "3-day investigation) fines 2x the payment from the holder's "
             "benefit ledger into the authority government's treasury and "
             "sanctions the holder (influence -0.20, approval -0.30, "
             "authority trust -0.15).  Utility privatisation by payment is "
             "reported separately from privatisation by the policy proxy "
             "(faction >= 0.80 + trust < 0.40); the policy path is NOT "
             "re-labelled as corruption.  The holder benefit ledger is this "
             "layer's account, because backbone office-holders have no cash "
             "account of their own; fines unpaid for lack of benefit funds "
             "are reported, never taken from elsewhere.\n\n",
             "## Decisions by kind\n\n"]
    for kind, decs in by_kind.items():
        lines.append(f"- {kind}: {len(decs)} decisions, payments "
                     f"${sum(d.payment for d in decs):,.2f}, outcome-changed "
                     f"{sum(1 for d in decs if d.outcome_changed)}, detected "
                     f"{sum(1 for d in decs if d.status in ('detected', 'convicted'))}, "
                     f"convicted {sum(1 for d in decs if d.status == 'convicted')}, "
                     f"fines paid ${sum(d.fine_paid for d in decs):,.2f}\n")
    lines.append("\n## Decisions by town\n\n")
    for town in TOWNS:
        decs = [d for d in world.decisions if d.town == town]
        lines.append(f"- {town}: {len(decs)} decisions, payments "
                     f"${sum(d.payment for d in decs):,.2f}, outcome-changed "
                     f"{sum(1 for d in decs if d.outcome_changed)}, convicted "
                     f"{sum(1 for d in decs if d.status == 'convicted')}\n")
    lines.append("\n## All decisions\n\n")
    for dec in world.decisions:
        extra = ""
        if dec.detected_day:
            extra += f", detected day {dec.detected_day}"
        if dec.convicted_day:
            extra += (f", convicted day {dec.convicted_day}, fine due "
                      f"${dec.fine_due:,.2f}, paid ${dec.fine_paid:,.2f}, "
                      f"unpaid ${dec.fine_unpaid:,.2f}")
        if dec.waived_amount:
            extra += f", tax waived ${dec.waived_amount:,.2f}"
        lines.append(f"- Day {dec.day} {dec.kind} in {dec.town}: {dec.payer_name} "
                     f"paid ${dec.payment:,.2f} to {dec.holder_name} "
                     f"({dec.authority_id}); status {dec.status}{extra}; "
                     f"outcome-changed {dec.outcome_changed}; {dec.outcome_detail}\n")
    if not world.decisions:
        lines.append("- none\n")
    lines.append("\n## Privatisation: corruption-driven vs policy-driven\n\n")
    for u in world.comp.utilities:
        if u.ownership == "private":
            path = ("corruption" if (u.town, u.kind) in world._corrupt_privatised
                    else "policy proxy")
            lines.append(f"- {u.town} {u.kind}: private, day {u.privatised_day}, "
                         f"path {path}, price x{u.price_multiplier:.2f}, "
                         f"billed total ${u.billed_total:,.2f}\n")
        else:
            lines.append(f"- {u.town} {u.kind}: public, price x{u.price_multiplier:.2f}, "
                         f"billed total ${u.billed_total:,.2f}\n")
    lines.append("\n## Benefit ledgers and fines\n\n")
    for auth, held in sorted(world.benefit_ledger.items()):
        gov = world.gov.governments.get(auth)
        lines.append(f"- {auth} ({gov.name if gov is not None else auth}): "
                     f"benefits held ${held:,.2f}, fines received "
                     f"${world.gov_fine_revenue.get(auth, 0.0):,.2f}\n")
    lines.append(f"\n- Payments total: ${world.payments_total:,.2f} = benefits held "
                 f"${sum(world.benefit_ledger.values()):,.2f} + fines paid "
                 f"${world.fines_paid_total:,.2f}; fines unpaid "
                 f"${world.fines_unpaid_total:,.2f}; tax waived "
                 f"${world.waived_total:,.2f}\n")
    lines.append("\n## Corruption events\n\n")
    for e in world.events:
        lines.append(f"- {e}\n")
    (VAULT / "Reports" / "Corruption.md").write_text("".join(lines))

    lines = ["# Timeline\n\n"]
    for snap in daily:
        lines.append(f"- Day {snap['day']}: ops {snap['ops']}, capital ${snap['capital']:,.0f}, academia stage {snap['academia']}, "
                     f"decisions {snap['decisions']}, outcome-changed {snap['outcome_changed']}, "
                     f"detected {snap['detected']}, convicted {snap['convicted']}, "
                     f"payments ${snap['payments']:,.0f}\n")
    lines.append("\n## Firsts\n\n")
    for key, (day, value) in sorted(firsts.items(), key=lambda kv: kv[1][0]):
        lines.append(f"- {key}: day {day}: {value}\n")
    lines.append("\n## Corruption events\n\n")
    for e in world.events:
        lines.append(f"- {e}\n")
    (VAULT / "Reports" / "Timeline.md").write_text("".join(lines))

    ops = len(cw.operations)
    (VAULT / "Reports" / "Run_Summary.md").write_text(
        "# Run Summary — Corruption as a modelled system\n\n"
        f"- Run: {DAYS} days, seed {SEED}, towns the iron town 12,000 / the grain town 9,000 / the timber town 6,000, single country the first entry only.\n"
        f"- One labelled run-scenario event only: day-22 the iron town coal seam thinning 300 -> 100.\n"
        f"- No bribe, corrupt decision, detection, or punishment was scripted for a specific entity.\n\n"
        "## Corruption proof\n\n"
        f"- Corrupt decisions: {len(world.decisions)}; outcome-changed: "
        f"{sum(1 for d in world.decisions if d.outcome_changed)}; detected: "
        f"{sum(1 for d in world.decisions if d.status in ('detected', 'convicted'))}; convicted: "
        f"{sum(1 for d in world.decisions if d.status == 'convicted')}.\n"
        f"- Payments total: ${world.payments_total:,.2f}; benefits held: "
        f"${sum(world.benefit_ledger.values()):,.2f}; fines paid: "
        f"${world.fines_paid_total:,.2f}; fines unpaid: ${world.fines_unpaid_total:,.2f}; "
        f"tax waived: ${world.waived_total:,.2f}.\n"
        f"- Decisions by kind: { {k: len(v) for k, v in by_kind.items()} }; "
        f"outcome-changed by kind: { {k: sum(1 for d in v if d.outcome_changed) for k, v in by_kind.items()} }.\n"
        f"- Decisions by town: { {t: sum(1 for d in world.decisions if d.town == t) for t in TOWNS} }.\n"
        f"- First decision: {first_decision or 'none'}.\n"
        f"- Corruption-driven privatisations: {len(world._corrupt_privatised)}; "
        f"policy-driven privatisations: {len(world.policy_privatised_utilities())}.\n\n"
        "## Construction vs expansion run\n\n"
        f"- Construction end state: {ops} operations, construction investment capital ${cw.capital:,.2f}, academia stage {cw.academia_stage} (graduates {cw.graduates_total:.0f}).\n"
        f"- Expansion run (comparison): 164 operations, stage 4, capital $37,171.74, 2 settlements, 1,976 migrants.\n\n"
        "## Honest caveats\n\n"
        "- The holder benefit ledger is this layer's account; backbone office-holders have no cash account, so benefits are not a family or government treasury receipt until a fine is paid into a government treasury.\n"
        "- A permit flip is not a guaranteed site: the corrupt reapplication still faces backbone scoring, review time, and construction.\n"
        "- Tax waivers waive corporate tax only, for one backbone day, and only if tax is actually due; waivers expiring unused are reported, not filled.\n"
        "- Any decision kind, town, detection, or conviction that did not occur in the run is proved in tests only and reported as a zero, not filled.\n"
        f"- Validation: {'passed' if passed else 'FAILED'}; gaps: {gaps}\n"
        "- No LLM call, no voting, no god-mode, no rollback, no second country, no hardcoded ethnic identities, family names, company names, or corrupt-actor names.\n")

    print(f"\nDone. Vault: {VAULT}")
    print(f"Ops {ops}, capital ${cw.capital:,.2f}, academia {cw.academia_stage}, "
          f"decisions {len(world.decisions)}, convicted "
          f"{sum(1 for d in world.decisions if d.status == 'convicted')}, "
          f"payments ${world.payments_total:,.2f}, validate {passed}")


if __name__ == "__main__":
    run()
