"""Border core tests (D8 step 11): FX directed signs, trader permits,
hold/release/confiscation, identities, Valdris-only inertness."""

import types

import pytest

from vespera.aldenmark_gen import generate_aldenmark_entry
from vespera.border_core import BorderCoreWorld, BorderShipment


def _two_country():
    return BorderCoreWorld(
        seed=20261024, countries=[generate_aldenmark_entry(20261024)])


def _one_country():
    return BorderCoreWorld(seed=20261024)


# ---------------------------------------------------------------- FX signs
def test_fx_sign_net_exports_lower_rate():
    """Directed sign test (design §6.2, REQUIRED before any run):
    Aldenmark net exports > 0 -> demand for marks rises -> mark
    appreciates -> R (marks per dollar) FALLS."""
    w = _two_country()
    w.day = 30
    cbw = w._central_bank()
    cbw.policy_rate_by_country = {"valdris": 0.05, "aldenmark": 0.05}
    w.settlements.append({
        "day": 25, "shipment": "x", "direction": ("aldenmark", "valdris"),
        "good": "metal", "qty": 5.0, "value_dollars": 100.0,
        "value_exporter_currency": 100.0})
    old = w.fx_rate[("valdris", "aldenmark")]
    w._update_fx()
    new = w.fx_rate[("valdris", "aldenmark")]
    assert new == pytest.approx(old - 0.02)  # flow_term 1.0, clamped


def test_fx_sign_net_imports_raise_rate():
    """Aldenmark net imports > 0 -> mark depreciates -> R RISES."""
    w = _two_country()
    w.day = 30
    cbw = w._central_bank()
    cbw.policy_rate_by_country = {"valdris": 0.05, "aldenmark": 0.05}
    w.settlements.append({
        "day": 25, "shipment": "x", "direction": ("valdris", "aldenmark"),
        "good": "metal", "qty": 5.0, "value_dollars": 100.0,
        "value_exporter_currency": 100.0})
    old = w.fx_rate[("valdris", "aldenmark")]
    w._update_fx()
    assert w.fx_rate[("valdris", "aldenmark")] == pytest.approx(old + 0.02)


def test_fx_sign_policy_gap_direction():
    """Aldenmark policy rate above Valdris's -> capital inflow ->
    mark appreciates -> R FALLS (the corrected sign: an earlier
    draft had +0.10 x rate_term, the wrong direction)."""
    w = _two_country()
    w.day = 30
    cbw = w._central_bank()
    cbw.policy_rate_by_country = {"valdris": 0.05, "aldenmark": 0.15}
    old = w.fx_rate[("valdris", "aldenmark")]
    w._update_fx()
    assert w.fx_rate[("valdris", "aldenmark")] == pytest.approx(old - 0.01)


def test_fx_lag_identity():
    """Published rate day = computed rate day - 1, no gaps."""
    w = _two_country()
    for _ in range(3):
        w.step()
    passed, gaps = w.validate()
    assert not any("fx" in g for g in gaps)
    ops = [e["operative_day"] for e in w.fx_history]
    assert ops == sorted(ops)
    assert ops == list(range(1, max(ops) + 1))


# ------------------------------------------------------------- permits
def test_trader_permit_unattributed_refused():
    """A trader permit with no exporting town is refused as
    unattributed (closes Decisions 10 for this path), never
    defaulted to Valdris."""
    w = _two_country()
    exporter = types.SimpleNamespace(entity_id="comp_x", name="X",
                                     workforce=10.0)
    assert w._trader_permit(exporter, "", "aldenmark", "metal", 100.0) is None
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
    small = w._trader_permit(comp, town, "aldenmark", "metal", 100.0)
    assert small is not None
    assert small.routing_level == "town"
    big = w._trader_permit(comp, town, "aldenmark", "tools", 10000.0)
    assert big is not None
    assert big.routing_level == "country"


# ------------------------------------------------------- hold / confiscate
def _world_with_crossing():
    w = _two_country()
    w._form_crossing("Harrowfield", "valdris", "Eastmarch", "aldenmark",
                     11.0)
    node = next(iter(w.crossings))
    return w, node


def _shipment(w, node, **over):
    reg = w._market()._registry()
    comp = next(iter(reg.companies.values()))
    base = dict(shipment_id="border_00001", good="metal", qty=5.0,
                origin="Harrowfield", dest="Eastmarch", crossing=node,
                exp_country="valdris", imp_country="aldenmark",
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
    before = crossing.customs_balance.get("aldenmark", 0.0)
    w._confiscate(s)
    assert s.status == "confiscated"
    # Cash identity: importer out == carrier net (0, no carrier) +
    # gov tax (0, no gross split... leg1 gross 10 split pays tax)
    # + customs (storage + fine). Fine = duty owed = 0 (tariff 0).
    assert crossing.customs_confiscated_value["aldenmark"] > 0
    # The goods value did NOT enter the cash balance.
    assert crossing.customs_balance["aldenmark"] == pytest.approx(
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
    passed, gaps = w.validate()
    assert passed and not gaps
    s.importer_paid_total += 1.0
    passed, gaps = w.validate()
    assert not passed and any("border_00001" in g for g in gaps)


def test_tariff_cooldown_audit():
    """Two tariff moves for one (country, good) within 90 days
    fail validate."""
    w = _two_country()
    w.tariff_moves.append({"day": 10, "country": "valdris",
                           "good": "metal"})
    w.tariff_moves.append({"day": 20, "country": "valdris",
                           "good": "metal"})
    passed, gaps = w.validate()
    assert not passed and any("cooldown" in g for g in gaps)


# ------------------------------------------------------------- inertness
def test_valdris_only_inert():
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
