# Health system

Hospitals, disease, and doctors are this layer's ledgers, never backbone totals.  Clinic-demand reference (backbone health_services need rate) is NEVER summed with inpatient admissions.  Layer disease deaths are abstract and must never be summed with backbone demographics deaths.

## Hospitals by town

- Harrowfield: operating, formed day 3, beds 12 (occupied 0, occupancy 0.02), doctors 2 target 2 (effectiveness 0.83), nurses 4, support 2, cash $9,423.46, distress days 0
- Ironbridge: operating, formed day 3, beds 24 (occupied 1, occupancy 0.02), doctors 2 target 2 (effectiveness 0.67), nurses 8, support 4, cash $10,419.44, distress days 0
- Lakeside: operating, formed day 3, beds 18 (occupied 0, occupancy 0.02), doctors 2 target 2 (effectiveness 0.81), nurses 6, support 3, cash $9,913.95, distress days 0
- Northfield County New Town 2: operating, formed day 38, beds 10 (occupied 1, occupancy 0.14), doctors 2 target 2 (effectiveness 0.78), nurses 3, support 2, cash $4,901.66, distress days 0
- Southport County New Town 1: operating, formed day 20, beds 10 (occupied 1, occupancy 0.07), doctors 2 target 2 (effectiveness 0.79), nurses 3, support 2, cash $5,840.13, distress days 0

## Disease by town

- Harrowfield: cases 133, hospitalisations 18, recovered 128, layer deaths 3, turned away 0, active at end 3
- Ironbridge: cases 200, hospitalisations 26, recovered 190, layer deaths 4, turned away 0, active at end 6
- Lakeside: cases 139, hospitalisations 20, recovered 132, layer deaths 3, turned away 0, active at end 3
- Northfield County New Town 2: cases 142, hospitalisations 18, recovered 124, layer deaths 3, turned away 0, active at end 15
- Southport County New Town 1: cases 109, hospitalisations 15, recovered 99, layer deaths 2, turned away 0, active at end 7

## Disease by strain

- strain_a: cases 324, hospitalisations 32, recovered 310, layer deaths 3, turned away 0
- strain_b: cases 232, hospitalisations 35, recovered 215, layer deaths 5, turned away 0
- strain_c: cases 167, hospitalisations 31, recovered 148, layer deaths 6, turned away 0

## Totals and binding effects

- Cases 723; hospitalisations 97; recovered 673; layer deaths 15; turned away 0; active at end 35
- Clinic-demand reference cumulative: 10125 (backbone need rate, NEVER summed with admissions)
- Labour-days lost (layer): 2974
- First hospitals: {'Ironbridge': 3, 'Lakeside': 3, 'Harrowfield': 3, 'Southport County New Town 1': 20, 'Northfield County New Town 2': 38}
- First outbreaks: {('Ironbridge', 'strain_a'): 5, ('Lakeside', 'strain_b'): 5, ('Lakeside', 'strain_c'): 5, ('Harrowfield', 'strain_b'): 7, ('Lakeside', 'strain_a'): 8, ('Harrowfield', 'strain_c'): 8, ('Ironbridge', 'strain_c'): 12, ('Harrowfield', 'strain_a'): 12, ('Ironbridge', 'strain_b'): 20, ('Southport County New Town 1', 'strain_b'): 23, ('Southport County New Town 1', 'strain_c'): 32, ('Northfield County New Town 2', 'strain_b'): 40, ('Northfield County New Town 2', 'strain_a'): 41, ('Southport County New Town 1', 'strain_a'): 45, ('Northfield County New Town 2', 'strain_c'): 51}
