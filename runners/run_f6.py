"""F6 evidence run (roadmap Step 0, F6 stub, glue only).

Runs the canonical F3 chain (HouseholdCashWorld over F5World
over FertilityWorld over the live SpineWorld) for 360 days at
seed 20261024, so the 12 baseline fields compare directly to
the F3-merge figures, PLUS a standalone JusticeWorld stepped
once per day in the same loop, which is the verdict source.

Why two worlds in one runner: the chain's own JusticeWorld
(inside CompaniesWorld) never forms a court in 360 days — its
charter routed permits stay pending past their decision_day
(pre-build probe at base 7c78073c: 0 courts, 1493 disputes
filed, 0 decided) — so a chain-only verdict record would stay
empty and prove nothing. The standalone JusticeWorld is the
same seed, the same labelled day-22 event, stepped in the same
daily loop; the two worlds share no state. The verdict record
is fed at decision time inside JusticeWorld, so it is live in
both contexts. The 12 fields come from the F3 chain alone,
untouched by the courts world.

Vault: evidence/vaults/F6_360d_runA (default)
Days: 360 (default), seed 20261024.
Chain: HouseholdCashWorld over F5World over FertilityWorld over
       SpineWorld over TransportLegWorld over MarketWorld,
       plus JusticeWorld (standalone) stepped alongside.
ONE labelled run-scenario event only: day-22 the iron town coal
seam thinning 300 -> 100, as in the food-chain baseline and
run_f3.py / run_courts.py, applied to each world's own
backbone, so this run is comparable to the module baseline.

No god-mode interventions. No LLM calls. No voting. No
rollback. No new dispute kinds. No verdict re-decision. No
governance systems. No threshold changes (tribunal rule O7).

Closing measurements: (a) the 12 fields reproduce the
F3-merge baseline 12/12 exact at 1e-9, runs A/B bit-identical;
(b1) record completeness: record total equals courts
decided_total every day, every decided dispute exactly once
with correct town/kind/outcome/decided_day, zero loss past the
archive window (record count at day 360 equals decided_total);
(b2) reader identity: daily totals from the record reconcile
to live-decided plus archived counts and to the courts archive
counts by outcome/town exactly (integer-exact), stepped daily,
changing on verdict days.
"""

from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path

_sys.path.insert(0, str(_Path(__file__).resolve().parent.parent))
from world_sim.paths import REPO_ROOT, VAULTS_ROOT

from world_sim.neutral_gen import (
    TOWN_GRAIN,
    TOWN_IRON,
    TOWN_TIMBER,
)

import argparse
import csv
import hashlib
import json
import time
from pathlib import Path

from world_sim.courts import ARCHIVE_WINDOW_DAYS, JusticeWorld
from world_sim.f5_world import F5World
from world_sim.household_cash import HouseholdCashWorld
from world_sim.unified_world import UnifiedEvent
from world_sim.verdict_record import VerdictReader

SEED = 20261024
D20_DAYS = 360
D20_GATE_RATIO = 3.0
EARLY_WINDOW_DAYS = 15
LATE_WINDOW_START_DAY = 301

TOWNS = (TOWN_IRON, TOWN_GRAIN, TOWN_TIMBER)


def _d20_ratio(daily):
    """Early/late window means, D20 ratio, gate verdict."""
    early = [r["step_seconds"] for r in daily if r["day"] <= EARLY_WINDOW_DAYS]
    late = [r["step_seconds"] for r in daily if r["day"] >= LATE_WINDOW_START_DAY]
    if len(early) != EARLY_WINDOW_DAYS or len(late) != D20_DAYS - LATE_WINDOW_START_DAY + 1:
        return None, None, None, "NOT_MEASURED"
    early_mean = sum(early) / len(early)
    late_mean = sum(late) / len(late)
    ratio = late_mean / early_mean if early_mean > 0 else None
    if ratio is None:
        return early_mean, late_mean, None, "NOT_MEASURED"
    gate = "PASS" if ratio <= D20_GATE_RATIO else "FAIL"
    return early_mean, late_mean, ratio, gate


def _live_decided_hash(courts):
    """sha256 of the live decided disputes, canonical order.

    Same canonical form as the pre-build probe, so the
    post-change run compares directly against it: the record
    hooks must not move a decision, a day, or an outcome.
    """
    canon = json.dumps(
        [
            (d.entity_id, d.town, d.kind, d.outcome, d.decided_day)
            for d in sorted(
                courts.decided_cases(), key=lambda d: d.entity_id
            )
        ],
        sort_keys=True,
    )
    return hashlib.sha256(canon.encode("utf-8")).hexdigest()


class F6Probe:
    """Per-day F6 measurement reader for one wrapped run.

    Reads live values only: the verdict record, the courts
    decided/archived counts, the reader rows. Never writes to
    either world. The reader is stepped once per day, after
    both worlds step.
    """

    def __init__(self, courts):
        self.courts = courts
        self.reader = VerdictReader(
            record=courts.verdict_record,
            courts=courts,
            archive_window_days=ARCHIVE_WINDOW_DAYS,
        )
        self.rows = []

    def step(self, day):
        row = self.reader.step(day)
        rec = self.reader.reconcile(day)
        self.rows.append(
            {
                "day": int(day),
                "record_total": len(self.courts.verdict_record),
                "decided_total": int(self.courts.decided_total),
                "archived_total": int(self.courts._archived_disputes),
                "decided_today": int(row.decided_today),
                "by_outcome": dict(row.by_outcome),
                "by_town": dict(row.by_town),
                "reconciliation": rec,
            }
        )
        return self.rows[-1]


def summarize_f6(probe_rows, courts, probe):
    """Aggregate the per-day F6 records into closing measurements."""
    reader = probe.reader
    record = courts.verdict_record
    all_identity = all(
        bool(r["reconciliation"]["identity"]) for r in probe_rows
    )
    all_record_eq = all(
        r["record_total"] == r["decided_total"] for r in probe_rows
    )
    all_archive = all(
        bool(r["reconciliation"].get("archive_identity", False))
        for r in probe_rows
    )
    reader_ok, reader_checks, reader_gaps = reader.validate()
    courts_ok, courts_checks, courts_gaps = courts.validate()
    f6 = {
        "days": len(probe_rows),
        "record_present": record is not None,
        "reader_present": reader is not None,
        "verdicts_total": len(record),
        "decided_total": int(courts.decided_total),
        "archived_total": int(courts._archived_disputes),
        "record_eq_decided_final": bool(
            len(record) == int(courts.decided_total)
        ),
        "record_eq_decided_all_days": bool(all_record_eq),
        "reader_identity_all_days": bool(all_identity),
        "archive_identity_all_days": bool(all_archive),
        "verdict_days_nonzero": sum(
            1 for r in probe_rows if r["decided_today"] > 0
        ),
        "verdict_days_changed": sum(
            1
            for i, r in enumerate(probe_rows)
            if r["decided_today"] > 0
            or (i > 0 and r["record_total"] != probe_rows[i - 1]["record_total"])
        ),
        "zero_verdict_days": sum(
            1 for r in probe_rows if r["decided_today"] == 0
        ),
        "max_decided_one_day": max(
            (r["decided_today"] for r in probe_rows), default=0
        ),
        "by_outcome": record.count_by_outcome(),
        "by_town": record.count_by_town(),
        "by_kind": record.count_by_kind(),
        "archived_by_outcome": {
            str(k): int(v)
            for k, v in dict(courts._archived_by_outcome).items()
        },
        "archived_by_town": {
            str(k): int(v)
            for k, v in dict(courts._archived_by_town).items()
        },
        "archived_by_kind": {
            str(k): int(v)
            for k, v in dict(courts._archived_by_kind).items()
        },
        "record_fingerprint": record.fingerprint(),
        "live_decided_hash": _live_decided_hash(courts),
        "reader_validate": bool(reader_ok),
        "reader_gaps": reader_gaps,
        "reader_checks": reader_checks,
        "courts_validate": bool(courts_ok),
        "courts_gaps": courts_gaps,
        "courts_total": int(courts.disputes_total),
        "courts_live": len(courts.disputes),
    }
    return f6


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=360)
    ap.add_argument("--vault", default=None)
    args = ap.parse_args()
    days = args.days
    vault = Path(args.vault) if args.vault else VAULTS_ROOT / "F6_360d_runA"
    vault.mkdir(parents=True, exist_ok=True)
    (vault / "Reports").mkdir(parents=True, exist_ok=True)
    (vault / "checkpoints").mkdir(parents=True, exist_ok=True)

    f5 = F5World(seed=SEED)
    world = HouseholdCashWorld(base=f5)
    chain = getattr(world, "base", world)
    fert = f5.fertility
    courts = JusticeWorld(seed=SEED)
    probe = F6Probe(courts)

    daily = []
    ckpt_info = None
    ckpt_note = None
    for day in range(1, days + 1):
        if day == 22:
            try:
                world.base.fertility.cw.towns[TOWN_IRON].resources["coal"] = 100
            except Exception as exc:  # noqa: BLE001 - labelled event guard
                f5.events.append(
                    f"Day {day}: labelled coal event skipped: {exc}")
            f5.events.append(
                "Day 22: SCRIPTED RUN SCENARIO (labelled, not an LLM "
                "decision): the iron town coal potential 300 -> 100/day.")
            try:
                courts.uw.cw.towns[TOWN_IRON].resources["coal"] = 100
            except Exception as exc:  # noqa: BLE001 - labelled event guard
                courts.events.append(
                    f"Day {day}: labelled coal event skipped: {exc}")
            courts.uw.events.append(UnifiedEvent(
                day, "resource_event", "the iron town coal seam thinning",
                "SCRIPTED RUN SCENARIO (labelled, not an LLM decision): "
                "the iron town coal potential 300 -> 100/day. No closure "
                "is scripted; closures follow from the starvation rule.",
                TOWN_IRON))
        t0 = time.perf_counter()
        world.step()
        courts.step()
        step_seconds = time.perf_counter() - t0
        daily.append({"day": day, "step_seconds": step_seconds})
        probe.step(day)
        if day == 30:
            try:
                from world_sim.checkpoint import save_checkpoint

                ckpt_info = save_checkpoint(
                    vault / "checkpoints", world, {"run": "f6"})
            except Exception as exc:  # noqa: BLE001 - checkpoint is not gated
                ckpt_note = f"day-30 checkpoint skipped: {exc}"
                f5.events.append(ckpt_note)

    passed, checks, gaps = world.validate()
    totals = world.totals() if hasattr(world, "totals") else {}
    f5totals = f5.totals()
    mkt = f5.market
    base_totals = mkt.totals() if mkt is not None else {}
    fert_totals = {}
    if fert is not None and hasattr(fert, "totals"):
        fert_totals = {k: v for k, v in fert.totals().items()
                       if k.startswith("fertility_")}
    fert_totals["history_days"] = len(getattr(fert, "history", []))
    early_mean, late_mean, ratio, d20_gate = _d20_ratio(daily)
    spine = f5.spine
    spine_rows = spine.records
    identity_verdict = all(
        r.leg_steps == r.day
        and r.border_cash_max <= 1e-6
        and r.food_identity_max <= 0.01
        for r in spine_rows
    )
    f5_rows = f5.records
    f5_stepped = all(
        r.housing_day == r.day and r.market_day == r.day
        and r.food_day == r.day for r in f5_rows)
    f6 = summarize_f6(probe.rows, courts, probe)
    # Chain courts record: the F3 chain steps a JusticeWorld that
    # never forms a court; its record stays empty by that world's
    # own behaviour, reported here so the gate sees both contexts.
    chain_courts = fert._find_obj("JusticeWorld")
    chain_record_total = (
        len(chain_courts.verdict_record) if chain_courts is not None else None
    )
    chain_decided_total = (
        int(chain_courts.decided_total) if chain_courts is not None else None
    )
    figures = {
        "days": days,
        "ops": len(f5.fertility.cw.operations),
        "capital": round(f5.fertility.cw.capital, 2),
        "demographics": base_totals.get("demographics_total"),
        "settlements_operating": base_totals.get("settlements_operating"),
        "settlements_population": base_totals.get("settlements_population"),
        "bail_set": base_totals.get("bail_set"),
        "bail_posted": base_totals.get("bail_posted"),
        "register_prison": base_totals.get("register_prison"),
        "security_prison": base_totals.get("security_prison"),
        "contracts": base_totals.get("market_contracts_total"),
        "food": {k: v for k, v in f5totals.items() if k.startswith("fc_")},
        "validation_passed": passed,
        "validation_gaps": gaps,
        "checkpoint_day30": ckpt_info,
        "checkpoint_note": ckpt_note,
        "resumed_from_day": None,
        "closures": f5.spine.closures,
        "fertility": fert_totals,
        "spine": {
            "leg_steps": int(getattr(spine.base, "leg_steps", 0)),
            "days": int(spine.day),
            "records": len(spine_rows),
            "identity_verdict": identity_verdict,
            "border_cash_max": max((r.border_cash_max for r in spine_rows), default=0.0),
            "food_identity_max": max((r.food_identity_max for r in spine_rows), default=0.0),
            "shared_flow_cum": float(spine.base.totals()["shipped_qty"]),
            "shared_flow_nonzero": bool(
                float(spine.base.totals()["shipped_qty"]) > 0.0
            ),
            "border_shipments": int(f5totals.get("cb_shipments", 0)),
            "border_delivered_qty": float(f5totals.get("cb_delivered_qty", 0.0)),
            "d20_early_mean": early_mean,
            "d20_late_mean": late_mean,
            "d20_ratio": ratio,
            "d20_gate": d20_gate,
        },
        "f5": {
            "days": int(f5.day),
            "records": len(f5_rows),
            "all_three_stepped": bool(f5_stepped),
            "market_filled_total": float(
                f5totals.get("f5_market_filled_total", 0.0)),
            "market_filled_nonzero": bool(
                float(f5totals.get("f5_market_filled_total", 0.0)) > 0.0),
            "shared_records": int(f5totals.get("shared_records", 0)),
            "shared_market_filled_food": float(
                f5totals.get("shared_market_filled_food", 0.0)),
            "shared_unbacked_buys_food": float(
                f5totals.get("shared_unbacked_buys_food", 0.0)),
            "shared_sold_total": float(
                f5totals.get("shared_sold_total", 0.0)),
            "shared_balance_food": float(
                f5totals.get("shared_balance_food", 0.0)),
            "shared_settling_max_food": float(
                f5totals.get("shared_settling_max_food", 0.0)),
            "shared_settling_alarms_food": float(
                f5totals.get("shared_settling_alarms_food", 0.0)),
            "shared_settling_max": float(
                f5totals.get("shared_settling_max", 0.0)),
            "shared_settling_alarms": float(
                f5totals.get("shared_settling_alarms", 0.0)),
            "identity_gap_max_food": float(
                f5totals.get("f5_identity_gap_max_food", 0.0)),
            "sale_gap_max": float(f5totals.get("f5_sale_gap_max", 0.0)),
            "housing_check_errors": int(
                f5totals.get("f5_housing_check_errors", 0)),
            "g1_read_days": int(f5totals.get("g1_read_days", 0)),
            "g1_defaults_emitted": int(
                f5totals.get("g1_defaults_emitted", 0)),
            "g1_signals_delivered": int(
                f5totals.get("g1_signals_delivered", 0)),
            "g1_gaps": int(f5totals.get("g1_gaps", 0)),
            "g1_delivered_price_food_mean": f5totals.get(
                "g1_delivered_price_food_mean"),
            "holder_records": int(f5totals.get("holder_records", 0)),
            "holder_days_min": int(f5totals.get("holder_days_min", 0)),
            "holder_gap_max_food": float(
                f5totals.get("holder_gap_max_food", 0.0)),
            "holder_gap_max_grain": float(
                f5totals.get("holder_gap_max_grain", 0.0)),
            "holder_sales_total": float(
                f5totals.get("holder_sales_total", 0.0)),
            "holder_sales_food": float(
                f5totals.get("holder_sales_food", 0.0)),
            "holder_sales_to_households": float(
                f5totals.get("holder_sales_to_households", 0.0)),
            "holder_buys_from_shelf": float(
                f5totals.get("holder_buys_from_shelf", 0.0)),
            "holder_sales_holder_identified": int(
                f5totals.get("holder_sales_holder_identified", 0)),
            "holder_sellable_food": float(
                f5totals.get("holder_sellable_food", 0.0)),
            "shared_holder_gap_max_food": float(
                f5totals.get("shared_holder_gap_max_food", 0.0)),
            "shared_holder_gap_max_grain": float(
                f5totals.get("shared_holder_gap_max_grain", 0.0)),
        },
        "f6": f6,
        "chain_courts_record_total": chain_record_total,
        "chain_courts_decided_total": chain_decided_total,
        "household_cash_totals": totals,
    }
    with open(vault / "figures.json", "w") as fh:
        json.dump(figures, fh, indent=1, default=str)
    with open(vault / "f6_daily.json", "w") as fh:
        json.dump(probe.rows, fh, indent=1, default=str)
    with open(vault / "f6_verdicts.json", "w") as fh:
        json.dump(courts.verdict_record.to_state(), fh, indent=1)
    with open(vault / "StepTimings.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["day", "step_seconds"])
        for r in daily:
            w.writerow([r["day"], r["step_seconds"]])
    with open(vault / "F5Record.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["day", "housing_day", "market_day", "food_day",
                    "identity_gap_max_food", "sale_gap_max",
                    "market_filled_day", "g1_read"])
        for r in f5_rows:
            w.writerow([r.day, r.housing_day, r.market_day, r.food_day,
                        r.identity_gap_max_food, r.sale_gap_max,
                        r.market_filled_day, r.g1_read])
    with open(vault / "F6Record.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["day", "verdicts_total", "decided_today",
                    "decided_total", "archived_total",
                    "record_eq_decided", "archive_identity"])
        for r in probe.rows:
            w.writerow([
                r["day"], r["record_total"], r["decided_today"],
                r["decided_total"], r["archived_total"],
                bool(r["record_total"] == r["decided_total"]),
                bool(r["reconciliation"].get("archive_identity", False))])
    with open(vault / "Reports" / "Run_Summary.md", "w") as fh:
        fh.write(
            "# F6 run summary\n\n"
            f"- Days: {days}\n"
            f"- Operations: {figures['ops']}\n"
            f"- Capital: ${figures['capital']:,.2f}\n"
            f"- Food produced: {figures['food'].get('fc_food_produced')}\n"
            f"- Validation: passed={passed}, gaps={gaps}\n"
            f"- F5 all three stepped: {f5_stepped}\n"
            f"- F6 verdicts total: {f6['verdicts_total']} "
            f"(decided_total {f6['decided_total']}, "
            f"archived {f6['archived_total']})\n"
            f"- F6 record == decided every day: {f6['record_eq_decided_all_days']}\n"
            f"- F6 reader identity every day: {f6['reader_identity_all_days']}\n"
            f"- F6 archive identity every day: {f6['archive_identity_all_days']}\n"
            f"- F6 verdict days nonzero: {f6['verdict_days_nonzero']}/360\n"
            f"- F6 reader validate: {f6['reader_validate']}, gaps={f6['reader_gaps']}\n"
            f"- F6 courts validate (standalone, pre-existing gaps reported separately): "
            f"{f6['courts_validate']}, gaps={f6['courts_gaps']}\n"
            f"- F6 record fingerprint: {f6['record_fingerprint']}\n"
            f"- F6 live decided hash: {f6['live_decided_hash']}\n"
            f"- Chain courts record total: {chain_record_total} "
            f"(decided {chain_decided_total})\n"
            f"- F5-world own D20 ratio: {ratio} (gate {d20_gate})\n"
        )

    print(f"days={days} ops={figures['ops']} "
          f"capital={figures['capital']} "
          f"food_produced={figures['food'].get('fc_food_produced')} "
          f"validation_passed={passed}")
    print(f"f6: verdicts={f6['verdicts_total']} "
          f"decided={f6['decided_total']} archived={f6['archived_total']} "
          f"record_eq_all={f6['record_eq_decided_all_days']} "
          f"identity_all={f6['reader_identity_all_days']} "
          f"archive_all={f6['archive_identity_all_days']} "
          f"verdict_days={f6['verdict_days_nonzero']}")
    print(f"d20: ratio={ratio} gate={d20_gate}")
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
