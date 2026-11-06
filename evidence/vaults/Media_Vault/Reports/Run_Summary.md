# Run Summary — Media and information industry

- Run: 75 days, seed 20261024, towns Ironbridge 12,000 / Lakeside 9,000 / Harrowfield 6,000, single country Valdris only.
- One labelled run-scenario event only: day-22 Ironbridge coal seam thinning 300 -> 100.
- No media company formation, article/broadcast, faction influence change, grievance spread, or price-discovery effect was scripted for a specific entity.

## Media proof

- Media companies: 3 formed; operating at end: 3; firsts: {'media_Ironbridge': (19, 'Ironbridge Print News in Ironbridge (print)'), 'media_Lakeside': (52, 'Lakeside Print News in Lakeside (print)'), 'media_Harrowfield': (56, 'Harrowfield Print News in Harrowfield (print)')}.
- Coverage records: 101; high-grievance stories: 101; news signals delivered: 196, queued: 6.
- Faction influence from media (attributable): {'Industrial Bloc': 0.0797}, total 0.0797.
- Grievance spread: 196 delivery events, 35.851 points applied.
- Price discovery: cumulative media adjustment $68.39; town-mean gap at first media day $0.00, gap at day 75 $8.20.
- Media revenue: subscriptions $4,080.00, advertising $606.00.

## Construction vs transport run

- Construction end state: 164 operations, construction investment capital $42,904.54, academia stage 4 (graduates 220).
- Transport run (comparison): 164 operations, stage 4, capital $40,984.29, 3 transport companies, 7,396 passengers delivered, 3 accommodation businesses.

## Honest caveats

- Audience is aggregate, not named readers; individual reader identities are NOT claimed.
- One media company per town at a time in this build (a replacement may form if the first closes).
- Price-gap change is observed, not solely attributable (trades also move prices); the cumulative media adjustment is the attributable figure.
- Subscription revenue is an external flow like service revenue; advertising is a real transfer from advertisers.
- Any medium, town, or effect that did not form in the run is proved in tests only and reported as a zero in Media.md, not filled.
- Validation: passed; gaps: []
- No LLM call, no voting, no god-mode, no rollback, no second country, no hardcoded ethnic identities, family names, company names, or outlet names.
