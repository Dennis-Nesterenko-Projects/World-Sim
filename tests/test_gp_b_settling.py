"""GP-B settling checks (GP15 only) — tariff-tension coercion term.

GP15 proves on the two-country BorderCoreWorld harness, 360 days,
seeds 20261024 + 20261025, constructed IN-TEST (run_border.py has no
--seed flag; SEED is fixed 20261024). GP10 rides Step 2 and GP16
closes by verification — neither proves here. Country ids come from
the registry (entries_in_order), never hardcoded — the second
country's id differs by seed (kelhart / wenmont). Town and faction
names are never hardcoded: factions are found by sector, flip
candidates by live scan. GOODS members (food, metal, ...) are
constants, not invented names.
"""
import pytest

from world_sim.border_core import BorderCoreWorld
from world_sim.country_registry import generate_second_entry
from world_sim.neutral_gen import PRIMARY_COUNTRY_ID

SEED_A = 20261024
SEED_B = 20261025
DAYS = 360
TARIFF_STEP = 0.05


def _harness(seed: int, days: int = DAYS) -> BorderCoreWorld:
    world = BorderCoreWorld(seed=seed, countries=[generate_second_entry(seed)])
    for _ in range(days):
        world.step()
    return world


def _other_country(world: BorderCoreWorld) -> str:
    return next(c for c in world._countries() if c != PRIMARY_COUNTRY_ID)


def _food_supporter(world: BorderCoreWorld):
    """The live faction supporting the Food sector, found by sector
    (never by name — faction names are seeded generation)."""
    govw = world.base._find_obj("GovernmentsWorld")
    supporters = [f for f in govw.factions.values()
                  if "Food" in f["supported_sectors"]]
    assert len(supporters) == 1
    return supporters[0]


@pytest.fixture(scope="module")
def harness_360():
    """One 360-day harness run per seed, shared by the
    trajectory assertions (read-only)."""
    return {seed: _harness(seed) for seed in (SEED_A, SEED_B)}


def test_gp15_tension_term_in_support():
    """GP15 form: _tariff_support returns tension_term = 0.10 x the
    importer's live tension level, and support includes it exactly.
    Both seeds; tension set on the live tension_levels dict."""
    for seed in (SEED_A, SEED_B):
        world = BorderCoreWorld(
            seed=seed, countries=[generate_second_entry(seed)])
        world._ensure_tension_state()
        other = _other_country(world)
        world.tension_levels[(other, PRIMARY_COUNTRY_ID)] = 1.0
        calc = world._tariff_support(PRIMARY_COUNTRY_ID, "food")
        assert calc["tension_term"] == pytest.approx(0.10)
        base = ((calc["gains"] - calc["losses"]) * calc["factor"]
                + calc["treasury_need"])
        assert calc["support"] == pytest.approx(base + 0.10)
        world.tension_levels[(other, PRIMARY_COUNTRY_ID)] = 0.0
        calc0 = world._tariff_support(PRIMARY_COUNTRY_ID, "food")
        assert calc0["tension_term"] == pytest.approx(0.0)
        assert calc0["support"] == pytest.approx(base)


def test_gp15_term_moves_tariff_decisive():
    """GP15 causality: the term MOVES a tariff that would not move
    without it. Measured on the parent: the live factions never
    enter the decisive band in 360 days (food support stays +0.04,
    every other good +0.62 or agreement-blocked), so the test scales
    the Food supporter's influence into the band (gains 0.15 vs
    losses 0.18, support -0.03, agreement holds) and sets the live
    tension level — the support -> direction -> move decision is
    entirely live code. Control (tension 0.0): no move. Treatment
    (tension 1.0): the food tariff moves 0.0 -> 0.05, recorded with
    tension_term 0.10. Both seeds; separate worlds per arm."""
    for seed in (SEED_A, SEED_B):
        for tension, expect_move in ((0.0, False), (1.0, True)):
            world = BorderCoreWorld(
                seed=seed, countries=[generate_second_entry(seed)])
            fac = _food_supporter(world)
            assert fac["influence"] == pytest.approx(0.22)
            fac["influence"] = 0.15
            world._ensure_tension_state()
            world.tension_levels[(_other_country(world),
                                   PRIMARY_COUNTRY_ID)] = tension
            calc = world._tariff_support(PRIMARY_COUNTRY_ID, "food")
            assert calc["gains"] == pytest.approx(0.15)
            assert calc["losses"] == pytest.approx(0.18)
            assert calc["support"] == pytest.approx(
                -0.03 + 0.10 * tension)
            assert calc["losses"] <= 2 * calc["gains"]
            world._move_tariffs()
            got = world.tariffs.get((PRIMARY_COUNTRY_ID, "food"), 0.0)
            if expect_move:
                assert got == pytest.approx(TARIFF_STEP)
                moves = [m for m in world.tariff_moves
                         if m["country"] == PRIMARY_COUNTRY_ID
                         and m["good"] == "food"]
                assert len(moves) == 1
                assert moves[0]["direction"] == "up"
                assert moves[0]["tension_term"] == pytest.approx(0.10)
            else:
                assert got == pytest.approx(0.0)
                assert not [m for m in world.tariff_moves
                            if m["country"] == PRIMARY_COUNTRY_ID
                            and m["good"] == "food"]


def test_gp15_term_recorded_on_harness(harness_360):
    """GP15 on the live 360-day trajectory, both seeds: tariffs
    move, every tariff_moves entry records tension_term in
    [0.0, 0.10], at least one move carries a positive term, and
    each recorded term equals 0.10 x the recorded tension (the
    record rounds tension to 3 decimals). Final tariffs stay
    bounded [0, 0.25] and match the parent trajectory (0.20 on the
    seven moved goods, 0.0 on cloth/furniture) — the term changes
    no natural outcome."""
    for seed, world in harness_360.items():
        assert world.tariff_moves, (seed, "zero tariff moves")
        assert max(m["tension_term"] for m in world.tariff_moves) > 0.05
        for m in world.tariff_moves:
            assert 0.0 <= m["tension_term"] <= 0.10
            assert abs(m["tension_term"] - 0.10 * m["tension"]) <= 1e-4
        for (country, good), rate in world.tariffs.items():
            assert 0.0 <= rate <= 0.25
        for good in ("food", "fuel", "metal", "lumber", "tools",
                     "housing_material", "medicine"):
            assert world.tariffs.get((PRIMARY_COUNTRY_ID, good),
                                     0.0) == pytest.approx(0.20)
        for good in ("cloth", "furniture"):
            assert world.tariffs.get((PRIMARY_COUNTRY_ID, good),
                                     0.0) == pytest.approx(0.0)


def test_gp15_marginal_flip():
    """GP15 reader (Q7): _spread_test flips a marginal candidate
    when the tariff rises one step. On a 45-day stepped harness
    (Grid C gate 680: seed 20261025 at 30d has 4 passing
    candidates, 0 flips C trajectory; 45d 8 passing 8 flips,
    60d 7/5, 90d 4/4; horizon canonical form, scan + duty
    identity unchanged),
    both seeds, scan live (town pair x good x qty) for a
    PRIMARY-importing candidate that passes at the current tariff
    and fails at +0.05; at least one must exist, and the flip must
    be explained by the duty delta alone (0.05 x p_exp x rate)."""
    for seed in (SEED_A, SEED_B):
        world = _harness(seed, days=45)
        towns = world._market_towns()
        found = None
        for exp_c in world._countries():
            for imp_c in world._countries():
                if exp_c == imp_c or imp_c != PRIMARY_COUNTRY_ID:
                    continue
                for et in [t for t in towns
                           if world._country_of_town(t) == exp_c]:
                    for it in [t for t in towns
                               if world._country_of_town(t) == imp_c]:
                        for good in ("food", "fuel", "metal", "lumber",
                                     "tools", "housing_material",
                                     "medicine", "cloth", "furniture"):
                            for qty in (100.0, 500.0):
                                cur = world.tariffs.get((imp_c, good), 0.0)
                                r0 = world._spread_test(
                                    et, it, good, None, exp_c, imp_c, qty=qty)
                                if r0 is None or not r0["importer_pass"]:
                                    continue
                                world.tariffs[(imp_c, good)] = round(
                                    cur + TARIFF_STEP, 4)
                                r1 = world._spread_test(
                                    et, it, good, None, exp_c, imp_c, qty=qty)
                                world.tariffs[(imp_c, good)] = cur
                                if r1 is not None and not r1["importer_pass"]:
                                    found = (et, it, good, qty, cur, r0, r1)
                                    break
                            if found:
                                break
                        if found:
                            break
                    if found:
                        break
                if found:
                    break
            if found:
                break
        assert found is not None, (seed, "no marginal flip candidate")
        et, it, good, qty, cur, r0, r1 = found
        assert r0["importer_pass"] is True
        assert r1["importer_pass"] is False
        duty_delta = TARIFF_STEP * r0["p_exp"] * r0["rate"]
        assert r1["landed_unit"] - r0["landed_unit"] == pytest.approx(
            duty_delta)
        assert r0["landed_unit"] < r0["p_imp"] <= r1["landed_unit"]


def test_tamper_tension_reader_breaks_gp15(monkeypatch):
    """Tamper: a dead tension read leaves tension_term 0.0
    everywhere — the decisive case does not move, and a 30-day
    stepped world records no positive term. The GP15 checks fail
    (not vacuous) when the term's reader is dead."""
    monkeypatch.setattr(BorderCoreWorld, "_tension_for_importer",
                        lambda self, imp_c: 0.0)
    for seed in (SEED_A, SEED_B):
        world = BorderCoreWorld(
            seed=seed, countries=[generate_second_entry(seed)])
        fac = _food_supporter(world)
        fac["influence"] = 0.15
        world._ensure_tension_state()
        world.tension_levels[(_other_country(world),
                               PRIMARY_COUNTRY_ID)] = 1.0
        world._move_tariffs()
        assert world.tariffs.get((PRIMARY_COUNTRY_ID, "food"),
                                 0.0) == pytest.approx(0.0)
    world = _harness(SEED_A, days=30)
    assert all(m["tension_term"] == pytest.approx(0.0)
               for m in world.tariff_moves)
