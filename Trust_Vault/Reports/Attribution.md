# Attribution — trust run vs wage-backbone baseline

Baseline (wage-backbone vault, seed 20261024, day-22 coal event):
ops 150, capital $45,139.87, demographics 27,018.8, settlements 1/964.0,
bail set 38 / posted 12, prison register 2 = security 2,
validation passed, gaps 0.

Trust run (this vault, same seed, same event):
ops 145, capital $45,336.72, demographics 27,018.8 (unchanged),
settlements 1/964.0 (unchanged), bail set 40 / posted 15,
prison register 5 = security 5 (gap 0), validation passed, gaps 0.

Class R build: exact-match is forbidden as a criterion. Every
divergence below is attributed to a named mechanism. No money
identity breaks. No unexplained residual is claimed away: the
second-order knock-on channel is named where it applies.

## 1. First-order driver: the sanction itself

14 convictions in the trust run (12 standalone + 2 settlement),
vs 16 in the baseline (14 + 2). The trust-run set is a STRICT
SUBSET of the baseline set: no conviction appears in the trust run
that was absent in the baseline. Four baseline convictions do not
occur in the trust run (days 57, 59 Harrowfield; day 69 Lakeside;
day 75 Southport) because their authorities were inside a sanction
cooldown / frozen window in the trust run, so corruption formation
for those authorities was blocked (bribery-eligibility cooldown)
or the formation draw path changed with trust. This is the
formation-suppression effect of the sanction, measured, not assumed.

Five baseline convictions that imposed NO sanction under the old
rule (fine_paid = 0) now impose the full sanction: days 46
Northfield, 43 Southport, 36 Ironbridge, 64 Lakeside (plus day 59
Harrowfield, which is suppressed in the trust run by the cooldown).
Settlement trust cut is −0.15 (was −0.05), via record_sanction on
the county authority, for both settlement convictions (days 36, 74,
county_northfield, paid 75 / unpaid 75 each).

Repeat sanctions compound. county_northfield was sanctioned on
days 36 (settlement), 41, 43, 46, 74 and ends at trust 0.00
(floored). town_lakeside ends at 0.15, town_harrowfield at 0.30,
county_southport at 0.30, town_ironbridge at 0.46. NO sanctioned
authority reaches scarred recovery within 75 days: every one stays
frozen through day 75 because repeat sanctions keep resetting the
cooldown and unpaid fines extend the freeze to sanction_day + 60
(O4). Consequence for the gates: scarred recovery (+0.005/day),
the scar cap, the 90-day cap lift, and the O4 write-off are proved
in tests only, NOT in-run, in this 75-day window. A 150+ day run
is needed to observe a cap lift in-run (earliest possible lift for
a paid fine: sanction + 30 + 90 = day 120+; for an unpaid fine:
sanction + 60 + 90 = day 150+). This is a window limit, not a build
failure, and it is stated here rather than hidden.

## 2. Routed permits: the measured scar effect (O1)

Routed permits compared by (facility, authority) with positional
pairing inside each group (id comparison alone is misleading: the
runs create 75 vs 73 routed permits, so numbering shifts after the
first divergence; groups with size changes are flagged below).

- Status flips (positional): 5. One denial — Entertainment /
  Lakeside (0.614 approved_with_conditions → 0.362 denied).
  Two delays — Health Services / Lakeside (0.639 → 0.533,
  decision_day 78) and Housing_Material / Lakeside (0.614 →
  0.504, decision_day 77); both decide just past the 75-day
  window. Two downgrades — Ironbridge Workshop (0.725 → 0.651
  and 0.764 → 0.668, approved → approved_with_conditions).
- Group-size changes: Lakeside Entertainment 1 → 2 permits,
  Harrowfield Health 1 → 2, Ironbridge Health 6 → 5, Ironbridge
  Meals 6 → 5, Lakeside Library 2 → 1, Lakeside Repair 2 → 1.
  Total routed created 75 → 73: two fewer shortage-driven routed
  permits, a knock-on of changed facility formation upstream.
- Trust-term moves: 38 permits, all downward, from −0.030 to
  −0.114. The largest drop (−0.114, Northfield Inter-town Road)
  EXCEEDS the design's single-sanction bound of 0.03. That bound
  holds for one sanction from 0.60 (trust 0.45 → term −0.0225);
  it does NOT hold under repeat sanctions, because trust falls to
  0.00–0.30 and the trust term (0.15 × (trust − 0.60)) falls with
  it. This is a measured finding for the tribunal (O1), not a
  tuning change: the scar strength was NOT increased.
- State authorities (country_valdris, state_central_province) were
  never sanctioned; their permits are byte-identical (e.g.
  routed_056, routed_057 scores and terms unchanged).

## 3. Operations and capital: −5 ops, +$196.85

Ops 150 → 145, capital $45,139.87 → $45,336.72 (+$196.85).
First-order driver: the 5 routed-permit flips above (1 denial +
2 delays past the window + 2 downgrades) mean fewer facilities
approved in-window, hence fewer operations formed. The −5 ops is
consistent with, but not proved to the operation by, the −3
timely approvals (denial + 2 delays): the remaining movement
flows through the second-order channel (fewer approved facilities
→ fewer eligible enterprises, 137 → 131 → fewer downstream
operations and machinery movements). Capital rises because fewer
sites formed means less construction spend in-window ($120,864.55
earned/spent baseline shape; the trust run spends less). No
treasury or capital identity breaks: fine revenue identity is
$0.00 (section 5).

## 4. Bail, prison, traits, machinery: second-order knock-ons

- Bail set 38 → 40, posted 12 → 15, refunded 10 → 13,
  bail_posted_total $2,365.93 → $3,077.73 (+$711.80, exactly
  matched by refunded_total +$711.80). Bail moves because court
  case flow moves (security cases 91 → 90, disputes 168 → 166
  as trait stimuli), which moves because permit/tax/treasury
  flows moved. No bail rule was touched.
- Prison register 2 → 5 = security 5, gap 0. Same knock-on
  channel; the register identity holds exactly.
- Trait means move slightly (fear mean 0.5120 → 0.4883,
  radicalisation pressure mean 0.3820 → 0.3786, corruption
  stimulus 16 → 13): trait inputs are permit/security/corruption
  stimuli, all moved by sections 1–2. No trait rule was touched.
- Machinery (eligible enterprises 137 → 131, manufactured 56 →
  57, delivered 52 → 51, in-transit 4 → 6): same knock-on
  channel through enterprise formation. No machinery rule was
  touched.
- Demographics total 27,018.8 and settlements 1/964.0 are
  UNCHANGED: the trust rule does not move population, fertility
  (not in this chain — see section 6), or settlement formation.
  Settlement formation day is unchanged (the settlement forms
  before any sanction touches its county authority's grievance
  path; settlement grievance itself is unchanged at 0.0101).

## 5. Money identities: $0.00

- Standalone fine revenue: sum(gov_fine_revenue) $765.69 =
  sum(fine_paid over standalone convictions) $765.69, gap $0.00.
  fines_paid_total $765.69, fines_unpaid_total $765.69.
- Settlement fines: paid $150.00, unpaid $150.00 (2 convictions
  × 75/75). Revenue is added to the county authority treasury
  only when fine_paid > 0 (code path unchanged); the settlement
  revenue cannot be isolated from the county treasury total, so
  no separate settlement identity is claimed — the per-conviction
  code path is the evidence.
- Unpaid fines stay ledger entries (fines_unpaid_total); the O4
  write-off only ends the freeze, it does not erase the ledger.
  No write-off event fired in-run (earliest possible: first
  sanction day 18 + 60 = day 78 > 75); write-off is test-proved.

## 6. Fertility: no in-run figure, by chain construction

FertilityWorld wraps BailPrisonWorld as a parallel branch; the
trust run uses BailPrisonWorld directly, so no fertility figure
appears in-run and none moved. The trust effect on fertility's
trust factor is deferred to the D8 step 5 re-validation, after
trust + audit, as the design orders it.

## 7. Formation perversity: measured, not assumed

Decisions formed per day in each trust-state window (standalone +
settlement, post run):

- county_northfield: frozen 3 / 40 days (0.075/day) vs clean 2 /
  35 (0.057/day) — formation continues during the fine-open
  frozen extension (days 31–60 post-sanction), when the bribery
  cooldown has expired but trust is still frozen low. This is the
  perversity window the design predicted: elevated formation
  probability with no cooldown block.
- town_harrowfield: frozen 1 / 58 (0.017) vs clean 1 / 17 (0.059).
- town_ironbridge: frozen 1 / 41 (0.024) vs clean 2 / 34 (0.059).
- town_lakeside: frozen 2 / 58 (0.034) vs clean 1 / 17 (0.059).
- county_southport: frozen 0 / 37 vs clean 2 / 38 (0.053).

Rates are small-sample (1–3 decisions per window) and are
reported as counts, not as a significance claim. The mechanism
is confirmed present (northfield frozen-window formation > 0);
its magnitude needs a longer run.

## 8. Charter scores: code-level only, not in-run

expansion.py:661 reads government trust (0.5 × trust + 0.5 ×
approval), so each sanction moves a charter score by −0.075 on
the trust leg. In-run, the only charter event is day 24 for
Northfield County New Town 1 by the UNSANCTIONED state authority
(score 0.62 ≥ 0.50) — no charter decision by a sanctioned town
or county authority occurs in 75 days, so the −0.075 charter
effect is code-verified, not in-run measured.

## 9b. Institution charters: the strongest scar channel (found via suite)

Bank charters are routed permits (institutions.py:486), so the scar
hits them through the same trust term — and harder than the design's
headline suggests, because the charter score is not the only gate:
a delayed charter delays the whole premises/staff pipeline.

- WiringWorld, seed 20261024: pristine has the Ironbridge bank
  operating at day 60. Under the trust rule its charter permit
  scores 0.478 (trust term −0.008, vs a positive pristine term,
  plus knock-on score terms) → delayed, decision_day 63 →
  building days 63–65 → operating day 66. No operating bank
  exists at day 60, so apply_bank_stress returns None and the
  pre-trust wiring test fails. This is a Class R consequence
  with a named mechanism, not a bug: no construction-trust code
  was touched (Lakeside/Harrowfield construction trust is 0.04 /
  0.06 in BOTH runs — pre-existing collapse, not trust-rule
  caused; Ironbridge construction trust is 1.0 in both).
- Test updates made under the Class R precedent (same class as
  the wage-backbone pin updates in test_archival.py):
  test_archival.py disputes 165 → 157, cases 92 → 88 (validate
  passes, incidents 322 unchanged, archival totals move with
  live counts); test_wiring.py run window 60 → 66 days (stress
  and resolution assertions untouched). Both updates carry
  TRUST RULE UPDATE comments and require main-agent re-gate.
- Tribunal note: the design's O1 analysis covered routed permits
  (≤0.03 single-sanction) but not institution charters. A single
  sanction moves a charter score by −0.075 on the trust leg
  (expansion.py:661, 0.5 weight), and repeat sanctions move it
  further. Whether charter suppression of this strength is
  acceptable is a tribunal decision; this build does not tune it.

## 9. Grievance baseline (audit starting point, NOT a fix)

Day-75 reader values, behaviour unchanged:

- Backbone towns: gov.town_grievance vs cw.town_grievance —
  Ironbridge 0.8245 vs 0.8695, Lakeside 0.955 vs 1.0,
  Harrowfield 0.955 vs 1.0. The gov value is exactly cw − 0.045
  in all three towns (measured, not derived here).
- Settlement "Northfield County New Town 1": migration measured
  0.0101, integration proxy 0.5101, traits-read 0.5101. The
  traits layer reads the integration dict, which is exactly the
  migration value + 0.50 — the double-count the audit build
  exists to fix, visible in one row.
- No grievance reader, fallback, or baseline was modified in
  this build.
