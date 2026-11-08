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
