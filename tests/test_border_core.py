"""Border core tests (D8 step 11): FX directed signs, trader permits,
hold/release/confiscation, identities, first-entry-only inertness."""
from world_sim.neutral_gen import (
    PRIMARY_COUNTRY_ID,
    SECOND_BORDER_TOWN,
    SECOND_COUNTRY_ID,
    TOWN_TIMBER,
)

import types

import pytest

from world_sim.country_registry import generate_second_entry
from world_sim.border_core import BorderCoreWorld, BorderShipment


def _two_country():
    return BorderCoreWorld(
        seed=20261024, countries=[generate_second_entry(20261024)])


def _one_country():
    return BorderCoreWorld(seed=20261024)


# ---------------------------------------------------------------- FX signs
def test_fx_sign_net_exports_lower_rate():
    """Directed sign test (design §6.2, REQUIRED before any run):
    the second entry net exports > 0 -> demand for marks rises -> mark
    appreciates -> R (marks per dollar) FALLS."""
    w = _two_country()
    w.day = 30
    cbw = w._central_bank()
    cbw.policy_rate_by_country = {PRIMARY_COUNTRY_ID: 0.05, SECOND_COUNTRY_ID: 0.05}
    w.settlements.append({
        "day": 25, "shipment": "x", "direction": (SECOND_COUNTRY_ID, PRIMARY_COUNTRY_ID),
        "good": "metal", "qty": 5.0, "value_dollars": 100.0,
        "value_exporter_currency": 100.0})
    old = w.fx_rate[(PRIMARY_COUNTRY_ID, SECOND_COUNTRY_ID)]
    w._update_fx()
    new = w.fx_rate[(PRIMARY_COUNTRY_ID, SECOND_COUNTRY_ID)]
    assert new == pytest.approx(old - 0.02)  # flow_term 1.0, clamped


def test_fx_sign_net_imports_raise_rate():
    """the second entry net imports > 0 -> mark depreciates -> R RISES."""
    w = _two_country()
    w.day = 30
    cbw = w._central_bank()
    cbw.policy_rate_by_country = {PRIMARY_COUNTRY_ID: 0.05, SECOND_COUNTRY_ID: 0.05}
    w.settlements.append({
        "day": 25, "shipment": "x", "direction": (PRIMARY_COUNTRY_ID, SECOND_COUNTRY_ID),
        "good": "metal", "qty": 5.0, "value_dollars": 100.0,
        "value_exporter_currency": 100.0})
    old = w.fx_rate[(PRIMARY_COUNTRY_ID, SECOND_COUNTRY_ID)]
    w._update_fx()
    assert w.fx_rate[(PRIMARY_COUNTRY_ID, SECOND_COUNTRY_ID)] == pytest.approx(old + 0.02)


def test_fx_sign_policy_gap_direction():
    """the second entry policy rate above the first entry's -> capital inflow ->
    mark appreciates -> R FALLS (the corrected sign: an earlier
    draft had +0.10 x rate_term, the wrong direction)."""
    w = _two_country()
    w.day = 30
    cbw = w._central_bank()
    cbw.policy_rate_by_country = {PRIMARY_COUNTRY_ID: 0.05, SECOND_COUNTRY_ID: 0.15}
    old = w.fx_rate[(PRIMARY_COUNTRY_ID, SECOND_COUNTRY_ID)]
    w._update_fx()
    assert w.fx_rate[(PRIMARY_COUNTRY_ID, SECOND_COUNTRY_ID)] == pytest.approx(old - 0.01)


def test_fx_lag_identity():
    """Published rate day = computed rate day - 1, no gaps."""
    w = _two_country()
    for _ in range(3):
        w.step()
    passed, checks, gaps = w.validate()
    assert not any("fx" in g for g in gaps)
    ops = [e["operative_day"] for e in w.fx_history]
    assert ops == sorted(ops)
    assert ops == list(range(1, max(ops) + 1))


# ------------------------------------------------------------- permits
def test_trader_permit_unattributed_refused():
    """A trader permit with no exporting town is refused as
    unattributed (closes Decisions 10 for this path), never
    defaulted to the first entry."""
    w = _two_country()
    exporter = types.SimpleNamespace(entity_id="comp_x", name="X",
                                     workforce=10.0)
    assert w._trader_permit(exporter, "", SECOND_COUNTRY_ID, "metal", 100.0) is None
    assert w.permit_refusals and w.permit_refusals[0]["reason"] == \
        "unattributed"


def test_trader_permit_routed_in_exporting_country():
    """An ordinary trader permit routes to the exporting town's
    council; a large (>$500) one routes to the country government."""
    w = _two_country()
    w.step()
    reg = w._market()._registry()
    comp = next(iter(reg.companies.values()))
    town = comp.town
    if not town or w._country_of_town(town) is None:
        pytest.skip("no town company in fixture world")
    small = w._trader_permit(comp, town, SECOND_COUNTRY_ID, "metal", 100.0)
    assert small is not None
    assert small.routing_level == "town"
    big = w._trader_permit(comp, town, SECOND_COUNTRY_ID, "tools", 10000.0)
    assert big is not None
    assert big.routing_level == "country"


# ------------------------------------------------------- hold / confiscate
def _world_with_crossing():
    w = _two_country()
    w._form_crossing(TOWN_TIMBER, PRIMARY_COUNTRY_ID, SECOND_BORDER_TOWN, SECOND_COUNTRY_ID,
                     11.0)
    node = next(iter(w.crossings))
    return w, node


def _shipment(w, node, **over):
    reg = w._market()._registry()
    comp = next(iter(reg.companies.values()))
    base = dict(shipment_id="border_00001", good="metal", qty=5.0,
                origin=TOWN_TIMBER, dest=SECOND_BORDER_TOWN, crossing=node,
                exp_country=PRIMARY_COUNTRY_ID, imp_country=SECOND_COUNTRY_ID,
                exporter_id=comp.entity_id, importer_id=comp.entity_id,
                kind="spot", status="held", staged_day=1,
                price_foreign=8.0, price_import=8.0, fx_rate=1.0,
                tariff_rate=0.0, leg1_gross=10.0)
    base.update(over)
    s = BorderShipment(**base)
    w.shipments[s.shipment_id] = s
    return s, comp


def test_held_release_on_payment():
    """A held shipment is released when the importer pays the
    corrected duty + storage accrued; duty paid at hold is never
    charged again at delivery."""
    w, node = _world_with_crossing()
    s, comp = _shipment(w, node, loaded_qty=5.0, declared_qty=4.0,
                        storage_accrued=3.0)
    comp.cash = 1000.0
    w._held[node] = [s.shipment_id]
    assert w._try_release_held(s) is True
    assert s.status == "staged"  # released to the leg-2 queue
    assert s.duty_paid_at_hold == pytest.approx(0.0)  # tariff 0
    assert s.storage_paid_at_hold == pytest.approx(3.0)
    assert comp.cash == pytest.approx(997.0)


def test_confiscation_after_grace():
    """After the 10-day grace, unreleased held goods are
    confiscated: the seizure value is a statistic, NOT cash
    (adding it to the balance would mint money)."""
    w, node = _world_with_crossing()
    s, comp = _shipment(w, node, loaded_qty=5.0, declared_qty=4.0,
                        held_days=11, storage_accrued=2.0)
    comp.cash = 1000.0
    crossing = w.crossings[node]
    before = crossing.customs_balance.get(SECOND_COUNTRY_ID, 0.0)
    w._confiscate(s)
    assert s.status == "confiscated"
    # Cash identity: importer out == carrier net (0, no carrier) +
    # gov tax (0, no gross split... leg1 gross 10 split pays tax)
    # + customs (storage + fine). Fine = duty owed = 0 (tariff 0).
    assert crossing.customs_confiscated_value[SECOND_COUNTRY_ID] > 0
    # The goods value did NOT enter the cash balance.
    assert crossing.customs_balance[SECOND_COUNTRY_ID] == pytest.approx(
        before + 2.0)
    assert w.seizures and w.seizures[0]["qty"] == 5.0


# ------------------------------------------------------------- identities
def test_per_shipment_identity_passes_and_fails():
    """A delivered shipment with consistent terms validates; a
    perturbed payment is caught."""
    w = _two_country()
    s, _comp = _shipment(w, "node_x", status="delivered",
                         delivered_qty=5.0, loaded_qty=5.0,
                         leg1_gross=10.0, leg2_gross=4.0,
                         duty_total=0.0, storage_total=0.0)
    s.fx_rate = 1.0
    s.price_foreign = 8.0
    s.importer_paid_total = 8.0 * 5.0 + 10.0 + 4.0
    passed, checks, gaps = w.validate()
    assert passed and not gaps
    s.importer_paid_total += 1.0
    passed, checks, gaps = w.validate()
    assert not passed and any("border_00001" in g for g in gaps)


def test_tariff_cooldown_audit():
    """Two tariff moves for one (country, good) within 90 days
    fail validate."""
    w = _two_country()
    w.tariff_moves.append({"day": 10, "country": PRIMARY_COUNTRY_ID,
                           "good": "metal"})
    w.tariff_moves.append({"day": 20, "country": PRIMARY_COUNTRY_ID,
                           "good": "metal"})
    passed, checks, gaps = w.validate()
    assert not passed and any("cooldown" in g for g in gaps)


# ------------------------------------------------------------- inertness
def test_first_entry_only_inert():
    """With one country: no pairs, no scan records, no crossings,
    no FX moves, empty published queues."""
    w = _one_country()
    for _ in range(3):
        w.step()
    assert w.scan_log == []
    assert w.crossings == {}
    assert w.shipments == {}
    assert w.fx_history == []
    assert w.cw.border_shipments_next == []


# ------------------------------------------- stored-rate settlement (FX fix)
def _settlement_world():
    """Two-country world, one staged spot shipment, 10% tariff,
    locked at the pre-drift operative rate."""
    w, node = _world_with_crossing()
    locked = w.fx_rate[(PRIMARY_COUNTRY_ID, SECOND_COUNTRY_ID)]
    s, comp = _shipment(w, node, status="staged", loaded_qty=5.0,
                        declared_qty=5.0, leg1_gross=10.0, leg2_gross=4.0,
                        tariff_rate=0.1, fx_rate=locked)
    comp.cash = 10000.0
    return w, node, s, comp


def _drift_rate(w):
    """Drive the stored pair rate up 0.02 via the world's own
    _update_fx, mirroring test_fx_sign_net_imports_raise_rate.
    Day 1 keeps the FX lag identity contiguous (operative days 1, 2)."""
    w.day = 1
    cbw = w._central_bank()
    cbw.policy_rate_by_country = {PRIMARY_COUNTRY_ID: 0.05, SECOND_COUNTRY_ID: 0.05}
    w.settlements.append({
        "day": 0, "shipment": "x", "direction": (PRIMARY_COUNTRY_ID, SECOND_COUNTRY_ID),
        "good": "metal", "qty": 5.0, "value_dollars": 100.0,
        "value_exporter_currency": 100.0})
    old = w.fx_rate[(PRIMARY_COUNTRY_ID, SECOND_COUNTRY_ID)]
    w._update_fx()
    new = w.fx_rate[(PRIMARY_COUNTRY_ID, SECOND_COUNTRY_ID)]
    assert new == pytest.approx(old + 0.02)
    return old, new


def test_settlement_uses_stored_rate_across_drift():
    """Settlement after a rate drift uses the scan-locked rate:
    the per-shipment identity is exact, with no gap."""
    w, node, s, comp = _settlement_world()
    locked = s.fx_rate
    _old, live = _drift_rate(w)
    assert live != locked
    w._settle_and_deliver(s)
    assert s.status == "delivered"
    delivered = 5.0
    expect_duty = 0.1 * 8.0 * locked * delivered
    assert s.duty_total == pytest.approx(expect_duty)
    expect_paid = 8.0 * locked * delivered + expect_duty \
        + (10.0 * locked + 4.0)
    assert s.importer_paid_total == pytest.approx(expect_paid)
    passed, checks, gaps = w.validate()
    assert passed and not gaps


def test_locked_rate_never_overwritten():
    """Rescan, drift, and settlement never rewrite the locked
    rate stored at staging."""
    w, node, s, comp = _settlement_world()
    locked = s.fx_rate
    _drift_rate(w)
    w._scan()
    assert s.fx_rate == locked
    w._settle_and_deliver(s)
    assert s.fx_rate == locked


def test_audit_field_records_live_rate_without_affecting_validation():
    """The audit field records the live rate at settlement and
    validate() never reads it."""
    w, node, s, comp = _settlement_world()
    assert s.fx_rate_live_at_settlement == 0.0  # default: never settled
    _old, live = _drift_rate(w)
    w._settle_and_deliver(s)
    assert s.fx_rate_live_at_settlement == pytest.approx(live)
    passed, checks, gaps = w.validate()
    assert passed and not gaps
    s.fx_rate_live_at_settlement = 0.0
    passed, checks, gaps = w.validate()
    assert passed and not gaps


def test_fx_rate_survives_pickle_and_checkpoint_round_trip(tmp_path):
    """fx_rate (and the audit field) survive a pickle round-trip
    and a real checkpoint save/load bit-for-bit."""
    import pickle
    import struct

    from world_sim.checkpoint import load_checkpoint, save_checkpoint

    w, node, s, comp = _settlement_world()
    _drift_rate(w)
    w._settle_and_deliver(s)
    s2 = pickle.loads(pickle.dumps(s))
    assert struct.pack(">d", s2.fx_rate) == struct.pack(">d", s.fx_rate)
    assert struct.pack(">d", s2.fx_rate_live_at_settlement) == \
        struct.pack(">d", s.fx_rate_live_at_settlement)
    saved = save_checkpoint(tmp_path, w, {})
    world2, _harness, _meta = load_checkpoint(saved["path"])
    s3 = world2.shipments[s.shipment_id]
    assert struct.pack(">d", s3.fx_rate) == struct.pack(">d", s.fx_rate)
    assert struct.pack(">d", s3.fx_rate_live_at_settlement) == \
        struct.pack(">d", s.fx_rate_live_at_settlement)


# ------------------------------------------- totals + validate arity
def test_validate_returns_three_tuple():
    """Schema MISMATCH 1: validate() returns (passed, checks,
    gaps), the 3-tuple every other world returns."""
    w = _two_country()
    for _ in range(3):
        w.step()
    out = w.validate()
    assert len(out) == 3
    passed, checks, gaps = out
    assert isinstance(passed, bool)
    assert isinstance(checks, list)
    assert all(isinstance(c, str) for c in checks)
    assert isinstance(gaps, list)
    assert passed == (len(gaps) == 0)


def test_totals_shape_and_values():
    """Schema MISSING 1: totals() merges base (leg) totals and
    adds border aggregates over existing record fields only."""
    w = _two_country()
    for _ in range(3):
        w.step()
    t = w.totals()
    assert isinstance(t, dict)
    assert all(isinstance(t[k], float)
               for k in t if k.startswith("cb_"))
    # Base merge: leg totals keys survive unchanged.
    base = w.base.totals()
    for k, v in base.items():
        assert t[k] == v
    # Required border aggregates.
    assert t["cb_shipments"] == float(len(w.shipments))
    statuses = sorted({s.status for s in w.shipments.values()})
    assert sum(t[f"cb_shipments_{s}"] for s in statuses) \
        == t["cb_shipments"]
    assert t["cb_delivered_qty"] == pytest.approx(sum(
        s.delivered_qty for s in w.shipments.values()))
    assert t["cb_duty_total"] == pytest.approx(sum(
        s.duty_total for s in w.shipments.values()))
    assert t["cb_storage_total"] == pytest.approx(sum(
        s.storage_total for s in w.shipments.values()))
    assert t["cb_importer_paid_total"] == pytest.approx(sum(
        s.importer_paid_total for s in w.shipments.values()))
    assert t["cb_customs_in"] == pytest.approx(sum(
        v for c in w.crossings.values() for v in c.customs_in.values()))
    assert t["cb_customs_out"] == pytest.approx(sum(
        v for c in w.crossings.values() for v in c.customs_out.values()))
    assert t["cb_customs_duties"] == pytest.approx(sum(
        v for c in w.crossings.values() for v in c.customs_duties.values()))
    assert t["cb_customs_storage"] == pytest.approx(sum(
        v for c in w.crossings.values() for v in c.customs_storage.values()))
    assert t["cb_crossings"] == float(len(w.crossings))
    assert t["cb_permits"] == float(len(w.permits))
    assert t["cb_tariff_moves"] == float(len(w.tariff_moves))
    assert t["cb_seed_out_total"] == pytest.approx(w.cb_seed_out_total)
    assert t["cb_seed_in_total"] == pytest.approx(w.cb_seed_in_total)

    # Nonzero path: a crossing world with one delivered and one
    # held shipment; per-status keys appear and sums are exact.
    w2, node = _world_with_crossing()
    s1, _c1 = _shipment(w2, node, status="delivered",
                        delivered_qty=5.0, loaded_qty=5.0,
                        leg1_gross=10.0, leg2_gross=4.0,
                        duty_total=2.0, storage_total=1.0,
                        importer_paid_total=57.0)
    s1.fx_rate = 1.0
    s1.price_foreign = 8.0
    _s2, _c2 = _shipment(w2, node, shipment_id="border_00002",
                         status="held", delivered_qty=0.0,
                         duty_total=0.5, storage_total=0.25,
                         importer_paid_total=0.0)
    t2 = w2.totals()
    assert t2["cb_shipments"] == 2.0
    assert t2["cb_shipments_delivered"] == 1.0
    assert t2["cb_shipments_held"] == 1.0
    assert t2["cb_delivered_qty"] == pytest.approx(5.0)
    assert t2["cb_duty_total"] == pytest.approx(2.5)
    assert t2["cb_storage_total"] == pytest.approx(1.25)
    assert t2["cb_importer_paid_total"] == pytest.approx(57.0)
    assert t2["cb_crossings"] == 1.0


def test_totals_empty_world():
    """Fresh one-country world: zero border aggregates, leg
    totals still merged."""
    w = _one_country()
    t = w.totals()
    assert t["cb_shipments"] == 0.0
    assert t["cb_delivered_qty"] == 0.0
    assert t["cb_duty_total"] == 0.0
    assert t["cb_storage_total"] == 0.0
    assert t["cb_importer_paid_total"] == 0.0
    assert t["cb_customs_in"] == 0.0
    assert t["cb_customs_out"] == 0.0
    assert t["cb_customs_duties"] == 0.0
    assert t["cb_customs_storage"] == 0.0
    assert t["cb_crossings"] == 0.0
    assert "shipments" in t  # leg totals merged




# ---------------------------------------------------------------- TC5: border double-draw guard
# Panel #1 (register 4557-4561) ruled AUTHORIZE: _stage must write
# staged_flow so the next scan cell sees the reduced surplus.
# The zero-event two-country harness stages nothing on any tree
# (75/150/360d parent runs: 0 shipments; crossings never form), so
# these tests drive the real _scan/_stage path on the two-country
# world with a forced crossing (the established pattern from
# test_border_stage_registry.py) and measure the guard there.
# Town names are seed-generated, so exporter/importer towns are read
# off the live world, never the module constants.

def _tc5_priced():
    return {"landed_unit": 10.0, "p_exp": 9.0, "p_imp": 11.0,
            "rate": 1.0, "tariff_rate": 0.05, "freight_imp": 2.0,
            "delay_unit": 1.0, "duty_unit": 0.45,
            "importer_pass": True, "exporter_pass": True}


def _tc5_world(monkeypatch, seed=20261024, cap=60.0):
    """Two-country world, forced crossing, stubbed spread/companies.

    Spread is stubbed to pass so the staging path is reachable: the
    live spread never passes on the zero-event harness (importer
    clearing price never exceeds landed cost), which is why the
    harness stages nothing. The stub changes no staging/guard logic.
    Returns (world, exporter town, importer towns).
    """
    w = BorderCoreWorld(
        seed=seed, countries=[generate_second_entry(seed)])
    exp_towns = [t for t in w._market_towns()
                 if w._country_of_town(t) == PRIMARY_COUNTRY_ID]
    # The second country id is seed-generated (kelhart at 20261024,
    # wenmont at 20261025) — read it off the live world, never the
    # module constant.
    second_c = next(c for c in w._countries()
                    if c != PRIMARY_COUNTRY_ID)
    imp_towns = [t for t in w._market_towns()
                 if w._country_of_town(t) == second_c]
    exp_town = exp_towns[0]
    w._form_crossing(exp_town, PRIMARY_COUNTRY_ID,
                     imp_towns[1], second_c, 11.0)
    exporter = types.SimpleNamespace(entity_id="comp_exp")
    importer = types.SimpleNamespace(entity_id="comp_imp")
    permit = types.SimpleNamespace(decision="approved")
    monkeypatch.setattr(w.base, "_fleet_cap", lambda: cap)
    monkeypatch.setattr(w, "_exporter_company",
                        lambda town, good: exporter)
    monkeypatch.setattr(w, "_importer_company",
                        lambda town, good: (importer, "distributor"))
    monkeypatch.setattr(w, "_trader_permit", lambda *a, **k: permit)
    monkeypatch.setattr(w, "_spread_test",
                        lambda *a, **k: dict(_tc5_priced()))
    return w, exp_town, imp_towns


def _tc5_day_records(w, exp_town, imp_towns, day,
                     unsold=100.0, backlog=100.0):
    """One day of market records: exporter lumber unsold, importer
    lumber backlog. Sets both world days so _scan/_unsold_remaining
    agree on the day."""
    from world_sim.market import MarketDayRecord
    w.day = day
    w.base.day = day
    market = w._market()
    market.day_records.append(MarketDayRecord(
        day=day, town=exp_town, good="lumber",
        unsold_flow=unsold, backlog_close=0.0))
    for imp in imp_towns:
        market.day_records.append(MarketDayRecord(
            day=day, town=imp, good="lumber",
            unsold_flow=0.0, backlog_close=backlog))


def test_tc5_second_cell_sees_reduced_surplus(monkeypatch):
    """Settling check, single day: two importer towns, one
    (town, good, day). Pre-fix cell 2 logs surplus 100.0 and stages
    60 more (total 120 > unsold 100); post-fix cell 2 logs 40.0 and
    total staged == unsold_flow exactly."""
    w, exp_town, imp_towns = _tc5_world(monkeypatch)
    assert len(imp_towns) >= 2
    _tc5_day_records(w, exp_town, imp_towns, 1)
    w._scan()
    cells = [e for e in w.scan_log if e["good"] == "lumber"
             and e["exp_town"] == exp_town]
    staged = [e for e in cells
              if str(e["outcome"]).startswith("staged:")]
    assert len(staged) == 2
    assert [e["surplus"] for e in cells] == [100.0, 40.0]
    assert w.base.staged_flow[(exp_town, "lumber", 1)] == 100.0
    assert w.base._unsold_remaining(exp_town, "lumber") == 0.0
    assert sum(s.qty for s in w.shipments.values()) == 100.0
    pair = next(iter(w.formation_demand))
    assert w.formation_demand[pair][1] == 40.0
    assert w.formation_demand[pair][1] <= 100.0
    passed, _checks, gaps = w.validate()
    assert passed and not gaps


def test_tc5_no_write_on_failed_stage(monkeypatch):
    """A permit-refused cell writes no staged_flow: the write sits
    strictly after the last early return in _stage."""
    w, exp_town, imp_towns = _tc5_world(monkeypatch)
    _tc5_day_records(w, exp_town, imp_towns, 1)
    refused = types.SimpleNamespace(decision="denied")
    monkeypatch.setattr(w, "_trader_permit", lambda *a, **k: refused)
    w._scan()
    assert w.base.staged_flow.get((exp_town, "lumber", 1), 0.0) == 0.0
    assert len(w.shipments) == 0


@pytest.mark.parametrize("seed", [20261024, 20261025])
def test_tc5_ten_day_driven_run(monkeypatch, seed):
    """B2/B3 measurement on the driven two-country scenario: 10 days,
    each day two importer towns, cap 60, unsold 100. First-staged qty
    60.0 per seed (cap-bound) -> B2 floor 0.5 x 60.0 = 30.0. Volume
    1000 over 10 days, every day staged, every (town, good, day)
    total <= unsold_flow."""
    w, exp_town, imp_towns = _tc5_world(monkeypatch, seed=seed)
    first_qty = None
    days_staged = 0
    total = 0.0
    for day in range(1, 11):
        _tc5_day_records(w, exp_town, imp_towns, day)
        before = len(w.shipments)
        w._scan()
        new = [s for s in list(w.shipments.values())[before:]]
        assert len(new) == 2
        if first_qty is None:
            first_qty = new[0].qty
        day_total = sum(s.qty for s in new)
        assert day_total == 100.0
        assert w.base.staged_flow[(exp_town, "lumber", day)] == 100.0
        total += day_total
        days_staged += 1
    assert first_qty == 60.0
    assert total == 1000.0
    assert days_staged == 10
    passed, _checks, gaps = w.validate()
    assert passed and not gaps

def test_tension_decay_on_empty_window():
    """GP-A re-rule Q3: an empty 7-day window decays the level
    geometrically (retention 0.9/day) instead of latching it
    forever. No events exist in this fresh two-country world, so
    both ordered dyads take the decay branch."""
    from world_sim.border_core import TENSION_RETENTION
    w = _two_country()
    w.day = 10
    w._ensure_tension_state()
    pair = w._ordered_pairs()[0]
    w.tension_levels[pair] = 1.0
    w._step_tension()
    assert w.tension_levels[pair] == pytest.approx(TENSION_RETENTION)
    w._step_tension()
    assert w.tension_levels[pair] == pytest.approx(TENSION_RETENTION ** 2)
    recs = [r for r in w.tension_records if r.pair == pair]
    assert len(recs) == 2
    assert all(r.news_grievance == 0.0 for r in recs)


# ---------------------------------------------------------------- GP14
def test_gp14_no_sanction_second_entry_tariffs_stay_zero():
    """GP14/Q2 (no-op case): with no sanctions, _move_tariffs leaves
    the second-entry importer's tariffs at 0 — it has no factions,
    so the normal path never moves its rates."""
    w = _two_country()
    w._move_tariffs()
    raised = {k: v for k, v in w.tariffs.items()
              if k[0] == SECOND_COUNTRY_ID}
    assert raised == {}


def test_gp14_active_sanction_forces_second_entry_tariffs():
    """GP14/Q2: an active sanction by the second-entry importer
    forces its tariffs up one step on every good, logged with the
    sanction's content id."""
    from world_sim.governments import DyadicSanctionRecord
    w = _two_country()
    govw = w.base._find_obj("GovernmentsWorld")
    govw.sanctions.append(DyadicSanctionRecord(
        dyad=(SECOND_COUNTRY_ID, PRIMARY_COUNTRY_ID), day=0,
        sender_cost=60.0, target_cost=50.0,
        terms={"stake_share": 0.5, "side_payment": 0.0,
               "tariff_up": 7.0},
        compliance_condition="tariff_up", broken_days=7,
        status="active", sender_actor=SECOND_COUNTRY_ID,
        content_id="sanction:0:x:y:1",
        provenance="GovernmentsWorld:x:0"))
    w._move_tariffs()
    raised = {k: v for k, v in w.tariffs.items()
              if k[0] == SECOND_COUNTRY_ID}
    assert len(raised) == 9
    assert set(raised.values()) == {0.05}
    marked = [m for m in w.tariff_moves if m.get("sanction")]
    assert len(marked) == 9
    assert all(m["sanction"] == "sanction:0:x:y:1" for m in marked)
