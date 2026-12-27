"""Remainders Lane H2 settling (register 6325): disasters
summary_record + daily earth-layer summary series, aggregate
only. Census @c99a01da: summary/rows absent pre-build.
Serial, PYTHONHASHSEED=0."""
import copy

from world_sim.disasters import KNOWN_KINDS, disasters_of
from world_sim.earth_chain import build_earth_chain
from world_sim.environment import EnvironmentWorld


def _no_lists(v):
    if isinstance(v, (list, tuple, set)):
        return False
    if isinstance(v, dict):
        return all(_no_lists(x) for x in v.values())
    return True


def test_disasters_summary_aggregate_only():
    _world, env, _grid, _cells, _demo = build_earth_chain()
    s = env.disasters.summary_record()
    assert set(s["by_kind"]) == set(KNOWN_KINDS)
    assert sum(s["by_kind"].values()) == s["events_total"] == 0
    assert s["cells_hit_total"] == s["towns_hit_total"] == 0
    assert s["displacement_total"] == s["loss_total"] == 0
    assert s["day"] == 0 and len(s["fingerprint"]) == 32
    assert _no_lists(s)
    assert env.disasters.summary_record() == s


def test_earth_chain_daily_series_rows():
    world, env, _grid, _cells, _demo = build_earth_chain()
    assert env.lane_h_rows == []
    for _ in range(3):
        world.step()
    assert [r["day"] for r in env.lane_h_rows] == [1, 2, 3]
    for r in env.lane_h_rows:
        assert set(r) == {"day", "planet", "land_ice", "ocean",
                          "disasters"}
        assert _no_lists(r)
        for name in ("planet", "land_ice", "ocean", "disasters"):
            assert len(r[name]["fingerprint"]) == 32
        d = r["disasters"]
        assert sum(d["by_kind"].values()) == d["events_total"]
    trace = env.lane_h_trace()
    assert trace["proved"] and trace["rows"] == 3
    assert trace["layers"] == {"planet": 3, "land_ice": 3,
                               "ocean": 3, "disasters": 3}


def test_lane_h_off_no_rows_no_disasters():
    world, env, _grid, _cells, _demo = build_earth_chain(
        lane_h_off=True)
    for _ in range(2):
        world.step()
    assert disasters_of(env) is None
    assert env.lane_h_rows == []
    assert env.planet_stocks is not None


def test_canonical_env_no_rows():
    env = EnvironmentWorld(seed=20261024)
    env.step()
    env.step()
    assert env.lane_h_rows == []
    assert env.lane_h_trace()["proved"] is False


def test_tampered_fingerprint_and_list_trace_red():
    world, env, _grid, _cells, _demo = build_earth_chain()
    world.step()
    assert env.lane_h_trace()["proved"]
    rows = copy.deepcopy(env.lane_h_rows)
    env.lane_h_rows[0]["disasters"]["events_total"] += 1
    assert env.lane_h_trace()["proved"] is False
    env.lane_h_rows = copy.deepcopy(rows)
    env.lane_h_rows[0]["planet"]["families"]["cell_dump"] = [1, 2]
    assert env.lane_h_trace()["proved"] is False


def test_invented_kind_in_by_kind_trace_red():
    world, env, _grid, _cells, _demo = build_earth_chain()
    world.step()
    assert env.lane_h_trace()["proved"]
    env.lane_h_rows[0]["disasters"]["by_kind"]["invented_kind"] = 0
    assert env.lane_h_trace()["proved"] is False
