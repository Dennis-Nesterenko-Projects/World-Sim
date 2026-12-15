"""GP9-household settling suite (register 6066-6068).

Settling verbatim: "One war cost is paid from a named treasury;
and, once the person-cash fork lands, one household bond moves
cash." Treasury half closed by verification; this suite settles
the bond leg. Fired BOTH ways (Q8): direct declare_war harness
with cash-holding families, and live _gp_e_maybe_initiate
initiation after stepping the real world until families hold
cash through real paths (no mock payers in the live leg).
Canonical neutrality (S4/L3) is evidenced by the gate canonical
md5, not re-run here. Both seeds where a seed applies.
"""
import pickle
import types

import pytest

from world_sim.border_core import BorderCoreWorld
from world_sim.cash_debit import (
    EDGE_FAMILY_TO_TREASURY_BOND,
    CashDebitReader,
)
from world_sim.country_registry import generate_second_entry
from world_sim.families import Family
from world_sim.governments import Government, OfficeHolder
from world_sim.household_cash import HouseholdCashLedger, HouseholdCashWorld
from world_sim.neutral_gen import (
    SECOND_COUNTRY_NAME,
    TOWN_GRAIN,
    TOWN_IRON,
    TOWN_TIMBER,
)
from world_sim.war import WarLayer, declare_war

SEEDS = (20261024, 20261025)
TOL = 1e-6


def _government(treasury=100000.0):
    return Government(
        entity_id="country_x", name="X", level="country",
        towns=(TOWN_GRAIN, TOWN_IRON),
        holder=OfficeHolder(entity_id="h1", name="H", office="head",
                            influence=0.5, approval=0.5),
        treasury=treasury, start_treasury=treasury)


def _family(entity_id, town, cash):
    return Family(
        entity_id=entity_id, name=entity_id, town=town,
        founder_person_id=f"{entity_id}_founder",
        founder_name=entity_id, tier="medium", origin="pop",
        cash=float(cash))


def _ledger(families_by_town):
    # Prereq form (register 6078-6080): attach a housing stub;
    # families resolve call-time from housing.families grouped
    # by fam.town, exactly as HousingWorld-owned ledger does.
    families = {}
    for fams in families_by_town.values():
        for fam in fams:
            families[str(fam.entity_id)] = fam
    ledger = HouseholdCashLedger()
    ledger.attach_housing(types.SimpleNamespace(families=families))
    return ledger


def _bond_rows(ledger):
    return [r for r in ledger.debit_rows
            if r.get("edge") == EDGE_FAMILY_TO_TREASURY_BOND]


def test_s1_one_household_bond_moves_cash_both_seeds():
    """E0/E1/E2/E3 + S1: cash-holding family debited, treasury
    credited, contribution + DebitRow filed, raised returned."""
    for _seed in SEEDS:
        layer = WarLayer()
        gov = _government()
        fam_a = _family("fam_a", TOWN_GRAIN, 10000.0)
        fam_b = _family("fam_b", TOWN_IRON, 5000.0)
        ledger = _ledger({TOWN_GRAIN: [fam_a], TOWN_IRON: [fam_b]})
        result = declare_war(layer, SECOND_COUNTRY_NAME, "w1", 100.0,
                             "limited", 3, gov, ledger,
                             [TOWN_GRAIN, TOWN_IRON])
        # target = 100 x $2.00 x 30 = 6000; entity order fam_a first.
        assert result["cost"].total_first_month == 6000.0
        assert result["raised"] == 6000.0
        assert fam_a.cash == 4000.0
        assert fam_b.cash == 5000.0
        assert gov.treasury == pytest.approx(100000.0 - 6000.0 + 6000.0)
        assert gov.reconciles()
        contribs = result["contributions"]
        assert len(contribs) == 1
        assert contribs[0].household_id == "fam_a"
        assert contribs[0].bonds == 6000.0
        assert contribs[0].fork_pending is False
        assert layer.war_rounds.household_finance == contribs
        rows = _bond_rows(ledger)
        assert len(rows) == 1
        assert rows[0]["payer"] == "family:fam_a"
        assert rows[0]["payee"] == f"treasury:{SECOND_COUNTRY_NAME}"
        assert rows[0]["amount"] == 6000.0
        assert rows[0]["identity_gap"] <= TOL
        reader = CashDebitReader(ledger, None, None, None)
        reader.step(3)
        assert reader.maxima["family_to_treasury_bond_vs_live"] <= TOL
        ok, _checks, gaps = reader.validate()
        assert ok and gaps == []


def test_s2_partial_cap_sequential_never_negative_both_seeds():
    """S2/L5 + Q2/Q3: partial cover, entity order, dedup,
    non-declaring town untouched, zero-cash skipped."""
    for _seed in SEEDS:
        layer = WarLayer()
        gov = _government()
        fam_a = _family("fam_a", TOWN_GRAIN, 100.0)
        fam_b = _family("fam_b", TOWN_IRON, 250.0)
        fam_c = _family("fam_c", TOWN_GRAIN, 0.0)
        fam_d = _family("fam_d", TOWN_TIMBER, 9999.0)
        ledger = _ledger({
            TOWN_GRAIN: [fam_c, fam_a, fam_b],
            TOWN_IRON: [fam_b],
            TOWN_TIMBER: [fam_d],
        })
        result = declare_war(layer, SECOND_COUNTRY_NAME, "w1", 10.0,
                             "limited", 3, gov, ledger,
                             [TOWN_GRAIN, TOWN_IRON])
        # target 600, eligible cash 350 -> raised 350 partial.
        assert result["raised"] == 350.0
        assert [c.household_id for c in result["contributions"]] == [
            "fam_a", "fam_b"]
        assert [c.bonds for c in result["contributions"]] == [100.0, 250.0]
        assert fam_a.cash == 0.0 and fam_b.cash == 0.0
        assert fam_c.cash == 0.0 and fam_d.cash == 9999.0
        assert all(f.cash >= 0.0 for f in (fam_a, fam_b, fam_c, fam_d))
        assert gov.treasury == pytest.approx(100000.0 - 600.0 + 350.0)
        assert gov.reconciles()


def test_s3_treasury_spending_full_revenue_separate_both_seeds():
    """S3/E3 + Q4: add_spending(total) full, add_revenue(raised)
    separate; compulsory, no consent surface."""
    for _seed in SEEDS:
        layer = WarLayer()
        gov = _government()
        fam = _family("fam_a", TOWN_GRAIN, 2000.0)
        ledger = _ledger({TOWN_GRAIN: [fam]})
        result = declare_war(layer, SECOND_COUNTRY_NAME, "w1", 100.0,
                             "limited", 3, gov, ledger, [TOWN_GRAIN])
        assert result["raised"] == 2000.0
        assert gov.spending_total == 6000.0
        assert gov.revenue_total == 2000.0
        assert gov.treasury == pytest.approx(96000.0)
        assert gov.reconciles()
        assert layer.war_rounds.household_finance != []


def test_fail_loud_no_resolver_before_spending_both_seeds():
    """Q1: towns non-empty + ledger/resolver None raises BEFORE
    add_spending; empty towns still debit treasury, raised 0."""
    for _seed in SEEDS:
        layer = WarLayer()
        gov = _government()
        with pytest.raises(ValueError):
            declare_war(layer, SECOND_COUNTRY_NAME, "w1", 10.0,
                        "limited", 3, gov, HouseholdCashLedger(),
                        [TOWN_GRAIN])
        assert gov.treasury == 100000.0
        assert gov.spending_total == 0.0
        assert layer.war_rounds.declaration_costs == []
        with pytest.raises(ValueError):
            declare_war(layer, SECOND_COUNTRY_NAME, "w1", 10.0,
                        "limited", 3, gov, None, [TOWN_GRAIN])
        assert gov.treasury == 100000.0
        result = declare_war(layer, SECOND_COUNTRY_NAME, "w1", 10.0,
                             "limited", 3, gov, None, [])
        assert result["raised"] == 0.0
        assert result["contributions"] == []
        assert gov.treasury == pytest.approx(100000.0 - 600.0)
        assert gov.reconciles()


def test_no_cash_raised_zero_honest_both_seeds():
    """Q1: resolver wired, no eligible cash -> raised 0.0."""
    for _seed in SEEDS:
        layer = WarLayer()
        gov = _government()
        fam = _family("fam_a", TOWN_GRAIN, 0.0)
        ledger = _ledger({TOWN_GRAIN: [fam]})
        result = declare_war(layer, SECOND_COUNTRY_NAME, "w1", 10.0,
                             "limited", 3, gov, ledger, [TOWN_GRAIN])
        assert result["raised"] == 0.0
        assert result["contributions"] == []
        assert _bond_rows(ledger) == []
        assert gov.treasury == pytest.approx(100000.0 - 600.0)
        assert gov.revenue_total == 0.0
        assert gov.reconciles()


def test_s6_four_way_identity_and_reader_both_seeds():
    """S6/Q5: sum family fall == sum bonds == sum DebitRow ==
    treasury credit == raised within 1e-6; reader branch bites
    on a doctored row (amount != cash fall)."""
    for _seed in SEEDS:
        layer = WarLayer()
        gov = _government()
        fams = [_family("fam_a", TOWN_GRAIN, 123.45),
                _family("fam_b", TOWN_IRON, 234.56),
                _family("fam_c", TOWN_GRAIN, 9999.0)]
        before = {f.entity_id: f.cash for f in fams}
        revenue_before = gov.revenue_total
        ledger = _ledger({TOWN_GRAIN: [fams[0], fams[2]],
                          TOWN_IRON: [fams[1]]})
        result = declare_war(layer, SECOND_COUNTRY_NAME, "w1", 10.0,
                             "limited", 3, gov, ledger,
                             [TOWN_GRAIN, TOWN_IRON])
        raised = result["raised"]
        assert raised == pytest.approx(600.0)
        family_fall = sum(before[f.entity_id] - f.cash for f in fams)
        bond_sum = sum(c.bonds for c in result["contributions"])
        row_sum = sum(r["amount"] for r in _bond_rows(ledger))
        credit = gov.revenue_total - revenue_before
        for value in (family_fall, bond_sum, row_sum, credit):
            assert abs(value - raised) <= TOL
        reader = CashDebitReader(ledger, None, None, None)
        reader.step(3)
        assert reader.maxima["family_to_treasury_bond_vs_live"] <= TOL
        # Doctored row: amount with no cash fall -> reader maxima
        # and validate must fail (reader is not log-only).
        ledger.record_family_bond(3, TOWN_GRAIN, SECOND_COUNTRY_NAME,
                                  "fam_a", 10.0, 100.0, 100.0)
        reader2 = CashDebitReader(ledger, None, None, None)
        reader2.step(3)
        assert reader2.maxima["family_to_treasury_bond_vs_live"] == pytest.approx(10.0)
        ok, _checks, gaps = reader2.validate()
        assert not ok and gaps != []


def test_l6_checkpoint_roundtrip_exact_both_seeds():
    """L6: household_finance + ledger debit rows survive
    save/load exact; pre-bond state loads unchanged."""
    for _seed in SEEDS:
        layer = WarLayer()
        gov = _government()
        fam = _family("fam_a", TOWN_GRAIN, 500.0)
        ledger = _ledger({TOWN_GRAIN: [fam]})
        declare_war(layer, SECOND_COUNTRY_NAME, "w1", 10.0,
                    "limited", 3, gov, ledger, [TOWN_GRAIN])
        layer2 = pickle.loads(pickle.dumps(layer))
        assert len(layer2.war_rounds.household_finance) == 1
        rec = layer2.war_rounds.household_finance[0]
        assert rec.household_id == "fam_a"
        assert rec.war_id == "w1"
        assert rec.bonds == 500.0
        assert rec.day == 3
        assert rec.fork_pending is False
        ledger2 = HouseholdCashLedger.from_state(ledger.to_state())
        assert ledger2.debit_rows == ledger.debit_rows
        assert _bond_rows(ledger2) == _bond_rows(ledger)
        pre = HouseholdCashLedger.from_state({})
        assert pre.debit_rows == []


def test_live_initiation_bond_raised_positive_both_seeds():
    """Q8 live fired leg: step the real world; initiation fires
    through _gp_e_maybe_initiate on the live trajectory and the
    bond raises cash from a real family (no mock payers).
    raised=0 here is a STOP, never a pass. Day-2 initiation by
    the second country raises 0 (declaring families hold no
    cash yet at that moment); the first country's day-3
    initiation raises its full first-month target."""
    for seed in SEEDS:
        world = BorderCoreWorld(
            seed, countries=[generate_second_entry(seed)])
        hcw = HouseholdCashWorld(base=world)
        govw = world.base._find_obj("GovernmentsWorld")
        sec = govw.unified._find_outer_world("SecurityForcesWorld")
        assert sec is not None
        sec.war_layer = WarLayer()
        layer = sec.war_layer
        for _ in range(5):
            hcw.step()
        entries = govw._registry().entries_in_order()
        a = entries[0].country_id
        towns_a = list(entries[0].towns)
        costs_a = [c for c in layer.war_rounds.declaration_costs
                   if c.country == a]
        assert len(costs_a) == 1, (seed, layer.war_rounds.declaration_costs)
        target = costs_a[0].total_first_month
        assert target > 0.0
        contribs = layer.war_rounds.household_finance
        raised = sum(c.bonds for c in contribs)
        assert raised > 0.0, (seed, raised)
        assert abs(raised - target) <= TOL
        assert all(c.fork_pending is False for c in contribs)
        live_ids = set()
        for town in towns_a:
            for fam in hcw._families_by_town().get(town, []):
                live_ids.add(str(fam.entity_id))
                assert fam.cash >= 0.0
        assert all(c.household_id in live_ids for c in contribs)
        rows = _bond_rows(hcw.ledger)
        assert abs(sum(r["amount"] for r in rows) - raised) <= TOL
        assert abs(sum(r["balance_before"] - r["balance_after"]
                       for r in rows) - raised) <= TOL
        assert all(r["payee"] == f"treasury:{a}" for r in rows)
        assert all(r["payer"].startswith("family:") for r in rows)
        gov_a = govw.governments[entries[0].government_id]
        assert gov_a.reconciles()
        # Live reader read the bond rows during the world steps.
        assert hcw.reader.maxima[
            "family_to_treasury_bond_vs_live"] <= TOL
        assert abs(hcw.reader.totals_all["amount_by_edge"].get(
            EDGE_FAMILY_TO_TREASURY_BOND, 0.0) - raised) <= TOL
