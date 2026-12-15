"""GP9 prerequisite ledger-wiring settling (register 6078-6080).

Single household-cash ledger owned by HousingWorld, present in
every initiation-capable stack below HouseholdCashWorld; the
wrapper adopts it by identity, never a second. Resolver reads
HousingWorld.families at call time; no stored resolver callable.
GP-D demand/sanction ledger scope stays wrapper-gated.
"""
import pickle
import types

import pytest

from world_sim.border_core import BorderCoreWorld
from world_sim.country_registry import generate_second_entry
from world_sim.household_cash import HouseholdCashLedger, HouseholdCashWorld
from world_sim.spine import SpineWorld

SEED = 20261024


def _bare(seed=SEED):
    world = BorderCoreWorld(
        seed=seed, countries=[generate_second_entry(seed)])
    govw = world.base._find_obj("GovernmentsWorld")
    housing = govw.unified._find_outer_world("HousingWorld")
    return world, govw, housing


def test_bare_stack_ledger_present_resolver_live():
    world, govw, housing = _bare()
    assert housing is not None
    ledger = govw._household_cash_ledger()
    assert ledger is housing.ledger
    assert ledger._families_fn is not None
    # GP-D scope unchanged: no wrapper, no GP-D ledger.
    assert govw._gp_d_ledger() is None
    for _ in range(3):
        world.step()
    by_town = ledger.families_by_town()
    assert sum(len(v) for v in by_town.values()) > 0
    assert govw._household_cash_ledger() is ledger


def test_wired_stack_adopts_identity_never_second():
    world, govw, housing = _bare()
    hcw = HouseholdCashWorld(base=world)
    assert hcw.ledger is housing.ledger
    assert govw._household_cash_ledger() is hcw.ledger
    assert govw._gp_d_ledger() is hcw.ledger
    assert hcw._safety_net.household_cash_sink is hcw.ledger


def test_canonical_spine_stack_single_identity():
    spine = SpineWorld(seed=SEED)
    govw = spine.base._find_obj("GovernmentsWorld")
    housing = govw.unified._find_outer_world("HousingWorld")
    hcw = HouseholdCashWorld(base=spine)
    assert hcw.ledger is housing.ledger
    assert govw._household_cash_ledger() is housing.ledger


def test_resolver_call_time_no_stored_callable():
    ledger = HouseholdCashLedger()
    assert ledger._families_fn is None
    assert ledger.families_by_town() == {}
    fam = types.SimpleNamespace(entity_id="family_x", town="town_x",
                                cash=10.0)
    housing = types.SimpleNamespace(families={})
    ledger.attach_housing(housing)
    assert ledger.families_by_town() == {}
    housing.families["family_x"] = fam
    assert ledger.families_by_town() == {"town_x": [fam]}
    assert "_families_fn" not in vars(ledger)
    with pytest.raises(AttributeError):
        ledger._families_fn = lambda: {}
    with pytest.raises(ValueError):
        ledger.attach_housing(types.SimpleNamespace(families={}))


def test_checkpoint_pickle_identity_and_rows_survive():
    world, govw, housing = _bare()
    hcw = HouseholdCashWorld(base=world)
    hcw.ledger.record_treasury_debit(
        day=1, town="town_x", kind="welfare", amount=5.0,
        gov_id="gov_x", gov_name="gov_x",
        treasury_before=100.0, treasury_after=95.0)
    back = pickle.loads(pickle.dumps(hcw))
    govw2 = back.base.base._find_obj("GovernmentsWorld")
    housing2 = govw2.unified._find_outer_world("HousingWorld")
    assert back.ledger is housing2.ledger
    assert govw2._household_cash_ledger() is back.ledger
    assert len(back.ledger.debit_rows) == 1
    assert back.ledger.debit_rows[0]["amount"] == 5.0
    assert back.ledger._families_fn is not None


def test_pre_prereq_resume_backfill_singleifies():
    world, govw, housing = _bare()
    hcw = HouseholdCashWorld(base=world)
    # Simulate a pre-prerequisite pickle: housing carries no
    # ledger, the wrapper holds its own.
    del housing.ledger
    hcw.ledger = HouseholdCashLedger()
    ledger = govw._household_cash_ledger()
    assert ledger is hcw.ledger
    assert housing.ledger is hcw.ledger
    assert ledger._families_fn is not None


def test_stub_wrapper_own_ledger_no_housing():
    class Stub:
        seed = SEED
        day = 0
        cw = None

        def step(self):
            self.day += 1

        def places(self):
            return []

        def totals(self):
            return {}

        def validate(self):
            return True, [], []

    hcw = HouseholdCashWorld(base=Stub())
    assert isinstance(hcw.ledger, HouseholdCashLedger)
    assert hcw.ledger._families_fn is None
