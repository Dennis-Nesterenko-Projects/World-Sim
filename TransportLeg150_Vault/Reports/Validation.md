# Transport-leg validation

Passed: True

Gaps: []

## Checks

- care homes: 6 operating, residents 428.0, carers 50.0
- food: stock 2561.3, hunger days 240, unmet 49484.9
- register: 659 cases (security 388 + courts 594 - duplicate 323), prison 19 = security 19, end-to-end 105
- income welfare: recipients 585.0, proxy 21.9, overlap 0.7, distinct 606.9, payments $18,332.86
- fire pricing: policies 9, premiums $4,888.98, claims $5,772.91 (paid $5,772.91), funds $24,116.07
- capital fund reconciles: seed $5,000.00 + allocations $7,500.00 - spending $4,500.00 = $8,000.00
- capital designated: Ironbridge (day 1, seat Government of Valdris)
- expansion population conserves: 27,000 (origin-remaining + settlements, no created population)
- traits: 6 towns, 2 groups, 150 trait days, all traits in [0, 1]
- machines: manufactured 191 - scrapped 0 = live 191
- machine owners are enterprises or town pools
- in-transit machines excluded from present machines
- machinery cash ledgers reconcile: manufacturers, owner accounts, pools, supplier, haul fund
- machine conditions in [0, 1]
- ageing retirements: 12 (by town {'Ironbridge': 6, 'Lakeside': 4, 'Harrowfield': 2})
- demographic package: successions by trigger {'ageing_retirement': 12, 'ageing_death': 0, 'retirement_backstop': 0, 'kin_alienation': 0, 'home_company_closed': 0, 'court_role_removal': 0, 'other': 0}, families dissolved 0, merged 0
- settlement court register reconciles: 1 = 1 decided + 0 pending + 0 archived-pending
- settlement corruption payments reconcile: $450.00 = held $0.00 + fines paid $450.00
- grievance three-reader equality: integration and traits match migration prev vintage at 4 decimals
- bail records reconcile: 197 = 187 resolved + 10 pending
- bail escrow reconciles: held $293.45 = posted $16,578.51 - refunded $14,062.99 - forfeited $2,222.07
- bail: set 197, posted 54 (self 25, bondsman 29), refunded 46, forfeited 7, expired 134, bondsmen operating 2, escrow held $293.45
- market flow identity holds on 4050 market-days (worst gap 8.53e-14)
- market stock identity holds on 4050 market-days (worst gap 0.00e+00)
- market demand identity holds on 4050 market-days (worst gap 2.91e-11)
- market demand fully carried by buyer items
- distributor stock identity checked on 1 distributors
- contract identity holds on 13 contracts
- market transfers reconcile: paid $5,122.83 = received $4,663.39 + tax $459.44
- sponsor seeds reconcile: $500.00 out = in
- market-step distributor cash identity holds on 40 distributor-days (worst gap 6.39e-14)
- enterprise quality in [0.5, 1.0] on 273 enterprises
- freight identity holds: shipped 75.00 = arrived 75.00 + in_transit 0.00 + lost 0.0000 + transferred 0.0000 + buffer_wait 0.00
- fleet identity holds: manufactured 64 = operating 38 + in_transit 18 + broken 8 + scrapped 0
- staff register: 241 entries, 45 un-backed claims listed
- buffer identities hold on 3 (town, good) pairs (worst gap 0.00e+00)
- lag identity holds (depart = first publish + 1 + aged days)
- transfer identities checked on 35 leg transfers
- all staged shipments published in queue
