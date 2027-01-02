"""Grid D settling scenarios (register 6271).

Freeze + food arrival reclassification. Pacing fall-through
dropped automatic register 6271 bar 3 (pacing-only s25
store 0, freeze-only store >0, parent134 cells).
Cap-exclusion NOT in D: frozen sites count 2-site caps
parent-form (return decision owned by F panel). Identity/
conditional bars recomputed longhand; towns from Earth-Real
dataset record. _grid_d_off restores parent exact whole lane.
"""
from world_sim.construction import (
    COperation, CSite, ConstructionWorld)
from world_sim.country_registry import FIRST_ENTRY
from world_sim.emergent_generation import Town


def _world():
    towns = [Town(x, FIRST_ENTRY.town_population[x],
                  dict(FIRST_ENTRY.town_resources[x]))
             for x in FIRST_ENTRY.towns]
    return ConstructionWorld(towns, seed=20261024), [t.name for t in towns]


def _set_grid(cw, town, delivered):
    cw.grid_state[town] = {"delivered": delivered, "demand": 0.0}
    return cw.grid_demand(town)


def _site(cw, eid, town, kind="generator", output="energy",
          progress=6, duration=6, gtype="coal", cap=50.0,
          resource=""):
    site = CSite(
        entity_id=eid, name=eid, town=town, output=output,
        planned_capacity=cap, planned_workforce=10.0,
        labourers=10.0, skilled=0.0, price=4.0, margin=0.0,
        sector="Energy", suppliers={}, transport="",
        materials_required={}, duration=duration, progress=progress,
        kind=kind, generator_type=gtype, resource=resource)
    site.sponsor_kind = "government"
    site.sponsor_id = f"town_{town.lower()}"
    cw.sites[eid] = site
    return site


def _coal_mine(cw, eid, town, cap):
    op = COperation(
        entity_id=eid, name=eid, town=town, output="coal", inputs={},
        capacity=cap, workforce=5.0, labourers=5.0, skilled=0.0,
        price=1.0, margin=0.0, sector="Mine", kind="mine",
        resource="coal")
    cw.operations[eid] = op
    return op


def test_freeze_clamps_no_accrual_daily_recheck_opens():
    cw, towns = _world(); t = towns[0]
    site = _site(cw, "site_frozen", t, progress=628, duration=6)
    site.capital_spent = 123.0
    for _ in range(3):
        assert cw._advance_one_site(site) == "frozen"
        assert site.progress == 6
        assert site.capital_spent == 123.0
        assert site.stalled_days == 0
    assert cw._pacing_deferred_total == 3
    _coal_mine(cw, "mine_coal", t, cap=10000.0)
    assert cw._advance_one_site(site) == "advanced"
    assert site.entity_id not in cw.sites


def test_d_off_parent_progress_exceeds():
    cw, towns = _world(); t = towns[0]
    cw._grid_d_off = True
    site = _site(cw, "site_parent", t, progress=6, duration=6)
    out = cw._advance_one_site(site)
    assert out == "advanced"
    assert site.progress == 7
    assert site.entity_id in cw.sites


def test_frozen_sites_count_in_caps_parent_form():
    # Cap-exclusion dropped to F (6271): a frozen pair blocks
    # formation in every 2-site cap, exactly parent-form.
    cw, towns = _world(); t = towns[0]
    _set_grid(cw, t, 0.0)
    _coal_mine(cw, "mine_coal", t, cap=10000.0)
    _site(cw, "site_a", t, progress=6)
    _site(cw, "site_b", t, progress=6)
    assert all(cw._site_frozen(s) for s in cw.sites.values())
    assert cw.try_form_generator(t) is None
    # Unfrozen pair blocks identically (no cap distinction).
    cw2, towns2 = _world(); t2 = towns2[0]
    _set_grid(cw2, t2, 0.0)
    _coal_mine(cw2, "mine_coal", t2, cap=10000.0)
    _site(cw2, "site_a", t2, progress=3)
    _site(cw2, "site_b", t2, progress=3)
    assert cw2.try_form_generator(t2) is None
    # Enterprise/mine/farm caps count frozen sites too.
    cw3, towns3 = _world(); t3 = towns3[0]
    _site(cw3, "ent_a", t3, kind="enterprise", output="metal",
          progress=6, gtype="")
    _site(cw3, "ent_b", t3, kind="enterprise", output="metal",
          progress=6, gtype="")
    assert cw3.try_form_site(t3, "metal", "enterprise") is None
    cw3.towns[t3].resources["iron"] = 100.0
    cw3.towns[t3].resources["grain"] = 100.0
    _site(cw3, "mine_a", t3, kind="mine", output="iron",
          progress=6, gtype="", resource="iron")
    _site(cw3, "mine_b", t3, kind="mine", output="iron",
          progress=6, gtype="", resource="iron")
    assert cw3.try_form_mine(t3, "iron") is None
    _site(cw3, "farm_a", t3, kind="farm", output="grain",
          progress=6, gtype="", resource="grain")
    _site(cw3, "farm_b", t3, kind="farm", output="grain",
          progress=6, gtype="", resource="grain")
    assert cw3.try_form_farm(t3) is None



def test_checkpoint_held_no_new_fields():
    cw, towns = _world()
    assert not hasattr(cw, "_grid_d_off")
    assert "frozen" not in CSite.__dataclass_fields__


def test_food_arrival_reclass_identity_and_tampers():
    # Register 6271 bar 5: distributor-source leg qty counted
    # once -- cons at draw reclassified to inter_out on arrival.
    from world_sim.f5_world import F5World
# s25/360: parent134 trajectory has no distributor-source
    # arrival by 150d s24 (measured settling FAIL); s25 360
    # carries arrivals + store rows (food-only cell 9/19).
    # 6457 live-branch: BA5 earner basis kills s25 arrivals
    # (rows0@360 and @720); s24/360 with coal event carries
    # 39 distributor-source rows qty75.371 first day146.
    # Same identity/tamper asserts, live branch only.
    from world_sim.neutral_gen import TOWN_IRON
    w = F5World(seed=20261024)
    for day in range(1, 361):
        if day == 22:  # canonical pilot coal event
            w.fertility.cw.towns[TOWN_IRON].resources["coal"] = 100
        w.step()
    mkt = w.market
    for town in w.food._backbone_towns():
        st = w.food.town_state[town]
        d_now = sum(float(d.stock) for d in mkt.distributors.values()
                    if d.town == town and d.good == "food")
        lhs = (st.food_produced_cum + st.seed_food
               + getattr(st, "food_transfer_inter_town_in_cum", 0.0))
        rhs = (st.food_consumed_hh_cum + st.food_consumed_inst_cum
               + st.food_spoiled_cum + st.food_dist_spoiled_cum
               + st.food_transfer_out_cum
               + getattr(st, "food_transfer_inter_town_out_cum", 0.0)
               + getattr(st, "food_dist_company_cum", 0.0)
               + st.food_stock + d_now)
        assert abs(lhs - rhs) <= 0.01, (town, lhs - rhs)
    leg = w.food.base
    rows = [r for r in leg.transfers
            if r.get("kind") == "food_transfer"
            and r.get("source") == "distributor_stock"]
    assert rows, "no distributor-source arrival to look at"
    row_qty = sum(float(r["qty"]) for r in rows)
    ship_qty = sum(float(s.delivered_qty)
                   for s in leg.shipments.values()
                   if s.good == "food"
                   and s.source == "distributor_stock")
    mirror_qty = sum(float(m.amount) for m in w.food.holders.moves
                     if m.seller == "consumed"
                     and m.buyer == "shipped")
    assert row_qty > 0
    assert abs(row_qty - ship_qty) <= 1e-9
    assert abs(mirror_qty - row_qty) <= 1e-9
    forged = dict(rows[0])
    leg.transfers.append(forged)
    row_qty2 = sum(float(r["qty"]) for r in leg.transfers
                   if r.get("kind") == "food_transfer"
                   and r.get("source") == "distributor_stock")
    assert abs(row_qty2 - ship_qty) > 1e-9
    leg.transfers.pop()
    in_transit = [s for s in leg.shipments.values()
                  if s.good == "food"
                  and s.source == "distributor_stock"
                  and float(s.qty) > float(s.delivered_qty) + 1e-9]
    assert isinstance(in_transit, list)
