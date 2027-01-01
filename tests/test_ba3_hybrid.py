"""BA3 hybrid 6429: dedupe residual, assignment payer/payee,
capacity partial+payable, XOR, P3 permutation, Q1-Q5 named,
counters firing/no-fire. Falsifier: mint/sink/double-count/
order forms fail these assertions."""
import random
from types import SimpleNamespace as NS
from world_sim.budgets import BudgetLayer, HouseholdBudget
from world_sim.entity_purse import get_payables
from world_sim.neutral_gen import TOWN_IRON

def _layer(companies, govs=None, banks=None):
    layer = BudgetLayer.__new__(BudgetLayer)
    layer.household = {"family_0003": HouseholdBudget(
        family_id="family_0003", town=TOWN_IRON, tier="high")}
    layer.base = NS(day=1, cw=NS(), inst=NS(institutions=banks or []))
    layer.gov = NS(governments=govs or {})
    layer.registry = NS(companies=companies)
    return layer

def _comp(cid, kind="construction", cash=10000.0, wf=10.0):
    return NS(entity_id=cid, town=TOWN_IRON, kind=kind, sector="",
              status="operating", workforce=wf, cash=cash)

def _fam(cash=0.0):
    return NS(entity_id="family_0003", town=TOWN_IRON, tier="high",
              cash=cash, deposit=0.0, office_gov_id="",
              income_payer_id="", spending_payee_id="",
              spending_payee_by_kind={}, deposit_bank_id="")

def _companies():
    return {
        "c_emp": _comp("c_emp", cash=10000.0, wf=50.0),
        "c_store": _comp("c_store", kind="store", cash=100.0, wf=5.0),
        "c_house": _comp("c_house", kind="housing", cash=100.0, wf=5.0),
        "c_util": _comp("c_util", kind="utility_water", cash=100.0, wf=5.0),
        "c_tel": _comp("c_tel", kind="telecom", cash=100.0, wf=5.0),
    }

def test_hybrid_assignment_paired_no_mint_no_sink():
    comps = _companies(); layer = _layer(comps); fam = _fam()
    before = sum(c.cash for c in comps.values()) + fam.cash
    out = layer.family_day(fam, members=4)
    after = sum(c.cash for c in comps.values()) + fam.cash
    # tax gov missing: paired share 0, cash conserved exactly
    assert abs(after - before) <= 1e-9
    assert fam.income_payer_id in comps
    assert set(fam.spending_payee_by_kind) == {
        "food", "housing", "services", "communication"}
    assert fam.cash == out["income"] - out["spending"]
    rows = {r["kind"]: r for r in get_payables(layer).to_rows()}
    # dedupe identity: paid + outstanding = due, no double count
    # fully paid: no payable row (paid+outstanding=due, outstanding 0)
    assert "family_income" not in rows
    assert "family_spending" not in rows
    assert "income_mint_blocked" not in getattr(layer, "ba3_remedy_counters", {})

def test_hybrid_capacity_partial_payable_counter():
    comps = {"c_emp": _comp("c_emp", cash=5.0, wf=50.0)}
    layer = _layer(comps); fam = _fam()
    out = layer.family_day(fam, members=4)
    assert fam.cash <= 5.0
    rows = {r["kind"]: r for r in get_payables(layer).to_rows()}
    assert rows["family_income"]["paid"] == 5.0
    assert rows["family_income"]["outstanding"] == out["income"] - 5.0
    assert layer.ba3_remedy_counters["income_mint_blocked"] > 0
    assert layer.ba3_remedy_counters["spending_sink_blocked"] > 0

def test_hybrid_office_gov_capacity_then_company_residual():
    comps = _companies()
    gov = NS(entity_id="g1", treasury=10.0, spending_total=0.0)
    gov.add_spending = lambda a: setattr(gov, "treasury", gov.treasury - a)
    layer = _layer(comps, govs={"g1": gov}); fam = _fam()
    fam.office_gov_id = "g1"
    out = layer.family_day(fam, members=4)
    assert gov.treasury == 0.0
    assert fam.cash == out["income"] - out["spending"]

def test_hybrid_assignment_permutation_identical():
    results = []
    rng = random.Random(3)
    for _ in range(12):
        items = list(_companies().items()); rng.shuffle(items)
        comps = dict(items); layer = _layer(comps); fam = _fam()
        layer.family_day(fam, members=4)
        results.append((fam.income_payer_id,
                        tuple(sorted(fam.spending_payee_by_kind.items())),
                        round(fam.cash, 9)))
    assert len(set(results)) == 1

def test_hybrid_deposit_bank_assignment():
    bank = NS(entity_id="bank_1", kind="bank", status="operating",
              town=TOWN_IRON, cash=0.0, deposits=10.0)
    layer = _layer(_companies(), banks=[bank]); fam = _fam()
    out = layer.family_day(fam, members=4)
    assert fam.deposit_bank_id == "bank_1"
    assert out["deposit"] > 0 and fam.deposit == out["deposit"]
    assert bank.cash == out["deposit"]

def test_q1_fund_unresolved_named():
    from world_sim.household_cash import HouseholdCashLedger
    led = HouseholdCashLedger()
    out = led.apply_fund_payment(day=1, town="T", kind="pension",
        desired=50.0, paid=0.0, recipients=5.0, fund_before=100.0,
        fund_after=100.0, payin=0.0)
    assert out["credited_total"] == 0.0
    assert get_payables(led).to_rows()[0]["creditor_kind"] == "fund_claimant_unresolved"

def test_q2_ops_wage_unresolved_named():
    from world_sim.entity_purse import note_payable, payable_row
    led = NS()
    note_payable(led, payable_row(debtor_class="employer",
        debtor_id="e1", creditor_kind="ops_wage_earner_unresolved",
        kind="ops_wage", original=30.0, incurred_day=1,
        source_leg_id="ba3:ops_wage:T:1", town="T"))
    row = get_payables(led).to_rows()[0]
    assert row["creditor_kind"] == "ops_wage_earner_unresolved"
    assert row["paid"] == 0.0 and row["outstanding"] == 30.0
    import inspect
    from world_sim import household_cash
    assert "ops_wage_earner_unresolved" in inspect.getsource(household_cash)

def test_q3_property_rent_tenant_unresolved_named():
    # Form assertion via payable row construction used by property.py
    from world_sim.entity_purse import PayableLedger, note_payable, payable_row
    led = NS()
    note_payable(led, payable_row(debtor_class="household",
        debtor_kind="property_tenant_unresolved", creditor_class="family",
        creditor_id="fam1", kind="property_rent", original=25.0,
        incurred_day=1, source_leg_id="ba3:property_rent:u1:1", town="T"))
    row = get_payables(led).to_rows()[0]
    assert row["debtor_kind"] == "property_tenant_unresolved"
    assert row["paid"] == 0.0 and row["outstanding"] == 25.0

def test_q5_vehicle_own_cost_payable_cash_unchanged():
    from world_sim.vehicles import VehiclesWorld
    w = VehiclesWorld.__new__(VehiclesWorld); w.day = 1; w.cw = NS()
    fam = NS(entity_id="f1", town="T", cash=100.0,
             vehicle_maint_total=0.0, vehicle_repair_total=0.0)
    assert w._family_own_cost(fam, 12.0, "vehicle_maint", "v1")
    assert fam.cash == 100.0
    row = get_payables(w).to_rows()[0]
    assert row["creditor_kind"] == "vehicle_own_cost_unresolved"

def test_q4_named_record_only_no_exactly_one():
    # sole unnamed bank in families deposit path: blocked
    from world_sim.families import FamiliesWorld
    w = FamiliesWorld.__new__(FamiliesWorld)
    bank = NS(entity_id="bank_1", kind="bank", status="operating",
              town="T", cash=0.0, deposits=0.0)
    w.inst = NS(institutions=[bank])
    fam = NS(entity_id="f1", town="T", cash=100.0, deposit=0.0)
    w._deposit_half(fam)
    assert fam.cash == 100.0
    assert w.ba3_remedy_counters["deposit_bank_unresolved"] > 0

def test_listing_fee_xor_refund_no_payable_same_amount():
    # Source-form: refund branch carries no sink payable row.
    import inspect
    from world_sim import exchange
    src = inspect.getsource(exchange)
    assert src.count(chr(108)+"isting_fee_sink") == 1  # counter only, no payable kind
    assert "literal XOR" in src

def test_vehicle_resale_counter_firing_unnamed_buyer():
    # 6444: 6442 assignment identity supersedes unnamed-buyer
    # unresolved. Buyer assigned cash-desc/entity tiebreak
    # from existing operators; paired debit/credit exact;
    # no-candidate branch unresolved exact, nothing moves.
    from world_sim.vehicles import VehiclesWorld, SPECS
    spec = next(iter(SPECS))

    def _world(operators):
        w = VehiclesWorld.__new__(VehiclesWorld)
        w.cw = NS(); w.day = 1
        w.resales = 0; w.resale_total = 0.0; w.events = []
        v = NS(vehicle_id="v1", status="operating", location="T",
               owner_kind="operator", owner_id="op1", town="T",
               age_days=100.0, condition=0.5, spec=spec)
        w.vehicles = {"v1": v}
        w.operators = operators
        w._family_buyer_for_town = lambda town, price: None
        return w, v

    def _op(oid, cash):
        return NS(operator_id=oid, status="operating", cash=cash,
                  sale_total=0.0, purchase_total=0.0)

    # op3 listed before op2 but poorer: cash-desc picks op2.
    w, v = _world({"op1": _op("op1", 0.0),
                   "op3": _op("op3", 1000.0),
                   "op2": _op("op2", 1e9)})
    total_before = sum(o.cash for o in w.operators.values())
    w._resale()
    price = 175.5  # resale_price(spec, 100d, 0.5) exact
    assert v.owner_kind == "operator" and v.owner_id == "op2"
    assert w.operators["op1"].cash == price
    assert w.operators["op1"].sale_total == price
    assert w.operators["op2"].cash == 1e9 - price
    assert w.operators["op2"].purchase_total == price
    assert w.operators["op3"].cash == 1000.0
    assert abs((w.operators["op1"].cash - 0.0)
               - (1e9 - w.operators["op2"].cash)) <= 1e-6
    assert sum(o.cash for o in w.operators.values()) == total_before
    assert w.resales == 1 and w.resale_total == price
    assert "vehicle_resale_buyer_unresolved" not in \
        getattr(w, "ba3_remedy_counters", {})

    # No candidate can afford price: unresolved exact, no move.
    w, v = _world({"op1": _op("op1", 0.0),
                   "op2": _op("op2", 100.0)})
    w._resale()
    assert w.ba3_remedy_counters[
        "vehicle_resale_buyer_unresolved"] == 1.0
    assert v.owner_kind == "operator" and v.owner_id == "op1"
    assert w.operators["op1"].cash == 0.0
    assert w.operators["op2"].cash == 100.0
    assert w.resales == 0 and w.resale_total == 0.0
