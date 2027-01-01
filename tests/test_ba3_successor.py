"""BA3 successor (6426/6427): named-record only, residual
sinks, counters, order proof, relocation de novo.
Behavioral falsifier: each test fails on mint/sink/order/
double-count form, passes successor. Ceiling entity-class."""
import pickle, random
from types import SimpleNamespace as NS

from world_sim.entity_purse import allocate, get_payables


def test_order_proof_allocate_permutations_scarcity_tie():
    base = [("a", 3.0), ("b", 1.0), ("c", 1.0), ("d", 2.0)]
    want = allocate(100.0, base)
    rng = random.Random(7)
    for _ in range(12):
        items = base[:]; rng.shuffle(items)
        assert allocate(100.0, items) == want
    assert allocate(100.0, list(reversed(base))) == want
    assert abs(sum(want.values()) - 100.0) <= 1e-9
    # scarcity/tie: equal weights identical shares any order
    tie = allocate(10.0, [("x", 1.0), ("y", 1.0)])
    assert tie == allocate(10.0, [("y", 1.0), ("x", 1.0)])
    assert allocate(10.0, [("x", 0.0)]) == {}


def test_budget_tax_sink_cash_unchanged_and_named_legs():
    from world_sim.budgets import BudgetLayer, HouseholdBudget
    from world_sim.neutral_gen import TOWN_IRON
    layer = BudgetLayer.__new__(BudgetLayer)
    layer.household = {"f1": HouseholdBudget(
        family_id="f1", town=TOWN_IRON, tier="medium")}
    layer.base = NS(day=1, cw=NS(), inst=NS(institutions=[]))
    layer.gov = NS(governments={})
    payer = NS(entity_id="p1", cash=1000.0)
    payee = NS(entity_id="s1", cash=0.0)
    layer.registry = NS(companies={"p1": payer, "s1": payee})
    fam = NS(entity_id="f1", town=TOWN_IRON, tier="medium",
             cash=100.0, deposit=0.0, income_payer_id="p1",
             spending_payee_id="s1")
    out = layer.family_day(fam, members=2)
    # named income credited paired, named spending debited
    # paired, tax gov missing -> cash unchanged for tax leg
    assert payer.cash == 1000.0 - out["income"]
    assert payee.cash == out["spending"]
    assert fam.cash == 100.0 + out["income"] - out["spending"]
    assert layer.ba3_remedy_counters["tax_sink_blocked"] > 0
    # no-fire: named legs fully paid, no mint/sink counters
    assert "income_mint_blocked" not in layer.ba3_remedy_counters
    assert "spending_sink_blocked" not in layer.ba3_remedy_counters


def test_deposit_bank_unresolved_counter_no_fire_named():
    from world_sim.families import FamiliesWorld
    w = FamiliesWorld.__new__(FamiliesWorld)
    bank = NS(entity_id="bank_1", kind="bank",
              status="operating", town="T", cash=0.0,
              deposits=0.0)
    w.inst = NS(institutions=[bank])
    fam = NS(entity_id="f1", town="T", cash=100.0, deposit=0.0)
    w._deposit_half(fam)
    assert fam.cash == 100.0  # sole-unnamed never selected
    assert w.ba3_remedy_counters["deposit_bank_unresolved"] > 0
    fam.deposit_bank_id = "bank_1"
    w._deposit_half(fam)
    assert fam.cash == 50.0 and fam.deposit == 50.0


def _relocation_world(fam, carriers):
    from world_sim.expansion import ExpansionWorld
    w = ExpansionWorld.__new__(ExpansionWorld)
    w.day = 3
    w._union_towns = lambda: ["Origin", "Dest"]
    w.housing = NS(
        families={fam.entity_id: fam},
        stocks={"Origin": NS(vacant=0.0), "Dest": NS(vacant=5.0)},
        _family_unit=lambda fid: None,
        _assign_rental=lambda f: setattr(
            f, "housing_status", "renting"))
    w.trans = NS(companies=carriers, last_fare={
        (c.company_id, "Origin", "Dest"): 10.0 for c in carriers})
    w.registry = NS(companies={
        c.company_id: NS(entity_id=c.company_id, cash=0.0,
                         revenue_total=0.0) for c in carriers})
    return w


def _carrier(cid):
    return NS(company_id=cid, town="Origin", status="operating",
              revenue_total=0.0, trips_total=0, pax_carried=0)


def test_relocation_named_moves_unnamed_blocked_cash():
    # 6444: 6442 assignment identity supersedes unnamed-carrier
    # blocked. Dest/carrier assigned at eligibility (vacancy
    # desc, fare asc, entity tiebreak), record persisted,
    # fare paired exact; no-carrier branch unresolved exact.
    fam = NS(entity_id="f1", town="Origin", cash=100.0,
             members=[1, 2], office="", controls=[],
             housing_status="unhoused")
    # c2 listed first, pricier: fare-asc assigns c1.
    w = _relocation_world(fam, [_carrier("c2"), _carrier("c1")])
    w.trans.last_fare[("c2", "Origin", "Dest")] = 15.0
    w._l4_relocation_step()
    assert fam.relocation_destination_id == "Dest"
    assert fam.relocation_carrier_id == "c1"
    assert fam.town == "Dest" and fam.cash == 80.0
    assert fam.housing_status == "renting"
    assert w.l4_counters["moves"] == 1
    assert w.l4_counters["blocked_by_cash"] == 0
    comp = w.registry.companies["c1"]
    assert comp.cash == 20.0 and comp.revenue_total == 20.0
    assert abs((100.0 - fam.cash) - comp.cash) <= 1e-6
    assert w.registry.companies["c2"].cash == 0.0
    assert w.l4_fare_total == 20.0
    assert len(w.family_relocation_flow) == 1
    row = w.family_relocation_flow[0]
    assert row["destination_id"] == "Dest"
    assert row["company_id"] == "c1" and row["fare"] == 20.0
    assert "relocation_unresolved" not in \
        getattr(w, "ba3_remedy_counters", {})

    # No serving carrier: unresolved/blocked exact, no move.
    fam = NS(entity_id="f1", town="Origin", cash=100.0,
             members=[1, 2], office="", controls=[],
             housing_status="unhoused")
    w = _relocation_world(fam, [])
    w._l4_relocation_step()
    assert w.ba3_remedy_counters["relocation_unresolved"] == 1.0
    assert w.l4_counters["blocked_no_carrier"] == 1
    assert w.l4_counters["moves"] == 0
    assert fam.town == "Origin" and fam.cash == 100.0
    assert not hasattr(fam, "relocation_destination_id")
    assert not hasattr(fam, "relocation_carrier_id")
    assert w.family_relocation_flow == []


def test_relocation_cash_blocked_and_permutation():
    for order in (["c1", "c2"], ["c2", "c1"]):
        fam = NS(entity_id="f1", town="Origin", cash=5.0,
                 members=[1, 2], office="", controls=[],
                 housing_status="unhoused",
                 relocation_destination_id="Dest",
                 relocation_carrier_id="c1")
        w = _relocation_world(fam, [_carrier(c) for c in order])
        w._l4_relocation_step()
        assert fam.town == "Origin" and fam.cash == 5.0
        assert w.l4_counters["blocked_by_cash"] == 1


def test_housing_status_dataclass_pickles():
    from dataclasses import is_dataclass
    from world_sim.families import Family
    assert is_dataclass(Family)
    fam = Family(entity_id="f1", name="F", town="T",
                 founder_person_id="p1", founder_name="F",
                 tier="medium", origin="pop",
                 housing_status="unhoused")
    back = pickle.loads(pickle.dumps(fam))
    assert back.housing_status == "unhoused"


def test_relocation_checkpoint_round_trip_state():
    fam = NS(entity_id="f1", town="Origin", cash=100.0,
             members=[1], office="", controls=[],
             housing_status="unhoused",
             relocation_destination_id="Dest",
             relocation_carrier_id="c1")
    w = _relocation_world(fam, [_carrier("c1")])
    w._l4_relocation_step()
    state = {"town": fam.town, "cash": fam.cash,
             "status": fam.housing_status,
             "flow": w.family_relocation_flow}
    back = pickle.loads(pickle.dumps(state))
    assert back == state and back["town"] == "Dest"


def test_counters_property_vehicle_housing_unresolved():
    # BA3 6435: assignment supersedes unresolved resolvers;
    # named firm/bank returned, no unresolved counter.
    from world_sim.property import PropertyWorld
    from world_sim.housing import HousingWorld
    pw = PropertyWorld.__new__(PropertyWorld)
    firm = NS(town="T", role="broker", status="operating",
              company_id="comp_1")
    pw.firms = [firm]
    pw.registry = NS(companies={"comp_1": NS(cash=100.0)})
    bank = NS(kind="bank", status="operating", town="T",
              entity_id="bank_1", cash=100.0)
    pw.inst = NS(institutions=[bank])
    assert pw._firm_for_town("T", "broker") is firm
    assert pw._bank_for_town("T") is bank
    assert not getattr(pw, "ba3_remedy_counters", {})
    hw = HousingWorld.__new__(HousingWorld)
    hw.inst = NS(institutions=[bank])
    assert hw._bank_for_town("T") is bank
    assert not getattr(hw, "ba3_remedy_counters", {})


def test_water_fill_shortfall_payable_counter():
    from world_sim.exchange import ExchangeWorld
    w = ExchangeWorld.__new__(ExchangeWorld)
    w.day = 1
    corp = NS(entity_id="corp_1", cash=10.0, town="T",
              member_ids=["m1"])
    member = NS(entity_id="m1", cash=1000.0)
    w.registry = NS(corporations={"corp_1": corp},
                    companies={"m1": member})
    listing = NS(is_corporation=True, company_id="corp_1")
    w._entity_add_cash(listing, -50.0)
    assert corp.cash == 0.0 and member.cash == 1000.0
    assert w.ba3_remedy_counters["dividend_water_fill_blocked"] == 40.0
    rows = get_payables(w).to_rows()
    assert rows[0]["original"] == 40.0


def test_live_counters_maint_rent_property_sponsor():
    from world_sim.f5_world import F5World
    w = F5World(seed=20261024)
    for _ in range(30):
        w.step()
    found = {}
    seen = set()
    stack = [w]
    while stack:
        o = stack.pop()
        if id(o) in seen or not hasattr(o, "__dict__"):
            continue
        seen.add(id(o))
        c = getattr(o, "ba3_remedy_counters", None)
        if c:
            found.update(c)
        stack.extend(vars(o).values())
    # BA3 6435: sponsor assignment forms firms, counter gone.
    assert found.get("property_sponsor_unfilled", 0.0) == 0.0
    for name in ("housing_maint_sink_blocked",
                 "family_rent_mint_blocked",
                 "deposit_bank_unresolved"):
        assert found.get(name, 0.0) > 0, name
