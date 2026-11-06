"""Emergent institutions proof run: banks/credit + formal unions.

NEW script and NEW vault only.  It does NOT overwrite
Detailed_Vault/, SupplyChain_Vault/, Demand_Vault/,
Security_Vault/, LLM_Vault/, Generator_Vault/,
Construction_Vault/, Unified_Vault/, Governments_Vault/,
or any existing run_*.py.

Backbone: GovernmentsWorld (unified world + county / state /
country governments, taxes, routed permits, faction policy).
On top of it, world_sim/institutions.py:

* Banks emerge from a proto-practice: enterprises hold idle
  cash (daily operating margins) while construction sites
  stall for capital.  A proto-bank per town tracks active
  days, informal transactions (stalled sites served) and
  capital pooled informally.  Only when all thresholds are
  met does it apply for a government charter (routed permit,
  town level); only on approval does it build premises
  (materials / cost / days, stalled if materials are short);
  only then does it operate, with staff drawn from the town
  labour pool.  Interest emerges from borrowing demand vs
  deposits + equity (see institutions.interest_rate).
  Loans are recorded, repaid (principal + interest), can
  default, and a bank whose equity falls below zero fails
  with depositor losses recorded.  Loans never create money:
  deposits are deducted from construction capital, loan
  disbursements add principal back to it, repayments deduct
  principal + interest from it, and validation checks
  cash + loans == deposits + equity.
* Unions emerge the same way: a workforce with high
  grievance, displaced workers and repeated high-grievance
  days forms a proto-union, charters, builds a hall, then
  collects dues and pays support to displaced workers in
  its town, lowering their grievance/resentment measurably.
* Blocked proto-institutions are logged every day with
  the thresholds they failed, like the generator's blocked
  formations, so a town with no bank is auditable, not
  decorative.

ONE scripted run scenario event, labelled: day-22 the iron town
coal seam thinning (300 -> 100), as in the unified /
governments runs.  Institution formation comes from the
threshold rules, never from the scripted event directly.

NO ROLLBACK, no LLM call, no voting, no families/dynasties,
no god-mode force/spawn notes, no second country, no
central bank / deposit insurance in this milestone (a
failed bank's depositors simply lose the shortfall -- that
is the recorded consequence, and a future central-bank
institution could emerge from repeated failures).

Run:  python run_institutions.py
Vault: Institutions_Vault/
Days:  75 (governments backbone needs ~60-75 to show
construction, grid lines, university and graduates)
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

from world_sim.governments import COUNTY_TOWNS, STATE_ID
from world_sim.institutions import InstitutionsWorld
from world_sim.unified_world import (
    CHARACTERS, GEOGRAPHY, NAMED_PLACES, PRIMARY_FACTIONS, UnifiedEvent,
)

VAULT = VAULTS_ROOT / "Institutions_Vault"
DAYS = 75
SEED = 20261024


def fmt(x):
    try:
        return f"{x:,.2f}" if abs(float(x) - round(float(x))) > 0.01 else f"{x:,.0f}"
    except Exception:
        return str(x)


def run() -> None:
    world = InstitutionsWorld(seed=SEED)
    gov = world.gov
    uw = gov.unified
    (VAULT / "Entities").mkdir(parents=True, exist_ok=True)
    (VAULT / "Reports" / "Days").mkdir(parents=True, exist_ok=True)
    rewritten = 0
    for eid, kind, name, parent in GEOGRAPHY:
        (VAULT / "Entities" / f"{eid}.md").write_text(
            f"# {name}\n\n- Entity: `{eid}`\n- Kind: {kind}\n"
            + (f"- Parent: [[{parent}]]\n" if parent else ""))
        rewritten += 1
    for eid, name, parent, influence, approval in CHARACTERS:
        (VAULT / "Entities" / f"{eid}.md").write_text(
            f"# {name}\n\n- Entity: `{eid}`\n- Parent: [[{parent}]]\n"
            f"- Influence: {influence}, approval: {approval}\n")
        rewritten += 1
    for fac in PRIMARY_FACTIONS:
        (VAULT / "Entities" / f"{fac.entity_id}.md").write_text(
            f"# {fac.name}\n\n- Entity: `{fac.entity_id}`\n"
            f"- Influence: {fac.influence}\n")
        rewritten += 1
    for eid, kind, name, parent in NAMED_PLACES:
        (VAULT / "Entities" / f"{eid}.md").write_text(
            f"# {name}\n\n- Entity: `{eid}`\n- Kind: {kind}\n- Parent: [[{parent}]]\n")
        rewritten += 1
    for gid, g in gov.governments.items():
        (VAULT / "Entities" / f"{gid}.md").write_text(
            f"# {g.name}\n\n- Entity: `{gid}`\n- Level: {g.level}\n"
            f"- Office-holder: {g.holder.name}\n"
            f"- Starting treasury: ${g.start_treasury:,.0f}\n")
        rewritten += 1

    print("Day | CWops | Banks | LoansOut | Unions | ConstrCap")
    for day in range(1, DAYS + 1):
        ev_before = len(world.events)
        gov_before = len(gov.gov_events)
        if day == 22:
            uw.cw.towns[TOWN_IRON].resources["coal"] = 100
            uw.events.append(UnifiedEvent(
                day, "resource_event", "the iron town coal seam thinning",
                "SCRIPTED RUN SCENARIO (labelled, not an LLM decision): "
                "the iron town coal potential 300 -> 100/day. No closure "
                "is scripted; closures follow from the starvation rule.",
                TOWN_IRON))
        world.step()
        for inst in world.institutions:
            if inst.formed_day == day or inst.status in ("failed", "dissolved") \
                    and inst.formed_day is not None:
                (VAULT / "Entities" / f"{inst.entity_id}.md").write_text(
                    f"# {inst.name}\n\n- Entity: `{inst.entity_id}`\n"
                    f"- Kind: {inst.kind}, function: {inst.function}, "
                    f"cause: {inst.cause}, town: {inst.town}\n"
                    f"- Status: {inst.status}, proto day {inst.proto_first_day}, "
                    f"charter day {inst.charter_day}, formed day {inst.formed_day}\n"
                    f"- Staff: {inst.staff:.0f}, legitimacy: {inst.legitimacy:.2f}\n"
                    f"- Rules: {inst.rules}\n")
                rewritten += 1
        banks = world.banks()
        unions = world.unions()
        loans_out = sum(b.loans_outstanding for b in banks)
        lines = [f"# Day {day:04d} — emergent institutions", "",
                 "## Institution events today"]
        for ev in world.events[ev_before:]:
            lines.append(f"- [{ev.kind}] {ev.name}: {ev.reason}")
        if len(world.events) == ev_before:
            lines.append("- No institution events today.")
        lines += ["", "## Headline state",
                  f"- Banks operating: {sum(1 for b in banks if b.status == 'operating')}, "
                  f"building: {sum(1 for b in banks if b.status == 'building')}, "
                  f"failed: {sum(1 for b in banks if b.status == 'failed')}",
                  f"- Bank balance sheets: " + "; ".join(
                      f"{b.name}: deposits ${b.deposits:,.0f}, loans "
                      f"${b.loans_outstanding:,.0f}, equity ${b.equity:,.0f}, "
                      f"cash ${b.cash:,.0f}, defaults {b.defaults}, "
                      f"rate history {b.rate_history[-3:] if b.rate_history else []}"
                      for b in banks) or "none yet",
                  f"- Unions operating: {sum(1 for u in unions if u.status == 'operating')}, "
                  f"funds: " + "; ".join(
                      f"{u.name}: members {u.members:.0f}, fund ${u.fund:,.0f}, "
                      f"dues ${u.dues_total:,.0f}, support paid ${u.support_paid_total:,.0f}"
                      for u in unions) or "none yet",
                  f"- Proto-institutions: " + "; ".join(
                      f"{p.kind} {p.town}: {p.active_days} active days, "
                      f"{p.transactions} transactions, pooled ${p.capital_pooled:,.0f}, "
                      f"charter {p.charter_status}"
                      for p in world.protos.values()) or "none yet",
                  f"- Loan-funded openings so far: {len(world.loan_funded_openings)}",
                  f"- Construction operations: {len(uw.cw.operations)}, "
                  f"construction capital: ${fmt(uw.cw.capital)}, "
                  f"grid lines: {len(uw.cw.lines)}, "
                  f"lantern output: {fmt(uw._last_lantern_record.production.get('node_assembly', 0.0)) if uw._last_lantern_record else 'n/a'}",
                  f"- Government budgets: " + "; ".join(
                      f"{b['name']} ${b['end']:,.0f}"
                      for b in gov.budgets().values()),
                  f"- Blocked proto reasons logged so far: {len(world.blocked)}"]
        (VAULT / "Reports" / "Days" / f"Day_{day:04d}.md").write_text("\n".join(lines) + "\n")
        print(f"{day:3d} | {len(uw.cw.operations):5d} | "
              f"{sum(1 for b in banks if b.status == 'operating'):5d} | "
              f"${loans_out:8,.0f} | "
              f"{sum(1 for u in unions if u.status == 'operating'):6d} | "
              f"${uw.cw.capital:9,.0f}")

    merged = []
    for ev in world.events:
        merged.append((ev.day, f"[{ev.kind}] {ev.name}: {ev.reason}"))
    for ev in gov.gov_events:
        merged.append((ev.day, f"[{ev.kind}] {ev.name}: {ev.reason}"))
    merged.sort(key=lambda x: x[0])
    (VAULT / "Reports" / "Timeline.md").write_text(
        "# Timeline (institutions + governments)\n\n"
        + "\n".join(f"- Day {d:02d} {text}" for d, text in merged) + "\n")

    passed, checks, gaps = world.validate()
    by_output = {}
    for op in uw.cw.operations.values():
        by_output[op.output] = by_output.get(op.output, 0) + 1
    budgets = gov.budgets()

    def inst_line(inst):
        return (f"- {inst.name} ({inst.kind}, {inst.town}, {inst.status}): "
                f"proto day {inst.proto_first_day}, charter day {inst.charter_day}, "
                f"formed day {inst.formed_day}, staff {inst.staff:.0f}, "
                f"legitimacy {inst.legitimacy:.2f}, rules {inst.rules}, "
                f"premises stalled {inst.premises_stalled_days} days"
                + (f", deposits ${inst.deposits:,.0f}, loans outstanding "
                   f"${inst.loans_outstanding:,.0f}, equity ${inst.equity:,.0f}, "
                   f"cash ${inst.cash:,.0f}, defaults {inst.defaults}, "
                   f"default loss ${inst.default_loss_total:,.0f}, "
                   f"depositor loss ${inst.depositor_loss_total:,.0f}, "
                   f"loans made {len(inst.loans)}, rate history "
                   f"{inst.rate_history[:5]} ... {inst.rate_history[-5:] if len(inst.rate_history) > 5 else ''}"
                   if inst.kind == "bank" else
                   f", members {inst.members:.0f}, fund ${inst.fund:,.0f}, "
                   f"dues ${inst.dues_total:,.0f}, support paid "
                   f"${inst.support_paid_total:,.0f}"))

    summary = [f"# Emergent institutions run summary ({DAYS} days)", "",
               "## Design (see world_sim/institutions.py)",
               "- Institutions emerge from a proto-practice, not a list: "
               "a bank from surplus margins + stalled construction sites + "
               "informal lending, a union from workforce + grievance + "
               "displaced workers.  Formalisation needs ALL documented "
               "thresholds (bank: 10 active days, 15 transactions, "
               "$1,500 pooled, trust >= 0.50, >= 5 operations in town; "
               "union: 7 active days, workforce >= 120, grievance >= 0.55, "
               "displaced >= 20 or an emergent group), then a government "
               "charter (routed permit, town level), then premises "
               "building (materials / cost / days, stalled if materials "
               "short), then staff drawn from the town labour pool.",
               "- Interest emerges: rate = 0.03 + 0.15 * demand / (demand + "
               "supply), floored 0.03, capped 0.25, recorded at each loan "
               "origination, so the rate moves with deposits vs demand "
               "(a raw demand/supply ratio would saturate at the cap, "
               "since total stalled-site capital need dwarfs deposits).",
               "- Money conservation (banks): deposits are deducted from "
               "construction capital, loan disbursements add principal "
               "back to it, repayments deduct principal + interest from "
               "it, defaults remove principal from loans and equity. "
               "Validation checks cash + loans == deposits + equity.",
               "",
               "## Formal institutions formed"]
    if world.institutions:
        summary.extend(inst_line(i) for i in world.institutions)
    else:
        summary.append("- None formed in this run (see blocked log and caveats).")
    summary += ["",
                "## Bank loans",
                f"- Loans made: {sum(len(b.loans) for b in world.banks())}, "
                f"active: {sum(1 for b in world.banks() for l in b.loans if l.status == 'active')}, "
                f"repaid: {sum(1 for b in world.banks() for l in b.loans if l.status == 'repaid')}, "
                f"defaulted: {sum(1 for b in world.banks() for l in b.loans if l.status == 'defaulted')}",
                f"- Loan-funded openings (target site opened within 21 days of its loan): {len(world.loan_funded_openings)}"]
    for rec in world.loan_funded_openings:
        summary.append(f"  - Day {rec['day']}: {rec['bank']} -> {rec['site']} "
                       f"in {rec['town']}: loan {rec['loan']} "
                       f"${rec['amount']:,.0f} at {rec['rate']:.2%}")
    summary += ["",
                "## Proto-institutions and blocked formations"]
    for p in world.protos.values():
        summary.append(f"- {p.kind} {p.town}: proto day {p.first_day}, "
                       f"{p.active_days} active days, {p.transactions} "
                       f"transactions, pooled ${p.capital_pooled:,.0f}, "
                       f"charter {p.charter_status}")
    summary.append(f"- Blocked reasons logged: {len(world.blocked)} "
                   f"(sample: {world.blocked[:5]})")
    summary += ["",
                "## Unified / governments end state (backbone not broken)",
                f"- Construction operations: {len(uw.cw.operations)} across "
                f"{len(by_output)} outputs: {by_output}",
                f"- Mines: {sum(1 for o in uw.cw.operations.values() if o.kind == 'mine')}, "
                f"generators: {sum(1 for o in uw.cw.operations.values() if o.kind == 'generator')}, "
                f"distributors: {sum(1 for o in uw.cw.operations.values() if o.kind == 'distributor')}, "
                f"lines: {len(uw.cw.lines)}",
                f"- Grid delivered vs demand at end: "
                f"{ {t: (round(st['demand'], 1), round(st['delivered'], 1), round(st['shortfall'], 1), round(st['power_factor'], 2)) for t, st in uw.cw.grid_state.items()} }",
                f"- Lantern assembly output (last day): "
                f"{fmt(uw._last_lantern_record.production.get('node_assembly', 0.0)) if uw._last_lantern_record else 'n/a'} "
                f"(quota {fmt(uw.quota)}), store price: "
                f"${fmt(uw._last_lantern_record.prices.get('node_store', 0.0)) if uw._last_lantern_record else 'n/a'}",
                f"- Construction capital: ${fmt(uw.cw.capital)}, "
                f"unified workforce: {fmt(uw.cw.total_workforce())}, "
                f"graduates: {fmt(uw.cw.graduates_total)}, academia stage: {uw.cw.academia_stage}",
                f"- Government budgets: " + "; ".join(
                    f"{b['name']} ${b['end']:,.0f} (start ${b['start']:,.0f}, "
                    f"revenue ${b['revenue']:,.0f}, spending ${b['spending']:,.0f})"
                    for b in budgets.values()),
                f"- Government policy changes: {gov.policy_changes or 'none'}",
                f"- Validation passed: {passed}; gaps: {gaps or 'none'}",
                f"- Entity notes written incrementally: {rewritten}",
                "",
                "## What was NOT built / honest caveats",
                "- No LLM call, no voting/elections, no families/dynasties, "
                "no god-mode force/spawn notes, no second country, no "
                "rollback, no quarterly/yearly reports.",
                "- No central bank and no deposit insurance: a failed "
                "bank's depositors lose the shortfall, and that loss is "
                "the recorded consequence.  A central bank could itself "
                "emerge from repeated bank failures in a future milestone.",
                "- Courts, insurance and market exchanges were NOT built "
                "as the second institution: the union was chosen because "
                "its proto (workforce grievance + displaced workers) "
                "already exists in the backbone, whereas courts need a "
                "dispute-event model and insurance needs a loss-history "
                "model that do not exist yet.  Those remain future "
                "institution kinds for the same engine.",
                "- Union support is an overlay effect on existing "
                "displaced groups (grievance/resentment fall when support "
                "is paid), not a second wage system in the construction "
                "world; bank premises are a simplified building phase "
                "(materials / cost / days, stalled if materials short), "
                "not a full construction-world site, so a bank premises "
                "cannot be double-counted as an enterprise site.",
                "- Bank deposits are a share of town operating margins "
                "transferred from construction capital, not individual "
                "enterprise or household savings accounts: household "
                "deposits are not yet modelled separately."]
    (VAULT / "Reports" / "Run_Summary.md").write_text("\n".join(summary) + "\n")
    (VAULT / "Reports" / "Validation.md").write_text("\n".join([
        "# Validation / causal closure report (institutions)", "",
        f"- Passed: {passed}", "",
        "## Checks", *[f"- {c}" for c in checks], "",
        "## Operations by output (construction world)",
        *[f"- {k}: {v}" for k, v in sorted(by_output.items())], "",
        "## Gaps",
        *([f"- {g}" for g in gaps] if gaps else ["- None"]),
    ]) + "\n")
    (VAULT / "World Index.md").write_text(
        "# Emergent institutions on the unified + governments world\n\n"
        "Banks/credit and formal unions that emerge from proto-practices "
        "on thresholds, chartered by government, built as premises, "
        "with staff from population, funding, rules and legitimacy.\n\n"
        "See Reports/Timeline.md, Reports/Validation.md, and Reports/Run_Summary.md.\n")
    print(f"Vault: {VAULT} ({len(world.institutions)} institutions, "
          f"{len(world.loan_funded_openings)} loan-funded openings, "
          f"validation passed={passed})")


if __name__ == "__main__":
    run()
