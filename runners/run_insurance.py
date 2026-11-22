"""Insurance — on top of the housing backbone.

NEW script and NEW vault only.  It does NOT overwrite any
existing vault or run_*.py.

Backbone: InsuranceWorld (HousingWorld: unified + governments
+ institutions + services + courts/trades/classes/cultures
+ companies/corporations + exchange + bracket taxes +
utilities + generalised waste hauling + communication/tech
from 1995 + all three budgets + families/dynasties + housing).

ONE scripted run scenario event, labelled: day-22 the iron town
coal seam thinning (300 -> 100), as in previous runs.  No
loss, claim, premium change, or insurer failure is scripted
for a specific entity.

Run:  python run_insurance.py
Vault: Insurance_Vault/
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

from collections import Counter, defaultdict

from world_sim.insurance import InsuranceWorld, UNPRICED_TYPES
from world_sim.services import TOWNS
from world_sim.unified_world import UnifiedEvent
from runners.run_evidence_common import emit_vault_conservation

VAULT = VAULTS_ROOT / "Insurance_Vault"
DAYS = 75
SEED = 20261024


def run() -> None:
    world = InsuranceWorld(seed=SEED)
    hous = world.housing
    cw = world.cw
    VAULT.mkdir(exist_ok=True)
    (VAULT / "Entities").mkdir(exist_ok=True)
    (VAULT / "Reports").mkdir(exist_ok=True)
    (VAULT / "Reports" / "Days").mkdir(exist_ok=True)

    daily = []
    seen_insurers = set()
    seen_policies = set()
    seen_claims = set()
    firsts = {}

    def note_first(key, day, value):
        if key not in firsts:
            firsts[key] = (day, value)

    print("Day | Ops | Losses | Insurers | Policies | Claims paid | Premiums")
    for day in range(1, DAYS + 1):
        if day == 22:
            world.cw.towns[TOWN_IRON].resources["coal"] = 100
            uw = hous.fam.comp.base.uw
            uw.events.append(UnifiedEvent(
                day, "resource_event", "the iron town coal seam thinning",
                "SCRIPTED RUN SCENARIO (labelled, not an LLM decision): "
                "the iron town coal potential 300 -> 100/day. No closure "
                "is scripted; closures follow from the starvation rule.",
                TOWN_IRON))
        world.step()
        for ins in world.insurers:
            if ins.company_id not in seen_insurers:
                seen_insurers.add(ins.company_id)
                comp = world.registry.companies[ins.company_id]
                (VAULT / "Entities" / f"insurer_{ins.company_id}.md").write_text(
                    f"# Insurer — {comp.name}\n\n"
                    f"- Company: `{ins.company_id}`, town: {ins.town}, cause: {ins.cause}, "
                    f"status: {ins.status}, seed capital: ${ins.seed_capital:,.2f}, "
                    f"formed day: {ins.formed_day}\n")
            if ins.status == "operating":
                note_first("insurer", day, f"{world.registry.companies[ins.company_id].name} in {ins.town}")
            if ins.status == "failed":
                note_first("insurer_failure", day, f"{world.registry.companies[ins.company_id].name} in {ins.town}")
        for pol in world.policies:
            if pol.entity_id not in seen_policies:
                seen_policies.add(pol.entity_id)
                (VAULT / "Entities" / f"{pol.entity_id}.md").write_text(
                    f"# Policy — {pol.holder_name}\n\n"
                    f"- Policy: `{pol.entity_id}`, insurer: `{pol.insurer_company_id}`, holder: {pol.holder_name} "
                    f"({pol.holder_kind}), town: {pol.town}, loss type: {pol.loss_type}, "
                    f"coverage: ${pol.coverage:,.2f}, deductible: ${pol.deductible:,.2f}, "
                    f"premium: ${pol.premium_day:,.2f}/day, term: days {pol.start_day}-{pol.end_day}, status: {pol.status}\n")
            if pol.status == "active":
                note_first("policy", day, f"{pol.holder_name} covers {pol.loss_type} in {pol.town}")
        for cl in world.claims:
            if cl.entity_id not in seen_claims:
                seen_claims.add(cl.entity_id)
                (VAULT / "Entities" / f"{cl.entity_id}.md").write_text(
                    f"# Claim — {cl.entity_id}\n\n"
                    f"- Claim: `{cl.entity_id}`, policy: `{cl.policy_id}`, loss: `{cl.loss_event_id}`, "
                    f"day: {cl.day}, claimed: ${cl.claimed:,.2f}, paid: ${cl.paid:,.2f}, "
                    f"status: {cl.status}, reason: {cl.reason or 'paid in full'}\n")
            if cl.status == "paid":
                note_first("claim_paid", day, f"${cl.paid:,.2f} on claim {cl.entity_id}")
            if cl.status == "denied":
                note_first("claim_denied", day, f"${cl.claimed:,.2f} denied on claim {cl.entity_id}: {cl.reason}")
        for loss in world.losses:
            if loss.day == day:
                note_first("loss", day, f"{loss.loss_type} in {loss.town}: ${loss.amount:,.2f}")
        snap = {
            "day": day, "ops": len(cw.operations), "capital": cw.capital,
            "academia": cw.academia_stage,
            "losses": len(world.losses),
            "loss_total": sum(l.amount for l in world.losses),
            "insurers_op": len([i for i in world.insurers if i.status == "operating"]),
            "insurers_failed": len([i for i in world.insurers if i.status == "failed"]),
            "policies_active": len([p for p in world.policies if p.status == "active"]),
            "policies_total": len(world.policies),
            "claims_paid": len([c for c in world.claims if c.status == "paid"]),
            "claims_paid_total": sum(c.paid for c in world.claims if c.status == "paid"),
            "claims_denied": len([c for c in world.claims if c.status == "denied"]),
            "premiums": sum(i.premiums_total for i in world.insurers),
            "reserves": sum(world.registry.companies[i.company_id].cash for i in world.insurers if i.status in ("operating", "distressed")),
        }
        daily.append(snap)
        (VAULT / "Reports" / "Days" / f"Day_{day:03d}.md").write_text(
            f"# Day {day}\n\n"
            f"- Operations: {snap['ops']}, construction investment capital: ${snap['capital']:,.2f}, academia stage: {snap['academia']}\n"
            f"- Loss history: {snap['losses']} events, total ${snap['loss_total']:,.2f}\n"
            f"- Insurers operating: {snap['insurers_op']}, failed: {snap['insurers_failed']}\n"
            f"- Policies active: {snap['policies_active']} (total sold {snap['policies_total']})\n"
            f"- Claims paid: {snap['claims_paid']} (${snap['claims_paid_total']:,.2f}), denied: {snap['claims_denied']}\n"
            f"- Premiums collected: ${snap['premiums']:,.2f}, insurer cash (operating/distressed): ${snap['reserves']:,.2f}\n")
        if day % 15 == 0 or day == DAYS:
            print(f"{day} | {snap['ops']} | {snap['losses']} | {snap['insurers_op']} | "
                  f"{snap['policies_active']} | {snap['claims_paid']} | ${snap['premiums']:,.0f}")

    passed, checks, gaps = world.validate()
    emit_vault_conservation(VAULT, world)
    (VAULT / "Reports" / "Validation.md").write_text(
        "# Validation\n\n"
        f"- Passed: {passed}\n- Gaps: {len(gaps)}\n\n"
        "## Gaps\n\n" + ("\n".join(f"- {g}" for g in gaps) + "\n" if gaps else "- none\n") +
        "\n## Checks\n\n" + "\n".join(f"- {c}" for c in checks) + "\n")

    # Insurance report.
    by_town_type = defaultdict(lambda: [0, 0.0])
    by_town = defaultdict(lambda: [0, 0.0])
    for l in world.losses:
        by_town_type[(l.town, l.loss_type)][0] += 1
        by_town_type[(l.town, l.loss_type)][1] += l.amount
        by_town[l.town][0] += 1
        by_town[l.town][1] += l.amount
    lines = ["# Insurance\n\n",
             "Loss history first: a (town, loss type) is priced only when at least 3 losses of that "
             "type in that town have been recorded in the last 30 days; premium per holder = (total in window / 30 / holders in town) x 1.25, "
             "clamped to $0.10-$50.00/day; coverage = clamp(2 x mean severity, $100, $500); deductible = "
             "clamp(10% of coverage, $10, $50). Types with no recorded history are unpriced, never given an "
             "invented rate (see Unpriced section). Insurer cash IS reserves (not a second pile); balance sheet: "
             "cash = seed + premiums - claims - wages + bank loans received - repayments + backbone inflows - backbone outflows.\n\n",
             "## Loss history by town\n\n"]
    for town in TOWNS:
        n, tot = by_town[town]
        lines.append(f"- {town}: {n} events, total ${tot:,.2f}\n")
    lines.append("\n## Loss history by town and type\n\n")
    for (town, lt), (n, tot) in sorted(by_town_type.items()):
        spec = world.price_spec(town, lt)
        lines.append(f"- {town} / {lt}: {n} events, total ${tot:,.2f}, mean ${tot / n:,.2f}, "
                     f"priced now: {'yes' if spec else 'no'}"
                     + (f" (premium ${spec['premium_day']:,.2f}/day, coverage ${spec['coverage']:,.2f}, deductible ${spec['deductible']:,.2f})" if spec else "") + "\n")
    lines.append("\n## Unpriced types (no loss history, no invented rate)\n\n")
    for t in UNPRICED_TYPES:
        lines.append(f"- {t}: no recorded events in the run, no policy, no premium\n")
    # Also list observed types that are currently unpriced (<3 in window).
    for (town, lt) in sorted(by_town_type):
        if world.price_spec(town, lt) is None:
            lines.append(f"- {town} / {lt}: observed but below the 3-loss pricing depth, currently unpriced\n")
    lines.append("\n## Insurers\n\n")
    for ins in world.insurers:
        comp = world.registry.companies[ins.company_id]
        lines.append(f"- {comp.name} ({ins.town}, {ins.status}, cause {ins.cause}, formed day {ins.formed_day}, "
                     f"failed day {ins.failed_day}): cash ${comp.cash:,.2f}, seed ${ins.seed_capital:,.2f}, "
                     f"premiums ${ins.premiums_total:,.2f}, claims ${ins.claims_total:,.2f}, wages ${ins.wages_total:,.2f}, "
                     f"bank loans net ${ins.loans_received - ins.loans_repaid:,.2f} (outstanding ${ins.loan_outstanding:,.2f}), "
                     f"staff {comp.staff:.0f}\n")
    if not world.insurers:
        lines.append("- none\n")
    lines.append("\n## Policies by class\n\n")
    for (hk, lt), cnt in sorted(Counter((p.holder_kind, p.loss_type) for p in world.policies).items()):
        tot_prem = sum(p.premiums_paid for p in world.policies if p.holder_kind == hk and p.loss_type == lt)
        tot_claim = sum(p.claims_paid for p in world.policies if p.holder_kind == hk and p.loss_type == lt)
        lines.append(f"- {hk} / {lt}: {cnt} policies sold, premiums paid ${tot_prem:,.2f}, claims paid ${tot_claim:,.2f}\n")
    if not world.policies:
        lines.append("- none\n")
    lines.append("\n## Claims\n\n")
    for cl in world.claims:
        lines.append(f"- {cl.entity_id} (day {cl.day}, policy {cl.policy_id}, loss {cl.loss_event_id}): "
                     f"claimed ${cl.claimed:,.2f}, paid ${cl.paid:,.2f}, status {cl.status}, reason {cl.reason or 'paid in full'}\n")
    if not world.claims:
        lines.append("- none\n")
    lines.append("\n## Insurance events\n\n")
    for e in world.events:
        lines.append(f"- {e}\n")
    (VAULT / "Reports" / "Insurance.md").write_text("".join(lines))

    lines = ["# Timeline\n\n"]
    for snap in daily:
        lines.append(f"- Day {snap['day']}: ops {snap['ops']}, capital ${snap['capital']:,.0f}, academia stage {snap['academia']}, "
                     f"losses {snap['losses']} (${snap['loss_total']:,.0f}), insurers operating {snap['insurers_op']}, "
                     f"policies active {snap['policies_active']}, claims paid {snap['claims_paid']} (${snap['claims_paid_total']:,.2f}), "
                     f"premiums ${snap['premiums']:,.2f}\n")
    lines.append("\n## Firsts\n\n")
    for key, (day, value) in sorted(firsts.items(), key=lambda kv: kv[1][0]):
        lines.append(f"- {key}: day {day}: {value}\n")
    lines.append("\n## Insurance events\n\n")
    for e in world.events:
        lines.append(f"- {e}\n")
    (VAULT / "Reports" / "Timeline.md").write_text("".join(lines))

    ops = len(cw.operations)
    (VAULT / "Reports" / "Run_Summary.md").write_text(
        "# Run Summary — Insurance\n\n"
        f"- Run: {DAYS} days, seed {SEED}, towns the iron town 12,000 / the grain town 9,000 / the timber town 6,000, single country the first entry only.\n"
        f"- One labelled run-scenario event only: day-22 the iron town coal seam thinning 300 -> 100.\n"
        f"- No loss, claim, premium change, or insurer failure was scripted for a specific entity.\n\n"
        "## Insurance proof\n\n"
        f"- Loss history: {len(world.losses)} events, total ${sum(l.amount for l in world.losses):,.2f}.\n"
        f"- Loss history by town: { {t: (by_town[t][0], round(by_town[t][1], 2)) for t in TOWNS} } (count, total $).\n"
        f"- Insurers: {len(world.insurers)} formed; operating at end: {len([i for i in world.insurers if i.status == 'operating'])}; "
        f"failed: {len([i for i in world.insurers if i.status == 'failed'])}; first insurer: {firsts.get('insurer', ('none in run', ''))}.\n"
        f"- First insurer failure: {firsts.get('insurer_failure', ('none in run', ''))}.\n"
        f"- Policies sold: {len(world.policies)}; active at end: {len([p for p in world.policies if p.status == 'active'])}; first policy: {firsts.get('policy', ('none in run', ''))}.\n"
        f"- Policies by class (holder kind / loss type): {dict(Counter((p.holder_kind, p.loss_type) for p in world.policies))}.\n"
        f"- Claims paid: {len([c for c in world.claims if c.status == 'paid'])} (${sum(c.paid for c in world.claims if c.status == 'paid'):,.2f}); "
        f"claims denied: {len([c for c in world.claims if c.status == 'denied'])}; first paid claim: {firsts.get('claim_paid', ('none in run', ''))}; "
        f"first denied claim: {firsts.get('claim_denied', ('none in run', ''))}.\n"
        f"- Premiums collected: ${sum(i.premiums_total for i in world.insurers):,.2f}.\n"
        f"- Insurer cash (operating/distressed) at end: ${sum(world.registry.companies[i.company_id].cash for i in world.insurers if i.status in ('operating', 'distressed')):,.2f}.\n"
        f"- First loss: {firsts.get('loss', ('none in run', ''))}.\n"
        f"- Unpriced types (no history, no invented rate): {list(UNPRICED_TYPES)}.\n\n"
        "## Construction vs housing run\n\n"
        f"- Construction end state: {ops} operations, construction investment capital ${cw.capital:,.2f}, academia stage {cw.academia_stage} (graduates {cw.graduates_total:.0f}).\n"
        "- Housing run (comparison): 159 operations, stage 4, stock 7,348, rent ~$1.90, 8 mortgages all the iron town.\n\n"
        "## Honest caveats\n\n"
        "- Insurer profit is not bracket-taxed by the backbone merge (the merge only taxes backbone operations); insurer profit is reported, not taxed, in this build.\n"
        "- Utility-shortfall and construction-stall losses have no single holder, so their claims are shared: each insured holder in that town for that type receives a share of the town loss minus deductible (shares below deductible are logged in aggregate, not as one $0 claim record per holder).\n"
        "- Closure loss ($100 + $5/worker) and stall cost ($25/stalled site-day) and utility unit value ($2.00) are documented proxies, not market prices.\n"
        "- Policyholders are companies and families in the insurer's town; aggregate pop pools are not policyholders.\n"
        "- If no insurer failed in the run, failure is proved in tests only (see Run_Summary first-failure line above).\n"
        f"- Validation: {'passed' if passed else 'FAILED'}; gaps: {gaps}\n"
        "- No LLM call, no voting, no god-mode, no rollback, no second country, no hardcoded ethnic identities, family names, company names, insurer names, or product lists.\n")

    print(f"\nDone. Vault: {VAULT}")
    print(f"Ops {ops}, capital ${cw.capital:,.2f}, academia {cw.academia_stage}, "
          f"losses {len(world.losses)}, insurers {len(world.insurers)}, policies {len(world.policies)}, "
          f"claims paid {len([c for c in world.claims if c.status == 'paid'])}, validate {passed}")


if __name__ == "__main__":
    run()
