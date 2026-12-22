"""Step 2 L5 settling: population measurement scopes, exact.

Register 6248. Three scopes, visibly separate, never pooled:
canonical_backbone_population (27,000 backbone scope: town
cohorts plus settlement cohorts), fixture_cohort_population
(derived baseline, fixture towns only, beside canonical), and
combined_labelled_population_sum (labelled sum of the two,
never an identity input or RHS). The legacy alias delegates
to the canonical scope alone; fixture cohorts never enter it,
so no production rename: naming lives in this measurement
layer. Crowding claim covers crowding_remaining only;
pressure crowding on the pinned base is unclaimed here.

Unit/scenario scope; the 720d F5+earth both-seed daily cells
are E0 evidence, not collected suite tests. LongRun surplus
is defined here (no such symbol in production): canonical
minus 27,000 minus global natural incl. retired, own
assertion, own tamper. RHS forms are longhand from cohort
counters, retirement records, and flow rows.
"""
import pytest

from world_sim.demographics import DemographicsWorld
from world_sim.earth_world import POPULATION_PINNED, TOWN_COUNT
from world_sim.expansion import Settlement
from world_sim.fixture_conservation import (
    CHECK_TOTAL_TOLERANCE, check_population_identity)
from world_sim.neutral_gen import COUNTY_IRON_ID, COUNTY_IRON_NAME
from world_sim.services import TOWNS

TOL = 1e-6


def _cohort_total(tc):
    return float(sum(tc.counts.values()))


def _canonical_backbone_population(demo):
    return (sum(_cohort_total(tc) for tc in demo.cohorts.values())
            + sum(_cohort_total(tc)
                  for tc in demo.settlement_cohorts.values()))


def _fixture_cohort_population(demo):
    return sum(_cohort_total(tc) for tc in demo.fixture_cohorts.values())


def _combined_labelled_population_sum(demo):
    # Labelled sum only; never fed back into any identity.
    return (_canonical_backbone_population(demo)
            + _fixture_cohort_population(demo))


def _global_natural(demo):
    live = sum(tc.births_total - tc.deaths_total
               for tc in list(demo.cohorts.values())
               + list(demo.settlement_cohorts.values()))
    retired = sum(float(r.get("births_total", 0.0))
                  - float(r.get("deaths_total", 0.0))
                  for r in demo.settlement_retirements)
    return live + retired, retired


def _longrun_surplus(demo):
    global_natural, _retired = _global_natural(demo)
    return _canonical_backbone_population(demo) - (
        27000.0 + global_natural)


def _settlement(sid="settlement_test_1"):
    return Settlement(
        settlement_id=sid, name=sid, county_id=COUNTY_IRON_ID,
        county_name=COUNTY_IRON_NAME, origins=tuple(TOWNS),
        dominant_origin=TOWNS[0], status="operating",
        population=0.0, migrants_by_origin={}, housing_total=110.0)


def _world_with_settlement():
    demo = DemographicsWorld(seed=20261024)
    s = _settlement()
    demo.exp.settlements.append(s)
    demo.exp._move_migrants(
        s, {TOWNS[0]: 300.0, TOWNS[1]: 100.0}, kind="initial")
    demo._l3_apply_flow_rows()
    return demo, s


def test_daily_identities_live_90d():
    demo = DemographicsWorld(seed=20261024)
    prev = None
    prev_global_natural = 0.0
    prev_records = {}
    refresh_change_days = 0
    settlements_seen = set()
    worst = 0.0
    for day in range(1, 91):
        demo.step()
        snap = demo.exp._births_live_snapshot()
        assert snap is not None and snap["day"] == day
        canonical = _canonical_backbone_population(demo)
        global_natural, _retired = _global_natural(demo)
        # Identity 1 + LongRun surplus (identity 5), own assertion.
        assert abs(_longrun_surplus(demo)) <= TOL
        worst = max(worst, abs(canonical - (27000.0 + global_natural)))
        # Snapshot global is yesterday's global natural, longhand.
        worst = max(worst, abs(
            float(snap["global_natural"]) - prev_global_natural))
        # Backbone form vs snapshot global.
        backbone = (sum(demo.exp.remaining_population(t) for t in TOWNS)
                    + sum(s.population for s in demo.exp.settlements))
        worst = max(worst, abs(
            backbone - (27000.0 + float(snap["global_natural"]))))
        changed = False
        for t in TOWNS:
            tc = demo.cohorts[t]
            n_today = ((tc.births_total - tc.deaths_total)
                       - snap["natural"][t])
            # Identity 2 per place; identity 4 armed record + lag.
            worst = max(worst, abs(
                (_cohort_total(tc) - demo.exp.remaining_population(t))
                - n_today))
            record = demo.cw.towns[t].population
            worst = max(worst, abs(
                record - demo.exp.remaining_population(t)))
            worst = max(worst, abs((_cohort_total(tc) - record) - n_today))
            if t in prev_records and record != prev_records[t]:
                changed = True
            prev_records[t] = record
            # crowding_remaining longhand (claimed scope only).
            stock = demo.exp.housing.stocks[t]
            occupied = stock.total - stock.vacant
            assert occupied > 0
            worst = max(worst, abs(
                demo.exp.crowding_remaining(t)
                - demo.exp.remaining_population(t) / occupied))
        if changed:
            refresh_change_days += 1
        for s in demo.exp.settlements:
            if s.status != "operating":
                continue
            settlements_seen.add(s.settlement_id)
            tc = demo.settlement_cohorts[s.name]
            n_today = ((tc.births_total - tc.deaths_total)
                       - snap["natural"][s.settlement_id])
            worst = max(worst, abs(
                (_cohort_total(tc) - s.population) - n_today))
        # Identity 6: flow net longhand vs town ledger; gross filed
        # by existence below, net reconciled here.
        town_net_out = {t: 0.0 for t in TOWNS}
        for row in demo.exp.migration_flow:
            if row["origin_id"] in town_net_out:
                town_net_out[row["origin_id"]] += float(row["moved"])
            if row["destination_id"] in town_net_out:
                town_net_out[row["destination_id"]] -= float(row["moved"])
            assert abs(sum(row["cohort_moved"].values())
                       - float(row["moved"])) <= TOL
        for t in TOWNS:
            worst = max(worst, abs(
                town_net_out[t] - demo.exp.migrants_by_origin.get(t, 0.0)))
        # Identity 8: B-form rows beside the longhand forms.
        rows, _verdict, prev = check_population_identity(demo, day, prev)
        assert prev["settlement_verdict"] is True
        for row in rows:
            if row.kind == "backbone":
                worst = max(worst, abs(row.diff))
        prev_global_natural = global_natural
    assert settlements_seen, "no settlement operated; identity vacuous"
    assert demo.exp.migration_flow, "no migration rows; identity vacuous"
    assert refresh_change_days > 0, "Town.population never refreshed"
    assert worst <= TOL


def test_fixture_scope_separate_and_combined_labelled():
    demo = DemographicsWorld(seed=20261024)
    demo.seed_fixture_cohorts()
    baseline = float(TOWN_COUNT * POPULATION_PINNED)  # derived, never literal
    assert len(demo.fixture_cohorts) == TOWN_COUNT
    assert not (set(demo.fixture_cohorts) & set(demo.cohorts))
    for _ in range(30):
        demo.step()
    fixture = _fixture_cohort_population(demo)
    fixture_natural = sum(tc.births_total - tc.deaths_total
                          for tc in demo.fixture_cohorts.values())
    assert fixture_natural != 0.0, "fixture delta zero; scope unproven"
    assert abs((fixture - baseline) - fixture_natural) <= TOL
    # Canonical scope excludes fixture whole; dropping the fixture
    # delta (baseline-only form) breaks by exactly the delta.
    assert abs(_longrun_surplus(demo)) <= TOL
    assert abs((fixture - baseline) - 0.0) > TOL
    assert _combined_labelled_population_sum(demo) == pytest.approx(
        _canonical_backbone_population(demo) + fixture, abs=TOL)


def test_closure_retired_once_and_double_count_breaks():
    demo, s = _world_with_settlement()
    for _ in range(20):
        demo.step()
    s.gov_treasury = -6000.0
    s.lifecycle_distress_days = 29
    demo.step()
    assert s.status == "closed"
    (rec,) = demo.settlement_retirements
    assert rec["kind"] == "close"
    assert abs(rec["cohort_total_at_removal"]) <= TOL
    assert rec["actual_moved"] == pytest.approx(rec["live_at_call"], abs=TOL)
    rows_sum = sum(float(r["moved"]) for r in demo.exp.migration_flow
                   if r["kind"] == "return"
                   and r["origin_id"] == s.settlement_id)
    assert rows_sum == pytest.approx(rec["actual_moved"], abs=TOL)
    global_natural, retired = _global_natural(demo)
    assert retired != 0.0, "retired natural zero; partition unproven"
    assert abs(_longrun_surplus(demo)) <= TOL
    # Double-counting retired natural breaks by exactly retired.
    tampered = _canonical_backbone_population(demo) - (
        27000.0 + global_natural + retired)
    assert abs(tampered) > TOL
    assert s.name not in demo.settlement_cohorts


def test_war_inside_deaths_and_double_count_breaks():
    demo, s = _world_with_settlement()
    demo.queue_war_deaths(s.name, 10.0, day=1, engagement_id="l5")
    demo.consume_pending_war_deaths()
    demo.day = 1
    demo.exp.day = 1
    demo._l3b_publish_cohort_totals()
    demo._births_publish_natural()
    tc = demo.settlement_cohorts[s.name]
    assert tc.war_deaths_total == pytest.approx(10.0, abs=TOL)
    assert tc.deaths_total == pytest.approx(
        tc.ageing_deaths_total + tc.war_deaths_total, abs=TOL)
    global_natural, _retired = _global_natural(demo)
    assert abs(_longrun_surplus(demo)) <= TOL
    tampered = _canonical_backbone_population(demo) - (
        27000.0 + global_natural - tc.war_deaths_total)
    assert abs(tampered) > TOL


def test_resync_breaks_b_form_specifically():
    demo = DemographicsWorld(seed=20261024)
    prev = None
    for day in range(1, 5):
        demo.step()
        _rows, _verdict, prev = check_population_identity(demo, day, prev)
    demo.step()
    t = TOWNS[0]
    rows, _verdict, _prev = check_population_identity(demo, 5, prev)
    b_before = [r.diff for r in rows
                if r.kind == "backbone" and r.town == t][0]
    assert abs(b_before) <= CHECK_TOTAL_TOLERANCE
    snap = demo.exp._births_live_snapshot()
    n_today = ((demo.cohorts[t].births_total
                - demo.cohorts[t].deaths_total) - snap["natural"][t])
    assert n_today != 0.0, "lag zero; resync teeth unproven"
    demo.cw.towns[t].population = _cohort_total(demo.cohorts[t])
    rows, _verdict, _prev = check_population_identity(demo, 5, prev)
    b_after = [r.diff for r in rows
               if r.kind == "backbone" and r.town == t][0]
    assert abs(b_after) > CHECK_TOTAL_TOLERANCE
    assert b_after == pytest.approx(n_today, abs=1e-9)


def test_family_relocation_injection_reds():
    demo = DemographicsWorld(seed=20261024)
    for _ in range(5):
        demo.step()
    known = {"initial", "daily", "voluntary_inflow", "inter_town",
             "return", "voluntary_return", "merge"}
    assert all(r["kind"] in known and "cohort_moved" in r
               for r in demo.exp.migration_flow)
    demo.exp.migration_flow.append({
        "day": demo.day, "kind": "family_relocation",
        "family_id": "family_l5", "origin_id": TOWNS[0],
        "destination_id": TOWNS[1], "members": 3,
        "cohort_persons": 0.0, "fare": 1.0})
    assert not all(r["kind"] in known and "cohort_moved" in r
                   for r in demo.exp.migration_flow)
    with pytest.raises(KeyError):
        demo._l3_apply_flow_rows()


def test_longrun_surplus_tamper():
    demo = DemographicsWorld(seed=20261024)
    for _ in range(30):
        demo.step()
    assert abs(_longrun_surplus(demo)) <= TOL
    assert abs(_longrun_surplus(demo) + 1.0) > TOL
