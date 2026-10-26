# Run Summary — Grievance-truth audit (D8 step 4)

- Run: 75 days, seed 20261024, mode population_growth, capital Ironbridge, Valdris only.
- One labelled run-scenario event only: day-22 Ironbridge coal seam thinning 300 → 100.
- Chain: BailPrisonWorld, no wrapper — the audit lives in the reader/fallback code of the existing layers.
- Operations: 145, construction investment capital: $45,336.72.
- Demographics total: 27,018.8, settlements operating: 1, settlement population 964.0.
- Bail: set 40, posted 15. Prison register 5 = security 5 (gap 0).
- Validation: passed True; gaps [] (including the new three-reader equality check).
- Standalone convictions: 12; settlement convictions: 2 (unchanged from the trust run).
- No god-mode interventions, no LLM calls, no voting, no rollback, no second country.
- Media audience choice (D8 step 5) is NOT built here. The media reader already points at GovernmentsWorld.town_grievance, the audited single truth; this run only records that.

## What changed, in one paragraph

Settlement grievance is now ONE value. Before, the migration layer measured 0.0101 at day 75 while traits read the integration proxy 0.5101 — a 0.50 false signal. Now migration measures, the security hook publishes, integration passes the hook through, and traits reads the hook. All inward readers step before the migration layer publishes the current day, so they all read the previous day's vintage (uniform one-day lag, same pattern as the wage backbone). At day 75 the operative vintage is 0.0088 through integration, traits stored, and migration prev — exact agreement — while migration current / security hook read 0.0101, which is day 76's operative vintage. The four 0.5 fallbacks (health, emergency, religion, traits) are now 0.0 with a flag; the already-0.0 fallbacks (expansion, security, corruption detection, media) are now labelled; the 0.60 trust fallback stays, labelled and firewalled from the scar.

## The 0.045, explained (not just carried)

Backbone gov grievance = cw grievance + 0.055 (tax: 0.11 × 0.5) − 0.10 (subsidy, active at day 75) + service penalty. Service penalty = max(0, (1 − road) × 0.10) + max(0, (1 − state_service) × 0.05). Road factors at day 75 are Northfield 1.2, Southport 1.0, state service factor 1.0, so the penalty is 0 in every town. Net: gov = cw − 0.045 exactly, all three towns. Ironbridge: 0.8695 − 0.045 = 0.8245. Lakeside/Harrowfield: cw clamps at 1.0, so 1.0 + 0.055 − 0.10 = 0.955 (under the cap, no clamping effect on the gov value).

## Settlement grievance over time (operative vintage)

- Day 15: no settlement yet (formation day 29).
- Day 30: 0.3298 through all three readers — formation-day spike (welfare/unplaced shares at formation), then decay.
- Day 45: 0.0413 (current 0.0430).
- Day 60: 0.0052 (current 0.0068).
- Day 75: 0.0088 (current 0.0101).

## Fallback flags at day 75 (run evidence)

Flags are sticky "fired at least once", not "firing now". In this run: Health never fired; Emergency, Religion, and Traits fired only pre-formation (before day 29 the settlement is not in the hook, so the fallback is correct there); after formation all three read the hook (verified directly: day 29+ reads equal the hook value). Expansion, Security, Corruption, Media never fired in-run. Corruption trust fallback never fired. FertilityWorld is a parallel branch, not in this chain, so its G9 flags are code-level only here.

## Trust re-measurement on the audited chain

Day-75 trust values and states are IDENTICAL to the trust builder's snapshot for all seven governments (country 0.65 clean, Northfield county 0.0 frozen, Southport county 0.3 frozen, state 0.65 clean, Harrowfield 0.3 frozen, Ironbridge 0.46 frozen, Lakeside 0.15 frozen). The audit did not move trust at all.

## Figures that moved, and why (full attribution in Attribution.md)

Full 173-key totals diff vs the trust run: exactly 11 keys differ, ALL trait means/stimulus. trait_grievance_mean 0.81115 → 0.685825: the shift × 4 towns = 0.5013, exactly the settlement's grievance drop (0.5101 → 0.0088). Fear, radicalisation, corruption index, media multiplier, rescue bonus, risk index, threshold shift move slightly through the traits formulas fed by that grievance. trait_stimulus_incidents 337 → 333: four fewer incident stimuli — emergency incident generation for the settlement town now reads the measured grievance instead of the 0.5 fallback. No backbone figure moved: ops, capital, demographics, settlements, bail, prison, trust, convictions all identical.
