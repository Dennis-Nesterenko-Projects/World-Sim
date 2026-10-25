# Population trait tracking -- design, rules, and what is real vs ledger-only

Tracking-first, NOT operator control.  No trait can be set by an operator; traits move only from stimuli the wrapped sim produces, plus decay / learning toward the local environment.  Full design is in the header of vespera/population_traits.py; this report states the same rules in run form.

## Traits (all [0, 1], per town and per group)

- Competence (derived, NOT innate): EMA, rate 0.10/day, toward 0.60 x education skill index + 0.25 x innovation productivity excess (productivity 1.00-1.20 rescaled to 0-1) + 0.15 x cumulative graduates injected per resident (integration layer, capped at 1).  Learns when the environment improves, decays toward the target when it worsens.
- Learning capacity (intelligence analogue, derived, NOT a fixed innate score): EMA, rate 0.05/day, toward 0.40 x skill index + 0.40 x productivity excess + 0.20 x competence.
- Reactivity (impulsivity analogue, derived from shock VOLUME, NOT a preset personality label): reactivity = reactivity x 0.92 + 0.08 x shock, where shock = clamp((new incidents + new disputes + new security cases + 2 x hunger day + permit denials + 2 x corruption decisions) / 10, 0, 1).  Presence-only counting would saturate, since those events fire almost daily in a backbone town.
- Fear (population index, DISTINCT from Authority precedent_fear = 0.40, a permit-saturation weight): fear = clamp(fear x 0.90 + gain - relief, 0, 1); gain capped at 0.10/day: +0.01 per new emergency incident, +0.03 per new health death, +0.015 per new security case, +0.01 per new court dispute, +0.04 per hunger day, +0.01 per permit denial, +0.01 per corruption decision, +0.02 if any deployment that day; relief: -0.10 on the day a subsidy TURNS ON (not every day it stays on, or a standing subsidy would drive fear to zero regardless of shocks), -0.005 per permit approval, -0.05 demand concession day.
- Radicalisation pressure (continuous, DISTINCT from the old threshold RadicalGroup outcome in standalone security.py, which is NOT resurrected): rad = clamp(rad x 0.97 + 0.02 x max(0, grievance - 0.50) + 0.01 x fear + 0.005 x reactivity + 0.01 x corruption decisions + 0.005 x new disputes + 0.05 displacement + 0.03 refusal - relief, 0, 1); relief: -0.05 concession, -0.05 on subsidy turn-on, -0.005 per permit approval.
- Grievance / resentment / cohesion / trust / approval / loyalty / credibility / legitimacy / faction influence are EXISTING state, read as inputs, never duplicated or overwritten by this layer.

## Stimuli wired (all deltas of running counters, O(towns) per day)

- Permit approval/denial: construction running counter (final decisions only).
- Demand concede/negotiate/refuse/replacement: UnifiedWorld.conflict action/stage change.
- Tax/subsidy/policy: GovernmentsWorld subsidy_active and _policy_changed flags.
- Police/military: new live security cases per town (live-id delta, bounded by archival) plus global deployments/oversight deltas.
- Court: new live disputes per town (live-id delta, bounded by archival).
- Emergency: incidents_by_town delta (live + archived counts).
- Disease: health outbreak cases/deaths per town delta.
- Shortage/hunger: food layer hunger_days delta per town.
- Media/faction: operating outlet in town AND global faction influence rose that day.
- Corruption: corruption running counter per town delta.
- NOT wired (stated, not filled): environment scarcity/pollution multipliers (no reader outside environment.py), religion event attendance, individual traveller/landlord events (aggregate pools, no per-town counter).

## Modifiers -- what is a REAL WRITE and what is ledger-only

- M1 group formation (REAL WRITE, next day): EmergentGroupEngine threshold_shift_by_town = clamp(-0.10 x fear - 0.05 x reactivity, -0.10, 0). In the current backbone only the Ironbridge parent forms emergent groups, so only Ironbridge's shift bites in-run; other towns' shifts are stored and proved in unit tests but latent in this run.
- M2 media faction influence (REAL WRITE, next day): MediaWorld faction_delta_multiplier_by_town = clamp(1 + 0.50 x fear + 0.25 x reactivity, 1.0, 1.75).  Media companies exist only in the three backbone towns in-run, so settlement multipliers are latent.
- M3 emergency rescue risk (REAL WRITE, next day): EmergencyWorld rescue_risk_bonus_by_town = clamp(0.10 x fear + 0.05 x reactivity, 0, 0.15), added to the rescue probability (base 0.10 + grievance x 0.10, clamped [0, 1]).
- L1 risk index (LEDGER-ONLY): clamp(1 + 0.20 x fear + 0.10 x reactivity, 1, 1.30). NOT written into emergency/health, which already read grievance.
- L2 corruption index (LEDGER-ONLY): clamp((0.03 + 0.04 x grievance) + 0.10 x radicalisation + 0.05 x fear, 0.03, 0.60).  NOT fed back into corruption generation in this milestone (that generation already reads grievance; feeding radicalisation back as well needs a separate calibration decision).
- All three real modifiers are guarded in their home modules: with no trait layer attached (the default), behaviour is exactly the old rule.  Modifiers are computed from traits at the end of day N-1 and applied to day N (one-day lag, explicit).

## Per-group traits

Group fear / reactivity / competence / learning = its town's values; group radicalisation = clamp(town pressure + 0.50 x (effective grievance - 0.50), 0, 1). A derivation, not a second stimulus stock.

## Performance

Per day: O(towns) trait updates + O(live cases + live disputes) live-id deltas + O(schools + outbreaks + media companies) small dict scans that the wrapped layers' own totals() already perform.  Trait totals are running sums over the towns dict.  No per-day full-history scan, no new ever-growing list scanned per group per day.

## End-of-run trait state (per town)

- Harrowfield: competence 0.6535, learning 0.5491, reactivity 0.4723, fear 0.4029, radicalisation 0.4782, grievance 0.9550, risk index 1.1278, corruption index 0.1362, threshold shift -0.0639, media x1.3195, rescue bonus 0.0639
- Ironbridge: competence 0.5613, learning 0.4472, reactivity 0.5504, fear 0.6749, radicalisation 0.3982, grievance 0.8355, risk index 1.1900, corruption index 0.1370, threshold shift -0.0950, media x1.4750, rescue bonus 0.0950
- Lakeside: competence 0.5860, learning 0.4597, reactivity 0.4572, fear 0.4021, radicalisation 0.5008, grievance 0.9550, risk index 1.1261, corruption index 0.1384, threshold shift -0.0631, media x1.3154, rescue bonus 0.0631
- Northfield County New Town 1: competence 0.4584, learning 0.2387, reactivity 0.1776, fear 0.2025, radicalisation 0.1433, grievance 0.7123, risk index 1.0583, corruption index 0.0829, threshold shift -0.0291, media x1.1457, rescue bonus 0.0291

## End-of-run trait state (per group)

- Assembly Labourers — Quota Push, Shortage — Ironbridge (Ironbridge): effective grievance 0.9000, cohesion 0.8500, fear 0.6749, reactivity 0.5504, radicalisation 0.5982
- Assembly Labourers (Ironbridge): effective grievance 0.9000, cohesion 0.8500, fear 0.6749, reactivity 0.5504, radicalisation 0.5982

## Cumulative stimuli (all towns)

- corruption: 16
- disputes: 157
- health_deaths: 0
- hunger_days: 41
- incidents: 336
- permit_approved: 185
- permit_denied: 328
- security_cases: 89

## First crossings

- Day 22: SCRIPTED RUN SCENARIO (labelled, not an LLM decision): Ironbridge coal potential 300 -> 100/day. No closure is scripted; closures follow from the starvation rule.
- Day 34: fear >= 0.50 in Lakeside (fear 0.51)
- Day 46: fear >= 0.50 in Ironbridge (fear 0.50)
- Day 51: fear >= 0.50 in Harrowfield (fear 0.51)
- Day 59: radicalisation pressure >= 0.50 in Harrowfield (0.50)
- Day 65: radicalisation pressure >= 0.50 in Lakeside (0.50)
