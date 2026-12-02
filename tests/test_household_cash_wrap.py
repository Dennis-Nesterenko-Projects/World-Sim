"""Tests for the household-cash wrap runner (option (d)).

Only the new runner's wiring is proved here: element-0 wrap,
wrapper-type checkpoint record, explicit old-checkpoint
refusal, sink-mismatch refusal, and the no-market debit path.
Chain behaviour itself is covered by tests/test_household_cash.py
and by the runner's proving run; no Earth chain is built here.
"""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from runners import run_household_cash as runner
from runners.run_household_cash import (
    WrapVoid,
    _harness_state_for,
    build_wrapped_world,
    require_wrapped_resume,
)
from world_sim.household_cash import HouseholdCashWorld


class _StubBase:
    """Minimal stand-in for an EconomyWorld: step, day, places, cw."""

    def __init__(self) -> None:
        self.day = 0
        self.cw = None
        self.step_calls = 0

    def step(self) -> None:
        self.day += 1
        self.step_calls += 1

    def places(self):
        return ["place-0"]


def _stub_world():
    return HouseholdCashWorld(base=_StubBase())


def test_harness_state_records_wrapper_type():
    world = _stub_world()
    state = _harness_state_for(world)
    assert state["wrapper"] == "HouseholdCashWorld"
    assert state["runner"] == "run_household_cash.py"
    assert state["seed"] == 20261024
    assert state["format_version"] == 2


def test_resume_guard_rejects_missing_wrapper_record():
    world = _stub_world()
    with pytest.raises(WrapVoid, match="no HouseholdCashWorld wrapper record"):
        require_wrapped_resume(world, {})
    with pytest.raises(WrapVoid, match="no HouseholdCashWorld wrapper record"):
        require_wrapped_resume(world, {"wrapper": "OtherWorld"})


def test_resume_guard_rejects_non_wrapper_world():
    with pytest.raises(WrapVoid, match="not HouseholdCashWorld"):
        require_wrapped_resume(object(), {"wrapper": "HouseholdCashWorld"})


def test_resume_guard_rejects_missing_safety_net():
    world = _stub_world()
    assert world._safety_net is None
    with pytest.raises(WrapVoid, match="no SafetyNetWorld"):
        require_wrapped_resume(world, {"wrapper": "HouseholdCashWorld"})


def test_resume_guard_rejects_sink_mismatch_and_accepts_identity():
    world = _stub_world()

    class _Net:
        pass

    net = _Net()
    net.household_cash_sink = object()
    world._safety_net = net
    with pytest.raises(WrapVoid, match="sink is not the wrapper"):
        require_wrapped_resume(world, {"wrapper": "HouseholdCashWorld"})
    net.household_cash_sink = world.ledger
    require_wrapped_resume(world, {"wrapper": "HouseholdCashWorld"})


def test_no_market_means_no_debit_and_no_anomaly():
    world = _stub_world()
    assert world._market is None
    assert world._companies is None
    world.run(3)
    assert world.day == 3
    snap = world.ledger.snapshot(
        3, {"place-0": 50.0}, {"place-0": 5.0}, {"place-0": "test"})
    assert snap["pools"] == []
    assert snap["total_outflows"] == 0.0
    assert world.ledger.anomalies == []
    assert world.ledger.identities_ok()


def test_build_wraps_element_zero(monkeypatch):
    stub_economy = _StubBase()
    calls = {}

    def fake_build(seed=20261024):
        calls["seed"] = seed
        return (stub_economy, "env", "grid", ["cell"], "demo")

    monkeypatch.setattr(runner.earth_chain, "build_earth_chain", fake_build)
    wrapped, env, grid, cells, demo = build_wrapped_world(seed=20261024)
    assert calls["seed"] == 20261024
    assert isinstance(wrapped, HouseholdCashWorld)
    assert wrapped.base is stub_economy
    assert (env, grid, cells, demo) == ("env", "grid", ["cell"], "demo")


def test_runner_refuses_non_frozen_seed(tmp_path):
    rc = runner.main(
        ["--days", "5", "--seed", "20261025", "--output-dir", str(tmp_path / "v")]
    )
    assert rc == 2


def test_market_section_reports_absence():
    world = _stub_world()
    section = runner._market_section(world)
    assert section["market_present"] is False
    assert section["market_object"] is None
    assert section["market_spending_total"] == 0.0
    assert section["status"].startswith("absent (unchanged by wrap)")
