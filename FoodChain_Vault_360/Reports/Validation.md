# Food-chain validation

Passed: True

Gaps: []

## Checks

- care homes: 6 operating, residents 438.2, carers 52.0
- food: stock -0.0, hunger days 1894, unmet 1039734.6
- register: 2161 cases (security 1388 + courts 1937 - duplicate 1164), prison 15 = security 15, end-to-end 448
- income welfare: recipients 705.5, proxy 1.5, overlap 0.1, distinct 707.0, payments $85,362.86
- fire pricing: policies 11, premiums $18,958.03, claims $25,874.72 (paid $25,032.48), funds $28,925.55
- capital fund reconciles: seed $5,000.00 + allocations $18,000.00 - spending $10,800.00 = $12,200.00
- capital designated: Ironbridge (day 1, seat Government of Valdris)
- expansion population conserves: 27,000 (origin-remaining + settlements, no created population)
- traits: 7 towns, 2 groups, 360 trait days, all traits in [0, 1]
- machines: manufactured 442 - scrapped 0 = live 442
- machine owners are enterprises or town pools
- in-transit machines excluded from present machines
- machinery cash ledgers reconcile: manufacturers, owner accounts, pools, supplier, haul fund
- machine conditions in [0, 1]
- ageing retirements: 28 (by town {'Ironbridge': 13, 'Lakeside': 9, 'Harrowfield': 6})
- demographic package: successions by trigger {'ageing_retirement': 28, 'ageing_death': 0, 'retirement_backstop': 19, 'kin_alienation': 0, 'home_company_closed': 0, 'court_role_removal': 0, 'other': 0}, families dissolved 0, merged 0
- settlement court register reconciles: 37 = 36 decided + 1 pending + 0 archived-pending
- settlement corruption payments reconcile: $1,875.00 = held $225.00 + fines paid $1,650.00
- grievance three-reader equality: integration and traits match migration prev vintage at 4 decimals
- bail records reconcile: 699 = 688 resolved + 11 pending
- bail escrow reconciles: held $159.74 = posted $37,050.03 - refunded $31,226.91 - forfeited $5,663.38
- bail: set 699, posted 165 (self 98, bondsman 67), refunded 138, forfeited 26, expired 524, bondsmen operating 3, escrow held $159.74
- market flow identity holds on 9720 market-days (worst gap 1.14e-13)
- market stock identity holds on 9720 market-days (worst gap 0.00e+00)
- market demand identity holds on 9720 market-days (worst gap 5.82e-11)
- market demand fully carried by buyer items
- distributor stock identity checked on 0 distributors
- contract identity holds on 130 contracts
- market transfers reconcile: paid $47,651.94 = received $43,531.85 + tax $4,120.09
- sponsor seeds reconcile: $0.00 out = in
- market-step distributor cash identity holds on 0 distributor-days (worst gap 0.00e+00)
- enterprise quality in [0.5, 1.0] on 240 enterprises
- freight identity holds: shipped 55.00 = arrived 55.00 + in_transit 0.00 + lost 0.0000 + transferred 0.0000 + buffer_wait 0.00
- fleet identity holds: manufactured 85 = operating 36 + in_transit 25 + broken 3 + scrapped 21
- staff register country valdris: moves == entries (lab 0.0, skilled 75.0)
- staff register country valdris: 459 entries total
- staff register: 459 entries, 73 un-backed claims listed
- buffer identities hold on 3 (town, good) pairs (worst gap 0.00e+00)
- lag identity holds (depart = first publish + 1 + aged days)
- transfer identities checked on 27 leg transfers
- all staged shipments published in queue
- food chain: grain stock 7761.7, food stock 0.0, farms 30, closures 29
