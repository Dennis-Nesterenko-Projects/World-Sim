# Registry gate diff (Valdris-only, 75 days)

Gate: ZERO diff vs the pre-refactor baseline except the registry_metadata allowlist.

RESULT: FAIL — 23 diffs:

- .bail_posted: baseline=15.0 this=18.0
- .capital: baseline=34585.93001065279 this=36003.22522656329
- .capital_rounded: baseline=34585.93 this=36003.23
- .governments.country_valdris.revenue_total: baseline=85013.22477885075 this=84935.01269627274
- .governments.country_valdris.spending_total: baseline=49322.71894558839 this=49322.71714600139
- .governments.country_valdris.treasury: baseline=155690.5058332425 this=155612.2955502525
- .governments.county_northfield.revenue_total: baseline=31096.547147167075 this=31055.628526580094
- .governments.county_northfield.spending_total: baseline=9326.500725964952 this=9326.498925503747
- .governments.county_northfield.treasury: baseline=36770.04642120204 this=36729.12960107615
- .governments.county_southport.revenue_total: baseline=5106.721524678467 this=5113.027591465519
- .governments.county_southport.spending_total: baseline=9251.052066813518 this=9251.050868254466
- .governments.county_southport.treasury: baseline=10855.669457865128 this=10861.976723211195
- .governments.state_central_province.revenue_total: baseline=53223.42292610851 this=53176.4956765621
- .governments.state_central_province.spending_total: baseline=19078.184000733392 this=19078.182201146403
- .governments.state_central_province.treasury: baseline=64145.23892537352 this=64098.31347541393
- .governments.town_harrowfield.revenue_total: baseline=2670.77820474834 this=2774.6848307852633
- .governments.town_harrowfield.treasury: baseline=-525.6496562298697 this=-421.74303019294626
- .governments.town_ironbridge.revenue_total: baseline=38496.19495192556 this=39637.41109133536
- .governments.town_ironbridge.spending_total: baseline=11311.676941270262 this=11361.660904785867
- .governments.town_ironbridge.treasury: baseline=32184.518010656528 this=33275.750186550526
- .governments.town_lakeside.revenue_total: baseline=3499.2350272169847 this=3193.7615164263357
- .governments.town_lakeside.treasury: baseline=-2715.8624400430435 this=-3021.335950833693
- .leg.leg_wages: baseline=212.3674506576018 this=212.36606357308423
