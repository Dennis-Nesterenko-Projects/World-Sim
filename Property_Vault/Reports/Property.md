# Property

Roles, not preset lists: a management firm manages units for other owners for 10% of rent collected; a broker matches buyer and seller for 3% of sale price; an individual landlord is a family renting out an additional unit it bought — a role, not a company type. Rent is re-routed (owner receives rent minus fee), never double-counted; sale prices are conserved (seller receives price minus commission, broker receives commission). Individual landlord rent is personal income, taxed at the family's tier effective rate, not the corporate flat 21%. Managed units re-let after 1 vacant day, unmanaged after 2 (binding effect, proved in tests; see Managed vs unmanaged below). A broker never owns the unit it brokers in this build, so there is no hidden broker conflict case.

## Management firms

- Harrowfield Property Management (Harrowfield, operating, formed day 6, failed day None, staff 5): cash $1,357.55, seed $300.00, fees $3,196.23, wages $700.00, taxes $524.21, backbone in $145.39, backbone out $1,059.86
- Ironbridge Property Management (Ironbridge, operating, formed day 6, failed day None, staff 5): cash $2,361.77, seed $300.00, fees $6,576.06, wages $700.00, taxes $1,233.97, backbone in $0.00, backbone out $2,580.32
- Lakeside Property Management (Lakeside, operating, formed day 6, failed day None, staff 5): cash $2,064.81, seed $300.00, fees $4,825.17, wages $700.00, taxes $866.29, backbone in $233.70, backbone out $1,727.77

## Management contracts and fees by town

- Ironbridge: management firm operating: yes (Ironbridge Property Management); town landlord rental stock 462 units (aggregate); management fees collected $6,576.06 (10% of landlord rent re-routed to the firm; the landlord received rent minus fee, not rent plus fee)
- Lakeside: management firm operating: yes (Lakeside Property Management); town landlord rental stock 344 units (aggregate); management fees collected $4,825.17 (10% of landlord rent re-routed to the firm; the landlord received rent minus fee, not rent plus fee)
- Harrowfield: management firm operating: yes (Harrowfield Property Management); town landlord rental stock 228 units (aggregate); management fees collected $3,196.23 (10% of landlord rent re-routed to the firm; the landlord received rent minus fee, not rent plus fee)

## Individual landlord units managed vs unmanaged

- Ironbridge: 1 individual landlord unit(s), all managed (firm operating, re-let after 1 vacant day)
- Lakeside: 0 individual landlord unit(s), firm operating, no units
- Harrowfield: 0 individual landlord unit(s), firm operating, no units

In this run every individual landlord unit sits in a town with an operating management firm, so there is no unmanaged landlord unit in-run to compare vacancy against. The managed-vs-unmanaged difference (1 vs 2 vacant days to re-let) is proved in tests/test_property.py (test_landlord_vacancy_relet_managed_faster_than_unmanaged), not claimed from the run.

## Brokers

- Ironbridge Realty (Ironbridge, operating, formed day 61, failed day None, staff 2): cash $43.45, seed $1,000.00, commissions $57.08, wages $60.00, taxes $0.00, backbone in $25.58, backbone out $979.21

## Broker turnover by town (why brokers form where they do)

- Ironbridge: home mortgages 7, completed builds 6, property sales 5, turnover 18 (bar 8); broker formed: yes
- Lakeside: home mortgages 0, completed builds 4, property sales 0, turnover 4 (bar 8); broker formed: no — turnover below bar, reported as a zero, not filled
- Harrowfield: home mortgages 0, completed builds 3, property sales 0, turnover 3 (bar 8); broker formed: no — turnover below bar, reported as a zero, not filled

## Sales: brokered vs direct

- Brokered: 5 sales, total price $1,902.71, commissions $57.08
  - day 68 Ironbridge home_purchase: $271.78, commission $8.15, net to seller $263.63
  - day 68 Ironbridge purchase: $504.74, commission $15.14, net to seller $489.60
  - day 73 Ironbridge home_purchase: $264.84, commission $7.95, net to seller $256.89
  - day 75 Ironbridge home_purchase: $486.85, commission $14.61, net to seller $472.24
  - day 75 Ironbridge home_purchase: $374.50, commission $11.23, net to seller $363.26
- Direct (property layer): 0 sales, total price $0.00, commissions $0.00

## Direct home purchases (housing layer, for completeness)

- Ironbridge: home mortgages 7, brokered home purchases 4, direct home purchases 3 (bought before any broker operated in town)
- Lakeside: home mortgages 0, brokered home purchases 0, direct home purchases 0 (bought before any broker operated in town)
- Harrowfield: home mortgages 0, brokered home purchases 0, direct home purchases 0 (bought before any broker operated in town)

Brokered-vs-direct difference, stated plainly: a brokered sale nets the seller price minus 3% commission, a direct sale nets the full price (minus any mortgage balance repaid). The commission is a real cost, not free intermediation — proved in tests (broker commission reconciliation) and visible above: every brokered sale's net is price minus commission. Faster sale through a broker is NOT claimed: sale timing was not measured separately in this build.

## Individual landlords by town

- Ironbridge: 1 rented, 0 sold, 0 foreclosed
  - Marsh family — Ironbridge: large unit, bought day 68 for $504.74, mortgage $403.79 at 3.00% (balance $356.68, active), status rented, tenant occupied, rent gross $12.26, rent tax $2.12, fees paid $1.23, maintenance $1.40
- Lakeside: 0 rented, 0 sold, 0 foreclosed
- Harrowfield: 0 rented, 0 sold, 0 foreclosed

## Rents, commissions, fees reconciled

- Management fees (all firms): $14,597.46 — 10% of landlord rent re-routed, not new money.
- Broker commissions (all firms): $57.08 — 3% of brokered sale prices, paid by sellers out of price.
- Individual landlord rent gross: $12.26; of that, management fees $1.23, personal rent tax $2.12, remainder to landlord families as net rent.
- Landlord mortgages active: 1 (balances $356.68); repaid 0; foreclosed 0; sold 0.
- Family property cash flows: down payments $100.95, landlord mortgage payments $48.52, sale proceeds (net) $0.00, maintenance $1.40, rent tax $2.12.

## Property events

- day 4: management firm premises building in Harrowfield: Harrowfield Property Management (sponsor Harrowfield Housing — Rental transferred $300.00 seed capital)
- day 4: management firm premises building in Ironbridge: Ironbridge Property Management (sponsor Ironbridge Housing — Rental transferred $300.00 seed capital)
- day 4: management firm premises building in Lakeside: Lakeside Property Management (sponsor Lakeside Housing — Rental transferred $300.00 seed capital)
- day 6: management firm operating in Harrowfield: Harrowfield Property Management (staff 5, seed $300.00)
- day 6: management firm operating in Ironbridge: Ironbridge Property Management (staff 5, seed $300.00)
- day 6: management firm operating in Lakeside: Lakeside Property Management (staff 5, seed $300.00)
- day 6: first management fee in Ironbridge: Ironbridge Property Management collected $107.57 (10% of $1,075.68 landlord rent)
- day 6: first management fee in Lakeside: Lakeside Property Management collected $79.40 (10% of $793.96 landlord rent)
- day 6: first management fee in Harrowfield: Harrowfield Property Management collected $53.15 (10% of $531.54 landlord rent)
- day 59: broker firm premises building in Ironbridge: Ironbridge Realty (sponsor Ironbridge Housing — Rental transferred $1,000.00 seed capital)
- day 61: broker firm operating in Ironbridge: Ironbridge Realty (staff 2, seed $1,000.00)
- day 68: INDIVIDUAL LANDLORD: Marsh family — Ironbridge buys a large unit in Ironbridge for $504.74 (down $100.95, loan $403.79 at 3.00%, brokered, broker commission $15.14) to rent out
