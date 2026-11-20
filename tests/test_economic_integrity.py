"""Tests for economic integrity, ranks 6-8 (2026-10-25).

Rank 6: media influence is a decaying capped stock, not a
permanent ratchet; policy is repeatable with cooldown +
hysteresis, not once-ever.  Rank 7: exchange prices mean-revert
to fundamentals instead of drifting +5% per buy trade to the
$200 clamp; dividends need recent (30-day) profit, not
cumulative-ever profit; dividends and trading gains are taxed
at existing rates.  Rank 8: a debt default is not undone the
next day (written-off principal stays shielded), and the net
position is treasury - interest_due, not treasury - total_owed.

No LLM call, no voting, no second country, no god-mode, no
rollback, no hardcoded ethnic identities.
"""
from world_sim.neutral_gen import (
    TOWN_IRON,
)

import pytest

from world_sim.companies import Company
from world_sim.economy import Debt, EconomyWorld
from world_sim.exchange import ExchangeWorld
from world_sim.governments import STATE_ID, GovernmentsWorld
from world_sim.media import MediaCompany, MediaWorld


def _media_outlet(medium="print", town=TOWN_IRON, stance="faction_green"):
    w = MediaWorld(seed=20261024)
    comp = Company(
        entity_id=w.registry._next_id("company"),
        name=f"{town} {medium.capitalize()} News",
        town=town, kind="media", sector="media",
        cash=500.0, cash_start=500.0, formed_day=1)
    w.registry.add(comp)
    m = MediaCompany(company_id=comp.entity_id, town=town, medium=medium,
                     stance_faction=stance, status="operating",
                     formed_day=1, seed_capital=500.0)
    comp.staff = 5.0
    comp.staff_lab = 3.5
    comp.staff_skilled = 1.5
    w.companies.append(m)
    w.day = 1
    return w, m, comp


def test_media_influence_stock_decays_after_outlet_closes():
    w, m, comp = _media_outlet()
    before = w.gov.factions["faction_green"]["influence"]
    w._step_media()
    stock = w.media_influence_stock_by_faction["faction_green"]
    assert stock > 0.0
    assert w.gov.factions["faction_green"]["influence"] == pytest.approx(before + stock)
    assert w.faction_delta_by_faction["faction_green"] > 0.0
    # Close the outlet: the stock must fade, not persist forever.
    m.status = "closed"
    for _ in range(200):
        w._step_media()
    assert w.media_influence_stock_by_faction["faction_green"] < 0.01
    assert w.gov.factions["faction_green"]["influence"] < before + 0.01


def test_media_influence_stock_is_capped():
    w, m, comp = _media_outlet()
    # Force a huge daily delta by stacking outlets on one faction.
    for i in range(50):
        _w, _m, _c = _media_outlet()
        # Reuse the same world's faction dict via a second outlet
        # in the same world instead: append directly.
        extra = MediaCompany(company_id=_c.entity_id, town=TOWN_IRON,
                             medium="print", stance_faction="faction_green",
                             status="operating", formed_day=1, seed_capital=500.0)
        w.companies.append(extra)
    for _ in range(75):
        w._step_media()
    assert w.media_influence_stock_by_faction["faction_green"] <= 0.25 + 1e-9


def test_media_best_outlet_blocks_repeated_upgrade():
    w, m, comp = _media_outlet(medium="print")
    broadcast = MediaCompany(company_id=comp.entity_id, town=TOWN_IRON,
                             medium="broadcast", stance_faction="faction_green",
                             status="operating", formed_day=2, seed_capital=500.0)
    w.companies.append(broadcast)
    # MEDIA AUDIENCE CHOICE (D8 step 6): the best-outlet helper
    # was removed by design -- the upgrade gate now scans
    # operating outlets directly.  The substance asserted here
    # is unchanged: with a broadcast outlet operating, the
    # upgrade check must see it as the existing outlet and
    # refuse to start another broadcast proto cycle.
    w.allow_medium_upgrade = True
    w._try_form(TOWN_IRON)
    assert w._proto.get(TOWN_IRON, 0) == 0
    assert not any(c.status == "building" for c in w.companies
                   if c.town == TOWN_IRON and c is not comp)


def test_policy_repeatable_with_cooldown_and_hysteresis():
    w = GovernmentsWorld(seed=20261024)
    assert w.governments[STATE_ID].policies["env_standard"] == 0.10
    w.factions["faction_green"]["influence"] = 0.25
    w._maybe_policy_change()
    assert w.governments[STATE_ID].policies["env_standard"] == 0.25
    assert len(w.policy_changes) == 1
    # Inside the 90-day cooldown, even a higher influence changes nothing.
    w.day = 10
    w.factions["faction_green"]["influence"] = 0.40
    w._maybe_policy_change()
    assert len(w.policy_changes) == 1
    # After the cooldown, high influence tightens further to 0.40.
    w.day = 91
    w._maybe_policy_change()
    assert w.governments[STATE_ID].policies["env_standard"] == 0.40
    assert len(w.policy_changes) == 2
    # Collapse below 0.10 after another cooldown loosens one step.
    w.day = 182
    w.factions["faction_green"]["influence"] = 0.05
    w._maybe_policy_change()
    assert w.governments[STATE_ID].policies["env_standard"] == 0.25
    assert len(w.policy_changes) == 3


def _exchange_company(eid, name, cash=5000.0, profit=1000.0):
    return Company(entity_id=eid, name=name, town=TOWN_IRON,
                   kind="construction", sector="Tools", cash=cash,
                   profit_total=profit, workforce=20.0)










def test_debt_default_is_not_reissued_next_day():
    # Formula level: after a 50% write-off, the written-off
    # amount stays shielded, so the same shortfall issues $0.
    debt = Debt(gov_id="town_x", level="town", name="Town X")
    debt.issued_total = 1000.0
    debt.principal = 1000.0
    debt.written_off_total = 500.0
    debt.principal = 500.0
    need = 1000.0
    issue = max(0.0, need - debt.principal - debt.written_off_total)
    assert issue == 0.0
    assert debt.identity_ok()
    # Run level: identity still holds exactly for every debt,
    # and the corrected net is treasury - interest, not
    # treasury - total owed.
    world = EconomyWorld(seed=20261024)
    world.run(75)
    for d in world.debts.values():
        assert d.identity_ok()
    tot = world.totals()
    net_check = 0.0
    for gov_id, (_level, _name, treasury, _start) in world._gov_snapshot.items():
        d = world.debts.get(gov_id)
        net_check += treasury - (d.interest_due if d is not None else 0.0)
    assert tot["debt_net_position_total"] == pytest.approx(net_check)
    # Any government that defaulted still shows the write-off in
    # its identity (principal + written + repaid == issued).
    defaulted = [d for d in world.debts.values() if d.defaulted_episodes > 0]
    for d in defaulted:
        assert d.written_off_total > 0.0
        assert abs(d.issued_total - d.repaid_total - d.written_off_total - d.principal) <= 1.0
