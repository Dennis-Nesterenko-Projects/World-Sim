#!/usr/bin/env python3
"""Machinery depot settling runner (pool-programme item #5).

Runs MachineryWorld for N days on one seed, measures the depot bar
R1-R7, and runs the R8 tamper probes (7 targets, each on a fresh
world with a constructed depot). Writes a deterministic JSON verdict
file; the gate legs re-run this script verbatim and compare md5s.
No wall-clock fields are written, so the same seed reproduces the
same file byte-for-byte.

R1 is existence-first: it passes only when orphans occurred AND
depots + decisions exist. A run with zero orphans leaves R1 failed
with "vacuous": true -- the depot path never fired in-run, so the
bar cannot pass except vacuously (zero orphans in 360 days on both
seeds at the build parent; the depot mechanism is proved in unit
tests and tamper probes by constructed orphans).

Usage:
    python runners/run_machinery_360.py --days 360 --seed 20261024 \
        --out evidence/vaults/MACHINERY_SETTLING_360d_runA
"""
import argparse
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

TOL = 1e-6


def settle(seed, days):
    """Run one seed; return the R1-R7 verdict dict (no timing)."""
    from world_sim.machinery import MachineryWorld, resale_price, scrap_value
    world = MachineryWorld(seed=seed)
    for _day in range(1, days + 1):
        world.step()
    orphans = sum(1 for e in world.events if "orphaned" in e)
    depots = world._depot_facilities_all()
    live = [m for m in world.machines.values() if m.status != "scrapped"]
    depot_rows = list(getattr(world.depot_ledger, "debit_rows", []) or [])
    # ---- R1: existence-first ----
    decisions = list(world.depot_decisions.values())
    r1 = {"orphans": orphans, "depots": len(depots),
          "decisions": len(decisions),
          "decisions_accepted": sum(1 for d in decisions
                                     if d.decision == "accept"),
          "decisions_refused": sum(1 for d in decisions
                                    if d.decision == "refuse"),
          "vacuous": orphans == 0}
    r1["pass"] = (orphans > 0 and len(depots) >= 1
                  and len(decisions) >= 1
                  and not any(m.owner_kind == "enterprise"
                              and m.owner_id not in world._eligible()
                              for m in live))
    # ---- R2: depot count identity ----
    r2_failures = []
    for fac in sorted(depots, key=lambda f: f.entity_id):
        live_count = world._depot_machine_count(fac)
        book = list(getattr(fac, "machine_ids", []) or [])
        stock_sum = sum(int(v) for v in
                        (getattr(fac, "machine_stock", {}) or {}).values())
        if "machinery" in (getattr(fac, "stock", {}) or {}):
            r2_failures.append({"facility": fac.entity_id,
                                "failure": "stock['machinery'] exists"})
        if live_count != len(book) or live_count != stock_sum:
            r2_failures.append({"facility": fac.entity_id,
                                "live": live_count, "book": len(book),
                                "stock_sum": stock_sum})
        if live_count > int((getattr(fac, "capacity", {}) or {}).get(
                "machinery", 100)):
            r2_failures.append({"facility": fac.entity_id,
                                "live": live_count, "over_capacity": True})
    r2 = {"failures": r2_failures, "pass": not r2_failures}
    # ---- R3: depot treasury ----
    r3_failures = []
    for row in depot_rows:
        if abs(float(row.get("identity_gap", 0.0))) > TOL:
            r3_failures.append({"day": row.get("day"),
                                "edge": row.get("edge"),
                                "town": row.get("town"),
                                "kind": row.get("kind"),
                                "identity_gap": row.get("identity_gap")})
    for town, kinds in world.depot_flow_cum.items():
        for kind, want in kinds.items():
            got = sum(float(r.get("amount", 0.0)) for r in depot_rows
                      if str(r.get("town")) == town
                      and str(r.get("kind")) == kind)
            if abs(got - want) > TOL:
                r3_failures.append({"town": town, "kind": kind,
                                    "rows_sum": got, "live": want})
    reader = getattr(world, "depot_reader", None)
    reader_ok = None
    reader_gaps = []
    if reader is not None:
        reader_ok, _rc, reader_gaps = reader.validate()
    r3 = {"failures": r3_failures, "reader_ok": reader_ok,
          "reader_gaps": reader_gaps,
          "pass": not r3_failures and reader_ok is not False}
    # ---- R4: resale rows ----
    r4_failures = []
    sold = Counter()
    for li in world.depot_listings.values():
        if li.status != "sold":
            continue
        sold[(int(li.sale_day), str(li.town), str(li.buyer_id),
              float(li.sale_price))] += 1
        if li.age_at_sale is None or li.condition_at_sale is None:
            r4_failures.append({"listing": li.listing_id,
                                "failure": "sold without age/condition"})
            continue
        want = resale_price(li.cls, li.age_at_sale, li.condition_at_sale)
        if abs(float(li.sale_price) - want) > TOL:
            r4_failures.append({"listing": li.listing_id,
                                "sale_price": li.sale_price, "want": want})
    rowed = Counter()
    for row in depot_rows:
        if str(row.get("kind")) != "depot_resale":
            continue
        payer = str(row.get("payer", ""))
        buyer = payer.split("enterprise:", 1)[1] \
            if payer.startswith("enterprise:") else payer
        rowed[(int(row.get("day", -1)), str(row.get("town")),
               buyer, float(row.get("amount", 0.0)))] += 1
    if sold != rowed:
        r4_failures.append({"sold_listings": sum(sold.values()),
                            "resale_rows": sum(rowed.values())})
    r4 = {"failures": r4_failures, "pass": not r4_failures}
    # ---- R5: scrap rows ----
    r5_failures = []
    if len(world.scrap_rows) != world.scrapped:
        r5_failures.append({"scrap_rows": len(world.scrap_rows),
                            "scrapped": world.scrapped})
    for sr in world.scrap_rows:
        if abs(sr.value - scrap_value(sr.cls)) > TOL:
            r5_failures.append({"machine": sr.machine_id,
                                "value": sr.value,
                                "want": scrap_value(sr.cls)})
        listing = world.depot_listings.get(sr.machine_id)
        if listing is not None and sr.reason != "refused" \
                and sr.age_days < 1000.0 and sr.condition > 0.10 \
                and sr.day - listing.listing_day < 30:
            r5_failures.append({"machine": sr.machine_id,
                                "failure": "scrapped before window"})
    r5 = {"failures": r5_failures, "pass": not r5_failures}
    # ---- R6: orphan completeness ----
    r6_failures = []
    eligible = world._eligible()
    for m in live:
        if m.owner_kind == "enterprise" and m.owner_id not in eligible:
            r6_failures.append({"machine": m.machine_id,
                                "failure": "enterprise-owned by dead owner"})
        if m.owner_kind == "depot":
            fac = world.cw.facilities.get(m.owner_id)
            if fac is None or getattr(fac, "kind", None) != "depot":
                r6_failures.append({"machine": m.machine_id,
                                    "failure": "depot-owned by no facility"})
            elif m.machine_id not in (getattr(fac, "machine_ids", [])
                                       or []):
                r6_failures.append({"machine": m.machine_id,
                                    "failure": "not on its depot book"})
    if abs(world.depot_unassigned) > TOL:
        r6_failures.append({"depot_unassigned": world.depot_unassigned})
    r6 = {"failures": r6_failures, "pass": not r6_failures}
    # ---- R7: validate() ----
    _passed, _checks, gaps = world.validate()
    r7 = {"gaps": sorted(gaps), "pass": not gaps}
    verdict = {
        "seed": seed, "days": days,
        "r1": r1, "r2": r2, "r3": r3, "r4": r4, "r5": r5, "r6": r6,
        "r7": r7,
        "figures": {
            "orphans": orphans,
            "depots": len(depots),
            "depot_machines": sum(1 for m in live
                                  if m.owner_kind == "depot"),
            "depot_listings": sum(
                1 for li in world.depot_listings.values()
                if li.status == "listed"),
            "depot_decisions": len(decisions),
            "manufactured": world.manufactured,
            "delivered": world.delivered,
            "live": len(live),
            "resales": world.resales,
            "resale_total": world.resale_total,
            "scrapped": world.scrapped,
            "scrap_rows": len(world.scrap_rows),
            "depot_rows": len(depot_rows),
            "depot_unassigned": world.depot_unassigned,
        },
    }
    verdict["pass"] = all(verdict[k]["pass"] for k in
                          ("r1", "r2", "r3", "r4", "r5", "r6", "r7"))
    return verdict


def _constructed_depot_world(seed, days=40):
    """A fresh world run N days, with one depot constructed
    (via the world's own _charter_depot) holding one depot-owned
    machine. The depot path never fires in-run (zero orphans), so
    the tamper probes construct the scenario directly."""
    from world_sim.machinery import MachineryWorld
    world = MachineryWorld(seed=seed)
    world.run(days)
    towns = [t for t in world.places()
             if world._town_gov(t) is not None]
    assert towns, "no town with a government to construct a depot in"
    town = towns[0]
    depot = world._charter_depot(town)
    assert depot is not None, "depot construction failed"
    live = [m for m in world.machines.values()
            if m.status == "operating" and m.location == town]
    assert live, "no live machine in the depot town to construct with"
    m = live[0]
    m.age_days = 30.0
    m.condition = 0.50
    m.owner_kind = "depot"
    m.owner_id = depot.entity_id
    world._depot_book_add(depot, m)
    return world, depot, m


def tamper_probes(seed, days=40):
    """R8: 7 tampers (a)-(g), each on a fresh constructed-depot
    world. Each tamper must be caught exactly by its identity.
    Returns the probe verdicts."""
    from world_sim.machinery import DepotListing, resale_price

    probes = []

    # (a) A decided depot with no vote record.
    world, depot, m = _constructed_depot_world(seed, days)
    decision = world.depot_decisions[depot.entity_id]
    decision.status = "decided"
    decision.decision = "accept"
    decision.decision_day = world.day
    _p, _c, gaps = world.validate()
    caught = any("without a quorum vote record" in g for g in gaps)
    probes.append({"target": "decision-without-vote",
                   "tamper": "decided/accept, no vote record",
                   "caught": caught,
                   "identity": "F1 vote record with quorum"})

    # (b) Capacity bypass via a stock float.
    world, depot, m = _constructed_depot_world(seed, days)
    depot.stock["machinery"] = 1.0
    _p, _c, gaps = world.validate()
    caught = any("stock['machinery'] exists" in g for g in gaps)
    probes.append({"target": "stock-float-capacity-bypass",
                   "tamper": "stock['machinery'] = 1.0",
                   "caught": caught,
                   "identity": "stock['machinery'] must never exist"})

    # (c) Free holding: a depot machine on no facility's book.
    world, depot, m = _constructed_depot_world(seed, days)
    depot.machine_ids.remove(m.machine_id)
    depot.machine_stock = {}
    _p, _c, gaps = world.validate()
    caught = any("not on its book" in g for g in gaps)
    probes.append({"target": "free-holding",
                   "tamper": "machine removed from depot book",
                   "caught": caught,
                   "identity": "depot machine on its facility book"})

    # (d) A repair paid with no row (flow without a ledger row).
    world, depot, m = _constructed_depot_world(seed, days)
    town = depot.town
    world.depot_flow_cum.setdefault(town, {})["depot_repair"] = 30.0
    _p, _c, gaps = world.validate()
    caught = any("rows sum" in g for g in gaps)
    probes.append({"target": "repair-charged-to-nobody",
                   "tamper": "depot_flow_cum depot_repair += 30, no row",
                   "caught": caught,
                   "identity": "summed rows == live depot flow"})

    # (e) A resale row whose amount differs from the sale price.
    world, depot, m = _constructed_depot_world(seed, days)
    buyer = None
    for oid, (op, _cls) in world._eligible().items():
        if op.town != depot.town:
            continue
        acc = world.owner_accounts.get(oid)
        if acc is not None and acc.cash >= resale_price(
                m.cls, m.age_days, m.condition):
            buyer = (oid, acc)
            break
    assert buyer is not None, "no buyer enterprise to sell to"
    world._resale()
    assert world.resales == 1, "depot sale did not happen"
    row = [r for r in world.depot_ledger.debit_rows
           if r["kind"] == "depot_resale"][0]
    row["amount"] += 1.0
    _p, _c, gaps = world.validate()
    caught = any("resale rows != sold listings" in g for g in gaps)
    probes.append({"target": "resale-price-mismatch",
                   "tamper": "depot_resale row amount + 1.0",
                   "caught": caught,
                   "identity": "resale rows == sold listings"})

    # (f) A sound listed machine scrapped before its window.
    world, depot, m = _constructed_depot_world(seed, days)
    m.age_days = 100.0
    world.depot_listings[m.machine_id] = DepotListing(
        listing_id=f"listing_{m.machine_id}", machine_id=m.machine_id,
        cls=m.cls, town=depot.town, facility_id=depot.entity_id,
        listing_day=world.day,
        price=resale_price(m.cls, m.age_days, m.condition),
        seller=f"depot:{depot.entity_id}",
        window_expiry_day=int(world.day + 30))
    m.listed_day = world.day
    world._scrap(m, reason="window")
    _p, _c, gaps = world.validate()
    caught = any("before its 30-day window" in g for g in gaps)
    probes.append({"target": "scrap-before-window",
                   "tamper": "sound listed machine scrapped at day 0",
                   "caught": caught,
                   "identity": "30-day listing window, sound only"})

    # (g) A pool-owned machine (the deleted owner kind).
    world, depot, m = _constructed_depot_world(seed, days)
    m.owner_kind = "pool"
    _p, _c, gaps = world.validate()
    caught = any("unknown owner kind" in g for g in gaps)
    probes.append({"target": "lazy-pool-recreation",
                   "tamper": "machine owner_kind set to 'pool'",
                   "caught": caught,
                   "identity": "owner kind in (enterprise, depot)"})
    return {"probes": probes,
            "pass": all(p["caught"] for p in probes),
            "caught": sum(1 for p in probes if p["caught"])}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=360)
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--tamper-days", type=int, default=40)
    args = ap.parse_args()
    verdict = settle(args.seed, args.days)
    verdict["r8"] = tamper_probes(args.seed, days=args.tamper_days)
    verdict["pass"] = verdict["pass"] and verdict["r8"]["pass"]
    out = args.out
    out.mkdir(parents=True, exist_ok=True)
    path = out / f"machinery_settling_seed{args.seed}.json"
    text = json.dumps(verdict, indent=2, sort_keys=True) + "\n"
    path.write_text(text)
    digest = hashlib.md5(text.encode()).hexdigest()
    (out / f"machinery_settling_seed{args.seed}.md5").write_text(
        f"{digest}  {path.name}\n")
    print(f"seed {args.seed}: pass={verdict['pass']} md5={digest}")
    for key in ("r1", "r2", "r3", "r4", "r5", "r6", "r7", "r8"):
        print(f"  {key}: pass={verdict[key]['pass']}")
    if verdict["r1"].get("vacuous"):
        print("  R1 vacuous: 0 orphans in-run; depot path unexercised")
    if verdict["r7"]["gaps"]:
        print("  validate gaps:")
        for g in verdict["r7"]["gaps"]:
            print(f"    {g}")
    return 0 if verdict["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
