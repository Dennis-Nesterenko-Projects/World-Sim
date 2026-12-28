"""Many-town F5 + transport settling (register 6335).

F5World countries pass-through, checkpoint FORMAT4 country-set
fingerprint, transport_leg registry-correct tax split. Towns are
labelled t0..t4 only (t0-t2 first entry, t3-t4 second entry);
ids are runtime-generated, never literals.
"""
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from world_sim.checkpoint import (
    FORMAT_VERSION, CheckpointConfigError, expected_fingerprint,
    load_checkpoint, metadata_for, save_checkpoint, verify_config)
from world_sim.country_registry import (
    FIRST_ENTRY, default_registry, generate_second_entry)
from world_sim.f5_world import F5World
from world_sim.governments import STATE_ID, TOWN_COUNTY
from world_sim.transport_leg import Shipment, TransportLegWorld

SEEDS = [20261024, 20261025]


def _save(tmp_path, world, seed):
    return save_checkpoint(tmp_path / "ckpt", world, {"timings": []},
                           seed=seed)


@pytest.mark.parametrize("seed", SEEDS)
def test_format4_and_fingerprint_stamped(tmp_path, seed):
    assert FORMAT_VERSION == 4
    info = _save(tmp_path, F5World(seed=seed), seed)
    meta = metadata_for(Path(info["path"]))
    assert meta["format_version"] == 4
    assert meta["country_ids"] == [FIRST_ENTRY.country_id]
    assert meta["country_fingerprint"] == expected_fingerprint(seed=seed)
    assert info["country_fingerprint"] == meta["country_fingerprint"]
    assert info["country_ids"] == meta["country_ids"]
    # Legacy caller accepts the default first-entry set.
    verify_config(meta, seed=seed)
    verify_config(meta, seed=seed,
                  fingerprint=expected_fingerprint(seed=seed))


@pytest.mark.parametrize("seed", SEEDS)
def test_default_parent_exact_short(seed):
    a, b = F5World(seed=seed), F5World(seed=seed, countries=None)
    assert a.countries is None and b.countries is None
    a.run(3)
    b.run(3)
    assert a.totals() == b.totals()
    assert a.gaps == b.gaps == []


@pytest.mark.parametrize("seed", SEEDS)
def test_countries_passthrough_five_towns(seed):
    extra = [generate_second_entry(seed)]
    w = F5World(seed=seed, countries=extra)
    assert w.countries == extra and w.countries is not extra
    reg = w.spine.base.cw.country_registry
    assert len(reg.entries) == 2
    towns = reg.towns_in_order()
    assert len(towns) == 5
    assert towns[:3] == list(FIRST_ENTRY.towns)
    assert towns[3:] == list(extra[0].towns)
    w.run(2)
    assert w.day == 2 and w.gaps == []
    assert w.spine.base.tax_split_drops == []


@pytest.mark.parametrize("seed", SEEDS)
def test_wrong_set_resume_refused(tmp_path, seed):
    second = [generate_second_entry(seed)]
    info = _save(tmp_path, F5World(seed=seed, countries=second), seed)
    meta = metadata_for(Path(info["path"]))
    assert sorted(meta["country_ids"]) == sorted(
        [FIRST_ENTRY.country_id, second[0].country_id])
    assert meta["country_fingerprint"] == expected_fingerprint(
        seed=seed, countries=second)
    # Legacy caller refuses a non-default set; explicit wrong-set
    # refuses; explicit right-set accepts.
    with pytest.raises(CheckpointConfigError):
        verify_config(meta, seed=seed)
    with pytest.raises(CheckpointConfigError):
        verify_config(meta, seed=seed,
                      fingerprint=expected_fingerprint(seed=seed))
    verify_config(meta, seed=seed, fingerprint=expected_fingerprint(
        seed=seed, countries=second))
    # Seed mismatch moves the fingerprint and refuses.
    with pytest.raises(CheckpointConfigError):
        verify_config(meta, seed=seed, fingerprint=expected_fingerprint(
            seed=seed + 1, countries=second))


@pytest.mark.parametrize("seed", SEEDS)
def test_tampered_missing_format3_refused(tmp_path, seed):
    info = _save(tmp_path, F5World(seed=seed), seed)
    sidecar = Path(info["sidecar"])
    good = json.loads(sidecar.read_text())

    meta = dict(good, country_fingerprint="0" * 64)
    sidecar.write_text(json.dumps(meta, indent=2, sort_keys=True))
    with pytest.raises(CheckpointConfigError):
        verify_config(metadata_for(Path(info["path"])), seed=seed)
    with pytest.raises(CheckpointConfigError):
        verify_config(metadata_for(Path(info["path"])), seed=seed,
                      fingerprint=expected_fingerprint(seed=seed))

    meta = dict(good)
    del meta["country_fingerprint"]
    sidecar.write_text(json.dumps(meta, indent=2, sort_keys=True))
    with pytest.raises(CheckpointConfigError):
        verify_config(metadata_for(Path(info["path"])), seed=seed)
    with pytest.raises(CheckpointConfigError):
        load_checkpoint(Path(info["path"]))

    meta = dict(good, format_version=3)
    del meta["country_fingerprint"]
    sidecar.write_text(json.dumps(meta, indent=2, sort_keys=True))
    with pytest.raises(CheckpointConfigError):
        load_checkpoint(Path(info["path"]))
    with pytest.raises(CheckpointConfigError):
        verify_config(metadata_for(Path(info["path"])), seed=seed)


@pytest.mark.parametrize("seed", SEEDS)
def test_resume_exact_right_set(tmp_path, seed):
    second = [generate_second_entry(seed)]
    w = F5World(seed=seed, countries=second)
    w.run(2)
    info = _save(tmp_path, w, seed)
    verify_config(metadata_for(Path(info["path"])), seed=seed,
                  fingerprint=expected_fingerprint(
                      seed=seed, countries=second))
    w2, _hs, meta = load_checkpoint(Path(info["path"]))
    assert w2.day == 2 and len(meta["country_ids"]) == 2
    assert w2.totals() == w.totals()
    w.run(1)
    w2.run(1)
    assert w2.totals() == w.totals()
    assert w2.gaps == w.gaps == []


@pytest.mark.parametrize("seed", SEEDS)
def test_absent_registry_stamps_first_entry(tmp_path, seed):
    info = _save(tmp_path, SimpleNamespace(day=0), seed)
    meta = metadata_for(Path(info["path"]))
    assert meta["country_ids"] == [FIRST_ENTRY.country_id]
    assert meta["country_fingerprint"] == expected_fingerprint(seed=seed)
    verify_config(meta, seed=seed)


# ---------------------------------------------------------------- transport

class _Gov:
    def __init__(self):
        self.revenue = 0.0

    def add_revenue(self, amount):
        self.revenue += amount


def _leg(seed):
    """Stub leg carrying the real registry (first + second entry)
    and stub treasuries for every government id in it."""
    reg = default_registry()
    second = generate_second_entry(seed)
    reg.add_country(second)
    leg = object.__new__(TransportLegWorld)
    leg.day = 1
    leg.tax_split_drops = []
    leg.cw = SimpleNamespace(country_registry=reg)
    leg._policy_for = lambda town: {
        "country": 0.05, "state": 0.03, "county": 0.02,
        "town_fee": 0.01, "road_factor": 1.0}
    govs = {}
    for entry in reg.entries.values():
        for gid in entry.government_ids():
            govs[gid] = _Gov()
    leg._governments = lambda: SimpleNamespace(governments=govs)
    return leg, reg, govs


@pytest.mark.parametrize("seed", SEEDS)
def test_transport_t3_t4_second_entry_credits(seed):
    leg, reg, govs = _leg(seed)
    towns = reg.towns_in_order()
    second = reg.entry_for_town(towns[3])
    assert second.country_id != FIRST_ENTRY.country_id
    for town in towns[3:]:
        tax, net = leg._tax_split(1000.0, town)
        assert (tax, net) == (110.0, 890.0)
    assert govs[second.government_id].revenue == 100.0
    assert govs[second.state_id].revenue == 60.0
    for county in set(second.town_county[t] for t in towns[3:]):
        assert govs[county].revenue == 20.0 * sum(
            1 for t in towns[3:] if second.town_county[t] == county)
    for town in towns[3:]:
        assert govs[f"town_{town.lower()}"].revenue == 10.0
    # No leakage to first-entry treasuries, no recorded drop:
    # validate gap for this class is zero by construction.
    assert govs[FIRST_ENTRY.government_id].revenue == 0.0
    assert govs[STATE_ID].revenue == 0.0
    assert leg.tax_split_drops == []


@pytest.mark.parametrize("seed", SEEDS)
def test_transport_t0_t2_parent_identical(seed):
    leg, reg, govs = _leg(seed)
    towns = reg.towns_in_order()
    second = reg.entry_for_town(towns[3])
    for town in towns[:3]:
        # Tier identity: registry entry tiers == parent ids exactly.
        entry = reg.entry_for_town(town)
        assert entry.government_id == FIRST_ENTRY.government_id
        assert entry.state_id == STATE_ID
        assert entry.town_county[town] == TOWN_COUNTY[town]
        tax, net = leg._tax_split(1000.0, town)
        assert (tax, net) == (110.0, 890.0)
    assert govs[FIRST_ENTRY.government_id].revenue == 150.0
    assert govs[STATE_ID].revenue == 90.0
    for county in set(TOWN_COUNTY[t] for t in towns[:3]):
        assert govs[county].revenue == 20.0 * sum(
            1 for t in towns[:3] if TOWN_COUNTY[t] == county)
    for town in towns[:3]:
        assert govs[f"town_{town.lower()}"].revenue == 10.0
    assert govs[second.government_id].revenue == 0.0
    assert govs[second.state_id].revenue == 0.0
    assert leg.tax_split_drops == []


@pytest.mark.parametrize("seed", SEEDS)
def test_transport_unknown_town_drop_unchanged(seed):
    leg, _reg, govs = _leg(seed)
    tax, net = leg._tax_split(1000.0, "unknown_town")
    assert (tax, net) == (110.0, 890.0)
    assert govs[FIRST_ENTRY.government_id].revenue == 50.0
    assert govs[STATE_ID].revenue == 30.0
    assert len(leg.tax_split_drops) == 2  # county + town tiers absent
    assert sorted(d["amount"] for d in leg.tax_split_drops) == [10.0, 20.0]


@pytest.mark.parametrize("seed", SEEDS)
def test_transport_registry_mutation_tamper(seed):
    leg, reg, govs = _leg(seed)
    towns = reg.towns_in_order()
    second = reg.entry_for_town(towns[3])
    orig = (second.government_id, second.state_id,
            second.town_county[towns[3]])
    mutated = tuple(g + "_mutated" for g in orig)
    object.__setattr__(second, "government_id", mutated[0])
    object.__setattr__(second, "state_id", mutated[1])
    second.town_county[towns[3]] = mutated[2]
    for gid in mutated:
        govs[gid] = _Gov()
    tax, net = leg._tax_split(1000.0, towns[3])
    assert (tax, net) == (110.0, 890.0)
    # Credits follow the registry, never literals.
    assert [govs[g].revenue for g in mutated] == [50.0, 30.0, 20.0]
    assert [govs[g].revenue for g in orig] == [0.0, 0.0, 0.0]
    assert leg.tax_split_drops == []


@pytest.mark.parametrize("seed", SEEDS)
def test_transport_stepped_shipment_t3(seed):
    from world_sim.construction import CFacility
    leg, reg, govs = _leg(seed)
    towns = reg.towns_in_order()
    dest = towns[3]
    second = reg.entry_for_town(dest)
    fac = CFacility(entity_id="wh_t3", town=dest, kind="warehouse",
                    owner_id="wh_t3", owner_kind="company",
                    capacity={"lumber": 100.0}, stock={"lumber": 0.0},
                    provisions={"covered", "dry"})
    leg.cw.facilities_in_town = lambda town, good: [fac]
    leg.cw.warehouse_capacity_remaining = (
        lambda f, good: max(0.0, f.capacity[good] - f.stock[good]))
    leg.inbound = {(dest, "lumber"): [["s1", 5.0]]}
    leg.transfers = []
    leg.facility_arrival_total = 0.0
    buf = {(dest, "lumber"): {"in_allocated": 0.0}}
    leg._buf_terms = lambda d, g: buf[(d, g)]
    companies = {"ship": SimpleNamespace(cash=0.0),
                 "wh_t3": SimpleNamespace(cash=500.0)}
    leg._registry = lambda: SimpleNamespace(companies=companies)
    leg._latest_clearing = lambda d, g: 7.0
    sh = Shipment(shipment_id="s1", shipper_id="ship", origin=towns[0],
                  dest=dest, good="lumber", qty=5.0,
                  unloaded_qty=5.0, buffered_qty=5.0, delivered_qty=0.0,
                  status="buffered", source="unsold_flow")
    leg._settle_facility_arrival(sh)
    assert sh.facility_credited_qty == 5.0
    assert fac.stock["lumber"] == 5.0
    assert companies["wh_t3"].cash == 500.0 - 35.0
    assert companies["ship"].cash == 35.0 - 3.85
    assert govs[second.government_id].revenue == pytest.approx(1.75)
    assert govs[second.state_id].revenue == pytest.approx(1.05)
    assert govs[second.town_county[dest]].revenue == pytest.approx(0.70)
    assert govs[f"town_{dest.lower()}"].revenue == pytest.approx(0.35)
    assert govs[FIRST_ENTRY.government_id].revenue == 0.0
    assert govs[STATE_ID].revenue == 0.0
    assert leg.tax_split_drops == []
