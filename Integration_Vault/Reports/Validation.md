# Validation

- Passed: True
- Gaps: 0

## Gaps

- none

## Checks

- vehicles: manufactured 55 - scrapped 0 = live 55
- passengers: generated 6989.4 = delivered 6317.8 + in transit 223.4 + queued 448.2
- goods: generated 1395.1 = delivered 1247.2 + in transit 45.8 + queued 102.0
- personal: generated 2092.7 = delivered 828.5 + in transit 20.7 + queued 1243.5
- cash ledgers reconcile: manufacturers, operators, private pools, fuel fund, road fund, supplier
- roads: 10 segments, condition in [0, 1]
- in-transit vehicles excluded from present capacity by construction (present_vehicles filters location)
- labour wiring Ironbridge: wired pool 5040, demo supply 5036
- labour wiring Lakeside: wired pool 3737, demo supply 3733
- labour wiring Harrowfield: wired pool 2434, demo supply 2430
- school intakes recorded: 8
- settlement companies promoted: 6, registry lookups 460/460
- station fire Ironbridge: cash $3,531.60 reconciles (seed $2,000 + allocations $6,000.00 - costs)
- station ambulance Ironbridge: cash $2,854.80 reconciles (seed $1,500 + allocations $5,100.00 - costs)
- station rescue Ironbridge: cash $2,321.25 reconciles (seed $1,200 + allocations $3,750.00 - costs)
- station fire Lakeside: cash $3,522.55 reconciles (seed $2,000 + allocations $4,875.00 - costs)
- station ambulance Lakeside: cash $2,645.60 reconciles (seed $1,500 + allocations $4,200.00 - costs)
- station rescue Lakeside: cash $2,171.78 reconciles (seed $1,200 + allocations $3,187.50 - costs)
- station fire Harrowfield: cash $3,279.65 reconciles (seed $2,000 + allocations $3,750.00 - costs)
- station ambulance Harrowfield: cash $2,549.90 reconciles (seed $1,500 + allocations $3,300.00 - costs)
- station rescue Harrowfield: cash $2,304.60 reconciles (seed $1,200 + allocations $2,625.00 - costs)
- station fire Southport County New Town 1: cash $1,914.80 reconciles (seed $1,000 + allocations $1,508.00 - costs)
- station ambulance Southport County New Town 1: cash $1,647.80 reconciles (seed $800 + allocations $1,508.00 - costs)
- station rescue Southport County New Town 1: cash $1,382.90 reconciles (seed $600 + allocations $1,508.00 - costs)
- station fire Northfield County New Town 2: cash $1,658.00 reconciles (seed $1,000 + allocations $1,040.00 - costs)
- station ambulance Northfield County New Town 2: cash $1,331.00 reconciles (seed $800 + allocations $1,040.00 - costs)
- station rescue Northfield County New Town 2: cash $1,152.10 reconciles (seed $600 + allocations $1,040.00 - costs)
- incidents accounted: 371 total, 0 still queued
- fire history: 76 records for 76 fire incidents
- hospital Ironbridge: cash $10,419.44 reconciles (seed $5,000 + allocations $7,350.00 + fees $263.90 - costs)
- hospital Lakeside: cash $9,913.95 reconciles (seed $5,000 + allocations $6,450.00 + fees $204.48 - costs)
- hospital Harrowfield: cash $9,423.46 reconciles (seed $5,000 + allocations $5,550.00 + fees $180.18 - costs)
- hospital Southport County New Town 1: cash $5,840.13 reconciles (seed $2,500 + allocations $4,060.00 + fees $145.82 - costs)
- hospital Northfield County New Town 2: cash $4,901.66 reconciles (seed $2,500 + allocations $2,800.00 + fees $178.32 - costs)
- disease totals: {'cases': 722.992041094162, 'hospitalisations': 97.27026427498008, 'recovered': 673.350010761397, 'deaths': 14.882268944913227, 'turned_away': 0.0, 'active': 34.75976138785169, 'community': 31.502595764590314, 'hospitalised': 3.2571656232613755}
- school Ironbridge/primary: cash $48,313.83 reconciles (seed $5,000 + allocations $59,099.53 - costs)
- school Ironbridge/secondary: cash $24,812.27 reconciles (seed $5,000 + allocations $29,399.78 - costs)
- school Lakeside/primary: cash $37,296.62 reconciles (seed $5,000 + allocations $45,074.65 - costs)
- school Lakeside/secondary: cash $20,284.71 reconciles (seed $5,000 + allocations $22,799.83 - costs)
- school Harrowfield/primary: cash $27,000.92 reconciles (seed $5,000 + allocations $31,049.77 - costs)
- school Harrowfield/secondary: cash $16,078.14 reconciles (seed $5,000 + allocations $16,199.89 - costs)
- school Southport County New Town 1/primary: cash $5,778.09 reconciles (seed $2,500 + allocations $3,809.50 - costs)
- school Southport County New Town 1/secondary: cash $5,099.60 reconciles (seed $2,500 + allocations $3,020.94 - costs)
- school Northfield County New Town 2/primary: cash $4,778.01 reconciles (seed $2,500 + allocations $2,627.24 - costs)
- school Northfield County New Town 2/secondary: cash $4,309.74 reconciles (seed $2,500 + allocations $2,083.41 - costs)
- education totals: {'schools': 10, 'operating': 10, 'capacity': 5101.024000513587, 'enrolled': 5101.024000513587, 'enrolled_cum': 13543.849382755243, 'graduates': 8442.825382241655, 'skill_points': 6545.354241932309, 'skill_index': 0.7752563798961872, 'trade_feed': 6545.354241932309, 'unplaced_today': 835.4853615129674, 'unplaced_days_cum': 64671.18591688429, 'teachers': 218.0, 'teacher_graduates': 218, 'support': 107.0}
- fund pension/country/all: balance $52,258.52 reconciles (seed $20,000 + in $317,363.11 - payments $285,104.59)
- fund unemployment/state/all: balance $97,388.77 reconciles (seed $10,000 + in $90,675.17 - payments $3,286.40)
- fund welfare/town/Ironbridge: balance $35,827.38 reconciles (seed $5,000 + in $38,648.14 - payments $7,820.77)
- fund welfare/town/Lakeside: balance $29,095.87 reconciles (seed $5,000 + in $29,822.39 - payments $5,726.52)
- fund welfare/town/Harrowfield: balance $22,364.38 reconciles (seed $5,000 + in $20,996.59 - payments $3,632.21)
- fund welfare/town/Southport County New Town 1: balance $8,302.36 reconciles (seed $5,000 + in $4,649.28 - payments $1,346.92)
- fund welfare/town/Northfield County New Town 2: balance $7,330.30 reconciles (seed $5,000 + in $3,033.60 - payments $703.30)
- safety-net totals: {'pensioners': 3822.0028827880365, 'pension_payments': 285104.58550549165, 'pension_contributions': 317363.1103404469, 'pension_balance': 52258.524834955504, 'pension_shortfall_days': 0, 'claimants_active': 205.39999999999998, 'claimants_cum': 205.39999999999998, 'claimants_expired': 0, 'unemployment_payments': 3286.400000000001, 'unemployment_contributions': 90675.17438298496, 'unemployment_balance': 97388.77438298514, 'unemployment_shortfall_days': 0, 'welfare_recipients': 417.7426807564837, 'welfare_payments': 19229.718049441202, 'welfare_allocations': 97150.0, 'welfare_balance': 102920.28195055878, 'welfare_shortfall_days': 0, 'benefit_income_total': 307620.70355493284, 'long_term_pool': 0.0, 'first_pension_day': 1, 'first_claim_day': 56, 'first_welfare_day': 1}
- environment totals: {'rain_days': 217.0, 'storm_days': 29.0, 'flood_days': 17.0, 'drought_days': 55.0, 'drought_episodes': 11.0, 'timber_scarce_days': 25.0, 'eco_forest': 3269.908987792734, 'eco_forest_collapsed': 0.0, 'eco_farmland': 2785.3542696232007, 'eco_farmland_collapsed': 0.0, 'eco_water_body': 2181.094206468135, 'eco_water_body_collapsed': 0.0, 'eco_wildlife': 2011.306667121507, 'eco_wildlife_collapsed': 0.0, 'pollution_avg': 10.022814025527646, 'pollution_max': 28.63125610136388, 'water_total': 31316.71881187939, 'timber_total': 25479.51477769958, 'soil_total': 40160.46796964719, 'utility_multiplier_max': 1.3710967686579345, 'construction_multiplier_max': 1.047446365435625, 'health_factor_max': 1.0715781402534097, 'starved_days_total': 0.0, 'seasons_seen': 1.0}
- weather by town: {'Ironbridge': {'rain_days': 48.0, 'storm_days': 6.0, 'flood_days': 3.0, 'drought_days': 11.0, 'drought_episodes': 1.0, 'temperature': 11.839499111044802, 'rainfall': 1.467333102257007, 'season': 'Spring', 'pollution': 28.63125610136388, 'utility_multiplier': 1.3710967686579345, 'construction_multiplier': 1.047446365435625, 'health_factor': 1.0715781402534097}, 'Lakeside': {'rain_days': 47.0, 'storm_days': 6.0, 'flood_days': 1.0, 'drought_days': 20.0, 'drought_episodes': 3.0, 'temperature': 10.376240076379673, 'rainfall': 3.773204762683702, 'season': 'Spring', 'pollution': 11.87799097412939, 'utility_multiplier': 1.3521614600845322, 'construction_multiplier': 1.0, 'health_factor': 1.0296949774353235}, 'Harrowfield': {'rain_days': 51.0, 'storm_days': 7.0, 'flood_days': 4.0, 'drought_days': 19.0, 'drought_episodes': 3.0, 'temperature': 9.58821377500594, 'rainfall': 4.031014526052343, 'season': 'Spring', 'pollution': 9.604823052144958, 'utility_multiplier': 1.0, 'construction_multiplier': 1.0, 'health_factor': 1.0240120576303624}, 'Southport County New Town 1': {'rain_days': 41.0, 'storm_days': 3.0, 'flood_days': 3.0, 'drought_days': 3.0, 'drought_episodes': 2.0, 'temperature': 8.895750163359278, 'rainfall': 4.564285350411437, 'season': 'Spring', 'pollution': 0.0, 'utility_multiplier': 1.0, 'construction_multiplier': 1.0, 'health_factor': 1.0}, 'Northfield County New Town 2': {'rain_days': 30.0, 'storm_days': 7.0, 'flood_days': 6.0, 'drought_days': 2.0, 'drought_episodes': 2.0, 'temperature': 10.111053726689438, 'rainfall': 0.6679323887761375, 'season': 'Spring', 'pollution': 0.0, 'utility_multiplier': 1.0, 'construction_multiplier': 1.0, 'health_factor': 1.0}}
- infrastructure totals: {'rail_formed': 10.0, 'rail_operating': 10.0, 'rail_cash': 182147.26355728274, 'air_formed': 10.0, 'air_operating': 10.0, 'air_cash': 184141.31724756848, 'airport_formed': 5.0, 'airport_operating': 5.0, 'airport_cash': 19460.0, 'port_formed': 5.0, 'port_operating': 5.0, 'port_cash': 48333.30570044959, 'transit_formed': 5.0, 'transit_operating': 5.0, 'transit_cash': 61969.58447307362, 'postal_formed': 5.0, 'postal_operating': 5.0, 'postal_cash': 31042.69333906882, 'rail_pax_generated': 19603.00260715452, 'rail_pax_delivered': 17678.579953343997, 'rail_pax_queued': 1924.4226538105258, 'rail_goods_generated': 50043.2, 'rail_goods_delivered': 43366.43584482321, 'rail_goods_queued': 6676.764155176799, 'air_pax_generated': 6413.018534652739, 'air_pax_delivered': 6401.25820141199, 'air_pax_queued': 11.760333240748327, 'air_goods_generated': 12290.199999999999, 'air_goods_delivered': 9699.556540717547, 'air_goods_queued': 2590.6434592824507, 'port_goods_generated': 18774.159999999996, 'port_goods_delivered': 13922.652850224813, 'port_goods_queued': 4851.507149775185, 'transit_rides_generated': 58008.48, 'transit_rides_delivered': 50591.98059134208, 'transit_unmet': 7416.499408657916, 'labour_access_avg': 0.9701715578111486, 'mail_generated': 29004.24, 'mail_delivered': 23866.73334767204, 'mail_expired': 2779.5330523279777, 'mail_queued': 2357.9736000000003, 'mail_avg_delay_days': 5.769244290841723, 'total_cash': 527094.1643174433, 'total_revenue': 455942.02400404646, 'total_costs': 128847.85968660309, 'total_staff_trained': 370.0}
- first operating: {'airport:Ironbridge': 6, 'port:Ironbridge': 5, 'transit:Ironbridge': 3, 'postal:Ironbridge': 3, 'airport:Lakeside': 6, 'port:Lakeside': 5, 'transit:Lakeside': 3, 'postal:Lakeside': 3, 'airport:Harrowfield': 6, 'port:Harrowfield': 5, 'transit:Harrowfield': 3, 'postal:Harrowfield': 3, 'rail:Ironbridge—Lakeside': 4, 'air:Ironbridge—Lakeside': 5, 'rail:Ironbridge—Harrowfield': 4, 'air:Ironbridge—Harrowfield': 5, 'rail:Lakeside—Harrowfield': 4, 'air:Lakeside—Harrowfield': 5, 'rail:Ironbridge—Southport County New Town 1': 21, 'air:Ironbridge—Southport County New Town 1': 22, 'rail:Lakeside—Southport County New Town 1': 21, 'air:Lakeside—Southport County New Town 1': 22, 'rail:Harrowfield—Southport County New Town 1': 21, 'air:Harrowfield—Southport County New Town 1': 22, 'airport:Southport County New Town 1': 31, 'port:Southport County New Town 1': 30, 'transit:Southport County New Town 1': 28, 'postal:Southport County New Town 1': 28, 'rail:Ironbridge—Northfield County New Town 2': 39, 'air:Ironbridge—Northfield County New Town 2': 40, 'rail:Lakeside—Northfield County New Town 2': 39, 'air:Lakeside—Northfield County New Town 2': 40, 'rail:Harrowfield—Northfield County New Town 2': 39, 'air:Harrowfield—Northfield County New Town 2': 40, 'rail:Southport County New Town 1—Northfield County New Town 2': 39, 'air:Southport County New Town 1—Northfield County New Town 2': 40, 'airport:Northfield County New Town 2': 49, 'port:Northfield County New Town 2': 48, 'transit:Northfield County New Town 2': 46, 'postal:Northfield County New Town 2': 46}
- economy: wage bill $151,130.97 vs flat $160,021.89; index end 104.9991; debt owed $2,813.87; dissolutions 0
- religion: 26 operating organisations, 16,000 members, 67 events, 18 splits, 0 merges, 0 dissolutions
- innovation: 5 operating labs, 11 researchers, 20 projects completed, 17 patents granted, $592.50 licensing
- individualisation: 8 operating pop landlords, 7 active tenants, 929 individual travellers delivered of 995 generated, $1,020.30 pop landlord rent
- integration: labour allocated 4481.8 of supply 12084.3 (claims 4481.8, shortage 0.0); deaths register 48.7 (naive 105.6, eliminated 56.9); graduates injected 8442.8 (skill index 0.775); fire applied 0.0316 condition
