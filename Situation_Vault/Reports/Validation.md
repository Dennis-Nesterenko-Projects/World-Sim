# Validation

- Passed: True
- Gaps: 0

## Gaps

- none

## Checks

- vehicles: manufactured 39 - scrapped 0 = live 39
- passengers: generated 1799.3 = delivered 1371.1 + in transit 259.9 + queued 168.2
- goods: generated 362.4 = delivered 269.1 + in transit 48.4 + queued 45.0
- personal: generated 543.7 = delivered 256.0 + in transit 36.7 + queued 251.0
- cash ledgers reconcile: manufacturers, operators, private pools, fuel fund, road fund, supplier
- roads: 6 segments, condition in [0, 1]
- in-transit vehicles excluded from present capacity by construction (present_vehicles filters location)
- labour wiring Ironbridge: wired pool 5273, demo supply 5271
- labour wiring Lakeside: wired pool 3949, demo supply 3947
- labour wiring Harrowfield: wired pool 2626, demo supply 2624
- school intakes recorded: 0
- settlement companies promoted: 2, registry lookups 36/36
- station fire Ironbridge: cash $2,996.10 reconciles (seed $2,000 + allocations $2,400.00 - costs)
- station ambulance Ironbridge: cash $2,410.60 reconciles (seed $1,500 + allocations $2,040.00 - costs)
- station rescue Ironbridge: cash $1,935.50 reconciles (seed $1,200 + allocations $1,500.00 - costs)
- station fire Lakeside: cash $2,945.80 reconciles (seed $2,000 + allocations $1,950.00 - costs)
- station ambulance Lakeside: cash $2,236.70 reconciles (seed $1,500 + allocations $1,680.00 - costs)
- station rescue Lakeside: cash $1,772.40 reconciles (seed $1,200 + allocations $1,275.00 - costs)
- station fire Harrowfield: cash $2,689.90 reconciles (seed $2,000 + allocations $1,500.00 - costs)
- station ambulance Harrowfield: cash $2,098.30 reconciles (seed $1,500 + allocations $1,320.00 - costs)
- station rescue Harrowfield: cash $1,733.60 reconciles (seed $1,200 + allocations $1,050.00 - costs)
- station fire Southport County New Town 1: cash $1,252.80 reconciles (seed $1,000 + allocations $338.00 - costs)
- station ambulance Southport County New Town 1: cash $1,037.30 reconciles (seed $800 + allocations $338.00 - costs)
- station rescue Southport County New Town 1: cash $836.90 reconciles (seed $600 + allocations $338.00 - costs)
- incidents accounted: 100 total, 0 still queued
- fire history: 23 records for 23 fire incidents
- hospital Ironbridge: cash $7,327.14 reconciles (seed $5,000 + allocations $2,940.00 + fees $134.04 - costs)
- hospital Lakeside: cash $7,106.29 reconciles (seed $5,000 + allocations $2,580.00 + fees $131.92 - costs)
- hospital Harrowfield: cash $6,877.83 reconciles (seed $5,000 + allocations $2,220.00 + fees $111.73 - costs)
- hospital Southport County New Town 1: cash $3,319.97 reconciles (seed $2,500 + allocations $910.00 + fees $15.94 - costs)
- disease totals: {'cases': 340.5956532126396, 'hospitalisations': 39.361988642431584, 'recovered': 260.92858698244794, 'deaths': 6.618090707417006, 'turned_away': 0.0, 'active': 73.04897552277465, 'community': 66.7498118001593, 'hospitalised': 6.299163722615352}
- school Ironbridge/primary: cash $24,401.63 reconciles (seed $5,000 + allocations $23,639.81 - costs)
- school Ironbridge/secondary: cash $14,233.33 reconciles (seed $5,000 + allocations $11,759.91 - costs)
- school Lakeside/primary: cash $19,583.85 reconciles (seed $5,000 + allocations $18,029.86 - costs)
- school Lakeside/secondary: cash $12,028.37 reconciles (seed $5,000 + allocations $9,119.93 - costs)
- school Harrowfield/primary: cash $14,851.57 reconciles (seed $5,000 + allocations $12,419.91 - costs)
- school Harrowfield/secondary: cash $9,927.41 reconciles (seed $5,000 + allocations $6,479.96 - costs)
- school Southport County New Town 1/primary: cash $3,276.39 reconciles (seed $2,500 + allocations $853.85 - costs)
- school Southport County New Town 1/secondary: cash $3,123.45 reconciles (seed $2,500 + allocations $677.11 - costs)
- education totals: {'schools': 8, 'operating': 8, 'capacity': 5025.491298953367, 'enrolled': 5025.491298953367, 'enrolled_cum': 5025.491298953367, 'graduates': 0.0, 'skill_points': 0.0, 'skill_index': 0.0, 'trade_feed': 0.0, 'unplaced_today': 913.0620481348785, 'unplaced_days_cum': 26683.91789642222, 'teachers': 102.0, 'teacher_graduates': 102, 'support': 100.0}
- fund pension/country/all: balance $33,315.96 reconciles (seed $20,000 + in $126,981.78 - payments $113,665.81)
- fund unemployment/state/all: balance $46,280.51 reconciles (seed $10,000 + in $36,280.51 - payments $0.00)
- fund welfare/town/Ironbridge: balance $16,542.50 reconciles (seed $5,000 + in $15,792.99 - payments $4,250.49)
- fund welfare/town/Lakeside: balance $14,033.24 reconciles (seed $5,000 + in $12,216.11 - payments $3,182.87)
- fund welfare/town/Harrowfield: balance $11,523.98 reconciles (seed $5,000 + in $8,639.22 - payments $2,115.24)
- fund welfare/town/Southport County New Town 1: balance $5,763.36 reconciles (seed $5,000 + in $901.68 - payments $138.32)
- safety-net totals: {'pensioners': 3797.081754929764, 'pension_payments': 113665.81496168098, 'pension_contributions': 126981.7798273383, 'pension_balance': 33315.96486565735, 'pension_shortfall_days': 0, 'claimants_active': 0, 'claimants_cum': 0, 'claimants_expired': 0, 'unemployment_payments': 0.0, 'unemployment_contributions': 36280.50852209667, 'unemployment_balance': 46280.508522096665, 'unemployment_shortfall_days': 0, 'welfare_recipients': 456.53102406743926, 'welfare_payments': 9686.921630090781, 'welfare_allocations': 37550.00000000001, 'welfare_balance': 47863.07836990921, 'welfare_shortfall_days': 0, 'benefit_income_total': 123352.73659177177, 'long_term_pool': 0.0, 'first_pension_day': 1, 'first_claim_day': 0, 'first_welfare_day': 1}
- environment totals: {'rain_days': 67.0, 'storm_days': 6.0, 'flood_days': 1.0, 'drought_days': 20.0, 'drought_episodes': 3.0, 'timber_scarce_days': 0.0, 'eco_forest': 2764.1787343835736, 'eco_forest_collapsed': 0.0, 'eco_farmland': 2108.5611504676713, 'eco_farmland_collapsed': 0.0, 'eco_water_body': 1610.7041057490826, 'eco_water_body_collapsed': 0.0, 'eco_wildlife': 1453.1336526832226, 'eco_wildlife_collapsed': 0.0, 'pollution_avg': 0.8143158261618508, 'pollution_max': 2.7372594632794813, 'water_total': 31110.61643069728, 'timber_total': 20554.334012424544, 'soil_total': 32051.12748931128, 'utility_multiplier_max': 1.264934722572408, 'construction_multiplier_max': 1.0, 'health_factor_max': 1.0068431486581988, 'starved_days_total': 0.0, 'seasons_seen': 1.0}
- weather by town: {'Ironbridge': {'rain_days': 17.0, 'storm_days': 0.0, 'flood_days': 0.0, 'drought_days': 11.0, 'drought_episodes': 1.0, 'temperature': 7.933795901419083, 'rainfall': 4.056572654215293, 'season': 'Spring', 'pollution': 2.7372594632794813, 'utility_multiplier': 1.264934722572408, 'construction_multiplier': 1.0, 'health_factor': 1.0068431486581988}, 'Lakeside': {'rain_days': 17.0, 'storm_days': 2.0, 'flood_days': 0.0, 'drought_days': 9.0, 'drought_episodes': 2.0, 'temperature': 5.0776561780082226, 'rainfall': 3.3251694554861624, 'season': 'Spring', 'pollution': 0.0, 'utility_multiplier': 1.1427699490424053, 'construction_multiplier': 1.0, 'health_factor': 1.0}, 'Harrowfield': {'rain_days': 24.0, 'storm_days': 4.0, 'flood_days': 1.0, 'drought_days': 0.0, 'drought_episodes': 0.0, 'temperature': 5.5863834687942635, 'rainfall': 4.36792507768002, 'season': 'Spring', 'pollution': 0.0, 'utility_multiplier': 1.0, 'construction_multiplier': 1.0, 'health_factor': 1.0}, 'Southport County New Town 1': {'rain_days': 9.0, 'storm_days': 0.0, 'flood_days': 0.0, 'drought_days': 0.0, 'drought_episodes': 0.0, 'temperature': 6.456261720102345, 'rainfall': 1.6904404185098745, 'season': 'Spring', 'pollution': 0.5200038413679219, 'utility_multiplier': 1.0, 'construction_multiplier': 1.0, 'health_factor': 1.0013000096034197}}
- infrastructure totals: {'rail_formed': 6.0, 'rail_operating': 6.0, 'rail_cash': 55673.06626904069, 'air_formed': 6.0, 'air_operating': 6.0, 'air_cash': 56550.25643799698, 'airport_formed': 4.0, 'airport_operating': 3.0, 'airport_cash': 18560.0, 'port_formed': 4.0, 'port_operating': 4.0, 'port_cash': 27992.549159237788, 'transit_formed': 4.0, 'transit_operating': 4.0, 'transit_cash': 32977.99465655972, 'postal_formed': 4.0, 'postal_operating': 4.0, 'postal_cash': 22400.65276135261, 'rail_pax_generated': 4449.048473975079, 'rail_pax_delivered': 3314.4926235791477, 'rail_pax_queued': 1134.5558503959317, 'rail_goods_generated': 13148.48, 'rail_goods_delivered': 8851.899641956354, 'rail_goods_queued': 4296.580358043648, 'air_pax_generated': 1400.6416912552459, 'air_pax_delivered': 1288.2495777717168, 'air_pax_queued': 112.39211348352917, 'air_goods_generated': 3123.2799999999997, 'air_goods_delivered': 1780.5880127020273, 'air_goods_queued': 1342.6919872979727, 'port_goods_generated': 6687.080000000001, 'port_goods_delivered': 4596.274579618888, 'port_goods_queued': 2090.8054203811107, 'transit_rides_generated': 21714.239999999998, 'transit_rides_delivered': 17467.493320699657, 'transit_unmet': 4246.746679300339, 'labour_access_avg': 0.9421688437052451, 'mail_generated': 10857.119999999999, 'mail_delivered': 8491.63190338151, 'mail_expired': 145.96888061015324, 'mail_queued': 2219.5192160083384, 'mail_avg_delay_days': 4.491454675748658, 'total_cash': 214154.5192841878, 'total_revenue': 104446.32703199999, 'total_costs': 30291.80774781221, 'total_staff_trained': 222.0}
- first operating: {'airport:Ironbridge': 6, 'port:Ironbridge': 5, 'transit:Ironbridge': 3, 'postal:Ironbridge': 3, 'airport:Lakeside': 6, 'port:Lakeside': 5, 'transit:Lakeside': 3, 'postal:Lakeside': 3, 'airport:Harrowfield': 6, 'port:Harrowfield': 5, 'transit:Harrowfield': 3, 'postal:Harrowfield': 3, 'rail:Ironbridge—Lakeside': 4, 'air:Ironbridge—Lakeside': 5, 'rail:Ironbridge—Harrowfield': 4, 'air:Ironbridge—Harrowfield': 5, 'rail:Lakeside—Harrowfield': 4, 'air:Lakeside—Harrowfield': 5, 'rail:Ironbridge—Southport County New Town 1': 21, 'air:Ironbridge—Southport County New Town 1': 22, 'rail:Lakeside—Southport County New Town 1': 21, 'air:Lakeside—Southport County New Town 1': 22, 'rail:Harrowfield—Southport County New Town 1': 21, 'air:Harrowfield—Southport County New Town 1': 22, 'port:Southport County New Town 1': 30, 'transit:Southport County New Town 1': 28, 'postal:Southport County New Town 1': 28}
- economy: wage bill $22,551.82 vs flat $30,069.10; index end 108.7997; debt owed $0.00; dissolutions 0
- religion: 6 operating organisations, 4,067 members, 12 events, 0 splits, 0 merges, 0 dissolutions
- innovation: 3 operating labs, 9 researchers, 6 projects completed, 2 patents granted, $16.50 licensing
- individualisation: 7 operating pop landlords, 7 active tenants, 196 individual travellers delivered of 233 generated, $359.10 pop landlord rent
- integration: labour allocated 1603.2 of supply 12091.2 (claims 1603.2, shortage 0.0); deaths register 19.4 (naive 40.0, eliminated 20.6); graduates injected 0.0 (skill index 0.000); fire applied 0.0133 condition
