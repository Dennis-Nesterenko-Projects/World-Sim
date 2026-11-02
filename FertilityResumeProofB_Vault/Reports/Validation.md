# Food-chain validation

Passed: True

Gaps: []

## Checks

- care homes: 4 operating, residents 398.2, carers 48.0
- food: stock -0.0, hunger days 247, unmet 170092.8
- register: 193 cases (security 94 + courts 155 - duplicate 56), prison 7 = security 7, end-to-end 23
- income welfare: recipients 244.3, proxy 0.0, overlap 0.0, distinct 244.3, payments $3,716.54
- fire pricing: policies 8, premiums $1,853.80, claims $2,704.76 (paid $2,704.76), funds $19,149.04
- capital fund reconciles: seed $5,000.00 + allocations $3,750.00 - spending $2,250.00 = $6,500.00
- capital designated: Ironbridge (day 1, seat Government of Valdris)
- expansion population conserves: 27,000 (origin-remaining + settlements, no created population)
- traits: 4 towns, 2 groups, 75 trait days, all traits in [0, 1]
- machines: manufactured 59 - scrapped 0 = live 59
- machine owners are enterprises or town pools
- in-transit machines excluded from present machines
- machinery cash ledgers reconcile: manufacturers, owner accounts, pools, supplier, haul fund
- machine conditions in [0, 1]
- ageing retirements: 6 (by town {'Ironbridge': 3, 'Lakeside': 2, 'Harrowfield': 1})
- demographic package: successions by trigger {'ageing_retirement': 6, 'ageing_death': 0, 'retirement_backstop': 0, 'kin_alienation': 0, 'home_company_closed': 0, 'court_role_removal': 0, 'other': 0}, families dissolved 0, merged 0
- settlement court register reconciles: 1 = 1 decided + 0 pending + 0 archived-pending
- settlement corruption payments reconcile: $225.00 = held $75.00 + fines paid $150.00
- grievance three-reader equality: integration and traits match migration prev vintage at 4 decimals
- bail records reconcile: 46 = 43 resolved + 3 pending
- bail escrow reconciles: held $0.00 = posted $3,406.54 - refunded $2,994.61 - forfeited $411.93
- bail: set 46, posted 16 (self 14, bondsman 2), refunded 14, forfeited 2, expired 27, bondsmen operating 1, escrow held $-0.00
- market flow identity holds on 2025 market-days (worst gap 2.84e-14)
- market stock identity holds on 2025 market-days (worst gap 0.00e+00)
- market demand identity holds on 2025 market-days (worst gap 1.46e-11)
- market demand fully carried by buyer items
- distributor stock identity checked on 3 distributors
- contract identity holds on 1 contracts
- market transfers reconcile: paid $65.66 = received $59.75 + tax $5.91
- sponsor seeds reconcile: $1,500.00 out = in
- market-step distributor cash identity holds on 34 distributor-days (worst gap 2.84e-14)
- enterprise quality in [0.5, 1.0] on 94 enterprises
- freight identity holds: shipped 170.46 = arrived 159.80 + in_transit 10.66 + lost 0.0000 + transferred 0.0000 + buffer_wait 0.00
- fleet identity holds: manufactured 50 = operating 13 + in_transit 35 + broken 2 + scrapped 0
- staff register country valdris: moves == entries (lab 0.0, skilled 73.0)
- staff register country valdris: 125 entries total
- staff register: 125 entries, 15 un-backed claims listed
- buffer identities hold on 3 (town, good) pairs (worst gap 1.78e-15)
- lag identity holds (depart = first publish + 1 + aged days)
- transfer identities checked on 116 leg transfers
- all staged shipments published in queue
- food chain: grain stock 1770.3, food stock 0.0, farms 16, closures 0
- fertility history: 75 days logged
- fertility factors and combined multiplier within bounds every day
