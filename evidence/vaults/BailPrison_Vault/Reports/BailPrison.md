# Bail + prison fix -- design, rules, and what was NOT built

Full design is in the header of vespera/bail_prison.py; the prison fix is a single branch change in vespera/security_forces.py _advance_oversight.

## Bail decisions

- Setter: operating court in town if one operates (backbone or settlement via the security _operating_court hook), else the police force as arresting authority.
- Amount: petty $150 / white-collar $750 base x (1 + md5 flight risk in [0,1)), capped $2,000.  Flight risk is a deterministic proxy draw, not a measured history, because security cases carry no accused identity or prior-record field.
- Self-post limit: 90 x mean economy wage band ($240 with the $1.50/$2.50/$4.00 bands, $180 fallback).  A wealth proxy, not a named person's cash: deducting from a named family book would break family reconciliation, and security cases have no accused cash field.
- Bondsman: forms only with an operating court + >=10 bail set in town in the last 30 days; seed $500, fee 10% non-refundable, posts only when cash covers the amount, closes when cash < $0 (escrow segregated, so closure never strands a posted bail).
- Resolution: verdict (prison/acquitted) = trial appearance; refund unless the 10% post-verdict compliance draw fails (forfeited, verdict unchanged); dismissal/closure = refund; unposted at resolution = expired, no cash movement.
- Court date / release: a posted case in stage court counts released days with court_day = first court day; an unposted case in stage court counts remanded days.  Bail does not release anyone from prison (prison follows conviction, after bail resolves).

## Prison fix proof

- Pre-fix 360-day diagnostic (MigrationSettlementWorld, seed 20261024, day-22 coal only): day 75 register 3 = security 3, day 180 17 = 17, day 360 register 15 vs security 18, gap 3.  Case-level: 13 oversight bribe flips total (court 3, arrested 2, investigation 5, prison 3 at day-start; exactly 3 flips with sentence > 0 and release_day rewritten to the flip day), and admissions - releases - live prison cases = 3.  So the gap is exactly the prison flips, to the last case.
- Fix: in _advance_oversight, when the flipped target's stage was prison before the flip, increment that town's prison releases by 1 (same town-lookup as the release path in _advance_cases).  Arrested/court flips add no release (never admitted).
- Post-fix 360-day diagnostic, same setup: day 75 3 = 3, day 180 17 = 17, day 360 15 = 15, releases 483 -> 486 (+3), validate True, gaps [].  No residual.

## What was NOT built, stated plainly

- No named accused, no family-book deduction, no backbone cash movement, no pre-trial detention facility, no bail schedule by statute, no probation/parole.
- No bail for courts-only civil disputes (never arrested, so never in the arrest pipeline bail attaches to).
- No media people-choice gap (recorded after bail in MEMORY.md, not in this package) and none of the 12 logic-check audit gaps (analysis only, not built) -- those are queued after this package, not started here.
