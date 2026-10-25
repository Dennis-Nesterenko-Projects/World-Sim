# Reporting ladder

Sim calendar: week 7 days, month 30 days, quarter 90 days, year 360 days.  Periods are aggregated from daily records: flows are last-day cumulative minus pre-period cumulative, stocks are last-day levels, town flows sum to country flows for shared metrics, and quarters are cross-checked against the sum of their months (years against quarters in tests, since this 75-day run contains no full year).

## Coverage by system

- Population: remaining town population + settlement population (aggregate, not named individuals).
- Housing: stock, vacant, vacancy rate, rent, condition, by town (end of period).
- Enterprises/companies: operations, construction capital, academia stage/graduates, service revenue/delivered.
- Government: revenue, spending (flows), treasury (stock), summed across all government levels; town rows are the town government only.
- Employment/labour: not separately reported at period level — operations and service delivery are the measured proxies; a dedicated labour report is a future hook.
- Trade/transport: passengers, freight, fares, freight revenue, room-nights, settlement links.
- Services: service revenue and delivered totals.
- Media: coverage, news signals, grievance spread, price adjustment, subscription/advertising revenue.
- Corruption: decisions, convictions, payments, fines paid, tax waived.
- Insurance: policies sold/active, premiums, claims paid, losses (count and total, proxy-valued).
- Expansion: settlements operating, settlement population, migrants, settlement passengers/freight.

## Periods produced

- Weekly 1 — days 1-7: gaps 0
- Weekly 2 — days 8-14: gaps 0
- Weekly 3 — days 15-21: gaps 0
- Weekly 4 — days 22-28: gaps 0
- Weekly 5 — days 29-35: gaps 0
- Weekly 6 — days 36-42: gaps 0
- Weekly 7 — days 43-49: gaps 0
- Weekly 8 — days 50-56: gaps 0
- Weekly 9 — days 57-63: gaps 0
- Weekly 10 — days 64-70: gaps 0
- Weekly 11 (partial) — days 71-75: gaps 0
- Monthly 1 — days 1-30: gaps 0
- Monthly 2 — days 31-60: gaps 0
- Monthly 3 (partial) — days 61-75: gaps 0
- Quarterly 1 (partial) — days 1-75: gaps 0
- Yearly 1 (partial) — days 1-75: gaps 0

## Cross-check gaps

- 0
- none

## Caveats

- Population figures are aggregate (remaining town population plus settlement residents); migrants/residents are not named individuals and no family move to a settlement is claimed.
- Media subscription revenue is an external flow like service revenue; advertising is a real transfer from advertisers.
- Insurance loss values for closures, stalls, and utility shortfalls are documented proxies, not market prices.
- Corruption benefits sit in a holder benefit ledger, not a family or treasury cash account, until a fine is paid.
- Backbone service/transport/media demand still uses constant backbone town populations; settlement population is reported separately, not fed back into backbone demand.
- A yearly report is NOT produced from this 75-day run: 75 days is less than a 360-day sim year.  Yearly aggregation (year == sum of its quarters) is proved in tests with a simulated 360-day record set.
