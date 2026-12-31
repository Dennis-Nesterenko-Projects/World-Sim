"""Step 2 L4: unhoused families relocate to vacant units, or stay
for a counted reason.

Canonical zero first, because it bounds every claim here: the
census found 0 unhoused families on any day in both worlds and
both seeds, with vacancy >= 147.1 units in every town. Nothing
below shows families relocating canonically, fares paid in the
canonical run (about $175k of minted purpose fares sits beside
this), families paying for housing generally (about $532k of
payer-less population rent sits beside that), tenure transitions
beyond unhoused -> renting in the scenario, a rent response, or
incidence fixed. Families are not a subset of cohorts here.

The scenario lever is real-path, measured at E0: live
_free_rental, a live _l3_apply_inter_town inflow occupying
vacant-0.5 units, then live _assign_rental leaves the families
genuinely unhoused. The plan dict is disclosed fixture input and
every writer is live. No test hand-sets housing_status to create
an unhoused family. Cases the live path can't reach (an owner
who is unhoused, a cleared fare record) say wiring-only in their
names and docstrings.
"""
import pickle

from world_sim.expansion import PERSONS_PER_UNIT, ExpansionWorld
from world_sim.housing import HousingUnit

TOL = 1e-6


def _occupy(w, donor, dest, leave=0.5):
    """Live inter-town inflow occupying all but `leave` vacant
    units at dest. Plan dict is fixture input; the writer is the
    production _l3_apply_inter_town."""
    units = w.housing.stocks[dest].vacant - leave
    moved = units * PERSONS_PER_UNIT
    r = {"kind": "inter_town", "origin_id": donor,
         "destination_id": dest, "channel": "wage",
         "requested": moved, "moved": moved, "cap_reason": None,
         "differential": 0.1, "signal_origin": None,
         "signal_destination": None, "max_differential": 0.1,
         "differential_sum": 0.1, "destination_cap_persons": None,
         "origin_request_total": moved,
         "destination_request_total": moved,
         "origin_cap_factor": 1.0, "destination_cap_factor": 1.0}
    plan = {"snapshot": w._l3_snapshot(),
            "requests": {("inter_town", donor, dest, "wage"): r}}
    return w._l3_apply_inter_town(plan)


def _scenario():
    """E0 recipe: 30 days so carriers operate and fares are
    recorded, then the third union town's families end up
    unhoused through live writers only."""
    w = ExpansionWorld(seed=20261024)
    for _ in range(30):
        w.step()
    towns = list(w._union_towns())
    origin = towns[2]
    fams = [f for f in w.housing.families.values() if f.town == origin]
    assert fams, "scenario origin has no families to look at"
    for f in fams:
        w.housing._free_rental(f)
    _occupy(w, towns[0], origin)
    for f in fams:
        w.housing._assign_rental(f)
    assert all(f.housing_status == "unhoused" for f in fams), [
        (f.entity_id, f.housing_status) for f in fams]
    return w, towns, origin, fams


def _stock(w, t):
    s = w.housing.stocks[t]
    return (s.total, s.owner_pop, s.owner_family, s.rental_pop,
            s.rental_family, s.vacant)


def _members_by_town(w, towns):
    return {t: sum(len(f.members) for f in w.housing.families.values()
                   if f.town == t) for t in towns}


def test_look_counters_run_and_rows_match_moves():
    """Zero moves beside zero looks would be a hard stop, not a
    pass. This doesn't bar canonical incidence either way --
    proof files the exact numbers per cell."""
    w = ExpansionWorld(seed=20261024)
    for _ in range(30):
        w.step()
    c = w.l4_counters
    assert c["family_days_looked"] > 0
    assert c["vacant_dest_days"] > 0
    assert c["moves"] <= c["unhoused_family_days"]
    assert len(w.family_relocation_flow) == c["moves"]
    assert all(r["cohort_persons"] == 0.0
               for r in w.family_relocation_flow)
    # Last fares are real charged fares, in the clamp's range.
    assert w.trans.last_fare
    assert all(3.0 <= v <= 12.0 for v in w.trans.last_fare.values())


def test_scenario_office_blocked_others_move_with_fare_identity():
    w, towns, origin, fams = _scenario()
    office = [f for f in fams if f.office]
    movers = [f for f in fams if not f.office]
    assert office and movers, "E0 lever lost its office holder"
    before_c = dict(w.l4_counters)
    cash_before = {f.entity_id: f.cash for f in fams}
    comp_cash_before = {i: c.cash
                        for i, c in w.registry.companies.items()}
    stocks_before = {t: _stock(w, t) for t in towns}
    members_before = _members_by_town(w, towns)
    mbo_before = dict(w.migrants_by_origin)
    migration_rows_before = len(w.migration_flow)
    fare_total_before = w.trans.fare_total
    backbone_before = (
        sum(w.remaining_population(t) for t in towns)
        + sum(s.population for s in w.settlements))
    # Max-vacancy destination, computed from the same snapshot
    # the step takes. Every mover fits (vacancy is hundreds).
    dest = max((t for t in towns if t != origin),
               key=lambda t: (w.housing.stocks[t].vacant,
                              -towns.index(t)))

    w._l4_relocation_step()

    c = w.l4_counters
    # 6443 exact re-anchor: one mover solvent, one legit
    # blocked-by-cash (cash exact below vs fare exact);
    # moves1 + blocked_by_cash1 + fare identity, no mint.
    assert c["blocked_office"] - before_c["blocked_office"] == len(office)
    assert c["moves"] - before_c["moves"] == 1
    assert c["blocked_by_cash"] - before_c["blocked_by_cash"] == 1
    assert c["unhoused_family_days"] - before_c["unhoused_family_days"] \
        == len(fams)
    rows = w.family_relocation_flow[before_c["moves"]:]
    assert len(rows) == 1
    assert sorted(cash_before[f.entity_id] for f in movers) == [
        4.476065753424657, 51.80285589041111]
    assert rows[0]["fare"] == 21.063291139240516
    blocked = [f for f in movers
               if f.entity_id != rows[0]["family_id"]]
    assert len(blocked) == 1
    assert blocked[0].town == origin
    assert blocked[0].housing_status == "unhoused"
    assert blocked[0].cash == cash_before[blocked[0].entity_id]
    assert blocked[0].cash < rows[0]["fare"]
    assert len({r["family_id"] for r in rows}) == len(rows)
    for f in office:
        assert f.town == origin and f.housing_status == "unhoused"
        assert f.cash == cash_before[f.entity_id]
    for r in rows:
        f = w.housing.families[r["family_id"]]
        assert r["kind"] == "family_relocation"
        assert r["origin_id"] == origin and r["destination_id"] == dest
        assert r["cohort_persons"] == 0.0
        assert r["members"] == len(f.members)
        assert abs(r["fare"] - r["fare_per_pax"] * r["members"]) < TOL
        assert r["fare_per_pax"] == w.trans.last_fare[
            (r["company_id"], origin, dest)]
        assert f.town == dest and f.housing_status == "renting"
        # Family debit equals the row, to the tolerance.
        assert abs((cash_before[f.entity_id] - f.cash) - r["fare"]) < TOL
    # Company credit equals the rows it carried; nobody else's
    # cash moved, and the minted fare counter didn't take it.
    by_company = {}
    for r in rows:
        by_company[r["company_id"]] = \
            by_company.get(r["company_id"], 0.0) + r["fare"]
    for i, comp in w.registry.companies.items():
        assert abs((comp.cash - comp_cash_before[i])
                   - by_company.get(i, 0.0)) < TOL
    assert abs(w.l4_fare_total - sum(r["fare"] for r in rows)) < TOL
    assert w.trans.fare_total == fare_total_before
    # Housing: nothing freed at the origin (unhoused holds no
    # unit); destination vacant -1 and rental_family +1 per move.
    assert _stock(w, origin) == stocks_before[origin]
    b, a = stocks_before[dest], _stock(w, dest)
    assert a[5] == b[5] - len(rows) and a[4] == b[4] + len(rows)
    assert a[:4] == b[:4]
    # Members move towns; the total, mbo, migration_flow and the
    # backbone don't move at all in isolation.
    members_after = _members_by_town(w, towns)
    moved_members = sum(r["members"] for r in rows)
    assert members_after[origin] == members_before[origin] - moved_members
    assert members_after[dest] == members_before[dest] + moved_members
    assert sum(members_after.values()) == sum(members_before.values())
    assert w.migrants_by_origin == mbo_before
    assert len(w.migration_flow) == migration_rows_before
    assert (sum(w.remaining_population(t) for t in towns)
            + sum(s.population for s in w.settlements)) == backbone_before


def test_scenario_survives_a_full_step_and_moves_there():
    """The same lever through step() itself, not just the method:
    housing only assigns status == "", so unhoused reaches the
    end of the expansion step and relocates there."""
    w, towns, origin, fams = _scenario()
    before = dict(w.l4_counters)
    w.step()
    c = w.l4_counters
    office = [f for f in fams if f.office]
    movers = [f for f in fams if not f.office]
    assert c["blocked_office"] - before["blocked_office"] == len(office)
    # 6443 exact re-anchor: moves1 + blocked_by_cash1.
    assert c["moves"] - before["moves"] == 1
    assert c["blocked_by_cash"] - before["blocked_by_cash"] == 1
    renting = [f for f in movers if f.housing_status == "renting"]
    stayed = [f for f in movers if f.housing_status == "unhoused"]
    assert len(renting) == 1 and renting[0].town != origin
    assert len(stayed) == 1 and stayed[0].town == origin
    assert all(f.housing_status == "unhoused" for f in office)


def test_blocked_by_cash_no_move_no_mint():
    w, towns, origin, fams = _scenario()
    movers = [f for f in fams if not f.office]
    for f in movers:
        f.cash = 0.0  # disclosed fixture input
    before = dict(w.l4_counters)
    stocks = {t: _stock(w, t) for t in towns}
    w._l4_relocation_step()
    c = w.l4_counters
    assert c["blocked_by_cash"] - before["blocked_by_cash"] == len(movers)
    assert c["moves"] == before["moves"]
    assert all(f.cash == 0.0 and f.town == origin
               and f.housing_status == "unhoused" for f in movers)
    assert {t: _stock(w, t) for t in towns} == stocks
    assert w.l4_fare_total == 0.0


def test_blocked_no_vacancy_when_destinations_fill_live():
    w, towns, origin, fams = _scenario()
    others = [t for t in towns if t != origin]
    _occupy(w, others[1], others[0])
    _occupy(w, origin, others[1])
    assert all(w.housing.stocks[t].vacant < 1.0 for t in others)
    before = dict(w.l4_counters)
    w._l4_relocation_step()
    c = w.l4_counters
    movers = [f for f in fams if not f.office]
    assert c["blocked_no_vacancy"] - before["blocked_no_vacancy"] \
        == len(movers)
    assert c["moves"] == before["moves"]


def test_blocked_no_carrier_wiring_only():
    """Wiring-only: carriers serve every pair in both worlds at
    E0, so the fare record is cleared as disclosed fixture input
    to reach the branch. A vacant destination with no charged
    fare must not invent a dial."""
    w, towns, origin, fams = _scenario()
    w.trans.last_fare = {}
    before = dict(w.l4_counters)
    w._l4_relocation_step()
    c = w.l4_counters
    movers = [f for f in fams if not f.office]
    assert c["blocked_no_carrier"] - before["blocked_no_carrier"] \
        == len(movers)
    assert c["moves"] == before["moves"]


def test_blocked_owner_guard_wiring_only():
    """Wiring-only: owners can't be unhoused by construction and
    the purchase path is dead (6169, Step 3), so an owned unit
    record is inserted for a genuinely unhoused family to prove
    the guard counts instead of moving it."""
    w, towns, origin, fams = _scenario()
    target = [f for f in fams if not f.office][0]
    w.housing.units["unit_l4_guard"] = HousingUnit(
        entity_id="unit_l4_guard", town=origin, spec="standard",
        status="owned", owner_family_id=target.entity_id)
    before = dict(w.l4_counters)
    w._l4_relocation_step()
    c = w.l4_counters
    assert c["blocked_owner"] - before["blocked_owner"] == 1
    assert target.town == origin and target.housing_status == "unhoused"
    assert all(r["family_id"] != target.entity_id
               for r in w.family_relocation_flow)


def test_one_move_per_family_per_day_and_second_day_settled():
    w, towns, origin, fams = _scenario()
    w._l4_relocation_step()
    rows = list(w.family_relocation_flow)
    assert len({(r["day"], r["family_id"]) for r in rows}) == len(rows)
    before = dict(w.l4_counters)
    w._l4_relocation_step()
    # Renting families aren't eligible again; only the office
    # holder is still unhoused, and it's blocked again.
    assert w.l4_counters["moves"] == before["moves"]
    assert w.l4_counters["blocked_office"] > before["blocked_office"]


def test_l4_off_skips_selection_whole():
    w, towns, origin, fams = _scenario()
    before = dict(w.l4_counters)
    w._l4_off = True
    w._l4_relocation_step()
    assert w.l4_counters == before
    assert all(f.housing_status == "unhoused" for f in fams)
    assert not w.family_relocation_flow


def test_housing_status_is_a_dataclass_field_that_pickles():
    """The field rides the family record itself, and a family
    whose pickle predates the field still reads through the
    getattr default every reader keeps."""
    w, towns, origin, fams = _scenario()
    w._l4_relocation_step()
    moved = [f for f in fams if f.housing_status == "renting"][0]
    clone = pickle.loads(pickle.dumps(moved))
    assert clone.housing_status == "renting" and clone.town == moved.town
    del clone.__dict__["housing_status"]  # old-pickle shape
    assert getattr(clone, "housing_status", "") == ""


def test_l4_state_survives_a_real_checkpoint_round_trip(tmp_path):
    """The brief's checkpoint round-trip, through save_checkpoint
    and load_checkpoint themselves, not a bare pickle.

    housing_status became a dataclass field with no
    FORMAT_VERSION bump, so two shapes have to load: a world
    saved after L4, where relocated families are renting at the
    destination and the office holder is still unhoused, and a
    family whose record predates the field. That second shape is
    made by deleting the field from one non-scenario family
    before the save, disclosed here; every reader keeps the
    getattr default, and the loaded world must run the live
    relocation step without moving or crashing on it.
    """
    from pathlib import Path

    from world_sim.checkpoint import (FORMAT_VERSION, load_checkpoint,
                                      metadata_for, save_checkpoint,
                                      verify_config)
    from world_sim.neutral_gen import CAPITAL_TOWN

    w, towns, origin, fams = _scenario()
    w._l4_relocation_step()
    office = [f for f in fams if f.office]
    movers = [f for f in fams if not f.office]
    assert office and movers
    # 6443 exact re-anchor: moves1 + blocked_by_cash1; the
    # insolvent mover stays unhoused at origin through the
    # checkpoint round-trip below.
    assert w.l4_counters["moves"] == 1
    assert w.l4_counters["blocked_by_cash"] == 1
    renting = [f for f in movers if f.housing_status == "renting"]
    stayed = [f for f in movers if f.housing_status == "unhoused"]
    assert len(renting) == 1 and renting[0].town != origin
    assert len(stayed) == 1 and stayed[0].town == origin
    assert all(f.housing_status == "unhoused" for f in office)

    scenario_ids = {f.entity_id for f in fams}
    legacy = sorted((f for f in w.housing.families.values()
                     if f.entity_id not in scenario_ids),
                    key=lambda f: f.entity_id)[0]
    expected = {f.entity_id: (f.town, f.housing_status, f.cash)
                for f in w.housing.families.values()}
    stocks = {t: _stock(w, t) for t in towns}
    counters = dict(w.l4_counters)
    flow = [dict(r) for r in w.family_relocation_flow]
    last_fare = dict(w.trans.last_fare)
    assert flow and last_fare, "round-trip would be vacuous"
    del legacy.__dict__["housing_status"]  # pre-L4 checkpoint shape

    info = save_checkpoint(
        tmp_path / "ckpt", w, {"timings": [(w.day, 0.01)]},
        seed=20261024, expansion_mode=w.expansion_mode,
        capital_town=CAPITAL_TOWN)
    assert info["day"] == w.day and info["size_bytes"] > 0
    meta = metadata_for(Path(info["path"]))
    assert meta["format_version"] == FORMAT_VERSION == 4
    verify_config(meta, seed=20261024,
                  expansion_mode=w.expansion_mode,
                  capital_town=CAPITAL_TOWN)
    loaded, harness, meta2 = load_checkpoint(Path(info["path"]))

    assert meta2 == meta
    assert harness["timings"] == [(w.day, 0.01)]
    assert loaded.day == w.day
    assert loaded.l4_counters == counters
    assert loaded.family_relocation_flow == flow
    assert loaded.l4_fare_total == w.l4_fare_total
    assert loaded.trans.last_fare == last_fare
    assert {t: _stock(loaded, t) for t in towns} == stocks
    assert set(loaded.housing.families) == set(expected)
    for entity_id, (town, status, cash) in expected.items():
        fam = loaded.housing.families[entity_id]
        assert fam.town == town and fam.cash == cash
        if entity_id == legacy.entity_id:
            assert "housing_status" not in fam.__dict__
            assert getattr(fam, "housing_status", "") == ""
        else:
            assert fam.housing_status == status
    for f in movers:
        fam = loaded.housing.families[f.entity_id]
        assert fam.housing_status == f.housing_status
        assert fam.town == f.town
    for f in office:
        fam = loaded.housing.families[f.entity_id]
        assert fam.housing_status == "unhoused" and fam.town == origin

    # Live readers on the loaded world: the old-shape family
    # isn't eligible, renting movers don't move again, and the
    # office holder is counted blocked once more.
    loaded._l4_relocation_step()
    assert loaded.l4_counters["moves"] == counters["moves"]
    assert loaded.l4_counters["blocked_office"] \
        == counters["blocked_office"] + len(office)
    assert loaded.housing.families[legacy.entity_id].town \
        == expected[legacy.entity_id][0]
