"""Economic integrity layer -- 75-day run (ranks 6-8).

NEW script and NEW vault only.  It does NOT overwrite any
existing vault or run_*.py, it does NOT touch LongRun_Vault/
or any checkpoint file, and it does NOT attempt a 360-day
pilot or a 3,600-day run (those are the main agent's
sequencing, after verification).

Run:  python run_migration_settlement_integrity.py
Vault: EconomicIntegrity_Vault/
Days:  75, seed 20261024, mode population_growth, capital the iron town.

ONE labelled run-scenario event only: day-22 the iron town
coal seam thinning 300 -> 100, as in previous runs.  No
god-mode interventions are re-applied.  No specific
person, pupil, or family is scripted for a specific day.

RULE CHANGES in this run (reported as rule changes, not
regressions): media influence as a decaying capped stock
(2%/day decay, cap 0.25) with best-medium outlet selection
(no repeated broadcast upgrade spam); repeatable government
policy (90-day cooldown, tighten 0.10 -> 0.25 at Green >= 0.20,
then to 0.40 at >= 0.35, loosen below 0.10); exchange prices
mean-reverting to fundamentals instead of +5% per buy trade;
dividends on last-30-days profit with withholding at existing
rates (corporate 21% / personal tier / family 10%, government
exempt) and capital-gain tax on average-cost basis; government
debt written-off principal shielded from re-issue, net
position reported as treasury - interest_due.
"""

from __future__ import annotations
import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parent.parent))
from world_sim.paths import   VAULTS_ROOT

from world_sim.neutral_gen import (
    STATE_ID,
    TOWN_IRON,
)


from world_sim.migration_settlement import SettlementBackboneWorld
from runners.run_evidence_common import emit_vault_conservation

VAULT = VAULTS_ROOT / "EconomicIntegrity_Vault"
DAYS = 75
SEED = 20261024


def _find(root, name):
    seen = set()
    found = {}

    def rec(o, depth=0):
        if o is None or depth > 40 or id(o) in seen:
            return
        seen.add(id(o))
        if type(o).__name__ == name:
            found[name] = o
            return
        if hasattr(o, "__dict__"):
            for v in vars(o).values():
                if isinstance(v, dict):
                    for vv in v.values():
                        rec(vv, depth + 1)
                elif isinstance(v, list):
                    for vv in v:
                        rec(vv, depth + 1)
                elif hasattr(v, "__dict__"):
                    rec(v, depth + 1)

    rec(root)
    return found.get(name)


def run() -> None:
    world = SettlementBackboneWorld(seed=SEED)
    cw = world.cw
    med = _find(world, "MediaWorld")
    gov = _find(world, "GovernmentsWorld")
    ex = _find(world, "ExchangeWorld")
    econ = _find(world, "EconomyWorld")
    VAULT.mkdir(exist_ok=True)
    (VAULT / "Entities").mkdir(exist_ok=True)
    (VAULT / "Reports").mkdir(exist_ok=True)
    (VAULT / "Reports" / "Days").mkdir(exist_ok=True)

    print("Day | Pop | Ops | Capital | MediaStock | Policy | Listings | Trades | DivTax | DebtPrin | DebtNet")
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
        etot = econ.totals() if econ is not None else {}
        media_stock = sum(med.media_influence_stock_by_faction.values()) if med else 0.0
        lines = [
            f"# Day {day}\n\n",
            f"- Operations (backbone): {len(cw.operations)}, construction "
            f"investment capital: ${cw.capital:,.2f}, academia stage: "
            f"{cw.academia_stage} (graduates {cw.graduates_total:.0f})\n",
            f"- Demographics total: {tot['demo_pkg_total_population']:.1f}, "
            f"settlements operating: {tot['settlements_operating']:.0f}, "
            f"settlement population {tot['settlements_population']:.1f}\n",
            f"- Media: companies {len(med.companies) if med else 0}, "
            f"faction delta gross {sum(med.faction_delta_by_faction.values()) if med else 0.0:.4f}, "
            f"influence stock {media_stock:.4f} {med.media_influence_stock_by_faction if med else {}}\n",
            f"- Governments: factions { {k: round(v['influence'], 4) for k, v in gov.factions.items()} if gov else {} }, "
            f"policy changes {len(gov.policy_changes) if gov else 0}, "
            f"env_standard {gov.governments[STATE_ID].policies['env_standard'] if gov else 0.0}\n",
            f"- Exchange: listings {len(ex.listings) if ex else 0}, trades {len(ex.trades_list) if ex else 0}, "
            f"dividends ${sum(l.dividends_total for l in ex.listings) if ex else 0.0:,.2f}, "
            f"dividend tax ${ex.dividend_tax_total if ex else 0.0:,.2f}, gain tax ${ex.gain_tax_total if ex else 0.0:,.2f}, "
            f"max price ${max((l.price for l in ex.listings), default=0.0):.2f}, at $200: "
            f"{sum(1 for l in ex.listings if l.price >= 199.99) if ex else 0}\n",
            f"- Debt: issued ${etot.get('debt_issued_total', 0.0):,.2f}, principal "
            f"${etot.get('debt_principal_total', 0.0):,.2f}, written off "
            f"${etot.get('debt_written_off_total', 0.0):,.2f}, defaults "
            f"{etot.get('debt_defaults', 0.0):.0f}, net position "
            f"${etot.get('debt_net_position_total', 0.0):,.2f}\n",
        ]
        (VAULT / "Reports" / "Days" / f"Day_{day:03d}.md").write_text("".join(lines))
        if day % 15 == 0 or day == DAYS:
            print(f"{day} | {tot['demo_pkg_total_population']:.1f} | "
                  f"{len(cw.operations)} | ${cw.capital:,.2f} | {media_stock:.4f} | "
                  f"{len(gov.policy_changes) if gov else 0} | "
                  f"{len(ex.listings) if ex else 0} | {len(ex.trades_list) if ex else 0} | "
                  f"${ex.dividend_tax_total if ex else 0.0:,.2f} | "
                  f"${etot.get('debt_principal_total', 0.0):,.2f} | "
                  f"${etot.get('debt_net_position_total', 0.0):,.2f}")

    passed, checks, gaps = world.validate()
    emit_vault_conservation(VAULT, world)
    (VAULT / "Reports" / "Validation.md").write_text(
        "# Validation\n\n"
        f"- Passed: {passed}\n- Gaps: {len(gaps)}\n\n"
        "## Gaps\n\n" + ("\n".join(f"- {g}" for g in gaps) + "\n" if gaps else "- none\n") +
        "\n## Checks\n\n" + "\n".join(f"- {c}" for c in checks) + "\n")

    tot = world.totals()
    etot = econ.totals() if econ is not None else {}
    listing_lines = [
        f"- {l.ticker} ({l.town}, listed day {l.listed_day}): price "
        f"${l.price:.2f}, trades {l.trades_total}, dividends "
        f"${l.dividends_total:,.2f}, dividend tax ${l.dividends_tax_total:,.2f}, "
        f"gain tax ${l.gain_tax_total:,.2f}\n"
        for l in ex.listings] if ex else []
    (VAULT / "Entities" / "listings.md").write_text(
        "# Exchange listings at end of run\n\n" + "".join(listing_lines))
    media_lines = [
        f"- {m.town} {m.medium} ({m.status}, stance {m.stance_faction}): "
        f"credibility {m.credibility:.2f}, formed day {m.formed_day}\n"
        for m in med.companies] if med else []
    (VAULT / "Entities" / "media.md").write_text(
        "# Media companies at end of run\n\n" + "".join(media_lines))
    debt_lines = []
    if econ is not None:
        for gid, d in econ.debts.items():
            if d.issued_total > 0:
                debt_lines.append(
                    f"- {d.name} ({gid}): issued ${d.issued_total:,.2f}, "
                    f"principal ${d.principal:,.2f}, repaid principal "
                    f"${d.repaid_total:,.2f}, interest repaid "
                    f"${d.interest_repaid_total:,.2f}, written off "
                    f"${d.written_off_total:,.2f}, defaults "
                    f"{d.defaulted_episodes}, interest due ${d.interest_due:,.2f}, "
                    f"net (treasury - interest) ${etot.get(f'debt_net_{gid}', 0.0):,.2f}\n")
    (VAULT / "Entities" / "debt.md").write_text(
        "# Government debt at end of run\n\n" + "".join(debt_lines))

    (VAULT / "Reports" / "Run_Summary.md").write_text(
        "# Run Summary -- Economic integrity (ranks 6, 7, 8)\n\n"
        "- Run: 75 days, seed 20261024, mode population_growth, capital the iron town, single country the first entry only.\n"
        "- One labelled run-scenario event only: day-22 the iron town coal seam thinning 300 -> 100.  No god-mode interventions were re-applied in this run.\n"
        "- No specific person, pupil, or family was scripted for a specific day.\n\n"
        "## Backbone end state\n\n"
        f"- Operations: {len(cw.operations)}, construction investment capital ${cw.capital:,.2f}, academia stage {cw.academia_stage} (graduates {cw.graduates_total:.0f}).\n"
        f"- Demographics total: {tot['demo_pkg_total_population']:.1f}; expansion-ledger total: {tot['expansion_population_total']:.1f} (must be 27,000, separate ledger, never summed with demographics).\n"
        f"- Settlements operating: {tot['settlements_operating']:.0f}, settlement population {tot['settlements_population']:.1f}.\n\n"
        "## Rank 6 -- media + policy\n\n"
        f"- Media companies: {len(med.companies) if med else 0} (old full-chain run: 31, of which 19 the iron town broadcasts from the repeated-upgrade bug).\n"
        f"- Media faction delta (gross, cumulative): {sum(med.faction_delta_by_faction.values()) if med else 0.0:.4f} {med.faction_delta_by_faction if med else {}}.\n"
        f"- Media influence stock (decaying, capped at 0.25 per faction): {med.media_influence_stock_by_faction if med else {}}.\n"
        f"- Government factions: { {k: round(v['influence'], 4) for k, v in gov.factions.items()} if gov else {} }.\n"
        f"- Policy changes: {len(gov.policy_changes) if gov else 0} {gov.policy_changes if gov else []}; env_standard end {gov.governments[STATE_ID].policies['env_standard'] if gov else 0.0}.\n\n"
        "## Rank 7 -- exchange\n\n"
        f"- Listings: {len(ex.listings) if ex else 0}, trades: {len(ex.trades_list) if ex else 0}, "
        f"dividends (gross): ${sum(l.dividends_total for l in ex.listings) if ex else 0.0:,.2f}, "
        f"dividend tax: ${ex.dividend_tax_total if ex else 0.0:,.2f}, gain tax: ${ex.gain_tax_total if ex else 0.0:,.2f}, "
        f"max price: ${max((l.price for l in ex.listings), default=0.0):.2f}, listings at $200: "
        f"{sum(1 for l in ex.listings if l.price >= 199.99) if ex else 0}.\n\n"
        "## Rank 8 -- government debt\n\n"
        f"- Debt issued: ${etot.get('debt_issued_total', 0.0):,.2f}, principal: ${etot.get('debt_principal_total', 0.0):,.2f}, "
        f"repaid (principal): ${etot.get('debt_repaid_total', 0.0):,.2f}, interest repaid: ${etot.get('debt_interest_repaid_total', 0.0):,.2f}, "
        f"written off: ${etot.get('debt_written_off_total', 0.0):,.2f}, defaults: {etot.get('debt_defaults', 0.0):.0f}, "
        f"net position (treasury - interest_due): ${etot.get('debt_net_position_total', 0.0):,.2f} "
        f"(old report treasury - total_owed would double-count the shortfall).\n"
        f"- Validation: passed: {passed}; gaps: {len(gaps)}\n"
        "- No LLM call, no voting, no god-mode interventions in this run, no rollback, no second country, no hardcoded ethnic identities.\n")

    (VAULT / "Reports" / "EconomicIntegrity.md").write_text(
        "# Economic integrity -- design, rules, and what was NOT built\n\n"
        "## Rank 6 decisions\n\n"
        "- Media influence stock: decay 2%/day, cap 0.25 per faction, applied after the outlet loop (gross delta still reported in faction_delta_by_faction).  Stance stays frozen at formation (not changed in this package).\n"
        "- Best-medium outlet selection: the upgrade gate scans operating outlets directly for the highest-rank medium, so wiring upgrades add at most one outlet per medium step instead of one every 3 days. (Media audience choice, D8 step 6, removed the old best-outlet helper; the gate behaviour is unchanged.)\n"
        "- Policy: 90-day cooldown, tighten 0.10 -> 0.25 at Green >= 0.20 (original first change preserved), then to 0.40 at >= 0.35, loosen one step below 0.10.  _policy_changed is now a has-ever-changed flag only, not a gate.\n"
        "- NOT built: decay of non-media faction influence (permit-driven influence in governments.py still only rises, capped at 1.0) -- so total faction influence can still reach 1.0 from permits alone; only the media-attributable part is now bounded and fading.  Stated, not hidden.\n\n"
        "## Rank 7 decisions\n\n"
        "- Price: mean reversion 10%/traded day to fundamental = (entity cash + last-30-days profit) / 1,000, clamped $0.50-$200; earnings signal and court-fine shock kept, +5% buy drift removed.  Clamp kept, not raised.\n"
        "- Dividends: eligibility on last-30-days profit > 0 (not cumulative-ever); amount still 5% of (cash - $1,000) weekly.\n"
        "- Tax: dividends and trading gains withheld at existing rates (corporate 21%, pop-pool personal tier rate, family 10%, government exempt), routed to governments via _pay_tax_to_governments; holders receive net, issuers pay gross, so identities hold.  Trading gains use average-cost basis per (ticker, holder), current price as fallback basis when none was recorded.\n"
        "- NOT built: tax on family direct trades (families.py bypasses _trade, so no cost-basis record exists for them); tax on a holder whose basis predates this package (fallback = current price, zero gain).  Stated, not hidden.\n\n"
        "## Rank 8 decisions\n\n"
        "- Re-issue: issue = max(0, shortfall - principal - written_off_total), capped at $10,000 as before.  Written-off principal is shielded, so a default is not restored the next day; new borrowing covers only new deficit or re-borrowing of amounts actually repaid.\n"
        "- Net report: treasury - interest_due (integrated net), per government and total in EconomyWorld.totals().  The old treasury - total_owed figure is no longer used as the net position.\n"
        "- NOT redone: the demographic debt identity fix (interest_repaid_total, repaid_total = principal only) -- that accounting is unchanged and its test still passes; this package fixes default behaviour and the net report only.\n"
        "- NOT built: a full debt-restructuring / creditor system (haircut negotiation, maturity, secondary market) -- default here is still a mechanical 50% write-off after 30 negative days.\n")


if __name__ == "__main__":
    run()
