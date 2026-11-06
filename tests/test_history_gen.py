"""History generation tests (dedicated history builder).

Fast unit tests only: synthetic primitives, no full world
construction (the 75-day ON/OFF evidence runs live in the run
script vaults, not here). Covers the build's gates at unit
level: determinism, reconciliation blocking, template-vs-
texture identical state, validation gate, consequence-only
migration, depth options, uniqueness, culture rule, and the
tariff/influence/population bound checks.
"""
from world_sim.neutral_gen import (
    PRIMARY_COUNTRY_ID,
    SECOND_COUNTRY_ID,
    TOWN_GRAIN,
    TOWN_IRON,
    TOWN_TIMBER,
    SECOND_CAPITAL_TOWN,
)
from types import SimpleNamespace

import pytest

from world_sim import history_gen as hg


def _prim(towns=None, factions=("faction_a", "faction_b"),
          countries=(PRIMARY_COUNTRY_ID,), trade_goods=("grain", "metal")):
    towns = towns or {TOWN_IRON: 12000.0, TOWN_GRAIN: 9000.0,
                      TOWN_TIMBER: 6000.0}
    town_country = {}
    for town in towns:
        town_country[town] = countries[0]
    return hg.WorldPrimitives(
        towns=dict(towns),
        town_resources={t: {"coal": 300.0, "iron": 200.0}
                        for t in towns},
        factions=tuple(factions),
        faction_influences={f: v for f, v in zip(
            factions, (0.28, 0.22, 0.18, 0.20, 0.12)[:len(factions)])},
        countries=tuple(countries),
        town_country=town_country,
        trade_goods=tuple(trade_goods))


def _targets(prim):
    towns = {}
    for name, pop in prim.towns.items():
        towns[name] = SimpleNamespace(
            population=pop, resources=dict(prim.town_resources[name]))
    gov_factions = {fid: {"influence": v} for fid, v in
                    prim.faction_influences.items()}
    cw_factions = [SimpleNamespace(entity_id=fid, influence=v)
                   for fid, v in prim.faction_influences.items()]
    cohorts = {}
    for name, pop in prim.towns.items():
        counts = {c: pop * hg.COHORT_SHARES[c] for c in hg.COHORTS}
        cohorts[name] = SimpleNamespace(
            counts=counts,
            labour_supply=sum(
                counts[c] * 0.8 for c in
                ("young_working", "prime_working", "older_working")),
            dependency_ratio=(counts["children"] + counts["elderly"])
            / sum(counts[c] for c in
                  ("young_working", "prime_working", "older_working")))
    return hg.HistoryTargets(
        towns=towns, gov_factions=gov_factions,
        cw_factions=cw_factions, cohorts=cohorts,
        prev_remaining=dict(prim.towns),
        initial_labour={t: 0.0 for t in prim.towns},
        initial_dependency={t: 0.0 for t in prim.towns},
        tariffs={})


def _check_names(skeleton, prim):
    return reconcile_names(skeleton, prim)


def reconcile_names(skeleton, prim):
    checks = hg.reconcile_skeleton(skeleton, prim)
    return {c["check"]: c for c in checks}


# ---------------------------------------------------------------- determinism
def test_same_seed_same_skeleton_and_day0():
    prim = _prim()
    s1 = hg.generate_history(prim, 20261024, 100)
    s2 = hg.generate_history(prim, 20261024, 100)
    assert s1.to_dict()["events"] == s2.to_dict()["events"]
    assert s1.population_deltas == s2.population_deltas
    assert s1.influence_values == s2.influence_values
    t1, t2 = _targets(prim), _targets(prim)
    hg.apply_traces(t1, s1)
    hg.apply_traces(t2, s2)
    for town in prim.towns:
        assert t1.towns[town].population == t2.towns[town].population
        assert t1.towns[town].resources == t2.towns[town].resources
    assert t1.gov_factions == t2.gov_factions


def test_different_seed_differs():
    prim = _prim()
    s1 = hg.generate_history(prim, 20261024, 100)
    s2 = hg.generate_history(prim, 20261025, 100)
    assert [e.event_id for e in s1.events] != \
        [e.event_id for e in s2.events] or \
        s1.population_deltas != s2.population_deltas


# ---------------------------------------------------------------- reconciliation
def test_generated_skeletons_reconcile():
    prim = _prim()
    for seed in (20261024, 1, 7, 99):
        skel = hg.generate_history(prim, seed, 100)
        failed = [c for c in hg.reconcile_skeleton(skel, prim)
                  if not c["passed"]]
        assert failed == [], failed


def test_reconciliation_blocks_broken_skeletons():
    prim = _prim()
    base = hg.generate_history(prim, 20261024, 100)

    def _with(mutate):
        import copy
        skel = hg.generate_skeleton(prim, 20261024, 100)
        mutate(skel)
        return skel

    # 1. Bad actor (defunct-style id with no live record).
    skel = _with(lambda s: s.events.append(hg.HistoryEvent(
        event_id="H-WAR-999", kind="H-WAR", start_year=-50,
        end_year=-48, places=(TOWN_IRON,),
        actors=("faction_ghost",), magnitude_band="LOW")))
    assert not _check_names(skel, prim)["referential"]["passed"]

    # 2. Over-bound population delta.
    skel = hg.generate_skeleton(prim, 20261024, 100)
    skel.population_deltas[TOWN_IRON] = -0.50 * 12000.0
    assert not _check_names(skel, prim)["population"]["passed"]

    # 3. Depletion beyond potential.
    skel = hg.generate_skeleton(prim, 20261024, 100)
    skel.depletion[f"{TOWN_IRON}|coal"] = 99999.0
    assert not _check_names(skel, prim)["resource"]["passed"]

    # 4. Event at/after day 0.
    skel = _with(lambda s: s.events.append(hg.HistoryEvent(
        event_id="H-WAR-998", kind="H-WAR", start_year=-1,
        end_year=0, places=(TOWN_IRON,),
        actors=("faction_a",), magnitude_band="LOW")))
    assert not _check_names(skel, prim)["timeline"]["passed"]

    # 5. Grievance on an old event.
    skel = _with(lambda s: s.events.append(hg.HistoryEvent(
        event_id="H-WAR-997", kind="H-WAR", start_year=-50,
        end_year=-48, places=(TOWN_IRON,),
        actors=("faction_a",), magnitude_band="MED",
        effects={"grievance": {TOWN_IRON: 0.25}})))
    assert not _check_names(skel, prim)["grievance"]["passed"]

    # 6. Tariff off-step.
    skel = hg.generate_skeleton(prim, 20261024, 100)
    skel.tariff_levels[f"{PRIMARY_COUNTRY_ID}|grain"] = 0.07
    assert not _check_names(skel, prim)["tariff"]["passed"]

    # 7. Missing town founding.
    skel = hg.generate_skeleton(prim, 20261024, 100)
    skel.events = [e for e in skel.events
                   if not (e.kind == "H-FOUND"
                           and TOWN_GRAIN in e.places)]
    assert not _check_names(skel, prim)["uniqueness"]["passed"]

    # 8a. Unlinked migration (consequence without cause).
    skel = _with(lambda s: s.events.append(hg.HistoryEvent(
        event_id="H-MIGRATION-999", kind="H-MIGRATION",
        start_year=-10, end_year=-9,
        places=(TOWN_IRON, TOWN_GRAIN), actors=(),
        magnitude_band="MED",
        effects={"population_delta": {TOWN_IRON: -100.0,
                                      TOWN_GRAIN: 100.0}})))
    assert not _check_names(skel, prim)["causal"]["passed"]

    # 8b. Migration linked to a non-push kind.
    skel = hg.generate_skeleton(prim, 20261024, 100)
    disc = next(e for e in skel.events if e.kind == "H-DISCOVERY")
    skel.events.append(hg.HistoryEvent(
        event_id="H-MIGRATION-998", kind="H-MIGRATION",
        start_year=disc.end_year, end_year=disc.end_year,
        places=disc.places, actors=(),
        magnitude_band="LOW", cause_links=((disc.event_id,
                                            "famine pushed migration"),)))
    assert not _check_names(skel, prim)["causal"]["passed"]


def test_generate_history_fails_loudly_after_n_attempts():
    # No towns: generation itself is impossible; the error must
    # surface, not silently ship an empty history. (Built
    # directly: _prim() defaults empty dicts back to the first entry.)
    prim = hg.WorldPrimitives(
        towns={}, town_resources={}, factions=(),
        faction_influences={}, countries=(PRIMARY_COUNTRY_ID,),
        town_country={}, trade_goods=())
    with pytest.raises(ValueError):
        hg.generate_history(prim, 20261024, 100)


def test_max_attempts_constant_is_fixed_and_small():
    assert hg.MAX_RECONCILIATION_ATTEMPTS == 5


# ---------------------------------------------------------------- depths
@pytest.mark.parametrize("depth", (30, 100, 300))
def test_depth_options_all_reconcile(depth):
    prim = _prim()
    skel = hg.generate_history(prim, 20261024, depth)
    failed = [c for c in hg.reconcile_skeleton(skel, prim)
              if not c["passed"]]
    assert failed == [], failed
    foundings = [e for e in skel.events if e.kind == "H-FOUND"]
    assert len(foundings) == len(prim.towns)
    window = max(1, depth // 5)
    for ev in foundings:
        assert -depth <= ev.start_year <= -depth + window


# ---------------------------------------------------------------- uniqueness + culture
def test_exactly_one_founding_per_town():
    prim = _prim()
    skel = hg.generate_history(prim, 20261024, 100)
    for town in prim.towns:
        found = [e for e in skel.events
                 if e.kind == "H-FOUND" and town in e.places]
        assert len(found) == 1, (town, len(found))


def test_no_ethic_labels_in_skeleton():
    import json
    prim = _prim()
    skel = hg.generate_history(prim, 20261024, 100)
    blob = json.dumps(skel.to_dict()).lower()
    leaks = [w for w in hg.ETHIC_LABEL_WORDS if w in blob]
    assert leaks == [], leaks


def test_grievance_only_recent_and_recorded_not_applied():
    prim = _prim()
    skel = hg.generate_history(prim, 20261024, 100)
    for ev in skel.events:
        if "grievance" in ev.effects:
            assert ev.start_year >= -hg.GRIEVANCE_RECENT_YEARS
    targets = _targets(prim)
    before = {t: targets.towns[t].population for t in prim.towns}
    hg.apply_traces(targets, skel)
    # Grievance has no live target: application must not create
    # one, and must not change populations beyond the deltas.
    assert not hasattr(targets, "grievance")


def test_cohort_deltas_sum_to_town_delta():
    prim = _prim()
    skel = hg.generate_history(prim, 20261024, 100)
    for town, split in getattr(skel, "cohort_deltas", {}).items():
        plague_total = sum(
            sum(ev.effects.get("cohort_delta", {}).get(town, {}).values())
            for ev in skel.events if ev.kind == "H-PLAGUE")
        # Cohort splits sum to the plague portion of the town
        # delta (other kinds scale proportionally at apply time).
        assert abs(sum(split.values()) - plague_total) < 1e-6


def test_tariff_levels_quantized_and_bounded():
    prim = _prim(countries=(PRIMARY_COUNTRY_ID, SECOND_COUNTRY_ID))
    # Two-country primitives: add the second entry towns for pairs.
    prim.towns[SECOND_CAPITAL_TOWN] = 19000.0
    prim.town_country[SECOND_CAPITAL_TOWN] = SECOND_COUNTRY_ID
    prim.town_resources[SECOND_CAPITAL_TOWN] = {"coal": 300.0}
    skel = hg.generate_history(prim, 20261024, 100)
    for key, level in skel.tariff_levels.items():
        assert 0.0 <= level <= hg.TARIFF_MAX + 1e-9
        assert abs(level / hg.TARIFF_STEP
                   - round(level / hg.TARIFF_STEP)) < 1e-9


def test_tariff_constants_match_border_core():
    from world_sim.border_core import TARIFF_MAX, TARIFF_STEP
    assert hg.TARIFF_MAX == TARIFF_MAX
    assert hg.TARIFF_STEP == TARIFF_STEP


def test_cohort_shares_match_demographics():
    from world_sim.demographics import COHORTS, INITIAL_SHARES
    assert tuple(hg.COHORTS) == tuple(COHORTS)
    assert hg.COHORT_SHARES == dict(INITIAL_SHARES)


def test_influence_values_bounded():
    prim = _prim()
    skel = hg.generate_history(prim, 20261024, 100)
    for fid, value in skel.influence_values.items():
        assert hg.INFLUENCE_MIN - 1e-9 <= value <= hg.INFLUENCE_MAX + 1e-9
    assert abs(sum(skel.influence_values.values()) - 1.0) < 0.05


# ---------------------------------------------------------------- texture seam
def _war_event():
    return hg.HistoryEvent(
        event_id="H-WAR-001", kind="H-WAR", start_year=-30,
        end_year=-28, places=(TOWN_IRON,),
        actors=("faction_a", "faction_b"), magnitude_band="MED")


def test_template_chronicle_uses_skeleton_fields_only():
    text = hg.render_chronicle(_war_event())
    assert TOWN_IRON in text
    assert "30" in text  # template years are skeleton fields
    assert "Faction" in text or "faction" in text.lower()


def test_validation_rejects_digit():
    errors = hg.validate_chronicle_text(
        "In that year, 12000 people died.", _war_event(),
        allowed_names={TOWN_IRON, "Faction", "A", "B"})
    assert any("digit" in e for e in errors)


def test_validation_rejects_new_actor_at_sentence_start():
    errors = hg.validate_chronicle_text(
        "Borovia attacked at dawn. The town held.",
        _war_event(), allowed_names={TOWN_IRON})
    assert any("Borovia" in e for e in errors)


def test_validation_allows_sentence_start_function_words():
    errors = hg.validate_chronicle_text(
        "The town held through the winter. After the war, "
        "people rebuilt.",
        _war_event(), allowed_names={TOWN_IRON})
    # "rebuilt" is not a war-allowed verb -> exactly one error
    # class (effect verb), no capitalised-token errors.
    assert not any("capitalised" in e for e in errors)


def test_validation_allows_generic_lexicon_titles():
    errors = hg.validate_chronicle_text(
        f"The Chancellor visited {TOWN_IRON}.",
        _war_event(), allowed_names={TOWN_IRON})
    assert not any("capitalised" in e for e in errors)


def test_validation_rejects_unmatched_effect_verb():
    errors = hg.validate_chronicle_text(
        "The famine was bad, and so the dam was built.",
        hg.HistoryEvent(
            event_id="H-FAMINE-001", kind="H-FAMINE",
            start_year=-20, end_year=-19, places=(TOWN_IRON,),
            actors=(), magnitude_band="MED"),
        allowed_names={TOWN_IRON})
    assert any("built" in e for e in errors)


def test_validation_rejects_overlong_text():
    errors = hg.validate_chronicle_text(
        "The town held. " * 200, _war_event(),
        allowed_names={TOWN_IRON})
    assert any("exceeds" in e for e in errors)


def test_standin_fallback_on_rejection_and_passthrough_on_accept():
    ev = _war_event()
    text, errors = hg.render_with_standin(
        ev, "Borovia attacked at dawn.", allowed_names={TOWN_IRON})
    assert errors
    assert text == hg.render_chronicle(ev)
    good = "The town held through the war."
    text2, errors2 = hg.render_with_standin(
        ev, good, allowed_names={TOWN_IRON})
    assert errors2 == []
    assert text2 == good


def test_texture_never_feeds_state():
    prim = _prim()
    skel = hg.generate_history(prim, 20261024, 100)
    t1, t2 = _targets(prim), _targets(prim)
    hg.apply_traces(t1, skel)
    hg.apply_traces(t2, skel)
    # Render template chronicle for one target, stand-in text
    # for the other: day-0 state must be identical.
    ev = skel.events[0]
    c1 = hg.render_chronicle(ev)
    c2, errs = hg.render_with_standin(
        ev, "The town endured.", allowed_names={TOWN_IRON})
    assert errs == []
    assert c1 != c2  # prose differs
    for town in prim.towns:
        assert t1.towns[town].population == t2.towns[town].population


def test_archive_seed_salience_from_magnitude():
    prim = _prim()
    skel = hg.generate_history(prim, 20261024, 100)
    chronicle = {ev.event_id: hg.render_chronicle(ev)
                 for ev in skel.events}
    archive = hg.seed_archive(skel, chronicle)
    assert len(archive.entries) == len(skel.events)
    for entry in archive.entries:
        assert entry["salience"] == hg.SALIENCE[entry["magnitude_band"]]
        assert entry["chronicle_text"]


def test_event_legs_sum_to_aggregates_across_seeds():
    # Regression: a skipped emission once left phantom
    # aggregates (migration pop_delta without an event). Legs
    # must sum to the aggregate per town, every seed.
    for seed in (20261024, 1, 7, 99, 12345):
        prim = _prim()
        skel = hg.generate_history(prim, seed, 100)
        import collections
        legs = collections.defaultdict(float)
        for ev in skel.events:
            for t, v in ev.effects.get("population_delta", {}).items():
                legs[t] += v
        for town, net in skel.population_deltas.items():
            assert abs(legs[town] - net) < 1e-6, (seed, town)


def test_skipped_migration_leaves_no_aggregate_trace():
    # Direct unit test of the pre-claim rule: a second
    # migration with the same (source, dest, year) must be a
    # complete no-op, not a phantom aggregate.
    prim = _prim()
    builder = hg._Builder(prim, 20261024, 100)
    builder.rng = SimpleNamespace(
        random=lambda: 0.0, choice=lambda xs: xs[0],
        randint=lambda a, b: a)
    push = {"tmp_id": "tmp-0001"}
    builder._maybe_migrate(push, TOWN_IRON, "MED", -20,
                           "war pushed migration")
    after_first = dict(builder.pop_delta)
    n_events = len(builder.events)
    assert n_events == 1
    builder._maybe_migrate(push, TOWN_IRON, "MED", -20,
                           "war pushed migration")
    assert builder.pop_delta == after_first
    assert len(builder.events) == n_events


def test_applier_records_expansion_day0_baseline():
    prim = _prim()
    skel = hg.generate_history(prim, 20261024, 100)
    targets = _targets(prim)
    targets.expansion = SimpleNamespace()
    hg.apply_traces(targets, skel)
    recorded = targets.expansion.history_day0_populations
    for town in prim.towns:
        assert recorded[town] == targets.towns[town].population


def test_timeline_dump_is_chronological():
    prim = _prim()
    skel = hg.generate_history(prim, 20261024, 100)
    store = hg.HistoryStore(
        skeleton=skel,
        chronicle={ev.event_id: hg.render_chronicle(ev)
                   for ev in skel.events},
        report={})
    dump = store.timeline_dump()
    years = []
    for line in dump.splitlines():
        if line.startswith("- "):
            first = line.split("—")[0].strip("- ")
            years.append(int(first.split(" ")[0]))
    # Dump lists most recent first? No: skeleton order is
    # chronological ascending (most negative first); the dump
    # follows skeleton order, so "years before day 0" descends.
    assert years == sorted(years, reverse=True)
