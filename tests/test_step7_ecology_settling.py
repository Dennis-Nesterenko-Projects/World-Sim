"""Step 7 ECOLOGY construction premium settling (6297).
Identity/existence, never absolute pins. Checkpoint HELD."""
from world_sim.f5_world import F5World
from world_sim.household_cash import HouseholdCashWorld


def _run(days=240, seed=20261024, eco_off=False):
    w = HouseholdCashWorld(base=F5World(seed=seed))
    if eco_off:
        w._companies.cw._eco_off = True
    for _ in range(days):
        w.step()
    return w


def test_premium_paid_existence_identity():
    for seed in (20261024, 20261025):
        w = _run(seed=seed)
        cw = w._companies.cw
        premium = float(getattr(cw, "eco_construction_premium_total", 0.0))
        sites = int(getattr(cw, "eco_construction_premium_sites", 0))
        assert premium > 0, seed
        assert sites > 0, seed
        env = w._find_obj("EnvironmentWorld")
        assert env is not None
        assert env.totals()["construction_multiplier_max"] > 1.0
        agg = w.ledger.shadow_settlement_cum
        assert agg["food"]["due"] > 0
        assert agg["power"]["paid"] > 0
        assert agg["market_household"]["paid"] > 0
        slot = agg["withholding_destroyed"]
        assert abs(slot["due"] - slot["paid"]) <= 1e-6 * slot["due"]
        # Remainders same breath: free/interface legs unpaid.
        assert abs(agg["food_free_draw_priced"]["due"] - agg["food_free_draw_priced"]["paid"] - agg["food_free_draw_priced"]["unpaid"]) <= 1e-6 * max(1.0, agg["food_free_draw_priced"]["due"])  # Lane A identity
        assert abs(agg["power_interface_minted"]["due"] - agg["power_interface_minted"]["paid"]) <= 1e-6 * max(1.0, agg["power_interface_minted"]["due"])  # Lane A paid=due


def test_scenario_premium_identity():
    from test_construction import make_world, stock_up, approve_pending
    from world_sim.construction import MAT_PRICES, DELIVERY_FEE_RATE
    from world_sim.neutral_gen import TOWN_IRON
    spent = {}
    for label, cm, off in (("on", 1.4, False), ("off", 1.4, True)):
        w = make_world()
        w.try_form_site(TOWN_IRON, "food", "test")
        site = approve_pending(w)
        stock_up(w)
        w.env_construction_multiplier_by_town = {TOWN_IRON: cm}
        if off:
            w._eco_off = True
        wh_est = sum(
            (site.materials_required.get(k, 0.0) / site.duration)
            * MAT_PRICES[k] * (1.0 + DELIVERY_FEE_RATE)
            for k in ("lumber", "metal", "housing_material"))
        wh_est += (site.tools_required / site.duration) \
            * MAT_PRICES["tools"] * (1.0 + DELIVERY_FEE_RATE)
        w._advance_sites()
        spent[label] = (float(site.capital_spent),
                        float(getattr(
                            w, "eco_construction_premium_total", 0.0)),
                        wh_est)
    premium = spent["on"][1]
    assert premium > 0
    assert abs(premium - 0.4 * spent["on"][2]) <= 1e-9 * premium
    assert spent["off"][1] == 0.0
    assert abs((spent["on"][0] - spent["off"][0]) - premium) \
        <= 1e-9 * max(1.0, premium)


def test_eco_off_parent_form():
    w = _run(days=120, eco_off=True)
    cw = w._companies.cw
    assert float(getattr(cw, "eco_construction_premium_total", 0.0)) == 0.0
    assert int(getattr(cw, "eco_construction_premium_sites", 0)) == 0
    env = w._find_obj("EnvironmentWorld")
    assert env.totals()["construction_multiplier_max"] > 1.0
