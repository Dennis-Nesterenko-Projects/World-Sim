# Religion and culture institutions

Congregations and cultural organisations are this layer's ledgers, never backbone totals.  Backbone grievance, population, and school unplaced counts are read, never written.  Members and leaders are aggregate counts by town, never named individuals.  No real religion, culture, or festival name is used as if it were simulated.

## Organisations

- Formed: 8; operating at end: 26; closed: 0; merged away: 0
- Religious operating: 13, members 8,891; cultural operating: 13, members 7,109
- First operating cultural in Harrowfield: day 3
- First operating religious in Harrowfield: day 3
- First operating cultural in Ironbridge: day 3
- First operating religious in Ironbridge: day 3
- First operating cultural in Lakeside: day 3
- First operating religious in Lakeside: day 3
- First operating cultural in Southport County New Town 1: day 62
- First operating religious in Southport County New Town 1: day 62
- Members by town: Harrowfield 3,651, Ironbridge 6,992, Lakeside 5,250, Northfield County New Town 2 0, Southport County New Town 1 108
- Leaders trained (operating): 183; leader graduates (all): 183
- Cash (operating): $30,830.63; donations $32,704.09; event donations $1,909.77

## Events

- Events total: 67 (religious 33, cultural 34); attendance total 19,098
- Events are held every 15 days by each operating organisation: attendance is 50% of members, donations $0.10 per attendee.

## Emergence and change

- Splits: 18; merges: 0; dissolutions: 0
- Split rule: members >= 200 and >= 90% of capacity, then the organisation halves (members, cash, leaders) and a second operating organisation with its own premises at the parent's capacity is created with the split half as its seed, so both halves sit at ~45% of capacity and do not re-split immediately.
- Merge rule: two operating organisations of the same kind in the same town, both below 20% of capacity, merge into the first (members capped at capacity, cash recorded as merge-in).
- Dissolution rule: 10 consecutive days of negative cash closes an organisation.

## Binding effects (layer indices)

- Cohesion = 0.50 + 0.30*member_share + 0.05*min(1, events/10); grievance (layer) = backbone grievance - 0.05*member_share - 0.002*events; trust (layer) = 0.60 + 0.03*member_share + 0.001*events, where member_share is town members / population.
- Harrowfield: cohesion 0.752, grievance layer 0.873 vs backbone 0.955, trust layer 0.644
- Ironbridge: cohesion 0.736, grievance layer 0.764 vs backbone 0.836, trust layer 0.639
- Lakeside: cohesion 0.739, grievance layer 0.881 vs backbone 0.955, trust layer 0.640
- Northfield County New Town 2: cohesion 0.500, grievance layer 0.500 vs backbone 0.500, trust layer 0.600
- Southport County New Town 1: cohesion 0.539, grievance layer 0.491 vs backbone 0.500, trust layer 0.605

## Formation conditions

- Demand = population*0.01 + grievance*population*0.01 + unplaced children*0.05; formation at demand >= 20. Settlement grievance is the documented 0.50 fallback (governments layer tracks only backbone towns). Northfield County New Town 2 ends the run at demand ~19.1 and forms nothing — reported, not filled. Members are memberships per organisation, not unique persons. Capacity is 10% of population (religious) or 8% (cultural); premises take 3 days; leaders train in 5 days; member growth is 8% of the capacity gap per day scaled by leader effectiveness (0.5 + 0.5*effectiveness), plus 1 per day.
