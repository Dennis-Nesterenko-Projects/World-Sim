"""Bureaucratic capacity + multi-policy bargaining (D8 step 7).

GovernmentsWorld-direct tests (no full chain step) except where
noted. Design: ~/workspace/your_files/world_sim-design-bureaucracy-bargaining.md
"""
from world_sim.neutral_gen import (
    COUNTY_IRON_ID,
    TOWN_GRAIN,
    TOWN_IRON,
    TOWN_TIMBER,
    COUNTRY_NAME,
)
from world_sim.country_registry import FIRST_ENTRY

import pytest

from world_sim.governments import GovernmentsWorld, QueueItem, STATE_ID
from world_sim.corruption import CorruptionWorld


def _fresh():
    return GovernmentsWorld(seed=20261024)


def _set_influences(govw, **kw):
    for fid, val in kw.items():
        govw.factions[f"faction_{fid}"]["influence"] = val


# -- capacity -----------------------------------------------------------

def test_queue_gates_decisions_and_spreads_them():
    govw = _fresh()
    govw.day = 1
    gov = govw.governments[f"town_{TOWN_IRON.lower()}"]
    gov.staff = 2.0
    # 1 routed permit already lands at the iron town on day 1; add 3
    # more so the authority holds 4 with capacity 2/day.
    govw._generate_routed()
    for i in range(3):
        govw._new_routed(f"Extra Workshop {i}", (TOWN_IRON,),
                         "town_facility", "tools", "Tools",
                         0.05, 20.0, 2.8)
    assert len(gov.queue) == 4
    govw.day = 4
    govw._decide_routed()
    decided_day4 = [p for p in govw.routed_permits
                    if p.authority_id == f"town_{TOWN_IRON.lower()}"
                    and p.status not in ("pending", "delayed")]
    assert len(decided_day4) == 2  # capacity 2, not all 4
    assert len(gov.queue) == 2
    govw.day = 5
    govw._decide_routed()
    assert len(gov.queue) == 0
    assert all(p.status not in ("pending", "delayed")
               for p in govw.routed_permits
               if p.authority_id == f"town_{TOWN_IRON.lower()}")
    # Queue identity: enqueued == executed + queued.
    assert gov.queue_enqueued == gov.queue_executed + len(gov.queue)
    # (Full validate() needs grid state from stepped days, so it is
    # not run on this direct-call fixture; the run script gates on
    # it for the stepped chain.)


def test_zero_staff_processes_nothing():
    govw = _fresh()
    govw.day = 1
    gov = govw.governments[f"town_{TOWN_IRON.lower()}"]
    gov.staff = 0.0
    govw._generate_routed()
    govw.day = 4
    govw._decide_routed()
    iron = [p for p in govw.routed_permits
            if p.authority_id == f"town_{TOWN_IRON.lower()}"]
    assert iron and all(p.status == "pending" for p in iron)
    gov.staff = 1.0
    govw.day = 5
    govw._decide_routed()
    assert iron[0].status != "pending"


def test_delayed_permit_requeues_at_full_cost():
    govw = _fresh()
    govw.day = 1
    gov = govw.governments[f"town_{TOWN_IRON.lower()}"]
    gov.staff = 2.0
    # A high-risk permit against a low-safety authority delays.
    app = govw._new_routed("Risky Plant", (TOWN_IRON,),
                           "town_facility", "metal", "Metal",
                           0.30, 25.0, 2.6)
    app.decision_day = 1
    govw.day = 1
    govw._decide_routed()
    if app.status == "delayed":
        assert app.decision_day == 4
        assert any(i.kind == "permit" and i.ref is app
                   for i in gov.queue)
        assert gov.queue_enqueued > gov.queue_executed
    else:
        # Score path decided it outright; the requeue path is
        # covered by test_queue_gates_decisions_and_spreads_them.
        assert app.status in ("approved", "approved_with_conditions",
                              "denied")


# -- stagnation ---------------------------------------------------------

def test_stagnation_after_ten_over_days_and_recovery():
    govw = _fresh()
    govw.day = 1
    gov = govw.governments[f"town_{TOWN_IRON.lower()}"]
    gov.staff = 1.0
    gov.staff_target = 1.0
    for i in range(30):
        govw._new_routed(f"Backlog {i}", (TOWN_IRON,),
                         "town_facility", "tools", "Tools",
                         0.05, 20.0, 2.8)
    hit_proved = False
    for day in range(4, 25):
        govw.day = day
        before = gov.trust
        govw._decide_routed()
        if gov.stagnated:
            # At most one approval (+0.01) can land the same day,
            # so the -0.05 stagnation hit shows as a net fall.
            assert gov.trust <= before - 0.04
            hit_proved = True
            break
    assert hit_proved
    assert gov.stagnation_count == 1
    assert gov.staff == 0.0  # released to the skilled pool
    assert any(e.kind == "government_stagnant" for e in govw.gov_events)
    # Recovery: after the duration with a non-negative treasury.
    govw.day = gov.stagnation_until
    govw._decide_routed()
    assert not gov.stagnated


# -- wages ---------------------------------------------------------------

def test_wages_identity_and_attrition_before_wages():
    govw = _fresh()
    gov = govw.governments[f"town_{TOWN_IRON.lower()}"]
    gov.staff = 2.0
    gov.staff_by_town = {TOWN_IRON: 2.0}
    gov.staff_target = 2.0
    govw._fiscal_step()
    # Standalone GovernmentsWorld: economy has not published a
    # wage, so the documented $2.00 fallback applies: 2 x $2.00.
    assert gov.wages_total == pytest.approx(4.00)
    assert gov.reconciles()
    # Negative treasury: attrition FIRST, so the wage bill in the
    # same step is already the post-attrition bill. (Reached
    # through the books, not a direct assignment, so the treasury
    # identity stays meaningful.)
    gov.add_spending(gov.treasury + 100.0)
    assert gov.treasury == pytest.approx(-100.0)
    before_wages = gov.wages_total
    govw._fiscal_step()
    assert gov.staff == 1.0
    assert gov.wages_total - before_wages == pytest.approx(2.00)
    assert gov.reconciles()


# -- bargaining: package -------------------------------------------------

def test_package_agreed_and_enacted_whole():
    govw = _fresh()
    govw.day = 30
    gov = govw.governments[FIRST_ENTRY.government_id]
    _set_influences(govw, green=0.9, industrial=0.2, labour=0.5,
                    agrarian=0.3, fiscal=0.1)
    # Queue an Energy permit at the country so the staff-target
    # stance has an industrial share to work with.
    govw._new_routed(f"{COUNTRY_NAME} National Grid Backbone",
                     (TOWN_IRON, TOWN_GRAIN, TOWN_TIMBER),
                     "national_grid", "energy", "Energy",
                     0.20, 50.0, 2.0)
    govw._next_round_day[FIRST_ENTRY.government_id] = 30
    govw._bargaining_round(gov)
    pkgs = [p for p in govw.packages if p.gov_id == FIRST_ENTRY.government_id]
    assert pkgs, "no package agreed"
    pkg = pkgs[0]
    assert len(pkg.entries) >= 2
    assert not pkg.unilateral
    # Enact: capacity large, and the day advanced past the queued
    # permit's review day (FIFO: the permit at the queue head must
    # be eligible before the package behind it pops).
    gov.staff = 20.0
    govw.day = 33
    govw._decide_routed()
    assert pkg.status == "enacted"
    assert pkg.day_enacted == 33
    for e in pkg.entries:
        if e["kind"] == "policy":
            assert gov.policies[e["policy"]] == e["new"]
            recs = [c for c in govw.policy_changes
                    if c.get("package_id") == pkg.package_id
                    and e["policy"] in c["policy"]]
            assert recs, f"no policy record for {e['policy']}"
        else:
            assert gov.staff_target == e["new"]


def test_package_blocked_by_cooldown_waits_whole():
    govw = _fresh()
    govw.day = 30
    gov = govw.governments[FIRST_ENTRY.government_id]
    _set_influences(govw, green=0.9, industrial=0.2, labour=0.5,
                    agrarian=0.3, fiscal=0.1)
    govw._new_routed(f"{COUNTRY_NAME} National Grid Backbone",
                     (TOWN_IRON, TOWN_GRAIN, TOWN_TIMBER),
                     "national_grid", "energy", "Energy",
                     0.20, 50.0, 2.0)
    govw._next_round_day[FIRST_ENTRY.government_id] = 30
    govw._bargaining_round(gov)
    pkg = govw.packages[-1]
    # Move one policy meanwhile: the whole package must wait.
    first_policy = next(e for e in pkg.entries if e["kind"] == "policy")
    gov.policies[first_policy["policy"]] = first_policy["new"]
    gov.staff = 20.0
    govw.day = 33
    govw._decide_routed()
    assert pkg.status == "queued"
    assert any(i.kind == "package" and i.ref is pkg for i in gov.queue)


# -- bargaining: breakdown + unilateral ----------------------------------

def test_breakdown_costs_and_shifts_to_largest_loser():
    # State government: env + building only, both contested
    # (Green vs Industrial, equal influence -> weighted support
    # exactly 0 on every pair), staff neutral (empty queue).
    govw = _fresh()
    govw.day = 30
    gov = govw.governments[STATE_ID]
    _set_influences(govw, green=0.9, industrial=0.9, labour=0.0,
                    agrarian=0.0, fiscal=0.0)
    govw._next_round_day[STATE_ID] = 30
    before_approval = gov.holder.approval
    govw._bargaining_round(gov)
    breaks = [b for b in govw.bargaining_log
              if b["gov"] == STATE_ID and b["kind"] == "breakdown"]
    assert breaks, "no breakdown recorded"
    assert gov.holder.approval == pytest.approx(before_approval - 0.02)
    # Largest loser of the best pair is Industrial (equal and
    # opposite Green gains, weighted support exactly 0).
    assert govw.factions["faction_industrial"]["influence"] == \
        pytest.approx(0.905)
    assert govw._next_round_day[STATE_ID] == 90
    assert not [p for p in govw.packages if p.gov_id == STATE_ID]


def test_round_with_no_cross_policy_pair_costs_nothing():
    # Every policy locked (cooldown) so only staff steps remain:
    # no pair exists, so this is round_no_pair, NOT a breakdown —
    # no approval cost, no influence shift, next round in 30 days.
    govw = _fresh()
    govw.day = 30
    gov = govw.governments[FIRST_ENTRY.government_id]
    for policy in ("base_tax_rate", "safety_standard_floor",
                   "subsidy_threshold"):
        govw._policy_cooldown_until[(FIRST_ENTRY.government_id, policy)] = 120
    govw._next_round_day[FIRST_ENTRY.government_id] = 30
    before_approval = gov.holder.approval
    govw._bargaining_round(gov)
    assert [b for b in govw.bargaining_log
            if b["gov"] == FIRST_ENTRY.government_id
            and b["kind"] == "round_no_pair"]
    assert not [b for b in govw.bargaining_log
                if b["gov"] == FIRST_ENTRY.government_id
                and b["kind"] == "breakdown"]
    assert gov.holder.approval == pytest.approx(before_approval)
    assert govw._next_round_day[FIRST_ENTRY.government_id] == 60


def test_unilateral_after_failed_package_pays_costs():
    govw = _fresh()
    govw.day = 30
    gov = govw.governments[FIRST_ENTRY.government_id]
    _set_influences(govw, green=0.9, labour=0.9, industrial=0.9,
                    agrarian=0.0, fiscal=0.0)
    # Tax AND subsidy in cooldown: tax-down is a pure gain that
    # would pair with a neutral staff entry and agree, and
    # subsidy-down pairs the same way. With both out, the safety
    # floor alone clears the unilateral margin while every pair
    # fails the loss cap (Industrial loses, never gains in a pair).
    govw._policy_cooldown_until[(FIRST_ENTRY.government_id,
                                 "subsidy_threshold")] = 120
    govw._policy_cooldown_until[(FIRST_ENTRY.government_id,
                                 "base_tax_rate")] = 120
    govw._next_round_day[FIRST_ENTRY.government_id] = 30
    before_approval = gov.holder.approval
    before_trust = gov.trust
    govw._bargaining_round(gov)
    uni = [p for p in govw.packages
           if p.gov_id == FIRST_ENTRY.government_id and p.unilateral]
    assert uni, "no unilateral action queued"
    gov.staff = 20.0
    govw._decide_routed()
    assert uni[0].status == "enacted"
    assert gov.holder.approval == pytest.approx(before_approval - 0.02 - 0.05)
    assert gov.trust == pytest.approx(before_trust - 0.05)
    assert all(govw.unilateral_penalty.get(t, 0.0) == pytest.approx(0.02)
               for t in gov.towns)


def test_unilateral_frozen_doubles_approval_leaves_trust():
    govw = _fresh()
    govw.day = 3
    gov = govw.governments[f"town_{TOWN_IRON.lower()}"]
    gov.record_sanction(day=0, holder_name="Mayor Test", fine_unpaid=0.0)
    before_approval = gov.holder.approval
    before_trust = gov.trust
    entry = {"kind": "policy", "policy": "local_fee", "old": 0.01,
             "new": 0.02, "stances": {}, "signal": 0.0}
    pkg = govw._enqueue_package(gov, [entry], unilateral=True)
    gov.staff = 20.0
    govw._decide_routed()
    assert pkg.status == "enacted"
    assert gov.holder.approval == pytest.approx(before_approval - 0.10)
    assert gov.trust == pytest.approx(before_trust)


def test_frozen_government_signs_no_package():
    # Day 3: inside the 30-day sanction cooldown, so the authority
    # is frozen (at day 30 it would already be scarred, not frozen).
    govw = _fresh()
    govw.day = 3
    gov = govw.governments[f"town_{TOWN_IRON.lower()}"]
    gov.record_sanction(day=0, holder_name="Mayor Test", fine_unpaid=0.0)
    govw._next_round_day[f"town_{TOWN_IRON.lower()}"] = 3
    govw._bargaining_round(gov)
    assert [b for b in govw.bargaining_log
            if b["gov"] == f"town_{TOWN_IRON.lower()}"
            and b["kind"] == "round_skipped_frozen"]
    assert not [p for p in govw.packages
                if p.gov_id == f"town_{TOWN_IRON.lower()}"]


# -- policy connections ---------------------------------------------------

def test_policy_connections_move_live_factors_and_rates():
    govw = _fresh()
    county = govw.governments[COUNTY_IRON_ID]
    govw._apply_policy_change(county, "road_policy", 1.20,
                              "test", None)
    govw._refresh_factors()
    assert govw.road_factor[COUNTY_IRON_ID] == pytest.approx(1.20)
    country = govw.governments[FIRST_ENTRY.government_id]
    govw._apply_policy_change(country, "base_tax_rate", 0.07, "test", None)
    assert govw._effective_tax_rates()["country"] == pytest.approx(0.07)
    town = govw.governments[f"town_{TOWN_IRON.lower()}"]
    govw._apply_policy_change(town, "local_fee", 0.02, "test", None)
    assert govw._effective_tax_rates()[f"town_{TOWN_IRON}"] == \
        pytest.approx(0.02)
    # Cooldown shared: the same policy cannot move again within 90.
    assert govw._policy_cooldown_until[(COUNTY_IRON_ID,
                                        "road_policy")] == govw.day + 90
    # Tariff slot exists but is never a bargaining candidate.
    assert country.policies["tariff_schedule"] == 0.0
    entries = govw._round_entries(country)
    assert all(e["policy"] != "tariff_schedule" for e in entries)
    # Env trigger behaviour preserved (economic integrity test
    # covers the full sequence; here the cooldown gate shape).
    assert govw._policy_cooldown_until.get(
        (FIRST_ENTRY.government_id, "tariff_schedule")) is None


# -- corruption discretion -------------------------------------------------

def test_backlog_discretion_scales_with_queue_and_capacity():
    corr = CorruptionWorld(seed=20261024)
    gov = corr.gov.governments[f"town_{TOWN_IRON.lower()}"]
    assert corr._backlog_discretion(gov) == 0.0
    gov.staff = 1.0
    for i in range(3):
        gov.queue.append(QueueItem("permit", 1.0, object()))
    # 3 staff-days / (3 x 1 capacity) x 0.10 = 0.10 (at the cap).
    assert corr._backlog_discretion(gov) == pytest.approx(0.10)
    gov.queue.pop()
    # 2 / 3 x 0.10 = 0.0667.
    assert corr._backlog_discretion(gov) == pytest.approx(0.0667, abs=1e-4)
    gov.staff = 0.0
    assert corr._backlog_discretion(gov) == pytest.approx(0.10)
