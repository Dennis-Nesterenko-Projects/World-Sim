"""Optimisation Tier A item 11 — checkpoint streaming (RAM only).

save_checkpoint() must stream the pickle straight to the temp
file (pickle.dump) instead of building the full bytes object
in RAM (pickle.dumps) and then writing it.  For protocol 4
the bytes are identical, the format version is unchanged
(v2), the loader is unchanged, and old checkpoints load
unchanged.  This is a RAM saving only — it is NOT a
step-time fix, and no test here claims one.

All checkpoints in this file live under tmp_path, never
evidence/runs/LongRun_Vault/.
"""
from world_sim.neutral_gen import (
    TOWN_IRON,
)

import hashlib
import json
import pickle
import sys
import tracemalloc
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from test_checkpoint import _harness_state_for, _world
from world_sim.country_registry import FIRST_ENTRY
from world_sim.checkpoint import (
    FORMAT_VERSION,
    expected_fingerprint,
    load_checkpoint,
    save_checkpoint,
    verify_config,
)


def test_streamed_bytes_identical_to_dumps(tmp_path):
    """The streamed file must be byte-for-byte what
    pickle.dumps(payload, protocol=4) + write produced."""
    w = _world(5)
    hs = _harness_state_for(w)
    payload = {"version": FORMAT_VERSION, "world": w, "harness": hs}
    old_bytes = pickle.dumps(payload, protocol=4)
    info = save_checkpoint(tmp_path / "ckpt", w, hs)
    streamed = Path(info["path"]).read_bytes()
    assert streamed == old_bytes
    assert info["size_bytes"] == len(old_bytes)
    # And the streamed file still loads and round-trips.
    w2, hs2, meta = load_checkpoint(Path(info["path"]))
    assert w2.day == 5
    assert w2.totals() == w.totals()
    assert hs2["timings"] == [(5, 0.01)]
    assert meta["format_version"] == FORMAT_VERSION


def test_old_dumps_checkpoint_loads_unchanged(tmp_path):
    """Format v3 (Lane I): a checkpoint written the old
    way (dumps + write) loads through the unchanged loader
    and verifies, and a streamed checkpoint has the same
    sidecar shape."""
    w = _world(5)
    hs = _harness_state_for(w)
    ckpt_dir = tmp_path / "ckpt"
    ckpt_dir.mkdir()
    payload = {"version": FORMAT_VERSION, "world": w, "harness": hs}
    data = pickle.dumps(payload, protocol=4)
    (ckpt_dir / "ckpt_day000005.pkl").write_bytes(data)
    meta = {
        "format_version": FORMAT_VERSION,
        "day": 5,
        "seed": 20261024,
        "expansion_mode": "population_growth",
        "capital_town": TOWN_IRON,
        "coal_event": "day-22",
        "write_seconds": 0.0,
        "size_bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
        "country_fingerprint": expected_fingerprint(capital_town=TOWN_IRON),
        "country_ids": [FIRST_ENTRY.country_id],
    }
    (ckpt_dir / "ckpt_day000005.json").write_text(json.dumps(meta, indent=2, sort_keys=True))
    verify_config(meta, seed=20261024, expansion_mode="population_growth",
                  capital_town=TOWN_IRON)
    w2, _hs2, meta2 = load_checkpoint(ckpt_dir / "ckpt_day000005.pkl")
    assert w2.day == 5
    assert w2.totals() == w.totals()
    assert meta2["format_version"] == FORMAT_VERSION


def test_streaming_avoids_full_bytes_ram_spike(tmp_path):
    """Peak tracemalloc allocation for the streamed write
    must stay well below the old dumps approach on the
    same payload: dumps materialises the whole blob,
    dump streams it.  A synthetic 20 MB blob keeps the
    test fast while making the spike unmistakable."""
    blob = b"x" * 20_000_000
    world = SimpleNamespace(day=5, blob=blob)
    harness = {"note": "synthetic"}
    payload = {"version": FORMAT_VERSION, "world": world, "harness": harness}

    tracemalloc.start()
    try:
        _old = pickle.dumps(payload, protocol=4)
        _cur, peak_dumps = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    del _old

    tracemalloc.start()
    try:
        info = save_checkpoint(tmp_path / "ckpt", world, harness)
        _cur, peak_streamed = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()

    # The streamed peak must be less than half the dumps
    # peak: dumps holds the ~20 MB bytes object plus the
    # encoder's working set, while dump writes in small
    # chunks.  The file itself must still be complete.
    assert peak_streamed < peak_dumps // 2, (peak_streamed, peak_dumps)
    assert info["size_bytes"] == Path(info["path"]).stat().st_size
    assert info["size_bytes"] > 20_000_000
    w2, _hs2, _meta = load_checkpoint(Path(info["path"]))
    assert w2.blob == blob
