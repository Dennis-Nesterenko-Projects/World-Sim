# Quarterly 1 (partial) — days 1-75

- Days: 1-75 (75 days, partial).

## Flows (period totals)

- corruption_convictions: 15.00
- corruption_decisions: 16.00
- corruption_fines_paid: 954.98
- corruption_payments: 1,029.98
- corruption_tax_waived: 767.44
- fares_collected: 41,212.42
- freight_delivered: 709.09
- freight_generated: 866.40
- freight_revenue: 1,560.46
- government_revenue: 248,202.11
- government_spending: 119,336.80
- grievance_spread_points: 29.73
- insurance_claims_paid: 14,906.42
- insurance_claims_paid_count: 191.00
- insurance_losses_count: 382.00
- insurance_losses_total: 202,822.74
- insurance_policies_sold: 1,319.00
- insurance_premiums: 59,957.22
- media_advertising_revenue: 510.00
- media_coverage: 85.00
- media_subscription_revenue: 3,516.00
- news_signals_delivered: 164.00
- passengers_delivered: 7,396.10
- passengers_generated: 7,695.00
- price_adjustment: 67.02
- room_nights_delivered: 3,415.87
- room_nights_unmet: 1,081.45
- service_delivered: 34,233.18
- service_revenue: 335,272.51
- settlement_freight_delivered: 0.00
- settlement_migrants: 1,976.00
- settlement_passengers_delivered: 0.00

## Stocks (end of period)

- academia_graduates: 160.00
- academia_stage: 4.00
- construction_capital: 39,520.14
- corrupt_decisions_active: 1.00
- government_treasury: 323,865.31
- insurance_policies_active: 1,051.00
- media_companies_operating: 3.00
- operations: 137.00
- population: 27,000.00
- settlement_population: 1,976.00
- settlements_operating: 2.00
- transport_companies_operating: 3.00

## By town (flows)

- Harrowfield: corruption_decisions 6.00, corruption_payments 363.10, freight_delivered 235.50, town_government_revenue 18,096.28, town_government_spending 9,109.60
- Ironbridge: corruption_decisions 4.00, corruption_payments 300.00, freight_delivered 88.90, town_government_revenue 41,014.29, town_government_spending 11,468.20
- Lakeside: corruption_decisions 6.00, corruption_payments 366.88, freight_delivered 384.69, town_government_revenue 5,111.89, town_government_spending 12,909.00

## By town (stocks, end of period)

- Harrowfield: housing_condition 0.82, housing_stock 1,635.00, housing_vacancy_rate 0.21, housing_vacant 349.44, population_remaining 5,430.22, rent 1.62
- Ironbridge: housing_condition 0.82, housing_stock 3,250.00, housing_vacancy_rate 0.18, housing_vacant 569.89, population_remaining 11,252.44, rent 1.72
- Lakeside: housing_condition 0.82, housing_stock 2,443.00, housing_vacancy_rate 0.19, housing_vacant 466.16, population_remaining 8,341.34, rent 1.68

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
- This is a partial period: it covers only the days available in the run and must not be compared as if it were a full period.

## Reconciliation

- Gaps: 0
- none
