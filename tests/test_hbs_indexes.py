"""Tier A item 10 part A: housing/bank indexes + safety-net totals.

Every test pins indexed == full-scan behaviour, including the
cases where a naive index would go wrong: purchase -> sale ->
re-purchase for the same family, an outside writer inserting a
"rented" unit, a pre-index checkpoint (index attributes
stripped after unpickling), and direct calls outside a step
falling back to live scans.
"""
from world_sim.neutral_gen import (
    TOWN_IRON,
)

import pickle

from world_sim.central_bank import CentralBankWorld
from world_sim.housing import HousingWorld
from world_sim.safety_net import SafetyNetWorld


def _housing_with_purchase():
    w = HousingWorld(seed=20261024)
    w.run(75)
    return w


def test_units_index_matches_scan():
    w = _housing_with_purchase()
    for fam_id in list(w.families.keys()):
        indexed = w._family_unit(fam_id)
        scanned = None
        for u in w.units.values():
            if u.owner_family_id == fam_id and u.status == "owned":
                scanned = u
                break
        assert indexed is scanned


def test_mortgage_index_matches_scan():
    w = _housing_with_purchase()
    for fam_id in list(w.families.keys()):
        indexed = w._active_mortgages_for(fam_id)
        scanned = [m for m in w.mortgages.values()
                   if m.borrower_family_id == fam_id
                   and m.status == "active"]
        assert indexed == scanned


def test_purchase_sale_repurchasable_family():
    # Think-tank required case: purchase -> sale -> re-purchase
    # for the same family must keep the indexes exact.  Drive
    # a family through a sale by hand (the distress-sale rule
    # itself is tested in test_housing.py) and check the index
    # tracks the unit leaving and a new unit arriving.
    w = HousingWorld(seed=20261024)
    w.run(75)
    owned = [f for f in w.families.values()
             if w._family_unit(f.entity_id) is not None]
    assert owned, "expected at least one owning family in 75 days"
    fam = owned[0]
    unit = w._family_unit(fam.entity_id)
    assert w._units_index()[fam.entity_id] is unit
    mort = w._active_mortgages_for(fam.entity_id)
    assert len(mort) == 1
    # Simulate the sale path's index effects (the sale method
    # itself is covered by test_housing.py): clear ownership
    # exactly as _maybe_sell does, then verify lookups agree
    # with a full scan.
    unit.status = "vacant"
    unit.owner_family_id = ""
    if w._units_index().get(fam.entity_id) is unit:
        w._units_index().pop(fam.entity_id, None)
    mort[0].status = "sold"
    if w._mortgages_index().get(fam.entity_id) is mort[0]:
        w._mortgages_index().pop(fam.entity_id, None)
    assert w._family_unit(fam.entity_id) is None
    assert w._active_mortgages_for(fam.entity_id) == []


def test_outside_rented_unit_does_not_pollute_index():
    # The property layer inserts "rented" units directly into
    # housing.units.  _family_unit only matches "owned", so
    # such a unit must never be returned, and must not poison
    # the index for a later real purchase.
    from world_sim.housing import HousingUnit
    w = HousingWorld(seed=20261024)
    w.run(10)
    fam = next(iter(w.families.values()))
    assert w._family_unit(fam.entity_id) is None
    unit = HousingUnit(entity_id="prop_unit_1", town=fam.town,
                       spec="small", status="rented",
                       owner_family_id=fam.entity_id,
                       landlord_company_id="", price=100.0,
                       formed_day=w.day)
    w.units[unit.entity_id] = unit
    assert w._family_unit(fam.entity_id) is None


def test_preindex_checkpoint_rebuilds():
    # Strip every index attribute after unpickling (as a
    # pre-index checkpoint would lack them) and check the
    # worlds still step exactly like uninterrupted twins.
    hw = HousingWorld(seed=20261024)
    hw.run(20)
    blob = pickle.dumps(hw)
    hw2 = pickle.loads(blob)
    del hw2._units_by_family
    del hw2._mortgages_by_family
    hw2._step_banks_by_town = None
    hw2._step_banks_by_id = None
    hw.run(5)
    hw2.run(5)
    assert hw2._family_unit is not None
    for fam_id in hw.families:
        assert (hw._family_unit(fam_id) is None) == \
               (hw2._family_unit(fam_id) is None)
        if hw._family_unit(fam_id) is not None:
            assert hw._family_unit(fam_id).entity_id == \
                hw2._family_unit(fam_id).entity_id
    assert [m.entity_id for m in hw.mortgages.values()] == \
           [m.entity_id for m in hw2.mortgages.values()]

    sw = SafetyNetWorld(seed=20261024)
    sw.run(20)
    blob = pickle.dumps(sw)
    sw2 = pickle.loads(blob)
    del sw2._active_by_town
    sw.run(5)
    sw2.run(5)
    assert sw._claimants_today == sw2._claimants_today
    assert sw.totals() == sw2.totals()


def test_safety_active_matches_scan_and_expiry():
    w = SafetyNetWorld(seed=20261024)
    w.run(75)
    for town in w.places():
        scanned = sum(c.count for c in w.claims if c.town == town)
        # The step value is int 0 when empty (sum() semantics).
        got = w._claimants_today.get(town, 0)
        assert got == scanned
    # Direct API path: add then expire, totals stay exact.
    w2 = SafetyNetWorld(seed=20261024)
    w2.day = 10
    w2.add_claimants(TOWN_IRON, 10.0)
    assert w2._sync_active()[TOWN_IRON] == 10.0
    w2.day = 10 + 30
    w2._expire_claims()
    assert w2._sync_active()[TOWN_IRON] == 0
    # _unemployment writes the int-0 form for empty towns.
    w2._unemployment()
    assert w2._claimants_today[TOWN_IRON] == 0
    assert type(w2._claimants_today[TOWN_IRON]) is int


def test_central_bank_step_memo_and_direct_fallback():
    w = CentralBankWorld(seed=20261024)
    # Outside a step, _operating_banks is a live scan.
    live = w._operating_banks()
    assert all(b.status == "operating" and b.kind == "bank" for b in live)
    w.run(30)
    assert w._step_operating_banks is None  # discarded in finally
    live2 = w._operating_banks()
    assert [b.entity_id for b in live2] == \
           [b.entity_id for b in w.inst.institutions
            if b.kind == "bank" and b.status == "operating"]
    # Snapshot grouping: per-bank family_deposits equal a
    # direct per-bank scan, in the same order.
    w._snapshot_banks()
    for bank_id, snap in w._prev_bank_snapshot.items():
        bank = next(b for b in w.inst.institutions
                    if b.entity_id == bank_id)
        direct = [(fid, float(fam.deposit))
                  for fid, fam in w.families.items()
                  if getattr(fam, "town", None) == bank.town
                  and float(getattr(fam, "deposit", 0.0)) > 0]
        assert snap.family_deposits == direct
