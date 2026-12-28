"""Many-town F5 settling (register 6333): pass-through + fingerprint."""
import json
from pathlib import Path

import pytest

from world_sim.checkpoint import (
    FORMAT_VERSION, CheckpointConfigError, expected_fingerprint,
    load_checkpoint, metadata_for, save_checkpoint, verify_config)
from world_sim.country_registry import generate_second_entry
from world_sim.f5_world import F5World
from world_sim.neutral_gen import CAPITAL_TOWN


def _save(tmp_path, world, **kw):
    return save_checkpoint(tmp_path / "ckpt", world, {"timings": []}, **kw)


def test_format4_and_fingerprint_stamped(tmp_path):
    assert FORMAT_VERSION == 4
    info = _save(tmp_path, F5World(seed=20261024))
    meta = metadata_for(Path(info["path"]))
    assert meta["format_version"] == 4
    assert meta["country_count"] == 1
    assert meta["country_fingerprint"] == expected_fingerprint()
    assert info["country_fingerprint"] == meta["country_fingerprint"]


def test_default_parent_exact_short():
    a, b = F5World(seed=20261024), F5World(seed=20261024, countries=None)
    assert a.countries is None and b.countries is None
    a.run(3); b.run(3)
    assert a.totals() == b.totals()
    assert a.gaps == b.gaps == []


def test_countries_passthrough_five_towns():
    w = F5World(seed=20261024,
                countries=[generate_second_entry(20261024)])
    reg = w.spine.base.cw.country_registry
    assert len(reg.entries) == 2
    assert len(reg.towns_in_order()) == 5
    w.run(2)
    assert w.day == 2 and w.gaps == []


def test_wrong_set_resume_refused(tmp_path):
    info = _save(tmp_path, F5World(seed=20261024))
    meta = metadata_for(Path(info["path"]))
    wrong = expected_fingerprint(
        countries=[generate_second_entry(20261024)])
    with pytest.raises(CheckpointConfigError):
        verify_config(meta, fingerprint=wrong)
    verify_config(meta, fingerprint=expected_fingerprint())


def test_second_entry_fingerprint_differs(tmp_path):
    w = F5World(seed=20261024,
                countries=[generate_second_entry(20261024)])
    info = _save(tmp_path, w)
    meta = metadata_for(Path(info["path"]))
    assert meta["country_count"] == 2
    assert meta["country_fingerprint"] == expected_fingerprint(
        countries=[generate_second_entry(20261024)])
    with pytest.raises(CheckpointConfigError):
        verify_config(meta, fingerprint=expected_fingerprint())


def test_tampered_fingerprint_refused(tmp_path):
    info = _save(tmp_path, F5World(seed=20261024))
    sidecar = Path(info["sidecar"])
    meta = json.loads(sidecar.read_text())
    meta["country_fingerprint"] = "0" * 64
    sidecar.write_text(json.dumps(meta, indent=2, sort_keys=True))
    with pytest.raises(CheckpointConfigError):
        verify_config(metadata_for(Path(info["path"])),
                      fingerprint=expected_fingerprint())


def test_format3_sidecar_refused(tmp_path):
    info = _save(tmp_path, F5World(seed=20261024))
    sidecar = Path(info["sidecar"])
    meta = json.loads(sidecar.read_text())
    meta["format_version"] = 3
    del meta["country_fingerprint"]
    sidecar.write_text(json.dumps(meta, indent=2, sort_keys=True))
    with pytest.raises(CheckpointConfigError):
        load_checkpoint(Path(info["path"]))
    with pytest.raises(CheckpointConfigError):
        verify_config(metadata_for(Path(info["path"])))


def test_resume_exact_right_set(tmp_path):
    w = F5World(seed=20261024,
                countries=[generate_second_entry(20261024)])
    w.run(2)
    info = _save(tmp_path, w)
    verify_config(metadata_for(Path(info["path"])),
                  fingerprint=expected_fingerprint(
                      countries=[generate_second_entry(20261024)]))
    w2, hs, meta = load_checkpoint(Path(info["path"]))
    assert w2.day == 2 and meta["country_count"] == 2
    assert w2.totals() == w.totals()
