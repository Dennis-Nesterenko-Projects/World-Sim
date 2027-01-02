"""BA3 remedy falsifier (6425). Red on c8262926: dividend
sink/water-fill, income mint, insurance sponsor/equal-share/
matches[0], maint sink, order picks. Green: unresolved
payable/unfilled, cash unchanged, counters >0.
Ceiling entity-class only, never closure/Stage A/B."""
from types import SimpleNamespace as NS

from world_sim.entity_purse import exactly_one, get_payables


def test_exactly_one_order_rule():
    assert exactly_one([1]) == 1
    assert exactly_one([1, 2]) is None
    assert exactly_one([]) is None
    assert exactly_one([2, 1]) is None  # permutation identical


def test_budget_income_mint_spending_sink_blocked():
    from world_sim.budgets import BudgetLayer, HouseholdBudget
    from world_sim.neutral_gen import TOWN_IRON
    layer = BudgetLayer.__new__(BudgetLayer)
    layer.household = {"f1": HouseholdBudget(
        family_id="f1", town=TOWN_IRON, tier="medium")}
    layer.base = NS(day=1, cw=NS(), inst=NS(institutions=[]))
    layer.gov = NS(governments={})
    fam = NS(entity_id="f1", town=TOWN_IRON, tier="medium",
             cash=100.0, deposit=0.0)
    out = layer.family_day(fam, members=2)
    assert out["income"] > 0
    # 6426: gov missing -> tax leg cash unchanged, payable
    assert fam.cash == 100.0
    assert layer.ba3_remedy_counters["tax_sink_blocked"] > 0
    rows = {r["kind"]: r for r in get_payables(layer).to_rows()}
    assert rows["family_income"]["outstanding"] == out["income"]
    assert rows["family_income"]["debtor_kind"] == (
        "income_source_unresolved")
    # BA5 6456: per-kind spending payables, creditor named;
    # sum preserves aggregate assertion strength.
    _sp = [r for r in get_payables(layer).to_rows()
           if r["kind"] == "family_spending"]
    assert len(_sp) == 4
    assert abs(sum(r["outstanding"] for r in _sp)
               - out["spending"]) <= 1e-9
    assert layer.ba3_remedy_counters["income_mint_blocked"] > 0
    assert layer.ba3_remedy_counters["spending_sink_blocked"] > 0


def test_insurance_sponsor_equal_share_multi_match():
    from world_sim.companies import Company
    from world_sim.insurance import InsuranceWorld as IW
    from world_sim.insurance import LossEvent, Policy, Insurer
    from world_sim.neutral_gen import TOWN_IRON
    w = IW(seed=20261024)
    sponsor = Company(entity_id="company_9001", name="S",
                      town=TOWN_IRON, kind="construction",
                      cash=1000.0, cash_start=1000.0,
                      status="operating")
    w.registry.add(sponsor)
    n0 = len(w.insurers)
    w._try_form_insurer(TOWN_IRON)
    assert len(w.insurers) == n0 and sponsor.cash == 1000.0
    assert w.ba3_remedy_counters["insurance_sponsor_unfilled"] > 0
    comp = Company(entity_id="company_9002", name="I",
                   town=TOWN_IRON, kind="insurance",
                   sector="insurance", cash=300.0,
                   cash_start=300.0, status="operating")
    w.registry.add(comp)
    w.insurers.append(Insurer(
        company_id=comp.entity_id, town=TOWN_IRON,
        cause="contract", status="operating",
        seed_capital=300.0, formed_day=1))
    holder = Company(entity_id="company_9003", name="H",
                     town=TOWN_IRON, kind="construction",
                     cash=50.0, cash_start=50.0,
                     status="operating")
    w.registry.add(holder)
    for i in (1, 2):
        w.policies.append(Policy(
            entity_id=f"policy_000{i}",
            insurer_company_id=comp.entity_id,
            holder_kind="company", holder_id=holder.entity_id,
            holder_name="H", town=TOWN_IRON,
            loss_type="contract", coverage=100.0,
            deductible=0.0, premium_day=0.0, start_day=0))
    w._sync_indexes()
    w.day = 5
    w._process_claims([
        LossEvent(entity_id="loss_town", day=5, town=TOWN_IRON,
                  loss_type="contract", amount=80.0),
        LossEvent(entity_id="loss_holder", day=5, town=TOWN_IRON,
                  loss_type="contract", amount=80.0,
                  holder_kind="company",
                  holder_id=holder.entity_id, holder_name="H")])
    assert holder.cash == 50.0 and comp.cash == 300.0
    kinds = {r["kind"] for r in get_payables(w).to_rows()}
    assert "insurance_town_loss" in kinds
    assert "insurance_claim_ambiguous" in kinds
    assert w.ba3_remedy_counters[
        "insurance_equal_share_blocked"] > 0
    assert w.ba3_remedy_counters[
        "insurance_multi_match_blocked"] > 0


def test_dividend_unresolved_and_no_water_fill():
    from world_sim.exchange import ExchangeWorld
    w = ExchangeWorld.__new__(ExchangeWorld)
    w.day = 2
    w.events = []
    w.dividend_tax_total = 0.0
    w.family_accounts = {}
    w.holdings = {"T": {"FAM:missing": 500, "company_h": 500}}
    w._profit_history = {"listing_1": [100.0]}
    holder = NS(entity_id="company_h", cash=0.0)
    issuer = NS(entity_id="company_i", cash=2000.0,
                dividends_total=0.0)
    w.registry = NS(
        companies={"company_h": holder, "company_i": issuer},
        corporations={})
    w.gov = NS(governments={})
    w.comp = NS(_pay_tax_to_governments=lambda *a, **k: None)
    listing = NS(entity_id="listing_1", company_id="company_i",
                 ticker="T", town="TownA", is_corporation=False,
                 dividends_total=0.0, dividends_tax_total=0.0)
    w._entity_status = lambda l: "operating"
    w._entity_cash = lambda l: issuer.cash
    w._holder_tax_rate = lambda h: 0.0
    w._entity_name = lambda l: "Issuer"
    w._entity_add_cash = lambda l, amt: setattr(
        issuer, "cash", issuer.cash + amt)
    w._step_dividends(op_list=[listing],
                      status_map={"listing_1": "operating"})
    # total 50, half unresolved payable, half paid paired
    assert holder.cash == 25.0
    assert issuer.cash == 1975.0
    rows = get_payables(w).to_rows()
    assert len(rows) == 1
    assert rows[0]["kind"] == "dividend_unpaid"
    assert rows[0]["original"] == 25.0
    assert w.ba3_remedy_counters["dividend_sink_blocked"] > 0
