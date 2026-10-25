# Innovation / patents / R&D

Labs, researchers, projects, patents, and the productivity index are this layer's ledgers, never backbone totals.  Backbone population, skill index, and labour supply are read, never written.  Researchers/inventors are aggregate counts by town, never named individuals.  No real lab, company, or patent name or number is used as if it were simulated.

## Labs

- Formed: 5; operating at end: 5; closed: 0
- First operating lab in Harrowfield: day 3
- First operating lab in Ironbridge: day 3
- First operating lab in Lakeside: day 3
- First operating lab in Northfield County New Town 2: day 67
- First operating lab in Southport County New Town 1: day 49
- Labs by town: Harrowfield 1, Ironbridge 1, Lakeside 1, Northfield County New Town 2 1, Southport County New Town 1 1
- Researchers trained (operating): 11; researcher graduates (all): 11
- Researchers by town: Harrowfield 2, Ironbridge 4, Lakeside 3, Northfield County New Town 2 0, Southport County New Town 1 2
- Cash (operating): $21,940.50; grants $12,196.00; licensing $592.50

## Research projects

- Started: 25; completed: 20; active: 5
- Outcomes: breakthrough 20, incremental 0, failure 0
- Breakthroughs (communication): 7
- Breakthroughs (materials_energy): 6
- Breakthroughs (health): 4
- Breakthroughs (transport): 3
- First breakthrough in Harrowfield: day 19
- First breakthrough in Ironbridge: day 20
- First breakthrough in Lakeside: day 20
- First breakthrough in Southport County New Town 1: day 66
- Outcome rule: researcher effectiveness >= 0.60 -> breakthrough; >= 0.35 -> incremental; otherwise failure. Progress rate is 1.0 + 3.0*effectiveness per day against a 30.0 threshold; one active project per lab, cycling branches in order communication, materials_energy, health, transport.
- Project progress is this layer's own counter and is NEVER added to academia tech-tree research output, so a breakthrough is never double-counted as a tech-tree unlock.

## Patents

- Filed: 20; granted: 17; expired: 0; pending: 1; rejected: 2
- Licensing royalties total: $592.50 ($1.50/day per granted patent while its 360-day term runs)
- Grant rule: novelty is a deterministic md5 offset for the patent id, granted iff novelty >= 0.20, after a 5-day examination.  Holders are labs (holder kind 'lab'); patent ownership is not transferred into the companies registry or the families books.

## Binding effect (layer productivity index)

- Productivity = 1.0 + min(0.20, 0.02 * granted patents in town), where granted includes expired patents; the 1.0 baseline is the no-patent case.  This is a layer index, NOT a backbone company productivity write.
- Harrowfield: productivity 1.120
- Ironbridge: productivity 1.100
- Lakeside: productivity 1.100
- Northfield County New Town 2: productivity 1.000
- Southport County New Town 1: productivity 1.020

## Formation conditions

- Demand = population*0.02 + skill index*10; formation at demand >= 15.  Premises take 3 days; researchers train in 10 days; funding is a government grant only ($30/day + $8/day per trained researcher), so no dollar is counted both as government and as company funding. Lab closure rule: 10 consecutive days of negative cash.
