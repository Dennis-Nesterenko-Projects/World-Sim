# Validation

- Passed: True
- Gaps: 0

## Gaps

- none

## Checks

- care homes: 4 operating, residents 398.2, carers 48.0
- food: stock 9333.4, hunger days 41, unmet 16614.6
- register: 188 cases (security 87 + courts 152 - duplicate 51), prison 3 = security 3, end-to-end 18
- income welfare: recipients 186.5, proxy 3.2, overlap 0.0, distinct 189.7, payments $2,720.96
- fire pricing: policies 8, premiums $1,755.37, claims $2,627.02 (paid $2,627.02), funds $19,128.35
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
- settlement corruption payments reconcile: $150.00 = held $0.00 + fines paid $150.00
- bail records reconcile: 39 = 36 resolved + 3 pending
- bail escrow reconciles: held $0.00 = posted $2,333.76 - refunded $1,946.39 - forfeited $387.37
- bail: set 39, posted 12 (self 11, bondsman 1), refunded 10, forfeited 2, expired 24, bondsmen operating 1, escrow held $-0.00
- wage history reconciles: shares in [0,1], wages within floor/cap, daily move <= 1%
- economy band_wage equals clearing wage
