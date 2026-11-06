# Transport

Transport, travellers, and accommodation as general markets, not preset lists. Vehicle specs are rows (van/bus/truck by capacity, speed, cost, maintenance); routes are every town pair with a documented distance; travel time is ceil(distance / speed) days; prices move with demand/capacity and are clamped. General freight here is reconciled separately from the lantern supply-chain transport links and is NOT added to the construction materials stock. Visitors raise destination service demand via the visitor factor hook (1 + min(0.20, arrivals_yesterday * 0.005)); work trips are day trips and do NOT move the workforce ledger. Travellers are aggregate pools by origin, destination, and purpose — individual traveller identities are NOT claimed.

## Routes

- Ironbridge <-> Harrowfield: 180 km; travel days by vehicle: van 3, bus 4, truck 4
- Ironbridge <-> Lakeside: 120 km; travel days by vehicle: van 2, bus 3, truck 3
- Lakeside <-> Harrowfield: 90 km; travel days by vehicle: van 2, bus 2, truck 2

## Transport companies

- Ironbridge Transport (Ironbridge, operating, formed day 5, failed day None, staff 8): cash $6,342.42, seed $1,000.00, revenue $19,471.09, wages $1,088.00, maintenance $1,071.00, fuel $1,206.00, vehicle costs $3,000.00, taxes $3,382.28, fleet [van, bus, bus, bus, bus, van], trips 142, passengers 3,420, freight 623
- Harrowfield Transport (Harrowfield, operating, formed day 6, failed day None, staff 5): cash $3,251.62, seed $1,000.00, revenue $9,622.05, wages $684.00, maintenance $536.00, fuel $606.00, vehicle costs $1,500.00, taxes $1,637.17, fleet [van, bus, bus], trips 140, passengers 1,710, freight 221
- Lakeside Transport (Lakeside, operating, formed day 6, failed day None, staff 7): cash $3,993.93, seed $1,000.00, revenue $14,013.82, wages $938.00, maintenance $917.00, fuel $987.00, vehicle costs $2,700.00, taxes $2,346.08, fleet [van, bus, bus, bus, bus], trips 140, passengers 2,565, freight 192

## Passengers and freight by route (cumulative, directed)

- Passengers generated: 7,695, delivered: 7,396, in transit: 299, queued: 0
- Freight generated: 1,036, delivered: 852, in transit: 183, queued: 0

## Arrivals by town and purpose

- Ironbridge: arrivals 1,595, freight delivered 117, visitor factor today 1.111
- Lakeside: arrivals 3,080, freight delivered 443, visitor factor today 1.200
- Harrowfield: arrivals 2,722, freight delivered 293, visitor factor today 1.189
- Purpose work: arrivals 2,920, stay nights 0
- Purpose trade: arrivals 973, stay nights 1
- Purpose family: arrivals 1,557, stay nights 1
- Purpose tourism: arrivals 1,946, stay nights 2

## Queues at end (by directed route)

- Harrowfield -> Ironbridge: passengers queued 0 (work 0, trade 0, family 0, tourism 0), freight queued 0
- Harrowfield -> Lakeside: passengers queued 0 (work 0, trade 0, family 0, tourism 0), freight queued 0
- Ironbridge -> Harrowfield: passengers queued 0 (work 0, trade 0, family 0, tourism 0), freight queued 0
- Ironbridge -> Lakeside: passengers queued 0 (work 0, trade 0, family 0, tourism 0), freight queued 0
- Lakeside -> Harrowfield: passengers queued 0 (work 0, trade 0, family 0, tourism 0), freight queued 0
- Lakeside -> Ironbridge: passengers queued 0 (work 0, trade 0, family 0, tourism 0), freight queued 0

## Accommodation

- Harrowfield Inn (Harrowfield, operating, formed day 18, failed day None, staff 5): cash $6,250.49, seed $500.00, revenue $12,551.20, wages $580.00, maintenance $580.00, taxes $2,392.15, rooms 20, room-nights delivered 1,160, unmet 442, demanded 1,602, occupancy on demanded nights 72.40%
- Lakeside Inn (Lakeside, operating, formed day 18, failed day None, staff 5): cash $6,380.87, seed $500.00, revenue $13,181.44, wages $580.00, maintenance $580.00, taxes $2,524.50, rooms 20, room-nights delivered 1,160, unmet 639, demanded 1,799, occupancy on demanded nights 64.47%
- Ironbridge Inn (Ironbridge, operating, formed day 19, failed day None, staff 5): cash $5,123.26, seed $500.00, revenue $10,390.01, wages $570.00, maintenance $570.00, taxes $1,942.50, rooms 20, room-nights delivered 1,096, unmet 0, demanded 1,096, occupancy on demanded nights 100.00%

## Transport events

- day 3: transport company premises building in Ironbridge: Ironbridge Transport (sponsor Ironbridge Steel Supply transferred $1,000.00 seed capital)
- day 4: transport company premises building in Harrowfield: Harrowfield Transport (sponsor Harrowfield Housing — Rental transferred $1,000.00 seed capital)
- day 4: transport company premises building in Lakeside: Lakeside Transport (sponsor Lakeside General Store transferred $1,000.00 seed capital)
- day 5: transport company operating in Ironbridge: Ironbridge Transport (staff 3, first vehicle van)
- day 5: first route Ironbridge -> Lakeside: Ironbridge Transport, fare $12.00, freight $1.62
- day 5: first route Ironbridge -> Harrowfield: Ironbridge Transport, fare $12.00, freight $1.62
- day 6: transport company operating in Harrowfield: Harrowfield Transport (staff 3, first vehicle van)
- day 6: transport company operating in Lakeside: Lakeside Transport (staff 3, first vehicle van)
- day 6: first route Harrowfield -> Ironbridge: Harrowfield Transport, fare $12.00, freight $2.40
- day 6: first route Harrowfield -> Lakeside: Harrowfield Transport, fare $12.00, freight $2.40
- day 6: first route Lakeside -> Ironbridge: Lakeside Transport, fare $12.00, freight $2.40
- day 6: first route Lakeside -> Harrowfield: Lakeside Transport, fare $12.00, freight $2.40
- day 7: Ironbridge Transport buys a bus ($600.00, fleet 2)
- day 9: Ironbridge Transport buys a bus ($600.00, fleet 3)
- day 9: Harrowfield Transport buys a bus ($600.00, fleet 2)
- day 9: Lakeside Transport buys a bus ($600.00, fleet 2)
- day 10: Ironbridge Transport buys a bus ($600.00, fleet 4)
- day 11: Ironbridge Transport buys a bus ($600.00, fleet 5)
- day 11: Harrowfield Transport buys a bus ($600.00, fleet 3)
- day 11: Lakeside Transport buys a bus ($600.00, fleet 3)
- day 12: Ironbridge Transport buys a van ($300.00, fleet 6)
- day 12: Lakeside Transport buys a bus ($600.00, fleet 4)
- day 13: Lakeside Transport buys a bus ($600.00, fleet 5)
- day 16: accommodation premises building in Harrowfield: Harrowfield Inn (sponsor Harrowfield Housing — Rental transferred $500.00 seed capital)
- day 16: accommodation premises building in Lakeside: Lakeside Inn (sponsor Lakeside General Store transferred $500.00 seed capital)
- day 17: accommodation premises building in Ironbridge: Ironbridge Inn (sponsor Ironbridge Steel Supply transferred $500.00 seed capital)
- day 18: accommodation operating in Harrowfield: Harrowfield Inn (staff 5, rooms 20)
- day 18: accommodation operating in Lakeside: Lakeside Inn (staff 5, rooms 20)
- day 19: accommodation operating in Ironbridge: Ironbridge Inn (staff 5, rooms 20)
