# Market validation

Passed: True

Gaps: []

## Checks

- care homes: 6 operating, residents 428.0, carers 50.0
- food: stock 2561.3, hunger days 240, unmet 49484.9
- register: 656 cases (security 374 + courts 591 - duplicate 309), prison 13 = security 13, end-to-end 104
- income welfare: recipients 513.6, proxy 21.9, overlap 0.6, distinct 535.5, payments $17,542.85
- fire pricing: policies 9, premiums $4,872.23, claims $5,772.91 (paid $5,772.91), funds $24,099.32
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
- settlement court register reconciles: 2 = 2 decided + 0 pending + 0 archived-pending
- settlement corruption payments reconcile: $450.00 = held $0.00 + fines paid $450.00
- grievance three-reader equality: integration and traits match migration prev vintage at 4 decimals
- bail records reconcile: 181 = 174 resolved + 7 pending
- bail escrow reconciles: held $161.84 = posted $10,056.06 - refunded $8,506.29 - forfeited $1,387.93
- bail: set 181, posted 47 (self 25, bondsman 22), refunded 39, forfeited 7, expired 128, bondsmen operating 2, escrow held $161.84
- market flow identity holds on 4050 market-days (worst gap 1.14e-13)
- market stock identity holds on 4050 market-days (worst gap 0.00e+00)
- market demand identity holds on 4050 market-days (worst gap 1.46e-11)
- market demand fully carried by buyer items
- distributor stock identity checked on 1 distributors
- contract identity holds on 32 contracts
- market transfers reconcile: paid $7,950.52 = received $7,250.38 + tax $700.14
- sponsor seeds reconcile: $500.00 out = in
- market-step distributor cash identity holds on 40 distributor-days (worst gap 6.39e-14)
- enterprise quality in [0.5, 1.0] on 260 enterprises
