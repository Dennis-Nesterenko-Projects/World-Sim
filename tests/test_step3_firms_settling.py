"""Step 3 FIRMS generator retirement settling (6284).
Identity/existence, never absolute pins. Checkpoint HELD."""
import math

from world_sim.f5_world import F5World
from world_sim.household_cash import HouseholdCashWorld


def _run(days=240, seed=20261024, firms_off=False):
    w = HouseholdCashWorld(base=F5World(seed=seed))
    if firms_off:
        w._companies._firms_off = True
    for _ in range(days):
        w.step()
    return w


def test_generator_retirement_live_identity_existence():
    for seed in (20261024, 20261025):
        w = _run(seed=seed)
        rows = getattr(w._companies, "firm_estate_rows_cum", [])
        # 6443 re-anchor: assignment identity moves estate
        # existence; exact row counts + writeoff sums per
        # seed, identity asserts below both seeds. Census
        # parent rows 23/15, remedy rows 10/12.
        assert len(rows) == (10 if seed == 20261024 else 12), seed
        assert math.fsum(r["comp_writeoff"] for r in rows) == (
            390.2862425366924 if seed == 20261024
            else 351.32564481407354), seed
        assert math.fsum(r["op_writeoff"] for r in rows) == (
            204.79334188176816 if seed == 20261024
            else 275.4258522256509), seed
        gen = [c for c in w._companies.registry.companies.values()
               if c.kind == "generator"]
        closed = [c for c in gen if c.status == "closed"]
        assert len(closed) == len(rows), seed
        assert {r["company_id"] for r in rows} == \
            {c.entity_id for c in closed}
        for r in rows:
            assert r["kind"] == "generator" and r["source_id"]
            assert r["distress_days"] >= 10
            assert abs(r["comp_writeoff"]
                       + min(r["comp_cash"], 0.0)) <= 1e-6
            assert abs(r["op_writeoff"]
                       + min(r["op_cash"], 0.0)) <= 1e-6
            assert r["source_id"] not in \
                w._companies.cw.operations
        assert math.fsum(r["comp_writeoff"] for r in rows) > 0, seed
        live = [c for c in gen if c.status != "closed"]
        assert live and all(c.distress_days < 10 for c in live)
        # Grid distributor exempt utility-of-last-resort.
        dist = [c for c in w._companies.registry.companies.values()
                if c.kind == "distributor" and c.source_id]
        assert dist and all(c.status != "closed" for c in dist)
        agg = w.ledger.shadow_settlement_cum
        assert agg["power"]["paid"] > 0
        assert agg["food"]["due"] > 0
        # Step 4 TRADE (6287) identity remedy: minted
        # provisional funded by enterprise payer.
        assert agg["power_enterprise_retail_minted"]["due"] > 0
        assert agg["power_enterprise_retail_minted"]["paid"] > 0
        assert abs(agg["power_enterprise_retail_minted"]["due"] - agg["power_enterprise_retail_minted"]["paid"]) <= 1e-6 * max(1.0, agg["power_enterprise_retail_minted"]["due"])
        for st in w._companies.cw.grid_state.values():
            assert st["delivered"] > 0


def test_firms_off_parent_form():
    w = _run(days=120, firms_off=True)
    assert not getattr(w._companies, "firm_estate_rows_cum", [])
    gen = [c for c in w._companies.registry.companies.values()
           if c.kind == "generator"]
    assert gen and all(c.status != "closed" for c in gen)
    assert w.ledger.shadow_settlement_cum["power"]["paid"] > 0


def test_scenario_distress_retires_generator_not_distributor():
    w = _run(days=45)
    gen = next(c for c in w._companies.registry.companies.values()
               if c.kind == "generator" and c.source_id
               and c.status != "closed")
    gen.cash = -100000.0
    gen.distress_days = 9
    gen.corporation_id = ""
    dist = next(c for c in w._companies.registry.companies.values()
                if c.kind == "distributor" and c.source_id
                and c.status != "closed")
    dist.cash = -100000.0
    dist.distress_days = 9
    w.step()
    assert gen.status == "closed"
    rows = [r for r in w._companies.firm_estate_rows_cum
            if r["company_id"] == gen.entity_id]
    assert len(rows) == 1 and rows[0]["comp_writeoff"] > 90000.0
    assert gen.source_id not in w._companies.cw.operations
    assert dist.status != "closed"
