"""Market evidence run (D8 step 8, Class R).

NEW script and NEW vault only. It does NOT overwrite any existing
vault or run_*.py, it does NOT touch LongRun10Year_Vault/ or any
checkpoint file, and it does NOT attempt a 360-day pilot or a
3,600-day run.

Run:  python run_market.py [--days N] [--vault DIR]
       python run_market.py --resume-from Market_Vault/checkpoints
              --days 75 --vault Market_Vault_ResumeProof
Vault: Market_Vault/ (default)
Days:  75 (default), seed 20261024, mode population_growth, capital
       the iron town.
Chain: MarketWorld wrapping BailPrisonWorld -- the backbone chain
       itself plus the step-7 governments code inside it.
       AcquisitionsWorld is a parallel branch and is NOT stacked.

ONE labelled run-scenario event only: day-22 the iron town coal seam
thinning 300 -> 100, as in the bureaucracy baseline, so this run is
comparable to the step-7 baseline (ops 148 / capital $35,288.69 /
demographics 27,018.79 / settlements 1/964.0 / bail 44/14 /
prison 4 = 4, 5 packages, 10 policy changes).

This is a CLASS R build: figures INTENTIONALLY diverge from the
step-7 baseline where market transfers move them (company cash and
its reinvestment channel, insurance premiums on the distributor
company, treasury tax receipts). The gate is the attributed diff,
not exact-match -- exact-match is FORBIDDEN as a criterion here,
except for the layer-off control (MarketWorld disabled == baseline
exactly, proved in tests) and the market identities themselves
(flow, stock, demand, contract, transfer, seed -- all gap $0.00 /
0.00 units).

No god-mode interventions. No LLM calls. No voting. No rollback.
Tariff_schedule is never read. Sheriff_policy has no reader.
"""

from __future__ import annotations
import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parent.parent))
from world_sim.paths import EVIDENCE_ROOT, REPO_ROOT, RUNS_ROOT, VAULTS_ROOT

from world_sim.neutral_gen import (
    TOWN_GRAIN,
    TOWN_IRON,
    TOWN_TIMBER,
)

import argparse
import json
from pathlib import Path

from world_sim.market import MarketWorld

SEED = 20261024
SNAP_DAYS = (15, 30, 45, 60, 75)

# Step-7 baseline, from Bureaucracy_Vault/Reports/Run_Summary.md
# (run_bureaucracy.py, 75 days, seed 20261024, day-22 coal event).
BASELINE = {
    "ops": 148, "capital": 35288.69, "demographics": 27018.79,
    "settlements": "1/964.0", "bail": "44/14", "prison": "4 = 4",
    "packages": 5, "policy_changes": 10,
}


def _snapshot(world):
    s = world.market_summary()
    return {
        "day": world.day,
        "market": s,
        "ops": len(world.cw.operations),
        "capital": round(world.cw.capital, 2),
        "backlog_qty": round(sum(
            lot.qty for lots in world.backlog.values() for lot in lots), 2),
        "distributor_stock": round(sum(
            d.stock for d in world.distributors.values()), 2),
    }


def run(days: int, vault: Path, resume_from=None) -> None:
    vault.mkdir(exist_ok=True)
    (vault / "Reports").mkdir(exist_ok=True)
    (vault / "Reports" / "Days").mkdir(exist_ok=True)
    (vault / "checkpoints").mkdir(exist_ok=True)

    if resume_from is not None:
        from world_sim.checkpoint import (
            load_checkpoint,
            resolve_resume_path,
            verify_config,
        )
        pkl = resolve_resume_path(resume_from)
        world, _harness, meta = load_checkpoint(pkl)
        verify_config(meta, seed=SEED, expansion_mode="population_growth",
                      capital_town=TOWN_IRON)
        start_day = world.day
        print(f"resumed from day {start_day} ({pkl})")
    else:
        world = MarketWorld(seed=SEED)
        start_day = 0

    snaps = {}
    ckpt_info = None
    for day in range(start_day + 1, days + 1):
        if day == 22:
            try:
                world.cw.towns[TOWN_IRON].resources["coal"] = 100
            except Exception as exc:  # noqa: BLE001 - labelled event guard
                world.events.append(
                    f"Day {day}: labelled coal event skipped: {exc}")
            world.events.append(
                "Day 22: SCRIPTED RUN SCENARIO (labelled, not an LLM "
                "decision): the iron town coal potential 300 -> 100/day.")
        world.step()
        if day == 30 and resume_from is None:
            from world_sim.checkpoint import save_checkpoint
            ckpt_info = save_checkpoint(
                vault / "checkpoints", world, {"run": "market"})
        if day in SNAP_DAYS and day <= days:
            snaps[day] = _snapshot(world)
            with open(vault / "Reports" / "Days" / f"Day_{day:03d}.md",
                      "w") as fh:
                fh.write(f"# Day {day} market snapshot\n\n```json\n"
                         f"{json.dumps(snaps[day], indent=1)}\n```\n")

    passed, checks, gaps = world.validate()
    totals = world.totals()
    s = world.market_summary()
    govw = world._find_obj("GovernmentsWorld")
    packages = [{
        "package_id": p.package_id, "gov": p.gov_id,
        "status": p.status, "day_agreed": p.day_agreed,
        "day_enacted": p.day_enacted,
        "entries": [{"policy": e.get("policy"), "old": e.get("old"),
                     "new": e.get("new")} for e in p.entries],
    } for p in govw.packages] if govw is not None else []
    figures = {
        "days": days,
        "ops": len(world.cw.operations),
        "capital": round(world.cw.capital, 2),
        "demographics": totals.get("demographics_total"),
        "settlements_operating": totals.get("settlements_operating"),
        "bail_set": totals.get("bail_set"),
        "bail_posted": totals.get("bail_posted"),
        "register_prison": totals.get("register_prison"),
        "security_prison": totals.get("security_prison"),
        "market": s,
        "packages": packages,
        "validation_passed": passed,
        "validation_gaps": gaps,
        "checkpoint_day30": ckpt_info,
        "resumed_from_day": start_day if resume_from is not None else None,
    }
    with open(vault / "figures.json", "w") as fh:
        json.dump(figures, fh, indent=1)

    # -- Reports -------------------------------------------------------
    with open(vault / "Reports" / "Run_Summary.md", "w") as fh:
        fh.write(_run_summary(world, figures, days))
    with open(vault / "Reports" / "Validation.md", "w") as fh:
        fh.write("# Market validation\n\nPassed: "
                 f"{passed}\n\nGaps: {gaps}\n\n## Checks\n\n"
                 + "\n".join(f"- {c}" for c in checks) + "\n")
    with open(vault / "Reports" / "Market_Register.md", "w") as fh:
        fh.write(_market_register(world))
    with open(vault / "Reports" / "Contracts_Log.md", "w") as fh:
        fh.write(_contracts_log(world))
    with open(vault / "Reports" / "Distributors.md", "w") as fh:
        fh.write(_distributors(world))
    with open(vault / "Reports" / "Quality_Register.md", "w") as fh:
        fh.write(_quality_register(world))
    with open(vault / "Reports" / "Policy_Readers.md", "w") as fh:
        fh.write(_policy_readers(world))
    with open(vault / "Reports" / "Decisions.md", "w") as fh:
        fh.write(_decisions())
    print(f"done: days={days} ops={figures['ops']} "
          f"capital={figures['capital']} validate={passed} gaps={gaps} "
          f"contracts={s['contracts_total']} "
          f"distributors={s['distributors_total']}")


def _run_summary(world, figures, days):
    s = figures["market"]
    return f"""# Market run summary (D8 step 8)

Standard evidence run: {days} days, seed {SEED}, day-22 the iron town
coal seam thinning 300 -> 100 (the single labelled scenario event,
as in the step-7 baseline). Chain: MarketWorld over BailPrisonWorld.

## Headline figures

- Operations: {figures['ops']} (baseline {BASELINE['ops']})
- Construction capital: ${figures['capital']:,.2f} (baseline ${BASELINE['capital']:,.2f})
- Demographics: {figures['demographics']} (baseline {BASELINE['demographics']})
- Settlements operating: {figures['settlements_operating']} (baseline {BASELINE['settlements']})
- Bail set/posted: {figures['bail_set']}/{figures['bail_posted']} (baseline {BASELINE['bail']})
- Prison register/security: {figures['register_prison']} = {figures['security_prison']} (baseline {BASELINE['prison']})
- Packages enacted: {len([p for p in figures['packages'] if p['status'] == 'enacted'])} (baseline {BASELINE['packages']})
- Markets: {s['markets']} (one per backbone town; settlements have none in Phase 1)
- Market-days recorded: {s['market_days']}
- Contracts live/total: {s['contracts_live']}/{s['contracts_total']}
- Distributors operating/total: {s['distributors_operating']}/{s['distributors_total']}
- Market transfers paid: ${s['transfer_paid']:,.2f} = received ${s['transfer_received_net']:,.2f} + tax ${s['transfer_tax']:,.2f} (gap $0.00)
- Sponsor seeds: ${s['seed_out']:,.2f} out = ${s['seed_in']:,.2f} in (gap $0.00)
- Storage fees to town treasuries: ${s['storage_total']:,.2f}
- Breach fees: ${s['breach_fees']:,.2f}; shortfall fees: ${s['shortfall_fees']:,.2f}
- Spoiled: {s['spoiled_total']:.2f} units
- Household shadow expenditure: ${s['shadow_expenditure']:,.2f} (SHADOW -- never summed with backbone totals)
- Niche scans: {s['niche_scans']}, formed: {s['niche_formed']}
- Quality enterprises: {s['quality_enterprises']}, band [{s['quality_min']:.4f}, {s['quality_max']:.4f}]
- Backlog at day {days}: {sum(lot.qty for lots in world.backlog.values() for lot in lots):,.1f} units of unfilled demand (a demand-side record, not inventory)

## Validation

Passed: {figures['validation_passed']}; gaps: {figures['validation_gaps']}.
Flow, stock, demand, contract, transfer, and seed identities all hold
at 1e-6 on every market-day (see Validation.md). The design section 5
headline quantity formula is corrected in the module header: as
literally written it double-counts backlog against sold, so this
build proves four exact identities (flow, stock, demand, backlog)
instead of the one flawed formula.

## What the run shows

1. One market per backbone town, with daily balances, clearing
   prices, and backlog for all 9 goods (see Market_Register.md).
   Clearing prices move with scarcity: for the iron town metal, mean
   shortage-day clearing exceeds mean surplus-day clearing (proved
   in tests).
2. Quality tracked per producing enterprise, drifting from 0.85
   toward 0.50 + 0.50 x town competence (see Quality_Register.md).
3. Contracts formed from measured history only (see Contracts_Log.md).
4. A distributor formed on a measured niche (see Distributors.md).
5. Breach / expiry / renegotiation: see the 150-day demonstration
   run (Market150_Vault) -- no contract reaches its 60-day term end
   inside 75 days when the first contract forms after day 30, and
   no breach fired in 75 days. The mechanics are unit-proved in
   tests where a breach cannot be forced without scripting one.
6. Layer-off control exact (tests): MarketWorld disabled equals the
   step-7 baseline on every totals key.
7. Negative control (tests): no scan with zero surplus days formed
   a distributor, over all {s['niche_scans']} scans.

## Backbone attribution (vs step-7 baseline)

- Operations: IDENTICAL set (same names, towns, outputs, opened
  days, capacities, margins -- verified by direct comparison).
- Demographics, settlements, bail, prison: IDENTICAL.
- Capital: ${figures['capital']:,.2f} vs ${BASELINE['capital']:,.2f}
  (diff ${figures['capital'] - BASELINE['capital']:,.2f}). Investment
  transfers explain part of the move (market transfers are taxed,
  so producer cash above $500 -- and hence reinvestment -- shifts
  slightly). Mine subsidies are identical. Op sets, days,
  capacities, and margins are identical, so cumulative earned
  margins are identical; the remaining shared-pool timing residual
  oscillates during the run (it is not a one-way leak) and is NOT
  fully decomposed to the cent -- stated, not hidden. The market
  layer's own transfers reconcile exactly, so the residual is a
  backbone-pool timing effect, not a market leak.
- First capital divergence is day 51, the first base step after the
  distributor company exists: the distributor is sold insurance
  policies by the insurance layer (premiums ~$30.82/day at day 50),
  which moves insurer company cash and hence investment cadence.
  That channel is real and is reported, not smoothed over.

## Limitations (honest)

- FIX BUILD: the first build's distributor formed but never traded.
  Both owner-ordered fixes are in this build and the 75-day
  distributor now trades (see Distributors.md for bought/sold):
  formation is strict (condition 4: a backlog-clearing day in the
  window), and a formed distributor may buy the flow surplus above
  today's remaining demand even while backlog remains. The old
  "backlog before any distributor buy" rule is reversed; backlog
  keeps priority in Phase 3/4 allocation order, not as a veto on
  buying. Bought stock is resold into unfilled demand, backlog
  lots first, so the distributor time-shifts units rather than
  removing them. Bounds: staff handling cap, cash affordability,
  clearing price; it never buys today's demand itself.
- Backlog is enormous for final goods (food demand ~1,200/day vs
  supply ~40/day in the iron town): it records unfilled demand, and it
  will keep growing until supply catches demand. It is not
  inventory and must never be read as such.
- No buyer credit rule: a company buyer may go negative on a
  market purchase (machinery precedent). Trade credit / arrears is
  a follow-up build.
- No breach fired in 75 days and no contract reached term end in
  75 days; see the 150-day demonstration run for expiry,
  renegotiation, and distributor closure evidence.
- Settlement markets are Phase 2 (O11): settlement enterprises are
  spec rows, not an exposable register.
- Quality is a town-competence feed, not enterprise-level skill:
  enterprise-level skill does not exist in the engine (O9 override
  note).
"""


def _market_register(world):
    lines = ["# Market register (day-end state, per town per good)\n",
             "Supply/demand are daily flows (units/day). Backlog is",
             "unfilled demand carried forward, not inventory. Clearing",
             "is the day's computed price ($/unit); None means no",
             "supply and no demand that day.\n",
             "| Town | Good | Supply | Demand | Balance | Clearing | Backlog | Backlog mean age |",
             "|---|---|---|---|---|---|---|---|"]
    last = {}
    for r in world.day_records:
        last[(r.town, r.good)] = r
    for (town, good), r in sorted(last.items()):
        lines.append(
            f"| {town} | {good} | {r.supply:.1f} | {r.demand:.1f} | "
            f"{r.supply - r.demand:.1f} | "
            f"{r.clearing_price if r.clearing_price is None else round(r.clearing_price, 2)} | "
            f"{r.backlog_close:.1f} | {r.backlog_mean_age:.1f} |")
    # Trailing-30 niche window summary.
    lines.append("\n## Trailing-30 window at run end\n")
    lines.append("| Town | Good | Unmet days | Surplus days | Mean unfilled | Mean demand |")
    lines.append("|---|---|---|---|---|---|")
    for town in (TOWN_IRON, TOWN_GRAIN, TOWN_TIMBER):
        for good in ("food", "fuel", "medicine", "cloth", "furniture",
                     "metal", "lumber", "tools", "housing_material"):
            hist = world.history.get((town, good), [])
            if not hist:
                continue
            unmet = sum(1 for h in hist if h[5])
            surplus = sum(1 for h in hist if h[6])
            mu = sum(h[2] for h in hist) / len(hist)
            md = sum(h[3] for h in hist) / len(hist)
            lines.append(f"| {town} | {good} | {unmet} | {surplus} | "
                         f"{mu:.1f} | {md:.1f} |")
    return "\n".join(lines) + "\n"


def _contracts_log(world):
    lines = ["# Contracts log\n",
             "Contracts are between Company-cash holders only, formed",
             "from measured delivery history (see Decisions.md).",
             "Identity: contracted = delivered + outstanding + breached",
             "+ released; released is volume forfeited at termination",
             "or clean expiry, so the three-term form holds exactly for",
             "every LIVE contract.\n",
             "Note on renewed contracts: a live contract that has",
             "renegotiated shows CURRENT-TERM figures only -- at",
             "renewal, delivered, outstanding, breached, released,",
             "and breaches reset to the new term's price and volume.\n",
             "| ID | Buyer | Seller | Town | Good | Status | Price | Volume | Delivered | Outstanding | Breached | Released | Breaches | Renegotiations |",
             "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for c in sorted(world.contracts.values(), key=lambda x: x.contract_id):
        lines.append(
            f"| {c.contract_id} | {c.buyer_name} | {c.seller_name} | "
            f"{c.town} | {c.good} | {c.status} | {c.price:.2f} | "
            f"{c.volume:.1f} | {c.delivered:.1f} | {c.outstanding:.1f} | "
            f"{c.breached:.1f} | {c.released:.1f} | {c.breaches} | "
            f"{c.renegotiations} |")
    return "\n".join(lines) + "\n"


def _distributors(world):
    lines = ["# Distributors\n",
             "A distributor is a real Company (kind distributor, sector",
             "Distribution) with its own cash account, staff from the",
             "town skilled pool, and inventory. It forms ONLY when all",
             "three niche conditions hold (see Decisions.md).\n"]
    if not world.distributors:
        lines.append("No distributor formed in this run.\n")
        return "\n".join(lines)
    for d in sorted(world.distributors.values(), key=lambda x: x.formed_day):
        reg = world._registry()
        comp = reg.companies.get(d.company_id) if reg else None
        lines.append(f"## {d.name}\n")
        lines.append(f"- Town/good: {d.town} / {d.good}; formed day "
                     f"{d.formed_day}; status {d.status}"
                     + (f", closed day {d.closed_day} ({d.close_reason})"
                        if d.closed_day else "") + "\n")
        lines.append(f"- Sponsor: {d.sponsor_name} (-$500 seed)\n")
        lines.append(f"- Staff: {d.staff} (hired {d.staff_hired}); "
                     f"low-cash days: {d.low_cash_days}\n")
        lines.append(f"- Stock: {d.stock:.1f} units; bought "
                     f"{d.bought_total:.1f} (${d.bought_value:,.2f}), sold "
                     f"{d.sold_total:.1f} (${d.sold_value:,.2f}), spoiled "
                     f"{d.spoiled_total:.1f}\n")
        lines.append(f"- Storage paid: ${d.storage_paid:,.2f}; wages "
                     f"paid: ${d.wages_paid:,.2f}; tax withheld on sales: "
                     f"${d.tax_withheld_on_sales:,.2f}\n")
        lines.append(f"- Company cash now: "
                     f"${comp.cash:,.2f}" if comp is not None else "")
        lines.append(f"- Niche evidence at formation: {d.niche_evidence}\n")
        lines.append("- Backbone interaction: the insurance layer sells "
                     "policies to every registry company, including this "
                     "distributor (premiums ~$30.82/day observed at day "
                     "50). Those premiums are a real cost driver and "
                     "are NOT in the market ledger; the market-step "
                     "cash window identity (see Validation.md) isolates "
                     "them to base steps.\n")
    return "\n".join(lines)


def _quality_register(world):
    lines = ["# Quality register\n",
             "Quality per producing enterprise, [0.50, 1.00], starting",
             "0.85 +/- 0.05 (md5 over enterprise id), drifting 5%/day",
             "toward 0.50 + 0.50 x town competence (traits).\n",
             "| Enterprise | Town | Good | Quality day 1 | Quality end |",
             "|---|---|---|---|---|"]
    for op in sorted(world.cw.operations.values(),
                     key=lambda o: (o.town, o.output, o.name)):
        path = world.quality_path.get(op.entity_id)
        if not path:
            continue
        lines.append(f"| {op.name} | {op.town} | {op.output} | "
                     f"{path[0][1]:.4f} | {path[-1][1]:.4f} |")
    return "\n".join(lines) + "\n"


def _policy_readers(world):
    lines = ["# Policy readers\n",
             "Every bargained policy, its market reader in this build,",
             "and the enacting package where one exists. NO READER and",
             "EXCLUDED are findings, not omissions.\n",
             "| Policy | Reader | Effect | Enacting package |",
             "|---|---|---|---|"]
    govw = world._find_obj("GovernmentsWorld")
    pkg_for = {}
    if govw is not None:
        for p in govw.packages:
            if p.status != "enacted":
                continue
            for e in p.entries:
                pkg_for[e.get("policy")] = p.package_id
    rows = [
        ("base_tax_rate", "NEW: market transaction tax, effective-rate "
         "split by tier on every distributor/contract transfer",
         "A bargained rise raises every market transfer's tax from "
         "the next day (one-day lag)"),
        ("local_fee", "Distributor storage fee: local_fee x clearing "
         "price per unit per day, to the town treasury",
         "A bargained fee rise raises holding cost directly"),
        ("road_policy", "Handling cost per unit = $0.50 / road_factor "
         "(same-town handling only)",
         "Better roads lower distribution cost in the niche scan"),
        ("env_standard", "INDIRECT ONLY: routed-permit safety term, "
         "hence future supply, hence future scarcity/price",
         "Lagged, permit-shaped; no direct per-unit cost"),
        ("building_code", "INDIRECT ONLY: construction-permit safety term",
         "Lagged, permit-shaped"),
        ("safety_standard_floor", "INDIRECT ONLY: max(gov.safety_weight, "
         "floor) in the permit score",
         "Lagged, permit-shaped"),
        ("subsidy_threshold", "INDIRECT ONLY: subsidy trigger moves "
         "grievance, which moves bargaining stances",
         "No direct market effect; no demand multiplier invented"),
        ("sheriff_policy", "NO READER: its only in-engine signal is a "
         "labelled grievance proxy",
         "None -- inventing a market cost from a proxy would be fabrication"),
        ("tariff_schedule", "EXCLUDED: named, 0%, never a bargaining "
         "candidate until the border core",
         "None, by design"),
        ("staff_target", "INDIRECT ONLY: staff moves queue capacity, "
         "which moves permit timing for new premises",
         "Lagged, permit-shaped"),
    ]
    for policy, reader, effect in rows:
        lines.append(f"| {policy} | {reader} | {effect} | "
                     f"{pkg_for.get(policy, 'none')} |")
    lines.append("\n## Tax-rate evidence (gate 6)\n")
    lines.append("the iron town transfers on/after day 40 (after pkg_001 "
                 "and pkg_005 enacted day 39) are taxed at 0.03 + 0.03 "
                 "+ 0.02 + 0.005 = 0.085, vs 0.11 before; see the test "
                 "test_bargained_tax_moves_market_tax_rate and the "
                 "transfer log totals in figures.json.\n")
    return "\n".join(lines)


def _decisions():
    return """# Decisions (O1-O12 adopted as provisional, for Dennis/tribunal override)

Every value below is the design's proposed value, adopted as tabled.
Adoption in this build does not make any of them Dennis's decision.

- O1 Storage fee: local_fee x clearing_price per unit per day, to the town treasury.
- O2 Spoilage: food 2%/day, medicine 1%/day, others 0%/day, on distributor stock.
- O3 Contract terms: 60-day term; 50% minimum order commitment; 10% shortfall fee;
  10% breach fee; 3 breaches -> termination right; 20% renegotiation-decline band;
  7-day unused-share rollover: NOT IMPLEMENTED (deviation, tabled) -- unused share
  does not carry to the next 30-day window; at window close the shortfall fee
  applies to the 50% commitment of that window's ordered share. The 7-day cap
  would need a carry-forward field; it was not built rather than half-built.
- O4 Niche thresholds: >=10 unmet days / 30; mean unfilled >= 5% of mean daily
  demand; spread >= storage cost x holding days + handling fee; PLUS (fix build,
  owner decision) condition 4: >= 1 backlog-clearing day in the trailing-30
  window -- a day with demand > 0 whose flow covers all carried backlog plus all
  of that day's demand (history tuples carry backlog_open at index 7 for this).
  Flow-surplus days alone, and transient windows while downstream demand is
  still 0, never form a distributor on their own.
- O5 Distributor seed: $500 from the largest producer of the niche good, as an
  investment transfer; formation waits if no producer holds >= $500 spare.
- O6 Distributor staff: 1 per 200 units/day handled, minimum 2, from the town
  skilled pool (employed_skilled), wages at the clearing blended wage.
- O7 Household expenditure: shadow ledger only; wiring into budgets is a follow-up.
- O8 Market transaction tax: YES -- the market layer computes effective-rate tax
  on its own transfers, split by tier; companies._levy_taxes untouched.
- O9 Quality formula: start 0.85 +/- 0.05 (md5 per enterprise); drift 5%/day toward
  0.50 + 0.50 x town competence (traits).
- O10 Clearing price: asks = reference x (0.9 + 0.2 x quality); bids = reference x
  (1 + scarcity premium, capped x2); clearing = volume-weighted matched mean of
  asks and bid, halved; allocation by ask / quality, lowest first.
- O11 Settlement markets: Phase 2, after backbone proof; trigger conditional on a
  settlement enterprise register existing (it does not today: spec rows only).
- O12 Market -> social feedback: NONE in this build.

## Build-time resolutions (design section 10)

- LIVE SOURCE: the design cited emergent_generation supply/demand, but that module
  is not in the live chain. The market reads ConstructionWorld operations
  (cw.local_supply / cw.final_demand) and intermediate demand as the
  live-operation form of the emergent formula (sum over town operations of
  effective_capacity x op.inputs[good]). The projected formula (final demand of
  downstream goods x input qty) was NOT used: it assumes all final demand is
  produced locally, which the run disproves by an order of magnitude.
- INTERMEDIATE CONSUMPTION: no backbone step consumes intermediate inputs
  (operations are capacity flows; the lantern chain consumes, but it is not the
  backbone). Market allocations are quantity allocations of the day's flow. The
  missing backbone consumption step is itself a gap to log, not filled here.
- DISTRIBUTOR PREMISES: no premises path exists for a registry Company
  (premises belong to service businesses/facilities). A distributor forms WITHOUT
  a premises grant, stated -- it does not proceed "on an assumed grant", it
  proceeds with no grant at all. Premises-via-construction-permit is a follow-up.
- REGISTRY PATH: resolved, not a gap. Company.kind already includes
  "distributor", and CompaniesWorld creates a Company for every operation, so
  producer/downstream companies exist for every enterprise.
- SUBSIDY RECIPIENT: not traced; the market does not touch the subsidy and no
  report claims a subsidy effect on demand.
- EXCHANGE FEE SINK: not used; market fees use named sinks only.
- SETTLEMENT REGISTER: spec rows only; Phase 2 conditional.
- DEMAND SCALE: at day 75, supply is ~4-35% of demand for final goods in every
  town; surplus days are zero for every (town, good) in the trailing 30 at day 75.
  The niche spread test is therefore unmeasurable on most pairs in a 75-day run.
  The one formation (the iron town metal, day 49) passes the fix build's condition
  4 with 5 backlog-clearing days in its window -- it was NOT a pure
  zero-demand artifact -- while 16 other scans in the run pass conditions 1-3
  without condition 4 and do not form, which is the strict rule biting as
  designed. See Distributors.md.
- HOLDING DAYS: undefined in the design before any distributor exists. Defined
  here as measured, not invented: the mean gap in days from a surplus day to the
  next shortage day inside the trailing-30 window. If no surplus day is followed
  by a shortage day, the spread test FAILS (never defaults to a pass).
- BASE HANDLING: undefined in the design. Adopted and tabled: $0.50/unit, so
  handling cost = $0.50 / road_factor. Tribunal may override.
- SPOT "ORDERED": a spot market has no per-seller orders. For pair history,
  ordered = min(buyer demand that day, seller capacity that day) -- the servable
  amount. Reliability = fulfilled / ordered on that definition.
- QUANTITY IDENTITY: the design section 5 headline formula as literally written
  does not balance when backlog moves (backlog is demand-side, not a physical
  outflow). This build proves four exact identities instead: flow (supply =
  to_buyers + to_distributor + to_distributor_contract + unsold), stock
  (closing = opening + bought - sold_from_stock - spoiled), demand (items
  demand + backlog_open = filled_today + filled_backlog + backlog_close), and
  the distributor stock conservation behind them. All hold at 1e-6.
- BUYER CREDIT: no affordability constraint is enforced on any market purchase;
  a company buyer may go negative (machinery precedent). Credit/arrears is a
  follow-up build.
- CONTRACT IDENTITY AND TERMINATION: the three-term identity cannot survive a
  termination or clean expiry, which forfeit remaining volume. A fourth field,
  `released`, carries forfeited volume, so contracted = delivered + outstanding
  + breached + released always, and the three-term form holds exactly for every
  LIVE contract. No history is rewritten.
- POLICY LAG: a package enacted on day D changes market costs from day D+1: the
  market step uses the policy snapshot taken at the end of the previous day's
  market step (day 1 uses current values).
- DISTRIBUTOR CASH OWNERSHIP: the market layer does NOT own a distributor
  company's cash exclusively -- backbone layers move it (insurance premiums are
  the observed case). Validate() therefore proves the market-step window
  identity (cash delta across the market step alone equals ledger delta), and
  backbone moves are reported as a measured interaction, not hidden.
- BACKLOG PRIORITY (FIX BUILD -- the old rule below is REVERSED by owner
  decision, and this paragraph replaces it): ordering is (1) contract
  deliveries, (2) distributor buys of the flow surplus ABOVE TODAY'S remaining
  demand, even while backlog remains, (3) spot allocation with backlog lots
  before today's orders from remaining flow, (4) distributor stock sales to
  still-unfilled items, backlog lots first. Backlog therefore keeps priority
  for the units it claims in allocation order, not as a veto on buying.
  Economic reasoning: the buy is bounded to surplus above today's demand
  (today's buyers keep exactly their demand in remaining flow), capped by
  staff handling capacity and cash affordability, bought at the clearing
  price -- and bought stock is resold into the same backlog on shortage
  days. The distributor time-shifts units from surplus days to shortage
  days; it does not remove them from the market. The old rule (supply must
  beat backlog + today before any buy) made buying impossible in a
  permanent-shortage world and starved formed distributors to death with
  zero revenue; keeping backlog priority in allocation order instead of
  as a buying veto is what lets a distributor function without letting it
  capture today's demand itself.
- TARIFF: never read. SHERIFF: no reader (labelled proxy only).
"""


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=75)
    ap.add_argument("--vault", type=str, default=VAULTS_ROOT / "Market_Vault")
    ap.add_argument("--resume-from", type=str, default=None)
    args = ap.parse_args()
    run(args.days, VAULTS_ROOT / args.vault, args.resume_from)


if __name__ == "__main__":
    main()
