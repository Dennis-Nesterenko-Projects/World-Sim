# Individualisation

Pop landlords, tenants, and individual travellers are this layer's ledgers, never backbone totals.  Backbone population is read, never written.  Individual travellers are never summed with backbone transport passengers; pop landlords are never summed with family landlords or landlord companies; tenants are never summed with aggregate pop households.  No real person, family, or company name is used as if it were simulated.

## Pop landlords

- Formed: 8; operating at end: 8; sold: 0
- First pop landlord in Harrowfield: day 1
- First pop landlord in Ironbridge: day 1
- First pop landlord in Lakeside: day 1
- First pop landlord in Northfield County New Town 2: day 36
- First pop landlord in Southport County New Town 1: day 18
- Landlords by town (operating): Harrowfield 1, Ironbridge 3, Lakeside 2, Northfield County New Town 2 1, Southport County New Town 1 1
- Rent total: $1,020.30; personal rent tax total (15%, NOT corporate 21%): $153.05
- Mortgage paid total: $219.00; mortgage balance at end: $993.10 (Ironbridge only; other towns pay cash, mortgage $0.00)
- Landlord cash (operating): $5,794.55
- Vacant landlord days: 7
- Formation rule: target max(1, population // 4000) per town, at most one new landlord per town per day; purchase $500.00, seed $1,000.00, rent $1.90/day, maintenance $0.10/day, personal rent tax 15%.

## Tenants (third pool)

- Tenants total: 15; active at end: 7; moved: 8
- Tenants by town (active): Harrowfield 1, Ironbridge 3, Lakeside 1, Northfield County New Town 2 1, Southport County New Town 1 1
- Tenant rent paid total: $1,020.30 (one flow with landlord rent, never two incomes)
- Tenancy duration: 30 + int(30 * md5_offset(tenant id)) days (30-59), a compressed sim term, not a real tenancy length; a moved-out unit is vacant until a new tenant arrives, and a vacant day earns $0.00 rent.

## Individual travellers

- Generated: 995; delivered: 929; in transit: 39; queued: 27; cancelled: 0
- Delivered Harrowfield -> Ironbridge: 4 (first delivery day)
- Delivered Harrowfield -> Lakeside: 3 (first delivery day)
- Delivered Harrowfield -> Northfield County New Town 2: 38 (first delivery day)
- Delivered Harrowfield -> Southport County New Town 1: 20 (first delivery day)
- Delivered Ironbridge -> Harrowfield: 4 (first delivery day)
- Delivered Ironbridge -> Lakeside: 3 (first delivery day)
- Delivered Ironbridge -> Northfield County New Town 2: 39 (first delivery day)
- Delivered Ironbridge -> Southport County New Town 1: 20 (first delivery day)
- Delivered Lakeside -> Harrowfield: 3 (first delivery day)
- Delivered Lakeside -> Ironbridge: 3 (first delivery day)
- Delivered Lakeside -> Northfield County New Town 2: 39 (first delivery day)
- Delivered Lakeside -> Southport County New Town 1: 20 (first delivery day)
- Delivered Northfield County New Town 2 -> Harrowfield: 38 (first delivery day)
- Delivered Northfield County New Town 2 -> Ironbridge: 38 (first delivery day)
- Delivered Northfield County New Town 2 -> Lakeside: 38 (first delivery day)
- Delivered Northfield County New Town 2 -> Southport County New Town 1: 38 (first delivery day)
- Delivered Southport County New Town 1 -> Harrowfield: 20 (first delivery day)
- Delivered Southport County New Town 1 -> Ironbridge: 20 (first delivery day)
- Delivered Southport County New Town 1 -> Lakeside: 22 (first delivery day)
- Delivered Southport County New Town 1 -> Northfield County New Town 2: 39 (first delivery day)
- Delivered by pair: Harrowfield -> Ironbridge 66, Harrowfield -> Lakeside 64, Harrowfield -> Northfield County New Town 2 31, Harrowfield -> Southport County New Town 1 51, Ironbridge -> Harrowfield 66, Ironbridge -> Lakeside 69, Ironbridge -> Northfield County New Town 2 36, Ironbridge -> Southport County New Town 1 48, Lakeside -> Harrowfield 68, Lakeside -> Ironbridge 65, Lakeside -> Northfield County New Town 2 30, Lakeside -> Southport County New Town 1 29, Northfield County New Town 2 -> Harrowfield 26, Northfield County New Town 2 -> Ironbridge 36, Northfield County New Town 2 -> Lakeside 30, Northfield County New Town 2 -> Southport County New Town 1 37, Southport County New Town 1 -> Harrowfield 50, Southport County New Town 1 -> Ironbridge 48, Southport County New Town 1 -> Lakeside 50, Southport County New Town 1 -> Northfield County New Town 2 29
- Purpose work: 248
- Purpose trade: 249
- Purpose family: 249
- Purpose tourism: 249
- Generation rule: per pair per day, in BOTH directions, md5_offset(origin:destination:day) < 0.20 -> 2 travellers, < 0.70 -> 1, otherwise 0; departures capped at 1 per pair per day (one vehicle slot), FIFO; queued more than 7 days -> cancelled.  Distances: Ironbridge-Lakeside 120 km, Ironbridge-Harrowfield 180 km, Lakeside-Harrowfield 90 km, other pairs 90 km proxy; travel time ceil(distance / 60) days at van speed 60 km/day.

## Binding effects (layer indices, never backbone writes)

- Layer vacant units per town = max(0, (population * 0.27) * 0.124 - rented pop landlord units); each operating pop landlord unit lowers layer vacancy by one.
- Harrowfield: layer vacant units 180.80
- Ironbridge: layer vacant units 373.73
- Lakeside: layer vacant units 277.27
- Northfield County New Town 2: layer vacant units 28.46
- Southport County New Town 1: layer vacant units 35.69
- Layer destination service-demand index per town = 1.0 + min(0.20, 0.005 * individual-traveller arrivals in town); this is distinct from the backbone transport visitor factor and is NEVER added to it.
- Harrowfield: service index 1.200
- Ironbridge: service index 1.200
- Lakeside: service index 1.200
- Northfield County New Town 2: service index 1.200
- Southport County New Town 1: service index 1.200
