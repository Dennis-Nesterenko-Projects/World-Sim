# Run Summary — Ten-year simulation (PILOT ONLY — no 3,600-day run completed)

- Attempted run: 3,600 days (10 sim years), seed 20261024, mode population_growth,
  capital Ironbridge, single country Valdris only.
- Run actually completed: 180 days (partial pilot). No 3,600-day run was completed and
  no 360-day pilot was completed, for the reason below. This is stated plainly, not hidden.
- One labelled run-scenario event only: day-22 Ironbridge coal seam thinning 300 -> 100.
- Pilot gate: seconds/day days 1-15: 0.0166; days 151-180: 2.0622;
  ratio 124.5x; gate (<= 3.0x): FAIL.
- Gate fix applied (one fix, as tasked): insurance policy/loss indexing in
  vespera/insurance.py, forward-only, no rule change, proved by an exact 75-day
  determinism diff (140 operations, capital $41,556.75, stage 4, validation clean,
  identical to the cent before and after). At 90 days step time fell 0.72 -> 0.21 s/day.
  After this one fix the gate still failed, so per the task no further fix was stacked
  here and no 3,600-day run was forced.
- Fix still needed before a full run: traveller indexing in
  vespera/individualisation.py _advance_travellers (161.1/242.6 s profiled at 180 days,
  sorting the whole traveller list per directed pair per day), with forward-archiving
  of delivered/cancelled travellers (forward pruning only, NOT rollback), then a
  re-measured pilot to 360 days and a re-checked gate.
- Day 180 (partial pilot): population 27,044.7, operations 425,
  capital $1,073,896.29, stage 4, pension $91,961.20,
  food stock 1,270.6, hunger days 688, register cases
  895, prison 21, patents expired 0,
  settlements 17, counties promoted 0.
- Threshold crossings: labour shortage day 83, debt default day 73, unemployment expiry
  day 86, ecosystem collapse day 100; patent expiry, county promotion, bank failure,
  fund exhaustion (corrected definition), academia stage 5, corporate dissolution,
  care closure, hospital turned-away, religion merge/dissolution, landlord sale all
  still-0 at day 180. Full log and ranked next-fixes plan: TenYear.md. Pilot
  measurements and gate result: Pilot.md. Day-180 snapshot: Periods/Day_180.md.
- Validation at day 180: passed=True, gaps=0.
- Caveats: partial pilot only (Autumn/Winter, first patent expiry around day 384, and
  any day-360 figure are unobserved, not zero); layer ledgers never added to backbone
  totals; compare rates/trajectories, not absolute totals, against 75-day runs;
  the insurance index change is uncommitted, left for main-agent verification.
- No LLM call, no voting, no god-mode interventions, no rollback, no second country.
