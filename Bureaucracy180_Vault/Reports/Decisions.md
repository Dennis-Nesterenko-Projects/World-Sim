# Decisions -- bureaucratic capacity + multi-policy bargaining (D8 step 7)

Every design §6 open decision, with the value adopted in this build and
the reason. All §6 PROPOSED values are adopted as provisional; Dennis
or the tribunal may override any of them. Items the design left without
a proposal carry the builder's choice + reason, stated, never silent.

## Capacity

- **C1 item weights: permit 1, enactment 3, package record 1 staff-day.**
  Adopted as proposed. Calibration note: a 4-entry package costs 13
  staff-days, so at capacity 2/day it takes 7 days of queue work --
  this is why queue work accumulates across days (see the partial-
  progress fix in the Run Summary), not a reason to lower the weights.
- **C2 staff cap: NO cap beyond the skilled pool and the wage bill.**
  Adopted (no cap was proposed). Staff target starts 2.0, moves at most
  1/day, hires only from free skilled labour in the government's towns.
- **C3 stagnation reversibility: time + treasury, NOT the literal
  backlog condition.** DEVIATION, stated: the design's literal wording
  ("reversible when backlog falls below daily capacity for 5 days")
  is unimplementable as written, because a stagnated authority
  processes nothing, so its backlog cannot fall. Implemented instead:
  30 days of stagnation, then recovery if treasury >= 0, else another
  30 days. Same spirit (reversible, treasury condition), workable form.
- **C4 refusal: NO refusal in this build.** Recommendation adopted:
  overload fails delay -> discretion -> stagnation only.
- **C5 backlog and legitimacy: decisions and grievance only.**
  Recommendation adopted: no direct reputation/trust cut from backlog
  (that would double-count the same delay). Stagnation itself cuts
  trust and reputation 0.05 once, as a distinct event.
- **C6 construction permits: NOT queued in this build.** Recommendation
  adopted: no authority-to-government mapping exists for construction
  permits, so queueing them would need that mapping designed first.
  Follow-up, not silently omitted.

## Bargaining

- **B1 cadence: rounds every 30 days per government, staggered by
  government order (country day 30, state 31, counties 32/33, towns
  34/35/36); breakdown cooldown 30 days (next round in 60).**
  Adopted as proposed (30-day cadence + 30-day cooldown).
- **B2 agreement threshold: weighted support > 0.** Adopted as proposed.
- **B3 loss cap: no faction's net loss may exceed 2x its largest
  single gain in the package.** Adopted as proposed. A faction with no
  gain in the package may lose nothing.
- **B4 cross-tier packages and transfers: NO in this build.**
  Recommendation adopted: single government first; no transfers of any
  kind (and no money side-payments at all in v1 -- bribes are
  corruption, not bargaining).
- **B5 emergent factions as bargainers: OPEN.** Bargainers here are the
  current five factions; emergent-faction bargaining waits on the
  population-group redesign, not invented here.
- **B6 corruption and capacity: discretion ONLY, never queue position.**
  Adopted as proposed. Backlog discretion feeds corruption FORMATION
  probability (see below); nothing buys a queue jump.
- **B7 tariff policy slot: NAMED country-level `tariff_schedule`,
  starting at 0% per D4, NEVER a bargaining candidate in this build.**
  Adopted as proposed: tariffs without a customs mechanism are
  decorative, and its bargaining and enactment arrive with the border
  core, not here.
- **B8 policy bands (build-time table, published here, tribunal to
  accept):** env_standard [0.10, 0.25, 0.40]; building_code [0.10, 0.20,
  0.30]; safety_standard_floor [0.10, 0.20, 0.30]; road_policy [0.80,
  1.00, 1.20]; sheriff_policy [0.80, 1.00, 1.20]; base_tax_rate [0.03,
  0.05, 0.07]; local_fee [0.005, 0.01, 0.02]; subsidy_threshold [0.55,
  0.65, 0.75]. Every live value today sits inside its band. Only
  ADJACENT band steps are candidates: a package moves a dial one step,
  never jumps the band.

## Builder's additional choices (stated, not in §6)

- **Staff stance scale 0.10 (BUR_STAFF_STANCE_SCALE).** One staff step
  is worth one policy-step unit in stance terms: policy deltas are
  0.10-0.20, so an unscaled staff stance (influence x share, up to
  ~0.9) would swamp every policy stance and every package would be
  "staff + one policy". The share IS the alignment; 0.10 is the scale.
- **Breakdown only on a considered cross-policy pair.** A round with
  candidates but no cross-policy pair at all (e.g. every policy locked
  in a queued package, so only staff steps remain) logs as
  `round_no_pair`, costs nothing, next round in 30 days. Charging
  approval for failing to agree a second package while the first is
  still being worked would be double punishment. (Found in the first
  75-day run: day-60/61 rounds logged breakdowns with no loser.)
- **Partial-progress queue work.** A queue item accumulates work day by
  day and executes when its remaining work hits zero. Without this, a
  13 staff-day package at capacity 2/day could NEVER execute and would
  block its whole queue forever -- found in the first 75-day run, where
  all 5 packages sat queued and institution charters starved behind
  them. Queue identity (enqueued == executed + queued) still holds;
  executed counts completions.
- **Corruption discretion cap 0.40 -> 0.50.** Backlog discretion is at
  most +0.10 on formation probability; the old 0.40 cap would have
  clipped it at the top of the range, so the cap rises to 0.50 to keep
  discretion load-bearing. Formation only; never queue position (B6).
- **Frozen-package rule.** A frozen authority signs no package
  (round_skipped_frozen, no costs); unilateral action remains available
  at enactment with doubled approval cost and no trust move (D16/O5).
- **Unilateral margin 0.05.** A single entry enacts unilaterally only
  when its weighted support clears 0.05; costs approval -0.05, trust
  -0.05, town grievance +0.02 (decaying 0.001/day, 20 days to clear).

## Per-policy candidate signals (design §2.3 table, as built)

Signals are diagnostic, not gates: every in-band step is a candidate
regardless of its signal.

| Policy | Level | Signal reported at round time | Wiring in this build |
|---|---|---|---|
| env_standard | state | Green Accord influence (live trigger) | LIVE (single-policy trigger generalised to per-policy cooldown) |
| building_code | state | denied/delayed Construction-sector routed permits, last 30 days | CONNECTED: Construction-sector permits score (building_code - 0.10) x 0.5 higher safety; default 0.10 = old formula exactly |
| safety_standard_floor | country | denied high-risk (risk >= 0.30) routed permits, last 30 days | CONNECTED: floor under every authority's safety weight (max(weight, floor)); at today's bands 0.10-0.30 vs weights >= 0.50 it never binds yet -- connected, not yet load-bearing |
| road_policy | county | approved road permits / road_base level | CONNECTED: road_factor = road_base x road_policy (cap 1.2), refreshed daily and after road approvals; bases (not effective factors) carry approvals/austerity so refresh never overwrites them |
| sheriff_policy | county | county grievance as PROXY (labelled) | CONNECTED: sheriff_factor = sheriff_base x sheriff_policy (cap 1.2). Case volume lives in the courts layer, which this layer cannot see; the proxy is stated, never faked from an unrelated count |
| base_tax_rate | country | country treasury balance | CONNECTED: country revenue = margins x base_tax_rate; total tax deducted from construction capital is the sum of per-level revenues (identical to old 0.11 at defaults) |
| local_fee | town | town treasury balance | CONNECTED: town revenue = town margins x that town's local_fee |
| subsidy_threshold | country | country grievance | CONNECTED: subsidy decision reads policies["subsidy_threshold"] instead of hardcoded 0.65 (default identical) |
| tariff_schedule | country | (none -- slot only) | UN-BARGAINABLE in this build (B7): named slot, 0%, no customs mechanism, never a candidate |
| staff_target | any | queue backlog cost (staff-days) | BARGAINABLE: dynamic alignment = share of queued-permit workforce in the faction's supported sectors; 0 with an empty queue |

## Alignment table (signs for an INCREASE; decreases flip)

Derived ONLY from existing faction fields (supported sectors, high-risk
opposition, workforce support). Fiscal Conservatives have no field
supplying a stance: 0 everywhere -- bystanders in this build, never
givers/takers, never given an invented alignment.

| Policy | Green | Industrial | Agrarian | Labour | Fiscal |
|---|---|---|---|---|---|
| env_standard | +1 | -1 | 0 | 0 | 0 |
| building_code | +1 | -1 | 0 | +1 | 0 |
| safety_standard_floor | +1 | -1 | 0 | +1 | 0 |
| road_policy | 0 | +1 | 0 | +1 | 0 |
| sheriff_policy | +1 | 0 | 0 | 0 | 0 |
| base_tax_rate | 0 | -1 | -1 | 0 | 0 |
| local_fee | 0 | -1 | -1 | 0 | 0 |
| subsidy_threshold | 0 | 0 | 0 | -1 | 0 |
| staff_target | dynamic (queued-workforce sector share) | dynamic | dynamic | dynamic | 0 |

Stance = influence x alignment x |delta| x grievance multiplier, where
the multiplier is (1 + 0.5 x mean town grievance) for env_standard,
building_code, safety_standard_floor, road_policy, subsidy_threshold,
and 1 otherwise. Staff stances additionally scale by 0.10 (see above).

## UN-BARGAINABLE list

- `tariff_schedule` ONLY (slot without a customs mechanism, B7). Every
  other policy has at least one non-zero alignment from existing faction
  fields, so no other policy needed an invented alignment or an
  un-bargainable listing. If a future policy fails this check, it must
  be listed here, never given an invented alignment.
