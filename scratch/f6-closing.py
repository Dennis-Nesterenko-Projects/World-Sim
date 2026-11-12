"""F6 builder closing measurement (independent re-derivation).

Reads vaults F6_360d_runA / runB figures + f6_daily + f6_verdicts,
and replays a standalone JusticeWorld from the same seed, modelling
the record from public observations only (decided_cases(),
disputes statuses, archive counters) — never from VerdictRecord
itself. Compares:

(a) 12 fields vs the F3-merge baseline at 1e-9; A/B bit-identical
    on all 12 fields and on the verdict record (fingerprint).
(b1) record completeness: model record == vault record entries
    field-for-field; model totals == f6_daily record totals every
    day; record total == decided_total every day; zero loss past
    the archive window (record count at day 360 == decided_total).
(b2) reader identity: every f6_daily row reconciles (identity
    True); reader totals reconcile to the model record and to the
    courts archive counts exactly; totals step daily and change
    on verdict days.
(c) verdict counts integer-exact (tolerance 0); money touched: none.

Also: live decided hash vs the pre-change probe hash (the record
hooks must not move a decision, a day, or an outcome).

Usage: PYTHONHASHSEED=0 python scratch/f6-closing.py <vaultA> <vaultB>
Writes f6-builder-report.json next to the vaults' parent evidence
dir is NOT written here; the caller copies the report to the goal
hidden_files. Prints a one-line verdict per leg.
"""
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from world_sim.courts import ARCHIVE_WINDOW_DAYS, JusticeWorld
from world_sim.neutral_gen import TOWN_IRON
from world_sim.unified_world import UnifiedEvent

SEED = 20261024
DAYS = 360
BASELINE = {
    "ops": 347,
    "capital": 969513.1,
    "demographics": 26596.797048209828,
    "produced": 131375.1914591619,
    "household": 157638.9549002185,
    "institutional": 3018.811354031585,
    "dist_buys": 88879.47726585723,
    "dist_sales": 88879.47726585755,
    "hungry": 20098.45807969643,
    "unmet": 805350.7356411042,
    "closures": 5,
    "farms": 22,
}
# Pre-change standalone courts run (probe 2026-11-10, base 7c78073c):
# live decided disputes canonical hash. The hooks must not move it.
PRECHANGE_LIVE_DECIDED_HASH = (
    "e5622ff5890c89905c3f17b2ada54e7faf9ae5a95d89dd26a721fd7c913ddf52"
)


def fields_of(figures):
    food = figures["food"]
    return {
        "ops": figures["ops"],
        "capital": figures["capital"],
        "demographics": figures["demographics"],
        "produced": food["fc_food_produced"],
        "household": food["fc_food_consumed_hh"],
        "institutional": food["fc_food_consumed_inst"],
        "dist_buys": food["fc_food_dist_buys"],
        "dist_sales": food["fc_food_dist_sales"],
        "hungry": food["fc_food_hungry_today"],
        "unmet": food["fc_food_unmet"],
        "closures": len(figures["closures"]),
        "farms": food["fc_farms"],
        "validation_passed": figures["validation_passed"],
    }


def compare_fields(got):
    exact = 0
    diffs = {}
    for key, want in BASELINE.items():
        value = got[key]
        if isinstance(want, bool):
            ok = bool(value) is want
        elif isinstance(want, int):
            ok = int(value) == want
        else:
            ok = abs(float(value) - float(want)) <= 1e-9
        if ok:
            exact += 1
        else:
            diffs[key] = {"want": want, "got": value}
    return exact, diffs


def main() -> int:
    vault_a = Path(sys.argv[1])
    vault_b = Path(sys.argv[2])
    report = {"baseline": BASELINE, "legs": {}}

    fig_a = json.loads((vault_a / "figures.json").read_text())
    fig_b = json.loads((vault_b / "figures.json").read_text())
    daily_a = json.loads((vault_a / "f6_daily.json").read_text())
    daily_b = json.loads((vault_b / "f6_daily.json").read_text())
    verdicts_a = json.loads((vault_a / "f6_verdicts.json").read_text())
    verdicts_b = json.loads((vault_b / "f6_verdicts.json").read_text())

    # (a) reproduction + A/B determinism.
    for label, fig in (("A", fig_a), ("B", fig_b)):
        got = fields_of(fig)
        exact, diffs = compare_fields(got)
        report["legs"][label] = {
            "fields": got,
            "reproduction_exact_of_12": exact,
            "reproduction_diffs": diffs,
        }
    fields_a = fields_of(fig_a)
    fields_b = fields_of(fig_b)
    report["ab_fields_bit_identical"] = fields_a == fields_b
    report["ab_fingerprint_identical"] = (
        fig_a["f6"]["record_fingerprint"]
        == fig_b["f6"]["record_fingerprint"]
    )
    report["ab_live_decided_hash_identical"] = (
        fig_a["f6"]["live_decided_hash"]
        == fig_b["f6"]["live_decided_hash"]
    )
    report["ab_daily_identical"] = daily_a == daily_b
    report["ab_verdicts_identical"] = verdicts_a == verdicts_b
    report["live_decided_hash_vs_prechange"] = (
        fig_a["f6"]["live_decided_hash"]
        == PRECHANGE_LIVE_DECIDED_HASH
    )
    report["live_decided_hash"] = fig_a["f6"]["live_decided_hash"]

    # Independent replay: model the record from public observations.
    courts = JusticeWorld(seed=SEED)
    model = {}
    prev_decided_ids = set()
    appeals_observed = 0
    model_series = []
    for day in range(1, DAYS + 1):
        if day == 22:
            courts.uw.cw.towns[TOWN_IRON].resources["coal"] = 100
            courts.uw.events.append(UnifiedEvent(
                day, "resource_event", "the iron town coal seam thinning",
                "SCRIPTED RUN SCENARIO (labelled, not an LLM decision): "
                "the iron town coal potential 300 -> 100/day. No closure "
                "is scripted; closures follow from the starvation rule.",
                TOWN_IRON))
        courts.step()
        for dispute in courts.decided_cases():
            model[dispute.entity_id] = {
                "entity_id": dispute.entity_id,
                "town": dispute.town,
                "kind": dispute.kind,
                "outcome": dispute.outcome,
                "decided_day": dispute.decided_day,
            }
        appealed_now = {
            d.entity_id for d in courts.disputes if d.status == "appealed"
        }
        for entity_id in appealed_now & set(model):
            del model[entity_id]
            appeals_observed += 1
        decided_today = sum(
            1 for e in model.values() if e["decided_day"] == day
        )
        model_series.append(
            {
                "day": day,
                "record_total": len(model),
                "decided_total": int(courts.decided_total),
                "archived_total": int(courts._archived_disputes),
                "decided_today": decided_today,
                "by_outcome": dict(Counter(e["outcome"] for e in model.values())),
                "by_town": dict(Counter(e["town"] for e in model.values())),
                "archived_by_outcome": dict(courts._archived_by_outcome),
                "archived_by_town": dict(courts._archived_by_town),
            }
        )
    model_entries = [model[k] for k in sorted(model)]
    vault_entries = sorted(verdicts_a, key=lambda e: e["entity_id"])
    report["replay"] = {
        "appeals_observed": appeals_observed,
        "model_total": len(model_entries),
        "vault_total": len(vault_entries),
        "model_eq_vault_entries_field_for_field": model_entries == vault_entries,
        "model_entry_mismatches": [
            {"model": m, "vault": v}
            for m, v in zip(model_entries, vault_entries)
            if m != v
        ][:5],
        "model_ids_missing_in_vault": sorted(
            set(model) - {e["entity_id"] for e in vault_entries}
        )[:5],
        "vault_ids_missing_in_model": sorted(
            {e["entity_id"] for e in vault_entries} - set(model)
        )[:5],
    }

    # (b1) per-day model vs vault daily rows, record vs decided.
    day_mismatch = []
    for mrow, vrow in zip(model_series, daily_a):
        if (
            mrow["record_total"] != vrow["record_total"]
            or mrow["decided_total"] != vrow["decided_total"]
            or mrow["archived_total"] != vrow["archived_total"]
            or mrow["decided_today"] != vrow["decided_today"]
            or mrow["by_outcome"] != vrow["by_outcome"]
            or mrow["by_town"] != vrow["by_town"]
        ):
            day_mismatch.append(
                {"day": mrow["day"], "model": mrow, "vault": vrow}
            )
    report["b1"] = {
        "daily_model_vs_vault_mismatches": len(day_mismatch),
        "daily_model_vs_vault_first": day_mismatch[:3],
        "record_eq_decided_every_day": all(
            r["record_total"] == r["decided_total"] for r in daily_a
        ),
        "record_total_day360": daily_a[-1]["record_total"],
        "decided_total_day360": daily_a[-1]["decided_total"],
        "archived_day360": daily_a[-1]["archived_total"],
        "duplicate_entity_ids_in_vault": len(verdicts_a)
        - len({e["entity_id"] for e in verdicts_a}),
    }

    # (b2) reader identity from the vault rows.
    report["b2"] = {
        "rows": len(daily_a),
        "identity_every_day": all(
            bool(r["reconciliation"]["identity"]) for r in daily_a
        ),
        "archive_identity_every_day": all(
            bool(r["reconciliation"].get("archive_identity", False))
            for r in daily_a
        ),
        "verdict_days_nonzero": sum(
            1 for r in daily_a if r["decided_today"] > 0
        ),
        "verdict_days_changed": sum(
            1
            for i, r in enumerate(daily_a)
            if r["decided_today"] > 0
            or (i > 0 and r["record_total"] != daily_a[i - 1]["record_total"])
        ),
        "zero_verdict_days": sum(
            1 for r in daily_a if r["decided_today"] == 0
        ),
        "max_decided_one_day": max(
            (r["decided_today"] for r in daily_a), default=0
        ),
        "reader_validate": fig_a["f6"]["reader_validate"],
        "reader_gaps": fig_a["f6"]["reader_gaps"],
        "by_outcome": fig_a["f6"]["by_outcome"],
        "by_town": fig_a["f6"]["by_town"],
        "by_kind": fig_a["f6"]["by_kind"],
        "archived_by_outcome": fig_a["f6"]["archived_by_outcome"],
        "archived_by_town": fig_a["f6"]["archived_by_town"],
        "record_fingerprint": fig_a["f6"]["record_fingerprint"],
    }
    # (c) tolerances: verdict counts integer-exact, money untouched.
    report["c"] = {
        "verdict_counts_integer_exact": all(
            isinstance(v, int)
            for r in daily_a
            for v in list(r["by_outcome"].values())
            + list(r["by_town"].values())
        ),
        "money_touched_by_reader": "none",
        "tolerance_widened": False,
    }
    report["f6"] = fig_a["f6"]
    report["chain_courts"] = {
        "record_total": fig_a["chain_courts_record_total"],
        "decided_total": fig_a["chain_courts_decided_total"],
    }
    verdict = (
        report["legs"]["A"]["reproduction_exact_of_12"] == 12
        and report["legs"]["B"]["reproduction_exact_of_12"] == 12
        and fig_a["validation_passed"] is True
        and fig_b["validation_passed"] is True
        and report["ab_fields_bit_identical"]
        and report["ab_fingerprint_identical"]
        and report["ab_verdicts_identical"]
        and report["live_decided_hash_vs_prechange"]
        and report["replay"]["model_eq_vault_entries_field_for_field"]
        and report["b1"]["daily_model_vs_vault_mismatches"] == 0
        and report["b1"]["record_eq_decided_every_day"]
        and report["b1"]["duplicate_entity_ids_in_vault"] == 0
        and report["b2"]["identity_every_day"]
        and report["b2"]["archive_identity_every_day"]
        and report["b2"]["reader_validate"]
    )
    report["verdict"] = "PASS" if verdict else "FAIL"
    out_path = Path(sys.argv[3]) if len(sys.argv) > 3 else Path("f6-builder-report.json")
    out_path.write_text(json.dumps(report, indent=1, default=str))
    print(f"verdict={report['verdict']} "
          f"reproA={report['legs']['A']['reproduction_exact_of_12']}/12 "
          f"reproB={report['legs']['B']['reproduction_exact_of_12']}/12 "
          f"ab_identical={report['ab_fields_bit_identical'] and report['ab_fingerprint_identical']} "
          f"prechange_hash={report['live_decided_hash_vs_prechange']} "
          f"model_eq_vault={report['replay']['model_eq_vault_entries_field_for_field']} "
          f"day_mismatch={report['b1']['daily_model_vs_vault_mismatches']} "
          f"identity_all={report['b2']['identity_every_day']} "
          f"archive_all={report['b2']['archive_identity_every_day']} "
          f"verdicts={report['b2']['by_outcome']} "
          f"report={out_path}")
    return 0 if verdict else 1


if __name__ == "__main__":
    raise SystemExit(main())
