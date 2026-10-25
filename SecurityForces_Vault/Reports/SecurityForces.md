# Security forces

This layer WRAPS vespera/security.py (it reuses its patrol fraction and response-level framing) and adds the institution around a force.  Force cash, supply stocks, prison costs, and oversight fines are this layer's ledgers, seeded as documented primitives; they are never added to a backbone total, and backbone ledgers are never mutated.  Staff are allocated from (capped by) the demographics labour supply but are NOT subtracted from backbone construction labour ledgers, which validate on their own identities.  Layer prison population and backbone court detention overlap by design (layer cases include imported backbone crime disputes) and must NEVER be summed into a single total.

## Forces by town

- military Valdris: operating, formed day 3, staff 150 (trained 150, trainees 0), target 150, loyalty 0.72, readiness 1.00, effectiveness 85.7, patrol 21.4, cash $11,558.45
- police Harrowfield: operating, formed day 3, staff 20 (trained 20, trainees 0), target 20, loyalty 0.87, readiness 0.65, effectiveness 12.9, patrol 3.2, cash $4,237.14
- police Ironbridge: operating, formed day 3, staff 40 (trained 40, trainees 0), target 40, loyalty 0.87, readiness 0.65, effectiveness 25.6, patrol 6.4, cash $4,698.72
- police Lakeside: operating, formed day 3, staff 30 (trained 30, trainees 0), target 30, loyalty 0.87, readiness 0.65, effectiveness 19.5, patrol 4.9, cash $4,599.87
- police Northfield County New Town 2: operating, formed day 38, staff 5 (trained 5, trainees 0), target 5, loyalty 0.84, readiness 0.65, effectiveness 3.3, patrol 0.8, cash $1,677.71
- police Southport County New Town 1: operating, formed day 20, staff 5 (trained 5, trainees 0), target 5, loyalty 0.84, readiness 0.65, effectiveness 3.4, patrol 0.9, cash $1,964.15

## Supply backbone (per force, end of run)

- military Valdris: stocks {'equipment': 177.5, 'vehicles': 14.8, 'fuel': 216.8, 'food': 610.0, 'uniforms': 74.0, 'consumables': 140.0}, procured {'equipment': 692.3, 'vehicles': 20.0, 'fuel': 524.4, 'food': 8237.0, 'uniforms': 357.9, 'consumables': 829.7}, consumed {'equipment': 354.9, 'vehicles': 7.2, 'fuel': 357.7, 'food': 7097.0, 'uniforms': 293.9, 'consumables': 709.7}, procurement cost $9,931.57, shortage days {'equipment': 0, 'vehicles': 0, 'fuel': 0, 'food': 0, 'uniforms': 0, 'consumables': 0}, shortage factor today 1.00
- police Harrowfield: stocks {'equipment': 35.0, 'vehicles': 2.0, 'fuel': 13.9, 'food': 90.0, 'uniforms': 11.6, 'consumables': 23.0}, procured {'equipment': 37.2, 'vehicles': 1.4, 'fuel': 247.9, 'food': 1144.0, 'uniforms': 46.5, 'consumables': 127.4}, consumed {'equipment': 62.2, 'vehicles': 1.4, 'fuel': 284.0, 'food': 1244.0, 'uniforms': 44.9, 'consumables': 124.4}, procurement cost $1,303.14, shortage days {'equipment': 0, 'vehicles': 0, 'fuel': 0, 'food': 0, 'uniforms': 0, 'consumables': 0}, shortage factor today 1.00
- police Ironbridge: stocks {'equipment': 55.0, 'vehicles': 4.0, 'fuel': 57.8, 'food': 170.0, 'uniforms': 21.2, 'consumables': 41.0}, procured {'equipment': 86.7, 'vehicles': 4.5, 'fuel': 266.5, 'food': 2414.0, 'uniforms': 100.9, 'consumables': 264.4}, consumed {'equipment': 121.7, 'vehicles': 2.5, 'fuel': 258.7, 'food': 2434.0, 'uniforms': 89.7, 'consumables': 243.4}, procurement cost $2,663.34, shortage days {'equipment': 0, 'vehicles': 0, 'fuel': 0, 'food': 0, 'uniforms': 0, 'consumables': 0}, shortage factor today 1.00
- police Lakeside: stocks {'equipment': 45.0, 'vehicles': 3.0, 'fuel': 43.4, 'food': 130.0, 'uniforms': 16.4, 'consumables': 32.0}, procured {'equipment': 56.2, 'vehicles': 2.9, 'fuel': 314.4, 'food': 1764.0, 'uniforms': 73.9, 'consumables': 194.4}, consumed {'equipment': 91.2, 'vehicles': 2.0, 'fuel': 321.1, 'food': 1824.0, 'uniforms': 67.5, 'consumables': 182.4}, procurement cost $2,018.09, shortage days {'equipment': 0, 'vehicles': 0, 'fuel': 0, 'food': 0, 'uniforms': 0, 'consumables': 0}, shortage factor today 1.00
- police Northfield County New Town 2: stocks {'equipment': 11.2, 'vehicles': 2.0, 'fuel': 13.9, 'food': 35.0, 'uniforms': 4.4, 'consumables': 9.5}, procured {'equipment': 0.0, 'vehicles': 0.7, 'fuel': 0.9, 'food': 100.0, 'uniforms': 2.9, 'consumables': 7.0}, consumed {'equipment': 8.8, 'vehicles': 0.7, 'fuel': 37.0, 'food': 175.0, 'uniforms': 8.5, 'consumables': 17.5}, procurement cost $138.60, shortage days {'equipment': 0, 'vehicles': 0, 'fuel': 0, 'food': 0, 'uniforms': 0, 'consumables': 0}, shortage factor today 1.00
- police Southport County New Town 1: stocks {'equipment': 17.5, 'vehicles': 2.0, 'fuel': 13.9, 'food': 35.0, 'uniforms': 4.4, 'consumables': 9.5}, procured {'equipment': 0.8, 'vehicles': 1.1, 'fuel': 18.9, 'food': 150.0, 'uniforms': 4.7, 'consumables': 16.0}, consumed {'equipment': 13.2, 'vehicles': 1.1, 'fuel': 55.0, 'food': 265.0, 'uniforms': 10.3, 'consumables': 26.5}, procurement cost $233.50, shortage days {'equipment': 0, 'vehicles': 0, 'fuel': 0, 'food': 0, 'uniforms': 0, 'consumables': 0}, shortage factor today 1.00

## Training pipeline

- military Valdris: graduates 152, training quality avg 0.79, training capacity 37, instructors 15, trainees in pipeline 0 (effectiveness 0.25 each, vs trained at quality)
- police Harrowfield: graduates 20, training quality avg 0.74, training capacity 5, instructors 2, trainees in pipeline 0 (effectiveness 0.25 each, vs trained at quality)
- police Ironbridge: graduates 41, training quality avg 0.74, training capacity 10, instructors 4, trainees in pipeline 0 (effectiveness 0.25 each, vs trained at quality)
- police Lakeside: graduates 31, training quality avg 0.75, training capacity 7, instructors 3, trainees in pipeline 0 (effectiveness 0.25 each, vs trained at quality)
- police Northfield County New Town 2: graduates 5, training quality avg 0.81, training capacity 5, instructors 1, trainees in pipeline 0 (effectiveness 0.25 each, vs trained at quality)
- police Southport County New Town 1: graduates 5, training quality avg 0.81, training capacity 5, instructors 1, trainees in pipeline 0 (effectiveness 0.25 each, vs trained at quality)

## Bases and prisons

- Base Valdris: capacity 180, condition 1.00, maintenance $648.00, overcapacity days 0
- Base Harrowfield: capacity 24, condition 1.00, maintenance $86.40, overcapacity days 0
- Prison Harrowfield: capacity 40, population 1, admissions 4, releases 3, cost $37.00, overcrowding days 0
- Base Ironbridge: capacity 48, condition 1.00, maintenance $172.80, overcapacity days 0
- Prison Ironbridge: capacity 40, population 5, admissions 20, releases 15, cost $159.00, overcrowding days 0
- Base Lakeside: capacity 36, condition 1.00, maintenance $129.60, overcapacity days 0
- Prison Lakeside: capacity 40, population 2, admissions 7, releases 5, cost $49.00, overcrowding days 0
- Base Northfield County New Town 2: capacity 6, condition 1.00, maintenance $11.10, overcapacity days 0
- Prison Northfield County New Town 2: capacity 15, population 0, admissions 0, releases 0, cost $0.00, overcrowding days 0
- Base Southport County New Town 1: capacity 6, condition 1.00, maintenance $16.50, overcapacity days 0
- Prison Southport County New Town 1: capacity 15, population 1, admissions 2, releases 1, cost $13.00, overcrowding days 0

## Cases by stage

- acquitted: 16
- closed: 62
- court: 3
- dismissed: 1
- investigation: 4
- prison: 9

- Cases total: 95; by source: backbone_dispute 54, patrol 41

## Military deployments

- Day 12: crackdown to Ironbridge, staff 12, cost $72.00, tasks 7, status completed
- Day 12: crackdown to Harrowfield, staff 12, cost $72.00, tasks 7, status completed
- Day 12: relief to Lakeside, staff 12, cost $48.00, tasks 5, status completed
- Day 15: relief to Harrowfield, staff 20, cost $80.00, tasks 8, status completed
- Day 17: crackdown to Lakeside, staff 27, cost $162.00, tasks 16, status completed
- Day 18: relief to Southport County New Town 1, staff 20, cost $80.00, tasks 8, status completed
- Day 18: engineering to Southport County New Town 1, staff 20, cost $80.00, tasks 8, status completed
- Day 22: crackdown to Harrowfield, staff 30, cost $180.00, tasks 18, status completed
- Day 26: crackdown to Ironbridge, staff 30, cost $180.00, tasks 18, status completed
- Day 26: relief to Lakeside, staff 20, cost $80.00, tasks 8, status completed
- Day 28: crackdown to Lakeside, staff 30, cost $180.00, tasks 18, status completed
- Day 29: relief to Harrowfield, staff 20, cost $80.00, tasks 8, status completed
- Day 36: crackdown to Ironbridge, staff 30, cost $180.00, tasks 18, status completed
- Day 36: crackdown to Harrowfield, staff 30, cost $180.00, tasks 18, status completed
- Day 36: relief to Northfield County New Town 2, staff 20, cost $80.00, tasks 8, status completed
- Day 36: engineering to Northfield County New Town 2, staff 20, cost $80.00, tasks 8, status completed
- Day 38: crackdown to Lakeside, staff 30, cost $180.00, tasks 18, status completed
- Day 41: relief to Lakeside, staff 20, cost $80.00, tasks 8, status completed
- Day 43: relief to Harrowfield, staff 20, cost $80.00, tasks 8, status completed
- Day 46: crackdown to Ironbridge, staff 30, cost $180.00, tasks 18, status completed
- Day 48: crackdown to Lakeside, staff 30, cost $180.00, tasks 18, status completed
- Day 51: crackdown to Harrowfield, staff 30, cost $180.00, tasks 18, status completed
- Day 55: relief to Lakeside, staff 20, cost $80.00, tasks 8, status completed
- Day 56: crackdown to Ironbridge, staff 30, cost $180.00, tasks 18, status completed
- Day 57: relief to Harrowfield, staff 20, cost $80.00, tasks 8, status completed
- Day 59: crackdown to Lakeside, staff 30, cost $180.00, tasks 18, status completed
- Day 62: crackdown to Harrowfield, staff 30, cost $180.00, tasks 18, status completed
- Day 69: crackdown to Lakeside, staff 30, cost $180.00, tasks 18, status completed
- Day 71: relief to Harrowfield, staff 20, cost $80.00, tasks 8, status completed
- Day 72: relief to Lakeside, staff 20, cost $80.00, tasks 8, status completed
- Day 73: crackdown to Harrowfield, staff 30, cost $180.00, tasks 18, status completed

## Oversight

- Day 8: bribe_influence in Harrowfield, outcome sanctioned, bribe payment (layer ledger) $168.94, fine $54.32, associated case case_0016
- Day 9: bribe_influence in Valdris, outcome cleared, bribe payment (layer ledger) $65.96, fine $0.00, associated case -
- Day 9: excessive_force in Harrowfield, outcome cleared, bribe payment (layer ledger) $0.00, fine $0.00, associated case -
- Day 12: misconduct in Ironbridge, outcome cleared, bribe payment (layer ledger) $0.00, fine $0.00, associated case -
- Day 17: excessive_force in Ironbridge, outcome sanctioned, bribe payment (layer ledger) $0.00, fine $159.14, associated case -
- Day 21: misconduct in Valdris, outcome sanctioned, bribe payment (layer ledger) $0.00, fine $191.68, associated case -
- Day 28: misconduct in Southport County New Town 1, outcome cleared, bribe payment (layer ledger) $0.00, fine $0.00, associated case -
- Day 49: misconduct in Valdris, outcome sanctioned, bribe payment (layer ledger) $0.00, fine $150.30, associated case -
- Day 55: excessive_force in Northfield County New Town 2, outcome sanctioned, bribe payment (layer ledger) $0.00, fine $130.97, associated case -
- Day 56: misconduct in Northfield County New Town 2, outcome sanctioned, bribe payment (layer ledger) $0.00, fine $141.62, associated case -
- Day 60: excessive_force in Southport County New Town 1, outcome sanctioned, bribe payment (layer ledger) $0.00, fine $125.51, associated case -
- Day 64: misconduct in Lakeside, outcome sanctioned, bribe payment (layer ledger) $0.00, fine $146.44, associated case -
- Day 66: misconduct in Southport County New Town 1, outcome sanctioned, bribe payment (layer ledger) $0.00, fine $197.34, associated case -
- Day 71: excessive_force in Valdris, outcome cleared, bribe payment (layer ledger) $0.00, fine $0.00, associated case -
- Day 74: misconduct in Valdris, outcome pending, bribe payment (layer ledger) $0.00, fine $0.00, associated case -
- Day 74: bribe_influence in Northfield County New Town 2, outcome pending, bribe payment (layer ledger) $66.76, fine $0.00, associated case -

## Logistics

- Shipments: 47 total, 47 delivered, 0 in transit; quantity shipped 760.0 units
- Via an operating transport company in the origin town: 0 shipments (the rest used the documented logistics ledger; the transport system is read, never mutated)

## Measured interactions

- Ironbridge: patrol effectiveness 6.4, cases filed 46, prison population 5
- Lakeside: patrol effectiveness 4.9, cases filed 20, prison population 2
- Harrowfield: patrol effectiveness 3.2, cases filed 21, prison population 1
- Layer grievance effect from crackdowns: 0.85 (layer ledger, NOT a backbone grievance change); layer trust effect from sanctions: -0.45 (layer ledger)

## Caveats

- Police corruption is modelled in this layer's oversight system, with payments as layer-ledger amounts, not as CorruptionWorld payments and not as backbone cash.
- Supply procurement is a procurement ledger, not a backbone company cash transfer, because backbone companies do not sell these specific stocks in the company system.
- A force with no base, and inter-town logistics for a supply type with no surplus donor, are proved in tests only where the run does not produce them; the run report states its zeros, it does not fill them.
- Bail is NOT built in this milestone: the existing court/prison prerequisites do not make it trivial, and it is not claimed.
