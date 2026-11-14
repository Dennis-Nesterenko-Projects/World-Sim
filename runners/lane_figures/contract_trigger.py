"""Contract-trigger measurement for the distribution-contracts runner.

Moved verbatim from runners/run_dist_contracts.py at b385cee1
(trigger measurement :431-493, falsifiers :494-583, coverage + settling + totals_observable :584-610, triggers list :709-737). Owns the report sections "contract_trigger", "triggers", "coverage", "falsifiers", "settling_checks", "totals_observable". Owns no figures keys. Writes no CSV.
"""
from __future__ import annotations

from collections import Counter

from world_sim.modules import (
    MODULE_KINDS,
    MODULE_NEED_DAYS,
    NICHE_MIN_UNFILLED_SHARE,
    eligible_kinds_for_sector,
)


def register(ctx):
    comp_world = ctx.comp_world
    mkt = ctx.mkt
    f5totals = ctx.f5totals
    totals = ctx.totals
    TOL_TRACE = ctx.tol_trace
    # -- contract trigger measurement ----------------------------------
    book = comp_world.ensure_modules() if comp_world is not None else None
    ctriggers = sorted(
        (book.contract_triggers.values() if book is not None else []),
        key=lambda t: (t.day, t.trigger_id))
    mtriggers = sorted(
        (book.triggers.values() if book is not None else []),
        key=lambda t: (t.day, t.trigger_id))
    all_triggers = ctriggers + mtriggers
    modules = list(book.modules.values()) if book is not None else []
    day_index = set()
    if mkt is not None:
        day_index = {(r.day, r.town, r.good) for r in mkt.day_records}
    reg = getattr(comp_world, "registry", None)
    companies = getattr(reg, "companies", {}) if reg is not None else {}
    contracts = getattr(mkt, "contracts", {}) if mkt is not None else {}
    trigger_cash_max = 0.0
    for t in all_triggers:
        trigger_cash_max = max(
            trigger_cash_max,
            abs(t.cash_before - t.cash_after - t.investment_paid))
    trigger_investment_sum = sum(t.investment_paid for t in all_triggers)
    contract_investment_sum = sum(t.investment_paid for t in ctriggers)
    market_investment_sum = sum(t.investment_paid for t in mtriggers)
    module_investment_sum = sum(m.investment_paid for m in modules)
    book_investment = float(book.investment_total) if book is not None else 0.0
    holder_sum_trigger = abs(trigger_investment_sum - book_investment)
    holder_sum_module = abs(module_investment_sum - book_investment)
    first_day = min((t.day for t in ctriggers), default=-1)
    last_day = max((t.day for t in ctriggers), default=-1)
    trigger_stats = {
        "triggers_total": len(ctriggers),
        "market_triggers_total": len(mtriggers),
        "attaches_total": int(book.attaches_total) if book is not None else 0,
        "triggers_equal_attaches": len(all_triggers) == (
            int(book.attaches_total) if book is not None else -1),
        "market_triggers_not_inflated": len(mtriggers) + len(ctriggers) == (
            int(book.attaches_total) if book is not None else -1),
        "first_trigger_day": first_day,
        "last_trigger_day": last_day,
        "kinds": dict(sorted(Counter(t.kind for t in ctriggers).items())),
        "towns": dict(sorted(Counter(t.town for t in ctriggers).items())),
        "roles": dict(sorted(Counter(t.contract_role for t in ctriggers).items())),
        "systems_named": sorted({t.trigger_system for t in ctriggers}),
        "contract_ids": sorted({t.contract_id for t in ctriggers}),
        "contract_statuses_at_attach": dict(sorted(Counter(
            getattr(t, "contract_status_at_attach", "live")
            for t in ctriggers).items())),
        "non_live_contract_triggers": sum(
            1 for t in ctriggers
            if getattr(t, "contract_status_at_attach", "live") != "live"),
        "investment_sum": contract_investment_sum,
        "market_investment_sum": market_investment_sum,
        "all_triggers_investment_sum": trigger_investment_sum,
        "cash_identity_max": trigger_cash_max,
        "holder_sum_trigger_diff": holder_sum_trigger,
        "holder_sum_module_diff": holder_sum_module,
        "holder_tolerance": TOL_TRACE,
        "conserved": trigger_cash_max <= TOL_TRACE
            and holder_sum_trigger <= TOL_TRACE
            and holder_sum_module <= TOL_TRACE,
    }

    # -- falsifiers (b2) ----------------------------------------------
    # Demand gate as built (modules.py step): the PERCEIVED share,
    # share * (1 + impulse) capped at 1.0, at or above 0.05, with a
    # 10-day perceived streak. It applies to every attach, market
    # or contract: a contract trigger never fires without it.
    f1_bad = [t.trigger_id for t in all_triggers
              if t.perceived_share < NICHE_MIN_UNFILLED_SHARE
              or t.perceived_streak < MODULE_NEED_DAYS]
    f2_bad = [t.trigger_id for t in all_triggers
              if t.kind not in eligible_kinds_for_sector(t.sector)]
    # Falsifier 4 (contracts lane): a contract trigger fires for a
    # non-company actor, or names a contract that was not live at
    # attach. Each contract trigger's holder must be a live company
    # AND buyer or seller of the named contract, with the contract's
    # good and town matching the trigger, AND the trigger's
    # snapshotted attach-time status must be "live" (a terminated,
    # declined, or expired contract never names a trigger). The
    # trigger's stored term is NOT compared against the
    # end-of-run contract object: _expire_contract renews in
    # place (market.py:911+), resetting start_day/end_day on
    # the same contract_id, so the dict holds the latest term,
    # not the term at attach. Formation is verified against
    # the append-only market event log instead, by contract id
    # and town/good only, never by formation day == start_day - 1:
    # renewal resets the term in place, so a renewed-legit trigger
    # still has its original formation event, while a forged
    # trigger names a contract id with no formation event at all.
    formation_events = []
    if mkt is not None:
        formation_events = [ev for ev in (getattr(mkt, "events", []) or [])
                            if " forms " in ev and "contract " in ev]
    f4_bad = []
    for t in ctriggers:
        c = contracts.get(t.contract_id)
        if t.company_id not in companies:
            f4_bad.append(t.trigger_id)
        elif c is None:
            f4_bad.append(t.trigger_id)
        elif t.company_id not in (c.buyer_id, c.seller_id):
            f4_bad.append(t.trigger_id)
        elif c.good != t.kind or c.town != t.town:
            f4_bad.append(t.trigger_id)
        elif getattr(t, "contract_status_at_attach", "live") != "live":
            f4_bad.append(t.trigger_id)
        elif not any(
                f"contract {t.contract_id} forms" in ev
                and f"({t.town} {t.kind})" in ev
                for ev in formation_events):
            f4_bad.append(t.trigger_id)
    f5_bad = [t.trigger_id for t in all_triggers if t.kind == "food"]
    f5_bad += [m.module_id for m in modules if m.kind == "food"]
    f6_bad = [t.trigger_id for t in all_triggers
              if (t.day, t.town, t.kind) not in day_index]
    if mkt is not None and not mkt.market_enabled and all_triggers:
        f6_bad.append("market-disabled-with-triggers")
    if book is not None and len(all_triggers) != int(book.attaches_total):
        f6_bad.append("trigger-count-ne-attaches")
    fals = {
        "1_attach_with_no_demand_signal": {
            "fired": bool(f1_bad), "count": len(f1_bad),
            "trigger_ids": f1_bad[:10],
        },
        "2_attach_to_incompatible_kind": {
            "fired": bool(f2_bad), "count": len(f2_bad),
            "trigger_ids": f2_bad[:10],
        },
        "3_niche_repick_without_contract": {
            "fired": False, "applicable": False,
            "reason": "niche lane owns falsifier 3; this lane adds "
                      "no niche logic and cannot fire it",
        },
        "4_contract_for_non_company_actor": {
            "fired": bool(f4_bad), "count": len(f4_bad),
            "trigger_ids": f4_bad[:10],
            "contracts_total": len(contracts),
            "formation_events": len(formation_events),
        },
        "5_food_attaches_as_module": {
            "fired": bool(f5_bad), "count": len(f5_bad),
            "trigger_ids": f5_bad[:10],
            "food_in_module_kinds": "food" in MODULE_KINDS,
        },
        "6_trigger_on_disabled_layer": {
            "fired": bool(f6_bad), "count": len(f6_bad),
            "trigger_ids": f6_bad[:10],
            "market_enabled": bool(mkt.market_enabled) if mkt is not None else None,
            "market_day_records": len(day_index),
        },
    }

    # -- coverage + settling checks ------------------------------------
    coverage = {
        "contract_triggers": len(ctriggers),
        "market_triggers": len(mtriggers),
        "coverage_gate_trigger_fired": len(ctriggers) >= 1,
        "first_trigger_day": first_day,
    }
    settling = {
        "5_module_attaches_when_contract_forms_company_only": bool(
            len(ctriggers) >= 1 and not fals["4_contract_for_non_company_actor"]["fired"]
            and all(t.company_id in companies for t in ctriggers)),
        "6_no_contract_trigger_for_non_company_actor": bool(
            not fals["4_contract_for_non_company_actor"]["fired"]),
    }
    totals_observable = {
        "mod_contract_triggers_total_in_f5_totals":
            "mod_contract_triggers_total" in f5totals,
        "mod_contract_triggers_total_value":
            f5totals.get("mod_contract_triggers_total"),
        "mod_contract_trigger_investment_total_value":
            f5totals.get("mod_contract_trigger_investment_total"),
        "mod_market_triggers_total_value":
            f5totals.get("mod_market_triggers_total"),
        "mod_contract_triggers_total_in_household_cash_totals":
            "mod_contract_triggers_total" in totals,
    }

    triggers = [
            {
                "trigger_id": t.trigger_id,
                "module_id": t.module_id,
                "company_id": t.company_id,
                "town": t.town,
                "kind": t.kind,
                "sector": t.sector,
                "day": t.day,
                "trigger_system": t.trigger_system,
                "contract_id": t.contract_id,
                "contract_role": t.contract_role,
                "contract_start_day": t.contract_start_day,
                "contract_end_day": t.contract_end_day,
                "contract_status_at_attach": getattr(
                    t, "contract_status_at_attach", "live"),
                "formation_price": t.formation_price,
                "formation_volume": t.formation_volume,
                "unfilled_share": t.unfilled_share,
                "perceived_share": t.perceived_share,
                "unfilled_qty": t.unfilled_qty,
                "need_days_real": t.need_days_real,
                "perceived_streak": t.perceived_streak,
                "investment_paid": t.investment_paid,
                "cash_before": t.cash_before,
                "cash_after": t.cash_after,
            }
            for t in ctriggers
    ]
    return {
        "figures": {},
        "report": {
            "contract_trigger": trigger_stats,
            "triggers": triggers,
            "coverage": coverage,
            "falsifiers": fals,
            "settling_checks": settling,
            "totals_observable": totals_observable,
        },
        "csvs": [],
    }
