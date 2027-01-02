"""BA5 income/seller falsifiers (register 6456 P1-P5).
Red parent f89d6620 (helpers absent); green candidate;
tamper mutants validator-named. Ceiling paired income
source + paired seller credit only."""
import pickle
import sys
from pathlib import Path
from types import SimpleNamespace as NS
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import pytest
try:
    from world_sim.budgets import ba5_gaps, ba5_off
except ImportError:  # parent f89d6620: falsifier red
    ba5_gaps = ba5_off = None
from world_sim.budgets import BudgetLayer, HouseholdBudget
from world_sim.entity_purse import get_payables
from world_sim.neutral_gen import TOWN_IRON


def _require():
    assert ba5_gaps is not None, "BA5 helpers absent: parent red"
    assert ba5_off is not None


def _layer(companies, govs=None, banks=None):
    layer = BudgetLayer.__new__(BudgetLayer)
    layer.household = {"family_0003": HouseholdBudget(
        family_id="family_0003", town=TOWN_IRON, tier="high")}
    layer.base = NS(day=1, cw=NS(), inst=NS(
        institutions=banks or []))
    layer.gov = NS(governments=govs or {})
    layer.registry = NS(companies=companies)
    return layer


def _comp(cid, kind="construction", cash=10000.0, wf=10.0):
    return NS(entity_id=cid, town=TOWN_IRON, kind=kind, sector="",
              status="operating", workforce=wf, cash=cash,
              wages_total=0.0)


def _fam(cash=0.0):
    return NS(entity_id="family_0003", town=TOWN_IRON, tier="high",
              cash=cash, deposit=0.0, office_gov_id="",
              home_company_id="", income_payer_id="",
              spending_payee_id="", spending_payee_by_kind={},
              deposit_bank_id="")


def _companies():
    return {
        "c_emp": _comp("c_emp", cash=10000.0, wf=50.0),
        "c_store": _comp("c_store", kind="store", cash=100.0),
        "c_house": _comp("c_house", kind="housing", cash=100.0),
        "c_util": _comp("c_util", kind="utility_water",
                        cash=100.0),
        "c_tel": _comp("c_tel", kind="telecom", cash=100.0),
    }


def test_membership_alone_mints_nothing():
    _require()
    outs = []
    for members in (1, 8):
        comps = _companies(); layer = _layer(comps); fam = _fam()
        outs.append(layer.family_day(fam, members=members))
        rows = list(layer.ba5_income_rows.values())
        assert len(rows) == 1
        assert rows[0]["earner_days"] == 1
        assert rows[0]["dependent_days"] == members - 1
        assert ba5_gaps(layer) == {}
    # high tier rate 10 x 1 earner, members irrelevant
    assert outs[0]["income"] == outs[1]["income"] == 10.0
    assert outs[0]["spending"] == outs[1]["spending"] == 7.0


def test_wage_paired_employer_debit_wages_total():
    _require()
    comps = _companies(); layer = _layer(comps); fam = _fam()
    fam.home_company_id = "c_emp"
    before = sum(c.cash for c in comps.values()) + fam.cash
    out = layer.family_day(fam, members=4)
    after = sum(c.cash for c in comps.values()) + fam.cash
    assert abs(after - before) <= 1e-9
    assert out["income_kind"] == "wage"
    assert out["payer_id"] == "c_emp"
    assert comps["c_emp"].wages_total == 10.0
    assert comps["c_emp"].cash == 10000.0 - 10.0
    assert fam.cash == 10.0 - 7.0
    # seller credits sum to spending debit, rows named
    assert abs(sum(r["paid"] for r in
                   layer.ba5_sale_rows.values()) - 7.0) <= 1e-9
    assert all(r["seller_id"] for r in
               layer.ba5_sale_rows.values())
    assert all(r["margin_leg"] == 0.0 for r in
               layer.ba5_sale_rows.values())
    assert ba5_gaps(layer) == {}


def test_office_pay_no_company_residual():
    _require()
    comps = _companies()
    gov = NS(entity_id="g1", treasury=4.0, spending_total=0.0)
    gov.add_spending = lambda a: setattr(
        gov, "treasury", gov.treasury - a)
    layer = _layer(comps, govs={"g1": gov}); fam = _fam()
    fam.office_gov_id = "g1"
    emp_before = comps["c_emp"].cash
    out = layer.family_day(fam, members=4)
    assert out["income_kind"] == "office"
    assert out["income_paid"] == 4.0
    assert gov.treasury == 0.0
    assert comps["c_emp"].cash == emp_before
    assert comps["c_emp"].wages_total == 0.0
    rows = {r["kind"]: r for r in get_payables(layer).to_rows()}
    assert rows["family_income"]["debtor_id"] == "g1"
    assert rows["family_income"]["outstanding"] == 6.0
    assert layer.ba3_remedy_counters["income_mint_blocked"] == 6.0
    assert ba5_gaps(layer) == {}


def test_seller_prorata_partial_named_payable():
    _require()
    comps = _companies(); layer = _layer(comps)
    fam = _fam(cash=0.0)
    fam.home_company_id = "c_emp"
    comps["c_emp"].cash = 3.5  # income paid 3.5, spending due 7
    out = layer.family_day(fam, members=4)
    assert out["income_paid"] == 3.5
    assert abs(out["spending_paid"] - 3.5) <= 1e-9
    # pro-rata: every kind paid half its due, none starved
    for r in layer.ba5_sale_rows.values():
        assert abs(r["paid"] - 0.5 * r["due"]) <= 1e-9, r
        assert r["outstanding"] > 0
    rows = [r for r in get_payables(layer).to_rows()
            if r["kind"] == "family_spending"]
    assert len(rows) == 4
    assert all(r["creditor_id"] for r in rows)
    assert abs(sum(r["outstanding"] for r in rows)
               - 3.5) <= 1e-9
    assert ba5_gaps(layer) == {}


def test_seller_none_payable_no_credit():
    _require()
    comps = {"c_emp": _comp("c_emp", cash=10000.0, wf=50.0)}
    layer = _layer(comps); fam = _fam()
    fam.home_company_id = "c_emp"
    out = layer.family_day(fam, members=2)
    assert out["spending_paid"] == 0.0
    assert fam.cash == 10.0
    rows = [r for r in get_payables(layer).to_rows()
            if r["kind"] == "family_spending"]
    assert len(rows) == 4
    assert all(r["creditor_kind"] ==
               "spending_payee_unresolved" for r in rows)
    assert layer.ba3_remedy_counters[
        "spending_sink_blocked"] == 7.0
    assert ba5_gaps(layer) == {}


def test_members_zero_due_zero():
    _require()
    comps = _companies(); layer = _layer(comps); fam = _fam()
    out = layer.family_day(fam, members=0)
    assert out["income"] == 0.0 and out["spending"] == 0.0
    assert fam.cash == 0.0
    assert ba5_gaps(layer) == {}


def test_ba5_off_parent_exact_aba():
    _require()
    results = []
    for off in (True, False, True):
        comps = _companies(); layer = _layer(comps); fam = _fam()
        if off:
            layer._ba5_off = True
        out = layer.family_day(fam, members=4)
        results.append((out["income"], out["spending"],
                        round(fam.cash, 9),
                        fam.income_payer_id,
                        tuple(sorted(
                            fam.spending_payee_by_kind.items()))))
    # off = BA4-parent tier x members; on = tier x earner
    assert results[0][0] == 40.0 and results[2][0] == 40.0
    assert results[1][0] == 10.0
    assert results[0] == results[2]


def _green_layer():
    comps = _companies(); layer = _layer(comps); fam = _fam()
    fam.home_company_id = "c_emp"
    layer.family_day(fam, members=4)
    assert ba5_gaps(layer) == {}
    return layer, fam, comps


def test_tamper_mint_without_payer_named():
    _require()
    layer, _, _ = _green_layer()
    row = next(iter(layer.ba5_income_rows.values()))
    row["due"] += 5.0
    row["outstanding"] += 5.0
    gaps = ba5_gaps(layer)
    assert any("membership_only_mint" in k for k in gaps)


def test_tamper_double_receipt_named():
    _require()
    layer, _, _ = _green_layer()
    row = next(iter(layer.ba5_sale_rows.values()))
    row["paid"] += 1.0
    gaps = ba5_gaps(layer)
    assert any("double_receipt" in k or "sale_identity" in k
               for k in gaps)


def test_tamper_receipt_without_sale_named():
    _require()
    layer, _, _ = _green_layer()
    row = next(iter(layer.ba5_sale_rows.values()))
    row["seller_id"] = ""
    gaps = ba5_gaps(layer)
    assert any("receipt_without_sale" in k for k in gaps)


def test_tamper_margin_double_count_named():
    _require()
    layer, _, _ = _green_layer()
    row = next(iter(layer.ba5_sale_rows.values()))
    row["margin_leg"] = 1.0
    gaps = ba5_gaps(layer)
    assert any("gross_double_count_margin" in k for k in gaps)


def test_tamper_row_delete_named():
    _require()
    layer, _, _ = _green_layer()
    layer.ba5_sale_rows.pop(next(iter(layer.ba5_sale_rows)))
    gaps = ba5_gaps(layer)
    assert any(k.startswith("ba5_total:") for k in gaps)


def test_resume_pickle_no_duplicate():
    _require()
    layer, fam, comps = _green_layer()
    layer2 = pickle.loads(pickle.dumps(layer))
    assert ba5_gaps(layer2) == {}
    out = layer2.family_day(fam, members=4)
    assert out["income"] == 10.0
    rows = list(layer2.ba5_income_rows.values())
    assert rows[0]["count"] == 2
    assert rows[0]["due"] == 20.0
    assert ba5_gaps(layer2) == {}


@pytest.fixture(scope="module")
def f5():
    from world_sim.f5_world import F5World
    w = F5World(seed=20261024)
    for _ in range(90):
        w.step()
    return w


@pytest.fixture(scope="module")
def f5b():
    from world_sim.f5_world import F5World
    w = F5World(seed=20261025)
    for _ in range(90):
        w.step()
    return w


def _check_world(w):
    fam = w.fertility._find_obj("FamiliesWorld")
    layer = fam.budgets
    assert len(fam.families) > 0
    assert layer.ba5_income_rows, "income rows precondition"
    assert layer.ba5_sale_rows, "sale rows precondition"
    assert ba5_gaps(layer) == {}
    due = sum(r["due"] for r in layer.ba5_income_rows.values())
    paid = sum(r["paid"] for r in layer.ba5_income_rows.values())
    assert due > 0 and paid > 0
    # membership mint zero: due == rate x earner-days exact
    assert abs(due - sum(r["rate"] * r["earner_days"] for r in
                         layer.ba5_income_rows.values())) <= 1e-6
    assert sum(r["dependent_days"] for r in
               layer.ba5_income_rows.values()) > 0
    kinds = {r["kind"] for r in layer.ba5_income_rows.values()}
    assert kinds <= {"office", "wage"} and kinds
    sp_due = sum(r["due"] for r in layer.ba5_sale_rows.values())
    sp_paid = sum(r["paid"] for r in layer.ba5_sale_rows.values())
    assert sp_due > 0 and sp_paid > 0
    assert abs(sp_due - 0.70 * due) <= 1e-6


def test_f5_seed_a_paired(f5):
    _require()
    _check_world(f5)


def test_f5_seed_b_paired(f5b):
    _require()
    _check_world(f5b)
