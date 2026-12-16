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


def _pilot(seed, days=360):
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
    f5 = F5World(seed=seed)
    world = HouseholdCashWorld(base=f5)
    fam = f5.housing.fam
    cw = f5.fertility.cw
    market = f5.market
    companies = f5.fertility._find_obj("CompaniesWorld")
    food = f5.spine.food
    trust_rows = []  # (day, entity_id, trust_signal)
    trade_rows = []  # (day, entity_id, shares bought)
    orig_trade = FamiliesWorld._family_trade

    def _recording_trade(self, f):
        before = _fam_shares(self, f.entity_id)
        orig_trade(self, f)
        trade_rows.append(
            (self.day, f.entity_id,
             _fam_shares(self, f.entity_id) - before))

    FamiliesWorld._family_trade = _recording_trade
    snap = {"trust_md5_120": None, "trade_md5_120": None}
    try:
        for day in range(1, days + 1):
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
        "trust_md5_120": snap["trust_md5_120"],
        "trade_md5_120": snap["trade_md5_120"],
    }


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
    assert pilot["trust_md5"] == BUILD_TRUST_MD5[pilot["seed"]], (
        "S2: trust_signal table moved vs ruled build pin")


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
    trade) -> trade outcomes reproduce the parent exactly -> S7's
    divergence is 0, i.e. S7 FAILS. Proves S7 bites when the reader
    contributes nothing. Composes with _pilot's recording wrapper:
    the recording wrapper wraps this clearing wrapper."""
    from world_sim.families import FamiliesWorld
    orig_trade = FamiliesWorld._family_trade

    def _trade_no_reader(self, fam):
        fam.latest_delivered_price = None
        return orig_trade(self, fam)

    monkeypatch.setattr(FamiliesWorld, "_family_trade", _trade_no_reader)
    for seed in SEEDS:
        assert PARENT_TRADE_TOTALS_120[seed][0] > 0, (
            "S6b vacuous: parent traded 0 shares by 120d")
        res = _pilot(seed, days=120)
        assert res["trade_md5"] == PARENT_TRADE_MD5_120[seed], (
            f"S6b: reader-off run diverged from parent (seed {seed})")


def test_s7_decision_effect_divergence(pilot):
    seed = pilot["seed"]
    assert pilot["trade_md5"] != PARENT_TRADE_MD5[seed], (
        "S7: zero divergence — reader changed no family trade (Q7); "
        f"build shares {pilot['trade_shares']} over "
        f"{pilot['trade_days']} buy-days, parent "
        f"{PARENT_TRADE_TOTALS[seed]}")
