# Open decisions — choices made, reasons, and what stays open

1. **Credibility definition: kept the existing moving value,
   labelled as a proxy.** Credibility starts 0.60, +0.01 on a
   high-grievance coverage day, −0.005 otherwise, [0.30,
   0.95]. It measures newsworthiness (covers real stories),
   NOT verified accuracy against outcomes, because the
   engine records no per-story outcome to score against.
   Rewriting it as accuracy would have required inventing
   outcome records. Accuracy-vs-outcomes is a follow-up.
   Initial value for a new outlet: 0.60, same as before --
   a new outlet earns or loses credibility by covering, not
   by being new.
2. **Stance distance metric: sector-share affinity, floored.**
   Affinity = 0.20 + 0.80 x (share of the town's operating
   enterprises in sectors the stance faction supports);
   1.0 when the town has no operating enterprises (nothing
   contradicts the stance). Faction influences are
   country-wide, not per-town, so no per-town faction
   distribution exists to measure distance against -- the
   sector mix is the measurable reader-stance proxy.
3. **Price elasticity: chosen constant PRICE_ELASTICITY =
   10.0, stated not measured.** Price factor = 1 −
   min(0.50, 10 x sub_price / town blended wage). At a ~$2
   wage: broadcast (0.01) 0.95, online (0.04) 0.80, print
   (0.05) 0.75. Price drags readership but never vetoes it
   (floor 0.50 on the factor). Town income is the published
   blended wage (wage backbone); $2.00 fallback when
   nothing is published.
4. **Closure threshold and grace: share < 0.10 for 14
   consecutive days.** Chosen to catch genuine collapse
   without killing ordinary competition: with 2-3 outlets
   and the weight bands in this build, shares live in
   0.20-0.63, so the guard did not fire in 75 days. That
   rarity is reported, not tuned away.
5. **Per-town vs per-population-group: per-town in this
   build.** Population groups today are emergent trait
   groups, not a partition of a town's population -- there
   is no group population count to split by. Per-group
   shares are the stated follow-up once a town-population
   partition exists (the literal-countries population-group
   redesign is the natural place for it).
6. **Faction delta the day an outlet closes: no delta that
   day, existing stock decays.** The decaying capped stock
   (2%/day, cap 0.25) already fades a closed outlet's
   effect instead of cliff-dropping it. No new rule was
   needed, and none was invented.
7. **Best-outlet helper: REMOVED, not demoted.** Formation
   gating now scans operating outlets directly. The
   reporting-only ranking (ranked_outlets_for_town) is read
   by the run script/vault only; a test greps media.py to
   prove no production rule calls it and the old helper
   name appears nowhere.
8. **News filing: leader-only.** Only the largest-share
   outlet per town files inter-town news. Credibility still
   moves on coverage for every outlet, so leadership does
   not entrench itself through credibility alone.
9. **Price convergence: once per town, audience-weighted
   credibility.** Same per-outlet finding as the faction
   delta; a lone outlet keeps its old rate exactly.
10. **Stance niches for sector-less factions: unmeasurable,
    stated.** Fiscal Conservatives and Labour Alliance have
    no supported sectors in the Valdris five, so they can
    never clear the sector niche bar. Their niches need a
    different signal (influence, grievance) -- follow-up,
    not a zero scored and forgotten.
11. **Settlements: no outlets, as before.** Formation
    iterates the three backbone towns only; the settlement
    town has no media layer. Unchanged limitation.
12. **Day an outlet closes mid-loop: it keeps its day's
    share.** Shares are computed once before the outlet
    loop; a cash-distress closure mid-loop does not rewrite
    the day's split. Redistribution happens the next day.
