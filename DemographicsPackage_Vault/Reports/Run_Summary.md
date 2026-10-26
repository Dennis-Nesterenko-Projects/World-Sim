# Run Summary -- Demographic package (ranks 3, 4, 5)

- Run: 75 days, seed 20261024, mode population_growth, capital Ironbridge, single country Valdris only.
- One labelled run-scenario event only: day-22 Ironbridge coal seam thinning 300 -> 100.  No god-mode interventions were re-applied in this run.
- No specific person, pupil, or family was scripted for a specific day.

## Backbone end state (for the old-vs-new comparison)

- Operations: 142, construction investment capital $40,881.72, academia stage 4 (graduates 160).
- Settlements operating: 1, settlement population 964.0, migrants total 964.0, counties promoted 0.
- Demographics total: 27018.8; expansion-ledger total: 27000.0 (must be 27,000, separate ledger, never summed with demographics).
- Capital fund: $6,500.00 (staff 12).
- Traits (town mean): fear 0.4692, radicalisation 0.3780.

## Rank 3 -- ageing visible to the economy

- Births (fertile band): 67.5, deaths 48.7, retirements 78.6.
- Fertile population 13491.3 (share 0.499), elderly share 0.141, dependency 0.565, labour supply 12083.8.
- Births per fertile person over the run: 0.0050.
- Labour audit: claims 4233.2, shortage 0.0, utilisation 0.350, max persistent-shortage streak 0 days.
- Settlement origin-mix deviations: {'Northfield County New Town 1': 0.0009330905333507222} (reported only; ageing/births drift the mix after formation).
- Ageing retirements: 6; ageing-death successions: 0 (0 by design — no named head is killed from an aggregate count).

## Rank 4 -- real pupil pipeline + capacity

- Schools: capacity 6356.6, enrolled 134.1, enrolled cum (unique) 6114.0, graduates 5979.9 (primary completions 4030.6, secondary graduates 1949.3).
- Skill points 4131.4, skill index 0.691 (measured feed, NOT written into the trades ledger — see DemographicsPackage.md).
- Unplaced today 6.5, unplaced days 16607.4, expansions 20, expansion spend $67,557.69.

## Rank 5 -- family succession redesign

- Families: 22, members 88, successions 6 (0.27 per family).
- By trigger: ageing retirement 6, retirement backstop 0, kin alienation 0, home company closed 0, court role removal 0, ageing death 0, other 0.
- Dissolved 0, merged 0, member leaves 0, joins 0, dormant (<=1 member) 0.

## Honest caveats

- This is a RULE CHANGE, not a regression: births, enrolments, graduates, and successions are expected to differ from the machinery baselines, and the differences are named in DemographicsPackage.md.
- Skill feed remains a measured count, not a trades-ledger write (see above).
- Labour allocation in integration remains a post-step record; the pre-step constraint is the construction labour pool via wiring, and school expansion is gated by labour (see DemographicsPackage.md).
- Machinery is preserved: manufacturers, machines, and delivery legs run as before; see Machinery_Vault for the machinery baselines.
- Validation: passed: True; gaps: 0
- No LLM call, no voting, no god-mode interventions in this run, no rollback, no second country, no hardcoded ethnic identities.
