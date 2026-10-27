# Border-trade fixes — deviations and decisions

Base: `9085df8` (border core, worktree commit only, NOT merged to
master). Merged code governs over the design on conflict. Nothing
here lowers a threshold, scripts a trade route/volume/flow, or
invents a formation rule. Every fix states the evidence that forced
it. Prior vaults/scripts are untouched; this vault holds the
fix-build record only. Never committed; never reported to Dennis
(the parent agent reports).

Worktree: `~/workspace/projects/valiant-hopper-wt-borderfix`,
branch `border-trade-fixes`.

## Starting point (75-day two-country, seed 20261024, pre-fix)

0 crossings, 0 shipments, 0 volumes. 8,100 scan cells: 8,080
surplus_low, 20 shortage_low, 0 spread tests. Valdris-only baseline
(pre-fix, re-run from scratch at `9085df8`): ops 148, capital
$34,585.93, demographics 27,018.79, settlements 1/964.0, bail 44/15,
validate passed, gaps []. That baseline is copied in this vault as
`Baseline_PreFix_figures.json`.

## F1 — per-country bootstrap flags (tools trap)

The documented rule is "the first tool-making enterprise IN A
COUNTRY needs no construction tools", but the flags and the supply
test were world-global, so Valdris opening its first toolmaker/mine
consumed Aldenmark's exemption and Aldenmark's tools pool sat at
0.0 with no replenishment path (46 sites stalled, 4 operations).

- `vespera/construction.py:705` `_bootstrap_opened(kind, country)`,
  `:708` `_bootstrap_mark`, `:716` `_supply_for_country`,
  `:729` `_first_material_for`: opened/supply predicates keyed by
  country; formation (`:2174`) and opening test the site town's
  own country.
- Tests: `tests/test_border_trade_fixes.py`, 5 F1 tests.
- Effect (fix-1-only run, `BorderFix1_TwoCountry`): Aldenmark 18
  ops (was 4), tools pool 702.9 (was 0.0). Still 0 trade; scan now
  shows 4 spread-fail cells (all Aldenmark→Ironbridge lumber,
  days 49–50, freight/unit $4.64–7.10 on 5-unit bus shipments).

## F1b — per-country authority weight ramp (the real mine blocker)

F1 unblocked tools but Aldenmark still had zero mines and zero
metal operations, and metal sites were blocked 56× by "iron_ore
supply exhausted" (global mine supply 132.8 vs global demand).
Probes v4/v6 proved the mine gate itself was NOT the blocker:
mine permits were being APPLIED (projected iron demand 927.4 vs
supply 132.8) but DENIED — 244 times in 75 days (iron_ore 71, coal
69, timber 66, metal 38, fuel 37, furniture 43), at scores
0.07–0.29, while low-risk permits approved. Cause: the authority
weight ramp enumerated the GLOBAL town list
(`construction.py`, old `:497`: economic 0.75 − 0.10×i, safety
0.50 + 0.10×i), so Aldenmark City/Eastmarch inherited the tail
(0.45/0.80, 0.35/0.90). A safety term of −0.288/−0.324 plus trust
≈ 0 plus reputation floored at 0.30 (−0.08) can never reach the
0.40 delay threshold. Labour was NOT the blocker (headroom 4,186 /
3,693); the global mine/resource accounting was NOT the blocker
either (it self-corrects once Aldenmark mines add caps), so the
per-country mine/resource scoping drafted earlier was NOT applied
— the permit ramp was the root, and it is the only change here.

- `vespera/construction.py:417` (`town_country` parameter) and
  `:509` (per-country counters; without the map the loop is
  exactly the old global enumeration, so standalone Valdris-only
  construction is bit-identical).
- `vespera/unified_world.py:298` (forwarding) and `:394` (the
  registry town→country map; the registry is published on `cw`
  only AFTER construction, so the map must be passed in, not read
  from `_country_of_town` at `__init__` time).
- With the map, Aldenmark City/Eastmarch get (0.75/0.50) and
  (0.65/0.60) — the same gradient Valdris towns get — and a mine
  application scores ≈ 0.47 (delayed, then approved after two
  delays) instead of ≈ 0.30 (denied outright, forever).
- Tests: 3 F1b tests, including the delay-vs-deny score pair on
  the same application.
- Effect (`BorderFix2_TwoCountry`): Aldenmark mines and metal
  operations exist; scan now shows 37 spread-fail-importer cells
  and the first 2 spread-PASS cells (days 56–57, Aldenmark
  City→Lakeside metal, surplus 12.36/12.91, shortage 71.5/75.9,
  landed 14.26 < importer clearing 16.00, both legs pass).
  Aldenmark capital fell to $174.12 (its $10,000 seed plus
  earnings spent on the newly approvable construction).

## F1c — leg draws from distributor stock count as sold

Exposed by F1b: the `BorderFix2_TwoCountry` run failed base
validation on exactly one gap — Aldenmark City metal distributor
D57, stock off by −8.202884. Proof: bought 125.1536, sold
116.9508, spoiled 0, stock 0, expect 8.2029; domestic leg
shipments sourced from distributor_stock, Aldenmark City→
Eastmarch metal, totalled exactly 5.0 + 3.2029 = 8.202884.
Three leg paths decremented distributor stock without touching
`sold_total`. Arrival sells from the destination leg buffer,
never from a distributor, so the source-side sale closes the
identity without breaking the destination side.

- `vespera/transport_leg.py`: backhaul path (`:1377`), contract
  distributor_stock path (`:1564`), distributor-to-shortage path
  (`:1597`): each adds `sold_total += qty` and
  `handled_total += qty` next to the stock decrement.
- Test: 1 F1c test driving `_create_shipments` with a fabricated
  distributor, backlog, shortage history, and operator truck.
- Effect (`BorderFix3_TwoCountry`): validate True, gaps [], every
  other figure IDENTICAL to the pre-F1c run — a pure accounting
  fix with zero behavioural change. Valdris-only is unaffected:
  the pre-fix Valdris-only run validated clean, so no Valdris leg
  draw from distributor stock occurred there in 75 days.

## F2 — cross-border distributor (importer of record)

Design §5.3/§5.4 gap, specified minimally here (the design flagged
it unspecified). `_stage()` needs a company importer, but
household-only shortage has none (design §5.3: pop pools do not
trade), so household-driven demand could never stage even with a
crossing. Rule: one (exporter town, importer town, good) triple
passing BOTH spread legs on ≥ 10 distinct days in the trailing
30 days, with surplus and shortage above the scan threshold,
forms a real market Distributor in the importer town — seeded
$500 by the exporter-side sponsor (largest-capacity producer's
company), mirroring `market._form_distributor`'s seed/staff/ledger
pattern — provided no operating distributor already serves the
(town, good) and the importer backlog holds a household lot.
The new distributor is then found by `_importer_company` as a
class-distributor importer.

- `vespera/border_core.py:66` constants (`CB_WINDOW = 30`,
  `CB_MIN_SPREAD_DAYS = 10`, `CB_SEED = DISTRIBUTOR_SEED`),
  `:1353` `_maybe_form_cross_border_distributor` (called from
  `step()` after `_scan()`), state in `__init__`
  (`cb_distributors`, `cb_seed_out_total`, `cb_seed_in_total`).
- Mirrors required for the distributor identities, all in
  `border_core.py`: delivery (`:941`: `bought_total += qty`,
  `bought_value += qty × price_import` — domestic valuation of
  incoming stock; the actual landed payment is tracked on
  `cash_ledger` by the settlement mirror); settlement debits
  (`:742` held release, `:781` confiscation, `:867` delivery) via
  `:963` `_mirror_distributor_cash` (same convention as
  `market._penalty`; no-op for non-distributors); seed identity
  in `validate()`.
- `run_border.py`: `_border_figures` gains `cb_distributors` and
  `cb_seed`; the summary prints both.
- Tests: 3 F2 tests (formation fires on 10 days + household
  backlog + funded sponsor and becomes the importer of record;
  four no-fire cases: 9 days, no household backlog, unfunded
  sponsor, existing distributor; delivery + settlement mirrors).
- Effect in 75 days: dormant — only 2 spread-pass days exist, so
  no cross-border distributor forms (`cb_distributors: []`,
  seed 0/0). The rule is built, tested, and waiting on sustained
  spread-pass demand; it is not a scripted flow and it fires on
  measured scan evidence only.

## D-F2 — no domestic-cond4 analogue (deviation, recorded)

Domestic distributor cond4 (a backlog-clearing day) has no
cross-border analogue. A backlog-clearing day is circular before
any import exists; sustained spread-pass cells plus sustained
shortage are the viability evidence instead. Company buyers are
already served by the spot importer path, so F2 fires only for
household backlog and does not displace the domestic rule.

## What remains blocking (honest, with evidence)

After all four fixes, the 75-day acceptance still FAILS on zero
trade — but the reason is now precisely located, and it is NOT
any of the three original blockers (all fixed: tools flow, mines/
metal exist, importer rule exists, all identities hold).

- The binding constraint is crossing formation (§3.2: trailing-
  7-day mean measured demand > 10/day). Only 2 spread-pass days
  exist in 150 days (days 56–57, Aldenmark City→Lakeside metal);
  their 7-day mean is (12.36 + 12.91) / 7 ≈ 3.6 < 10, so no
  crossing forms. The 150-day run (`BorderFix4_TwoCountry_150d`:
  ops 597, validate True) adds ZERO further spread-pass cells:
  16,200 scan cells, 15,964 surplus_low, 197 shortage_low, 37
  spread_fail_importer, 2 demand_no_crossing — every cell in days
  76–150 is surplus_low (surplus ≤ 10 everywhere) with shortage
  > 10 everywhere. The economy is in universal shortage: supply
  never exceeds demand + backlog by > 10 for any good in any town
  after the early transient, so sustained surplus — the thing
  crossing formation measures — never occurs.
- This is blocker 3 (surplus scarcity) in its final form, and it
  is a supply-side calibration fact, not a bug to patch by
  lowering thresholds (forbidden, and not done: SCAN_THRESHOLD
  and FORMATION_THRESHOLD are untouched at 10.0). What would
  change it is production capacity growing faster than demand
  (the food chain / production-scaling work, still queued) or a
  longer/different window — not a fix to invent here.
- Trucks (gap 14) were NOT built: a goods-share or truck rule
  changes Valdris-only outcomes, which would fail the zero-diff
  gate as specified. They remain the only causal route yet
  identified to pass spreads for bulk goods at scale, but even
  trucks do not fix the 7-day sustained-surplus requirement, and
  the 2 spread-pass metal cells already pass at bus freight
  (landed 14.26 < 16.00) — freight is not what blocks them.
  The parent must decide whether trucks enter a future build
  with an allowlisted gate, not this one.
- Reversal (§8.4): no flow exists to reverse. Stated plainly
  with the scan evidence above; no reversal was manufactured.

## Gates (final tree, all fixes)

- Valdris-only zero-diff: `BorderFix4_ValdrisOnly_H0` vs the
  pre-fix baseline — **gate_diffs = 0** (ops 148, capital
  $34,585.93, validate True, gaps []). PASS.
- Two-country 75-day acceptance: ops 133, capital Valdris
  $58,011.24 / Aldenmark $174.12, demographics 46,400.11,
  settlements 2/1,688.0, bail 51/19, validate True, gaps [];
  crossings none, shipments none, volumes none, cb_distributors
  none. FAIL on zero trade only — see "What remains blocking".
- Two-country 150-day: ops 597, capital Valdris $487,222.09 /
  Aldenmark $882.64, validate True; still zero trade (see above).
- Determinism: PYTHONHASHSEED 0 vs 42 Valdris-only figures
  identical (full JSON equal minus checkpoint keys). PASS.
- Checkpoint/resume: resumed-from-day-30 Valdris-only run
  identical to the uninterrupted run. PASS.
- Full worktree suite: **927 passed in 428.87s** (915 border-core
  tests + 12 new fix tests), zero failures. PASS.
- New tests: 12 in `tests/test_border_trade_fixes.py` (5 F1,
  3 F1b, 1 F1c, 3 F2), all passing.

## Files changed (vs base 9085df8, uncommitted)

- `vespera/construction.py` — F1 (per-country bootstrap flags)
  + F1b (per-country authority ramp).
- `vespera/unified_world.py` — F1b forwarding + registry map.
- `vespera/transport_leg.py` — F1c (leg distributor-stock draws
  count as sold).
- `vespera/border_core.py` — F2 (cross-border distributor rule,
  delivery + settlement mirrors, seed identity, step hook).
- `run_border.py` — F2 figures + summary lines (additive only).
- `tests/test_border_trade_fixes.py` — new, 12 tests.
- Vaults (new, never overwriting prior vaults):
  `BorderFix1_TwoCountry` (F1 only), `BorderFix2_TwoCountry`
  (F1+F1b), `BorderFix3_TwoCountry` (F1+F1b+F1c),
  `BorderFix4_TwoCountry` (all fixes, 75d),
  `BorderFix4_TwoCountry_150d` (all fixes, 150d),
  `BorderFix4_ValdrisOnly_H0/H42/Resumed` (gates).
