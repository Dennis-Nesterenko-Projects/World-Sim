# Run Summary — Transport, travellers, and accommodation

- Run: 75 days, seed 20261024, towns Ironbridge 12,000 / Lakeside 9,000 / Harrowfield 6,000, single country Valdris only.
- One labelled run-scenario event only: day-22 Ironbridge coal seam thinning 300 -> 100.
- No transport company formation, route opening, traveller trip, accommodation opening, or vehicle failure was scripted for a specific entity.

## Transport proof

- Transport companies: 3 formed; operating at end: 3; firsts: {'transport_Ironbridge': (5, 'Ironbridge Transport in Ironbridge'), 'transport_Harrowfield': (6, 'Harrowfield Transport in Harrowfield'), 'transport_Lakeside': (6, 'Lakeside Transport in Lakeside')}.
- Passengers: generated 7,695, delivered 7,396, in transit 299, queued 0.
- Freight: generated 1,036, delivered 852, in transit 183, queued 0.
- Arrivals by town: {'Ironbridge': 1595, 'Lakeside': 3080, 'Harrowfield': 2722}; by purpose: {'work': 2920, 'trade': 973, 'family': 1557, 'tourism': 1946}.
- Accommodation: 3 formed; operating at end: 3; room-nights delivered 3,416, unmet 1,081.
- Fares/freight revenue: fares $41,212.42, freight $1,894.54 (gross, before wages/maintenance/fuel/tax).

## Construction vs property run

- Construction end state: 164 operations, construction investment capital $40,984.29, academia stage 4 (graduates 220).
- Property run (comparison): 159 operations, stage 4, capital $18,539.57, 3 management firms, 1 realtor, 1 individual landlord unit, 3 insurers.

## Honest caveats

- Travellers are aggregate pools by origin/destination/purpose, not named individuals; individual traveller identities are NOT claimed.
- One transport company per home town and one accommodation per town at a time in this build (documented simplifications); a replacement may form if the first closes.
- Vehicles are reusable the next day after departing (fleet rotation abstracted); passengers/freight spend travel_days in transit, but the vehicle does not. Vehicles are scrapped at $0 on closure.
- General freight here is NOT the lantern supply-chain transport and is NOT added to the construction materials stock, to avoid double-counting.
- Work trips are day trips and do NOT move the workforce ledger; the binding transport interaction is the visitor factor on destination service demand (plus freight delivered and room-nights), not migration.
- Any route, company, or accommodation type that did not form in the run is proved in tests only and reported as a zero in Transport.md, not filled.
- Validation: passed; gaps: []
- No LLM call, no voting, no god-mode, no rollback, no second country, no hardcoded ethnic identities, family names, company names, vehicle lists, or route lists.
