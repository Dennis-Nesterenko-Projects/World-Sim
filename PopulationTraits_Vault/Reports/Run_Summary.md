# Run Summary -- Population trait tracking

- Run: 75 days, seed 20261024, mode population_growth, capital Ironbridge, single country Valdris only.
- One labelled run-scenario event only: day-22 Ironbridge coal seam thinning 300 -> 100.  No god-mode interventions were re-applied in this run.
- No specific entity's trait value, group formation, or outcome was scripted for a specific day.

## Backbone end state (for the old-vs-new comparison)

- Operations: 142, construction investment capital $41,408.82, academia stage 4 (graduates 160).
- Settlements operating: 1, settlement population 964.0, migrants total 964.0, candidate in progress 0, counties promoted 0.
- Demographics total: 27018.8; expansion-ledger total: 27000.0 (must be 27,000, separate ledger, never summed with demographics).
- Capital fund: $6,500.00 (staff 12).

## Trait end state (town means)

- Competence mean 0.5648 (max 0.6535), learning mean 0.4237, reactivity mean 0.4195, fear mean 0.4692, radicalisation mean 0.3961 (max 0.5551).
- Trait groups: 2, group radicalisation mean 0.5785, max 0.5785.
- Modifiers (next-day values): threshold shift mean -0.0679, media multiplier mean 1.3395, rescue bonus mean 0.0679.

## Honest caveats

- Trait modifiers CHANGE responses, so backbone totals WILL differ from the pre-trait TownsCapitalWorld baselines (settlements 1, settlement population 964.0, demographics 27,018.84, capital fund $6,500.00, expansion population 27,000.0).  Those differences are a RULE CHANGE (new baselines), not a regression and not a determinism failure; the exact old-vs-new numbers are in the main agent's verification, not smoothed over here.
- M1 bites only in Ironbridge in-run (only the Ironbridge parent forms emergent groups); M2 only in the three backbone towns (media companies only there); settlement trait shifts/multipliers are stored but latent in this run.
- L1/L2 are ledger-only indices, labelled as such, not writes into wrapped layers.
- New settlement traits start at 0 and learn from the local environment; migrants' trait state is not carried per migrant (aggregate migration).
- Environment scarcity, religion attendance, and traveller/landlord stimuli are NOT wired (see Traits.md).
- Validation: passed: True; gaps: 0
- No LLM call, no voting, no god-mode interventions in this run, no rollback, no second country, no hardcoded ethnic identities, no operator-set trait dial.
