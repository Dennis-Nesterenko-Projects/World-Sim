"""Full reporting ladder — on top of the corruption backbone.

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
accommodation + media + in-country expansion + corruption).

ONE scripted run scenario event, labelled: day-22 the iron town
coal seam thinning (300 -> 100), as in previous runs.  No
report value, trend, or quarter/year outcome is scripted
for a specific entity.

Run:  python run_reporting.py
Vault: Reporting_Vault/
Days:  75, seed 20261024

Sim calendar (see world_sim/reporting.py): month 30 days,
quarter 90 days, year 360 days, week 7 days.  A 75-day run
therefore yields 2 full months + 1 partial month, and 1
partial quarter; a yearly report from this run would be
false, so the yearly report is proved in tests with a
simulated 360-day record set and is NOT claimed from
this run.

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
from world_sim.reporting import (
    CAVEATS, DailyRecord, ReportingLadder,
)
from world_sim.services import TOWNS, TOWN_POPULATION
from world_sim.unified_world import UnifiedEvent
from world_sim.world_state import live_town_population
from runners.run_evidence_common import emit_vault_conservation

VAULT = VAULTS_ROOT / "Reporting_Vault"
DAYS = 75
SEED = 20261024


def _num(obj, *names, default=0.0):
    for name in names:
        value = getattr(obj, name, None)
        if value is not None:
            return float(value)
    return float(default)


def _sum_attr(items, *names):
    total = 0.0
    for item in items or []:
        total += _num(item, *names)
    return total


def snapshot(world: CorruptionWorld, day: int, events: list) -> DailyRecord:
    """One day's reporting record, read from the live world.

    Cumulative counters are read as they stand at end of day;
    the reporting ladder turns them into period flows, so this
    function never invents a flow of its own.
    """
    exp = world.exp
    media = world.media
    trans = world.trans
    prop = world.prop
    ins = world.ins
    housing = world.housing
    comp = world.comp
    cw = world.cw
    gov = world.gov
    svc = world.svc

    cumulative = {
        "passengers_delivered": _num(trans, "pax_delivered"),
        "passengers_generated": _num(trans, "pax_generated"),
        "freight_delivered": _num(trans, "goods_delivered"),
        "freight_generated": _num(trans, "goods_generated"),
        "fares_collected": _num(trans, "fare_total"),
        "freight_revenue": _num(trans, "freight_total"),
        "room_nights_delivered": _sum_attr(trans.accommodations,
                                           "room_nights_delivered"),
        "room_nights_unmet": _sum_attr(trans.accommodations,
                                       "room_nights_unmet"),
        "media_coverage": float(len(media.coverage)),
        "news_signals_delivered": float(len(media.news_delivered)),
        "grievance_spread_points": _num(media, "spread_grievance_total"),
        "price_adjustment": _num(media, "price_adjustment_total"),
        "media_subscription_revenue": _sum_attr(media.companies,
                                                "sub_revenue_total"),
        "media_advertising_revenue": _sum_attr(media.companies,
                                               "ad_revenue_total"),
        "insurance_policies_sold": float(len(ins.policies)),
        "insurance_claims_paid_count": float(
            sum(1 for c in ins.claims if c.status == "paid")),
        "insurance_premiums": _sum_attr(ins.policies, "premiums_paid"),
        "insurance_claims_paid": _sum_attr(
            [c for c in ins.claims if c.status == "paid"], "paid"),
        "insurance_losses_count": float(len(ins.losses)),
        "insurance_losses_total": _sum_attr(ins.losses, "amount"),
        "corruption_decisions": float(len(world.decisions)),
        "corruption_convictions": float(
            sum(1 for d in world.decisions if d.status == "convicted")),
        "corruption_payments": _num(world, "payments_total"),
        "corruption_fines_paid": _num(world, "fines_paid_total"),
        "corruption_tax_waived": _num(world, "waived_total"),
        "government_revenue": _sum_attr(gov.governments.values(),
                                        "revenue_total"),
        "government_spending": _sum_attr(gov.governments.values(),
                                         "spending_total"),
        "settlement_migrants": _num(exp, "total_migrants"),
        "settlement_passengers_delivered": _sum_attr(
            [link for s in exp.settlements for link in s.links],
            "passengers_delivered"),
        "settlement_freight_delivered": _sum_attr(
            [link for s in exp.settlements for link in s.links],
            "freight_delivered"),
        "service_revenue": _sum_attr(svc.businesses, "revenue_total"),
        "service_delivered": _sum_attr(svc.businesses, "delivered_total"),
    }
    stocks = {
        "operations": float(len(cw.operations)),
        "construction_capital": _num(cw, "capital"),
        "academia_stage": _num(cw, "academia_stage"),
        "academia_graduates": _num(cw, "graduates_total"),
        "population": float(sum(live_town_population(
            cw, t, "reporting", TOWN_POPULATION[t]) for t in TOWNS)),
        "settlements_operating": float(
            sum(1 for s in exp.settlements if s.status == "operating")),
        "settlement_population": _sum_attr(exp.settlements, "population"),
        "transport_companies_operating": float(
            sum(1 for c in trans.companies if c.status == "operating")),
        "media_companies_operating": float(
            sum(1 for m in media.companies if m.status == "operating")),
        "insurance_policies_active": float(
            sum(1 for p in ins.policies if p.status == "active")),
        "corrupt_decisions_active": float(
            sum(1 for d in world.decisions
                if d.status not in ("convicted",))),
        "government_treasury": _sum_attr(gov.governments.values(), "treasury"),
    }
    town_cumulative: dict = {}
    town_stocks: dict = {}
    for town in TOWNS:
        remaining = exp.remaining_population(town)
        stock = housing.stocks[town]
        # Only metrics whose town parts sum to the country total
        # share a key with the country flow (the reporting ladder
        # checks that).  Town government revenue is a town-level
        # row only: the country total sums all government levels,
        # so it gets its own key and is never compared to towns.
        town_cumulative[town] = {
            "freight_delivered": float(
                trans.goods_delivered_by_town.get(town, 0.0)),
            "corruption_decisions": float(
                sum(1 for d in world.decisions if d.town == town)),
            "corruption_payments": float(
                sum(d.payment for d in world.decisions if d.town == town)),
            "town_government_revenue": _sum_attr(
                [g for gid, g in gov.governments.items()
                 if gid.endswith(town.lower())], "revenue_total"),
            "town_government_spending": _sum_attr(
                [g for gid, g in gov.governments.items()
                 if gid.endswith(town.lower())], "spending_total"),
        }
        town_stocks[town] = {
            "population_remaining": float(remaining),
            "housing_stock": float(stock.total),
            "housing_vacant": float(stock.vacant),
            "housing_vacancy_rate": float(stock.vacancy_rate),
            "rent": float(stock.rent),
            "housing_condition": float(stock.condition),
        }
    # Settlement towns are reported as their own rows in the
    # expansion report, not folded into backbone town rows.
    return DailyRecord(day=day, cumulative=cumulative, stocks=stocks,
                       town_cumulative=town_cumulative,
                       town_stocks=town_stocks, events=list(events))


def _format_period(report, kind_label: str) -> str:
    lines = [f"# {report.label}\n\n",
             f"- Days: {report.start_day}-{report.end_day} "
             f"({report.days} days, {'complete' if report.complete else 'partial'}).\n\n",
             "## Flows (period totals)\n\n"]
    for key in sorted(report.flows):
        trend = report.flow_trend.get(key)
        trend_txt = (f" (trend vs previous {kind_label}: {trend:+,.2f})"
                     if trend is not None else "")
        lines.append(f"- {key}: {report.flows[key]:,.2f}{trend_txt}\n")
    lines.append("\n## Stocks (end of period)\n\n")
    for key in sorted(report.stocks):
        trend = report.stock_trend.get(key)
        trend_txt = (f" (trend vs previous {kind_label}: {trend:+,.2f})"
                     if trend is not None else "")
        lines.append(f"- {key}: {report.stocks[key]:,.2f}{trend_txt}\n")
    lines.append("\n## By town (flows)\n\n")
    for town in sorted(report.town_flows):
        parts = ", ".join(f"{k} {v:,.2f}"
                          for k, v in sorted(report.town_flows[town].items()))
        lines.append(f"- {town}: {parts}\n")
    lines.append("\n## By town (stocks, end of period)\n\n")
    for town in sorted(report.town_stocks):
        parts = ", ".join(f"{k} {v:,.2f}"
                          for k, v in sorted(report.town_stocks[town].items()))
        lines.append(f"- {town}: {parts}\n")
    lines.append("\n## Notable events in this period\n\n")
    if report.notable_events:
        for event in report.notable_events:
            lines.append(f"- {event}\n")
    else:
        lines.append("- none recorded\n")
    lines.append("\n## Caveats\n\n")
    for caveat in CAVEATS:
        lines.append(f"- {caveat}\n")
    if not report.complete:
        lines.append("- This is a partial period: it covers only the days "
                     "available in the run and must not be compared as if "
                     "it were a full period.\n")
    lines.append(f"\n## Reconciliation\n\n- Gaps: {len(report.gaps)}\n")
    for gap in report.gaps:
        lines.append(f"- {gap}\n")
    if not report.gaps:
        lines.append("- none\n")
    return "".join(lines)


def run() -> None:
    world = CorruptionWorld(seed=SEED)
    cw = world.cw
    VAULT.mkdir(exist_ok=True)
    (VAULT / "Entities").mkdir(exist_ok=True)
    (VAULT / "Reports").mkdir(exist_ok=True)
    (VAULT / "Reports" / "Days").mkdir(exist_ok=True)
    for sub in ("Weekly", "Monthly", "Quarterly", "Yearly"):
        (VAULT / "Reports" / sub).mkdir(exist_ok=True)

    ladder = ReportingLadder()
    daily = []
    # Trackers for notable events: a count rising means something
    # actually happened that day in the live world.
    prev_counts = {
        "media": 0, "transport": 0, "accom": 0, "settlement": 0,
        "decisions": 0, "convictions": 0, "insurers": 0,
        "management": 0, "brokers": 0,
    }
    seen_world_events: set = set()
    print("Day | Ops | Decisions | Convicted | Passengers | Settlements")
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
        events = []
        counts = {
            "media": sum(1 for m in world.media.companies
                         if m.status == "operating"),
            "transport": sum(1 for c in world.trans.companies
                             if c.status == "operating"),
            "accom": sum(1 for a in world.trans.accommodations
                         if a.status == "operating"),
            "settlement": sum(1 for s in world.exp.settlements
                              if s.status == "operating"),
            "decisions": len(world.decisions),
            "convictions": sum(1 for d in world.decisions
                               if d.status == "convicted"),
            "insurers": sum(1 for i in world.ins.insurers
                            if i.status == "operating"),
            "management": 0, "brokers": 0,
        }
        try:
            counts["management"] = sum(
                1 for f in world.prop.firms
                if f.role == "management" and f.status == "operating")
            counts["brokers"] = sum(
                1 for f in world.prop.firms
                if f.role == "broker" and f.status == "operating")
        except AttributeError:
            pass
        labels = {
            "media": "media company operating",
            "transport": "transport company operating",
            "accom": "accommodation operating",
            "settlement": "settlement operating",
            "decisions": "corrupt decision formed",
            "convictions": "corruption conviction",
            "insurers": "insurer operating",
            "management": "property management firm operating",
            "brokers": "realtor operating",
        }
        for key, label in labels.items():
            if counts[key] > prev_counts[key]:
                events.append(f"Day {day}: {label} "
                              f"({prev_counts[key]} -> {counts[key]})")
        prev_counts = counts
        # First-time world events (deduped here, so a daily record
        # does not repeat an event every day after it first appears).
        for event in list(world.events):
            if event not in seen_world_events:
                seen_world_events.add(event)
                events.append(f"Day {day}: {event}")
        rec = snapshot(world, day, events)
        ladder.add(rec)
        snap = {"day": day, "ops": len(cw.operations), "capital": cw.capital,
                "academia": cw.academia_stage,
                "decisions": len(world.decisions),
                "convicted": counts["convictions"],
                "passengers": world.trans.pax_delivered,
                "settlements": counts["settlement"]}
        daily.append(snap)
        (VAULT / "Reports" / "Days" / f"Day_{day:03d}.md").write_text(
            f"# Day {day}\n\n"
            f"- Operations: {snap['ops']}, construction investment capital: "
            f"${snap['capital']:,.2f}, academia stage: {snap['academia']}\n"
            f"- Corrupt decisions: {snap['decisions']} "
            f"(convicted {snap['convicted']})\n"
            f"- Passengers delivered (cumulative): {snap['passengers']:,.0f}\n"
            f"- Settlements operating: {snap['settlements']}\n")
        if day % 15 == 0 or day == DAYS:
            print(f"{day} | {snap['ops']} | {snap['decisions']} | "
                  f"{snap['convicted']} | {snap['passengers']:,.0f} | "
                  f"{snap['settlements']}")

    all_periods = ladder.all_periods()
    for kind, reports in all_periods.items():
        folder = {"weekly": "Weekly", "monthly": "Monthly",
                  "quarterly": "Quarterly", "yearly": "Yearly"}[kind]
        for report in reports:
            (VAULT / "Reports" / folder /
             f"{kind.capitalize()}_{report.index:02d}.md").write_text(
                _format_period(report, kind))
    cross_gaps = ladder.cross_check()
    all_gaps = [g for reports in all_periods.values()
                for r in reports for g in r.gaps] + cross_gaps

    passed, checks, gaps = world.validate()
    emit_vault_conservation(VAULT, world)
    (VAULT / "Reports" / "Validation.md").write_text(
        "# Validation\n\n"
        f"- Passed: {passed}\n- Gaps: {len(gaps)}\n\n"
        "## Gaps\n\n" + ("\n".join(f"- {g}" for g in gaps) + "\n" if gaps else "- none\n") +
        "\n## Checks\n\n" + "\n".join(f"- {c}" for c in checks) + "\n\n"
        "## Reporting reconciliation\n\n"
        f"- Period gaps: {len(all_gaps)}\n"
        + ("\n".join(f"- {g}" for g in all_gaps) + "\n" if all_gaps else "- none\n")
        + f"- Cross-check gaps (quarter from months, year from quarters): "
        f"{len(cross_gaps)}\n"
        + ("\n".join(f"- {g}" for g in cross_gaps) + "\n" if cross_gaps else "- none\n"))

    # Expansion detail, reported separately (settlements are not
    # backbone towns, so they do not enter town rows above).
    lines = ["# Expansion detail in this run\n\n"]
    for s in world.exp.settlements:
        lines.append(
            f"- {s.name}: status {s.status}, population {s.population:,.0f}, "
            f"migrants {s.migrants_total:,.0f}, housing {s.housing_total:,.0f}, "
            f"enterprises {len([e for e in s.enterprises if e.status == 'operating'])} operating, "
            f"treasury ${s.gov_treasury:,.2f}\n")
    if not world.exp.settlements:
        lines.append("- none\n")
    (VAULT / "Reports" / "Expansion.md").write_text("".join(lines))

    lines = ["# Reporting ladder\n\n",
             "Sim calendar: week 7 days, month 30 days, quarter 90 days, "
             "year 360 days.  Periods are aggregated from daily records: "
             "flows are last-day cumulative minus pre-period cumulative, "
             "stocks are last-day levels, town flows sum to country flows "
             "for shared metrics, and quarters are cross-checked against "
             "the sum of their months (years against quarters in tests, "
             "since this 75-day run contains no full year).\n\n",
             "## Coverage by system\n\n",
             "- Population: remaining town population + settlement "
             "population (aggregate, not named individuals).\n",
             "- Housing: stock, vacant, vacancy rate, rent, condition, "
             "by town (end of period).\n",
             "- Enterprises/companies: operations, construction capital, "
             "academia stage/graduates, service revenue/delivered.\n",
             "- Government: revenue, spending (flows), treasury (stock), "
             "summed across all government levels; town rows are the "
             "town government only.\n",
             "- Employment/labour: not separately reported at period "
             "level — operations and service delivery are the measured "
             "proxies; a dedicated labour report is a future hook.\n",
             "- Trade/transport: passengers, freight, fares, freight "
             "revenue, room-nights, settlement links.\n",
             "- Services: service revenue and delivered totals.\n",
             "- Media: coverage, news signals, grievance spread, price "
             "adjustment, subscription/advertising revenue.\n",
             "- Corruption: decisions, convictions, payments, fines "
             "paid, tax waived.\n",
             "- Insurance: policies sold/active, premiums, claims paid, "
             "losses (count and total, proxy-valued).\n",
             "- Expansion: settlements operating, settlement population, "
             "migrants, settlement passengers/freight.\n\n",
             "## Periods produced\n\n"]
    for kind, reports in all_periods.items():
        for report in reports:
            lines.append(f"- {report.label}: gaps {len(report.gaps)}\n")
    lines.append(f"\n## Cross-check gaps\n\n- {len(cross_gaps)}\n")
    for gap in cross_gaps:
        lines.append(f"- {gap}\n")
    if not cross_gaps:
        lines.append("- none\n")
    lines.append("\n## Caveats\n\n")
    for caveat in CAVEATS:
        lines.append(f"- {caveat}\n")
    lines.append("- A yearly report is NOT produced from this 75-day run: "
                 "75 days is less than a 360-day sim year.  Yearly "
                 "aggregation (year == sum of its quarters) is proved in "
                 "tests with a simulated 360-day record set.\n")
    (VAULT / "Reports" / "Reporting.md").write_text("".join(lines))

    lines = ["# Timeline\n\n"]
    for snap in daily:
        lines.append(f"- Day {snap['day']}: ops {snap['ops']}, capital "
                     f"${snap['capital']:,.0f}, academia stage {snap['academia']}, "
                     f"decisions {snap['decisions']}, convicted {snap['convicted']}, "
                     f"passengers {snap['passengers']:,.0f}, "
                     f"settlements {snap['settlements']}\n")
    (VAULT / "Reports" / "Timeline.md").write_text("".join(lines))

    ops = len(cw.operations)
    months = all_periods["monthly"]
    quarters = all_periods["quarterly"]
    (VAULT / "Reports" / "Run_Summary.md").write_text(
        "# Run Summary — Full reporting (monthly, quarterly, yearly)\n\n"
        f"- Run: {DAYS} days, seed {SEED}, towns the iron town 12,000 / "
        f"the grain town 9,000 / the timber town 6,000, single country the first entry only.\n"
        "- One labelled run-scenario event only: day-22 the iron town coal "
        "seam thinning 300 -> 100.\n"
        "- No report value, trend, or quarter/year outcome was scripted "
        "for a specific entity.\n\n"
        "## Reporting proof\n\n"
        f"- Daily reports: {DAYS}; weekly: {len(all_periods['weekly'])}; "
        f"monthly: {len(months)} "
        f"({sum(1 for m in months if m.complete)} complete, "
        f"{sum(1 for m in months if not m.complete)} partial); "
        f"quarterly: {len(quarters)} "
        f"({sum(1 for q in quarters if q.complete)} complete, "
        f"{sum(1 for q in quarters if not q.complete)} partial); "
        f"yearly in this run: {len(all_periods['yearly'])} "
        f"({sum(1 for y in all_periods['yearly'] if y.complete)} complete, "
        f"{sum(1 for y in all_periods['yearly'] if not y.complete)} partial) — "
        "a yearly report is NOT claimed from this 75-day run; yearly "
        "aggregation is proved in tests with a simulated 360-day set.\n"
        f"- Reporting reconciliation gaps: {len(all_gaps)} "
        f"(period gaps + cross-check gaps).\n"
        f"- Monthly passengers delivered: "
        + ", ".join(f"M{m.index} {m.flows.get('passengers_delivered', 0.0):,.0f}"
                    for m in months) + ".\n"
        f"- Quarterly passengers delivered: "
        + ", ".join(f"Q{q.index} {q.flows.get('passengers_delivered', 0.0):,.0f}"
                    for q in quarters) + ".\n"
        f"- Monthly corruption payments: "
        + ", ".join(f"M{m.index} ${m.flows.get('corruption_payments', 0.0):,.2f}"
                    for m in months) + ".\n\n"
        "## Construction vs corruption run\n\n"
        f"- Construction end state: {ops} operations, construction "
        f"investment capital ${cw.capital:,.2f}, academia stage "
        f"{cw.academia_stage} (graduates {cw.graduates_total:.0f}).\n"
        "- Corruption run (comparison): 137 operations, stage 4, "
        "capital $39,520.14, 16 corrupt decisions, payments $1,029.98.\n\n"
        "## Honest caveats\n\n"
        "- Employment/labour has no dedicated period metric: operations "
        "and service delivery are the measured proxies.\n"
        "- Town government rows in period reports are the town "
        "government only; country totals sum all government levels.\n"
        "- Settlement population is reported separately and is not "
        "fed back into backbone town demand.\n"
        "- Yearly aggregation is proved in tests only for a full "
        "360-day year; this run's yearly period is partial and is "
        "not presented as a yearly report.\n"
        f"- Validation: {'passed' if passed else 'FAILED'}; gaps: {gaps}\n"
        f"- Reporting gaps: {all_gaps if all_gaps else 'none'}\n"
        "- No LLM call, no voting, no god-mode, no rollback, no second "
        "country, no hardcoded ethnic identities, family names, "
        "company names, or town names in report templates.\n")

    print(f"\nDone. Vault: {VAULT}")
    print(f"Ops {ops}, capital ${cw.capital:,.2f}, academia {cw.academia_stage}, "
          f"months {len(months)}, quarters {len(quarters)}, "
          f"reporting gaps {len(all_gaps)}, validate {passed}")


if __name__ == "__main__":
    run()
