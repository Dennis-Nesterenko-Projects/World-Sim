"""Sponsor lane scenarios (register 6202-6204), PRE-REBASE/PRE-L5.

Constructed states, real paths: the real _producers over real
operations, a real CompanyRegistry, the real _niche_scan_record,
_successor_scan_ok, _form_distributor and cw._debit_sponsor.
Nothing here stubs the picker or the producers, so a scenario
can't pass by agreeing with its own fake. The only constructed
seam is the world shell itself (a bare ConstructionWorld with
the dicts these paths read, plus, where a test says so, a live
town treasury in the governments cache).

What these carry, and what they don't: the job-existence
condition blocked zero canonical formations on master and every
canonical formation lands at the 2-staff floor under supply
sizing, so these scenarios are what keep the condition and the
staff formula from being constants in disguise. No test here
asserts a distributor survives, operates at a horizon, or
exists on a seed. Distributors still mostly die -- E0's
floor-staff counterfactual moves handling-covers-wages from
5/16 to 5/16 on seed 24 and 2/21 to 3/21 on seed 25 -- and
this lane isn't a survival fix.
"""

import math
from types import SimpleNamespace

from world_sim.companies import Company, CompanyRegistry
from world_sim.construction import (
    CFacility, ConstructionWorld, SponsorDecision, TownLedger,
    sponsor_total_check)
from world_sim.market import (
    BASE_HANDLING, DISTRIBUTOR_MIN_STAFF, DISTRIBUTOR_SEED,
    DISTRIBUTOR_UNITS_PER_STAFF, FORMATION_WAIT_REASONS,
    SUCCESSOR_BLOCK_REASONS, MarketWorld)

TOWN = "t0"
GOV_ID = "town_t0"


class _Treasury:
    """A live town government treasury, deficits included."""

    def __init__(self, treasury):
        self.treasury = float(treasury)

    def add_spending(self, amount):
        self.treasury -= float(amount)

    def add_revenue(self, amount):
        self.treasury += float(amount)


def _world():
    m = object.__new__(MarketWorld)
    cw = object.__new__(ConstructionWorld)
    cw.operations = {}
    cw.lines = {}
    cw.facilities = {}
    cw.ledgers = {TOWN: TownLedger(population=100000.0)}
    cw.sponsor_decisions = []
    cw._fallback_treasuries = {}
    reg = CompanyRegistry()
    cw.company_registry = reg
    m.cw = cw
    m.base = None
    m.events = []
    m._counter = 0
    m.day = 0
    m._init_state()
    return m, reg


def _live_treasury(m, treasury=-240000.0):
    gov = _Treasury(treasury)
    m.cw._gov_world_cache = SimpleNamespace(
        unified=SimpleNamespace(cw=m.cw), governments={GOV_ID: gov})
    return gov


def _producer(m, reg, n, capacity, cash, good="food",
              kind="construction", status="operating"):
    op = SimpleNamespace(
        entity_id=f"op_{n}", town=TOWN, output=good,
        kind="enterprise", capacity=float(capacity),
        condition=1.0, tool_stock=0.0, tool_required=0.0,
        inputs={}, effective_capacity=float(capacity))
    m.cw.operations[op.entity_id] = op
    comp = Company(
        entity_id=f"company_{n}", name=f"{TOWN} {good} producer {n}",
        town=TOWN, kind=kind, source_id=op.entity_id,
        cash=float(cash), cash_start=float(cash), status=status)
    reg.add(comp)
    return op, comp


def _live_pair(m, comp, good="food"):
    """Allocation history, so cond3 reads a live producer."""
    m.pair_history[("buyer_1", comp.entity_id, good, TOWN)] = [
        SimpleNamespace(fulfilled=10.0)]


def _hist(supply=10.0, demand=100.0, days=30, clearing=2.0):
    # h = (day, balance, unmet, demand, clearing, shortage,
    # surplus, backlog_open), the tuple _market_day appends.
    if not isinstance(supply, (list, tuple)):
        supply = [float(supply)] * days
    if not isinstance(demand, (list, tuple)):
        demand = [float(demand)] * len(supply)
    return [(i + 1, s - d, max(0.0, d - s), d, clearing,
             s < d, s > d, 0.0)
            for i, (s, d) in enumerate(zip(supply, demand))]


def _scan(m, reg, good="food", supply=10.0, demand=100.0, hist=None):
    hist = _hist(supply, demand) if hist is None else hist
    return m._niche_scan_record(
        TOWN, good, hist[-1][0], hist, hist[-1][1], reg)


def _warehouse_and_store(m, good="tools", stock=100.0, capacity=500.0):
    m.cw.facilities["wh_1"] = CFacility(
        entity_id="wh_1", town=TOWN, kind="warehouse",
        owner_id="company_wh", owner_kind="company",
        capacity={good: 1000.0}, stock={good: float(stock)},
        provisions={"covered", "dry"}, status="operating")
    m.cw.facilities["store_1"] = CFacility(
        entity_id="store_1", town=TOWN, kind="store",
        owner_id="company_store", owner_kind="company",
        capacity={good: float(capacity)}, stock={},
        provisions={"covered", "dry"}, status="operating")


def _only_distributor(m):
    assert len(m.distributors) == 1
    return next(iter(m.distributors.values()))


def _seed_rows(m):
    return [r for r in m.cw.sponsor_decisions
            if r.decision_kind == "seed"]


# -- the shared picker ---------------------------------------------------


def test_runner_up_rescues_flow_formation():
    m, reg = _world()
    _op, big = _producer(m, reg, 1, capacity=100, cash=100)
    _op, runner = _producer(m, reg, 2, capacity=50, cash=5000)
    # Richer but smaller: max cash is the wrong rule, and this
    # producer is what makes that tamper bite here.
    _op, rich_small = _producer(m, reg, 3, capacity=10, cash=99999)
    scan = _scan(m, reg)
    assert m._form_distributor(TOWN, "food", 30, reg, scan)
    d = _only_distributor(m)
    assert d.sponsor_id == runner.entity_id
    assert d.sponsor_kind == "company"
    assert d.sponsor_rule == "company-pick"
    assert runner.cash == 5000 - DISTRIBUTOR_SEED
    assert big.cash == 100
    assert rich_small.cash == 99999
    rows = _seed_rows(m)
    assert len(rows) == 1
    assert rows[0].sponsor_id == runner.entity_id
    assert rows[0].sponsor_kind == "company"
    assert rows[0].rule_fired == "company-pick"
    assert rows[0].amount == DISTRIBUTOR_SEED
    assert rows[0].sponsor_cash_before == 5000.0
    assert rows[0].sponsor_cash_after == 4500.0
    assert m.mkt_seed_in_total == m.mkt_seed_out_total == DISTRIBUTOR_SEED
    assert scan["sponsor_id"] == runner.entity_id
    assert scan["wait_reason"] == ""


def test_qualified_old_pick_stays_the_sponsor():
    # Where the parent's max-capacity producer qualified, the
    # picker returns that same producer.
    m, reg = _world()
    _op, big = _producer(m, reg, 1, capacity=100, cash=600)
    _producer(m, reg, 2, capacity=50, cash=50000)
    assert m._form_distributor(TOWN, "food", 30, reg, _scan(m, reg))
    assert _only_distributor(m).sponsor_id == big.entity_id
    assert big.cash == 600 - DISTRIBUTOR_SEED


def test_capacity_tie_keeps_existing_max_order():
    # 52 census attempts tied exactly at the top; a new sort
    # would move canonical picks for no reason.
    m, reg = _world()
    _op, first = _producer(m, reg, 1, capacity=50, cash=5000)
    _producer(m, reg, 2, capacity=50, cash=9000)
    assert m._form_distributor(TOWN, "food", 30, reg, _scan(m, reg))
    assert _only_distributor(m).sponsor_id == first.entity_id


def test_runner_up_rescues_successor_gate_and_formation():
    # The duplicate pick at the successor gate is gone: a builder
    # who fixed only _form_distributor fails here.
    m, reg = _world()
    _warehouse_and_store(m)
    m._last_clearing[(TOWN, "tools")] = 10.0
    _op, big = _producer(m, reg, 1, capacity=100, cash=94, good="tools")
    _op, runner = _producer(
        m, reg, 2, capacity=50, cash=3764, good="tools")
    scan = _scan(m, reg, good="tools", supply=10.0, demand=1000.0)
    assert m._successor_scan_ok(TOWN, "tools", 30, scan, reg)
    assert scan["block_reason"] == ""
    assert scan["sponsor_id"] == runner.entity_id
    scan["formation_path"] = "warehouse-channel"
    assert m._form_distributor(TOWN, "tools", 30, reg, scan)
    d = _only_distributor(m)
    assert d.sponsor_id == runner.entity_id
    assert d.status == "pending"  # premises, as before
    assert runner.cash == 3764 - DISTRIBUTOR_SEED
    assert big.cash == 94


# -- the town-government backstop ----------------------------------------


def test_all_producers_poor_town_government_seeds_live_treasury():
    m, reg = _world()
    gov = _live_treasury(m, treasury=-240000.0)
    _op, a = _producer(m, reg, 1, capacity=100, cash=64)
    _op, b = _producer(m, reg, 2, capacity=50, cash=10)
    assert m._form_distributor(TOWN, "food", 30, reg, _scan(m, reg))
    d = _only_distributor(m)
    # Deficits included: town treasuries already sit deep
    # negative and sponsor everything else.
    assert gov.treasury == -240000.0 - DISTRIBUTOR_SEED
    assert d.sponsor_id == GOV_ID
    assert d.sponsor_name == GOV_ID  # nobody invents a display name
    assert d.sponsor_kind == "government"
    assert d.sponsor_rule == "government-backstop"
    assert (a.cash, b.cash) == (64.0, 10.0)
    rows = _seed_rows(m)
    assert len(rows) == 1
    assert rows[0].sponsor_id == GOV_ID
    assert rows[0].sponsor_kind == "government"
    assert rows[0].rule_fired == "government-backstop"
    assert rows[0].amount == DISTRIBUTOR_SEED
    assert rows[0].sponsor_cash_before == -240000.0
    assert rows[0].sponsor_cash_after == -240500.0
    assert m.mkt_seed_in_total == m.mkt_seed_out_total == DISTRIBUTOR_SEED
    # The no-sponsor counter files 0 rather than disappearing.
    assert set(m.formation_wait_counts) == set(FORMATION_WAIT_REASONS)
    assert m.formation_wait_counts["no_sponsor"] == 0


def test_backstop_on_bare_world_fallback_ledger():
    # No GovernmentsWorld attached: cw._debit_sponsor carries the
    # fallback ledger, so there's no "no government either" case.
    m, reg = _world()
    _producer(m, reg, 1, capacity=100, cash=0)
    assert m._form_distributor(TOWN, "food", 30, reg, _scan(m, reg))
    assert m.cw._fallback_treasuries[GOV_ID] == -DISTRIBUTOR_SEED
    assert _only_distributor(m).sponsor_kind == "government"


def test_rich_lantern_never_sponsors():
    # Lantern cash is a mirror; debiting it would show the seed
    # spent and not spent at once.
    m, reg = _world()
    _op, lantern = _producer(
        m, reg, 1, capacity=1000, cash=1000000, kind="lantern")
    _op, real = _producer(m, reg, 2, capacity=10, cash=1000)
    assert m._form_distributor(TOWN, "food", 30, reg, _scan(m, reg))
    assert _only_distributor(m).sponsor_id == real.entity_id
    assert lantern.cash == 1000000.0

    m, reg = _world()
    gov = _live_treasury(m, treasury=10000.0)
    _op, lantern = _producer(
        m, reg, 1, capacity=1000, cash=1000000, kind="lantern")
    _producer(m, reg, 2, capacity=10, cash=10)
    assert m._form_distributor(TOWN, "food", 30, reg, _scan(m, reg))
    assert _only_distributor(m).sponsor_id == GOV_ID
    assert lantern.cash == 1000000.0
    assert gov.treasury == 10000.0 - DISTRIBUTOR_SEED


def test_closed_rich_producer_never_sponsors():
    m, reg = _world()
    _op, closed = _producer(
        m, reg, 1, capacity=1000, cash=1000000, status="closed")
    _op, real = _producer(m, reg, 2, capacity=10, cash=1000)
    assert m._form_distributor(TOWN, "food", 30, reg, _scan(m, reg))
    assert _only_distributor(m).sponsor_id == real.entity_id
    assert closed.cash == 1000000.0


# -- the job-existence condition ------------------------------------------


def test_no_supply_for_thirty_days_no_flow_firm_then_supply_resumes():
    m, reg = _world()
    gov = _live_treasury(m, treasury=10000.0)
    _op, producer = _producer(m, reg, 1, capacity=100, cash=10)
    scan = _scan(m, reg, supply=0.0, demand=100.0)
    assert scan["window_supply"] == 0.0
    assert not m._form_distributor(TOWN, "food", 30, reg, scan)
    assert scan["wait_reason"] == "no_flow"
    assert m.formation_wait_counts["no_flow"] == 1
    # The backstop doesn't fund a firm for a flow that hasn't
    # existed in a month.
    assert m.distributors == {}
    assert gov.treasury == 10000.0
    assert producer.cash == 10.0
    assert _seed_rows(m) == []

    hist = _hist(supply=[0.0] * 29 + [50.0], demand=100.0)
    scan = _scan(m, reg, hist=hist)
    assert scan["window_supply"] == 50.0
    assert m._form_distributor(TOWN, "food", 30, reg, scan)
    assert _only_distributor(m).sponsor_id == GOV_ID


def test_warehouse_stock_with_zero_supply_successor_still_forms():
    # Warehouse-channel is exempt by design: moving existing
    # stock when recent supply is 0 is precisely its job.
    m, reg = _world()
    _warehouse_and_store(m, stock=100.0)
    m._last_clearing[(TOWN, "tools")] = 10.0
    _producer(m, reg, 1, capacity=100, cash=5000, good="tools")
    scan = _scan(m, reg, good="tools", supply=0.0, demand=100.0)
    assert scan["window_supply"] == 0.0
    assert m._successor_scan_ok(TOWN, "tools", 30, scan, reg)
    scan["formation_path"] = "warehouse-channel"
    assert m._form_distributor(TOWN, "tools", 30, reg, scan)
    assert _only_distributor(m).formation_path == "warehouse-channel"


def test_scan_publishes_exact_unrounded_window_supply():
    m, reg = _world()
    _producer(m, reg, 1, capacity=100, cash=5000)
    supply = [1.0 / 3.0] * 29 + [7.123456789]
    hist = _hist(supply=supply, demand=100.0)
    scan = _scan(m, reg, hist=hist)
    # Today included, nothing rounded: the proof harness
    # recomputes the condition and the staff formula from this.
    # The exact expectation comes from the tuples, not from the
    # supply list, because balance + demand carries the float
    # cancellation the tuple itself recorded.
    expected = sum(max(0.0, h[1] + h[3]) for h in hist)
    assert scan["window_supply"] == expected
    assert scan["mean_supply"] == expected / 30
    assert abs(expected - sum(supply)) < 1e-12
    assert scan["window_supply"] != round(scan["window_supply"], 2)


# -- staff off supply that exists ------------------------------------------


def test_staff_is_not_sized_off_missing_units():
    # The perverse-formula regression, by name: huge demand and
    # tiny supply hired dozens under mean unfilled, because staff
    # rose exactly as supply fell short. Supply that exists is
    # 5 units a day, so the floor is the honest staff.
    m, reg = _world()
    _op, producer = _producer(m, reg, 1, capacity=100, cash=5000)
    _live_pair(m, producer)
    scan = _scan(m, reg, supply=5.0, demand=10000.0)
    assert scan["formation_path"] == "intermediation-shortage"
    assert scan["mean_unfilled"] > 9000
    assert m._form_distributor(TOWN, "food", 30, reg, scan)
    assert _only_distributor(m).staff == DISTRIBUTOR_MIN_STAFF


def test_large_supply_staffs_above_the_floor_by_the_formula():
    # Every canonical formation sits at the floor, so this is
    # what keeps the formula a formula.
    m, reg = _world()
    _producer(m, reg, 1, capacity=5000, cash=50000)
    scan = _scan(m, reg, supply=1500.0, demand=1600.0)
    assert m._form_distributor(TOWN, "food", 30, reg, scan)
    expected = max(DISTRIBUTOR_MIN_STAFF,
                   math.ceil(scan["mean_supply"]
                             / DISTRIBUTOR_UNITS_PER_STAFF))
    assert expected == 8
    assert _only_distributor(m).staff == expected


def test_headroom_failure_debits_nobody():
    m, reg = _world()
    gov = _live_treasury(m, treasury=10000.0)
    _op, producer = _producer(m, reg, 1, capacity=100, cash=10)
    led = m.cw.ledgers[TOWN]
    led.employed_skilled = led.labour_pool  # headroom 0
    scan = _scan(m, reg)
    assert scan["formation_path"] != "intermediation-shortage"
    assert not m._form_distributor(TOWN, "food", 30, reg, scan)
    assert scan["wait_reason"] == "headroom"
    assert m.formation_wait_counts["headroom"] == 1
    # Job, picker, hire, debit -- in that order. The government
    # was the picked sponsor and still keeps its money.
    assert gov.treasury == 10000.0
    assert producer.cash == 10.0
    assert _seed_rows(m) == []
    assert m.distributors == {}
    assert m.mkt_seed_out_total == 0.0


# -- named successor block reasons -----------------------------------------


def _successor_world():
    m, reg = _world()
    _warehouse_and_store(m)
    m._last_clearing[(TOWN, "tools")] = 10.0
    _producer(m, reg, 1, capacity=100, cash=10, good="tools")
    return m, reg


def test_successor_gate_names_its_first_blocking_reason():
    cases = []

    m, reg = _successor_world()
    m.cw.facilities["wh_1"].stock = {}  # also blocked later
    cases.append(("cond1", m, reg,
                  _scan(m, reg, good="tools", supply=100.0,
                        demand=100.0)))

    m, reg = _successor_world()
    m.distributors["d_1"] = SimpleNamespace(
        town=TOWN, good="tools", status="operating")
    cases.append(("existing", m, reg, _scan(m, reg, good="tools")))

    m, reg = _successor_world()
    m.cw.facilities["wh_1"].stock = {}
    cases.append(("warehouse_stock", m, reg, _scan(m, reg, good="tools")))

    m, reg = _successor_world()
    m.cw.facilities["store_1"].capacity = {"tools": 0.0}
    cases.append(("store_capacity", m, reg, _scan(m, reg, good="tools")))

    m, reg = _world()
    _warehouse_and_store(m)
    m._last_clearing[(TOWN, "tools")] = 10.0
    cases.append(("no_sellers", m, reg, _scan(m, reg, good="tools")))

    m, reg = _successor_world()
    led = m.cw.ledgers[TOWN]
    led.employed_skilled = led.labour_pool
    cases.append(("headroom", m, reg, _scan(m, reg, good="tools")))

    m, reg = _successor_world()
    del m._last_clearing[(TOWN, "tools")]
    cases.append(("no_clearing", m, reg, _scan(m, reg, good="tools")))

    m, reg = _successor_world()
    m._last_clearing[(TOWN, "tools")] = 100.0  # 0.01 x 100 >= 0.50
    cases.append(("storage_rate", m, reg, _scan(m, reg, good="tools")))

    assert [c[0] for c in cases] == list(SUCCESSOR_BLOCK_REASONS)
    for reason, m, reg, scan in cases:
        assert not m._successor_scan_ok(TOWN, "tools", 30, scan, reg), reason
        assert scan["block_reason"] == reason
        assert m.successor_block_counts[reason] == 1
        assert set(m.successor_block_counts) == set(SUCCESSOR_BLOCK_REASONS)
    # Sponsor cash can't appear as a reason: every producer in
    # these worlds is poor, and the gate still gets past the
    # sponsor leg on the town government.
    assert "sponsor" not in " ".join(SUCCESSOR_BLOCK_REASONS)
    m, reg = _successor_world()
    scan = _scan(m, reg, good="tools")
    assert m._successor_scan_ok(TOWN, "tools", 30, scan, reg)
    assert scan["sponsor_id"] == GOV_ID
    assert scan["storage_rate"] < BASE_HANDLING


# -- the off switch ---------------------------------------------------------


def test_sponsor_off_restores_the_parent_whole():
    # Single pick, no backstop, no job condition, staff off mean
    # unfilled, parent scan records.
    m, reg = _world()
    m._sponsor_off = True
    _live_treasury(m, treasury=10000.0)
    _producer(m, reg, 1, capacity=100, cash=100)
    _producer(m, reg, 2, capacity=50, cash=5000)
    scan = _scan(m, reg)
    assert "window_supply" not in scan
    assert "mean_supply" not in scan
    assert not m._form_distributor(TOWN, "food", 30, reg, scan)
    assert "wait_reason" not in scan
    assert m.distributors == {}
    assert any("formation waits" in e for e in m.events)

    # No job condition and the parent staff basis: a rich
    # max-capacity producer forms beside zero supply, staffed
    # off the shortfall.
    m, reg = _world()
    m._sponsor_off = True
    _producer(m, reg, 1, capacity=100, cash=50000)
    scan = _scan(m, reg, supply=0.0, demand=1000.0)
    assert m._form_distributor(TOWN, "food", 30, reg, scan)
    d = _only_distributor(m)
    assert d.staff == 5  # ceil(1000 / 200), the missing units
    assert not hasattr(d, "sponsor_kind")

    # The successor gate goes silent again.
    m, reg = _successor_world()
    m._sponsor_off = True
    m.cw.facilities["wh_1"].stock = {}
    scan = _scan(m, reg, good="tools")
    assert not m._successor_scan_ok(TOWN, "tools", 30, scan, reg)
    assert "block_reason" not in scan


# -- the validate total ------------------------------------------------------


def _row(before, after, amount, kind="subsidy"):
    return SponsorDecision(
        day=1, site_id="site_1", site_kind="distributor", town=TOWN,
        country_id="c0", permit_id="", sponsor_id=GOV_ID,
        sponsor_kind="government", rule_fired="government-backstop",
        decision_kind=kind, amount=float(amount),
        sponsor_cash_before=float(before),
        sponsor_cash_after=float(after))


def test_validate_total_fires_on_systematic_shaving():
    # Many rows each wrong by just under the per-row 1e-6, at
    # small balances where honest dust is ~1e-13 a row. Every
    # per-row check passes; the derived total has to catch it,
    # because that's the one thing the total uniquely sees.
    rows = [_row(1000.0, 990.0 - 0.9e-6, 10.0) for _ in range(100)]
    for r in rows:
        assert abs((r.sponsor_cash_before - r.sponsor_cash_after)
                   - r.amount) <= 1e-6
    _debits, _payments, gap, tolerance = sponsor_total_check(rows)
    assert abs(gap) > tolerance * 100


def test_validate_total_passes_census_magnitude_dust():
    # The parent gap, reproduced as a fixture rather than kept
    # alive behind a switch: 150,266 honest subtractions against
    # a -$4.27M treasury, biased the way the census errors were
    # biased. The flat 1e-6 fails this; the bound derived from
    # the rows doesn't, and it still sits far below a cent.
    before, amount = -4270000.0, 0.1
    after = before - amount  # the honest float subtraction
    rows = [_row(before, after, amount) for _ in range(150266)]
    rows += [_row(500.0, 500.0, 500.0, kind="found"),
             _row(0.0, 1000.0, 1000.0, kind="residual")]
    _debits, _payments, gap, tolerance = sponsor_total_check(rows)
    assert abs(gap) > 1e-6  # the parent's flat check fires here
    assert abs(gap) <= tolerance
    assert tolerance < 0.01 / 100
    # Every term came from a row: no dial, no row count.
    assert tolerance == math.fsum(
        [0.5 * math.ulp(after) + 0.5 * math.ulp(before - after)]
        * 150266)


def test_validate_total_bound_scales_with_the_rows():
    small = [_row(1000.0, 990.0, 10.0) for _ in range(10)]
    large = [_row(-4270000.0, -4270010.0, 10.0) for _ in range(10)]
    assert sponsor_total_check(large)[3] > sponsor_total_check(small)[3]
    assert sponsor_total_check([]) == (0.0, 0.0, 0.0, 0.0)
