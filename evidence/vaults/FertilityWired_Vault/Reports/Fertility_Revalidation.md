# Fertility re-validation on the food chain (D8 step 11a)

Protocol (same as FertilityReval_Vault, D8 step 5): 75 days, seed
20261024, day-22 coal event.  FULL = fertility as built, stacked on
FoodChainWorld.  CONTROL = food factor forced to 1.0 by a diagnostic
monkeypatch of `vespera.fertility.compute_factors` in the control
run only; no production rule changed.  Counterfactual = births at
the base rate (births_today / combined, accumulated by FertilityWorld).

| Figure | FULL | CONTROL (food neutral) | Counterfactual |
|---|---|---|---|
| Births, 75 days | 55.16 | 58.27 | 67.48 |
| Food factor, day 75 | 0.85 | 1.0 (forced) | -- |
| Food factor range | 0.85 - 1.15 | -- | -- |
| Days pinned at 0.85 floor | 63 | -- | -- |
| Food signal (insecurity), day 75 | 1.0 | -- | -- |
| Combined multiplier, day 75 | 0.7 | -- | -- |
| Validation | True / [] | True / [] | -- |

## Reading

- The food factor unpins from its 0.85 floor exactly when real
  stock cover grows: floor days should fall from 75/75 (the old
  stock-0 world, where insecurity sat at 1.0) toward the days the
  seed stock covers, then move with production.
- Isolated food contribution = FULL births - CONTROL births.
  Negative here means food is still a net drag at day 75: the
  factor spent the seed-cover days at the 1.15 ceiling, then
  re-pinned at the 0.85 floor once the seed drained and
  production stayed tiny.
- If FULL births exceed the counterfactual, food is boosting
  fertility above the base rate (stock cover above ~1 day in the
  insecurity scale); if below, food is still a drag.
- Pinned-era reference (trust-plus-grievance chain, D8 step 5):
  FULL 64.05, CONTROL 66.12, counterfactual 67.48.  The food-chain
  chain differs (delivered-supply grievance, farm RNG draws, live
  food factor), so the comparison is directional, not exact: both
  FULL and CONTROL births sit lower on the food chain, and the
  counterfactual matches exactly (67.48), which is a consistency
  signal for the base-rate computation across chains.
