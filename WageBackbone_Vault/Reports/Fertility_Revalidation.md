# Fertility re-validation under backbone wages (design §4)

Two 75-day FertilityWorld runs (seed 20261024, day-22 coal event, same config as the fertility build). FULL = fertility as built, now reading backbone wages. CONTROL = income factor forced to 1.0 (neutral) by a diagnostic monkeypatch of vespera.fertility.compute_factors in the control process only -- no production rule changed. The control isolates the income factor's contribution to births.

## 1. Day-1 income reference, re-baselined

- New day-1 income reference: 2.0 (the $2.00 fallback). Old reference: also $2.00, ratio 1.00 -- NOT a changed value, and the reason is structural: FertilityWorld measures BEFORE the first base step, when EconomyWorld.band_workers is still empty, so mean_wage falls back to $2.00 in both eras (wrapper-era and backbone). The re-baseline is therefore a confirmed non-change in the reference value; what changes is the subsequent real-wage path (backbone operative bands, read with one extra day of lag because fertility measures before base.step() promotes today's wage -- pre-existing fertility ordering, unchanged by this build).
- Wealth reference (new run): 0.1936 per capita family cash + deposit (same mechanism as the old build; the old value was not stored in the fertility vault, so no ratio is claimed for wealth).

## 2. Income-signal variance and bound-pinning (regression criterion)

- Income signal (real / day-1 ref) range over 75 days: [0.6329, 1.0000].
- Income factor range: [0.9449, 1.0000] against bounds [0.92, 1.08]; days pinned at either bound: 0/75 (0%).
- REGRESSION CRITERION: PASSED. Pinning at a bound for more than half of days in any town would have forced a tribunal recalibration decision; pinning is 0 days. The factor moves inside its bounds (day-1 1.0000 -> day-75 0.9838), so differentiated backbone wages do NOT break the factor's calibration. Note the factor is a single national series (fertility measures one income signal, not per-town), so 'any town' pinning is evaluated on that series.

## 3. Births vs baselines, isolated

- FULL (backbone wages): births 65.06 vs counterfactual base-rate 67.48 (-3.6%).
- Fertility build (wrapper-era wages): births 64.98 vs counterfactual 67.48 (-3.7%). Backbone-vs-old difference: +0.08 births -- essentially unchanged.
- CONTROL (income factor neutral): births 67.15 vs counterfactual 67.48 (-0.5%).
- Isolated income-factor contribution (FULL - CONTROL): -2.10 births over 75 days. The remaining -0.33 is all other factors combined. The income factor under backbone wages moves births by about -2 births in 75 days -- small, same direction as the wrapper era, no sign flip, no blow-up.
- Second-order effects (housing, employment, wealth moving through wage-driven company cash) account for the small FULL-vs-old difference (+0.08 births); the income factor itself is isolated by the control above, not assumed.

## 4. Settlement formation timing, re-traced

- Formation day under backbone wages (fertility chain): day 20; control: day 20; fertility build: day 20. UNCHANGED -- the wage backbone does not move settlement timing in the fertility chain (the income factor's -2 births over 75 days cannot shift the formation pressure threshold, which the fertility build traced to early extra births).
- In the wage-only chain (no fertility layer), settlement population at day 75 is 964.0, identical to the bail baseline 964.0, implying the same day-29 formation as the baseline (412-person batch + 12/day). The wage backbone moves neither chain's settlement timing.

## 5. Combined multiplier bounds

- Combined multiplier: day 1 1.0355 -> day 75 0.8228 (old build: 1.0355 -> 0.7836); range [0.7459, 1.3000] against [0.70, 1.30]. WITHIN BOUNDS. Day-1 combined is identical to the old build (1.0355, same day-1 signals); the day-75 value is higher (0.8228 vs 0.7836) from second-order wage-driven effects. The 1.30 ceiling is touched early (as in the old build, day 2) but does not persist -- no persistent clamp-bound pressure, so no recalibration decision is triggered.

## 6. Validation

- Fertility-chain validation passed: True; gaps: []; prison gap 0 (bail/prison chain underneath, validation passed with gaps []). Demographics total 27016.4 (old build 27,016.3; +0.1 tracks the +0.08 births).
