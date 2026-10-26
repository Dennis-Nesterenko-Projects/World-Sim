# CALIB provenance — GT USA pilot

Every filled value, with library section, source, publisher, URL, and vintage. Nothing here is filled from memory or a search snippet.

## CALIB:US-payer-shares

- Library section: health/education/welfare, section 1 source 3
- Source: AHRQ MEPS Statistical Brief #396, National Health Care Expenses in the U.S. Civilian Noninstitutionalized Population, 2010
- Publisher: Agency for Healthcare Research and Quality (MEPS)
- URL: https://meps.ahrq.gov:443/data_files/publications/st396/draft/stat396.shtml
- Vintage: 2010 reference year; MEPS universe (civilian noninstitutionalized), NOT the NHE universe

## CALIB:US-cost-sharing

- Library section: health/education/welfare, section 1 sources 3-5
- Source: MEPS Brief #396 (out-of-pocket 14.2% of expenses); Census CPS Income, Poverty, and Health Insurance Coverage 2010 (uninsured 16.3%, employer-based coverage 55.3% — coverage rates, NOT payment shares, overlapping and never added)
- Publisher: AHRQ (MEPS); U.S. Census Bureau (CPS); HHS ASPE (cross-check)
- URL: https://meps.ahrq.gov:443/data_files/publications/st396/draft/stat396.shtml ; https://www.census.gov/newsroom/releases/archives/income_wealth/cb11-157.html ; https://aspe.hhs.gov/reports/overview-uninsured-united-states-summary-2012-current-population-survey-report-0
- Vintage: Calendar year 2010 (CPS March 2011 collection)

## CALIB:US-cohort-mix (PARTIAL)

- Library section: census/demographics, section 1 sources S1-S4
- Source: 2010 Census apportionment release; 2010 Census Demographic Profile; Households and Families 2010 (C2010BR-14); 2010 Census urban areas release
- Publisher: U.S. Census Bureau
- URL: https://www.census.gov/newsroom/releases/archives/2010_census/cb10-cn93.html ; https://www.census.gov/newsroom/releases/archives/2010_census/cb11-cn144.html ; https://www.census.gov/library/publications/2012/dec/c2010br-14.html ; https://www.census.gov/newsroom/releases/archives/2010_census/cb12-50.html
- Vintage: 1 April 2010 census count

## CALIB:US-sector-shares (REFERENCE ONLY)

- Library section: materials/industry, section 2 source 1
- Source: GDP by Industry — value added by industry (BEA via Economic Report of the President Table B-8 vintage)
- Publisher: U.S. Bureau of Economic Analysis
- URL: https://www.govinfo.gov/content/pkg/ERP-2019/pdf/ERP-2019-table8.pdf
- Vintage: 2010, current dollars (ERP 2019 vintage; STAN 2018 gives $1,808bn manufacturing as a revision check — not averaged)

## CALIB:US-resource-weights (REFERENCE ONLY)

- Library section: resources/energy, full source table sources 1-5
- Source: USGS Mineral Commodity Summaries 2011; USGS MCS 2014 (revised iron ore); EIA Annual Coal Report 2010; EIA proved reserves 2010
- Publisher: U.S. Geological Survey; U.S. Energy Information Administration
- URL: https://pubs.usgs.gov/publication/mineral2011 ; https://www.eia.gov/coal/review ; https://www.Eia.Gov/Todayinenergy/detail.php?id=7370
- Vintage: 2010 (MCS 2011 column estimated 'e'; coal preliminary; reserves released 1 Aug 2012)

## CALIB:US-energy-mix

- Library section: resources/energy, cross-country figures + full source table source 3
- Source: EIA Total Energy / Monthly Energy Review / SEDS Table CT1
- Publisher: U.S. Energy Information Administration
- URL: https://www.eia.gov/state/seds/sep_use/total/pdf/use_us.pdf
- Vintage: 2010 production shares (current SEDS/MER vintage revises history; quadrillion-Btu unit to be confirmed in EIA Table 1.2 before hard-coding elsewhere — recorded here as the library states it)

## CALIB:US-deposit-cap

- Library section: money/banking, source table source 5
- Source: CRS In Focus summarising FDIC data (bank failures / problem banks / Deposit Insurance Fund)
- Publisher: Congressional Research Service (FDIC data as summarised)
- URL: https://www.congress.gov/crs-product/IF10055
- Vintage: End-2010; Dodd-Frank (2010) raised the cap $100,000 -> $250,000

## CALIB:US-tax-legs (PARTIAL: federal leg only)

- Library section: money/banking, source table source 6 (+ source 9 for grants)
- Source: Historical Tables / Economic Report of the President tables (federal receipts by source); Statistical Abstract 2011 (federal grants to state/local)
- Publisher: U.S. Office of Management and Budget (via FRASER/GPO); U.S. Census Bureau (Statistical Abstract); BEA via FRED
- URL: http://fraser.stlouisfed.org/docs/publications/ERP/pages/8450_2010-2014.pdf ; https://www2.census.gov/prod2/2011pubs/11statab/fedgov.pdf
- Vintage: FY2010 actual (federal FY = Oct 2009-Sep 2010, NOT calendar 2010); grants 2010 figure labelled 'est.'

## CALIB:US-welfare (PARTIAL: caseloads + benefit levels only)

- Library section: health/education/welfare, section 3 sources 30-32
- Source: HHS ACF TANF Caseload Factsheet (Sept 2011); HHS ASPE Welfare Indicators Fourteenth Report; SSA SSI Annual Statistical Report 2010 + SSI Monthly Statistics 2010
- Publisher: HHS Administration for Children and Families; HHS ASPE; Social Security Administration
- URL: https://peerta.acf.hhs.gov/sites/default/files/uploaded_files/UnitedStates%209-2-11.pdf ; https://aspe.hhs.gov/reports/welfare-indicators-risk-factors-fourteenth-report-congress-0 ; http://socialsecurity.gov/policy/docs/statcomps/ssi_asr/2010/ssi_asr10.pdf
- Vintage: December 2010 stocks (TANF/SNAP/SSI); TANF median grant family of three $431/month 2010; SSI average ~$501/month

## CALIB:US-school-funding (PARTIAL)

- Library section: health/education/welfare, section 2 sources 21-22
- Source: NCES Digest Table 236.80/236.15 (per-pupil expenditures); NCES Revenues and Expenditures for Public School Districts, SY 2009-10 (findings)
- Publisher: National Center for Education Statistics
- URL: https://nces.ed.gov/programs/digest/d13/tables/dt13_236.80.asp ; https://nces.ed.gov/pubs2013/201301307/findings.asp
- Vintage: School year 2009-10 / FY2010 (NOT calendar 2010); federal revenue $75.3bn includes ARRA spike — not a permanent share

## CALIB:US-grant-form (PARTIAL: flow + derived share only)

- Library section: money/banking, source table source 9
- Source: Statistical Abstract of the United States 2011 (federal government section) + BEA government consumption via FRED
- Publisher: U.S. Census Bureau (Statistical Abstract); BEA via FRED
- URL: https://www2.census.gov/prod2/2011pubs/11statab/fedgov.pdf ; https://fred.stlouisfed.org/data/A991RC1Q027SBEA
- Vintage: 2010 grants figure labelled 'est.'; match rate NOT in the library — unfilled (see UNFILLED_CALIB)


# Filled values

- Payer shares (MEPS + library residual): {'private_insurance': 0.401, 'medicare': 0.257, 'out_of_pocket_household': 0.142, 'medicaid_chip': 0.104, 'other_payers_residual': 0.096}
- Federal receipt mix (derived from published $m): {'individual_income_tax': 0.4155, 'corporation_income_tax': 0.0885, 'social_insurance_retirement': 0.3999, 'other_receipts_residual': 0.0961}
- Grant share of federal receipts (derived 404300/2162724): 0.1869
- Energy mix (EIA): {'coal': 0.3038, 'natural_gas_dry': 0.3006, 'crude_oil': 0.1601, 'nuclear': 0.1163, 'biomass': 0.0628, 'natural_gas_plant_liquids': 0.0373, 'hydroelectric': 0.0122, 'wind': 0.0045, 'geothermal': 0.0015, 'solar': 0.0009}
- Deposit insurance cap: $250,000


# UNFILLED placeholders (blocking pulls)


## CALIB:US-cohort-mix (age-band shares, births/deaths/migration split, household-type shares)

- Why unfilled: Library census section flags all three missing: national ACS 2010 1-year age/household shares not verified (only a metro mirror copy returned); 2010 national births/deaths/net-migration split not quoted from an official PEP table; DP-1 race/Hispanic counts not verified from an official snippet; household-type mix not quoted nationally.
- Pull that fills it: Pull Census DP-1, national ACS S0201/DP02/DP05, and PEP components tables directly from census.gov.

## CALIB:US-tax-legs (state/local/property tier shares, assessed roll)

- Why unfilled: Library money section gap 3: Census state/local finances detail not extracted (only NIPA consumption + federal grants); no assessed property roll is in the library or the engine.
- Pull that fills it: Pull Census Bureau Annual Survey of State & Local Government Finances for 2010 by tier, and a property-roll source, before any tier-leg share is computed.

## CALIB:US-welfare (Social Security / UI replacement rates, UI duration)

- Why unfilled: Library welfare section gives caseload stocks and benefit levels (TANF/SNAP/SSI) but no earnings-linked replacement rate or UI duration for Social Security / state UI.
- Pull that fills it: Pull SSA OASDI average-benefit / replacement-rate tables and ETA UI average weekly benefit + duration tables.

## CALIB:US-school-funding (revenue shares by level)

- Why unfilled: NCES findings state revenue shares by level exist but the library excerpt quotes only the federal $ amount ($75.3bn), not the federal/state/local percentages.
- Pull that fills it: Pull the NCES district-finance findings table's revenue-share columns for FY2010 directly.

## CALIB:US-cb-mandate (numeric mandate target)

- Why unfilled: Library money section gives the policy-rate path (target range 0-0.25% flat through 2010, midpoint 0.125%) but no mandate-target figure is quoted from a Fed source in the library.
- Pull that fills it: Pull the Federal Reserve mandate statement / Monetary Policy Report target discussion for 2010; do not assert a 2% target for 2010 from memory (formal adoption was later).

## CALIB:US-connected-share

- Why unfilled: Library transport/infrastructure section explicitly flags country-level 2010 telecom values NOT directly retrieved: only world and developed-nation aggregates were returned.
- Pull that fills it: Pull ITU World Telecommunication/ICT Indicators country tables or World Bank WDI IT.CEL.SETS.P2 / IT.NET.USER.P2 (ITU-sourced) for the USA.

## CALIB:telecom-rebase-formula

- Why unfilled: No re-basing formula is in the library; the 1995 signal (population x 0.01 + enterprises x 2.0) is the only formula the engine supplies.
- Pull that fills it: Derive the formula from the filled country connected shares once CALIB:US/CA/AU-connected-share are filled; until then telecom stays NOT_REBASED (Phase 0 telecom_rebase status).

## CALIB:US-grant-form (match rate / conditions)

- Why unfilled: Library gives the grants flow ($404.3bn, est.) but no match rate or condition structure.
- Pull that fills it: Pull OMB/Census grant-program tables giving match rates and conditions by program for FY2010.
