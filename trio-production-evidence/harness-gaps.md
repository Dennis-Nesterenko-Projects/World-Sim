# Harness gaps found during trio-production (for the main agent)

## 1. D7 harness has no food layer: the farm anchor is inert in it

`run_border.py --aldenmark` builds BorderCoreWorld over
TransportLegWorld (border_core.py:209). No FoodChainWorld sits
in that chain, so `food_layer_active` is never set,
`try_form_farm` is never called (construction.py:3478-3480),
and no grain stock exists. Consequences, verified live:

- The §2.1 farm anchor cannot move R1 in a D7 run. In D7, R1
  moves only via the water writer (step 2) on shipped code:
  site scaling is now food-layer-gated (§2.3 narrowing,
  2026-11-01), so it does not fire in D7 either. The
  stock-aware gate (A1) is likewise inert in D7: with no food
  layer, `_resource_supply` for grain is town potentials and
  the stock term is 0.0.
- The anchor IS acceptance-tested on FoodChainWorld runs
  (75-day attributed diffs, 360-day sustaining), where the food
  layer runs. The D7 verdict must state the anchor-inert caveat
  explicitly; claiming the anchor moved D7 would be false.
- A food-layer two-country harness (FoodChainWorld stacked with
  BorderCoreWorld, or vice versa) would be needed to
  acceptance-test the anchor end to end. Building it touches
  border_core.py / run_border.py, outside this lane's disjoint
  contract. It is NOT built here. Main-agent decision owed.

## 5. Latent crash in BorderCoreWorld._stage (found 2026-11-01)

`_stage` (border_core.py:1238) uses
`self._market()._registry()`, which returns a CompanyRegistry
(companies.py:508) with no `routes` attribute; `_form_crossing`
(border_core.py:1463) correctly uses `self._registry()`
(country registry, `routes` at country_registry.py:178). The
crash (`AttributeError: 'CompanyRegistry' object has no
attribute 'routes'`) fired on the general-scaling variant
when staging was reached (days 31-60 bound). On shipped
code staging is never reached and the run completes. The
bug is latent: ANY future change that reaches staging will
hit it. Proposed fix (one line, NOT applied — trade code
outside the contract): `_stage` should use
`self._registry()` like `_form_crossing`.

## 2. Clock grace needs a food_chain.py read (contract follow-up)

The starvation clock lives in FoodChainWorld._food_step
(food_chain.py:440-466) and reads only its own `_starved` dict.
This lane records `grace_until_day` on each opened food
processor (construction.py, _open_site: opened_day +
max(duration, 30)) and the publisher publishes it, but no live
reader exists: food_chain.py is outside the disjoint contract.
The clock half is a 3-line read in _food_step (skip the
`_starved` increment while `day < op.grace_until_day`).
Until the contract is widened, the step-4 grace gate is NOT
MET. Evidence that grace matters: 1 closure in the 75-day
step-1 diagnostic (day 73, Lakeside). The acceptance runs in
this lane carry the grace-pending caveat; if closures dominate
an acceptance failure, grace is the diagnosed cause.

## 3. Capital/subsidy guard: no actuals source for non-food sectors

Actuals-based booking exists only for grain/food
(construction.py step earned loop + companies.py actuals
branch, both keyed on `food_actual_prev`). No layer publishes
actual output for fuel/medicine/cloth/metal/lumber/furniture,
so extending actuals booking to those scaled sectors needs new
actuals publishers per sector — outside this lane. What lands
here: the publisher's capital decomposition (capital per
operation, subsidy split estimate, combined total when a
companies world is present) and the §2.7 gate checks on it.
The extension leg stays open as a follow-up; it is not
claimed as done.

## 4. Completed-site stall history is not retained

`_open_site` deletes the CSite, including its `stall_reasons`
history. The publisher reports waits for open sites only, plus
the `sites_stalled_days` counter. Per-site wait distributions
for completed sites cannot be recovered from live state.
Stated limitation of the step-1 diagnostic, not a behaviour
change: retaining site history is a separate (checkpoint-size)
decision.
