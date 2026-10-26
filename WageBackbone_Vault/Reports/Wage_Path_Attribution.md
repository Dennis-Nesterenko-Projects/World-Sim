# Wage-path attribution: wrapper era vs backbone (design §7.1)

Rule: ported VERBATIM (same constants, same target, same 1%/day cap,
same rounding -- proved by the pure-function tests in
test_wage_clearing.py, which now test the re-exported rule from
wage_service). No rule constant moved. Every path difference below
is therefore attributed to the backbone move (layers now reading
the wage), never to a rule change.

## Bands (national, one clearing rule)

| Band | Wrapper era start -> end (min, max) | Backbone start -> end (min, max) | Difference at end |
| --- | --- | --- | --- |
| Unskilled | $1.4850 -> $1.5124 (1.3432, 1.5124) | $1.5000 -> $1.5152 (1.3432, 1.5152) | +$0.0028 |
| Skilled | $2.4750 -> $2.6542 (2.2296, 2.6542) | $2.5000 -> $2.6675 (2.2296, 2.6675) | +$0.0133 |
| Professional | $3.9600 -> $4.2467 (3.5674, 4.2467) | $4.0000 -> $4.2680 (3.5674, 4.2680) | +$0.0213 |

Note on the start values: the wrapper history records the wage SET
after each day's step, so its day-1 entry ($1.4850) is the backbone's
day-2 operative wage. The backbone day-1 operative is the base band
($1.50/$2.50/$4.00); its day-2 operative ($1.4850/$2.4750/$3.9600)
matches the wrapper's day-1 entry exactly. The minima are IDENTICAL
in both eras (unskilled $1.3432, skilled $2.2296, professional
$3.5674): the early path, when the signal is slack-dominated, is
unchanged by the backbone move.

## Free shares (the signal)

| Signal | Wrapper era start -> end | Backbone start -> end | Difference at end |
| --- | --- | --- | --- |
| Free skilled | 0.9755 -> 0.6472 | 0.9755 -> 0.6270 | -0.0202 (tighter) |
| Free lab | 0.9700 -> 0.7362 | 0.9700 -> 0.7248 | -0.0114 (tighter) |

Mechanism for the end differences: layers now pay clearing wages,
so company cash, profit, and tax move (company wages total
$87,948.68 in the backbone run; flat-wage era company wage bills
were $2.00 x staff by construction), formation changes (ops 150 vs
136), employment rises, and the pools tighten slightly more. The
tighter signal then lifts end wages slightly above the wrapper
path. This is the feedback loop the backbone build exists to
create, not a discrepancy: the rule is identical, the economy it
prices is now wage-sensitive.

## Economy wage bill (reporting aggregate, never added to company bills)

- Backbone: wage-bill total $142,766.59 vs flat-bill $157,774.49
  (diff -$15,007.90, -9.5%).
- Wrapper era: $135,087.21 vs flat $150,538.76 (diff -$15,451.55,
  -10.3%).
- The flat bills differ ($157,774 vs $150,538) because employment
  is higher in the backbone run (ops 150 vs 136; employed_total
  3,195.49). The diff RATIO is close (-9.5% vs -10.3%); the level
  difference is employment, not wage-rule, driven.

## Backbone figures vs flat-wage bail baseline (136 ops, $44,469.96, 27,018.8, 1/964.0, bail 39/14, prison 3 = 3)

- Operations 150 (+14): formation-led. Capital $45,139.87 (+$669.91,
  +1.5%); capital per operation $300.93 vs $327.72 (-8.2%): more,
  smaller operations under clearing wages. (Per-operation
  formation-wage decomposition is not recoverable post-hoc:
  formation-day wages are not stored per operation.)
- Demographics 27,018.8 (unchanged); settlements 1 / 964.0
  (unchanged, same day-29 formation as the baseline).
- Bail: set 38 (vs 39), posted 12 (vs 14 baseline, EQUAL to the
  wrapper era's 12). The wage-driven bail move reproduces: the
  self-post limit (90 x mean band wage) now moves on the backbone
  wage instead of the wrapper's post-step write, with the same
  mechanism and the same posted count as the wrapper era.
  Escrow reconciles exactly (posted - refunded - forfeited - held
  = 0; held -$0.00 float dust).
- Prison register 2 = security 2 (gap 0). Baseline was 3 = 3; the
  count difference is a knock-on of the changed economy (fewer
  cases reaching prison in this run), not a register break: the
  identity holds exactly.
- Settlement media: none formed in 75 days, same as the baseline.
  The viability gate now prices wages at the published blended
  wage (mean fallback for settlements without a published wage --
  in this run settlements DO get a published blended wage via
  places(), skill-weighted, so the fallback did not bind). A rising
  wage makes settlement media formation harder by construction;
  no formation occurred in either era, so no formation change is
  claimed or hidden.
- Town wage dispersion day 75 (operative blended): Ironbridge
  $2.0229, Lakeside $2.0751, Harrowfield $2.1226, settlement
  $2.1595 (mean $2.0950, spread $0.1366). Dispersion is a measured
  outcome (skill-rich towns pay more), reported per the social
  panel, not a hidden side effect.

## Pool coverage for the staff-conversion build (D8 step 9 input)

No single backbone-employed-vs-total-staff fraction is reported,
because it would double-count: staff lives in different objects
that overlap (a service company's staff IS its business staff; a
construction company's workforce IS its operation workforce; the
companies registry comp.staff is 0 for kinds whose workforce lives
on the source object). Per-layer totals at day 75, each on its own
definition:

- Backbone operation workforce (sum op.workforce, 150 ops): 2,279.4.
- Economy employed_by_town total: 3,195.5 (Ironbridge 1,811.8,
  Lakeside 694.6, Harrowfield 575.0, settlement estimate 114.1).
  This is ledger employment + the settlement estimate, not a staff
  roster.
- Services operating business staff (biz.staff): 227.0.
- Courts operating staff (court.staff): 18.0.
- Trades operating instructors (school.instructors): 16.0.
- Companies-registry operating staff by kind (comp.staff only;
  0 for construction/service/settlement-enterprise kinds whose
  workforce lives on the source object): accommodation 15.0 (3),
  insurance 15.0 (3), media 30.0 (6), property_management 15.0 (3),
  real_estate_broker 2.0 (1), telecom 15.0 (3), transport 20.0 (3),
  utility water/sewage/garbage 15.0 each (3 each), waste_hauling
  18.0 (6), housing 0.0 (3), construction 0.0 (149),
  distributor 0.0 (3), generator 0.0 (10), lantern 0.0 (9),
  service 0.0 (29), settlement_enterprise 0.0 (3).
- The staff-conversion build must first unify staff identity
  (one staff record per worker, owned somewhere) before any
  coverage fraction is meaningful. That unification is its work,
  not a number this build can honestly print.
