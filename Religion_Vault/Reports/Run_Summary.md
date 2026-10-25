# Run Summary — Religion and culture institutions

- Run: 75 days, seed 20261024, towns Ironbridge 12,000 / Lakeside 9,000 / Harrowfield 6,000, single country Valdris only.
- One labelled run-scenario event only: day-22 Ironbridge coal seam thinning 300 -> 100.  No god-mode interventions were re-applied in this run.
- No congregation forming, festival, schism, conversion, or religious outcome was scripted for a specific entity.

## Religion/culture proof

- Organisations formed: 8; operating at end: 26; closed: 0; merged away: 0
- Religious operating: 13, members 8,891; cultural operating: 13, members 7,109
- Members total (operating): 16,000; leaders trained: 183; leader graduates: 183
- Events: 67 (religious 33, cultural 34); attendance 19,098
- Splits: 18; merges: 0; dissolutions: 0
- First operating cultural in Harrowfield: day 3
- First operating religious in Harrowfield: day 3
- First operating cultural in Ironbridge: day 3
- First operating religious in Ironbridge: day 3
- First operating cultural in Lakeside: day 3
- First operating religious in Lakeside: day 3
- First operating cultural in Southport County New Town 1: day 62
- First operating religious in Southport County New Town 1: day 62
- Harrowfield: cohesion 0.752, grievance layer 0.873 vs backbone 0.955, trust layer 0.644
- Ironbridge: cohesion 0.736, grievance layer 0.764 vs backbone 0.836, trust layer 0.639
- Lakeside: cohesion 0.739, grievance layer 0.881 vs backbone 0.955, trust layer 0.640
- Northfield County New Town 2: cohesion 0.500, grievance layer 0.500 vs backbone 0.500, trust layer 0.600
- Southport County New Town 1: cohesion 0.539, grievance layer 0.491 vs backbone 0.500, trust layer 0.605

## Construction vs economy run

- Construction end state: 140 operations, construction investment capital $44,145.84, academia stage 4 (graduates 160).
- Economy run (comparison): 140 operations, stage 4.

## Honest caveats

- Organisation cash, donations, members, leaders, events, and the cohesion/grievance/trust indices are this layer's ledgers, not backbone totals; backbone ledgers are never mutated.
- Northfield County New Town 2 formed NO organisation in the run: its formation demand ends at ~19.1, just under the 20 threshold (Southport's clears 20 on day 60 and forms both kinds, operating day 62).  This zero is reported, not filled, and is locked in by a test; the threshold was not lowered to make it form.
- Settlement backbone grievance is the documented 0.50 fallback: the governments layer tracks only backbone towns, so settlement layer grievance/trust indices are fallback-based, not a real settlement grievance read.
- Members are memberships per organisation; a town's total is the sum across organisations and kinds, not a count of unique persons (one person may hold two memberships).
- Layer grievance/trust are indices computed from layer members and events and the backbone grievance read; they are NOT backbone government grievance or trust, which are read, never written.
- Members and leaders are aggregate counts by town, never named individuals.
- Any organisation, event type, split, merge, or dissolution that did not occur in the run is proved in tests only and reported as a zero in Religion.md, not filled.
- Validation: passed: True; gaps: 0
- No LLM call, no voting, no god-mode interventions in this run, no rollback, no second country, no hardcoded ethnic identities, family names, company names, or congregation/organisation names, and no real religion, culture, or festival name used as if it were simulated.
