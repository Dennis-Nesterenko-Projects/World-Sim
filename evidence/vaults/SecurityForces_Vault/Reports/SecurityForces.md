# Security forces

This layer WRAPS world_sim/security.py (it reuses its patrol fraction and response-level framing) and adds the institution around a force.  Force cash, supply stocks, prison costs, and oversight fines are this layer's ledgers, seeded as documented primitives; they are never added to a backbone total, and backbone ledgers are never mutated.  Staff are allocated from (capped by) the demographics labour supply but are NOT subtracted from backbone construction labour ledgers, which validate on their own identities.  Layer prison population and backbone court detention overlap by design (layer cases include imported backbone crime disputes) and must NEVER be summed into a single total.

## Forces by town

- military Stonemont: operating, formed day 3, staff 149 (trained 149, trainees 0), target 150, loyalty 0.77, readiness 1.00, effectiveness 91.0, patrol 22.8, cash $12,120.58
- police Brenford County New Town 1: operating, formed day 20, staff 5 (trained 5, trainees 0), target 5, loyalty 0.78, readiness 0.65, effectiveness 3.2, patrol 0.8, cash $1,901.97
- police Corshire: operating, formed day 3, staff 20 (trained 20, trainees 0), target 20, loyalty 0.87, readiness 0.65, effectiveness 12.9, patrol 3.2, cash $4,300.14
- police Fenley: operating, formed day 3, staff 40 (trained 40, trainees 0), target 40, loyalty 0.87, readiness 0.65, effectiveness 25.6, patrol 6.4, cash $4,369.34
- police Thornwick County New Town 2: operating, formed day 38, staff 5 (trained 5, trainees 0), target 5, loyalty 0.90, readiness 0.65, effectiveness 3.5, patrol 0.9, cash $1,950.30
- police Wenland: operating, formed day 3, staff 30 (trained 30, trainees 0), target 30, loyalty 0.87, readiness 0.65, effectiveness 19.5, patrol 4.9, cash $4,619.85

## Supply backbone (per force, end of run)

- military Stonemont: stocks {'equipment': 177.5, 'vehicles': 14.8, 'fuel': 216.8, 'food': 610.0, 'uniforms': 74.0, 'consumables': 140.0}, procured {'equipment': 693.8, 'vehicles': 20.0, 'fuel': 525.8, 'food': 8265.0, 'uniforms': 356.5, 'consumables': 832.5}, consumed {'equipment': 356.2, 'vehicles': 7.2, 'fuel': 359.1, 'food': 7125.0, 'uniforms': 292.5, 'consumables': 712.5}, procurement cost $9,951.05, shortage days {'equipment': 0, 'vehicles': 0, 'fuel': 0, 'food': 0, 'uniforms': 0, 'consumables': 0}, shortage factor today 1.00
- police Brenford County New Town 1: stocks {'equipment': 17.5, 'vehicles': 2.0, 'fuel': 13.9, 'food': 35.0, 'uniforms': 4.4, 'consumables': 9.5}, procured {'equipment': 0.8, 'vehicles': 1.1, 'fuel': 18.9, 'food': 150.0, 'uniforms': 4.7, 'consumables': 16.0}, consumed {'equipment': 13.2, 'vehicles': 1.1, 'fuel': 55.0, 'food': 265.0, 'uniforms': 10.3, 'consumables': 26.5}, procurement cost $233.50, shortage days {'equipment': 0, 'vehicles': 0, 'fuel': 0, 'food': 0, 'uniforms': 0, 'consumables': 0}, shortage factor today 1.00
- police Corshire: stocks {'equipment': 35.0, 'vehicles': 2.0, 'fuel': 28.9, 'food': 90.0, 'uniforms': 11.6, 'consumables': 23.0}, procured {'equipment': 37.2, 'vehicles': 1.4, 'fuel': 202.9, 'food': 1144.0, 'uniforms': 46.5, 'consumables': 127.4}, consumed {'equipment': 62.2, 'vehicles': 1.4, 'fuel': 224.0, 'food': 1244.0, 'uniforms': 44.9, 'consumables': 124.4}, procurement cost $1,258.14, shortage days {'equipment': 0, 'vehicles': 0, 'fuel': 0, 'food': 0, 'uniforms': 0, 'consumables': 0}, shortage factor today 1.00
- police Fenley: stocks {'equipment': 55.0, 'vehicles': 4.0, 'fuel': 57.8, 'food': 170.0, 'uniforms': 21.2, 'consumables': 41.0}, procured {'equipment': 86.7, 'vehicles': 4.5, 'fuel': 296.5, 'food': 2414.0, 'uniforms': 100.9, 'consumables': 264.4}, consumed {'equipment': 121.7, 'vehicles': 2.5, 'fuel': 288.7, 'food': 2434.0, 'uniforms': 89.7, 'consumables': 243.4}, procurement cost $2,693.34, shortage days {'equipment': 0, 'vehicles': 0, 'fuel': 0, 'food': 0, 'uniforms': 0, 'consumables': 0}, shortage factor today 1.00
- police Thornwick County New Town 2: stocks {'equipment': 11.2, 'vehicles': 2.0, 'fuel': 13.9, 'food': 35.0, 'uniforms': 4.4, 'consumables': 9.5}, procured {'equipment': 0.0, 'vehicles': 0.7, 'fuel': 0.9, 'food': 100.0, 'uniforms': 2.9, 'consumables': 7.0}, consumed {'equipment': 8.8, 'vehicles': 0.7, 'fuel': 37.0, 'food': 175.0, 'uniforms': 8.5, 'consumables': 17.5}, procurement cost $138.60, shortage days {'equipment': 0, 'vehicles': 0, 'fuel': 0, 'food': 0, 'uniforms': 0, 'consumables': 0}, shortage factor today 1.00
- police Wenland: stocks {'equipment': 45.0, 'vehicles': 3.0, 'fuel': 43.4, 'food': 130.0, 'uniforms': 16.4, 'consumables': 32.0}, procured {'equipment': 56.2, 'vehicles': 2.9, 'fuel': 284.4, 'food': 1764.0, 'uniforms': 73.9, 'consumables': 194.4}, consumed {'equipment': 91.2, 'vehicles': 2.0, 'fuel': 291.1, 'food': 1824.0, 'uniforms': 67.5, 'consumables': 182.4}, procurement cost $1,988.09, shortage days {'equipment': 0, 'vehicles': 0, 'fuel': 0, 'food': 0, 'uniforms': 0, 'consumables': 0}, shortage factor today 1.00

## Training pipeline

- military Stonemont: graduates 150, training quality avg 0.79, training capacity 37, instructors 14, trainees in pipeline 0 (effectiveness 0.25 each, vs trained at quality)
- police Brenford County New Town 1: graduates 5, training quality avg 0.81, training capacity 5, instructors 1, trainees in pipeline 0 (effectiveness 0.25 each, vs trained at quality)
- police Corshire: graduates 20, training quality avg 0.74, training capacity 5, instructors 2, trainees in pipeline 0 (effectiveness 0.25 each, vs trained at quality)
- police Fenley: graduates 41, training quality avg 0.74, training capacity 10, instructors 4, trainees in pipeline 0 (effectiveness 0.25 each, vs trained at quality)
- police Thornwick County New Town 2: graduates 5, training quality avg 0.81, training capacity 5, instructors 1, trainees in pipeline 0 (effectiveness 0.25 each, vs trained at quality)
- police Wenland: graduates 31, training quality avg 0.75, training capacity 7, instructors 3, trainees in pipeline 0 (effectiveness 0.25 each, vs trained at quality)

## Bases and prisons

- Base Stonemont: capacity 180, condition 1.00, maintenance $648.00, overcapacity days 0
- Base Brenford County New Town 1: capacity 6, condition 1.00, maintenance $16.50, overcapacity days 0
- Prison Brenford County New Town 1: capacity 15, population 0, admissions 0, releases 0, cost $0.00, overcrowding days 0
- Base Corshire: capacity 24, condition 1.00, maintenance $86.40, overcapacity days 0
- Prison Corshire: capacity 40, population 0, admissions 6, releases 6, cost $59.00, overcrowding days 0
- Base Fenley: capacity 48, condition 1.00, maintenance $172.80, overcapacity days 0
- Prison Fenley: capacity 40, population 5, admissions 20, releases 15, cost $143.00, overcrowding days 0
- Base Thornwick County New Town 2: capacity 6, condition 1.00, maintenance $11.10, overcapacity days 0
- Prison Thornwick County New Town 2: capacity 15, population 0, admissions 0, releases 0, cost $0.00, overcrowding days 0
- Base Wenland: capacity 36, condition 1.00, maintenance $129.60, overcapacity days 0
- Prison Wenland: capacity 40, population 0, admissions 6, releases 6, cost $46.00, overcrowding days 0

## Cases by stage

- acquitted: 20
- arrested: 3
- closed: 71
- court: 2
- dismissed: 1
- investigation: 12
- prison: 5

- Cases total: 114; by source: backbone_dispute 77, patrol 37

## Military deployments

- Day 12: crackdown to Fenley, staff 12, cost $72.00, tasks 7, status completed
- Day 12: crackdown to Corshire, staff 12, cost $72.00, tasks 7, status completed
- Day 12: relief to Wenland, staff 12, cost $48.00, tasks 5, status completed
- Day 15: relief to Corshire, staff 20, cost $80.00, tasks 8, status completed
- Day 17: crackdown to Wenland, staff 27, cost $162.00, tasks 16, status completed
- Day 18: relief to Brenford County New Town 1, staff 20, cost $80.00, tasks 8, status completed
- Day 18: engineering to Brenford County New Town 1, staff 20, cost $80.00, tasks 8, status completed
- Day 22: crackdown to Fenley, staff 30, cost $180.00, tasks 18, status completed
- Day 22: crackdown to Corshire, staff 30, cost $180.00, tasks 18, status completed
- Day 26: relief to Wenland, staff 20, cost $80.00, tasks 8, status completed
- Day 28: crackdown to Wenland, staff 30, cost $180.00, tasks 18, status completed
- Day 29: relief to Corshire, staff 20, cost $80.00, tasks 8, status completed
- Day 32: crackdown to Corshire, staff 30, cost $180.00, tasks 18, status completed
- Day 33: crackdown to Fenley, staff 30, cost $180.00, tasks 18, status completed
- Day 36: relief to Thornwick County New Town 2, staff 20, cost $80.00, tasks 8, status completed
- Day 36: engineering to Thornwick County New Town 2, staff 20, cost $80.00, tasks 8, status completed
- Day 40: relief to Wenland, staff 20, cost $80.00, tasks 8, status completed
- Day 42: crackdown to Corshire, staff 30, cost $180.00, tasks 18, status completed
- Day 43: crackdown to Fenley, staff 30, cost $180.00, tasks 18, status completed
- Day 45: relief to Corshire, staff 20, cost $80.00, tasks 8, status completed
- Day 52: crackdown to Wenland, staff 30, cost $180.00, tasks 18, status completed
- Day 53: crackdown to Fenley, staff 30, cost $180.00, tasks 18, status completed
- Day 55: relief to Wenland, staff 20, cost $80.00, tasks 8, status completed
- Day 59: relief to Corshire, staff 20, cost $80.00, tasks 8, status completed
- Day 62: crackdown to Wenland, staff 30, cost $180.00, tasks 18, status completed
- Day 64: crackdown to Fenley, staff 30, cost $180.00, tasks 18, status completed
- Day 69: relief to Wenland, staff 20, cost $80.00, tasks 8, status completed
- Day 72: crackdown to Wenland, staff 30, cost $180.00, tasks 18, status completed
- Day 73: relief to Corshire, staff 20, cost $80.00, tasks 8, status completed

## Oversight

- Day 8: bribe_influence in Corshire, outcome sanctioned, bribe payment (layer ledger) $168.94, fine $54.32, associated case case_0022
- Day 9: bribe_influence in Stonemont, outcome cleared, bribe payment (layer ledger) $65.96, fine $0.00, associated case -
- Day 9: excessive_force in Corshire, outcome cleared, bribe payment (layer ledger) $0.00, fine $0.00, associated case -
- Day 12: misconduct in Fenley, outcome cleared, bribe payment (layer ledger) $0.00, fine $0.00, associated case -
- Day 17: excessive_force in Fenley, outcome sanctioned, bribe payment (layer ledger) $0.00, fine $199.52, associated case -
- Day 21: misconduct in Stonemont, outcome cleared, bribe payment (layer ledger) $0.00, fine $0.00, associated case -
- Day 34: misconduct in Brenford County New Town 1, outcome sanctioned, bribe payment (layer ledger) $0.00, fine $144.59, associated case -
- Day 49: misconduct in Stonemont, outcome cleared, bribe payment (layer ledger) $0.00, fine $0.00, associated case -
- Day 53: bribe_influence in Brenford County New Town 1, outcome sanctioned, bribe payment (layer ledger) $134.34, fine $130.97, associated case -
- Day 54: excessive_force in Brenford County New Town 1, outcome sanctioned, bribe payment (layer ledger) $0.00, fine $141.62, associated case -
- Day 58: bribe_influence in Thornwick County New Town 2, outcome cleared, bribe payment (layer ledger) $110.88, fine $0.00, associated case -
- Day 60: excessive_force in Brenford County New Town 1, outcome cleared, bribe payment (layer ledger) $0.00, fine $0.00, associated case -
- Day 63: excessive_force in Brenford County New Town 1, outcome sanctioned, bribe payment (layer ledger) $0.00, fine $55.85, associated case -
- Day 64: misconduct in Wenland, outcome sanctioned, bribe payment (layer ledger) $0.00, fine $114.46, associated case -
- Day 65: excessive_force in Brenford County New Town 1, outcome cleared, bribe payment (layer ledger) $0.00, fine $0.00, associated case -
- Day 71: excessive_force in Stonemont, outcome sanctioned, bribe payment (layer ledger) $0.00, fine $166.37, associated case -
- Day 74: misconduct in Stonemont, outcome pending, bribe payment (layer ledger) $0.00, fine $0.00, associated case -

## Logistics

- Shipments: 47 total, 47 delivered, 0 in transit; quantity shipped 760.0 units
- Via an operating transport company in the origin town: 0 shipments (the rest used the documented logistics ledger; the transport system is read, never mutated)

## Measured interactions

- Fenley: patrol effectiveness 6.4, cases filed 67, prison population 5
- Wenland: patrol effectiveness 4.9, cases filed 25, prison population 0
- Corshire: patrol effectiveness 3.2, cases filed 19, prison population 0
- Layer grievance effect from crackdowns: 0.75 (layer ledger, NOT a backbone grievance change); layer trust effect from sanctions: -0.40 (layer ledger)

## Caveats

- Police corruption is modelled in this layer's oversight system, with payments as layer-ledger amounts, not as CorruptionWorld payments and not as backbone cash.
- Supply procurement is a procurement ledger, not a backbone company cash transfer, because backbone companies do not sell these specific stocks in the company system.
- A force with no base, and inter-town logistics for a supply type with no surplus donor, are proved in tests only where the run does not produce them; the run report states its zeros, it does not fill them.
- Bail is NOT built in this milestone: the existing court/prison prerequisites do not make it trivial, and it is not claimed.
