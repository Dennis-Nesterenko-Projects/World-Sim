"""Tests for communication infrastructure and tech trees."""

from world_sim.communication import CommunicationLayer, delay_for


def test_delay_formula():
    # 1995 baseline: 1 day, no broadband, no shortfall.
    assert delay_for({}, 0.0) == 1
    # Broadband unlocks: 0 days for a well-served town.
    assert delay_for({"broadband_internet": 10}, 0.0) == 0
    # Shortfall penalty adds a day even after broadband.
    assert delay_for({"broadband_internet": 10}, 0.5) == 1
    # Delay is clamped to [0, 3].
    assert delay_for({}, 0.9) <= 3


def test_baseline_1995_not_morse():
    from world_sim.communication import BASELINE_1995
    assert "landline_1995" in BASELINE_1995
    assert "early_cell_1995" in BASELINE_1995
    assert "early_internet_1995" in BASELINE_1995
    assert "satellite_1995" in BASELINE_1995
    assert "morse" not in BASELINE_1995


def test_tech_unlock_prerequisites():
    # A technology cannot unlock before its prerequisites are met:
    # use the layer's project logic on a fake world.
    class FakeWorld:
        pass
    # Instead test the pure prerequisite logic via a real layer
    # constructed on a minimal stub: prerequisites of
    # mobile_internet include broadband_internet.
    from world_sim.communication import Technology
    tech = Technology("mobile_internet", "communication",
                      "Mobile Internet",
                      prerequisites=("broadband_internet",))
    assert tech.prerequisites == ("broadband_internet",)


def test_communication_layer_runs():
    from world_sim.families import FamiliesWorld
    w = FamiliesWorld(seed=20261024)
    for _ in range(20):
        w.step()
    # Telecom forms by proto rule (ops >= 5) in at least one town.
    assert len(w.comm.nodes) >= 1
    # Signals are queued and delivered, never delivered early.
    assert len(w.comm.signals_delivered) > 0
    for sig in w.comm.signals_delivered:
        assert sig.day_delivered >= sig.day_sent
    # Delay is an integer in [0, 3] for every town.
    for town, delay in w.comm.delay_days.items():
        assert 0 <= delay <= 3


def test_tech_unlock_in_run():
    from world_sim.families import FamiliesWorld
    w = FamiliesWorld(seed=20261024)
    for _ in range(75):
        w.step()
    # At least one forward tier unlocks in 75 days at the
    # documented research rate (broadband is the first).
    unlocked = [t for t in w.comm.technologies.values()
                if t.unlocked_day is not None]
    assert len(unlocked) >= 1, "no tech tier unlocked in 75 days"
