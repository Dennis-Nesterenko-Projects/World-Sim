"""Remainders Lane I settling (register 6327): checkpoint
FORMAT_VERSION 3 + sidecar sha256 integrity, typed refusal.
Census @a558ce41: flip/drop/version/sidecar tampers loaded
silently pre-build. Serial, PYTHONHASHSEED=0."""
import hashlib
import json
import pickle
import shutil
from pathlib import Path

import pytest

from world_sim.checkpoint import (
    FORMAT_VERSION, CheckpointConfigError, find_latest,
    load_checkpoint, metadata_for, save_checkpoint)
from world_sim.disasters import disasters_of
from world_sim.earth_chain import build_earth_chain
from world_sim.population_traits import PopulationTraitsWorld


def _canon(days=5, seed=20261024):
    w = PopulationTraitsWorld(seed=seed,
                              expansion_mode="population_growth")
    for _ in range(days):
        w.step()
    return w


def _variant(tmp_path, name, info, data=None, meta_mut=None,
             sidecar=True):
    d = tmp_path / name
    d.mkdir()
    p = d / Path(info["path"]).name
    p.write_bytes(Path(info["path"]).read_bytes() if data is None
                  else data)
    if sidecar:
        meta = metadata_for(Path(info["path"]))
        if meta_mut:
            meta_mut(meta)
        (d / Path(info["sidecar"]).name).write_text(json.dumps(meta))
    return p


def test_sha256_sidecar_and_clean_load(tmp_path):
    w = _canon()
    harness = {"monthly_rows": [], "timings": [(5, 0.01)]}
    info = save_checkpoint(tmp_path / "ckpt", w, harness)
    meta = metadata_for(Path(info["path"]))
    assert FORMAT_VERSION == 4
    assert meta["format_version"] == 4
    raw = Path(info["path"]).read_bytes()
    assert meta["sha256"] == hashlib.sha256(raw).hexdigest()
    assert meta["size_bytes"] == len(raw) == info["size_bytes"]
    assert info["sha256"] == meta["sha256"]
    w2, hs, _meta = load_checkpoint(Path(info["path"]))
    assert w2.day == 5 and w2.totals() == w.totals()
    assert hs == harness


def test_flip_truncate_empty_refused_typed(tmp_path):
    info = save_checkpoint(tmp_path / "ckpt", _canon(), {"a": 1})
    raw = Path(info["path"]).read_bytes()
    mid = len(raw) // 2
    flipped = raw[:mid] + bytes([raw[mid] ^ 1]) + raw[mid + 1:]
    for name, data in (("flip", flipped),
                       ("trunc", raw[:mid]), ("empty", b"")):
        with pytest.raises(CheckpointConfigError):
            load_checkpoint(_variant(tmp_path, name, info, data=data))


def test_drop_harness_key_refused(tmp_path):
    info = save_checkpoint(tmp_path / "ckpt", _canon(),
                           {"monthly_rows": [], "a": 1})
    payload = pickle.loads(Path(info["path"]).read_bytes())
    del payload["harness"]["monthly_rows"]
    data = pickle.dumps(payload, protocol=4)
    with pytest.raises(CheckpointConfigError):
        load_checkpoint(_variant(tmp_path, "drop", info, data=data))


def test_v2_no_sidecar_and_sidecar_tamper_refused(tmp_path):
    info = save_checkpoint(tmp_path / "ckpt", _canon(), {"a": 1})
    cases = (
        ("v2", dict(meta_mut=lambda m: m.update(format_version=2))),
        ("day", dict(meta_mut=lambda m: m.update(day=999))),
        ("size", dict(meta_mut=lambda m: m.update(size_bytes=1))),
        ("nosha", dict(meta_mut=lambda m: m.pop("sha256"))),
        ("nosidecar", dict(sidecar=False)),
    )
    for name, kw in cases:
        with pytest.raises(CheckpointConfigError):
            load_checkpoint(_variant(tmp_path, name, info, **kw))


def test_canonical_resume_exact(tmp_path):
    control = _canon(10)
    expected = control.totals()
    w = _canon(5)
    info = save_checkpoint(tmp_path / "ckpt", w, {"a": 1})
    resumed, _hs, _meta = load_checkpoint(Path(info["path"]))
    for _ in range(5):
        resumed.step()
    assert resumed.day == 10
    assert resumed.totals() == expected


def test_earth_ride_and_off_parent_form(tmp_path):
    world, env, _g, _c, _d = build_earth_chain(seed=20261024)
    for _ in range(3):
        world.step()
    info = save_checkpoint(tmp_path / "earth", world, {"a": 1},
                           seed=20261024, capital_town=None,
                           world_mode="earth")
    # Dropping disasters+rows from the pickle is refused.
    payload = pickle.loads(Path(info["path"]).read_bytes())
    cur, seen = payload["world"], set()
    while cur is not None and id(cur) not in seen:
        seen.add(id(cur))
        if type(cur).__name__ == "EnvironmentWorld":
            del cur.disasters
            cur.lane_h_rows = []
            break
        cur = getattr(cur, "base", None)
    data = pickle.dumps(payload, protocol=4)
    with pytest.raises(CheckpointConfigError):
        load_checkpoint(_variant(tmp_path, "dropdis", info, data=data))
    loaded, _hs, _meta = load_checkpoint(Path(info["path"]))
    cur, seen = loaded, set()
    lenv = None
    while cur is not None and id(cur) not in seen:
        seen.add(id(cur))
        if type(cur).__name__ == "EnvironmentWorld":
            lenv = cur
            break
        cur = getattr(cur, "base", None)
    assert disasters_of(lenv) is not None
    assert [r["day"] for r in lenv.lane_h_rows] == [1, 2, 3]
    loaded.step()
    assert [r["day"] for r in lenv.lane_h_rows] == [1, 2, 3, 4]
    assert lenv.lane_h_trace()["proved"]
    off, oenv, _g, _c, _d = build_earth_chain(
        seed=20261024, lane_h_off=True)
    for _ in range(2):
        off.step()
    oinfo = save_checkpoint(tmp_path / "off", off, {"a": 1},
                            seed=20261024, capital_town=None,
                            world_mode="earth")
    oloaded, _hs, _meta = load_checkpoint(Path(oinfo["path"]))
    cur, seen = oloaded, set()
    while cur is not None and id(cur) not in seen:
        seen.add(id(cur))
        if type(cur).__name__ == "EnvironmentWorld":
            assert disasters_of(cur) is None
            assert cur.lane_h_rows == []
            break
        cur = getattr(cur, "base", None)


def test_prune_keep_two(tmp_path):
    ckpt = tmp_path / "ckpt"
    for day in (5, 6, 7):
        save_checkpoint(ckpt, _canon(day), {"day": day})
    days = sorted(metadata_for(p)["day"]
                  for p in ckpt.glob("ckpt_day*.pkl"))
    assert days == [6, 7]
    assert metadata_for(find_latest(ckpt))["day"] == 7


def test_determinism_sha_rerun(tmp_path):
    w = _canon()
    a = save_checkpoint(tmp_path / "a", w, {"a": 1})
    b = save_checkpoint(tmp_path / "b", w, {"a": 1})
    assert a["sha256"] == b["sha256"]
    assert Path(a["path"]).read_bytes() == Path(b["path"]).read_bytes()
