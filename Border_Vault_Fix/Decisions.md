# Border core — deviations from `vespera-design-border-core.md`

Base: `9f7e4c6` (Merge country registry). Merged code governs over the
design on conflict. Every deviation below states the design text it
departs from, the reason, and the evidence. Nothing here lowers a
threshold, scripts an outcome, or invents a formation rule.

## S0 — per-country construction pools

No deviation from the design's full-seed rule: each country gets its own
$10,000 capital + seed stock (lumber 150, metal 120, housing_material
150, tools 50). Extension, not deviation: the design says "every
consumption/production site reads its own country's pool", but external
layers also consumed the pool through the legacy Valdris property. Town-
routed helpers were added on the construction world (`capital_of`,
`set_capital`, `add_capital`, `materials_of`) and every town-scoped
external consumer was routed through them (companies, courts, exchange,
institutions, services, trades, communication). Left unrouted
deliberately: the unified-world lantern tools draw (a Valdris-only
legacy system with no town in scope — Valdris pool by correctness, not
fallback) and `wiring.py:384` (a read-only report value; the border
vault writes its own figures).

## D-B1 — importer shortage = today's `backlog_close`

Design §5.2's "unfilled + open backlog" read literally (new_unfilled +
backlog_open) double-counts filled_backlog, since backlog_close already
is the remainder of open unfilled demand. Shortage = backlog_close.

## D-B2 — exporter spread test uses the converted destination price

Design §5.2's literal exporter test compares P_foreign (defined as the
exporter clearing) to the exporter clearing — a self-comparison that can
never pass with strict >. Exporter test = destination price converted
(P_imp / rate) > origin price.

## D-B3 — border shipments bypass the leg's inbound buffers

The leg's `_allocate_buffers` sale pays the shipper at destination
clearing, which contradicts the §5.3 settlement identity and would
double-pay the exporter. On leg-2 arrival the border world settles
directly: importer −= landed total (importer currency) = received
(converted) + duty + freight gross (leg-1 gross converted + leg-2
gross) + storage; exporter += P_foreign × delivered (exporter
currency); carriers += freight net per leg in their own currencies;
customs += duty + storage; leg governments += freight taxes.

## D-B4 — leg-2 anchor and carrier preference

"Crossing-side town" for leg-2 wage/tax is read as the importer-side
town the leg serves. Leg-2 carrier preference is an importer-country
operator vehicle at the node, with through-carriage fallback (the same
vehicle carries through when no importer-country vehicle is present,
since one-directional trade strands vehicles otherwise). Freight
follows the actual carrier; the identity still balances.

## D-B5 — freight currency accounting

Leg-1 gross is computed natively (exporter currency) and converted at
the operative rate for the importer-currency landed identity; carriers
are credited in their native currencies; the FX ledger records each
converted component.

## D-B6 — crossing-post premises are border-world ledger entries at $0

`try_form_site` requires a TRANSFORMS output and no post construction
cost is specified in the design; inventing one would move the S0 gate
figures. The real funding gate is the specified $5,000 customs seed
from the country treasury, which is enforced (formation deferred if the
treasury cannot seed).

## D-B7 — single inspection point, importer-side bonded storage

S2 models one inspection point at the crossing after leg-1 arrival; all
bonded storage accrues to the importing post's treasury. The design's
leg-1-hold attribution has no firing case in S2.

## D-B8 — inspection costs are $0 in S2

No per-inspection cost constant is specified in the design. Post wages
are the binding customs cost.

## D-B9 — customs per (country, crossing) sub-ledger

The design's "one treasury per country" is the report level, while §4.3
requires each crossing to sweep separately to its own town hierarchy.
Customs is tracked per (country, crossing) and swept per crossing.

## D-B10 — inspection capacity = importing post's staff × 5

The importing side inspects imports. Capacity = importing post's staff
× 5 inspections/day (the design's provisional 5/day figure), halved
under reduced hours.

## D-B11 — trader permits scored immediately, not queued

Permits are border-world records scored immediately with
`score_routed` (relationship-index term 0.0, flagged). The design
requires routing + scoring, not queueing, so permits do NOT enter the
bureaucracy staffed queue in S2.

## D-B12 — permit routing: town council / country government

Ordinary trader permits route to the exporting town's council; large
(landed value > $500) route to the country government. County/state
intermediate routing awaits grounding of the construction scale rule.

## D-B13 — confiscation fine = duty owed

No fine schedule is specified in the design. Duty-at-stake is the
stated calibration, not a silent invention.

## D-B14 — leg distances run via border towns

Leg-1 = exporter town → side town registry km + side town → node site
km; leg-2 = node → side town site km + side town → importer town
registry km (0 when identical). This honors §3.1's "crossing →
Eastmarch, then domestic Eastmarch → Aldenmark City" routing without
inventing a direct node→inland-town km.

## D-B15 — border towns and site km

Border towns (stage 1) = every town of the first-registered country +
every non-capital town of later countries, with capital = towns[0]
(holds for both entries: Ironbridge first, Aldenmark City first). This
reproduces the design's candidate set (Valdris sites × Eastmarch)
without naming any town in the rule. Site km table keyed by
(country, town): Valdris Harrowfield 60, Lakeside 80, Ironbridge 140;
Aldenmark Eastmarch 20 (§9 O2 provisional values); any other border
town defaults to 60.0. Node ids embed both pair towns
(`crossing_<c1>_<c2>_<townA>_<townB>`), a trivial naming extension of
the design's `<site>` form for general pairs.

## D-B16 — exporter seller of record

Largest-capacity producing operation's company. Surplus is a
town-level capacity flow, not a per-operation stock.

## D-B17 — spread test freight is per-unit (bug fix, 2026-10-26)

The importer test compares per-unit prices, but the original
implementation added TOTAL leg freight to per-unit prices. Freight
~$30–60 per shipment against price gaps ~$7 would have rejected nearly
every trade on units alone. Fix: total leg freight (importer currency)
is divided by the candidate quantity (qty = min(surplus, shortage,
vehicle cap), computed in `_scan_one`) before entering landed_unit.
Duty-per-unit and delay-per-unit were already correct. The fix changes
no 75-day outcome: no scan cell ever reaches the spread test (see
Run_Summary.md — zero trade is structural, not a spread-math artefact),
so the fix is verified by the 17 border tests, not by a change in
trade volume.

## Design gaps found, NOT filled by invention

- **§5.3 cross-border distributor:** §5.3 names "a cross-border
  distributor [that] forms only on a measured cross-border niche, by
  the same niche scan extended across the border — §5.4", but §5.4 as
  written is scan exclusions, not a distributor rule. No
  cross-border-distributor formation rule (capital, staff, company
  creation, which town's history satisfies which condition) is
  specified anywhere in the design. S2 does not build it; inventing
  one would be scope invention. If VAL→ALD trade via a new distributor
  is wanted, that rule needs specifying first.
- **Acceptance criterion 5 (reversal) has no one-direction-empty OR
  clause**, unlike criterion 2. In the measured 75-day regime no good
  flows in either direction, so there is no flowing spread to reverse.
  See Run_Summary.md for the structural diagnosis (Aldenmark tools
  trap, company-importer rule, Valdris surplus scarcity). The criterion
  cannot be met by threshold changes or scripted flows without
  violating the task's own rules; it needs a parent decision (fix the
  tools trap, specify the cross-border distributor, or extend the
  acceptance window past Aldenmark's industrialisation).

## Red-team fixes landed (S0)

- R2: government borrowing priced per-country (`economy.py` vs
  `central_bank.py`).
- R3: settlement-bank CB/DIF attribution consults the settlement map
  (`central_bank.py`); genuinely unattributed banks keep the Valdris
  fallback, flagged in `unattributed_bank_fallbacks`.
- R7: market transfer-tax guard — pay only to existing governments;
  skipped shares recorded in `transfer_tax_skipped`, never a silent
  Valdris default.
