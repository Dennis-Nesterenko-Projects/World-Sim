# Monthly 1 — days 1-30

- Days: 1-30 (30 days, complete).

## Flows (period totals)

- corruption_convictions: 2.00
- corruption_decisions: 5.00
- corruption_fines_paid: 150.00
- corruption_payments: 273.83
- corruption_tax_waived: 18.14
- fares_collected: 19,857.94
- freight_delivered: 44.68
- freight_generated: 58.40
- freight_revenue: 95.40
- government_revenue: 35,696.12
- government_spending: 39,603.60
- grievance_spread_points: 4.03
- insurance_claims_paid: 450.00
- insurance_claims_paid_count: 1.00
- insurance_losses_count: 102.00
- insurance_losses_total: 29,951.07
- insurance_policies_sold: 90.00
- insurance_premiums: 1,898.64
- media_advertising_revenue: 72.00
- media_coverage: 12.00
- media_subscription_revenue: 576.00
- news_signals_delivered: 22.00
- passengers_delivered: 2,779.10
- passengers_generated: 3,078.00
- price_adjustment: 0.04
- room_nights_delivered: 746.09
- room_nights_unmet: 235.89
- service_delivered: 2,600.50
- service_revenue: 29,709.70
- settlement_freight_delivered: 0.00
- settlement_migrants: 556.00
- settlement_passengers_delivered: 0.00

## Stocks (end of period)

- academia_graduates: 0.00
- academia_stage: 1.00
- construction_capital: 11,674.54
- corrupt_decisions_active: 3.00
- government_treasury: 191,092.52
- insurance_policies_active: 89.00
- media_companies_operating: 1.00
- operations: 12.00
- population: 27,000.00
- settlement_population: 556.00
- settlements_operating: 1.00
- transport_companies_operating: 3.00

## By town (flows)

- Harrowfield: corruption_decisions 2.00, corruption_payments 95.00, freight_delivered 16.34, town_government_revenue 503.66, town_government_spending 1,400.00
- Ironbridge: corruption_decisions 1.00, corruption_payments 75.00, freight_delivered 1.49, town_government_revenue 4,843.82, town_government_spending 3,103.60
- Lakeside: corruption_decisions 2.00, corruption_payments 103.83, freight_delivered 26.85, town_government_revenue 670.26, town_government_spending 1,400.00

## By town (stocks, end of period)

- Harrowfield: housing_condition 0.87, housing_stock 1,635.00, housing_vacancy_rate 0.15, housing_vacant 242.22, population_remaining 5,859.11, rent 2.23
- Ironbridge: housing_condition 0.87, housing_stock 3,250.00, housing_vacancy_rate 0.14, housing_vacant 445.44, population_remaining 11,770.22, rent 2.26
- Lakeside: housing_condition 0.87, housing_stock 2,443.00, housing_vacancy_rate 0.14, housing_vacant 348.83, population_remaining 8,814.67, rent 2.24

## Notable events in this period

- Day 5: transport company operating (0 -> 1)
- Day 6: transport company operating (1 -> 3)
- Day 6: property management firm operating (0 -> 3)
- Day 12: corrupt decision formed (0 -> 2)
- Day 12: day 12: CORRUPT DECISION (permit_flip) in Harrowfield: Harrowfield Housing — Rental paid $75.00 to holder Mayor Samuel Ortiz of Harrowfield (Harrowfield Town Council); payer cash $2,447.87 -> $2,372.87. denied permit permit_harrowfield_coal_3_40 (coal) re-filed as permit_harrowfield_coal_12_86 with corrupt appeal bonus 0.30
- Day 12: day 12: CORRUPT DECISION (permit_flip) in Lakeside: Lakeside General Store paid $75.00 to holder Mayor Priya Nair of Lakeside (Lakeside Town Council); payer cash $532,153.66 -> $532,078.66. denied permit permit_lakeside_coal_3_43 (coal) re-filed as permit_lakeside_coal_12_87 with corrupt appeal bonus 0.30
- Day 15: day 15: CORRUPTION DETECTED in Harrowfield: permit_flip decision corrupt_0023 (payment $75.00, holder Mayor Samuel Ortiz of Harrowfield); investigation 3 days
- Day 15: day 15: CORRUPTION DETECTED in Lakeside: permit_flip decision corrupt_0024 (payment $75.00, holder Mayor Priya Nair of Lakeside); investigation 3 days

## Caveats

- Population figures are aggregate (remaining town population plus settlement residents); migrants/residents are not named individuals and no family move to a settlement is claimed.
- Media subscription revenue is an external flow like service revenue; advertising is a real transfer from advertisers.
- Insurance loss values for closures, stalls, and utility shortfalls are documented proxies, not market prices.
- Corruption benefits sit in a holder benefit ledger, not a family or treasury cash account, until a fine is paid.
- Backbone service/transport/media demand still uses constant backbone town populations; settlement population is reported separately, not fed back into backbone demand.

## Reconciliation

- Gaps: 0
- none
