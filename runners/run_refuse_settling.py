#!/usr/bin/env python3
"""Refuse settling runner (pool-programme item #4, measurement only).

Runs CompaniesWorld for N days on one seed, measures bar R1-R7,
and runs the R8 tamper probes (5 targets, each on a fresh world).
Writes a deterministic JSON verdict file; the gate legs re-run this
script verbatim and compare md5s. No wall-clock fields are written,
so the same seed reproduces the same file byte-for-byte.

Usage:
    python runners/run_refuse_settling.py --days 360 --seed 20261024 \
        --out evidence/vaults/REFUSE_SETTLING_360d_runA
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

STREAMS = ("construction", "demolition", "industrial", "household_overflow")
FEE = 2.0
TOL = 1e-6


def yard_stock(world, town, stream):
    return sum(
        float(f.stock.get(stream, 0.0))
        for f in world.cw.facilities.values()
        if getattr(f, "kind", None) == "yard" and f.town == town)


def all_yard_stock(world, stream):
    return sum(
        float(f.stock.get(stream, 0.0))
        for f in world.cw.facilities.values()
        if getattr(f, "kind", None) == "yard")


def delivered_in_town(world, town):
    return sum(
        comp.delivered_total
        for comp in world.registry.companies.values()
        if comp.kind == "utility_garbage" and comp.town == town)


def settle(seed, days):
    """Run one seed; return the R1-R7 verdict dict (no timing)."""
    from world_sim.companies import CompaniesWorld
    world = CompaniesWorld(seed=seed)
    # Day-0 snapshot (before any step) for the R7 next-day check.
    prev_site = dict(world.site_refuse)
    prev_site_ids = set(world.cw.sites.keys())
    prev_demo = dict(world.town_demolition_refuse)
    r3_failures = []
    r7_failures = []
    saw_blockable = False
    max_demand = {t: 0.0 for t in world.cw.towns}
    generating = {t: False for t in world.cw.towns}
    for day in range(1, days + 1):
        world.step()
        # R7: the blocked sets were set at this step's start, from
        # the PREVIOUS day-end refuse (and the previous day-end
        # site set -- a site that opened during this step was live
        # when the blocks were set).
        want_sites = {sid for sid, v in prev_site.items()
                      if v >= 5.0 and sid in prev_site_ids}
        want_towns = {t for t, v in prev_demo.items() if v >= 100.0}
        got_sites = set(getattr(world.cw, "refuse_blocked_sites", set()))
        got_towns = set(getattr(world.cw, "refuse_blocked_towns", set()))
        if got_sites != want_sites or got_towns != want_towns:
            r7_failures.append({
                "day": day, "want_sites": sorted(want_sites),
                "got_sites": sorted(got_sites),
                "want_towns": sorted(want_towns),
                "got_towns": sorted(got_towns)})
        if any(v >= 5.0 for v in prev_site.values()) or \
                any(v >= 100.0 for v in prev_demo.values()):
            saw_blockable = True
        prev_site = dict(world.site_refuse)
        prev_site_ids = set(world.cw.sites.keys())
        prev_demo = dict(world.town_demolition_refuse)
        # R3 per (day, hauler): billed == 2.0 x hauled, paid == billed.
        for hauler in world.waste_haulers:
            rows = [r for r in world.refuse_fee_rows
                    if r["day"] == world.day
                    and r["hauler"] == hauler.company_id]
            billed = sum(r["requested"] for r in rows)
            paid = sum(r["amount"] for r in rows)
            hauled = hauler.hauled_today
            if abs(billed - FEE * hauled) > TOL or abs(paid - billed) > TOL:
                r3_failures.append({
                    "day": day, "hauler": hauler.company_id,
                    "hauled": hauled, "billed": billed, "paid": paid})
        for town in world.cw.towns:
            demand = world._total_hauling_demand(town)
            if demand > max_demand[town]:
                max_demand[town] = demand
            if (world._site_refuse_in_town(town) > 0
                    or world.town_demolition_refuse.get(town, 0.0) > 0
                    or world.town_industrial_waste.get(town, 0.0) > 0
                    or world.town_household_overflow.get(town, 0.0) > 0
                    or delivered_in_town(world, town) > 0):
                generating[town] = True
    # ---- R1: existence-first ----
    r1 = {"yards": {}, "haulers": {}, "generating": sorted(
        t for t, g in generating.items() if g)}
    r1_ok = True
    for town in r1["generating"]:
        yards = world._yard_facilities(town)
        haulers = [h for h in world.waste_haulers
                   if h.town == town and h.status in ("operating", "building")]
        r1["yards"][town] = len(yards)
        r1["haulers"][town] = len(haulers)
        if len(yards) < 1:
            r1_ok = False
        if max_demand[town] >= 20.0 and len(haulers) < 1:
            r1_ok = False
    r1["pass"] = r1_ok
    # ---- R2: retention ----
    r2_failures = []
    for sid, gen in sorted(world.site_refuse_generated.items()):
        hau = world.site_refuse_hauled.get(sid, 0.0)
        stock = world.site_refuse.get(sid, 0.0)
        if abs(gen - hau - stock) > TOL:
            r2_failures.append({"sid": sid, "generated": gen,
                                "hauled": hau, "stock": stock})
    # Global stream conservation (includes opened sites). Remaining
    # is SOURCE-SIDE stock only -- site refuse (construction) and
    # pre-haul staging (the other three). Yard stock is the sink,
    # never remaining (counting it double-counts every hauled unit).
    for stream, rem in (
            ("construction", sum(world.site_refuse.values())),
            ("demolition",
             sum(world.town_demolition_refuse.values())),
            ("industrial",
             sum(world.town_industrial_waste.values())),
            ("household_overflow",
             sum(world.town_household_overflow.values()))):
        gen = world.waste_generated_by_stream[stream]
        hau = world.waste_hauled_by_stream[stream]
        if abs(gen - hau - rem) > TOL:
            r2_failures.append({"stream": stream, "generated": gen,
                                "hauled": hau, "remaining": rem})
    # No orphaned site refuse: every sid has a live site or a snapshot town.
    orphans = [sid for sid in world.site_refuse
               if sid not in world.cw.sites
               and sid not in world._site_town_snapshot]
    r2 = {"failures": r2_failures, "orphans": sorted(orphans),
          "pass": not r2_failures and not orphans}
    # ---- R3: haul + fees (global) ----
    r3 = {"failures": r3_failures,
          "shortfalls": list(world.refuse_fee_shortfalls),
          "pass": not r3_failures and not world.refuse_fee_shortfalls}
    # ---- R4: facility stock ----
    # Per-stream identity (stock == inflow - recovered) is exact
    # only when the per-stream recovery is known. The standalone
    # run never fires the recycling tech, so the per-town recovered
    # total is 0 and the per-stream check uses recovered 0. The
    # global identity (sum over streams) uses the recorded total
    # and holds with or without recovery. (The full-chain run
    # exercises the draw; validate() checks the TC9 identity.)
    r4_failures = []
    recovered_total = sum(world.recycled_recovered_by_town.values())
    inflow_total = 0.0
    stock_total = 0.0
    for stream in STREAMS:
        hauled = world.waste_hauled_by_stream[stream]
        inflow = hauled
        if stream == "household_overflow":
            inflow += sum(delivered_in_town(world, t)
                          for t in world.cw.towns)
        stock = all_yard_stock(world, stream)
        inflow_total += inflow
        stock_total += stock
        if recovered_total == 0.0 and abs(stock - inflow) > TOL:
            r4_failures.append({"stream": stream, "stock": stock,
                                "inflow": inflow, "recovered": 0.0})
    if abs(stock_total - (inflow_total - recovered_total)) > TOL:
        r4_failures.append({"stream": "TOTAL", "stock": stock_total,
                            "inflow": inflow_total,
                            "recovered": recovered_total})
    r4 = {"failures": r4_failures,
          "recovered_total": recovered_total,
          "pass": not r4_failures}
    # ---- R5: capacity + facility-less stock ----
    r5_failures = []
    for fac in sorted(world.cw.facilities.values(),
                      key=lambda f: f.entity_id):
        if getattr(fac, "kind", None) != "yard":
            continue
        for stream in STREAMS:
            over = max(0.0, float(fac.stock.get(stream, 0.0))
                       - float(fac.capacity.get(stream, 0.0)))
            if over > TOL:
                r5_failures.append({"facility": fac.entity_id,
                                    "stream": stream, "over": over})
    # The derived disposal view is the yard-stock sum by construction.
    derived_ok = all(
        abs(world.town_disposal[t] - sum(
            yard_stock(world, t, s) for s in STREAMS)) <= TOL
        for t in world.cw.towns)
    r5 = {"failures": r5_failures, "derived_ok": derived_ok,
          "pass": not r5_failures and derived_ok}
    # ---- R6: money ----
    r6_failures = []
    for hauler in world.waste_haulers:
        rows = [r for r in world.refuse_fee_rows
                if r["hauler"] == hauler.company_id]
        expect = sum(r["amount"] - r["tax"] for r in rows)
        if abs(hauler.revenue_total - expect) > TOL:
            r6_failures.append({"hauler": hauler.company_id,
                                "revenue_total": hauler.revenue_total,
                                "expect": expect})
    # Payer-side cash (capital-pool replacement): the fee payers
    # are the hauled site's sponsor (site leg) and the town
    # treasuries (town legs). A company sponsor is floored at 0 by
    # the sponsor-balance stall, and the fee is capped at the payer
    # balance (D1), so neither payer can be overdrawn by a fee.
    # (Hauler-company cash going negative is the distress mechanism
    # -- wages exceed revenue, negative_days accrue, the hauler
    # closes -- not a payer overdraw; it is not flagged here.)
    # Government sponsors run deficits by design and are not
    # flagged; only a negative COMPANY sponsor is a violation.
    neg_capital = sorted(
        {(r.sponsor_id, r.day)
         for r in world.cw.sponsor_decisions
         if r.sponsor_kind == "company"
         and float(r.sponsor_cash_after) < -TOL})
    r6 = {"failures": r6_failures, "negative_capital": neg_capital,
          "fee_rows": len(world.refuse_fee_rows),
          "fees_paid": world.refuse_fees_paid_total,
          "fees_tax": world.refuse_fees_tax_total,
          "pass": not r6_failures and not neg_capital}
    # ---- R7: stalls ----
    r7 = {"failures": r7_failures,
          "stalled_sites": len(world.refuse_stalled_sites),
          "saw_blockable": saw_blockable,
          "pass": not r7_failures and (
              not saw_blockable
              or len(world.refuse_stalled_sites) > 0)}
    # ---- validate(): TC9 + refuse gaps ----
    _passed, _checks, gaps = world.validate()
    bad = [g for g in gaps
           if g.startswith("TC9") or "refuse fee" in g]
    verdict = {
        "seed": seed, "days": days,
        "r1": r1, "r2": r2, "r3": r3, "r4": r4, "r5": r5, "r6": r6,
        "r7": r7,
        "validate_gaps_refuse_tc9": bad,
        "validate_gaps_all": sorted(gaps),
        "figures": {
            "yards": sum(1 for f in world.cw.facilities.values()
                         if getattr(f, "kind", None) == "yard"),
            "haulers": len(world.waste_haulers),
            "fee_rows": len(world.refuse_fee_rows),
            "generated": dict(world.waste_generated_by_stream),
            "hauled": dict(world.waste_hauled_by_stream),
            "disposal": dict(world.town_disposal),
        },
    }
    verdict["pass"] = all(verdict[k]["pass"] for k in
                          ("r1", "r2", "r3", "r4", "r5", "r6", "r7")) \
        and not bad
    return verdict


def tamper_probes(seed, days=120):
    """R8: 5 tampers, each +1.0 on a fresh world. Each tamper must be
    caught exactly by its identity. Returns the probe verdicts."""
    from world_sim.companies import CompaniesWorld

    def fresh():
        w = CompaniesWorld(seed=seed)
        w.run(days)
        return w

    probes = []

    # 1. Largest site-refuse haul target: corrupt the construction
    # hauled total (the only site-origin stream; site refuse itself
    # is 0 at every day-end because the hauler clears it the same
    # day it is generated) -> construction conservation must fail.
    w = fresh()
    before = w.waste_hauled_by_stream["construction"]
    assert before > 0, "no site-refuse haul to tamper"
    w.waste_hauled_by_stream["construction"] = before + 1.0
    _p, _c, gaps = w.validate()
    caught = any("TC9 waste stream construction does not conserve" in g
                 for g in gaps)
    probes.append({"target": "largest-site-refuse-haul",
                   "stream": "construction", "hauled_before": before,
                   "tamper": 1.0, "caught": caught,
                   "identity": "TC9 construction conservation"})

    # 2. Largest facility-leg draw target: corrupt the largest yard
    # stock -> disposal identity must fail.
    w = fresh()
    best = None
    for fac in w.cw.facilities.values():
        if getattr(fac, "kind", None) != "yard":
            continue
        for stream in STREAMS:
            v = float(fac.stock.get(stream, 0.0))
            if best is None or v > best[0]:
                best = (v, fac, stream)
    assert best is not None and best[0] > 0, "no yard stock to tamper"
    _v, fac, stream = best
    fac.stock[stream] = float(fac.stock.get(stream, 0.0)) + 1.0
    _p, _c, gaps = w.validate()
    caught = any(g.startswith("TC9 disposal identity gap") for g in gaps)
    probes.append({"target": "largest-facility-leg-draw",
                   "facility": fac.entity_id, "stream": stream,
                   "tamper": 1.0, "caught": caught,
                   "identity": "TC9 disposal identity"})

    # 3. Largest fee payment: corrupt the largest fee row -> the R6
    # recompute (hauler cash received == sum(paid - tax)) must fail.
    w = fresh()
    assert w.refuse_fee_rows, "no fee rows to tamper"
    row = max(w.refuse_fee_rows, key=lambda r: r["amount"])
    row["amount"] = row["amount"] + 1.0
    bad = False
    for hauler in w.waste_haulers:
        rows = [r for r in w.refuse_fee_rows
                if r["hauler"] == hauler.company_id]
        expect = sum(r["amount"] - r["tax"] for r in rows)
        if abs(hauler.revenue_total - expect) > TOL:
            bad = True
    probes.append({"target": "largest-fee-payment",
                   "hauler": row["hauler"], "stream": row["stream"],
                   "tamper": 1.0, "caught": bad,
                   "identity": "R6 hauler cash == sum(paid - tax)"})

    # 4. Largest disposal credit: corrupt the largest garbage
    # utility's delivered_total -> disposal identity must fail.
    w = fresh()
    utils = [c for c in w.registry.companies.values()
             if c.kind == "utility_garbage"]
    assert utils, "no garbage utility to tamper"
    comp = max(utils, key=lambda c: c.delivered_total)
    # The largest disposal credit may be 0 in the standalone world
    # (no garbage is delivered there); tampering 0 -> 1.0 still
    # breaks the disposal identity by exactly 1.0.
    before = comp.delivered_total
    comp.delivered_total += 1.0
    _p, _c, gaps = w.validate()
    caught = any(g.startswith("TC9 disposal identity gap") for g in gaps)
    probes.append({"target": "largest-disposal-credit",
                   "utility": comp.entity_id, "town": comp.town,
                   "delivered_before": before,
                   "tamper": 1.0, "caught": caught,
                   "identity": "TC9 disposal identity"})

    # 5. Largest generation row: corrupt the largest generated
    # stream total -> stream conservation must fail.
    w = fresh()
    stream = max(w.waste_generated_by_stream,
                 key=lambda s: w.waste_generated_by_stream[s])
    assert w.waste_generated_by_stream[stream] > 0, "no generation to tamper"
    w.waste_generated_by_stream[stream] += 1.0
    _p, _c, gaps = w.validate()
    caught = any(f"TC9 waste stream {stream} does not conserve" in g
                 for g in gaps)
    probes.append({"target": "largest-generation-row", "stream": stream,
                   "tamper": 1.0, "caught": caught,
                   "identity": f"TC9 {stream} conservation"})
    return {"probes": probes,
            "pass": all(p["caught"] for p in probes),
            "caught": sum(1 for p in probes if p["caught"])}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=360)
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--tamper-days", type=int, default=120)
    args = ap.parse_args()
    verdict = settle(args.seed, args.days)
    verdict["r8"] = tamper_probes(args.seed, days=args.tamper_days)
    verdict["pass"] = verdict["pass"] and verdict["r8"]["pass"]
    out = args.out
    out.mkdir(parents=True, exist_ok=True)
    path = out / f"refuse_settling_seed{args.seed}.json"
    text = json.dumps(verdict, indent=2, sort_keys=True) + "\n"
    path.write_text(text)
    digest = hashlib.md5(text.encode()).hexdigest()
    (out / f"refuse_settling_seed{args.seed}.md5").write_text(
        f"{digest}  {path.name}\n")
    print(f"seed {args.seed}: pass={verdict['pass']} md5={digest}")
    for key in ("r1", "r2", "r3", "r4", "r5", "r6", "r7", "r8"):
        print(f"  {key}: pass={verdict[key]['pass']}")
    if verdict["validate_gaps_refuse_tc9"]:
        print("  validate gaps (refuse/TC9):")
        for g in verdict["validate_gaps_refuse_tc9"]:
            print(f"    {g}")
    return 0 if verdict["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
