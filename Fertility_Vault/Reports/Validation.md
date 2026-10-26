# Validation

- Passed: True
- Gaps: 0

## Gaps

- none

## Checks

- care homes: 4 operating, residents 398.2, carers 48.0
- food: stock 9286.4, hunger days 41, unmet 16493.2
- register: 189 cases (security 88 + courts 152 - duplicate 51), prison 6 = security 6, end-to-end 19
- income welfare: recipients 187.3, proxy 0.0, overlap 0.0, distinct 187.3, payments $2,729.72
- fire pricing: policies 8, premiums $1,763.66, claims $2,560.94 (paid $2,560.94), funds $19,202.72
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
- settlement court register reconciles: 1 = 1 decided + 0 pending + 0 archived-pending
- settlement corruption payments reconcile: $225.00 = held $75.00 + fines paid $150.00
- bail records reconcile: 38 = 37 resolved + 1 pending
- bail escrow reconciles: held $0.00 = posted $3,419.01 - refunded $3,076.48 - forfeited $342.53
- bail: set 38, posted 17 (self 16, bondsman 1), refunded 15, forfeited 2, expired 20, bondsmen operating 1, escrow held $-0.00
- fertility history: 75 days logged
- fertility factors and combined multiplier within bounds every day
