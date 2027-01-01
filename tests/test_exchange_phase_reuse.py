"""Tier A item 9: exchange phase reuse + harness light_sample dedup.

Phase reuse must be exact: the prebuilt operating list, status map,
and (full-list index, listing) entries built after the listing phase
must give identical trading, dividend, and delisting outcomes to the
original per-phase scans, and the listed-company set must give
identical listing decisions. Direct calls without the prebuilt
arguments keep the original scans (existing tests rely on that).
"""
import copy


from world_sim.exchange import ExchangeWorld


def _run_exchange(days=30):
    w = ExchangeWorld(seed=20261024)
    for _ in range(days):
        w.step()
    # BA4 remedy 6455 live-branch fixture: canonical
    # listings0 (margin-mint profit abolished); disclosed
    # eligible fixture companies incorporate/list/trade
    # through live writers, phase reuse checked live.
    from world_sim.companies import Company
    from world_sim.neutral_gen import TOWN_IRON
    assert len(w.listings) == 0
    for i in range(6):
        comp = Company(
            entity_id=f"fixture_company_{i}",
            name=f"fixture_company_{i}", town=TOWN_IRON,
            kind="construction", sector="Tools", cash=5000.0,
            profit_total=1000.0, workforce=20.0)
        assert w.eligible(comp)
        w.registry.add(comp)
    w.step()
    assert len(w.listings) > 0
    assert len(w.trades_list) > 0
    return w


def _exchange_snapshot(w):
    ex = w
    return {
        "listings": [(l.entity_id, l.company_id, l.ticker, l.status,
                      round(l.price, 6), l.trades_total,
                      round(l.dividends_total, 4)) for l in ex.listings],
        "trades": len(ex.trades_list),
        "dividends_total": round(sum(l.dividends_total for l in ex.listings), 4),
        "dividend_tax_total": round(ex.dividend_tax_total, 4),
        "gain_tax_total": round(ex.gain_tax_total, 4),
        "delisted": list(ex.delisted),
        "holdings": {t: dict(h) for t, h in sorted(ex.holdings.items())},
    }


def test_phase_structures_equal_live_scans():
    w = _run_exchange(30)
    op = w.operating_listings()
    status = {l.entity_id: w._entity_status(l) for l in op}
    entries = [(i, l) for i, l in enumerate(w.listings)
               if l.status == "listed"]
    assert [l.entity_id for l in op] == [l.entity_id for _, l in entries]
    for l in op:
        assert status[l.entity_id] == w._entity_status(l)
    for i, l in entries:
        assert w.listings[i] is l
    listed_ids = {l.company_id for l in w.listings if l.status == "listed"}
    # The step-local set in _step_exchange is exactly this set:
    # every listed listing's company is in it, nothing else is.
    assert listed_ids == {l.company_id for l in op}
    assert all(l.status == "listed" for l in op)


def test_trading_prebuilt_equals_scan():
    base = _run_exchange(30)
    a = copy.deepcopy(base)
    b = copy.deepcopy(base)
    op = b.operating_listings()
    status = {l.entity_id: b._entity_status(l) for l in op}
    entries = [(i, l) for i, l in enumerate(b.listings)
               if l.status == "listed"]
    a._step_trading()
    b._step_trading(op_entries=entries, status_map=status)
    assert _exchange_snapshot(a) == _exchange_snapshot(b)


def test_dividends_prebuilt_equals_scan():
    base = _run_exchange(30)
    a = copy.deepcopy(base)
    b = copy.deepcopy(base)
    op = b.operating_listings()
    status = {l.entity_id: b._entity_status(l) for l in op}
    a._step_dividends()
    b._step_dividends(op_list=op, status_map=status)
    assert _exchange_snapshot(a) == _exchange_snapshot(b)


def test_delistings_prebuilt_equals_scan():
    base = _run_exchange(30)
    a = copy.deepcopy(base)
    b = copy.deepcopy(base)
    # Force one corporation listing's entity closed on both copies:
    # close every member company of the first corp listing.
    for w in (a, b):
        for l in w.listings:
            if l.is_corporation:
                corp = w.registry.corporations.get(l.company_id)
                if corp is not None:
                    for m in corp.member_ids:
                        c = w.registry.companies.get(m)
                        if c is not None:
                            c.status = "closed"
                    break
    op = b.operating_listings()
    status = {l.entity_id: b._entity_status(l) for l in op}
    a._step_delistings()
    b._step_delistings(op_list=op, status_map=status)
    assert _exchange_snapshot(a) == _exchange_snapshot(b)
    assert a.delisted and b.delisted


def test_harness_new_package_sample_eco_reuse():
    # The dedup: _new_package_sample with the economy dict
    # light_sample already computed must equal the independent
    # _layer_totals() call it used to make.
    from runners import run_long_run as h
    from world_sim.bail_prison import BailWorld

    w = BailWorld(seed=20261024)
    for _ in range(30):
        w.step()
    refs = h.Refs(w)
    tt = w.totals()
    eco_t = h._layer_totals(w, refs, "EconomyWorld")
    a = h._new_package_sample(w, refs, tt)
    b = h._new_package_sample(w, refs, tt, eco_totals=eco_t)
    assert a == b
    assert a["debt_principal_total"] == b["debt_principal_total"]
    assert a["debt_net_position_total"] == b["debt_net_position_total"]
