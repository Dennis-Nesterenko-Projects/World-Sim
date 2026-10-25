# Ten-year simulation — PILOT-ONLY PLANNING DOCUMENT (no 3,600-day run completed)

This document is PLANNING ONLY. No 3,600-day run was completed: the pilot gate failed
(see Pilot.md), so the figures below are a 180-day partial pilot plus 75-day baselines,
not 10-year findings. Nothing in this document is a build; every ranked item states
build vs tests-only proof vs boundary to state, and its order relative to heavy machinery
(already authorised and queued).

- Attempted run: 3,600 days (10 sim years, year = 360 days), seed 20261024, mode
  population_growth, capital Ironbridge, single country Valdris only.
- Actually completed: 180 days (partial pilot). One labelled event only: day-22 Ironbridge
  coal seam thinning 300 -> 100.
- Validation at day 180: passed=True, gaps=0.

## Partial trajectory (same run, step + snapshot)

| Day | Population | Operations | Capital | Stage | Settlements | Pension balance | Food stock |
|---|---|---|---|---|---|---|---|
| 30 | 27,007.6 | 12 | $11,896.79 | 1 | 1 | (not recorded) | (not recorded) |
| 60 | 27,015.1 | 37 | $48,357.78 | 3 | 4 | (not recorded) | (not recorded) |
| 90 | 27,022.6 | 229 | $81,230.02 | 4 | 7 | (not recorded) | (not recorded) |
| 120 | 27,030.0 | 307 | $279,699.65 | 4 | 11 | (not recorded) | (not recorded) |
| 150 | 27,037.4 | 375 | $634,939.36 | 4 | 14 | (not recorded) | (not recorded) |
| 180 | 27,044.7 | 425 | $1,073,896.29 | 4 | 17 | $91,961.20 | 1,270.6 |

Compare RATES and trajectories, not absolute totals, against 75-day baselines
(140 operations, $44,059.00 in missing-gaps / $41,556.75 in towns, stage 4, graduates 160;
population 27,019; pension $52,258.52; food stock 9,489.1, hunger days 58).

## Threshold crossings (day, or still-0 at day 180)

- First labour shortage: day 83. Shortage 4,117.0 at day 180,
  shortage days 1,089.0 cumulative.
- First unemployment expiry: day 86. Expired cumulative 854.0, active 0.0 at day 180.
- First ecosystem collapse: day 100. Collapsed count 3 at day 180 (town/type not recorded
  in the snapshot — a snapshot gap, not filled).
- First government debt default: day 73. Defaults total 1, debt owed $0.12 at day 180.
- First patent expiry: still-0 (360-day term; first expiry expected around day 384).
- First county promotion: still-0 (threshold unchanged 2,000; settlements total 4,050.0
  across 17 towns, average 238 — no settlement is close).
- First bank failure/resolution: still-0. First corporate dissolution: still-0.
  First care closure: still-0. First hospital turned-away: still-0.
  First religion merge/dissolution: still-0 (768 orgs, 760 splits).
  First pop landlord sale: still-0. First academia stage 5: still-0 (stage 4 since day 90).
- First fund exhaustion: still-0 under the corrected definition (balance < $0).
  The original <= $0 definition falsely reported day 1, when unformed funds read exactly
  $0.00; corrected in run_ten_year.py and in tests/test_ten_year.py. At day 180:
  pension $91,961.20, welfare $349,220.12, income $366,369.55, fire $94,453.77 — all growing.

## Season-by-season findings (partial)

- Seasons are 90-day blocks (Spring 1-90, Summer 91-180, Autumn 181-270, Winter 271-360).
  The partial pilot saw Spring and Summer only; Autumn/Winter, the full 360-day cycle,
  and the first patent expiry (around day 384) were NOT observed — they are the first
  things a re-measured pilot must reach after the traveller fix.
- Season at day 180 is Summer, as expected; no seasonal effect is claimed from
  year-boundary snapshots alone (intra-year variation lives in the environment layer's
  own records, not in a single end-of-season snapshot).

## Fund / stock trajectories (75-day baseline -> day 180)

- Pension: $52,258.52 -> $91,961.20; pensioners 3,822 -> 3,878.5. Growing, not exhausting.
- Food: stock 9,489.1 -> 1,270.6; hunger days 58 -> 688; hungry cumulative 33,182.0 ->
  132,052.5 person-days; labour lost 3,318.2 -> 13,205.2. Falling fast — see item 5.
- Water/timber/soil totals: 31,317/25,480/40,160 -> 213,672.2/92,784.7/160,933.9.
  These totals scale with town count (20 towns at day 180 vs 3 backbone towns at 75 days
  plus settlements), so per-town resources, not totals, are the comparable figure —
  a reporting boundary, not a claim that resources grew 4-7x per town.
- Pollution avg: 10.02 -> 8.93 (total-town average; per-town figures needed before
  claiming improvement).
- Price index: 105.03 -> 101.20. Debt defaults: 1 -> 1 (same single default episode
  family, first at day 73 here vs the economy run's Lakeside trajectory — compare
  trajectories, not the day number alone).
- Skill index: 0.775 -> 0.854; education graduates 8,443 -> 23,000.3; schools 10 -> 40;
  unplaced-days 64,671 -> 118,722.4 (capacity still binds as towns multiply).
- Housing (backbone towns only — settlements have no backbone housing stock):
  stock 7,348 -> 7,348 (unchanged, backbone only); vacancy ~12.4% -> 25.7%;
  rent mean ~$2.24-2.26 -> $1.00; condition mean ~0.86 -> 0.578. See item 7.
- Deaths: all-cause 117.4 at day 180 (births 162.1, deaths 117.4, retirements 188.3);
  deaths double-counted eliminated 437.5 (register attribution, never added on top).
- Cases: register 197 -> 895; prison 8 -> 21; end-to-end 23 -> 162.
  Duplicate eliminated 54 -> 410 (the register is doing more work as cases grow).
- Fire pricing: policies 9 -> 22; premiums $2,225.34 -> $26,713.82;
  claims $2,828.11 -> $22,260.05; funds $24,397.23 -> $94,453.77.
- Care: homes 5 -> 8 (only 8 of 20 towns have a care home at day 180);
  residents 418.2 -> 478.2; carers 50.0 -> 56.0; cash $39,144.75 -> $109,217.04.

## What saturated, what exhausted, what still never occurred (by day 180)

- Saturated (plateaued): academia stage 4 (since day 90, no stage 5); unemployment
  active claimants 0 (expired pool 854, no active claims at day 180 — whether new claims
  form later is unobserved); housing stock in backbone towns (7,348, unchanged).
- Exhausted: nothing under the corrected fund definition; food stock is the closest
  to exhaustion (1,270.6 total, with Ironbridge/Northfield stocks at zero in the 75-day
  run and hunger days rising sharply).
- Still never occurred: county promotion, bank failure/resolution, corporate dissolution,
  care closure, hospital turned-away, religion merge/dissolution, pop landlord sale,
  patent expiry, academia stage 5, fund exhaustion. Each is a still-0, not a filled zero.

## INVESTIGATION ITEM (before using capital as a growth metric)

- Construction investment capital: $41,556.75 (day 75, towns run) -> $81,230.02 (day 90)
  -> $279,699.65 (day 120) -> $634,939.36 (day 150) -> $1,073,896.29 (day 180), while
  operations only rose 140 -> 425 (3.0x) and population rose 27,019 -> 27,044.7 (1.001x).
  Capital rising 26x in 105 days with near-flat population is NOT yet understood: it may
  be real construction investment compounding across 17 new towns, or a reinvestment /
  double-counting loop in the backbone. Do NOT cite capital growth as economic growth
  until the capital identity (what adds to cw.capital, per town and per operation type)
  is audited. This audit is part of item 4's labour/capital work, not a separate build.

## Ranked plan for the next fixes / additions (PLANNING ONLY — none built here)

1. PERFORMANCE — traveller indexing + forward archive. BUILD, FIRST, before any
   further long run and before heavy machinery adds more entities. Evidence: pilot gate
   FAIL at 124.5x (days 151-180 vs 1-15); _advance_travellers 161.1/242.6 s profiled at
   180 days, sorting the whole traveller list per directed pair per day. Fix: index
   queued travellers by directed pair (FIFO queue per pair, one slot per pair per day,
   order preserved exactly), forward-archive delivered/cancelled travellers into counts
   (forward pruning only, NOT rollback), then re-measure the pilot to 360 days and
   re-check the gate, with the 75-day determinism diff repeated to the cent. The
   insurance index applied in this milestone is already done (exact 75-day diff, see
   Pilot.md) and is NOT re-ranked — it stays, uncommitted, for the main agent to verify.
   This item outranks heavy machinery only as a gate: without it, no long run can be
   measured at all, and heavy machinery would add entities on top of a quadratic cost.

2. HEAVY MACHINERY incl. factory machinery. BUILD (already authorised, queued next
   after towns + capital). Priority: UNCHANGED by the pilot, with one design note from
   the pilot: machinery demand must be per-enterprise, not per-town flat, because the
   pilot already has 20 towns (17 of them small settlements) — a per-town flat machine
   demand would over-provision small towns and under-provision large factories.
   Factory machinery (Dennis's clarification: factories have their OWN machinery that
   must come from somewhere and be transported) is in scope, with a real delivery leg
   from manufacturer town to factory town, closing the vehicle delivery-leg gap.
   Order relative to item 1: item 1 first as a gate, then this build; the authorisation
   itself is unchanged.

3. TOWN-GROWTH DESIGN. BUILD / DESIGN DECISION (needs Dennis's eye, not a silent
   default). Evidence: 17 settlements by day 180, total settlement population 4,050.0
   (average 238), counties promoted 0 — population-growth mode spawns many small towns
   instead of growing existing settlements toward the 2,000 county threshold. Options
   to decide: prefer growing existing settlements before spawning a new one, or slow
   the spawn rate, or keep spawning and accept that county promotion needs a much
   longer run. Do NOT lower the 2,000 threshold silently to force a county. This ranks
   above labour/food because it drives both (more towns = more facility claims, more
   food demand, more traveller pairs).

4. LABOUR SHORTAGE + CAPITAL IDENTITY AUDIT. BUILD. Evidence: first labour shortage
   day 83; shortage 4,117.0 at day 180, shortage days 1,089.0 cumulative, while labour
   supply is 12,068.7 — claims from 20 towns' facilities exceed supply, and the
   integration allocation is a post-step record (shortage 0 in the 75-day integration
   run, now 4,117 at day 180), so shortage is not fed back into facility formation.
   Build: pre-step labour allocation or labour-constrained formation, plus the capital
   identity audit in the investigation item above (capital 26x vs operations 3x).
   This is a build, not a boundary, because the shortage is measured and growing.

5. FOOD PRODUCTION CHAIN. BUILD. Evidence: food stock 9,489.1 -> 1,270.6, hunger days
   58 -> 688, hungry cumulative 132,052.5 person-days, labour lost 13,205.2 at day 180.
   Food is currently a stock/inflow ledger (inflow factors 0.462-0.493 vs 0.50 need drain
   stocks, as in the 75-day run); with 20 towns the drain accelerates. A production chain
   (farms/producers -> stocks -> consumption, with transport) is the fix; a boundary
   statement ("food is a ledger") is no longer honest at this trajectory.

6. RELIGION SPLIT RUNAWAY. BUILD / FIX. Evidence: orgs 26 (75 days) -> 768 (day 180),
   splits 18 -> 760, merges 0, dissolutions 0. Splits compound with town count (each new
   town spawns orgs that split again). Investigate the split rule (demand/capacity
   threshold, split only when capacity is exceeded, or a per-town org cap) and fix it;
   this also helps performance (org records are another growing list). Tests-only proof
   is not enough — the runaway is measured in-run.

7. HOUSING CONDITION / RENT TRAJECTORY. INVESTIGATE, then BUILD if confirmed.
   Evidence: condition mean ~0.86 -> 0.578, rent mean ~$2.24 -> $1.00, vacancy
   12.4% -> 25.7% in backbone towns, while backbone stock is unchanged at 7,348.
   The bounded fire -> housing write (cap 0.05 per town) cannot explain a 0.28 condition
   fall alone; natural decay, migration vacancy, and rent updating must be separated
   before any housing fix is designed. Do not cite the condition fall as a fire effect.

8. BACKBONE POPULATION / DEMAND WIRING. BUILD. Evidence: expansion ledger still
   conserves 27,000 while demographics population grows to 27,044.7 and settlement
   population reaches 4,050.0, but backbone service/transport/media demand is computed
   from the constant town tuple, not from the growing population or the new towns.
   This was already a known gap; the pilot shows it widening with town count, so it
   ranks below labour/food (which are already binding) but above the items below.

9. BAIL. BUILD, after the case register's trajectory is confirmed on a longer run.
   Evidence: register cases 197 -> 895, prison 8 -> 21, end-to-end 23 -> 162 at day 180.
   Bail is the next case-register extension (prerequisite systems — courts, prison,
   case register — now exist and are growing); it ranks below performance, machinery,
   town design, labour, food, religion, housing, and wiring because none of those
   block it, but it is a real build, not a boundary, once a 360-day run exists.

10. TECH-TREE EXTENSION / ACADEMIA BEYOND STAGE 4. BUILD if stage stays 4 through
    a full 360-day run, otherwise a boundary to state. Evidence: stage 4 since day 90,
    projects completed 107, patents granted 87, expired 0 at day 180 (first expiry
    expected around day 384). If stage 5 never arrives while innovation keeps
    completing projects, the tech tree has a ceiling to extend; if stage 5 arrives
    in year 1, this drops out.

11. FUND SUSTAINABILITY. MONITOR, tests-only proof for now. Evidence: all four funds
    growing at day 180 (pension $91,961.20, welfare $349,220.12, income $366,369.55,
    fire $94,453.77), no fund exhaustion under the corrected definition. Unemployment
    is the exception to watch: active 0, expired 854 — whether new claims form after
    the displaced pool empties is unobserved past day 180 and must be checked on the
    re-measured pilot, not assumed.

12. LANTERN / INSURER TAX + MONEY / DEBT INTO BOOKS. BOUNDARY TO STATE for now,
    BUILD only when registry profit is non-zero. Evidence: lantern profit $0.00,
    insurer profit $0.00, tax $0 on both at day 180 (the known gap, unchanged);
    debt defaults 1, debt owed $0.12 (the single default episode is nearly resolved).
    Writing a tax on $0 profit would not be a profit tax, as in the economy run.

13. WASTE-PROCESSING PLANT. BOUNDARY TO STATE for now. Evidence: pollution avg
    10.02 -> 8.93 (town average, per-town figures needed), ecology collapsed 3 at
    day 180 (first collapse day 100, town/type unrecorded — snapshot gap). A processing
    plant becomes a build only if per-town pollution rises year-on-year or collapses
    spread; waste hauling already exists, processing does not.

14. CHILDCARE. NEW SYSTEM, not a fix — ranks last. Evidence: no childcare-shaped gap
    was measured in the pilot (no childcare demand, unplaced-child labour effect, or
    dependency effect was recorded; the snapshot dependency figure uses
    (population - labour) / labour = 1.24, which is NOT comparable to the demographics
    cohort dependency 0.565 at 75 days, and must not be compared). Build only if a
    future run measures such a gap.

## Honest caveats

- Partial pilot only: 180 days, not 360, not 3,600. Autumn/Winter, first patent expiry,
  and any year-1 (day 360) figure are UNOBSERVED, not zero.
- Layer ledgers are never added to backbone totals, except the integration layer's
  bounded fire -> housing write, which runs underneath and is not new here.
- Money/debt transfers into family books and backbone treasuries stay ledger-only;
  graduates do not write into the trades ledger students path; pollution -> disease
  risk is a ledger index, not a case write; settlement grievance is a proxy index.
- A threshold crossing is a first occurrence in this run, not a claim about the real
  world; a run-length difference (larger totals at 180 days than at 75 days) is not
  an improvement or a regression — compare rates and trajectories.
- No new state bar was found in the expansion code, so no state-promotion threshold
  is claimed; county promotion is reported against the unchanged 2,000 threshold only.
- The insurance index change in vespera/insurance.py is uncommitted in this milestone
  (left for the main agent to verify, as with every milestone build); the 75-day
  determinism diff is the evidence for it, not a claim that it is already committed.
- No LLM call, no voting, no god-mode interventions, no rollback, no second country.
