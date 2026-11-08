"""D20 360-day harness runner (SE panel D20 harness design, 2026-10-31).

This script is HARNESS, not a simulation system: it creates no
world_sim/ module, changes no simulation rule, and changes no
threshold. It steps the shared Earth chain built by
world_sim/earth_chain.py build_earth_chain (EconomyWorld ->
InfrastructureWorld -> EnvironmentWorld, with Step 3
PlanetStocks, Step 4 OceanWorld, and LandIceWorld attached
before day 1), on the frozen D20 fixture manifest published
by world_sim/earth_world.py (tribunal rulings T1-T5,
2026-10-29). The A9 probe runner (run_a9_probe.py) stays
the frozen 75-day instrument; this harness never supersedes
it and never extends it into a 360-day mode.

Panel decisions implemented (D20 harness design, 2026-10-31):
- Q1: one shared builder used by probe and D20; the builder
  seeds fixture cohorts once; a second seed voids loudly.
- Q2: land-ice attach before day 1; the sea-level invariant
  is asserted daily after each step, outside timed time,
  within 1e-12; a breach voids the run.
- Q3: check_fixture_conservation() runs after each step,
  outside timed time; expected equals pinned plus births
  minus deaths; vault proof is FixtureConservation.csv,
  360 days times 32 towns, each row recording day, town,
  total, expected, diff; RunSummary carries the verdict;
  assert_cohorts_seeded is never re-run daily. The share
  check is the adjudicated F3 reading: partition identity
  (shares sum to 1 within 1e-9), never a daily 1e-9
  INITIAL_SHARES re-assert, which fails after stepping.
- Q4: no fixture cohort is debited for war deaths; the
  ValueError at demographics.py:845-852 is never caught or
  swallowed; a raised error ends the run and the partial
  vault is marked FAIL.
- Q5: the A6 per-system step-time breakdown comes from the
  360-day run only; per-day step times are recorded inside
  this harness. EconomyWorld.step() is timed as one wall
  time; the harness records the two post-step check times
  separately and states the decomposition limit honestly:
  finer per-system decomposition needs instrumentation of
  EconomyWorld.step internals, which this harness does not
  do. Replay fallback: a same-seed replay must reproduce
  the D20 non-timing vault bytes exactly, else the
  breakdown is void.
- F2 (roadmap Step 0, SE panel ruling 2026-11-08): the
  population-identity check runs after each step, outside
  timed time, beside the fixture check; vault proof is
  PopulationIdentity.csv, 360 days times (3 backbone +
  32 fixture) towns, each row recording day, kind, town,
  cohort sum, expected, Town.population, remaining, natural
  change, accounted change, diff. The F2 verdict is
  reported in the manifest and RunSummary; it does NOT
  gate the D20 timing verdict, which stays timing-only.

Frozen fixture (T1-T5), stated before day 1:
- Rule earth-fixture-v1, seed 20261024, 32 generated fixture
  towns, pinned 10000 per town, capital None, provenance rule.
- Manifest hash md5 of canonical JSON of the town list.
- A2 enforces exact-set match; mismatch voids the run.
- Fixture towns are GENERATED, never real Earth towns. A
  D20 pass validates timing scaling only, never Earth
  readiness for the 3-year run. Generated coordinates must
  never be cited as real places.

Step-time definition (harness): wall time of world.step()
only. Conservation checks, the sea-level assert, totals,
validate, checkpoint writes, and census are excluded; this
script performs none of them inside the timed region.
Serial stepping only: no xdist, no parallelism.
Determinism: md5 day-keyed noise only, no RNG, no wall-clock
content in vault files. The gate operator exports
PYTHONHASHSEED=0 (harness definition); the runner records
the hash-randomization flag and voids when it is on.

Exit codes: 0 run complete (verdict PASS for a 360-day run
meeting the gate, SMOKE_OK for any other day count, both
labelled); 2 VOID (a pre-step check failed or the sea-level
invariant breached; the vault holds the void manifest and
the reason); 1 any other failure (the partial vault holds
the days completed plus the error, marked FAIL).

Run:  PYTHONHASHSEED=0 python run_d20.py [--days 360] [--output-dir D20_Vault]
Vault: D20_Vault/ (default; refused when non-empty).
"""

from __future__ import annotations
import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parent.parent))
from world_sim.paths import EVIDENCE_ROOT, REPO_ROOT, RUNS_ROOT, VAULTS_ROOT

import argparse
import csv
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


from world_sim import earth_chain
from world_sim import earth_world
from world_sim.earth_grid import cell_field
from world_sim import fixture_conservation
from world_sim.ocean import ocean_of
from world_sim.persistence.checkpoint import CHECKPOINT_SCHEMA_VERSION
from world_sim import tier_profiles

SEED = 20261024
D20_DAYS = 360
TIER_NAME = "Max"
EXPECTED_SCHEMA_VERSION = 8
STEP_TIME_DEFINITION = "wall time of world.step() only"
STEP_TIME_EXCLUDED = [
    "fixture conservation check",
    "sea-level invariant assert",
    "totals",
    "validate",
    "checkpoint writes",
    "census",
]
MANIFEST_LABEL = earth_world.MANIFEST_LABEL
WINDOW_DAYS = 30
D20_GATE_RATIO = 3.0
EARLY_WINDOW_DAYS = 15
LATE_WINDOW_START_DAY = 301

EXIT_OK = 0
EXIT_ERROR = 1
EXIT_VOID = 2


class D20Void(Exception):
    """A pre-step check failed or the invariant breached; the run voids."""


def require_deterministic_hashing(hash_randomization: int) -> None:
    """Void unless the operator exported PYTHONHASHSEED=0.

    Hash randomization must be off for the D20 run: md5
    day-keyed noise is deterministic, but any
    hash-order-dependent path would not be. The runner
    records the flag; it cannot set it.
    """
    if hash_randomization:
        raise D20Void(
            "hash randomization is on (sys.flags.hash_randomization "
            f"= {hash_randomization}); operator must export "
            "PYTHONHASHSEED=0 before running; the run voids"
        )


def frozen_manifest() -> Dict[str, Any]:
    """The frozen fixture manifest, published by earth_world."""
    return earth_world.manifest()


def validate_preconditions(manifest_candidate: Dict[str, Any]) -> Dict[str, Any]:
    """Void on any drift from the frozen harness state.

    Checks, in order: hash randomization off, manifest equality
    (T5), checkpoint schema version 8, tier profile validity,
    ready_for_360_day False. Returns the harness definition record used.
    """
    require_deterministic_hashing(sys.flags.hash_randomization)
    try:
        earth_world.verify_manifest(manifest_candidate)
    except ValueError as exc:
        raise D20Void(f"manifest mismatch voids the run: {exc}") from exc
    if CHECKPOINT_SCHEMA_VERSION != EXPECTED_SCHEMA_VERSION:
        raise D20Void(
            f"checkpoint schema {CHECKPOINT_SCHEMA_VERSION} != "
            f"{EXPECTED_SCHEMA_VERSION}; schema drift voids the run"
        )
    profile = tier_profiles.get_profile(TIER_NAME)
    try:
        tier_profiles.validate_profile(profile)
    except ValueError as exc:
        raise D20Void(f"tier profile invalid, voids the run: {exc}") from exc
    harness = tier_profiles.d20_harness_definition()
    if harness.get("ready_for_360_day") is not False:
        raise D20Void(
            "ready_for_360_day is not False; the harness premise is stale, "
            "the run voids"
        )
    if harness.get("seed") != SEED:
        raise D20Void(
            f"harness seed {harness.get('seed')!r} != frozen {SEED!r}"
        )
    return harness


def _commit_hash() -> str:
    """The commit hash the run ran at (F6 hygiene). Never voids."""
    try:
        out = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=REPO_ROOT, capture_output=True, text=True, timeout=30,
        )
    except (OSError, subprocess.SubprocessError):
        return "unavailable"
    if out.returncode != 0:
        return "unavailable"
    return out.stdout.strip() or "unavailable"


def build_chain() -> Tuple[Any, Any, Any, List[Any], Any]:
    """Grid, fixture town cells, named chain, DemographicsWorld.

    Delegates to the shared Earth chain builder
    (world_sim/earth_chain.py, build_earth_chain, panel Q1/Q2):
    frozen manifest verified first, PlanetStocks, OceanWorld,
    and LandIceWorld attached, fixture cohorts seeded once,
    assert_cohorts_seeded on the fixture store, day 1 ready.
    No town is created beyond the frozen fixture attachments.
    """
    try:
        return earth_chain.build_earth_chain(seed=SEED)
    except ValueError as exc:
        raise D20Void(f"chain construction failed, voids the run: {exc}") from exc
    except earth_chain.EarthChainError as exc:
        raise D20Void(f"chain construction failed, voids the run: {exc}") from exc


def check_sea_level_invariant(env: Any, day: int) -> float:
    """Assert the sea-level invariant within 1e-12; void on breach.

    Runs after a step, outside the timed region. Returns the
    absolute diff. The expression is the F1 handoff verbatim:
    abs(sea_level_m - (thermal + melt)) < 1e-12.
    """
    ocean = ocean_of(env)
    if ocean is None:
        raise D20Void(
            "no OceanWorld attached; the sea-level invariant cannot "
            "be evaluated, the run voids"
        )
    diff = abs(
        ocean.sea_level_m
        - (ocean.thermal_sea_level_m + ocean.melt_sea_level_m)
    )
    if diff > 1e-12:
        raise D20Void(
            f"sea-level invariant breached on day {day}: diff {diff} "
            "> 1e-12; the run voids"
        )
    return diff


def check_cohorts(demo: Any) -> List[str]:
    """J1: assert seeded fixture cohorts, seed nothing, void on gaps.

    Reads demo.fixture_cohorts only, never demo.cohorts.
    """
    cohorts = getattr(demo, "fixture_cohorts", None)
    if not isinstance(cohorts, dict):
        raise D20Void(
            "DemographicsWorld carries no fixture_cohorts mapping; "
            "the J1 check cannot be evaluated, the run voids"
        )
    try:
        earth_world.assert_cohorts_seeded(cohorts)
    except ValueError as exc:
        raise D20Void(f"J1 cohort check failed, voids the run: {exc}") from exc
    return sorted(cohorts)


def step_days(
    economy: Any,
    demo: Any,
    cells: List[Any],
    grid: Any,
    days: int,
    env: Any,
    conservation_path: Path,
    daily: List[Dict[str, Any]],
    town_rain: List[Dict[str, Any]],
    timings: List[Dict[str, Any]],
    identity_path: Optional[Path] = None,
) -> Tuple[bool, Optional[bool]]:
    """Step serially; time world.step() only, check after each step.

    Appends to the caller-owned daily, town_rain, and timings
    lists, so a mid-run failure keeps the days completed in
    the partial vault. The fixture-conservation check and the
    sea-level invariant assert run after each step, outside
    the timed region; an invariant breach voids the run. The
    conservation rows are appended to FixtureConservation.csv
    as the run proceeds, so a partial vault keeps the days
    completed. When identity_path is given, the F2
    population-identity check runs beside the fixture check
    after each step, outside timed time, and its rows are
    appended to PopulationIdentity.csv. No exception from the
    step itself is caught here: a fixture war-death ValueError
    (panel Q4) propagates to the caller, which marks the
    partial vault FAIL. Returns (conservation verdict,
    identity verdict): each True only when every stepped day
    verified; the identity verdict is None when no identity
    path was given. The D20 timing verdict never depends on
    the identity verdict.
    """
    conservation_verdict = True
    identity_verdict: Optional[bool] = None
    identity_state: Optional[Dict[str, Any]] = None
    for _ in range(days):
        t0 = time.perf_counter()
        economy.step()
        step_seconds = time.perf_counter() - t0
        day = economy.day
        t1 = time.perf_counter()
        rows, day_verdict = fixture_conservation.check_fixture_conservation(demo, day)
        conservation_seconds = time.perf_counter() - t1
        if not day_verdict:
            conservation_verdict = False
        fixture_conservation.write_fixture_conservation_csv(conservation_path, rows)
        if identity_path is not None:
            id_rows, day_id_verdict, identity_state = (
                fixture_conservation.check_population_identity(
                    demo, day, identity_state))
            if identity_verdict is None:
                identity_verdict = True
            if not day_id_verdict:
                identity_verdict = False
            fixture_conservation.write_population_identity_csv(
                identity_path, id_rows)
        t2 = time.perf_counter()
        check_sea_level_invariant(env, day)
        sea_level_seconds = time.perf_counter() - t2
        population = float(demo.total_population)
        rains = [float(cell_field(grid, cell.cell_id, "rain", day)) for cell in cells]
        for cell, rain in zip(cells, rains):
            town_rain.append(
                {
                    "town": cell.town_name,
                    "cell_id": cell.cell_id,
                    "day": day,
                    "rain": rain,
                }
            )
        daily.append(
            {
                "day": day,
                "step_seconds": step_seconds,
                "population_total": population,
                "union_town_count": len(getattr(demo, "cohorts", {})),
                "fixture_town_count": len(cells),
                "rain_mean_fixture_towns": sum(rains) / len(rains) if rains else 0.0,
            }
        )
        timings.append(
            {
                "day": day,
                "step_seconds": step_seconds,
                "conservation_check_seconds": conservation_seconds,
                "sea_level_check_seconds": sea_level_seconds,
                "fixture_conservation_verdict": day_verdict,
            }
        )
        if day % 15 == 0:
            print(f"  day {day}: step {step_seconds:.3f}s, pop {population:,.1f}", flush=True)
    return conservation_verdict, identity_verdict


def rain_window_means(
    town_rain: List[Dict[str, Any]], days: int
) -> List[Dict[str, Any]]:
    """30-day mean town rain per complete window; remainder partial, never scaled."""
    rows: List[Dict[str, Any]] = []
    towns = sorted({row["town"] for row in town_rain})
    start = 1
    while start <= days:
        end = min(start + WINDOW_DAYS - 1, days)
        complete = (end - start + 1) == WINDOW_DAYS
        for town in towns:
            values = [r["rain"] for r in town_rain if r["town"] == town and start <= r["day"] <= end]
            rows.append(
                {
                    "town": town,
                    "window_start_day": start,
                    "window_end_day": end,
                    "mean_rain": sum(values) / len(values) if values else 0.0,
                    "complete_window": complete,
                }
            )
        start = end + 1
    return rows


def window_means(
    daily: List[Dict[str, Any]],
    days_requested: int,
) -> Tuple[Optional[float], Optional[float], Optional[float], Optional[str]]:
    """Early/late window means, D20 ratio, and gate verdict.

    The ratio needs the full 360-day run: days 1-15 mean and
    days 301-360 mean. Any shorter run reports NOT_MEASURED.
    A ratio above 3.0x is a finding, never a tuning prompt.
    """
    if days_requested != D20_DAYS or len(daily) != D20_DAYS:
        return None, None, None, "NOT_MEASURED"
    early = [row["step_seconds"] for row in daily if row["day"] <= EARLY_WINDOW_DAYS]
    late = [row["step_seconds"] for row in daily if row["day"] >= LATE_WINDOW_START_DAY]
    if len(early) != EARLY_WINDOW_DAYS or len(late) != D20_DAYS - LATE_WINDOW_START_DAY + 1:
        return None, None, None, "NOT_MEASURED"
    early_mean = sum(early) / len(early)
    late_mean = sum(late) / len(late)
    ratio = late_mean / early_mean if early_mean > 0 else None
    if ratio is None:
        return early_mean, late_mean, None, "NOT_MEASURED"
    gate = "PASS" if ratio <= D20_GATE_RATIO else "FAIL"
    return early_mean, late_mean, ratio, gate


def _entity_counts(row: Dict[str, Any]) -> Dict[str, Any]:
    """Entity counts for one day, without the wall-clock step time.

    The manifest must stay byte-identical across same-seed
    replays (panel Q5 replay fallback); step_seconds is
    timing, never state, so it stays out of this record.
    """
    return {
        "day": row["day"],
        "population_total": row["population_total"],
        "union_town_count": row["union_town_count"],
        "fixture_town_count": row["fixture_town_count"],
        "rain_mean_fixture_towns": row["rain_mean_fixture_towns"],
    }


def _write_csv(path: Path, fieldnames: List[str], rows: List[Dict[str, Any]]) -> None:
    with open(path, "w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row[key] for key in fieldnames})


def _write_json(path: Path, payload: Dict[str, Any]) -> None:
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(json.dumps(payload, sort_keys=True, indent=2))
        fh.write("\n")


def _summary_text(
    verdict: str,
    manifest: Dict[str, Any],
    days_stepped: int,
    days_requested: int,
    early_mean: Optional[float],
    late_mean: Optional[float],
    ratio: Optional[float],
    gate_verdict: str,
    conservation_verdict: Optional[bool],
    identity_verdict: Optional[bool],
    cap_exceedances: List[Dict[str, Any]],
    j1_result: str,
    entity_start: Optional[Dict[str, Any]],
    entity_end: Optional[Dict[str, Any]],
    reason: Optional[str],
    commit_hash: str,
    pythonhashseed: str,
) -> str:
    lines = [
        "# D20 360-day run — run summary\n\n",
        "- Fixture towns: GENERATED FIXTURE - NOT A REAL EARTH TOWN.\n",
        "- This run validates timing scaling only. It is never Earth\n",
        "  readiness for the 3-year run.\n",
        f"- Verdict: {verdict}.\n",
        f"- Days stepped: {days_stepped} of {days_requested} requested.\n",
        f"- Rule: {manifest['rule_version']}; seed: {manifest['seed']}.\n",
        f"- Capital: {manifest['capital']}.\n",
        f"- Town count: {manifest['town_count']}.\n",
        f"- Manifest hash: {manifest['manifest_hash']}.\n",
        f"- Commit hash: {commit_hash}.\n",
        f"- PYTHONHASHSEED: {pythonhashseed}.\n",
        f"- Tier: {TIER_NAME} (stamp attached before day 1, never changed).\n",
        f"- Checkpoint schema: {EXPECTED_SCHEMA_VERSION}.\n",
        "- ready_for_360_day: False.\n",
        f"- J1 cohort check: {j1_result}.\n",
        "- Step-time definition: wall time of world.step() only.\n",
        "- Excluded from step time: fixture conservation check,\n",
        "  sea-level invariant assert, totals, validate, checkpoint\n",
        "  writes, census.\n",
        "- Per-system timing decomposition limit: EconomyWorld.step()\n",
        "  is timed as one wall time; the two post-step check times\n",
        "  are recorded separately in StepTimings.csv. Finer per-system\n",
        "  decomposition needs instrumentation of EconomyWorld.step\n",
        "  internals, which this harness does not do (A6, panel Q5).\n",
        "- Sea-level invariant: MEASURED (LandIceWorld attached before\n",
        "  day 1; asserted daily after each step, outside timed time,\n",
        "  within 1e-12; a breach voids the run).\n",
        "- A8 conservation: NOT_MEASURED (single-tier run; no coarsened\n",
        "  counterpart run exists for comparison).\n",
        "- A2 cross-tier verdicts: NOT_RUN (only the Max tier ran; the\n",
        "  30-day town rain means in this vault are the Max-tier baseline).\n",
    ]
    if conservation_verdict is None:
        lines.append("- Fixture conservation: NOT_EVALUATED (no day stepped).\n")
    else:
        lines.append(
            f"- Fixture conservation: {'PASS' if conservation_verdict else 'FAIL'} "
            "(check_fixture_conservation after each step, outside timed\n"
            "  time; proof in FixtureConservation.csv, exact diff per row).\n"
        )
    if identity_verdict is None:
        lines.append("- Population identity (F2): NOT_EVALUATED (no day stepped).\n")
    else:
        lines.append(
            f"- Population identity (F2): {'PASS' if identity_verdict else 'FAIL'} "
            "(check_population_identity after each step, outside timed\n"
            "  time; proof in PopulationIdentity.csv, exact diff per row).\n"
        )
    if early_mean is None or late_mean is None or ratio is None:
        lines.append("- Early-window (days 1-15) mean step seconds: NOT_MEASURED.\n")
        lines.append("- Late-window (days 301-360) mean step seconds: NOT_MEASURED.\n")
        lines.append("- D20 ratio: NOT_MEASURED (no full 360-day window).\n")
    else:
        lines.append(
            f"- Early-window (days 1-15) mean step seconds: {early_mean:.6f}.\n"
        )
        lines.append(
            f"- Late-window (days 301-360) mean step seconds: {late_mean:.6f}.\n"
        )
        lines.append(
            f"- D20 ratio (late mean / early mean): {ratio:.6f} "
            f"(gate at most {D20_GATE_RATIO}x; verdict {gate_verdict}).\n"
        )
        if gate_verdict == "FAIL":
            lines.append(
                "- A ratio above the gate is a finding, never a tuning prompt.\n"
            )
    if entity_start is not None and entity_end is not None:
        lines.append(
            f"- Entity counts, day {entity_start['day']}: population "
            f"{entity_start['population_total']:.1f}, union towns "
            f"{entity_start['union_town_count']}, fixture towns "
            f"{entity_start['fixture_town_count']}.\n"
        )
        lines.append(
            f"- Entity counts, day {entity_end['day']}: population "
            f"{entity_end['population_total']:.1f}, union towns "
            f"{entity_end['union_town_count']}, fixture towns "
            f"{entity_end['fixture_town_count']}.\n"
        )
    else:
        lines.append("- Entity counts: NOT_MEASURED (no day stepped).\n")
    if cap_exceedances:
        lines.append(
            f"- Days over the {tier_profiles.TOTAL_CAP_S_PER_DAY} s/day total cap: "
            f"{len(cap_exceedances)} (finding, never a tuning prompt).\n"
        )
        for row in cap_exceedances:
            lines.append(f"  - Day {row['day']}: {row['step_seconds']:.3f}s.\n")
    else:
        lines.append("- Days over the total cap: 0.\n")
    if reason:
        lines.append(f"- Void/error reason: {reason}.\n")
    return "".join(lines)


def write_vault(
    output_dir: Path,
    manifest: Dict[str, Any],
    verdict: str,
    days_stepped: int,
    days_requested: int,
    daily: List[Dict[str, Any]],
    town_rain: List[Dict[str, Any]],
    window_means_rows: List[Dict[str, Any]],
    timings: List[Dict[str, Any]],
    cells: List[Any],
    tier_stamp: Dict[str, Any],
    j1_result: str,
    conservation_verdict: Optional[bool],
    identity_verdict: Optional[bool],
    reason: Optional[str],
) -> Dict[str, Any]:
    """Write every vault file except FixtureConservation.csv.

    FixtureConservation.csv is appended during stepping, so a
    partial vault keeps the days completed; this function
    never rewrites it. PopulationIdentity.csv is likewise
    appended during stepping. No timestamps, no RNG, sorted keys.
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    town_set = earth_world.a2_town_set(manifest)
    rain_towns = sorted({row["town"] for row in town_rain})
    if daily and rain_towns != town_set:
        raise D20Void(
            "A2 town set in rain records != frozen fixture set; the run voids"
        )
    early_mean, late_mean, ratio, gate_verdict = window_means(daily, days_requested)
    cap = tier_profiles.TOTAL_CAP_S_PER_DAY
    cap_exceedances = [row for row in daily if row["step_seconds"] > cap]
    commit_hash = _commit_hash()
    pythonhashseed = os.environ.get("PYTHONHASHSEED", "unset")
    entity_start = _entity_counts(daily[0]) if daily else None
    entity_end = _entity_counts(daily[-1]) if daily else None
    record = {
        "run": "D20 360-day run",
        "verdict": verdict,
        "days_requested": days_requested,
        "days_stepped": days_stepped,
        "smoke": days_requested != D20_DAYS,
        "rule_version": manifest["rule_version"],
        "seed": manifest["seed"],
        "capital": manifest["capital"],
        "town_count": manifest["town_count"],
        "towns": manifest["towns"],
        "manifest_hash": manifest["manifest_hash"],
        "commit_hash": commit_hash,
        "pythonhashseed": pythonhashseed,
        "label": manifest["label"],
        "tier": TIER_NAME,
        "tier_stamp": tier_stamp,
        "checkpoint_schema_version": EXPECTED_SCHEMA_VERSION,
        "ready_for_360_day": False,
        "step_time_definition": STEP_TIME_DEFINITION,
        "step_time_excluded": list(STEP_TIME_EXCLUDED),
        "hash_randomization": sys.flags.hash_randomization,
        "xdist": "none; serial stepping only",
        "j1_cohort_check": j1_result,
        "a2_town_set_exact_match": (rain_towns == town_set) if daily else True,
        "a2_cross_tier_verdict": "NOT_RUN",
        "a8_conservation_verdict": "NOT_MEASURED",
        "sea_level_invariant": "MEASURED",
        "fixture_conservation_verdict": (
            "NOT_EVALUATED"
            if conservation_verdict is None
            else ("PASS" if conservation_verdict else "FAIL")
        ),
        "population_identity_verdict": (
            "NOT_EVALUATED"
            if identity_verdict is None
            else ("PASS" if identity_verdict else "FAIL")
        ),
        "d20_ratio": ratio,
        "d20_gate_ratio": D20_GATE_RATIO,
        "d20_gate_verdict": gate_verdict,
        "early_window_days_1_15_mean_step_seconds": early_mean,
        "late_window_days_301_360_mean_step_seconds": late_mean,
        "total_cap_s_per_day": cap,
        "cap_exceedance_days": [row["day"] for row in cap_exceedances],
        "entity_counts_start": entity_start,
        "entity_counts_end": entity_end,
        "reason": reason,
    }
    _write_json(output_dir / "manifest.json", record)
    _write_json(
        output_dir / "town_cells.json",
        {"town_cells": [cell.as_dict() for cell in cells]},
    )
    _write_csv(
        output_dir / "DailyAggregates.csv",
        ["day", "step_seconds", "population_total", "union_town_count",
         "fixture_town_count", "rain_mean_fixture_towns"],
        daily,
    )
    _write_csv(
        output_dir / "TownDailyRainfall.csv",
        ["town", "cell_id", "day", "rain"],
        town_rain,
    )
    _write_csv(
        output_dir / "TownRainfall30d.csv",
        ["town", "window_start_day", "window_end_day", "mean_rain", "complete_window"],
        window_means_rows,
    )
    _write_csv(
        output_dir / "StepTimings.csv",
        ["day", "step_seconds", "conservation_check_seconds",
         "sea_level_check_seconds", "fixture_conservation_verdict"],
        timings,
    )
    (output_dir / "RunSummary.md").write_text(
        _summary_text(
            verdict, manifest, days_stepped, days_requested,
            early_mean, late_mean, ratio, gate_verdict,
            conservation_verdict, identity_verdict,
            cap_exceedances, j1_result,
            entity_start, entity_end, reason,
            commit_hash, pythonhashseed,
        ),
        encoding="utf-8",
    )
    return record


def run_d20(days: int, output_dir: Path) -> Dict[str, Any]:
    """Run the D20 harness. Raises D20Void (exit 2) or propagates errors (exit 1).

    A mid-run failure writes the partial vault first: verdict
    VOID for an invariant breach or pre-step failure, FAIL
    for any other error (panel Q4: the error is never
    swallowed; it ends the run). FixtureConservation.csv
    holds the days completed in either case.
    """
    if days < 1:
        raise D20Void(f"days {days} < 1; nothing to step")
    if output_dir.exists() and any(output_dir.iterdir()):
        raise D20Void(
            f"output dir {output_dir} is non-empty; refusing to overwrite evidence"
        )
    manifest = frozen_manifest()
    tier_run = tier_profiles.TierRun(TIER_NAME)
    tier_stamp = tier_run.stamp
    try:
        validate_preconditions(manifest)
    except D20Void as exc:
        write_vault(
            output_dir, manifest, "VOID", 0, days, [], [], [],
            [], [], tier_stamp, "NOT_EVALUATED", None, None, str(exc),
        )
        raise
    try:
        economy, env, grid, cells, demo = build_chain()
    except D20Void as exc:
        write_vault(
            output_dir, manifest, "VOID", 0, days, [], [], [],
            [], [], tier_stamp, "NOT_EVALUATED", None, None, str(exc),
        )
        raise
    try:
        cohort_towns = check_cohorts(demo)
    except D20Void as exc:
        write_vault(
            output_dir, manifest, "VOID", 0, days, [], [], [],
            [], cells, tier_stamp, f"FAIL: {exc}", None, None, str(exc),
        )
        raise
    j1_result = f"PASS: cohort check passed; {len(cohort_towns)} cohort towns present"
    output_dir.mkdir(parents=True, exist_ok=True)
    conservation_path = output_dir / "FixtureConservation.csv"
    identity_path = output_dir / "PopulationIdentity.csv"
    daily: List[Dict[str, Any]] = []
    town_rain: List[Dict[str, Any]] = []
    timings: List[Dict[str, Any]] = []
    conservation_verdict: Optional[bool] = None
    identity_verdict: Optional[bool] = None
    try:
        conservation_verdict, identity_verdict = step_days(
            economy, demo, cells, grid, days, env, conservation_path,
            daily, town_rain, timings, identity_path,
        )
    except D20Void as exc:
        # Invariant breach: partial vault, verdict VOID, then propagate.
        if timings:
            conservation_verdict = all(
                t["fixture_conservation_verdict"] for t in timings
            )
        partial_rows = rain_window_means(town_rain, len(daily))
        write_vault(
            output_dir, manifest, "VOID", len(daily), days,
            daily, town_rain, partial_rows, timings, cells,
            tier_stamp, j1_result, conservation_verdict,
            identity_verdict, str(exc),
        )
        raise
    except Exception as exc:  # noqa: BLE001 - Q4: never swallow; mark FAIL, re-raise
        if timings:
            conservation_verdict = all(
                t["fixture_conservation_verdict"] for t in timings
            )
        partial_rows = rain_window_means(town_rain, len(daily))
        write_vault(
            output_dir, manifest, "FAIL", len(daily), days,
            daily, town_rain, partial_rows, timings, cells,
            tier_stamp, j1_result, conservation_verdict,
            identity_verdict, str(exc),
        )
        raise
    window_rows = rain_window_means(town_rain, days)
    _early, _late, _ratio, gate_verdict = window_means(daily, days)
    if days == D20_DAYS:
        verdict = "PASS" if (gate_verdict == "PASS" and conservation_verdict) else "FAIL"
    else:
        verdict = "SMOKE_OK"
    record = write_vault(
        output_dir, manifest, verdict, days, days,
        daily, town_rain, window_rows, timings, cells, tier_stamp,
        j1_result, conservation_verdict, identity_verdict, None,
    )
    return record


def main(argv: Optional[List[str]] = None) -> int:
    """CLI: freeze, check, step, write. No full suite, no markers."""
    parser = argparse.ArgumentParser(description="D20 360-day harness runner.")
    parser.add_argument("--days", type=int, default=D20_DAYS,
                        help="Days to step (360 for the real D20 run; any other count is labelled SMOKE).")
    parser.add_argument("--output-dir", type=Path, default=RUNS_ROOT / "D20_Vault",
                        help="Vault directory (refused when non-empty).")
    parser.add_argument("--seed", type=int, default=SEED,
                        help="Chain seed (frozen default 20261024; any other value voids at manifest check).")
    args = parser.parse_args(argv)
    if args.seed != SEED:
        print(
            f"VOID: seed {args.seed} != frozen {SEED}; the run voids",
            file=sys.stderr,
        )
        return EXIT_VOID
    try:
        record = run_d20(args.days, args.output_dir)
    except D20Void as exc:
        print(f"VOID: {exc}", file=sys.stderr)
        return EXIT_VOID
    except Exception as exc:  # noqa: BLE001 - partial vault already written; report and exit 1
        print(f"ERROR: {exc}", file=sys.stderr)
        return EXIT_ERROR
    print(
        f"D20 verdict: {record['verdict']}; "
        f"days stepped: {record['days_stepped']}; "
        f"population identity: {record['population_identity_verdict']}; "
        f"vault: {args.output_dir}",
        flush=True,
    )
    return EXIT_OK


if __name__ == "__main__":
    raise SystemExit(main())
