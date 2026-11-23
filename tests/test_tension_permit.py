"""Tension + permit lane (panel 2026-11-04 Q2/Q3): dyadic tension
record, daily writer, permit reader, tariff reader."""
from world_sim.neutral_gen import (
    PRIMARY_COUNTRY_ID,
    SECOND_COUNTRY_ID,
    TOWN_TIMBER,
)

import pytest

from world_sim.country_registry import generate_second_entry
from world_sim.border_core import (
    BorderCoreWorld, TENSION_RETENTION, TraderPermit,
)


def _two_country():
    return BorderCoreWorld(
        seed=20261024, countries=[generate_second_entry(20261024)])


def _one_country():
    return BorderCoreWorld(seed=20261024)


def _permit(decision, day, exp_town=TOWN_TIMBER,
            imp_c=SECOND_COUNTRY_ID):
    return TraderPermit(
        trader_id="t1", exporter_town=exp_town, imp_country=imp_c,
        sector="Food", authority_id="a", routing_level="country",
        decision=decision, last_scored_day=day)


# ---------------------------------------------------------------- writer
def test_writer_records_both_pairs_daily():
    w = _two_country()
    w.day = 1
    w._step_tension()
    assert len(w.tension_records) == 2
    pairs = {r.pair for r in w.tension_records}
    assert pairs == {
        (PRIMARY_COUNTRY_ID, SECOND_COUNTRY_ID),
        (SECOND_COUNTRY_ID, PRIMARY_COUNTRY_ID)}
    for r in w.tension_records:
        assert r.day == 1
        assert r.level == 0.0 and r.baseline == 0.0 and r.delta == 0.0
        assert r.window_days == 7


def test_writer_baseline_frozen_at_day_one_level():
    w = _two_country()
    w.day = 1
    w._step_tension()
    w.permits[("t1", SECOND_COUNTRY_ID, "Food")] = _permit("denied", 2)
    w.permits[("t2", SECOND_COUNTRY_ID, "Food")] = _permit("approved", 2)
    w.settlements.append({
        "day": 2, "shipment": "s1",
        "direction": (PRIMARY_COUNTRY_ID, SECOND_COUNTRY_ID),
        "good": "food", "qty": 1.0, "value_dollars": 10.0,
        "value_exporter_currency": 10.0})
    w.day = 2
    w._step_tension()
    rec = [r for r in w.tension_records
           if r.pair == (PRIMARY_COUNTRY_ID, SECOND_COUNTRY_ID)
           and r.day == 2][0]
    assert rec.denied == 1 and rec.approved == 1 and rec.delivered == 1
    assert rec.level == pytest.approx(1 / 3)
    assert rec.baseline == 0.0
    assert rec.delta == pytest.approx(1 / 3)


def test_writer_counts_refusals_and_tariff_ups():
    w = _two_country()
    w.day = 1
    w._step_tension()
    w.permit_refusals.append({
        "day": 2, "trader": "t9", "town": TOWN_TIMBER,
        "reason": "routing_refused",
        "exp_country": PRIMARY_COUNTRY_ID,
        "imp_country": SECOND_COUNTRY_ID})
    w.tariff_moves.append({
        "day": 2, "country": SECOND_COUNTRY_ID, "good": "metal",
        "old": 0.0, "new": 0.05, "direction": "up"})
    w.day = 2
    w._step_tension()
    rec = [r for r in w.tension_records
           if r.pair == (PRIMARY_COUNTRY_ID, SECOND_COUNTRY_ID)
           and r.day == 2][0]
    assert rec.refused == 1 and rec.tariff_ups == 1
    assert rec.level == pytest.approx(1.0)  # friction 2, calm 0
    other = [r for r in w.tension_records
             if r.pair == (SECOND_COUNTRY_ID, PRIMARY_COUNTRY_ID)
             and r.day == 2][0]
    assert other.level == 0.0  # no events for the reverse pair


def test_writer_single_country_is_inert():
    w = _one_country()
    w.day = 1
    w._step_tension()
    assert w.tension_records == []


def test_writer_decays_level_without_events():
    """GP-A re-rule Q3 (register 4858-4868): the tension latch is NOT
    accepted — on an empty 7-day window the level decays
    geometrically toward 0.0 (TENSION_RETENTION per empty-window
    step) instead of carrying forward forever. Baseline stays
    frozen at the day-1 level, so delta goes negative."""
    w = _two_country()
    w.day = 1
    w.permits[("t1", SECOND_COUNTRY_ID, "Food")] = _permit("denied", 1)
    w._step_tension()
    assert w.tension_levels[(PRIMARY_COUNTRY_ID, SECOND_COUNTRY_ID)] == 1.0
    w.day = 9  # day-1 denial is outside the trailing window now
    w._step_tension()
    rec = [r for r in w.tension_records
           if r.pair == (PRIMARY_COUNTRY_ID, SECOND_COUNTRY_ID)
           and r.day == 9][0]
    assert rec.level == pytest.approx(TENSION_RETENTION)
    assert rec.baseline == 1.0
    assert rec.delta == pytest.approx(TENSION_RETENTION - 1.0)


def test_step_writes_tension_records_daily():
    w = _two_country()
    for _ in range(3):
        w.step()
    assert len(w.tension_records) == 6
    assert [r.day for r in w.tension_records] == [1, 1, 2, 2, 3, 3]
    for pair in w._ordered_pairs():
        baselines = {r.baseline for r in w.tension_records
                     if r.pair == pair}
        assert len(baselines) == 1  # frozen at the day-1 level


# ---------------------------------------------------------------- readers
def test_permit_reader_term_is_live_level():
    w = _two_country()
    w.tension_levels[(PRIMARY_COUNTRY_ID, SECOND_COUNTRY_ID)] = 0.4
    w.day = 5
    term, day = w._tension_breakdown_term(
        PRIMARY_COUNTRY_ID, SECOND_COUNTRY_ID)
    assert term == 0.4 and day == 5
    term0, _ = w._tension_breakdown_term(
        SECOND_COUNTRY_ID, PRIMARY_COUNTRY_ID)
    assert term0 == 0.0  # no record for the reverse pair


def test_tariff_reader_takes_max_pair_level():
    w = _two_country()
    w.tension_levels[(PRIMARY_COUNTRY_ID, SECOND_COUNTRY_ID)] = 0.25
    assert w._tension_for_importer(SECOND_COUNTRY_ID) == 0.25
    assert w._tension_for_importer(PRIMARY_COUNTRY_ID) == 0.0
