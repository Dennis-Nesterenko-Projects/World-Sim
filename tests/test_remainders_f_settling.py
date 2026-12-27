"""Lane F eco reader (register 6319): harvest traced uncredited,
rain natural-inflow identity, clamp/floor discard identity, plume
filed canonical-absent, premium form stands. Trace-only."""
from world_sim.environment import EnvironmentWorld


def _world(off=False, days=30):
    w = EnvironmentWorld(seed=20261024)
    w._lane_f_off = off
    w.run(days)
    return w


def test_eco_identity_and_existence():
    w = _world()
    tr = w.lane_f_trace()
    assert tr["proved"]
    assert tr["town_days"] > 0
    assert tr["eco_rows"] == tr["town_days"] * 4
    assert tr["harvest_total"] > 0
    assert tr["rain_bonus_total"] > 0
    assert tr["by_key"]["farmland"]["harvest_total"] > 0
    assert tr["by_key"]["water_body"]["harvest_total"] == 0.0
    assert tr["by_key"]["wildlife"]["rain_bonus_total"] == 0.0


def test_harvest_uncredited_rain_natural():
    w = _world()
    eco = [r for r in w.lane_f_rows if r["link"] == "eco"]
    assert all(r["harvest_recipient"] == "absent_uncredited" for r in eco)
    for r in eco:
        assert r["rain_source"] == (
            "natural_inflow" if r["rain_bonus"] > 0 else "none")
    farmland = [r for r in eco if r["key"] == "farmland" and not r["collapsed"]]
    assert all(r["harvest"] == 1.0 for r in farmland)


def test_clamp_discard_identity_forced():
    w = EnvironmentWorld(seed=20261024)
    w.run(1)
    town = sorted(w.env)[0]
    w.env[town].pollution = 100.0
    w.run(1)
    tr = w.lane_f_trace()
    assert tr["proved"]
    pol = [r for r in w.lane_f_rows if r["link"] == "pollution"]
    assert all(r["governing"] == "town_clamp" for r in pol)
    assert tr["plume_overwrite_days"] == 0
    for r in pol:
        assert abs(r["clamped"] - (r["pre_clamp"] - r["discard_hi"]
                                    + r["discard_lo"])) <= 1e-6


def test_floor_discard_and_collapsed_rows():
    w = EnvironmentWorld(seed=20261024)
    w.run(1)
    town = sorted(w.env)[0]
    w.env[town].eco["forest"] = 0.1
    w.env[town].eco_collapsed["wildlife"] = True
    w.run(3)
    tr = w.lane_f_trace()
    assert tr["proved"]
    assert tr["by_key"]["wildlife"]["collapsed_rows"] >= 3
    eco = [r for r in w.lane_f_rows if r["link"] == "eco"]
    assert all(r["floor_discard"] >= 0 for r in eco)
    assert all(r["end"] >= 0 for r in eco)


def test_off_parent_exact_no_rows():
    on = _world(days=20)
    off = _world(off=True, days=20)
    assert off.lane_f_rows == []
    assert not off.lane_f_trace()["proved"]
    assert on.totals() == off.totals()
    for town in on.env:
        assert on.env[town].eco == off.env[town].eco
        assert on.env[town].pollution == off.env[town].pollution


def test_tampers_red_and_validate_gap():
    w = _world()
    assert w.lane_f_trace()["proved"]
    eco = [r for r in w.lane_f_rows if r["link"] == "eco"
           and r["harvest"] > 0][0]
    eco["harvest_recipient"] = "pool_holder"
    assert not w.lane_f_trace()["proved"]
    eco["harvest_recipient"] = "absent_uncredited"
    eco["harvest"] -= 0.5
    assert not w.lane_f_trace()["proved"]
    eco["harvest"] += 0.5
    rain = [r for r in w.lane_f_rows if r["link"] == "eco"
            and r["rain_bonus"] > 0][0]
    rain["rain_source"] = "none"
    assert not w.lane_f_trace()["proved"]
    rain["rain_source"] = "natural_inflow"
    pol = [r for r in w.lane_f_rows if r["link"] == "pollution"][0]
    pol["discard_lo"] += 1.0
    assert not w.lane_f_trace()["proved"]
    pol["discard_lo"] -= 1.0
    pol["governing"] = "plume"
    assert not w.lane_f_trace()["proved"]
    pol["governing"] = "town_clamp"
    eco["floor_discard"] += 1.0
    assert not w.lane_f_trace()["proved"]
    eco["floor_discard"] -= 1.0
    assert w.lane_f_trace()["proved"]
    eco["end"] += 1.0
    _, _, gaps = w.validate()
    assert any("lane_f" in g for g in gaps)
