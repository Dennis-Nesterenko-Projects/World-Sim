"""Settling tests for GP17 live price reader (dispatch panel Q8, register 6048-6050).

Bar: E0 existence first (filed in the build report from live greps on the
parent — the suite runs on the build tree, so it cannot re-assert the
parent's zero state); E1 every delivered price signal consumed; E2 no new
channel; E3 delivered == consumed per seed exact; L1 this suite, both
seeds; L2 canonical A==B; L3 D20; L4 failed set == parent 34; L5
banned-names 3/3 + 61-pattern 0; L6 tamper; L7 no regression; S7
decision-effect divergence > 0. Both seeds 20261024 / 20261025. Pilot:
same canonical shape as test_capital_pool_settling.py _pilot (F5World in
HouseholdCashWorld, day-22 coal event, terminal true-up), plus per-day
captures of trust_signal and the GP17 diagnostics. The S7 trade table is
recorded by a _family_trade wrapper in _pilot (holdings delta around
each direct trade) — test-side only, so the parent measures identically
with no production log.

Parent digests below were measured on parent 2fed0dd6 by the builder's
parent probe (hidden_files/gp17-build-2026-12-11/parent-probe.py) with
this file's _pilot, run on the parent tree. A digest changes only if the
parent changes; re-measure + re-rule then, never silently re-pin.
"""
import hashlib
import json
from pathlib import Path

import pytest

from world_sim.neutral_gen import TOWN_IRON
from world_sim.towns_capital import TownsCapitalWorld

SEEDS = (20261024, 20261025)

# Parent digests — measured on parent 2fed0dd6 by the builder's parent
# probe 2026-12-11 ~08:50 PST (parent-digests.json). Commented reference
# only since the GP17 re-rule panel (register 6054-6056): S2 asserts the
# build pin below, never the parent pin. Never silently re-pin.
PARENT_TRUST_MD5 = {20261024: "9e87b0ae3da0ec4e5d1c1992bce72f87",
                    20261025: "25f633adbd9eb1cb0ef3265bfab07ace"}

# Build digests — trust table on build commit 23855e35, measured on the
# fresh 360d settling run by the builder 2026-12-11. Re-scoped S2 pin per
# the GP17 re-rule panel (register 6054-6056): the formation-timing shift
# (one family forms one day earlier) + ~1e-5 drift are downstream of the
# Q2-ruled decision effect; the faction branch is byte-identical (parent
# :507-508, build :520), so the drift is not a faction-path change.
# MATERIALS RE-PIN / RE-BASE (register 6099-6101, first move
# since the 6055 pin): trust table + reader-off trade reference
# re-measured on the materials tree by the attribution probe
# (build values below; maintain+grid+lantern-disabled control
# restored the prior trust pin and the prior reader-off 120d
# pin exact, both seeds — downstream of the ruled re-routes,
# no families/communication code touched). PARENT_* names kept
# (asserts verbatim); values are now the reader-off reference
# ON THE MATERIALS TREE. Prior pins, commented reference only:
# BUILD_TRUST_MD5 was ca39f895d06d93d65c103327831141c2 /
# d8e4148cbc6a269b44b0babab485426b; PARENT_TRADE_MD5 was
# 0b03abd1c21689da7cbc56940f5860ee / c59f40e20fd0cae66fdebe586a1a6c56;
# PARENT_TRADE_TOTALS was (18962, 299) / (18788, 268);
# PARENT_TRADE_MD5_120 was 91aa8a86c425b871b3568916e4178ba2 /
# 3efbfb1178c2a0971ea55c4eeb220000; PARENT_TRADE_TOTALS_120 was
# (12809, 99) / (12896, 99); PARENT_DELIVERED_120 was 718 / 718.
# S2 INVARIANT CONVERSION (L2 fail panel, register 6121-6123;
# probe hidden_files/step2-l2-build-2026-12-16/report.md remedy
# section): pin lineage 6055 -> 6094 materials re-pin -> L2 GP10
# sink move, seed 20261025 only. Enabled seed-25 trust_md5
# obtained 24aeeb61307a27b1af4855bf5175da15 is filed here as
# evidence, NEVER asserted. Attribution probe exact: sink-disabled
# control restores this pin both seeds, sink-only reproduces the
# obtained md5, parent both seeds pin exact. Probe trace seed 25:
# first closure day 229, first sink fire day 230, 9 fires,
# cumulative group debit 1.4876988529977098e-14 (closure groups
# near-zero size; direct disp_share delta -4.7e-20, town grievance
# delta 0.0 at first fire -- effect runs through group removal
# before displaced-group hardening), first trust divergence day
# 255, trust-sum enabled minus control +0.023935807908856077,
# final displaced stock 0.0 enabled vs 1.0436096431476471e-14
# control. Seed 20261024: 0 closures, 0 fires, pin exact enabled.
# S2 now asserts the pin as the sink-disabled control anchor plus
# fire/divergence/debit/direction invariants; no tolerance.
# 6432 re-pin: repair sink removal (payable-unpaid, cash retained)
# moved anchor trajectory; checker-derived both seeds.
# 6438 full BA3-off gating: anchor = true-parent values.
BUILD_TRUST_MD5 = {20261024: "b5ed36ec763b92672e1e1ee84ae771e0",
                   20261025: "1594fa88778f2ee34b69e40255ec1778"}
PARENT_TRADE_MD5 = {20261024: "2deca9cd5ac2c45bdb8a77837d3a2394",
                    20261025: "5b5097c320cb7aba5c2f726ff36fd27b"}
PARENT_TRADE_TOTALS = {20261024: (19046, 298),
                       20261025: (19796, 287)}  # (shares, buy-days)
PARENT_TRADE_MD5_120 = {20261024: "4d3f480367a1848f2747a45bcb9b00e7",
                        20261025: "8556c197837b141c45ef50ff72bca175"}
PARENT_TRADE_TOTALS_120 = {20261024: (12081, 99),
                           20261025: (12950, 99)}  # (shares, buy-days)
PARENT_DELIVERED_120 = {20261024: 718,
                        20261025: 718}  # price signals delivered, 120d


def _md5(obj):
    return hashlib.md5(
        json.dumps(obj, sort_keys=True).encode()).hexdigest()


def _fam_shares(fam, entity_id):
    """Total shares held by one family across all tickers."""
    key = f"FAM:{entity_id}"
    total = 0
    for held in fam.holdings.values():
        total += held.get(key, 0)
    return total


def _pilot(seed, days=360, sink_disabled=False, successor_off=False,
           food_link_off=False, l3_off=False,
           sponsor_penalty_off=False, pinned_off=False,
           grid_maint_off=False, grid_c_off=False,
           grid_d_off=False, grid_f1_off=False, h2_off=False,
           firms_off=False, trade_off=False, money_off=False,
           gov_off=False, eco_off=False, lane_a_off=False,
           lane_b_off=False, ba1_off=False, ba2_off=False,
           ba3_off=False, ba4_off=False):
    """Pilot (canonical shape) + GP17 captures. Returns the world plus
    trust table, trade table, delivered/consumed counts, and 120-day
    snapshots of both digests (equal to the finals on a 120-day run).
    The trade table is (day, family, shares-bought) per family-day,
    recorded by wrapping _family_trade and diffing FAM holdings around
    each call — 0 on a skip/early-return, since _family_trade only
    ever buys (exchange sales run in base.step, outside the call)."""
    from world_sim.f5_world import F5World
    from world_sim.household_cash import HouseholdCashWorld
    from world_sim.families import FamiliesWorld
    from world_sim.construction import ConstructionWorld
    f5 = F5World(seed=seed)
    world = HouseholdCashWorld(base=f5)
    fam = f5.housing.fam
    cw = f5.fertility.cw
    market = f5.market
    if ba1_off:
        # BA1: distributor facility/premises/storage/mirror
        # move trajectories by design; anchor off-set grows.
        market._ba1_off = True
    if ba2_off:
        # BA2: producer finished-stock/carry move trajectories
        # by design; anchor off-set grows (ba1 precedent).
        market._ba2_off = True
    if ba3_off:
        # BA3: entity-class purses/payables/shadow-stop move
        # trajectories by design; anchor off-set grows.
        market._ba3_off = True
        world._ba3_off = True
    if ba4_off:
        # BA4 (register 6452): margin-payer paired legs move
        # trajectories by design; anchor off-set grows, pins
        # unchanged (off == parent exact, pre-step flag).
        cw._ba4_off_flag = True
    if successor_off:
        # Register 6132 both-off control: one flag on the cw,
        # set before stepping; scan, links, kind-filter and
        # store shelf all revert to parent behaviour.
        market._successor_off = True
    if food_link_off:
        # Register 6157: production food paid-leg switch, set before
        # stepping. The shelf cap and validator stay live -- they're
        # ungated correctness, and the probe showed the shelf bound
        # writing unfilled rows without ever binding the target.
        market._food_paid_leg_off = True
    if l3_off:
        # Register 6168-6170 (Step 2 L3a, BUILD_TRUST_MD5 third
        # move): inter-town migration + selectivity + rental-fuel
        # fix move F5 trust/trade trajectories by design. The pin
        # stays exact only as an anchor whose off-set now also
        # includes _l3_off (parent whole: channels off, legacy
        # delta, rental fuel/replenishment, close clamp, L2 keys;
        # proof restored re-E0 anchors + runner 1422b381 exact).
        # Controls that isolate S1 also run l3_off on both sides,
        # or migration confounds wholesale. The sink control
        # keeps L3 live, matching the enabled pilot. No enabled
        # md5 asserted, no new literal.
        f5.fertility._find_obj("DemographicsWorld").exp._l3_off = True
    if sponsor_penalty_off:
        # Sponsor+penalty lane (register 6200-6204): distributor
        # sponsor pick/backstop + legacy-contract eligibility
        # move F5 trajectories by design. The pins stay exact
        # only as anchors whose off-set now also includes both
        # switches (off/off is parent-exact, proof cell 2).
        # Controls isolating S1 run it on both sides, or sponsor
        # churn confounds wholesale. The sink control keeps both
        # live, matching the enabled pilot. No enabled md5
        # asserted, no new literal.
        market._sponsor_off = True
        market._penalty_off = True
    if pinned_off:
        # Pinned-readers lane (stop-panel-refreshoff synthesis
        # 2026-12-22): live town-population readers move F5
        # trajectories by design. The pins stay exact only as
        # anchors whose off-set now also includes cw._pinned_off
        # (off == parent exact, B0 both seeds). Controls isolating
        # S1 run it on both sides, or reader churn confounds
        # wholesale. The sink control keeps readers live, matching
        # the enabled pilot. No enabled md5 asserted, no new
        # literal.
        cw._pinned_off = True
    if grid_maint_off:
        # Grid A fail panel (2026-12-23): grid maintenance moves
        # F5 trust/trade trajectories by design (sponsor-paid
        # repairs, warehouse demand term). The pins stay exact
        # only as anchors whose off-set now also includes
        # cw._grid_maint_off, which disables BOTH the market-day
        # need term and the execute path (parent whole). Controls
        # isolating S1 run it on both sides, or maintenance churn
        # confounds wholesale. The sink control keeps maintenance
        # live, matching the enabled pilot. No enabled md5
        # asserted, no new literal, no re-pin.
        cw._grid_maint_off = True
    if grid_c_off:
        # Grid C (register 6267/6269, auto-split panel2
        # 2026-12-23): permit need term moves F5 trajectories
        # by design; D pacing freeze split to own lane. Pins
        # stay exact only as anchors whose off-set also
        # includes _grid_c_off (off == parent exact). Controls
        # isolating S1/wholesale run it on both sides. No
        # enabled md5, no re-pin. Existence assert unchanged.
        cw._grid_c_off = True
    if grid_d_off:
        # Grid D (register 6271): freeze + food reclass move
        # F5 trajectories by design; pacing dropped bar 3,
        # cap-exclusion to F. Pins stay exact only as anchors
        # whose off-set also includes _grid_d_off (off ==
        # parent exact whole lane). Controls isolating S1 run
        # it on both sides. No enabled md5, no re-pin.
        # Existence assert unchanged byte-for-byte.
        cw._grid_d_off = True
    if grid_f1_off:
        # Grid F1 (register 6275): delivered-arm formation
        # gate moves F5 trajectories by design; cap-exclusion
        # not in F1, F2 not queued. Pins stay exact only as
        # anchors whose off-set also includes _grid_f1_off
        # (off == parent exact whole lane). Controls isolating
        # S1 run it on both sides. No enabled md5, no re-pin.
        # Existence assert unchanged byte-for-byte.
        cw._grid_f1_off = True
    if h2_off:
        # H2 (6279): live household billing moves F5 trust/trade
        # trajectories by design; pins exact only as anchors whose
        # off-set also includes _payments_off (H1 shadow exact).
        world._payments_off = True
    if firms_off:
        # Step 3 FIRMS (6284/6285): generator retirement moves
        # F5 trajectories by design; pins exact only as anchors
        # whose off-set also includes _firms_off (off == parent
        # exact). Controls isolating S1/reader run it on both
        # sides. No enabled md5, no re-pin.
        world._companies._firms_off = True
    if trade_off:
        # Step 4 TRADE (6287): enterprise payer debit moves
        # F5 trajectories by design; pins exact only as
        # anchors whose off-set also includes _trade_off
        # (off == parent exact). No enabled md5, no re-pin.
        world._companies._trade_off = True
    if money_off:
        # Step 5 MONEY (6290/6291): market household paid
        # leg moves F5 trajectories by design; pins exact
        # only as anchors whose off-set also includes
        # _money_off (off == parent exact). No re-pin.
        world._money_off = True
    if gov_off:
        # Step 6 GOVERNANCE (6294/6295): withholding-in-
        # gross moves F5 trajectories by design; pins exact
        # only as anchors whose off-set also includes
        # _gov_off (off == parent exact). No re-pin.
        world._companies._gov_off = True
    if eco_off:
        # Step 7 ECOLOGY (6297/6298): construction premium
        # moves F5 trajectories by design; pins exact only
        # as anchors whose off-set also includes _eco_off
        # (off == parent exact). No enabled md5, no re-pin.
        cw._eco_off = True
    if lane_a_off:
        # Remainders Lane A (register 6300): food free draw
        # paid + interface paid=due move trajectories by
        # design; pins exact only as anchors whose off-set
        # also includes _lane_a_off (off == parent exact).
        # Controls isolating S1 run it on both sides.
        world._lane_a_off = True
    if lane_b_off:
        # Remainders Lane B (register 6303): ops wage
        # credited moves trajectories by design; pins exact
        # only as anchors whose off-set also includes
        # _lane_b_off (off == parent exact). Controls
        # isolating S1 run it on both sides.
        world._lane_b_off = True
    companies = f5.fertility._find_obj("CompaniesWorld")
    food = f5.spine.food
    # Births STOP (register 6199): cash captured at scan time,
    # test-side, because the sponsor-wait event string overclaims
    # ("no sponsor holds $500" from code that checked exactly one
    # producer) and the food ops may close before day 360, taking
    # the evidence with them. Read-only: the wrapper inspects,
    # then calls the original untouched.
    sponsor_passes = []
    _orig_form = market._form_distributor

    def _recording_form(town, good, day, reg, scan):
        from world_sim.market import DISTRIBUTOR_SEED
        sellers = market._producers(town, good)
        producers = []
        for op in sellers:
            comp = reg.company_for_source(op.entity_id) if reg else None
            producers.append({
                "op_id": op.entity_id,
                "effective_capacity": float(op.effective_capacity),
                "company_id": comp.entity_id if comp else None,
                "cash": float(comp.cash) if comp else None})
        chosen = (max(sellers, key=lambda op: op.effective_capacity)
                  if sellers else None)
        sponsor = (reg.company_for_source(chosen.entity_id)
                   if chosen is not None and reg else None)
        events_before = len(market.events)
        formed = _orig_form(town, good, day, reg, scan)
        sponsor_passes.append({
            "day": day, "town": town, "good": good,
            "formation_path": scan.get("formation_path"),
            "cond1": bool(scan.get("cond1")),
            "cond3": bool(scan.get("cond3")),
            "mean_unfilled": float(scan.get("mean_unfilled") or 0.0),
            "producers": producers,
            "chosen_op_id": chosen.entity_id if chosen else None,
            "sponsor_id": sponsor.entity_id if sponsor else None,
            "sponsor_cash": float(sponsor.cash) if sponsor else None
            if not formed else None,
            "sponsor_cash_at_scan": (
                [q["cash"] for q in producers
                 if q["op_id"] == chosen.entity_id][0]
                if chosen is not None else None),
            "seed": float(DISTRIBUTOR_SEED),
            "formed": bool(formed),
            "events": list(market.events[events_before:])})
        return formed

    market._form_distributor = _recording_form
    trust_rows = []  # (day, entity_id, trust_signal)
    sink_fires = []  # (day, town, h, group_stock, group_debit)
    current_day = [0]
    trade_rows = []  # (day, entity_id, shares bought)
    orig_trade = FamiliesWorld._family_trade

    def _recording_trade(self, f):
        before = _fam_shares(self, f.entity_id)
        orig_trade(self, f)
        trade_rows.append(
            (self.day, f.entity_id,
             _fam_shares(self, f.entity_id) - before))

    FamiliesWorld._family_trade = _recording_trade
    orig_recruit = ConstructionWorld._recruit

    def _recording_recruit(self, town, total, skilled_share, bucket):
        # Test-only GP10 sink capture/control (panel S1.7/S2):
        # h = displaced ledger debit (displaced-first hires);
        # sink_disabled restores group sizes/list after the call,
        # neutralizing the group debit only -- ledger debit, flow
        # record and reader stay live. No production toggle.
        led = self.ledgers[town]
        led_before = led.displaced_lab + led.displaced_skilled
        groups_before = [(g, g.size) for g in self.displaced]
        stock_before = sum(sz for g, sz in groups_before
                           if g.location == town and sz > 0)
        res = orig_recruit(self, town, total, skilled_share, bucket)
        h = led_before - (led.displaced_lab + led.displaced_skilled)
        stock_after = sum(g.size for g in self.displaced
                          if g.location == town and g.size > 0)
        if h > 0 and stock_before > 0:
            sink_fires.append((current_day[0], town, h, stock_before,
                               stock_before - stock_after))
        if sink_disabled:
            for g, sz in groups_before:
                g.size = sz
            kept = [g for g, _ in groups_before]
            self.displaced = kept + [g for g in self.displaced
                                     if g not in kept]
        return res

    ConstructionWorld._recruit = _recording_recruit
    snap = {"trust_md5_120": None, "trade_md5_120": None}
    try:
        for day in range(1, days + 1):
            current_day[0] = day
            if day == 22:
                try:
                    world.base.fertility.cw.towns[TOWN_IRON].resources[
                        "coal"] = 100
                except Exception:
                    pass
            world.step()
            for fid, f in fam.families.items():
                trust_rows.append((day, fid, f.trust_signal))
            if day == 120:
                snap["trust_md5_120"] = _md5(sorted(trust_rows))
                snap["trade_md5_120"] = _md5(sorted(trade_rows))
    finally:
        FamiliesWorld._family_trade = orig_trade
        ConstructionWorld._recruit = orig_recruit
    if companies is not None and market is not None:
        companies.true_up_terminal(
            market.spot_sold_by_op, days,
            contract_by_op=getattr(market, "contract_sold_by_op", None),
            distributor_by_op=getattr(
                market, "distributor_bought_by_op", None))
    delivered = [s for s in fam.comm.signals_delivered
                 if s.kind == "price"]
    return {
        "seed": seed, "world": world, "fam": fam, "cw": cw,
        "market": market, "companies": companies, "food": food,
        "trust_md5": _md5(sorted(trust_rows)),
        "trade_md5": _md5(sorted(trade_rows)),
        "trade_shares": sum(s for _, _, s in trade_rows),
        "trade_days": len({d for d, _, s in trade_rows if s > 0}),
        "delivered": len(delivered),
        "consumed": getattr(fam, "_price_signals_consumed", 0),
        "trust_rows": trust_rows,
        "sink_fires": sink_fires,
        "displaced_final": sum(g.size for g in cw.displaced),
        "trust_sum": sum(r[2] for r in trust_rows),
        "successor_rows": list(
            getattr(market, "successor_sales", []) or []),
        "food_sale_rows": list(
            getattr(market, "food_sale_rows", []) or []),
        "sponsor_passes": sponsor_passes,
        "maint_rows": list(
            getattr(cw, "grid_maint_rows", []) or []),
        "trust_md5_120": snap["trust_md5_120"],
        "trade_md5_120": snap["trade_md5_120"],
    }


def _successor_identities(run):
    """Register 6132: the S1 wholesale mechanisms that moved
    the trust table, asserted as same-run identities -- every
    link cell live, debit == seller credit + tax per row,
    transport exit exactly 0, distributor and facility stock
    conserved per holder. No build literal anywhere."""
    rows = run["successor_rows"]
    cells = {}
    for link in ("warehouse_to_distributor", "distributor_to_store"):
        for good in ("tools", "housing_material"):
            sel = [r for r in rows if r["link"] == link
                   and r["good"] == good]
            qty = sum(float(r["qty"]) for r in sel)
            amt = sum(float(r["amount"]) for r in sel)
            assert qty > 0 and amt > 0, f"S1 cell {link}:{good} dead"
            cells[(link, good)] = qty
    for r in rows:
        # 6139: retail tax sits on top of the store credit, so
        # the debit is family_debit there; wholesale rows carry
        # no family_debit and amount is the debit (tax 0.0).
        _debit = float(r.get("family_debit", r["amount"]))
        assert abs(_debit - float(r["seller_received"])
                   - float(r["tax"])) <= 1e-6, "S1 debit != credit"
        if r["link"] != "store_to_household":
            assert float(r["tax"]) == 0.0, "resale row taxed"
        assert float(r["delivery_credit"]) == 0.0
    assert not [r for r in rows if r["link"] == "transport_exit"], \
        "S1 stock left inter-town"
    market, cw = run["market"], run["cw"]
    for d in market.distributors.values():
        expect = d.bought_total - d.sold_total - d.spoiled_total
        assert abs(d.stock - expect) <= 1e-6, \
            f"distributor {d.dist_id} stock not conserved"
    for fac in cw.facilities.values():
        if fac.kind not in ("distributor", "store"):
            continue
        for good in ("tools", "housing_material"):
            stock = float(fac.stock.get(good, 0.0))
            expect = (float(fac.bought.get(good, 0.0))
                      + float(fac.recycled.get(good, 0.0))
                      - float(fac.sold.get(good, 0.0))
                      - float(fac.loss.get(good, 0.0)))
            assert abs(stock - expect) <= 1e-6, \
                f"{fac.kind} {fac.entity_id} {good} identity"
            # Step 5 MONEY (6292): epsilon stock identity tol.
            assert -1e-6 <= stock <= float(
                fac.capacity.get(good, 0.0)) + 1e-6
    # Holder reconciliation: what stores bought of a wholesale
    # good is exactly what the distributor->store rows sold.
    for good in ("tools", "housing_material"):
        bought = sum(float(f.bought.get(good, 0.0))
                     for f in cw.facilities.values()
                     if f.kind == "store")
        assert abs(bought - cells[("distributor_to_store", good)]) \
            <= 1e-6, f"store {good} bought != successor rows"
    return cells


@pytest.fixture(scope="module", params=SEEDS)
def pilot(request):
    return _pilot(request.param)


def test_s1_reader_consumes_price_signals(pilot):
    assert pilot["delivered"] > 0, "S1: 0 price signals delivered"
    assert pilot["consumed"] > 0, "S1: 0 price signals consumed"
    assert pilot["consumed"] == pilot["delivered"], (
        f"E3: consumed {pilot['consumed']} != "
        f"delivered {pilot['delivered']}")


def test_s2_faction_path_unchanged(pilot):
    """Invariant conversion (register 6121-6123, extended
    6132, extended again 6157): the pin is retained exact
    only as a control anchor whose off-set grows with every
    new trajectory mover -- sink disabled, successor off,
    food paid leg off. The enabled run is asserted by
    attribution and identities, never by an asserted enabled
    md5 and never with tolerance. Every pairwise comparison
    differs in exactly one switch, which is why there are two
    controls: the successor control also runs food-off, or its
    divergence confounds wholesale with food after the first
    food sale; the sink control keeps food live in both runs,
    so the food effect cancels. The gate-630 probe restored
    both pins exact with the food flag added, first trust
    divergence day 34 against a first link day 33, and found
    the sink firing on neither seed now (final displaced
    stock 0.0, enabled identical to sink-disabled). The
    no-fire branch below is designed, but it means the sink
    attribution currently proves nothing live -- said plainly
    rather than implied away. Magnitudes file in probe and
    gate evidence, never asserted."""
    import math
    seed = pilot["seed"]
    anchor = _pilot(seed, sink_disabled=True, successor_off=True,
                    ba1_off=True, ba2_off=True, ba3_off=True, ba4_off=True,
                    food_link_off=True, l3_off=True,
                    sponsor_penalty_off=True, pinned_off=True,
                    grid_maint_off=True, grid_c_off=True,
                    grid_d_off=True,
                        grid_f1_off=True, h2_off=True,
                    firms_off=True, trade_off=True, money_off=True, gov_off=True, eco_off=True, lane_a_off=True, lane_b_off=True)
    succ_control = _pilot(seed, sink_disabled=True, ba1_off=True,
                          ba2_off=True, ba3_off=True, ba4_off=True,
                          food_link_off=True,
                          l3_off=True, sponsor_penalty_off=True,
                          pinned_off=True, grid_maint_off=True,
                          grid_c_off=True, grid_d_off=True,
                        grid_f1_off=True, h2_off=True,
                          firms_off=True, trade_off=True, money_off=True, gov_off=True, eco_off=True, lane_a_off=True, lane_b_off=True)
    control = _pilot(seed, sink_disabled=True)
    # (a) Anchor exact, both seeds, no S1 row and no paid store
    # food row at all -- while the enabled run has them, so an
    # anchor that restores the pin because the link is dead
    # everywhere can't pass quietly.
    assert anchor["trust_md5"] == BUILD_TRUST_MD5[seed], (
        "S2: control anchor moved vs ruled pin")
    assert anchor["successor_rows"] == []
    # Grid maint dead in anchor, live enabled: an anchor that
    # restores the pin because maintenance is dead everywhere
    # can't pass quietly (fail panel Q1).
    assert anchor["maint_rows"] == [], (
        "S2: grid maintenance row inside the maint-off anchor")
    assert pilot["maint_rows"], (
        "S2: grid maintenance dead in the enabled pilot")
    assert not [r for r in anchor["food_sale_rows"]
                if r["buyer_kind"] == "store"], (
        "S2: paid store food row inside the food-off anchor")
    # Births STOP (register 6198-6200): seed 20261025 keeps the
    # unconditional existence assert -- that single measured fact
    # is what stops "dead everywhere" from passing, and the seed
    # choice is measured, not principled. If a future mover flips
    # which seed lives, that's a STOP and a panel, never a quiet
    # edit here. Both seeds then get the same conditional
    # accounting, so a dead link must prove its named cause and
    # no other. Dead-branch expiry: the sponsor-fragility lane
    # (census-first, pre-1080d) inherits this node by name and
    # either restores existence across both seeds or reports why
    # it still can't; a disjunction with no expiry is how a dead
    # link becomes permanent.
    store_food = [r for r in pilot["food_sale_rows"]
                  if r["buyer_kind"] == "store"]
    if seed == 20261025:
        assert store_food, "S2: food link dead live on seed 20261025"
    food_passes = [q for q in pilot["sponsor_passes"]
                   if q["good"] == "food"]
    formed = [q for q in food_passes if q["formed"]]
    waits = [q for q in food_passes if not q["formed"]]
    sponsor_waits = [
        q for q in waits
        if q["sponsor_cash_at_scan"] is None
        or q["sponsor_cash_at_scan"] < q["seed"]]
    other_waits = [q for q in waits if q not in sponsor_waits]
    # Every pass is a formation or a named wait, on both seeds:
    # a staff wait carries its event, a sponsor wait carries the
    # chosen sponsor's measured cash. No silent third outcome.
    assert len(food_passes) == len(waits) + len(formed)
    for q in other_waits:
        assert any("headroom" in e for e in q["events"]), (
            f"S2: food pass day {q['day']} vanished into an "
            f"unrecorded path: {q}")
    if food_passes:
        assert all(q["cond1"] and q["cond3"]
                   and q["mean_unfilled"] > 0 for q in food_passes), (
            "S2: food pass without demand and a producer")
    if not store_food:
        # The dead branch. Relations with floors, never the
        # observed trajectory: exact pass counts are merge-time
        # evidence, and asserting them rebuilds the fragile bar
        # that caused the STOP. Nobody asserts every producer
        # held under the seed either -- unmeasured, and a
        # runner-up holding it is the sponsor lane's evidence,
        # recorded in the wrapper rather than barred here.
        assert len(food_passes) >= 5, (
            f"S2: dead food link with only {len(food_passes)} "
            "niche passes -- collapse, not a sponsor cliff")
        assert len(sponsor_waits) == len(waits), (
            "S2: dead food link, but not every wait is the "
            f"sponsor cliff: {other_waits}")
        assert formed == [], "S2: distributor formed, never sold"
        assert not [d for d in pilot["market"].distributors.values()
                    if d.good == "food"], "S2: food distributor live"
        assert {q["op_id"] for q in food_passes
                for q in q["producers"]}, "S2: no food op ever formed"
    # (b) S1 attribution: links live under the identities,
    # trust rows identical exact before the first link day,
    # divergence on/after it. Sink disabled and food off on
    # both sides, so the wholesale channel really is the only
    # difference (6157 -- food live here would confound it
    # after the first food sale).
    _successor_identities(pilot)
    assert succ_control["successor_rows"], "S2: S1 links dead"
    assert succ_control["trust_md5"] != anchor["trust_md5"], (
        "S2: S1 changed no trust row -- attribution vacuous")

    def _by_day(rows):
        out = {}
        for day, fid, sig in rows:
            out.setdefault(day, []).append((fid, sig))
        return {d: sorted(v) for d, v in out.items()}

    ct, an = (_by_day(succ_control["trust_rows"]),
              _by_day(anchor["trust_rows"]))
    first_link = min(int(r["day"])
                     for r in succ_control["successor_rows"])
    for day in range(1, first_link):
        assert ct.get(day) == an.get(day), (
            f"S2: trust diverged day {day} before first S1 "
            f"link day {first_link}")
    divergence = min(d for d in ct if ct[d] != an.get(d))
    assert divergence >= first_link, (
        f"S2: first divergence {divergence} before first "
        f"S1 link {first_link}")
    # (c) Per-fire debit identity exact, both seeds.
    fires = pilot["sink_fires"]
    for day, town, h, stock, debit in fires:
        assert abs(debit - min(h, stock)) <= 1e-6, (
            f"S2: group debit {debit} != min(h, stock) "
            f"{min(h, stock)} day {day}")
    # (d) Trust-row structure well-formed, signals finite.
    for day, fid, sig in pilot["trust_rows"]:
        assert 1 <= day <= 360 and math.isfinite(sig), (
            "S2: malformed trust row")
    if not fires:
        # Sink never fires: enabled and sink-disabled agree
        # exact (food live in both), so the sink moved nothing.
        # This is the branch both seeds take since the food leg
        # (6157); it asserts an equality, not sink coverage.
        assert pilot["trust_md5"] == control["trust_md5"], (
            "S2: no sink fire, yet enabled != sink-disabled")
        return
    # (e) Divergence with fires > 0, never unexplained.
    assert sum(f[4] for f in fires) > 0, (
        "S2: cumulative group debit not > 0")
    assert pilot["trust_md5"] != control["trust_md5"], (
        "S2: sink fired, yet enabled did not diverge")
    en = _by_day(pilot["trust_rows"])
    ct = _by_day(control["trust_rows"])  # sink control, food live
    first_fire = min(f[0] for f in fires)
    for day in range(1, first_fire):
        assert en.get(day) == ct.get(day), (
            f"S2: trust rows diverged day {day} before first "
            f"sink fire day {first_fire}")
    divergence = min(d for d in en if en[d] != ct.get(d))
    assert divergence >= first_fire, (
        f"S2: first divergence {divergence} before first fire "
        f"{first_fire}")
    # (f) Final displaced stock strictly lower: the mechanism.
    # The trust aggregate's sign is NOT asserted -- it has now
    # flipped twice across trajectories (L2 near-zero positive,
    # successor S1 negative, S2 retail positive again by a
    # near-zero margin, attribution probe in the S2 build
    # report), so a signed pin would be a trajectory literal.
    # What holds: rows diverge only on/after the first fire
    # (above) and the aggregate actually moves.
    assert pilot["trust_sum"] != control["trust_sum"], (
        "S2: sink fired, yet trust aggregate did not move")
    assert pilot["displaced_final"] < control["displaced_final"], (
        "S2: final displaced stock not lower vs control")


def test_s3_determinism(pilot):
    again = _pilot(pilot["seed"], days=120)
    assert again["trust_md5"] == pilot["trust_md5_120"], (
        "S3: trust table not deterministic at 120d")
    assert again["trade_md5"] == pilot["trade_md5_120"], (
        "S3: trade table not deterministic at 120d")


def test_s4_no_new_writer():
    src = Path("world_sim/families.py").read_text()
    assert "signals_delivered.append" not in src, (
        "S4: new signals_delivered append in families.py")
    assert "signals_delivered.extend" not in src, (
        "S4: new signals_delivered extend in families.py")
    assert "DelayedSignal(" not in src, (
        "S4: new DelayedSignal construction in families.py")


def test_s5_cursor_invariant(pilot):
    fam = pilot["fam"]
    assert fam._signals_cursor == len(fam.comm.signals_delivered), (
        f"S5: cursor {fam._signals_cursor} != "
        f"len {len(fam.comm.signals_delivered)}")


def test_s6a_emission_break_fails_s1(monkeypatch):
    """Break emission (drop price signals before they queue) -> the
    reader consumes nothing -> S1's count > 0 FAILS. The 120-day
    parent delivered count pinned alongside proves the break is
    non-vacuous (prices were flowing by day 120)."""
    from world_sim.communication import CommunicationLayer
    orig_step = CommunicationLayer.step

    class _DropPrice(list):
        def append(self, item):
            if getattr(item, "kind", None) != "price":
                super().append(item)

    def _step_no_price(self, day):
        self.signals_queued = _DropPrice(self.signals_queued)
        orig_step(self, day)

    monkeypatch.setattr(CommunicationLayer, "step", _step_no_price)
    for seed in SEEDS:
        assert PARENT_DELIVERED_120[seed] > 0, (
            "S6a vacuous: parent delivered 0 price signals by 120d")
        res = _pilot(seed, days=120)
        assert res["delivered"] == 0, (
            f"S6a: price still delivered with emission cut (seed {seed})")
        assert res["consumed"] == 0, (
            f"S6a: price still consumed with emission cut (seed {seed})")


def test_s6b_reader_break_fails_s7(monkeypatch):
    """Break the reader (force the sizing guard to live price on every
    trade) -> trade outcomes reproduce the parent exactly under
    the successor both-off control -> S7's divergence is 0, i.e.
    S7 FAILS. Proves S7 bites when the reader contributes
    nothing. Register 6132: the 120-day pin is the both-off
    anchor only; with the wholesale channel live the same
    reader-off run must carry S1 rows and trade differently,
    so the S1 cash movement is named, never absorbed into a
    new literal. Composes with _pilot's recording wrapper: the
    recording wrapper wraps this clearing wrapper."""
    from world_sim.families import FamiliesWorld
    orig_trade = FamiliesWorld._family_trade

    def _trade_no_reader(self, fam):
        fam.latest_delivered_price = None
        return orig_trade(self, fam)

    monkeypatch.setattr(FamiliesWorld, "_family_trade", _trade_no_reader)
    for seed in SEEDS:
        assert PARENT_TRADE_TOTALS_120[seed][0] > 0, (
            "S6b vacuous: parent traded 0 shares by 120d")
        anchor = _pilot(seed, days=120, successor_off=True,
                        ba1_off=True, ba2_off=True, ba3_off=True, ba4_off=True, l3_off=True,
                        sponsor_penalty_off=True, pinned_off=True,
                        grid_maint_off=True, grid_c_off=True,
                        grid_d_off=True,
                        grid_f1_off=True, h2_off=True,
                        firms_off=True, trade_off=True, money_off=True, gov_off=True, eco_off=True, lane_a_off=True, lane_b_off=True)
        assert anchor["trade_md5"] == PARENT_TRADE_MD5_120[seed], (
            f"S6b: reader-off both-off diverged from parent "
            f"(seed {seed})")
        assert anchor["successor_rows"] == []
        assert anchor["maint_rows"] == [], (
            "S6b: grid maintenance row inside the maint-off anchor")
        live = _pilot(seed, days=120, ba1_off=True, ba2_off=True, ba3_off=True, ba4_off=True,
                      l3_off=True,
                      sponsor_penalty_off=True, pinned_off=True,
                      grid_maint_off=True, grid_c_off=True,
                      grid_d_off=True,
                        grid_f1_off=True, h2_off=True,
                      firms_off=True, trade_off=True, money_off=True, gov_off=True, eco_off=True, lane_a_off=True, lane_b_off=True)
        rows = live["successor_rows"]
        assert rows, f"S6b: S1 links dead by 120d (seed {seed})"
        for r in rows:
            _debit = float(r.get("family_debit", r["amount"]))
            assert abs(_debit
                       - float(r["seller_received"])
                       - float(r["tax"])) <= 1e-6, \
                "S6b: S1 debit != credit"
        assert live["trade_md5"] != anchor["trade_md5"], (
            f"S6b: wholesale cash changed no family trade "
            f"(seed {seed})")
        assert live["delivered"] == anchor["delivered"] > 0


def test_s7_decision_effect_divergence(pilot):
    seed = pilot["seed"]
    assert pilot["trade_md5"] != PARENT_TRADE_MD5[seed], (
        "S7: zero divergence — reader changed no family trade (Q7); "
        f"build shares {pilot['trade_shares']} over "
        f"{pilot['trade_days']} buy-days, parent "
        f"{PARENT_TRADE_TOTALS[seed]}")
