# Media

Media and information industry as general markets, not preset lists. Medium specs are rows (print/broadcast/online by penetration and subscription price); medium is tech-gated at formation (online only after broadband_internet unlocks, broadcast once a telecom operates in town, print otherwise). Audience is aggregate (population x penetration), not named readers. Subscription revenue is an external flow like service revenue; advertising is a real transfer from up to 3 richest operating companies in town ($2/day each), restricted to companies whose layer does not balance-check their cash (insurers, transport, accommodation, and property firms excluded — see media.py). Credibility starts 0.60, +0.01 on a high-grievance news day, -0.005 otherwise, clamped [0.30, 0.95], and scales the faction delta and the price adjustment. Faction stance at formation is the faction whose supported sectors best match the town's operating enterprises (counted, not preset; fallback: most influential faction). Grievance spread uses the communication layer's delay and the construction applicant_grievance stock (max-based, decaying), capped at 0.30 per delivery. Price discovery moves listed prices toward the country mean by 2% x credibility of the gap; trades also move prices, so the gap change is observed, not solely attributable — the cumulative adjustment is the attributable figure.

## Media companies

- Ironbridge Print News (Ironbridge, print, operating, formed day 19, failed day None, staff 5, stance Industrial Bloc): cash $1,167.70, seed $500.00, subscriptions $2,736.00, advertising $342.00, wages $570.00, maintenance $285.00, taxes $466.83, audience cumulative 54,720, coverage 57, news stories 57, credibility 0.95
- Lakeside Print News (Lakeside, print, operating, formed day 52, failed day None, staff 5, stance Industrial Bloc): cash $308.45, seed $500.00, subscriptions $864.00, advertising $144.00, wages $240.00, maintenance $120.00, taxes $136.08, audience cumulative 17,280, coverage 24, news stories 24, credibility 0.84
- Harrowfield Print News (Harrowfield, print, operating, formed day 56, failed day None, staff 5, stance Industrial Bloc): cash $80.30, seed $500.00, subscriptions $480.00, advertising $120.00, wages $200.00, maintenance $100.00, taxes $63.00, audience cumulative 9,600, coverage 20, news stories 20, credibility 0.80

## Medium specs

- print: penetration 8%, subscription $0.05/audience/day
- broadcast: penetration 20%, subscription $0.01/audience/day
- online: penetration 35%, subscription $0.04/audience/day

## Measured effects

- Faction influence from media (attributable delta): {'Industrial Bloc': 0.0797}, total 0.0797
- Faction influence now: {'Industrial Bloc': 0.9397, 'Agrarian League': 0.22, 'Fiscal Conservatives': 0.18, 'Labour Alliance': 1.0, 'Green Accord': 1.0}
- Grievance spread: 196 delivery events, 35.851 grievance points applied, news filed 101, signals delivered 196, queued 6
- Price discovery: cumulative media adjustment $68.39, town-mean gap at first media day $0.00, gap at day 75 $8.20

## Coverage by town and topic

- Ironbridge: coverage 57, high-grievance stories 57, audience cumulative 54,720
- Lakeside: coverage 24, high-grievance stories 24, audience cumulative 17,280
- Harrowfield: coverage 20, high-grievance stories 20, audience cumulative 9,600

## Media events

- day 17: media premises building in Ironbridge: Ironbridge Print News (medium print, sponsor Ironbridge Steel Supply transferred $500.00 seed capital)
- day 19: media operating in Ironbridge: Ironbridge Print News (medium print, staff 5, stance Industrial Bloc)
- day 19: Ironbridge Print News files high-grievance news from Ironbridge (grievance 0.92, delay 1 days)
- day 50: media premises building in Lakeside: Lakeside Print News (medium print, sponsor Lakeside General Store transferred $500.00 seed capital)
- day 52: media operating in Lakeside: Lakeside Print News (medium print, staff 5, stance Industrial Bloc)
- day 52: Lakeside Print News files high-grievance news from Lakeside (grievance 0.95, delay 1 days)
- day 54: media premises building in Harrowfield: Harrowfield Print News (medium print, sponsor Harrowfield Housing — Rental transferred $500.00 seed capital)
- day 56: media operating in Harrowfield: Harrowfield Print News (medium print, staff 5, stance Industrial Bloc)
- day 56: Harrowfield Print News files high-grievance news from Harrowfield (grievance 0.95, delay 1 days)
