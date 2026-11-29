"""Household-cash wrap runner: Earth chain + HouseholdCashWorld.

SE-panel wrap placement, option (d), decided 2026-11-02 ~17:17 PST
(ruling register line 298; Dennis may overrule): one new runner
calls build_earth_chain, wraps tuple element 0 as
HouseholdCashWorld(base=economy), steps the wrapper, and uses
env, demo, grid, cells unchanged. Files untouched: earth_chain.py,
run_d20.py, unified_world.py, and every integrator-owned file
(construction.py, unified_world.py, integration.py, wiring.py,
market.py, simulation.py, reporting.py, world_factory.py).
HouseholdCashWorld arithmetic is untouched.

Semantics (SETT item 13, side (a), decided; T3 form, Q5
register 5741-5749): no pool exists — fund payments credit
named families directly (or the level-matched treasury); the
ledger holds trace/reader identities only, keys are towns never
households. Pay-OUT rates unchanged: welfare $0.50, pension
$1.00, unemployment $0.80 per day.

Checkpoint (panel verdict): FORMAT_VERSION is 2, no schema
change. Checkpoints written by this runner record the wrapper
type in their harness state; resume of a checkpoint without
that record, or of a world that is not a HouseholdCashWorld,
is refused explicitly. A resume whose safety-net sink is not
the wrapper's own ledger is refused explicitly: no silent
sink-None resume.

Proving run: 75 days, seed 20261024, PYTHONHASHSEED 0.
Day-30 checkpoint, resume in a fresh process, ledger to_state
equality against the uninterrupted run. Fixture conservation
and the sea-level invariant are checked every day, outside
any timing claim. The market-debit leg is reported, never
claimed: see the summary's market section.

Run:  PYTHONHASHSEED=0 python run_household_cash.py [--days 75]
        [--output-dir HouseholdCashWrap_Vault]
        [--resume-from <checkpoint dir or file>]
        [--prove]
Vault: daily pool rows, final snapshot, ledger state,
FixtureConservation.csv, RunSummary.md. An output dir is
refused when non-empty: evidence is never overwritten.

Exit codes: 0 run complete; 2 void (hash randomization on,
non-frozen seed, bad resume, invariant breach); 3
contaminated (a test-runner process was detected while
stepping; the vault is discarded); 1 any other failure.
"""

from __future__ import annotations
import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parent.parent))
from world_sim.paths import REPO_ROOT, RUNS_ROOT

import argparse
import csv
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


from world_sim import earth_chain  # noqa: E402
from world_sim import fixture_conservation  # noqa: E402
from world_sim.checkpoint import (  # noqa: E402
    FORMAT_VERSION,
    CheckpointConfigError,
    load_checkpoint,
    metadata_for,
    resolve_resume_path,
    save_checkpoint,
    verify_config,
)
from world_sim.household_cash import (  # noqa: E402
    HouseholdCashWorld,
    pool_rows,
    write_daily_csv,
    write_snapshot_json)
from world_sim.ocean import ocean_of  # noqa: E402

SEED = 20261024
DAYS = 75
CHECKPOINT_DAY = 30
WRAPPER_TYPE = "HouseholdCashWorld"
RUNNER_NAME = "run_household_cash.py"
EXPANSION_MODE = "earth"
WORLD_MODE = "earth"
SEA_LEVEL_TOL = 1e-12
DEFAULT_VAULT = "HouseholdCashWrap_Vault"
DEFAULT_PROVE_DIR = "HouseholdCashWrap_Prove"

EXIT_OK = 0
EXIT_ERROR = 1
EXIT_VOID = 2
EXIT_CONTAMINATED = 3


class WrapVoid(Exception):
    """A pre-step check, resume guard, or invariant failed; the run voids."""


class WrapContaminated(Exception):
    """A test-runner process was detected while stepping; discard the run."""


def require_deterministic_hashing() -> None:
    """Void unless the operator exported PYTHONHASHSEED=0."""
    if sys.flags.hash_randomization:
        raise WrapVoid(
            "hash randomization is on (sys.flags.hash_randomization "
            f"= {sys.flags.hash_randomization}); operator must export "
            "PYTHONHASHSEED=0 before running; the run voids"
        )


def _pytest_detected() -> bool:
    """True when a test-runner process is live besides this one.

    The match pattern is spelled with a bracket so the literal
    never appears in this process's own command line: the
    checker must never match itself.
    """
    try:
        out = subprocess.run(
            ["pgrep", "-f", "pytes[t]"],
            capture_output=True, text=True, timeout=30,
        )
    except (OSError, subprocess.SubprocessError):
        return False
    return out.returncode == 0 and bool(out.stdout.strip())


def _commit_hash() -> str:
    """The commit hash the run ran at. Never voids."""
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


def build_wrapped_world(seed: int = SEED) -> Tuple[Any, Any, Any, List[Any], Any]:
    """Wrap build_earth_chain element 0; other elements unchanged.

    Returns (wrapped, env, grid, cells, demo). earth_chain.py
    is called, never edited; the return shape is preserved
    for every other caller.
    """
    economy, env, grid, cells, demo = earth_chain.build_earth_chain(seed=seed)
    wrapped = HouseholdCashWorld(base=economy)
    return wrapped, env, grid, cells, demo


def _harness_state_for(wrapped: Any) -> Dict[str, Any]:
    """Harness state pickled with the world; records the wrapper type."""
    return {
        "run": "household_cash_wrap",
        "runner": RUNNER_NAME,
        "wrapper": WRAPPER_TYPE,
        "seed": SEED,
        "base": "build_earth_chain element 0 (EconomyWorld)",
        "commit": _commit_hash(),
        "format_version": FORMAT_VERSION,
    }


def require_wrapped_resume(world: Any, harness_state: Any) -> None:
    """Refuse any resume that is not a wrapped checkpoint. Explicit only.

    Refusals: harness state missing the wrapper record, harness
    state naming another wrapper, a loaded world that is not a
    HouseholdCashWorld, a missing SafetyNetWorld, or a
    safety-net sink that is not the wrapper's own ledger.
    A silent sink-None resume is never allowed.
    """
    if not isinstance(harness_state, dict) or harness_state.get("wrapper") != WRAPPER_TYPE:
        raise WrapVoid(
            "refusing resume: checkpoint carries no "
            f"{WRAPPER_TYPE} wrapper record in its harness state; "
            "old (unwrapped) checkpoints are never resumed silently"
        )
    if not isinstance(world, HouseholdCashWorld):
        raise WrapVoid(
            "refusing resume: loaded world is "
            f"{type(world).__name__}, not {WRAPPER_TYPE}"
        )
    safety_net = getattr(world, "_safety_net", None)
    if safety_net is None:
        raise WrapVoid(
            "refusing resume: resumed graph carries no SafetyNetWorld; "
            "the fund sink cannot be verified"
        )
    sink = getattr(safety_net, "household_cash_sink", None)
    if sink is not world.ledger:
        raise WrapVoid(
            "refusing resume: safety-net sink is not the wrapper "
            "ledger (sink-None/sink-mismatch resume refused)"
        )


def save_wrapped_checkpoint(output_dir: Path, wrapped: Any) -> Dict[str, Any]:
    """Save one checkpoint pair; the wrapper type rides in harness state."""
    return save_checkpoint(
        output_dir / "checkpoints",
        wrapped,
        _harness_state_for(wrapped),
        seed=SEED,
        expansion_mode=EXPANSION_MODE,
        capital_town=None,
        world_mode=WORLD_MODE,
    )


def load_wrapped_checkpoint(resume_from: Any) -> Tuple[Any, Dict[str, Any], Dict[str, Any]]:
    """Verify the sidecar BEFORE loading, then guard the loaded world."""
    pkl = resolve_resume_path(resume_from)
    meta = metadata_for(pkl)
    if meta is None:
        raise WrapVoid(
            f"refusing resume: no sidecar metadata for {pkl}; "
            "the checkpoint config cannot be verified"
        )
    try:
        verify_config(
            meta,
            seed=SEED,
            expansion_mode=EXPANSION_MODE,
            capital_town=None,
            world_mode=WORLD_MODE,
        )
    except CheckpointConfigError as exc:
        raise WrapVoid(f"refusing resume: checkpoint config mismatch: {exc}") from exc
    world, harness_state, _meta = load_checkpoint(pkl)
    require_wrapped_resume(world, harness_state)
    return world, harness_state, meta


def check_sea_level_invariant(env: Any, day: int) -> float:
    """Sea-level invariant within 1e-12; a breach voids the run."""
    ocean = ocean_of(env)
    if ocean is None:
        raise WrapVoid(
            "no OceanWorld attached; the sea-level invariant cannot "
            "be evaluated, the run voids"
        )
    diff = abs(
        ocean.sea_level_m
        - (ocean.thermal_sea_level_m + ocean.melt_sea_level_m)
    )
    if diff > SEA_LEVEL_TOL:
        raise WrapVoid(
            f"sea-level invariant breached on day {day}: diff {diff} "
            f"> {SEA_LEVEL_TOL}; the run voids"
        )
    return diff


def _write_csv(path: Path, fieldnames: List[str], rows: List[Dict[str, Any]]) -> None:
    with open(path, "w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row[key] for key in fieldnames})


def _market_section(wrapped: Any) -> Dict[str, Any]:
    """The market-debit leg, reported with its evidence, never claimed.

    MarketWorld is built only in transport_leg.py, never under
    EconomyWorld, so the wrapper's market reader is absent on
    the Earth chain and no market debit is recorded. The wrap
    changes nothing about that: it neither creates a market
    nor invents a debit.
    """
    market = getattr(wrapped, "_market", None)
    spending = sum(
        float(r.get("amount", 0.0))
        for r in (getattr(wrapped.ledger, "debit_rows", None) or [])
        if r.get("edge") == "pool_to_market"
    )
    return {
        "market_present": market is not None,
        "market_object": None if market is None else type(market).__name__,
        "market_spending_total": float(spending),
        "status": (
            "present: debits recorded from the market shadow reader"
            if market is not None
            else "absent (unchanged by wrap): _market is None, "
            "market_spending total 0.0; MarketWorld is built only "
            "in transport_leg.py, never under EconomyWorld, so "
            "HouseholdCashWorld._find_obj(\"MarketWorld\") finds "
            "nothing on this chain (household_cash.py step debit "
            "loop is skipped)"
        ),
    }


def step_leg(
    wrapped: Any,
    env: Any,
    demo: Any,
    start_day: int,
    end_day: int,
    output_dir: Path,
    save_checkpoint_at: Optional[int],
) -> Dict[str, Any]:
    """Step the wrapper; check conservation + sea level every day.

    A test-runner process detected at a check voids the leg as
    contaminated. Checkpoint saving happens at CHECKPOINT_DAY
    on a fresh leg only, never on a resumed leg.
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    conservation_path = output_dir / "FixtureConservation.csv"
    rows_all: List[Dict[str, Any]] = []
    pool_rows_all: List[Dict[str, Any]] = []
    conservation_ok = True
    sea_level_max = 0.0
    checkpoint_info: Optional[Dict[str, Any]] = None
    for day in range(start_day + 1, end_day + 1):
        wrapped.step()
        if wrapped.day != day:
            raise WrapVoid(
                f"wrapper day {wrapped.day} != stepped day {day}; the run voids"
            )
        rows, day_verdict = fixture_conservation.check_fixture_conservation(demo, day)
        if not day_verdict:
            conservation_ok = False
        rows_all.extend(rows)
        fixture_conservation.write_fixture_conservation_csv(conservation_path, rows)
        sea_level_max = max(sea_level_max, check_sea_level_invariant(env, day))
        snap = wrapped.history[-1]
        pool_rows_all.extend(pool_rows(snap))
        if day % 15 == 0 or day == end_day:
            print(f"  day {day}: pools {snap['pool_count']}, "
                  f"balance {snap['total_balance']:.2f}", flush=True)
        if save_checkpoint_at is not None and day == save_checkpoint_at:
            checkpoint_info = save_wrapped_checkpoint(output_dir, wrapped)
            print(f"  checkpoint day {day}: {checkpoint_info['path']} "
                  f"({checkpoint_info['size_bytes']} bytes)", flush=True)
        if day % 15 == 0 and _pytest_detected():
            raise WrapContaminated(
                f"test-runner process detected mid-run at day {day}; "
                "the leg is discarded"
            )
    return {
        "conservation_ok": conservation_ok,
        "conservation_rows": len(rows_all),
        "sea_level_max_diff": sea_level_max,
        "pool_rows": pool_rows_all,
        "checkpoint": checkpoint_info,
    }


def write_vault(
    output_dir: Path,
    wrapped: Any,
    leg: Dict[str, Any],
    resumed_from: Optional[str],
    seed: int,
) -> Dict[str, Any]:
    """Write the vault: pool rows, snapshot, ledger state, summary."""
    output_dir.mkdir(parents=True, exist_ok=True)
    write_daily_csv(leg["pool_rows"], output_dir / "daily.csv")
    snap = wrapped.history[-1]
    write_snapshot_json(snap, output_dir / "snapshot.json")
    ledger_state = wrapped.ledger.to_state()
    (output_dir / "ledger-final.json").write_text(
        json.dumps(ledger_state, indent=1, sort_keys=True, default=str),
        encoding="utf-8",
    )
    passed, checks, gaps = wrapped.validate()
    market = _market_section(wrapped)
    record = {
        "run": "household_cash_wrap",
        "runner": RUNNER_NAME,
        "wrapper": WRAPPER_TYPE,
        "seed": seed,
        "days_stepped": wrapped.day,
        "resumed_from": resumed_from,
        "commit_hash": _commit_hash(),
        "pythonhashseed": os.environ.get("PYTHONHASHSEED", "unset"),
        "hash_randomization": sys.flags.hash_randomization,
        "pool_count": snap["pool_count"],
        "total_balance": snap["total_balance"],
        "identities_ok": wrapped.ledger.identities_ok(),
        "identity_gaps": wrapped.ledger.identity_gaps(),
        "validate_passed": passed,
        "validate_checks": checks,
        "validate_gaps": gaps,
        "fixture_conservation_ok": leg["conservation_ok"],
        "fixture_conservation_rows": leg["conservation_rows"],
        "sea_level_max_diff": leg["sea_level_max_diff"],
        "sea_level_tol": SEA_LEVEL_TOL,
        "checkpoint": leg["checkpoint"],
        "market": market,
    }
    (output_dir / "summary.json").write_text(
        json.dumps(record, indent=1, sort_keys=True, default=str),
        encoding="utf-8",
    )
    lines = [
        "# Household-cash wrap run\n\n",
        f"- Runner: {RUNNER_NAME}; wrapper: {WRAPPER_TYPE} over "
        "build_earth_chain element 0 (EconomyWorld).\n",
        f"- Seed: {seed}; days stepped: {wrapped.day}; "
        f"resumed from: {resumed_from}.\n",
        f"- Commit: {record['commit_hash']}; "
        f"PYTHONHASHSEED: {record['pythonhashseed']}.\n",
        f"- Pools: {record['pool_count']} (one per town, keys are towns).\n",
        f"- Total balance: {record['total_balance']:.2f}; "
        f"identities ok: {record['identities_ok']}.\n",
        f"- Validation passed: {passed}; gaps: {len(gaps)}.\n",
        f"- Fixture conservation: "
        f"{'PASS' if leg['conservation_ok'] else 'FAIL'} "
        f"({leg['conservation_rows']} rows).\n",
        f"- Sea-level max diff: {leg['sea_level_max_diff']:.3e} "
        f"(tol {SEA_LEVEL_TOL:.0e}).\n",
    ]
    if leg["checkpoint"] is not None:
        lines.append(
            f"- Checkpoint: day {leg['checkpoint']['day']}, "
            f"{leg['checkpoint']['size_bytes']} bytes, "
            f"wrapper record in harness state.\n"
        )
    lines.append("\n## Market-debit leg\n\n")
    lines.append(f"- Market present: {market['market_present']}.\n")
    lines.append(
        f"- Market spending total: {market['market_spending_total']:.2f}.\n"
    )
    lines.append(f"- Status: {market['status']}\n")
    (output_dir / "RunSummary.md").write_text("".join(lines), encoding="utf-8")
    return record


def run_fresh(days: int, output_dir: Path, seed: int) -> Dict[str, Any]:
    """Fresh leg: build, wrap, step, write the vault."""
    if output_dir.exists() and any(output_dir.iterdir()):
        raise WrapVoid(
            f"output dir {output_dir} is non-empty; refusing to overwrite evidence"
        )
    if _pytest_detected():
        raise WrapContaminated(
            "test-runner process detected before stepping; refusing to start"
        )
    wrapped, env, _grid, _cells, demo = build_wrapped_world(seed=seed)
    save_at = CHECKPOINT_DAY if days >= CHECKPOINT_DAY else None
    try:
        leg = step_leg(wrapped, env, demo, 0, days, output_dir, save_at)
    except WrapContaminated:
        shutil.rmtree(output_dir, ignore_errors=True)
        raise
    if _pytest_detected():
        shutil.rmtree(output_dir, ignore_errors=True)
        raise WrapContaminated(
            "test-runner process detected after stepping; the leg is discarded"
        )
    return write_vault(output_dir, wrapped, leg, None, seed)


def run_resumed(resume_from: Any, days: int, output_dir: Path, seed: int) -> Dict[str, Any]:
    """Resumed leg: verify, load, guard, step on, write the vault."""
    if output_dir.exists() and any(output_dir.iterdir()):
        raise WrapVoid(
            f"output dir {output_dir} is non-empty; refusing to overwrite evidence"
        )
    if _pytest_detected():
        raise WrapContaminated(
            "test-runner process detected before stepping; refusing to start"
        )
    wrapped, _harness, _meta = load_wrapped_checkpoint(resume_from)
    start_day = int(wrapped.day)
    if start_day >= days:
        raise WrapVoid(
            f"checkpoint day {start_day} >= requested days {days}; nothing to step"
        )
    # Three hops: HouseholdCashWorld -> EconomyWorld ->
    # InfrastructureWorld -> EnvironmentWorld, the object
    # build_earth_chain attaches the ocean to
    # (world_sim/earth_chain.py:97, :101).
    env = wrapped.base.base.base
    demo = None
    current = wrapped.base
    seen = set()
    while current is not None and id(current) not in seen:
        seen.add(id(current))
        if type(current).__name__ == "DemographicsWorld":
            demo = current
            break
        current = getattr(current, "base", None)
    if demo is None:
        raise WrapVoid(
            "resumed graph carries no DemographicsWorld; "
            "fixture conservation cannot be checked"
        )
    try:
        leg = step_leg(wrapped, env, demo, start_day, days, output_dir, None)
    except WrapContaminated:
        shutil.rmtree(output_dir, ignore_errors=True)
        raise
    if _pytest_detected():
        shutil.rmtree(output_dir, ignore_errors=True)
        raise WrapContaminated(
            "test-runner process detected after stepping; the leg is discarded"
        )
    return write_vault(output_dir, wrapped, leg, str(resume_from), seed)


def _run_leg_subprocess(
    argv: List[str], log_path: Path, cwd: Path
) -> int:
    """One proving leg in a fresh process; output goes to a file, not chat."""
    env = dict(os.environ)
    env["PYTHONHASHSEED"] = "0"
    with open(log_path, "w", encoding="utf-8") as log:
        proc = subprocess.run(
            [sys.executable, str(REPO_ROOT / "runners" / RUNNER_NAME)] + argv,
            cwd=str(cwd), env=env, stdout=log, stderr=subprocess.STDOUT,
            timeout=3600,
        )
    return proc.returncode


def prove(prove_dir: Path, days: int) -> Dict[str, Any]:
    """Two legs in separate processes; compare final ledger states exactly.

    Leg A steps uninterrupted. Leg B steps to the checkpoint
    day, saves, then resumes from the checkpoint file in a
    fresh process. The gate is ledger to_state equality.
    """
    if prove_dir.exists() and any(prove_dir.iterdir()):
        raise WrapVoid(
            f"prove dir {prove_dir} is non-empty; refusing to overwrite evidence"
        )
    prove_dir.mkdir(parents=True, exist_ok=True)
    leg_a_dir = prove_dir / "leg-A-uninterrupted"
    leg_b_dir = prove_dir / "leg-B-checkpoint"
    leg_b2_dir = prove_dir / "leg-B-resumed"
    t0 = time.perf_counter()
    rc_a = _run_leg_subprocess(
        ["--days", str(days), "--output-dir", str(leg_a_dir)],
        prove_dir / "leg-A.log", REPO_ROOT,
    )
    rc_b1 = _run_leg_subprocess(
        ["--days", str(CHECKPOINT_DAY), "--output-dir", str(leg_b_dir)],
        prove_dir / "leg-B1.log", REPO_ROOT,
    )
    rc_b2 = -1
    if rc_b1 == EXIT_OK:
        rc_b2 = _run_leg_subprocess(
            ["--days", str(days), "--resume-from", str(leg_b_dir / "checkpoints"),
             "--output-dir", str(leg_b2_dir)],
            prove_dir / "leg-B2.log", REPO_ROOT,
        )
    record: Dict[str, Any] = {
        "prove": "household_cash_wrap checkpoint/resume equality",
        "seed": SEED,
        "days": days,
        "checkpoint_day": CHECKPOINT_DAY,
        "leg_A_returncode": rc_a,
        "leg_B1_returncode": rc_b1,
        "leg_B2_returncode": rc_b2,
        "elapsed_seconds": time.perf_counter() - t0,
    }
    equal: Optional[bool] = None
    detail = ""
    if rc_a == EXIT_OK and rc_b2 == EXIT_OK:
        state_a = json.loads((leg_a_dir / "ledger-final.json").read_text(encoding="utf-8"))
        state_b = json.loads((leg_b2_dir / "ledger-final.json").read_text(encoding="utf-8"))
        equal = state_a == state_b
        summary_a = json.loads((leg_a_dir / "summary.json").read_text(encoding="utf-8"))
        summary_b = json.loads((leg_b2_dir / "summary.json").read_text(encoding="utf-8"))
        record["leg_A_summary"] = summary_a
        record["leg_B_summary"] = summary_b
        record["conservation_both_ok"] = bool(
            summary_a["fixture_conservation_ok"] and summary_b["fixture_conservation_ok"]
        )
        record["sea_level_max_both"] = max(
            summary_a["sea_level_max_diff"], summary_b["sea_level_max_diff"]
        )
        record["identities_both_ok"] = bool(
            summary_a["identities_ok"] and summary_b["identities_ok"]
        )
        detail = (
            "ledger to_state equal" if equal else "ledger to_state DIFFERS"
        )
    else:
        detail = (
            f"a leg failed (A={rc_a}, B1={rc_b1}, B2={rc_b2}); "
            "no equality claim is made"
        )
    record["ledger_to_state_equal"] = equal
    record["verdict"] = (
        "PASS"
        if equal is True
        and record.get("conservation_both_ok")
        and record.get("sea_level_max_both", 1.0) <= SEA_LEVEL_TOL
        and record.get("identities_both_ok")
        else "FAIL"
    )
    record["detail"] = detail
    (prove_dir / "prove-report.json").write_text(
        json.dumps(record, indent=1, sort_keys=True, default=str),
        encoding="utf-8",
    )
    print(f"prove verdict: {record['verdict']}; {detail}", flush=True)
    return record


def main(argv: Optional[List[str]] = None) -> int:
    """CLI: fresh run, resumed run, or the two-process proof."""
    parser = argparse.ArgumentParser(description="Household-cash wrap runner.")
    parser.add_argument("--days", type=int, default=DAYS,
                        help="Days to step (75 for the proving run).")
    parser.add_argument("--output-dir", type=Path,
                        default=RUNS_ROOT / DEFAULT_VAULT,
                        help="Vault directory (refused when non-empty).")
    parser.add_argument("--seed", type=int, default=SEED,
                        help="Chain seed (frozen default 20261024).")
    parser.add_argument("--resume-from", type=Path, default=None,
                        help="Checkpoint dir or file to resume from.")
    parser.add_argument("--prove", action="store_true",
                        help="Run the two-process checkpoint/resume proof.")
    parser.add_argument("--prove-dir", type=Path,
                        default=RUNS_ROOT / DEFAULT_PROVE_DIR,
                        help="Prove evidence directory (refused when non-empty).")
    args = parser.parse_args(argv)
    try:
        require_deterministic_hashing()
    except WrapVoid as exc:
        print(f"VOID: {exc}", file=sys.stderr)
        return EXIT_VOID
    if args.seed != SEED:
        print(
            f"VOID: seed {args.seed} != frozen {SEED}; the run voids",
            file=sys.stderr,
        )
        return EXIT_VOID
    if args.days < 1:
        print(f"VOID: days {args.days} < 1; nothing to step", file=sys.stderr)
        return EXIT_VOID
    try:
        if args.prove:
            if args.days != DAYS:
                print(
                    f"VOID: --prove needs --days {DAYS} (checkpoint day "
                    f"{CHECKPOINT_DAY} must fall inside the run); the run voids",
                    file=sys.stderr,
                )
                return EXIT_VOID
            record = prove(args.prove_dir, args.days)
            return EXIT_OK if record["verdict"] == "PASS" else EXIT_ERROR
        if args.resume_from is not None:
            run_resumed(args.resume_from, args.days, args.output_dir, args.seed)
        else:
            run_fresh(args.days, args.output_dir, args.seed)
    except WrapVoid as exc:
        print(f"VOID: {exc}", file=sys.stderr)
        return EXIT_VOID
    except WrapContaminated as exc:
        print(f"CONTAMINATED: {exc}", file=sys.stderr)
        return EXIT_CONTAMINATED
    except Exception as exc:  # noqa: BLE001 - partial vault already kept; report, exit 1
        print(f"ERROR: {exc}", file=sys.stderr)
        return EXIT_ERROR
    print(
        f"household-cash wrap complete: days {args.days}, "
        f"vault: {args.output_dir}",
        flush=True,
    )
    return EXIT_OK


if __name__ == "__main__":
    raise SystemExit(main())
