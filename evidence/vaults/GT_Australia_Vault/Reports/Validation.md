# GT Australia — Validation

Passed: True

## Checks
- care homes: 4 operating, residents 398.2, carers 48.0
- food: stock 9333.4, hunger days 41, unmet 16614.6
- register: 200 cases (security 90 + courts 164 - duplicate 54), prison 2 = security 2, end-to-end 18
- income welfare: recipients 207.2, proxy 3.2, overlap 0.0, distinct 210.4, payments $2,893.51
- fire pricing: policies 8, premiums $1,750.98, claims $2,627.02 (paid $2,627.02), funds $19,123.96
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
- bail records reconcile: 41 = 36 resolved + 5 pending
- bail escrow reconciles: held $0.00 = posted $2,502.81 - refunded $2,115.44 - forfeited $387.37
- bail: set 41, posted 12 (self 10, bondsman 2), refunded 10, forfeited 2, expired 24, bondsmen operating 1, escrow held $-0.00
- gt_au shadow ledgers balance: 328 billed entries, 0 gaps (shadow — never summed with backbone totals)
- gt_au payer routing: public 0.6927, private insurance 0.0748 of billed $819.18 — private cover does not gate core access (full bill routed every day)
- gt_au county audit: 150 police divergences (§6.4 finding, not a validation gap)

## Gaps
- none