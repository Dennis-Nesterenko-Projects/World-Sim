"""Lane G tank reader (register 6321): non-grid tank flows traced
absent_uncredited/natural_inflow with floor discard identity;
grid rows cell-stock readings; aquifer static and catch
probes-only filed (existing ocean/planet tests prove those
forms). Trace-only, no holder/pool/sale."""
from world_sim.environment import EnvironmentWorld, planet_stocks_of


def _world(off=False, days=30):
    w = EnvironmentWorld(seed=20261024)
    w._lane_g_off = off
    w.run(days)
    return w


def test_tank_identity_and_existence():
    w = _world()
    tr = w.lane_g_trace()
    assert tr["proved"]
    assert tr["town_days"] > 0
    assert tr["nongrid_days"] == tr["town_days"]
    assert tr["grid_days"] == 0
    for res in ("water", "timber", "soil"):
        assert tr["by_res"][res]["inflow_total"] > 0
        assert tr["by_res"][res]["outflow_total"] > 0
    for r in w.lane_g_rows:
        for res in ("water", "timber", "soil"):
            leg = r[res]
            raw = leg["start"] + leg["inflow"] - leg["outflow_requested"]
            assert abs(leg["end"] - (raw + leg["floor_discard"])) <= 1e-6
            assert leg["nominal_out"] == leg["outflow_requested"]
            assert leg["floor_shortfall"] == leg["floor_discard"]
            assert abs(leg["actual_out"] - (leg["nominal_out"]
                       - leg["floor_shortfall"])) <= 1e-6
            assert abs(leg["end"] - (leg["start"] + leg["inflow"]
                       - leg["actual_out"])) <= 1e-6
    for res in ("water", "timber", "soil"):
        b = tr["by_res"][res]
        assert abs(b["actual_out_total"] - (b["nominal_out_total"]
                   - b["floor_shortfall_total"])) <= 1e-6


def test_recipient_absent_source_natural():
    w = _world()
    assert all(r["recipient"] == "absent_uncredited"
               for r in w.lane_g_rows)
    assert all(r["source"] == "natural_inflow" for r in w.lane_g_rows)
    assert all(0.0 <= r["water_scarcity"] <= 1.0 for r in w.lane_g_rows)
    assert all(0.0 <= r["timber_scarcity"] <= 1.0 for r in w.lane_g_rows)
    # Aquifer/catch/harvest-credit absent canonical unit world:
    # no planet/ocean layer attached, no holder/sale leg minted.
    assert planet_stocks_of(w) is None


def test_floor_discard_forced():
    w = EnvironmentWorld(seed=20261024)
    w.run(1)
    town = sorted(w.env)[0]
    w.env[town].timber = 0.0
    w.env[town].eco["forest"] = 0.0
    w._step_town(town, {"count": 10.0, "workforce": 0.0,
                        "starved": 0.0, "opened_today": 0.0})
    tr = w.lane_g_trace()
    assert tr["proved"]
    assert tr["by_res"]["timber"]["floor_hits"] >= 1
    assert tr["by_res"]["timber"]["floor_discard_total"] > 0
    for r in w.lane_g_rows:
        if r["timber"]["floor_discard"] > 0:
            assert r["timber"]["end"] == 0.0


def test_grid_reading_exact():
    w = EnvironmentWorld(seed=20261024)
    w.run(1)
    town = sorted(w.env)[0]

    class FakePS:
        town_cells = {town: 7}
        aquifer_stock = [0.0] * 8
        forest_stock = [0.0] * 8
        soil_stock = [0.0] * 8
        plume = [0.0] * 8

        def temperature_of(self, cell, day):
            return 10.0

        def rainfall_of(self, cell):
            return 1.0

        def add_plume(self, cell, add):
            self.plume[cell] += add

        def water_scarcity(self, cell, pop):
            return 0.25

        def timber_scarcity(self, cell):
            return 0.5

    ps = FakePS()
    ps.aquifer_stock[7] = 123.0
    ps.forest_stock[7] = 456.0
    ps.soil_stock[7] = 789.0
    w.planet_stocks = ps
    w._step_town(town, {"count": 2.0, "workforce": 0.0,
                        "starved": 0.0, "opened_today": 0.0})
    row = w.lane_g_rows[-1]
    assert row["branch"] == "grid"
    assert row["water"]["end"] == row["water"]["cell_stock"] == 123.0
    assert row["timber"]["end"] == row["timber"]["cell_stock"] == 456.0
    assert row["soil"]["end"] == row["soil"]["cell_stock"] == 789.0
    assert w.lane_g_trace()["proved"]


def test_off_parent_exact_lane_f_independent():
    on = _world(days=20)
    off = _world(off=True, days=20)
    assert off.lane_g_rows == []
    assert not off.lane_g_trace()["proved"]
    assert off.lane_f_rows  # lane_f state independent, on
    assert on.totals() == off.totals()
    for town in on.env:
        assert on.env[town].water == off.env[town].water
        assert on.env[town].timber == off.env[town].timber
        assert on.env[town].soil == off.env[town].soil


def test_tampers_red_and_validate_gap():
    w = _world()
    assert w.lane_g_trace()["proved"]
    row = w.lane_g_rows[0]
    row["recipient"] = "pool_holder"
    assert not w.lane_g_trace()["proved"]
    row["recipient"] = "absent_uncredited"
    row["source"] = "minted"
    assert not w.lane_g_trace()["proved"]
    row["source"] = "natural_inflow"
    row["water"]["floor_discard"] += 1.0
    assert not w.lane_g_trace()["proved"]
    row["water"]["floor_discard"] -= 1.0
    row["timber"]["outflow"] -= 1.0  # free draw hidden
    assert not w.lane_g_trace()["proved"]
    row["timber"]["outflow"] += 1.0
    row["water"]["actual_out"] += 1.0  # shortfall as consumption
    assert not w.lane_g_trace()["proved"]
    row["water"]["actual_out"] -= 1.0
    row["water"]["floor_shortfall"] += 1.0  # shortfall hidden/mislabelled
    assert not w.lane_g_trace()["proved"]
    row["water"]["floor_shortfall"] -= 1.0
    assert w.lane_g_trace()["proved"]
    row["soil"]["end"] += 1.0
    _, _, gaps = w.validate()
    assert any("lane_g" in g for g in gaps)
