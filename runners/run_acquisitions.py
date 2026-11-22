"""Organic acquisitions -- 75-day run (new milestone).

NEW script and NEW vault only.  It does NOT overwrite any existing
vault or run_*.py, it does NOT touch LongRun10Year_Vault/ or any
checkpoint file, and it does NOT attempt a 360-day pilot or a 3,600-day
run (those are the main agent's sequencing, after verification).

Run:  python run_acquisitions.py
Vault: Acquisitions_Vault/
Days:  75, seed 20261024, mode population_growth, capital the iron town.

ONE labelled run-scenario event only: day-22 the iron town coal seam
thinning 300 -> 100, as in previous runs.  No god-mode interventions
are re-applied.  No specific buyer, target, or acquisition is scripted
for a specific day: acquisitions fire only from the measured triggers,
scan, calculation, valuation, affordability and acceptance rules in
world_sim/acquisitions.py.
"""

from __future__ import annotations
import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parent.parent))
from world_sim.paths import   VAULTS_ROOT

from world_sim.neutral_gen import (
    TOWN_IRON,
)


from world_sim.acquisitions import AcquisitionsWorld
from runners.run_evidence_common import emit_vault_conservation

VAULT = VAULTS_ROOT / "Acquisitions_Vault"
DAYS = 75
SEED = 20261024


def run() -> None:
    world = AcquisitionsWorld(seed=SEED)
    cw = world.cw
    VAULT.mkdir(exist_ok=True)
    (VAULT / "Entities").mkdir(exist_ok=True)
    (VAULT / "Reports").mkdir(exist_ok=True)
    (VAULT / "Reports" / "Days").mkdir(exist_ok=True)

    print("Day | Pop | Ops | Capital | AcqAttempts | AcqAccepted | Subsidiaries")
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
        s = world.acquisitions_summary()
        (VAULT / "Reports" / "Days" / f"Day_{day:03d}.md").write_text(
            "# Day {day}\n\n".format(day=day) +
            f"- Operations (backbone): {len(cw.operations)}, construction "
            f"investment capital: ${cw.capital:,.2f}\n"
            f"- Demographics total: {tot['demo_pkg_total_population']:.1f}, "
            f"settlements operating: {tot['settlements_operating']:.0f}, "
            f"settlement population {tot['settlements_population']:.1f}\n"
            f"- Acquisitions: attempts {s['attempts']}, accepted "
            f"{s['accepted']}, refused {s['refused']}, failed "
            f"{s['failed']}, subsidiaries {s['subsidiaries']}, "
            f"licences active {s['licences_active']}\n")
        if day % 15 == 0 or day == DAYS:
            print(f"{day} | {tot['demo_pkg_total_population']:.1f} | "
                  f"{len(cw.operations)} | ${cw.capital:,.2f} | "
                  f"{s['attempts']} | {s['accepted']} | {s['subsidiaries']}")

    passed, checks, gaps = world.validate()
    emit_vault_conservation(VAULT, world)
    (VAULT / "Reports" / "Validation.md").write_text(
        "# Validation\n\n"
        f"- Passed: {passed}\n- Gaps: {len(gaps)}\n\n"
        "## Gaps\n\n" + ("\n".join(f"- {g}" for g in gaps) + "\n" if gaps else "- none\n") +
        "\n## Checks\n\n" + "\n".join(f"- {c}" for c in checks) + "\n")

    tot = world.totals()
    s = world.acquisitions_summary()
    attempt_lines = []
    for a in world.attempts:
        attempt_lines.append(
            f"- Day {a.day} [{a.motive}] {a.buyer_name} -> {a.target_name} "
            f"({a.target_kind}): trigger '{a.trigger_desc}' "
            f"(value {a.trigger_value:.1f}); daily gain "
            f"${a.estimated_daily_gain:,.2f}, gain over 90d "
            f"${a.estimated_gain:,.2f} (x{a.diminishing}), price "
            f"${a.price:,.2f} + integration ${a.integration_cost:,.2f}, "
            f"payback {a.payback_days:.0f}d; outcome {a.outcome}"
            + (f" -- {a.note}" if a.note else "") + "\n")
    (VAULT / "Entities" / "acquisitions.md").write_text(
        "# Acquisition attempts (every attempt, accepted, refused or failed)\n\n"
        + "".join(attempt_lines))
    sub_lines = [
        f"- Day {s2.day} [{s2.motive}] {s2.buyer_name} controls "
        f"{s2.target_name} ({s2.target_kind}) via corporation "
        f"{s2.buyer_corp_id}, price ${s2.price:,.2f}\n"
        for s2 in world.subsidiaries]
    lic_lines = [
        f"- {l.licence_id} day {l.day}: {l.buyer_name} licensed lab "
        f"{l.lab_id} ({l.town}), patents {', '.join(l.patent_ids)}, fee "
        f"${l.fee:,.2f}, status {l.status}, royalties transferred "
        f"${l.royalties_transferred:,.2f}\n"
        for l in world.licences]
    (VAULT / "Entities" / "subsidiaries.md").write_text(
        "# Subsidiaries and technology licences at end of run\n\n"
        "## Subsidiaries\n\n" + "".join(sub_lines) +
        "\n## Technology licences\n\n" + "".join(lic_lines))

    (VAULT / "Reports" / "Run_Summary.md").write_text(
        "# Run Summary -- Organic acquisitions\n\n"
        "- Run: 75 days, seed 20261024, mode population_growth, capital the iron town, single country the first entry only.\n"
        "- One labelled run-scenario event only: day-22 the iron town coal seam thinning 300 -> 100.  No god-mode interventions were re-applied in this run.\n"
        "- No specific buyer, target, or acquisition was scripted for a specific day.\n\n"
        "## Backbone end state\n\n"
        f"- Operations: {len(cw.operations)}, construction investment capital ${cw.capital:,.2f}.\n"
        f"- Demographics total: {tot['demo_pkg_total_population']:.1f}; expansion-ledger total: {tot['expansion_population_total']:.1f} (must be 27,000, separate ledger, never summed with demographics).\n"
        f"- Settlements operating: {tot['settlements_operating']:.0f}, settlement population {tot['settlements_population']:.1f}.\n\n"
        "## Acquisitions\n\n"
        f"- Attempts: {s['attempts']}, accepted (incl. negotiated): {s['accepted']} (negotiated {s['negotiated']}), refused: {s['refused']}, failed: {s['failed']}.\n"
        f"- Subsidiaries: {s['subsidiaries']}; technology licences active: {s['licences_active']}, ended: {s['licences_ended']}.\n"
        f"- Cash: paid ${s['paid_total']:,.2f}, received by targets ${s['received_total']:,.2f}, integration fees to governments ${s['fees_total']:,.2f}, royalties transferred under licences ${s['royalties_transferred']:,.2f}; identity gap ${tot['acq_cash_identity_gap']:,.2f}.\n"
        "- By motive: " + "; ".join(
            f"{m}: {d['attempts']} attempts, {d['accepted']} accepted, {d['refused']} refused, {d['failed']} failed"
            for m, d in sorted(s['by_motive'].items())) + ".\n"
        f"- Validation: passed: {passed}; gaps: {len(gaps)}\n"
        "- No LLM call, no voting, no god-mode interventions in this run, no rollback, no second country, no hardcoded ethnic identities.\n")

    (VAULT / "Reports" / "Acquisitions.md").write_text(
        "# Organic acquisitions -- design, results, and what was NOT built\n\n"
        "Full design is in the header of world_sim/acquisitions.py; every attempt with its calculation is in Entities/acquisitions.md.\n\n"
        "## How an acquisition happens\n\n"
        "- A motive fires only after its measured condition has held for 5 consecutive days (shortfall, profitability + cash, downstream profit, distress, granted patents, or transport activity).\n"
        "- Candidates are scanned from the world as it is (operating companies, their town/sector/cash/profit/workforce/status, listed corporations by market cap).  No candidate list, no named targets.\n"
        "- Gain = target workforce x margin per unit x 90 days x diminishing factor - price - integration cost; margin from TRANSFORMS prices minus input costs ($2/worker-day proxy for non-goods sectors).  Proceed only if gain > 0 and payback <= 180 days.\n"
        "- Valuation: listed corporation = market cap (price x shares outstanding) + 20% premium; unlisted = cash + cumulative profit + 20%; distressed = 50% of book, floored at $50, never negative.  Technology licence fee = $200 flat.\n"
        "- Affordability: buyer cash must cover price + integration + $500 reserve.  Acceptance is a deterministic md5 draw (0.80, 0.90 distressed) with a negotiated band (+10% re-offer); refusals carry a 30-day pair cooldown.\n"
        "- Control: the target joins the buyer's corporation (created if needed, board = buyer first) or, for a listed corporation, its board is set to the buyer; cash-sweep/shortfall mechanics then apply to company members.\n\n"
        "## Limits and gaps, stated plainly\n\n"
        "- NO shareholder buyout: the price is paid to the target entity, existing shareholders keep their shares and future dividends.  Paying every shareholder individually is not modelled.\n"
        "- NO output-allocation priority: a subsidiary's backbone operation still sells through town/country pools; first-allocation to the buyer would need a backbone refactor.\n"
        "- NO lab ownership or patent transfer: technology is an exclusive licence (50% of future royalties of the lab's granted patents, transferred daily with the lab licensing total adjusted by the same amount so the lab cash identity holds).  The patent holder stays the lab.\n"
        "- NO acquisition of a company already in another corporation (would desynchronise the exchange mirror), no utility or lantern targets, no government acquisitions (governments buy stakes via the existing $500/listing exchange route only), no nationalisation.\n"
        "- Workforce attrition is a cash integration cost only: company workforce is re-derived by the base layer daily, so a headcount cut here would be overwritten and is not faked.\n"
        "- Distribution gain is cash-flow based, not price-spread based: general-goods distributors do not exist, so there are no per-route goods prices to measure a spread from; transport companies and power distributors, as they actually exist, are the targets.\n")


if __name__ == "__main__":
    run()
