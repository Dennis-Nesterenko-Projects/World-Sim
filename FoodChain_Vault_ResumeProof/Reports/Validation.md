# Food-chain validation

Passed: True

Gaps: []

## Checks

- care homes: 4 operating, residents 398.2, carers 48.0
- food: stock 0.0, hunger days 238, unmet 173258.4
- register: 212 cases (security 106 + courts 175 - duplicate 69), prison 9 = security 9, end-to-end 23
- income welfare: recipients 227.8, proxy 3.2, overlap 0.0, distinct 231.0, payments $3,349.20
- fire pricing: policies 8, premiums $1,848.99, claims $2,921.32 (paid $2,921.32), funds $18,927.67
- capital fund reconciles: seed $5,000.00 + allocations $3,750.00 - spending $2,250.00 = $6,500.00
- capital designated: Ironbridge (day 1, seat Government of Valdris)
- expansion population conserves: 27,000 (origin-remaining + settlements, no created population)
- traits: 4 towns, 2 groups, 75 trait days, all traits in [0, 1]
- machines: manufactured 63 - scrapped 0 = live 63
- machine owners are enterprises or town pools
- in-transit machines excluded from present machines
- machinery cash ledgers reconcile: manufacturers, owner accounts, pools, supplier, haul fund
- machine conditions in [0, 1]
- ageing retirements: 6 (by town {'Ironbridge': 3, 'Lakeside': 2, 'Harrowfield': 1})
- demographic package: successions by trigger {'ageing_retirement': 6, 'ageing_death': 0, 'retirement_backstop': 0, 'kin_alienation': 0, 'home_company_closed': 0, 'court_role_removal': 0, 'other': 0}, families dissolved 0, merged 0
- settlement court register reconciles: 0 = 0 decided + 0 pending + 0 archived-pending
- settlement corruption payments reconcile: $150.00 = held $0.00 + fines paid $150.00
- grievance three-reader equality: integration and traits match migration prev vintage at 4 decimals
- bail records reconcile: 51 = 47 resolved + 4 pending
- bail escrow reconciles: held $291.11 = posted $3,752.29 - refunded $3,073.81 - forfeited $387.37
- bail: set 51, posted 18 (self 13, bondsman 5), refunded 15, forfeited 2, expired 30, bondsmen operating 1, escrow held $291.11
- market flow identity holds on 2025 market-days (worst gap 2.84e-14)
- market stock identity holds on 2025 market-days (worst gap 0.00e+00)
- market demand identity holds on 2025 market-days (worst gap 1.82e-12)
- market demand fully carried by buyer items
- distributor stock identity checked on 0 distributors
- contract identity holds on 5 contracts
- market transfers reconcile: paid $183.87 = received $167.66 + tax $16.21
- sponsor seeds reconcile: $0.00 out = in
- market-step distributor cash identity holds on 0 distributor-days (worst gap 0.00e+00)
- enterprise quality in [0.5, 1.0] on 133 enterprises
- freight identity holds: shipped 55.00 = arrived 55.00 + in_transit 0.00 + lost 0.0000 + transferred 0.0000 + buffer_wait 0.00
- fleet identity holds: manufactured 50 = operating 6 + in_transit 42 + broken 2 + scrapped 0
- staff register country valdris: moves == entries (lab 0.0, skilled 70.0)
- staff register country valdris: 87 entries total
- staff register: 87 entries, 14 un-backed claims listed
- buffer identities hold on 3 (town, good) pairs (worst gap 0.00e+00)
- lag identity holds (depart = first publish + 1 + aged days)
- transfer identities checked on 27 leg transfers
- all staged shipments published in queue
- food chain: grain stock 262.0, food stock -0.0, farms 14, closures 2
