"""BA3 household extension 6430: assignment paired, residual
payable, counters, permutation."""
from types import SimpleNamespace as NS
from world_sim.entity_purse import get_payables
from world_sim.household_cash import HouseholdCashLedger
from world_sim.households import Household, settle_waterfall

def _fam(fid, town, cash, members):
    return NS(entity_id=fid, town=town, cash=cash,
              members=[NS() for _ in range(members)])

def test_fund_assignment_members_weighted_paired():
    led = HouseholdCashLedger()
    f1, f2 = _fam("f1","T",0.0,1), _fam("f2","T",0.0,3)
    led._housing = NS(families={"f1":f1,"f2":f2})
    out = led.apply_fund_payment(day=1,town="T",kind="pension",
        desired=100.0,paid=100.0,recipients=4.0,
        fund_before=200.0,fund_after=100.0,payin=0.0)
    assert out["credited_total"] == 100.0
    assert f1.cash == 25.0 and f2.cash == 75.0
    assert led.ba3_remedy_counters["fund_routed"] == 100.0
    assert get_payables(led).rows == {}

def test_fund_residual_payable_no_claimant():
    led = HouseholdCashLedger()
    out = led.apply_fund_payment(day=1,town="T",kind="pension",
        desired=50.0,paid=0.0,recipients=5.0,
        fund_before=100.0,fund_after=100.0,payin=0.0)
    assert out["credited_total"] == 0.0
    row = get_payables(led).to_rows()[0]
    assert row["creditor_kind"] == "fund_claimant_unresolved"
    assert led.ba3_remedy_counters["fund_payable"] == 50.0

def test_bond_cash_desc_permutation_identical():
    plans = []
    for order in (0,1):
        led = HouseholdCashLedger()
        fa, fb = _fam("fa","T",10000.0,1), _fam("fb","T",5000.0,1)
        fams = [fa,fb] if order==0 else [fb,fa]
        led.attach_housing(NS(families={f.entity_id:f for f in fams}))
        plan = led.bond_payers(["T"], 6000.0)
        plans.append([(f.entity_id,a) for f,_t,a in plan])
        assert led.ba3_remedy_counters["bond_routed"] == 6000.0
        led.bond_payers(["T"], 20000.0)
        assert led.ba3_remedy_counters["bond_unfilled"] == 5000.0
        assert "bond_payable" not in led.ba3_remedy_counters
    assert plans[0] == plans[1] == [("fa",6000.0)]

def test_shadow_income_credited_waterfall():
    hh = [Household("hh1","T","renter",persons=4.0,cash=10.0)]
    rows = settle_waterfall(hh, {"hh1":25.0},
        {"hh1":[{"kind":"rent","due":6.0,"payee_id":"l1"}]}, day=1)
    assert hh[0].cash == 29.0
    assert [r for r in rows if r["kind"]=="income"][0]["paid"] == 25.0

def test_vehicle_repair_payable_unpaid_cash_unchanged():
    from world_sim.vehicles import VehiclesWorld
    w = VehiclesWorld.__new__(VehiclesWorld); w.day=1; w.cw=NS()
    fam = NS(entity_id="f1",town="T",cash=100.0,
             vehicle_maint_total=0.0,vehicle_repair_total=0.0)
    assert w._family_own_cost(fam,15.0,"vehicle_repair","v1")
    assert fam.cash == 100.0
    row = get_payables(w).to_rows()[0]
    assert row["paid"] == 0.0 and row["outstanding"] == 15.0
    assert w.ba3_remedy_counters["vehicle_own_cost_payable"] == 15.0
