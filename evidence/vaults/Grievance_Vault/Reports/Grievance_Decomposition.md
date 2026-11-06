# Grievance decomposition and audit notes (design §2.2, G0/G10/G11, §5)

## G0 — backbone grievance decomposition, day 75

Formula: cw = min(1, food_share × 0.5 + displaced_share × 0.3 + 0.10 constant
+ applicant_grievance(max per town) × 0.2 + grid_shortfall_share × 0.3);
gov = cw + 0.055 tax − 0.10 subsidy (active) + road/service penalty (0 at day 75).

| Town | food ×0.5 | disp ×0.3 | const | applic ×0.2 | grid ×0.3 | cw | gov |
|---|---|---|---|---|---|---|---|
| Ironbridge | 0.4867 | 0.0020 | 0.10 | 0.0382 | 0.2426 | 0.8695 | 0.8245 |
| Lakeside | 0.4829 | 0.0027 | 0.10 | 0.1735 | 0.3000 | 1.0 (clamped) | 0.955 |
| Harrowfield | 0.4666 | 0.0029 | 0.10 | 0.1761 | 0.2679 | 1.0 (clamped) | 0.955 |

Saturation, stated plainly (not fixed by this audit): food stock is 0.0, so
food alone contributes ~0.47–0.49, plus the 0.10 constant and 0.055 tax, so
backbone grievance sits at 0.82–0.96 from day 1. Every threshold reader is
therefore permanently on in this chain: media news ≥ 0.50, traits
radicalisation gain > 0.50, security crackdown > 0.85 (Lakeside/Harrowfield
gov 0.955 exceed it). Media audience choice (D8 step 5) must calibrate on
this saturated distribution as-is; any threshold move is a media-build
decision with this table as evidence, not an audit re-tune (open decision O7).

## G10 — housing grievance: known unwired component, NOT wired in

housing.py writes housing_grievance_by_town (burden − 0.30, unhoused +0.10,
condition shortfall below 0.60) and no layer reads it. This audit does NOT
wire it into town_grievance: that would change the backbone formula's
calibration inside an audit build, which §2.4 forbids. The housing-consequence
build (Phase 1) decides whether it feeds town_grievance or stays local.

## G11 — media spread feedback loop, documented

Media spread writes into the same stock town_grievance reads: a delivered news
signal adds min(0.30, grievance × 0.20) to the destination town's
applicant_grievance entry (taking max with the old value) and adds add × 0.5
to resentment; applicant entries decay ×0.90/day; town_grievance takes only
×0.2 of the per-town max. Loop gain: at most 0.30 × 0.2 = 0.06 added to a
town's grievance from one spread event, decaying 10%/day — bounded, cannot
run away, but it IS a loop: media's own spread term feeds its own next
home-grievance read. Run evidence: 362 spread events, 65.9333 points applied
over 75 days. Media audience choice must calibrate knowing its input is
partly its own output.

## G2 gap (O6) — settlement formula coverage

The migration measured formula covers welfare, unplaced, utility, service —
but not food, displaced, or applicant grievance, which the backbone formula
covers. Whether settlement grievance should gain those components is open
decision O6 (a formula extension for the audit's successor, not smuggled
into this audit). Consequence: settlements read systematically lower than
backbone towns for structural, not measured, reasons (day-75 settlement
0.0088–0.0101 vs backbone 0.82–0.96). That gap is real and is reported here,
not explained away.

## Design §5 decisions: choices made in this build

- O8 (fallback value): 0.0 with a flag, as recommended. The flag is
  non-negotiable in either reading and is implemented everywhere (per-layer
  grievance_fallback_used + grievance_fallback_towns; integration uses a
  per-town dict). The demographic panel's dissent (0.5 as neutral prior in
  standalone tests) is preserved in the design doc; the value change stands
  because 0.5 sits exactly on the traits (> 0.50) and media (≥ 0.50) thresholds.
- O9 (trust fallback firewall): 0.60 stays, labelled (trust_fallback_used),
  and the function is read-only — it never writes a Government.trust field
  and a missing government acquires no scar record (pinned by test).
- O10 (validation site): migration validate, as recommended — it owns the
  measured value, and it runs in the BailPrisonWorld chain validate path
  (base.validate propagates up). The check is skipped, not gapped, when a
  reader layer is absent (standalone migration tests).
- O6 (settlement formula extension): LEFT OPEN, as above — not decided here.
- O7 (saturation): reported, not decided — decomposition table above is the
  evidence for the tribunal/Dennis.
- Fallback-flag mechanism (task brief): per-layer boolean + town list (and
  per-town dict for integration). A test asserting fallback behaviour must
  assert the flag, not just the value, so measured 0.0 and fallback 0.0 are
  distinguishable.
- Settlement grievance feeding other readers: settlement measured value now
  feeds health, emergency, religion (via the security hook — added in this
  build beyond the design's G3 rows, because §2.1's single-truth principle
  requires every settlement reader to read the measured value, and those
  three layers could previously only fall back for settlements), traits,
  security, migration's own corruption detection (unchanged, already measured),
  and integration (pass-through). Expansion's settlement formation gate
  reads backbone towns only and is unchanged.
- One-day lag (design deviation, stated): the design's §2.3 step 1 says
  integration becomes a pass-through of the migration dict, but the migration
  layer is outward of integration and unreachable via _find_obj, and it
  publishes after base.step(). The pass-through therefore reads the security
  hook, which holds the previous day's vintage at integration step time.
  The three-reader equality check is defined on that operative vintage
  (migration prev), not on the day-end current value — comparing against
  current would false-fail whenever the value moved overnight. This is the
  same uniform-lag pattern as the wage backbone, and it is the only
  vintage-consistent reading available without restructuring the chain.
