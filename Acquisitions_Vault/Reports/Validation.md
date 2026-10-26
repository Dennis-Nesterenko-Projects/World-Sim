# Validation

- Passed: True
- Gaps: 0

## Gaps

- none

## Checks

- care homes: 4 operating, residents 398.2, carers 48.0
- food: stock 9333.4, hunger days 41, unmet 16614.6
- register: 201 cases (security 88 + courts 165 - duplicate 52), prison 3 = security 3, end-to-end 20
- income welfare: recipients 200.2, proxy 3.2, overlap 0.0, distinct 203.4, payments $2,815.18
- fire pricing: policies 8, premiums $1,745.65, claims $2,627.02 (paid $2,627.02), funds $19,118.63
- capital fund reconciles: seed $5,000.00 + allocations $3,750.00 - spending $2,250.00 = $6,500.00
- capital designated: Ironbridge (day 1, seat Government of Valdris)
- expansion population conserves: 27,000 (origin-remaining + settlements, no created population)
- traits: 4 towns, 2 groups, 75 trait days, all traits in [0, 1]
- machines: manufactured 54 - scrapped 0 = live 54
- machine owners are enterprises or town pools
- in-transit machines excluded from present machines
- machinery cash ledgers reconcile: manufacturers, owner accounts, pools, supplier, haul fund
- machine conditions in [0, 1]
- ageing retirements: 6 (by town {'Ironbridge': 3, 'Lakeside': 2, 'Harrowfield': 1})
- demographic package: successions by trigger {'ageing_retirement': 6, 'ageing_death': 0, 'retirement_backstop': 0, 'kin_alienation': 0, 'home_company_closed': 0, 'court_role_removal': 0, 'other': 0}, families dissolved 0, merged 0
- settlement court register reconciles: 0 = 0 decided + 0 pending + 0 archived-pending
- settlement corruption payments reconcile: $150.00 = held $0.00 + fines paid $150.00
- bail records reconcile: 38 = 36 resolved + 2 pending
- bail escrow reconciles: held $0.00 = posted $2,160.32 - refunded $1,772.95 - forfeited $387.37
- bail: set 38, posted 11 (self 10, bondsman 1), refunded 9, forfeited 2, expired 25, bondsmen operating 1, escrow held $-0.00
- acquisition cash identity: paid = received + fees
- subsidiary control records consistent
