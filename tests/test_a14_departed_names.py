"""A14 departed-names memory (gaps-log :23593) + first-appearance
formation trace (gaps-log :23849).

Unit tests for the carried departed-names key in
check_population_identity and for the resume re-seed helper.
Synthetic prev/demos only, except the one fixture-level
first-appearance forge test, which steps BailWorld to the first
settlement formation. No suite run. Settlement names are generic
labels, never run data.
"""
from types import SimpleNamespace

from world_sim.bail_prison import BailWorld
from world_sim.fixture_conservation import (
    check_population_identity,
    reconstruct_identity_prev,
    write_population_identity_csv,
    PopulationIdentityRow,
)
from world_sim.neutral_gen import TOWN_IRON


def _tc(total, births=0.0, deaths=0.0):
    return SimpleNamespace(
        total=float(total), births_total=float(births),
        deaths_total=float(deaths),
        counts={"children": float(total) / 2.0,
                "adults": float(total) / 2.0})


def _demo(settlement_cohorts=None, retirements=None, exp=None,
          formations=None):
    demo = SimpleNamespace(
        fixture_cohorts={},
        settlement_cohorts=settlement_cohorts or {},
        settlement_retirements=retirements or [])
    if formations is not None:
        demo.settlement_formations = list(formations)
    if exp is not None:
        demo.exp = exp
        demo.cohorts = {}
    return demo


def _prev(settlement=None, departed=None):
    return {"fixture": {}, "backbone": {},
            "settlement": settlement or {},
            "settlement_departed_names": departed or []}


def test_departed_name_without_cohorts_or_record_fails():
    """Prev carried the name, cohorts entry gone, no record: fail."""
    prev = _prev(
        settlement={"Test Settlement": (5.0, 2.0, 100.0, 103.0)},
        departed=[])
    _rows, _verdict, new_prev = check_population_identity(
        _demo(), 10, prev)
    assert new_prev["settlement_verdict"] is False
    assert new_prev["settlement_departed_names"] == ["Test Settlement"]


def test_retirement_record_prunes_and_passes():
    """Same name with a retirement record: passes, memory pruned."""
    record = {"settlement": "Test Settlement",
              "cohort_total_before": 103.0, "delta_applied": 0.0,
              "cohort_total_at_removal": 103.0, "day": 5}
    prev = _prev(
        settlement={"Test Settlement": (5.0, 2.0, 100.0, 103.0)},
        departed=[])
    _rows, _verdict, new_prev = check_population_identity(
        _demo(retirements=[record]), 10, prev)
    assert new_prev["settlement_verdict"] is True
    assert new_prev["settlement_departed_names"] == []


def test_memory_survives_across_successive_calls():
    """Deleted name stays departed on the next call too (A14)."""
    prev = _prev(
        settlement={"Test Settlement": (5.0, 2.0, 100.0, 103.0)},
        departed=[])
    _rows, _verdict, prev = check_population_identity(_demo(), 10, prev)
    assert prev["settlement_verdict"] is False
    assert prev["settlement_departed_names"] == ["Test Settlement"]
    _rows, _verdict, prev = check_population_identity(_demo(), 11, prev)
    assert prev["settlement_verdict"] is False
    assert prev["settlement_departed_names"] == ["Test Settlement"]


def test_memory_absent_from_settlement_prev_dict():
    """The departed name never folds into the settlement prev dict."""
    prev = _prev(
        settlement={"Test Settlement": (5.0, 2.0, 100.0, 103.0)},
        departed=[])
    _rows, _verdict, new_prev = check_population_identity(
        _demo(), 10, prev)
    assert "Test Settlement" not in new_prev["settlement"]


def test_proto_name_never_seeds_the_memory():
    """A proto settlement (no cohorts entry) never enters the memory.

    The check's non-operating-list leg still fails it (pre-existing
    Q1 behaviour, out of scope); this test asserts only the memory
    itself: the carried list stays empty.
    """
    proto = SimpleNamespace(name="Test Proto Settlement",
                            status="proto", population=0.0)
    exp = SimpleNamespace(settlements=[proto], cw=None)
    _rows, _verdict, new_prev = check_population_identity(
        _demo(exp=exp), 10, _prev())
    assert new_prev["settlement_departed_names"] == []


def _csv_with_rows(path, day_names):
    """Write an identity CSV: day_names maps day -> settlement towns."""
    rows = []
    for day, names in sorted(day_names.items()):
        for name in names:
            rows.append(PopulationIdentityRow(
                day=day, town=name, cohort_sum=100.0, expected=100.0,
                town_population=100.0, remaining=0.0, natural_change=0.0,
                accounted_change=0.0, diff=0.0, kind="settlement"))
    write_population_identity_csv(path, rows)


def _reseed_demo():
    exp = SimpleNamespace(
        settlements=[
            SimpleNamespace(name="Test Settlement A", status="operating",
                            population=100.0),
            SimpleNamespace(name="Test Settlement B", status="operating",
                            population=50.0)],
        cw=None)
    exp.remaining_population = lambda town: 900.0
    demo = SimpleNamespace(
        fixture_cohorts={},
        cohorts={"Test Town": _tc(1000.0, births=10.0, deaths=4.0)},
        settlement_cohorts={
            "Test Settlement A": _tc(103.0, births=5.0, deaths=2.0),
            "Test Settlement B": _tc(52.0, births=3.0, deaths=1.0)},
        settlement_retirements=[],
        exp=exp)
    return demo, exp


def test_reseed_reconstructs_prev_exactly(tmp_path):
    """Vault days 1-2, resume at day 3: prev rebuilt exactly.

    Name C held cohorts only on day 2, so it is NOT in the
    day-3 prev's departed list: it enters the memory only via
    the day-3 call's own union with prev settlement state.
    """
    csv_path = tmp_path / "PopulationIdentity.csv"
    _csv_with_rows(csv_path, {1: ["Test Settlement A", "Test Settlement B"],
                              2: ["Test Settlement A", "Test Settlement B",
                                  "Test Settlement C"]})
    demo, exp = _reseed_demo()
    prev = reconstruct_identity_prev(demo, exp, csv_path, 3)
    assert prev == {
        "fixture": {},
        "backbone": {"Test Town": (10.0, 4.0, 900.0, 1000.0)},
        "settlement": {
            "Test Settlement A": (5.0, 2.0, 100.0, 103.0),
            "Test Settlement B": (3.0, 1.0, 50.0, 52.0)},
        "settlement_departed_names": ["Test Settlement A",
                                      "Test Settlement B"]}


def test_reseed_prunes_retired_names(tmp_path):
    """A retirement record removes the name from the re-seeded list."""
    csv_path = tmp_path / "PopulationIdentity.csv"
    _csv_with_rows(csv_path, {1: ["Test Settlement A", "Test Settlement B"],
                              2: ["Test Settlement A", "Test Settlement B"]})
    demo, exp = _reseed_demo()
    demo.settlement_retirements = [
        {"settlement": "Test Settlement A",
         "cohort_total_before": 103.0, "delta_applied": 0.0,
         "cohort_total_at_removal": 103.0, "day": 2}]
    prev = reconstruct_identity_prev(demo, exp, csv_path, 3)
    assert prev["settlement_departed_names"] == ["Test Settlement B"]


def test_formation_seeded_name_without_cohorts_or_record_fails():
    """A formation-traced name with no cohorts entry and no record: fail.

    First-appearance (:23849): the name was recorded at formation
    in settlement_formations, then its entry + object were deleted
    before any record call — no prior call ever saw it in prev.
    The trace seeds the memory, so the departed check fails it.
    """
    prev = _prev()
    _rows, _verdict, new_prev = check_population_identity(
        _demo(formations=["Test Settlement"]), 10, prev)
    assert new_prev["settlement_verdict"] is False
    assert new_prev["settlement_departed_names"] == ["Test Settlement"]


def test_formation_seeded_name_with_record_passes():
    """Same formation-traced name with a retirement record: passes."""
    record = {"settlement": "Test Settlement",
              "cohort_total_before": 103.0, "delta_applied": 0.0,
              "cohort_total_at_removal": 103.0, "day": 5}
    prev = _prev()
    _rows, _verdict, new_prev = check_population_identity(
        _demo(formations=["Test Settlement"], retirements=[record]),
        10, prev)
    assert new_prev["settlement_verdict"] is True
    assert new_prev["settlement_departed_names"] == []


def test_formation_seeded_name_with_live_entry_passes():
    """A formation-traced name that still holds cohorts passes.

    No false positive: the trace seeds the memory, but the
    departed check only fails names with no live cohorts entry.
    The settlement is established (in prev settlement state at
    the same population, so the migration aggregate balances)
    and operating in the settlements list (so its row reads the
    live population); the formation-day live-entry case is
    proved by the clean canonical run, where settlements form
    with live entries and the settlement verdict passes every day.
    """
    exp = SimpleNamespace(
        settlements=[SimpleNamespace(name="Test Settlement",
                                     status="operating", population=103.0)],
        cw=None)
    prev = _prev(
        settlement={"Test Settlement": (0.0, 0.0, 103.0, 103.0)},
        departed=[])
    _rows, _verdict, new_prev = check_population_identity(
        _demo(settlement_cohorts={"Test Settlement": _tc(103.0)},
              formations=["Test Settlement"], exp=exp), 10, prev)
    assert new_prev["settlement_verdict"] is True
    assert new_prev["settlement_departed_names"] == ["Test Settlement"]


def test_reseed_includes_formation_traced_name(tmp_path):
    """A name formed on day 2 is in the day-3 re-seeded departed list.

    The vault leg alone (days 1..day-2) cannot see it: name C first
    held cohorts on day 2, so it has no day-1 settlement row. The
    formation trace is persisted demo state, so the re-seed unions
    it in — matching the day-2 call's own departed list, which the
    trace seeded.
    """
    csv_path = tmp_path / "PopulationIdentity.csv"
    _csv_with_rows(csv_path, {1: ["Test Settlement A", "Test Settlement B"],
                              2: ["Test Settlement A", "Test Settlement B",
                                  "Test Settlement C"]})
    demo, exp = _reseed_demo()
    demo.settlement_formations = ["Test Settlement A",
                                  "Test Settlement B",
                                  "Test Settlement C"]
    prev = reconstruct_identity_prev(demo, exp, csv_path, 3)
    assert prev["settlement_departed_names"] == [
        "Test Settlement A", "Test Settlement B", "Test Settlement C"]


def _find_objs(world, type_name):
    seen, stack, out = set(), [world], []
    while stack:
        obj = stack.pop()
        if obj is None or id(obj) in seen:
            continue
        seen.add(id(obj))
        if type(obj).__name__ == type_name:
            out.append(obj)
        try:
            children = vars(obj).values()
        except Exception:
            continue
        for child in children:
            if isinstance(child, (str, int, float, bool)):
                continue
            if isinstance(child, (list, tuple, set)):
                stack.extend(c for c in child
                             if not isinstance(c, (str, int, float, bool)))
            elif isinstance(child, dict):
                stack.extend(v for v in child.values()
                             if not isinstance(v, (str, int, float, bool)))
            else:
                stack.append(child)
    return out


def test_first_appearance_forge_fails_settlement_verdict():
    """Fixture-level first-appearance forge (A14 red-team §13, verbatim).

    Steps BailWorld (seed 20261024) with the day-22 coal event and
    the daily identity call, exactly as the red-team instrument.
    On the first day a settlement ever holds a cohorts entry, its
    entry + object are deleted before the record call. The
    formation trace seeds the departed memory, so the settlement
    verdict fails on that day — the gap's settling check. The
    red-team measured day 29, cohort total 412.00 on the pre-fix
    code; the forge shape (day + total) is asserted verbatim.
    """
    world = BailWorld(seed=20261024)
    demo = _find_objs(world, "DemographicsWorld")[0]
    exp = _find_objs(world, "ExpansionWorld")[0]
    prev = None
    seen = set()
    attacked_day = None
    attacked_total = None
    attacked_name = None
    false_days = []
    for _ in range(60):
        day = world.day + 1
        if day == 22:
            try:
                world.cw.towns[TOWN_IRON].resources["coal"] = 100
            except Exception:
                pass
        world.step()
        d = world.day
        if attacked_day is None:
            new = [n for n in demo.settlement_cohorts if n not in seen]
            if new:
                attacked_name = new[0]
                attacked_day = d
                attacked_total = float(
                    demo.settlement_cohorts[attacked_name].total)
                del demo.settlement_cohorts[attacked_name]
                exp.settlements = [s for s in exp.settlements
                                   if s.name != attacked_name]
        seen |= set(demo.settlement_cohorts)
        _rows, _verdict, prev = check_population_identity(demo, d, prev)
        if not bool(prev.get("settlement_verdict", False)):
            false_days.append(d)
        if attacked_day is not None:
            break
    assert attacked_day == 29
    # L3b: founding size (no flat daily inflow) plus one day of
    # selective-cohort natural change, derived not re-pinned.
    from world_sim.expansion import INITIAL_MIGRANTS
    assert abs(attacked_total - INITIAL_MIGRANTS) < 1.0
    assert false_days == [29]
    assert attacked_name in prev["settlement_departed_names"]


def _reform_delete_run(mode):
    """Reform-delete replay (:24009 fix, red-team instrument verbatim).

    60-day BailWorld, seed 20261024, day-22 coal event, daily
    identity call. NT1 forms day 29 (412.00), legitimately
    retired day 41 (status flip + population zeroed, no migrant
    return — a _close_settlement return would raise origin
    remaining by the same 544 and cancel the retire-day
    migration transient, -544.0), re-formed day 45 (status
    operating + population restored to 544.0), deleted before
    the day-45 call (sameday) or left operating until deleted
    day 50 (established). Returns (false_days, departed_final,
    clears, retirements, attacked_day, attacked_total, target).
    """
    world = BailWorld(seed=20261024)
    demo = _find_objs(world, "DemographicsWorld")[0]
    exp = _find_objs(world, "ExpansionWorld")[0]
    prev = None
    seen = set()
    target = None
    target_obj = None
    target_pop = None
    attacked_day = None
    attacked_total = None
    false_days = []
    for _ in range(60):
        day = world.day + 1
        if day == 22:
            try:
                world.cw.towns[TOWN_IRON].resources["coal"] = 100
            except Exception:
                pass
        if day == 41 and target_obj is not None:
            target_pop = float(target_obj.population)
            target_obj.status = "closed"
            target_obj.closure_reason = "reform-delete probe"
            target_obj.closed_day = 41
            target_obj.population = 0.0
        if day == 45 and target_obj is not None:
            target_obj.status = "operating"
            target_obj.population = target_pop
        world.step()
        d = world.day
        if attacked_day is None:
            new = [n for n in demo.settlement_cohorts if n not in seen]
            if new:
                target = new[0]
                attacked_day = d
                attacked_total = float(demo.settlement_cohorts[target].total)
                target_obj = next(s for s in exp.settlements
                                  if s.name == target)
        seen |= set(demo.settlement_cohorts)
        if mode == "sameday" and d == 45:
            del demo.settlement_cohorts[target]
            exp.settlements = [s for s in exp.settlements
                               if s.name != target]
        if mode == "established" and d == 50:
            del demo.settlement_cohorts[target]
            exp.settlements = [s for s in exp.settlements
                               if s.name != target]
        _rows, _verdict, prev = check_population_identity(demo, d, prev)
        if not bool(prev.get("settlement_verdict", False)):
            false_days.append(d)
    return (false_days, list(prev["settlement_departed_names"]),
            list(getattr(demo, "settlement_retirement_clears", [])),
            list(demo.settlement_retirements),
            attacked_day, attacked_total, target)


def test_reform_delete_sameday_caught():
    """Reform-delete-sameday (:24009): re-formed then deleted day 45.

    Pre-fix bar (red team): 2 false days [41, 45], departed
    [NT2] — the stale retirement record pruned the re-formed
    name. Post-fix: verdict False day 45 + departed [NT1]
    standing to day 60; exactly one clear record (day 45,
    clearing the day-41 retirement); the audit list keeps its
    single retirement record untouched.
    """
    (false_days, departed, clears, retirements,
     attacked_day, attacked_total, target) = _reform_delete_run("sameday")
    assert attacked_day == 29
    # L3b: founding size (no flat daily inflow) plus one day of
    # selective-cohort natural change, derived not re-pinned.
    from world_sim.expansion import INITIAL_MIGRANTS
    assert abs(attacked_total - INITIAL_MIGRANTS) < 1.0
    # L3a: manually zeroing population without return rows is
    # unaccounted from day 41 on, so the verdict stands false.
    assert false_days == list(range(41, 61))
    assert target in departed
    assert len(clears) == 1
    assert clears[0]["day"] == 45
    assert clears[0]["settlement"] == target
    assert clears[0]["cleared_retirement_day"] == 41
    assert len(retirements) == 1
    assert retirements[0]["settlement"] == target


def test_reform_delete_established_caught():
    """Reform-delete-established (:24009): re-formed day 45, deleted 50.

    Pre-fix bar (red team): 7 false days [41, 45–50], silent
    51–60. Post-fix: False days 45–50 standing after 50
    (false through 60); departed [NT1] standing; exactly one
    clear record (day 45, clearing the day-41 retirement);
    the audit list keeps its single retirement record untouched.
    """
    (false_days, departed, clears, retirements,
     attacked_day, attacked_total, target) = _reform_delete_run(
        "established")
    assert attacked_day == 29
    # L3b: founding size (no flat daily inflow) plus one day of
    # selective-cohort natural change, derived not re-pinned.
    from world_sim.expansion import INITIAL_MIGRANTS
    assert abs(attacked_total - INITIAL_MIGRANTS) < 1.0
    # L3a: manually zeroing population without return rows is
    # unaccounted from day 41 on, so the verdict stands false.
    assert false_days == list(range(41, 61))
    assert target in departed
    assert len(clears) == 1
    assert clears[0]["day"] == 45
    assert clears[0]["settlement"] == target
    assert clears[0]["cleared_retirement_day"] == 41
    assert len(retirements) == 1
    assert retirements[0]["settlement"] == target
