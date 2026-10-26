# Transport-leg validation

Passed: True

Gaps: []

## Checks

- care homes: 4 operating, residents 398.2, carers 48.0
- food: stock 9333.4, hunger days 41, unmet 16614.6
- register: 202 cases (security 93 + courts 166 - duplicate 57), prison 4 = security 4, end-to-end 19
- income welfare: recipients 196.1, proxy 3.2, overlap 0.0, distinct 199.3, payments $2,988.29
- fire pricing: policies 8, premiums $1,819.64, claims $2,627.02 (paid $2,627.02), funds $19,192.62
- capital fund reconciles: seed $5,000.00 + allocations $3,750.00 - spending $2,250.00 = $6,500.00
- capital designated: Ironbridge (day 1, seat Government of Valdris)
- expansion population conserves: 27,000 (origin-remaining + settlements, no created population)
- traits: 4 towns, 2 groups, 75 trait days, all traits in [0, 1]
- machines: manufactured 57 - scrapped 0 = live 57
- machine owners are enterprises or town pools
- in-transit machines excluded from present machines
- machinery cash ledgers reconcile: manufacturers, owner accounts, pools, supplier, haul fund
- machine conditions in [0, 1]
- ageing retirements: 6 (by town {'Ironbridge': 3, 'Lakeside': 2, 'Harrowfield': 1})
- demographic package: successions by trigger {'ageing_retirement': 6, 'ageing_death': 0, 'retirement_backstop': 0, 'kin_alienation': 0, 'home_company_closed': 0, 'court_role_removal': 0, 'other': 0}, families dissolved 0, merged 0
- settlement court register reconciles: 0 = 0 decided + 0 pending + 0 archived-pending
- settlement corruption payments reconcile: $150.00 = held $0.00 + fines paid $150.00
- grievance three-reader equality: integration and traits match migration prev vintage at 4 decimals
- bail records reconcile: 44 = 39 resolved + 5 pending
- bail escrow reconciles: held $0.00 = posted $2,981.34 - refunded $2,593.97 - forfeited $387.37
- bail: set 44, posted 15 (self 10, bondsman 5), refunded 13, forfeited 2, expired 24, bondsmen operating 1, escrow held $-0.00
- market flow identity holds on 2025 market-days (worst gap 1.42e-14)
- market stock identity holds on 2025 market-days (worst gap 0.00e+00)
- market demand identity holds on 2025 market-days (worst gap 1.46e-11)
- market demand fully carried by buyer items
- distributor stock identity checked on 1 distributors
- contract identity holds on 4 contracts
- market transfers reconcile: paid $458.88 = received $419.19 + tax $39.68
- sponsor seeds reconcile: $500.00 out = in
- market-step distributor cash identity holds on 27 distributor-days (worst gap 6.39e-14)
- enterprise quality in [0.5, 1.0] on 113 enterprises
- freight identity holds: shipped 75.00 = arrived 75.00 + in_transit 0.00 + lost 0.0000 + transferred 0.0000 + buffer_wait 0.00
- fleet identity holds: manufactured 49 = operating 9 + in_transit 39 + broken 1 + scrapped 0
- staff register: 80 entries, 9 un-backed claims listed
- buffer identities hold on 3 (town, good) pairs (worst gap 0.00e+00)
- lag identity holds (depart = first publish + 1 + aged days)
- transfer identities checked on 35 leg transfers
- all staged shipments published in queue
