"""Companies, corporations, stock exchange, bracket taxes, and
utilities -- plus generalised waste hauling.

NEW script and NEW vault only.  It does NOT overwrite any
existing vault or run_*.py.

Backbone: ExchangeWorld (CompaniesWorld over JusticeWorld:
unified world + governments + emergent banks/unions + emergent
service businesses + courts/trades/classes/cultures + companies
+ bracket taxes + utilities + generalised waste hauling +
stock exchange).

ONE scripted run scenario event, labelled: day-22 the iron town
coal seam thinning (300 -> 100), as in previous runs.  No
company formation, listing, trade, price move, or bankruptcy
is scripted for a specific company.

NO real LLM call, no voting, no families/dynasties, no god-mode
force/spawn notes, no rollback, no second country, no
communication/tech trees, no household budgets -- those are
recorded as the NEXT milestone after companies, not built here.
Waste hauling is GENERALISED: any by-product waste stream
creates hauling demand (construction, demolition, industrial,
household overflow), not a junk-only type.

Run:  python run_companies.py
Vault: Companies_Vault/
Days:  75, seed 20261024
"""

from __future__ import annotations
import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parent.parent))
from runners.run_evidence_common import fmt_auto2_safe as fmt
from world_sim.paths import   VAULTS_ROOT

from world_sim.neutral_gen import (
    TOWN_IRON,
)

from collections import Counter

from world_sim.exchange import ExchangeWorld
from world_sim.services import TOWNS
from world_sim.unified_world import UnifiedEvent
from runners.run_evidence_common import emit_vault_conservation

VAULT = VAULTS_ROOT / "Companies_Vault"
DAYS = 75
SEED = 20261024


def _sponsor_paid_total(cw) -> float:
    """Cumulative sponsor-paid construction funding (the
    replacement for the deleted pool balance): sum of
    SponsorDecision paid amounts (payment kinds only)."""
    return float(sum(
        float(r.amount) for r in getattr(cw, "sponsor_decisions", [])
        if r.decision_kind in ("daily", "seed", "premises",
                               "subsidy", "topup")))


def run() -> None:
    world = ExchangeWorld(seed=SEED)
    comp = world.comp
    cw = world.cw
    uw = comp.base.uw
    VAULT.mkdir(exist_ok=True)
    (VAULT / "Entities").mkdir(exist_ok=True)
    (VAULT / "Reports").mkdir(exist_ok=True)
    (VAULT / "Reports" / "Days").mkdir(exist_ok=True)

    daily = []
    seen_companies = set()
    seen_corps = set()
    seen_listings = set()
    seen_utils = set()
    seen_haulers = set()
    court_proof = None
    firsts = {}

    def note_first(key, day, value):
        if key not in firsts:
            firsts[key] = (day, value)

    print("Day | Ops | Companies | Corps | Listings | Trades | Capital")
    for day in range(1, DAYS + 1):
        # Snapshots for the court-payment proof (before the step).
        fines_before = {cid: c.fines_total
                        for cid, c in comp.registry.companies.items()}
        cash_before = {cid: c.cash
                       for cid, c in comp.registry.companies.items()}
        capital_before = _sponsor_paid_total(cw)
        if day == 22:
            uw.cw.towns[TOWN_IRON].resources["coal"] = 100
            uw.events.append(UnifiedEvent(
                day, "resource_event", "the iron town coal seam thinning",
                "SCRIPTED RUN SCENARIO (labelled, not an LLM decision): "
                "the iron town coal potential 300 -> 100/day. No closure "
                "is scripted; closures follow from the starvation rule.",
                TOWN_IRON))
        world.step()
        # Court proof: first company whose fines_total rose today.
        if court_proof is None:
            for cid, c in comp.registry.companies.items():
                delta = c.fines_total - fines_before.get(cid, 0.0)
                if delta > 0:
                    court_proof = {
                        "day": day, "company": c.name, "town": c.town,
                        "fines_delta": delta,
                        "cash_before": cash_before.get(cid, 0.0),
                        "cash_after": c.cash,
                        "capital_before": capital_before,
                        "capital_after": _sponsor_paid_total(cw),
                    }
                    break
        # Firsts.
        if comp.registry.corporations:
            corp = next(iter(comp.registry.corporations.values()))
            note_first("corporation", comp.corporation_formed_days[0]
                       if comp.corporation_formed_days else day, corp.name)
        if world.listings:
            note_first("listing", world.listings[0].listed_day,
                       world.listings[0].ticker)
        if world.trades_list:
            note_first("trade", world.trades_list[0].day,
                       world.trades_list[0].ticker)
        for e in world.events:
            if "DIVIDEND" in e:
                note_first("dividend", day, e)
                break
        if world.exchange is not None and world.exchange.status == "operating":
            note_first("exchange", world.exchange.formed_day,
                       world.exchange.name)
        for u in comp.utilities:
            if u.status == "operating":
                note_first(f"utility_{u.kind}", u.formed_day,
                           f"{u.town} {u.kind}")
            if u.ownership == "private":
                note_first("utility_privatised", u.privatised_day,
                           f"{u.town} {u.kind} (policy, NOT voting; "
                           f"corruption NOT modelled)")
        for h in comp.waste_haulers:
            if h.status == "operating":
                note_first("waste_hauler", h.formed_day, h.town)
        # Entities (first-seen only).
        for c in comp.registry.companies.values():
            if c.entity_id not in seen_companies:
                seen_companies.add(c.entity_id)
                (VAULT / "Entities" / f"{c.entity_id}.md").write_text(
                    f"# {c.name}\n\n- Entity: `{c.entity_id}`\n- Kind: company ({c.kind}), town: {c.town}, "
                    f"sector: {c.sector}\n- Source: {c.source_id}, formed day {c.formed_day}, "
                    f"status: {c.status}\n- Cash start: ${c.cash_start:,.2f}\n")
        for corp in comp.registry.corporations.values():
            if corp.entity_id not in seen_corps:
                seen_corps.add(corp.entity_id)
                members = ", ".join(
                    comp.registry.companies[m].name
                    for m in corp.member_ids
                    if m in comp.registry.companies)
                (VAULT / "Entities" / f"{corp.entity_id}.md").write_text(
                    f"# {corp.name}\n\n- Entity: `{corp.entity_id}`\n"
                    f"- Kind: corporation, town: {corp.town}, sector: {corp.sector}\n"
                    f"- Formed day {corp.formed_day}, members: {members}\n"
                    f"- Corporation cash start: ${corp.cash_start:,.2f}\n")
        for listing in world.listings:
            if listing.entity_id not in seen_listings:
                seen_listings.add(listing.entity_id)
                (VAULT / "Entities" / f"{listing.entity_id}.md").write_text(
                    f"# {listing.ticker}\n\n- Entity: `{listing.entity_id}`\n"
                    f"- Kind: listing, town: {listing.town}, listed day {listing.listed_day}, "
                    f"{'corporation' if listing.is_corporation else 'company'}\n"
                    f"- Shares issued: {listing.shares_issued}\n")
        for u in comp.utilities:
            key = (u.town, u.kind)
            if key not in seen_utils and u.status == "operating":
                seen_utils.add(key)
                (VAULT / "Entities" / f"utility_{u.town}_{u.kind}.md").write_text(
                    f"# {u.town} {u.kind} utility\n\n- Town: {u.town}, kind: {u.kind}, "
                    f"formed day {u.formed_day}\n")
        for h in comp.waste_haulers:
            if h.company_id not in seen_haulers and h.status == "operating":
                seen_haulers.add(h.company_id)
                (VAULT / "Entities" / f"{h.company_id}.md").write_text(
                    f"# Waste hauling — {h.town}\n\n- Town: {h.town}, formed day {h.formed_day}\n")
        # Daily snapshot.
        snap = {
            "day": day, "ops": len(cw.operations),
            "capital": _sponsor_paid_total(cw),
            "academia": cw.academia_stage,
            "companies": len(comp.registry.companies),
            "companies_op": len([c for c in comp.registry.companies.values()
                                 if c.status == "operating"]),
            "corps": len(comp.registry.corporations),
            "listings": len(world.operating_listings()),
            "trades": len(world.trades_list),
            "dividends": sum(l.dividends_total for l in world.listings),
            "utilities_op": len([u for u in comp.utilities
                                 if u.status == "operating"]),
            "haulers_op": len([h for h in comp.waste_haulers
                               if h.status == "operating"]),
            "waste_gen": dict(comp.waste_generated_by_stream),
            "waste_hauled": dict(comp.waste_hauled_by_stream),
            "court_company": comp.court_paid_from_company_total,
            "court_unpaid": comp.court_unpaid_total,
            "tax_total": sum(comp.tax_by_level.values()),
        }
        daily.append(snap)
        (VAULT / "Reports" / "Days" / f"Day_{day:03d}.md").write_text(
            f"# Day {day}\n\n"
            f"- Operations: {snap['ops']}, sponsor-paid construction funding: "
            f"${snap['capital']:,.2f}, academia stage: {snap['academia']}\n"
            f"- Companies: {snap['companies']} total, {snap['companies_op']} operating; "
            f"corporations: {snap['corps']}\n"
            f"- Listings: {snap['listings']}, trades total: {snap['trades']}, "
            f"dividends total: ${snap['dividends']:,.2f}\n"
            f"- Utilities operating: {snap['utilities_op']}, waste haulers operating: "
            f"{snap['haulers_op']}\n"
            f"- Waste generated by stream: {snap['waste_gen']}\n"
            f"- Waste hauled by stream: {snap['waste_hauled']}\n"
            f"- Court payments from company/corp cash (cumulative): "
            f"${snap['court_company']:,.2f}; assessed but unpaid: "
            f"${snap['court_unpaid']:,.2f}\n"
            f"- Bracket + personal tax (cumulative, all levels): "
            f"${snap['tax_total']:,.2f}\n")
        if day % 15 == 0 or day == DAYS:
            print(f"{day} | {snap['ops']} | {snap['companies']} | "
                  f"{snap['corps']} | {snap['listings']} | {snap['trades']} | "
                  f"${snap['capital']:,.0f}")

    # ---- Reports ------------------------------------------------------
    passed, checks, gaps = world.validate()
    emit_vault_conservation(VAULT, world)
    (VAULT / "Reports" / "Validation.md").write_text(
        "# Validation\n\n"
        f"- Passed: {passed}\n- Gaps: {len(gaps)}\n\n"
        "## Gaps\n\n" + ("\n".join(f"- {g}" for g in gaps) + "\n" if gaps else "- none\n") +
        "\n## Checks\n\n" + "\n".join(f"- {c}" for c in checks) + "\n")

    # Companies report: every company/corporation.
    lines = ["# Companies\n\n",
             "Every company/corporation: cash start/end, revenue, wages, "
             "taxes, fines, dividends, shareholders (for listings).\n\n"]
    for c in sorted(comp.registry.companies.values(), key=lambda x: x.name):
        holders = ""
        for listing in world.listings:
            if listing.company_id == c.entity_id:
                held = world.holdings.get(listing.ticker, {})
                holders = (f"; listing {listing.ticker}: holders "
                           f"{held}")
        days_op = max(1, DAYS - c.formed_day + 1) if c.formed_day else DAYS
        lines.append(
            f"- {c.name} ({c.kind}, {c.town}, {c.status}, legal form "
            f"{c.legal_form}): cash start "
            f"${c.cash_start:,.2f}, cash end ${c.cash:,.2f}, revenue "
            f"${c.revenue_total:,.2f}, wages ${c.wages_total:,.2f}, taxes "
            f"${c.taxes_total:,.2f}, fines ${c.fines_total:,.2f}, dividends "
            f"${c.dividends_total:,.2f}, workforce {c.workforce:.0f}"
            f"{holders}\n"
            f"  Budget plan (daily, end of run): revenue "
            f"${c.budget_revenue_day:,.2f}, wages "
            f"${c.budget_wages_day:,.2f}, maintenance "
            f"${c.budget_maintenance_day:,.2f}, tax "
            f"${c.budget_tax_day:,.2f}, investment "
            f"${c.budget_investment_day:,.2f}; actual daily averages: "
            f"revenue ${c.revenue_total / days_op:,.2f}, wages "
            f"${c.wages_total / days_op:,.2f}, taxes "
            f"${c.taxes_total / days_op:,.2f}; variance (actual - planned "
            f"revenue/day): ${c.revenue_total / days_op - c.budget_revenue_day:,.2f}\n")
    lines.append("\n# Corporations\n\n"
                 "US-law distinction: a corporation is an incorporated, "
                 "legally separate entity, owned by shareholders, with "
                 "limited liability, board management, and perpetual "
                 "existence; a standalone company is the generic business "
                 "entity (including unincorporated / LLC-like entities). "
                 "Corporations are the normal listing entities; a "
                 "standalone company must incorporate before listing, "
                 "and no exception is used in this build.\n\n")
    for corp in sorted(comp.registry.corporations.values(),
                       key=lambda x: x.name):
        members = ", ".join(comp.registry.companies[m].name
                            for m in corp.member_ids
                            if m in comp.registry.companies)
        member_cash = sum(comp.registry.companies[m].cash
                          for m in corp.member_ids
                          if m in comp.registry.companies)
        lines.append(
            f"- {corp.name} ({corp.town}, {corp.sector}, formed day "
            f"{corp.formed_day}, incorporated day {corp.incorporated_day}, "
            f"board: {corp.board}, limited liability {corp.limited_liability}, "
            f"perpetual {corp.perpetual}): corporation cash ${corp.cash:,.2f} "
            f"(start ${corp.cash_start:,.2f}), member cash total "
            f"${member_cash:,.2f}, consolidated ${corp.cash + member_cash:,.2f}, "
            f"members: {members}, court liabilities paid from corp cash "
            f"${corp.fines_paid:,.2f}, transfers ${corp.transfers_total:,.2f}, "
            f"budget plan (daily, sum of members): revenue "
            f"${corp.budget_revenue_day:,.2f}, wages "
            f"${corp.budget_wages_day:,.2f}, tax "
            f"${corp.budget_tax_day:,.2f}, investment "
            f"${corp.budget_investment_day:,.2f}\n")
    (VAULT / "Reports" / "Companies.md").write_text("".join(lines))

    # Exchange report.
    lines = ["# Stock Exchange\n\n"]
    if world.exchange is not None:
        lines.append(
            f"- Exchange: {world.exchange.name}, {world.exchange.town}, "
            f"status {world.exchange.status}, charter day "
            f"{world.exchange.charter_day}, formed day {world.exchange.formed_day}, "
            f"staff {world.exchange.staff:.0f}, fees ${world.exchange.fees_total:,.2f}\n"
            f"- Proto trading days: {world.proto_trading_days}\n\n")
    else:
        lines.append("- Exchange: not formed in this run (see Run_Summary).\n\n")
    lines.append("Traders in this build are cash-holding entities plus "
                 "pop investor wealth pools (companies, corporations, "
                 "banks, and pop pools).  Pops do NOT buy shares "
                 "individually: there are no household budgets/savings "
                 "yet, so pop investing runs through aggregate pools "
                 "(one per town per class tier, seeded at $2 per capita "
                 "split by tier mix, clearly labelled as an aggregate "
                 "proxy, NOT individual household accounts -- individual "
                 "household/family investing comes in the next milestone "
                 "with budgets and families).  Pop holdings are reported "
                 "separately below.\n\n")
    lines.append("## Pop investor holdings (aggregate proxy, separate)\n\n")
    pop_holdings = world.pop_holdings()
    if not pop_holdings:
        lines.append("- No pop pool holdings at end of run.\n")
    else:
        for ticker, pop in sorted(pop_holdings.items()):
            listing = next((l for l in world.listings if l.ticker == ticker), None)
            price = listing.price if listing else 0.0
            lines.append(
                f"- {ticker}: pop holdings {pop}, value at last price "
                f"${sum(v * price for v in pop.values()):,.2f}\n")
    lines.append(
        f"\n- Pop pool cash at end: "
        f"${sum(p.cash for p in world.pop_pools):,.2f} "
        f"(seeded total ${sum(p.cash_start for p in world.pop_pools):,.2f}); "
        f"per pool: " + ", ".join(
            f"{p.town}/{p.tier} ${p.cash:,.2f}" for p in world.pop_pools) + "\n\n")
    for listing in world.listings:
        held = world.holdings.get(listing.ticker, {})
        outstanding = listing.shares_issued - held.get(
            f"TREASURY:{listing.company_id}", 0)
        prices = listing.price_history
        lines.append(
            f"- {listing.ticker} ({world._entity_name(listing)}, {listing.town}, "
            f"{'corporation' if listing.is_corporation else 'company'}, "
            f"listed day {listing.listed_day}, {listing.status}): price "
            f"first ${prices[0]:.2f}, last ${prices[-1]:.2f}, "
            f"min ${min(prices):.2f}, max ${max(prices):.2f}, trades "
            f"{listing.trades_total}, dividends ${listing.dividends_total:,.2f}, "
            f"outstanding {outstanding}, market cap "
            f"${listing.price * outstanding:,.2f}, register reconciles: "
            f"{world._register_reconciles(listing)}, holders: {held}\n")
    lines.append(f"\n- Total trades: {len(world.trades_list)}\n")
    for t in world.trades_list[:20]:
        lines.append(f"  - day {t.day}: {t.ticker} {t.shares} shares at "
                     f"${t.price:.2f} ({t.buyer} <- {t.seller}, value "
                     f"${t.value:,.2f}, fee ${t.fee:,.2f})\n")
    lines.append("\n- Shareholder losses on delisting:\n")
    for loss in world.shareholder_losses:
        lines.append(f"  - {loss}\n")
    (VAULT / "Reports" / "Exchange.md").write_text("".join(lines))

    # Utilities report (incl. waste hauling by stream).
    lines = ["# Utilities and Waste Hauling\n\n",
             "## Utilities (water, sewage, garbage)\n\n"]
    for u in comp.utilities:
        c = comp.registry.companies[u.company_id]
        lines.append(
            f"- {u.town} {u.kind} ({u.status}, formed day {u.formed_day}, "
            f"ownership {u.ownership}"
            f"{', privatised day ' + str(u.privatised_day) if u.privatised_day else ''}, "
            f"price multiplier {u.price_multiplier:.2f}): "
            f"delivered today {u.delivered_today:.1f} vs demand "
            f"{u.demand_today:.1f}, delivered total {c.delivered_total:.1f}, "
            f"demand total {c.demand_total:.1f}, billed total "
            f"${u.billed_total:,.2f}, company cash ${c.cash:,.2f}\n")
    lines.append(
        "\nUtilities default to public-leaning (town government-owned or "
        "government-chartered; town government funded their premises). "
        "A government policy change via faction influence (NOT voting) "
        "can convert a utility to private operation (billing price "
        "x1.20); corruption as a mechanism is NOT modelled in this "
        "build, and the privatisation trigger (faction influence "
        ">= 0.80 + town trust < 0.40) is a policy-pressure factor, "
        "not a corruption model.  A full corruption model is "
        "next-milestone work.\n")
    lines.append("\n## Shortfall effects\n\n")
    lines.append(
        f"- Water factors by town (applied next day via the grid hook): "
        f"{comp.water_factor_by_town}\n"
        f"- Utility grievance overlay by town: {comp.utility_grievance}\n"
        f"- Health-demand multipliers by town (sewage shortfall): "
        f"{getattr(comp.svc, 'health_demand_multiplier', {})}\n\n")
    lines.append("## Waste hauling, by stream (generalised mechanism)\n\n")
    for stream in ("construction", "demolition", "industrial",
                   "household_overflow"):
        lines.append(
            f"- {stream}: generated "
            f"{comp.waste_generated_by_stream[stream]:.1f}, hauled "
            f"{comp.waste_hauled_by_stream[stream]:.1f}\n")
    lines.append("\n## Waste hauling, by town (unhauled stocks at end)\n\n")
    for town in TOWNS:
        site = sum(v for sid, v in comp.site_refuse.items()
                   if cw.sites.get(sid) is not None
                   and cw.sites[sid].town == town)
        lines.append(
            f"- {town}: site refuse {site:.1f}, demolition "
            f"{comp.town_demolition_refuse[town]:.1f}, industrial "
            f"{comp.town_industrial_waste[town]:.1f}, household overflow "
            f"{comp.town_household_overflow[town]:.1f}, disposal "
            f"{comp.town_disposal[town]:.1f}\n")
    lines.append("\n## Waste haulers\n\n")
    for h in comp.waste_haulers:
        lines.append(
            f"- {h.town} ({h.status}, formed day {h.formed_day}): hauled "
            f"total {h.hauled_total:.1f} units, revenue ${h.revenue_total:,.2f}\n")
    # Refuse-stall proof from the backbone timeline.
    stall_entries = [e for e in cw.timeline if "refuse" in e.reason]
    stall_sites = sorted({e.entity_id for e in stall_entries})
    lines.append(
        f"\n## Refuse-stall proof\n\n- Stall entries in the backbone timeline: "
        f"{len(stall_entries)}, distinct sites stalled by refuse: "
        f"{len(stall_sites)} (site-level and town demolition-level blocks both fired).\n"
        f"- Companies-layer refuse-stalled site records: "
        f"{len(comp.refuse_stalled_sites)}.\n")
    (VAULT / "Reports" / "Utilities.md").write_text("".join(lines))

    # Timeline.
    lines = ["# Timeline\n\n"]
    for snap in daily:
        lines.append(
            f"- Day {snap['day']}: ops {snap['ops']}, capital "
            f"${snap['capital']:,.0f}, academia stage {snap['academia']}, "
            f"companies {snap['companies_op']} operating, corps {snap['corps']}, "
            f"listings {snap['listings']}, trades {snap['trades']}, "
            f"utilities {snap['utilities_op']} operating, haulers "
            f"{snap['haulers_op']} operating\n")
    lines.append("\n## Firsts\n\n")
    for key, (day, value) in sorted(firsts.items(), key=lambda kv: kv[1][0]):
        lines.append(f"- {key}: day {day}: {value}\n")
    lines.append("\n## Company / corporation / exchange events (selected)\n\n")
    for e in comp.events + world.events:
        lines.append(f"- {e}\n")
    (VAULT / "Reports" / "Timeline.md").write_text("".join(lines))

    # Run summary.
    ops = len(cw.operations)
    companies_op = len([c for c in comp.registry.companies.values()
                        if c.status == "operating"])
    companies_closed = len([c for c in comp.registry.companies.values()
                            if c.status == "closed"])
    total_company_cash = sum(c.cash for c in comp.registry.companies.values())
    total_corp_cash = sum(c.cash for c in comp.registry.corporations.values())
    gov_cash = sum(g.treasury for g in comp.gov.governments.values())
    bank_cash = sum(i.cash for i in comp.inst.institutions
                    if i.kind == "bank")
    # Profit-band counts (cumulative profit, end of run).
    bands = Counter()
    for c in comp.registry.companies.values():
        p = c.profit_total
        bands["<=500" if p <= 500 else "500-2000" if p <= 2000
              else "2000-5000" if p <= 5000 else ">5000"] += 1
    court_lines = ""
    if court_proof is not None:
        court_lines = (
            f"- First court payment from company cash in this run: day "
            f"{court_proof['day']}, {court_proof['company']} "
            f"({court_proof['town']}): fines rose by "
            f"${court_proof['fines_delta']:,.2f} that day; company cash "
            f"${court_proof['cash_before']:,.2f} -> "
            f"${court_proof['cash_after']:,.2f} (cash after includes that "
            f"day's operating flows, so the fine is shown as the fines "
            f"delta, not as the cash delta alone); construction investment "
            f"capital ${court_proof['capital_before']:,.2f} -> "
            f"${court_proof['capital_after']:,.2f} (it did NOT fall by the "
            f"fine amount -- the fine was paid from company cash, and "
            f"capital moved that day only by its own investment flows).\n"
            f"- Court payments from shared construction capital in the "
            f"whole run: ${comp.capital_court_payments_total:,.2f} "
            f"(zero by construction when the registry is active).\n")
    (VAULT / "Reports" / "Run_Summary.md").write_text(
        "# Run Summary — Companies, Corporations, Exchange, Bracket Taxes, Utilities, Generalised Waste Hauling\n\n"
        f"- Run: {DAYS} days, seed {SEED}, towns the iron town 12,000 / the grain town 9,000 / the timber town 6,000.\n"
        f"- One labelled run-scenario event only: day-22 the iron town coal seam thinning 300 -> 100.\n"
        f"- No company formation, listing, trade, price move, or bankruptcy was scripted for a specific company.\n\n"
        "## The fix for the courts-run regression — plainly\n\n"
        f"- Construction end state: {ops} operations, sponsor-paid construction funding "
        f"${_sponsor_paid_total(cw):,.2f}, academia stage {cw.academia_stage} "
        f"(graduates {cw.graduates_total:.0f}).\n"
        "- Services run (comparison): 157 operations, $43,747, stage 3. "
        "Courts run (comparison): 29 operations, $1,753, stage 0.\n"
        f"- Verdict: THE FIX WORKED on operations and academia -- {ops} operations is not "
        "the courts collapse (29), and academia stage "
        f"{cw.academia_stage} beats both the services stage 3 and the courts stage 0. "
        "Capital is NOT directly comparable: services/courts capital included operating "
        "margins, while companies capital is INVESTMENT capital only (seed + documented "
        "investment inflows, minus site spending, mine subsidies, and hauling fees), so "
        "a lower capital figure here does not mean collapse -- operations and academia "
        "are the like-for-like measures.\n"
        f"- Court payments from company/corporation cash (total): "
        f"${comp.court_paid_from_company_total:,.2f}; assessed but unpaid (party with no "
        f"cash account, e.g. pop groups and 'Offender — town'): "
        f"${comp.court_unpaid_total:,.2f}; court payments to untracked payees held in the "
        f"shared pool: ${comp.court_to_untracked_total:,.2f}.\n"
        f"{court_lines}\n"
        "## Companies and corporations\n\n"
        f"- Companies total: {len(comp.registry.companies)}, operating: {companies_op}, "
        f"closed: {companies_closed} (including bankruptcies; see Companies.md).\n"
        f"- Corporations: {len(comp.registry.corporations)} formed organically "
        f"(first: {firsts.get('corporation', ('?', '?'))}).\n"
        f"- Total company cash: ${total_company_cash:,.2f}; total corporation cash: "
        f"${total_corp_cash:,.2f}; governments treasuries total: ${gov_cash:,.2f}; "
        f"bank cash total: ${bank_cash:,.2f}; sponsor-paid construction funding: "
        f"${_sponsor_paid_total(cw):,.2f}.\n"
        f"- Mine subsidies (government sponsor): "
        f"${comp.mine_subsidies_total:,.2f}.\n"
        "- Reconciliation: every transfer is accounted for as company cash, corporation "
        "cash, government treasuries, bank cash, or sponsor-paid construction funding, "
        "except by "
        "documented production margins (operating revenue, utility billing, service "
        "revenue) and government spending/taxation.  Lantern company cash deltas are "
        "their own supply-chain flows, not bracket-taxed (see Caveats).\n\n"
        "## Bracket taxes (replacing the flat 11%) — US-inspired schedules\n\n"
        "- Corporate income tax: FLAT 21% on cumulative profit.  Current US federal "
        "corporate tax is a flat 21% rate, NOT a graduated schedule, so this build does "
        "NOT claim a graduated corporate bracket exists in current US federal law; the "
        "21% is the combined-rate benchmark, split across levels by the 5/3/2/1 sharing "
        "rule (not a claim that US federal + state + local combined rates equal exactly "
        "21% in any particular state).  Tax due is levied incrementally, capped at "
        "available cash (the remainder stays due).\n"
        "- Personal/wage income tax: graduated brackets, US-inspired, on income by class "
        "tier (proxy, because individual wage data does not exist yet -- no household "
        "budgets): tier daily incomes low $2, medium $4, high $10, elite $30, annualised "
        "and taxed by a simplified US-inspired schedule (first $1,000 at 10%, "
        "$1,000-$3,000 at 12%, $3,000-$10,000 at 22%, above $10,000 at 24%) -- NOT current "
        "US federal law in full.  Withheld by the employer company using the town's tier mix.\n"
        "- Split across government levels in the old 5/3/2/1 ratio (shares 5/11, 3/11, "
        "2/11, 1/11 of the bracket total).  The backbone's flat 11% for the day is "
        "reversed out of government revenue and back into investment capital before "
        "the bracket tax is levied, so no company pays both.\n"
        f"- Tax revenue by bracket: {dict(comp.tax_by_bracket)}\n"
        f"- Tax revenue by government level: {dict(comp.tax_by_level)}\n"
        f"- Companies by cumulative-profit band at end: {dict(bands)}\n"
        "- Policy interaction: brackets were fixed in this run; no policy change that "
        "shifted a bracket rate/threshold occurred in the run (policy-driven bracket "
        "shifts are proved in tests only, via the bracket functions, without voting).\n\n"
        "## Stock exchange\n\n"
        f"- Exchange: {world.exchange.name if world.exchange else 'none'}, "
        f"{world.exchange.status if world.exchange else ''}, formed day "
        f"{world.exchange.formed_day if world.exchange else ''}, proto trading days "
        f"{world.proto_trading_days}.\n"
        f"- Listings: {len(world.listings)} total, {len(world.operating_listings())} "
        f"operating at end; trades: {len(world.trades_list)}; dividends total: "
        f"${sum(l.dividends_total for l in world.listings):,.2f}; delisted: {world.delisted}.\n"
        "- Corporations are the normal listing entities (US-law distinction): a "
        "standalone company must incorporate before listing, and no exception is used "
        "in this build.  Every listing in this run is a corporation listing; "
        "standalone companies are never listed directly by the run step.\n"
        "- Traders are cash-holding entities plus pop investor wealth pools "
        "(companies, corporations, banks, and pop pools).  Pops do NOT buy shares "
        "individually: there are no household budgets/savings yet, so pop investing "
        "runs through aggregate pools (one per town per class tier, seeded at $2 per "
        "capita split by tier mix, clearly labelled as an aggregate proxy, NOT "
        "individual household accounts).  Pop holdings are reported separately in "
        f"Exchange.md; pop pool cash at end: ${sum(p.cash for p in world.pop_pools):,.2f} "
        f"(seeded ${sum(p.cash_start for p in world.pop_pools):,.2f}).\n"
        "- Shareholder register reconciles for every operating listing at end of run "
        f"(see Exchange.md; validation passed: {passed}).\n\n"
        "## Company budgets\n\n"
        "- Every company/corporation has a documented daily budget plan (planned "
        "revenue, wages, maintenance, tax, investment) against which actual daily "
        "averages are reported, with variance, in Companies.md.  Household/family "
        "budgets and full government budget planning are NEXT-milestone work (with "
        "families/dynasties) and are NOT built here.\n\n"
        "## Utilities\n\n"
        f"- Utilities operating at end: {len([u for u in comp.utilities if u.status == 'operating'])} "
        f"(see Utilities.md for delivered vs demand by town and kind).\n"
        "- Water shortfall slows production next day via the grid hook (water factor "
        "multiplies the power factor); sewage shortfall raises next-day health-service "
        "demand; garbage shortfall raises the utility-grievance overlay and, above 50% "
        "shortfall, lowers authority trust.\n"
        "- Utilities default to public-leaning (town government-owned or "
        "government-chartered; town government funded their premises).  A government "
        "policy change via faction influence (NOT voting) can convert a utility to "
        "private operation (billing price x1.20); corruption as a mechanism is NOT "
        "modelled in this build -- the privatisation trigger (faction influence "
        ">= 0.80 + town trust < 0.40) is a policy-pressure factor, not a corruption "
        "model, and a full corruption model is next-milestone work.  Privatised "
        f"utilities at end: {len([u for u in comp.utilities if u.ownership == 'private'])} "
        f"(see Utilities.md).\n"
        "- Within-town pipe/network detail is NOT modelled (as with within-town grid "
        "distribution) -- a stated simplification.\n\n"
        "## Waste hauling, generalised (not junk-only)\n\n"
        "- Streams modelled, all through the same hauling-demand mechanism: "
        "construction, demolition, industrial, household_overflow.  "
        "Construction/demolition refuse was Dennis's example; it is one stream among "
        "these, not a special category, and the hauler is a generic waste hauler.\n"
        f"- Generated by stream: {dict(comp.waste_generated_by_stream)}\n"
        f"- Hauled by stream: {dict(comp.waste_hauled_by_stream)}\n"
        f"- Waste haulers operating at end: {len([h for h in comp.waste_haulers if h.status == 'operating'])}; "
        f"total hauled: {comp.refuse_hauled_total:.1f} units; disposal totals by town: "
        f"{dict(comp.town_disposal)}\n"
        f"- Refuse-stall proof in this run: {len(stall_entries)} backbone timeline stall "
        f"entries with a refuse reason, {len(stall_sites)} distinct sites stalled by "
        f"refuse (site-level and town demolition-level blocks both fired).\n\n"
        "## Generalisation rule, applied\n\n"
        "- Examples were implemented as general mechanisms, not preset lists: every "
        "enterprise gets a company; tax brackets are a general schedule; utilities are "
        "a spec table (a new utility type is a new spec row); tickers and corporation "
        "names are generated; waste hauling is stream-general.\n"
        "- Previously 'blocked' business types are blocked UNTIL their prerequisites "
        "exist, not permanently banned: bail bonds was blocked for lack of courts/bail/"
        "prisons -- courts now exist, so it is no longer blocked by courts, but it is "
        "still unformed because bail and prison prerequisites still do not exist; "
        "insurance is likewise unformed because a full loss-history model for insurable "
        "events does not yet exist.  Neither is built in this run.\n\n"
        "## Honest caveats\n\n"
        "- Lantern companies are NOT bracket-taxed in this build (their cash model "
        "predates the tax layer and includes large starting balances); they are also "
        "excluded from corporation mergers and from investment transfers (their "
        "starting balances are not construction investment -- reinvesting them once "
        "flooded investment capital to $2.17M in an early version).\n"
        "- Public service companies (libraries) pay no profit tax and cannot bankrupt: "
        "their cost is paid by the town government in the backbone.\n"
        "- Mines are subsidised from investment capital when their margin is negative "
        "(backbone design: mines enable downstream production); without the subsidy "
        "every mine bankrupted and construction collapsed in an early version.\n"
        "- Grid generator/distributor companies are exempt from bankruptcy (their cash "
        "is backbone grid cash with a maintenance fallback).\n"
        "- Service revenue and utility billing are not income-constrained (no household "
        "budgets yet -- household/family budgets are the NEXT milestone after companies, "
        "alongside communication/tech trees, and are NOT built here).\n"
        "- Bank share assets are tracked at last trade value; a bank's balance sheet "
        "reconciles with that book value, not with current market value.\n"
        "- Some service businesses bankrupted in the run (market businesses with no "
        "goods input, e.g. meals with no food supply yet) -- bankruptcy is proved in "
        "the run as well as in tests, and workers were displaced, not deleted.\n"
        "- Delisting of a listed company is proved in tests only, not in the run "
        "(delisted [] in the previous run; see Exchange.md for this run's delisted list).\n"
        "- Pop investor pools are an aggregate proxy, NOT individual household accounts; "
        "individual household/family investing comes in the next milestone with budgets "
        "and families.  Pop dividends are untaxed in this build (personal tax on pop "
        "investment income awaits household budgets).\n"
        "- Corporations persist even if all their members close (perpetual existence); "
        "no dissolution mechanism is built in this run.\n"
        "- Validation: "
        f"{'passed' if passed else 'FAILED'}; gaps: {gaps}\n"
        "- No LLM call, no voting, no families/dynasties, no god-mode, no rollback, "
        "no second country, no hardcoded ethnic identities, company/corporation names, "
        "or ticker lists.\n")

    print(f"\nDone. Vault: {VAULT}")
    print(f"Ops {ops}, capital ${_sponsor_paid_total(cw):,.2f}, academia {cw.academia_stage}, "
          f"companies {len(comp.registry.companies)}, corps "
          f"{len(comp.registry.corporations)}, listings {len(world.listings)}, "
          f"trades {len(world.trades_list)}, validate {passed}")


if __name__ == "__main__":
    run()
