# Pilot — 360 days attempted, 180 days completed (PARTIAL PILOT)

- Run attempted: 360 days (one full seasonal cycle), seed 20261024, mode population_growth,
  capital Ironbridge, single country Valdris only. One labelled event only: day-22 Ironbridge
  coal seam thinning 300 -> 100.
- Run actually completed: 180 days. The pilot to 360 days was NOT completed, for the reason
  below, and no 3,600-day run was attempted. This is stated plainly here and in Run_Summary.md;
  the 180-day figures are a partial-pilot trajectory, not a 10-year finding.
- First pilot attempt was killed by a VM restart (the ephemeral /tmp/vespera-venv was lost and
  had to be recreated; workspace files persisted). The second attempt was stopped deliberately
  at the gate decision below, after a 180-day snapshot was captured.

## Pilot measurements (step time only, snapshot time excluded)

- Seconds/day days 1-15: 0.0166 s.
- Seconds/day days 151-180: 2.0622 s.
- Ratio late/early: 124.5x; gate (<= 3.0x): FAIL.
- Step-time trajectory (step-only diagnostic, insurance index applied):
  days 1-15: 0.0169, 16-30: 0.0244, 31-45: 0.0348, 46-60: 0.0556, 61-75: 0.1047,
  76-90: 0.2118, 91-105: 0.3166, 106-120: 0.4703, 121-135: 0.7477, 136-150: 1.1158,
  151-165: 1.6137, 166-180: 2.3814 s/day. Cost roughly doubles every 30 days after day 120.
- 180-day snapshot run wall time (step + daily snapshot): 107.3 s.
- Validation at day 180: passed=True, gaps=0.
- Peak RSS was not recorded for the partial pilot (the first attempt was lost to the VM
  restart); do not cite a memory figure for this run.

## Gate fix applied (one fix, as tasked)

- Insurance policy/loss indexing in vespera/insurance.py (forward-only indexes, no rule change):
  policies indexed by (town, loss_type, holder_id) and (town, loss_type); losses indexed by
  (town, loss_type) with a per-town count; holders computed once per town per day in
  _sell_policies instead of once per loss type per insurer; a _sync_indexes guard rebuilds
  only if a caller appended to the lists directly (unit tests do this), which costs two
  integer comparisons in a normal step. Status changes are still read from the policy object,
  never from the index, and no policy/loss is ever removed from its list.
- Proof of no rule change: 75-day TownsCapitalWorld totals BEFORE the fix (140 operations,
  capital $41,556.75, stage 4, validation clean) vs AFTER the fix — identical to the cent
  (full totals dict diff, tolerance $0.01, zero differences, including events count).
- Effect at 90 days: step time 0.72 s/day before the fix -> 0.21 s/day after (cProfile:
  _sell_policies was 32.9/49.0 s, 67%, with 57M genexpr calls before the fix).
- Gate result after this one fix: STILL FAIL (124.5x at days 151-180 vs days 1-15).
  Per the task, no further fix was stacked on top of it here, and no 3,600-day run was forced.

## Second hotspot found (the fix still needed before a full run)

- individualisation.py _advance_travellers: at 180 days (cProfile, 242.6 s profiled),
  _advance_travellers was 161.1 s (66%), with 99,997 sorted() calls and 254M lambda calls.
  Cause: for every directed town pair, every day, it sorts the ENTIRE travellers dict
  (which grows forever — delivered/cancelled travellers are never removed) and filters by
  pair. As population-growth mode spawns towns (17 settlements by day 180), directed pairs
  grow with towns-squared, generation per day grows with pairs, and the traveller total
  grows faster than linearly — hence cost doubling roughly every 30 days after day 120.
- Fix needed (not built here): index queued travellers by directed pair (a FIFO queue per
  pair, departures pop from the head instead of re-sorting the whole list), and forward-archive
  delivered/cancelled travellers out of the active dict into counts (forward pruning only,
  explicitly NOT rollback). Then re-measure the pilot to 360 days and re-check the gate
  before any 3,600-day run. No simulation rule may be changed silently to make it faster;
  the queue order (FIFO by generated order, one slot per directed pair per day) must be
  preserved exactly, and the determinism diff (75-day totals to the cent) must be repeated.

## Thresholds crossed by day 180 (day, or still-0 at day 180)

- First labour shortage: day 83.
- First unemployment expiry: day 86 (predicted window; expired cumulative 854.0 by day 180,
  active claimants 0.0 at day 180 — the displaced pool appears exhausted, see TenYear.md).
- First ecosystem collapse: day 100 (collapsed count 3 at day 180; which town/type collapsed
  is NOT recorded in the snapshot — a snapshot gap, stated here, not filled).
- First government debt default: day 73 (defaults total 1 at day 180, debt owed $0.12).
- First patent expiry: still-0 at day 180 (expected: 360-day term, first patents granted
  around day 24 in the 30-day run, so first expiry falls around day 384, just past this pilot).
- First county promotion: still-0 at day 180 (threshold unchanged 2,000; largest settlement
  population is far below it — settlements total 4,050.0 across 17 towns, average 238).
- First bank failure/resolution: still-0 at day 180.
- First fund exhaustion: still-0 at day 180 under the corrected definition (balance < $0;
  the original <= $0 definition falsely reported day 1, when unformed funds read exactly
  $0.00 — corrected in run_ten_year.py and in tests, see TenYear.md).
- First academia stage 5: still-0 at day 180 (stage 4 since day 90).
- First corporate dissolution: still-0 at day 180.
- First care closure: still-0 at day 180 (8 homes operating, 0 closed).
- First hospital turned-away: still-0 at day 180.
- First religion merge or dissolution: still-0 at day 180 (768 orgs, 760 splits, 0 merges,
  0 dissolutions — the split runaway, see TenYear.md).
- First pop landlord sale: still-0 at day 180.
- Seasons: Spring days 1-90, Summer days 91-180; year-boundary season at day 180 is Summer.

## Day-180 headline figures

- Population 27,044.7 (births 162.1, deaths 117.4,
  retirements 188.3); elderly 3,878.5 (14.3%).
- Operations 425, construction investment capital $1,073,896.29,
  academia stage 4, backbone graduates 2,260.0.
- Settlements 17 operating, settlement population 4,050.0,
  counties promoted 0; expansion ledger 27,000.0
  (conserves 27,000 exactly; demographics total is a separate growing ledger, never summed).
- Capital fund $8,600.00, capital staff 12.
- Pension balance $91,961.20, pensioners 3,878.5;
  welfare balance $349,220.12, recipients 364.2;
  income balance $366,369.55, paid recipients 505.6.
- Labour: supply 12,068.7, allocated 12,068.7,
  shortage 4,117.0, shortage days 1,089.0.
- Food stock 1,270.6, hunger days 688,
  hungry cumulative 132,052.5 person-days, labour lost 13,205.2.
- Care homes 8, residents 478.2, carers 56.0,
  cash $109,217.04.
- Case register 895 cases (duplicate eliminated 410),
  prison 21, end-to-end 162.
- Fire pricing: policies 22, premiums $26,713.82,
  claims $22,260.05, funds $94,453.77.
- Innovation: patents filed 107, granted 87,
  expired 0, pending 5, rejected 15;
  labs 9, projects completed 107.
- Price index 101.20; debt defaults 1, debt owed $0.12;
  lantern profit $0.00, insurer profit $0.00 (tax $0 on both — known gap).
- Housing (backbone towns only): stock 7,348.0, vacant 1,887.0
  (25.7%), rent mean $1.00,
  condition mean 0.578.
- Security forces 21, deployments 87,
  oversight 82; bank resolutions 0.
- Education: schools 40, graduates 23,000.3,
  unplaced-days 118,722.4, skill index 0.854.
- Environment totals (scale with town count — 20 towns at day 180, not 3): water 213,672.2,
  timber 92,784.7, soil 160,933.9, pollution avg 8.93,
  ecology collapsed 3.
- Religion orgs 768, splits 760, merges 0,
  dissolutions 0.
