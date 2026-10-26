# CALIB provenance — Canada pilot
## CALIB:CA-cohort-mix
- status: FILLED (outcome check only, not an input)
- value: Total 34,005,274 at 1 July 2010; 0-14 ~16.5%, 65-74 ~7.6% (5-year shares); household size 2.5 (2011 proxy); urban/population-centre share ~81% (2011 proxy); 2010 growth +375,600 (+1.1%): births 382,000, deaths 250,800, natural increase 131,200, net international migration 244,400.
- library_section: 1. Census and demographics, Canada (S11, S14, S15, S16)
- source: Statistics Canada, Annual Demographic Estimates Table 2.1-1 (cat. 91-215-X); 2011 Census dwelling/household tables; Annual/Quarterly Demographic Estimates components of growth 2010; 'Canada goes urban'.
- publisher: Statistics Canada
- url: https://www150.statcan.gc.ca/n1/pub/91-215-x/2016000/t512-eng.htm ; https://www150.statcan.gc.ca/n1/pub/91-002-x/2010004/part-partie1-eng.htm ; https://www150.statcan.gc.ca/pub/11-630-x/11-630-x2015004-eng.htm
- vintage: 1 July 2010 estimate (S11, postcensal re-issue); 2011 Census figures labelled 2011 PROXY, not 2010. 75+ age groups flagged INCOMPLETE in library (not in the retrieved S11 excerpt) — no 65+ share is computed here.

## CALIB:CA-sector-shares
- status: PARTIAL (outcome check only)
- value: Manufacturing GDP ~12.9% of all-industries GDP (159,137 / 1,234,468 chained 2002 $m); mining + oil & gas extraction 54,036m (~4.4%). No full workforce-share table by sector was extracted.
- library_section: 3. Materials, industry, manufacturing, Canada (Source 12)
- source: Statistics Canada, GDP by Industry (15-001-X).
- publisher: Statistics Canada
- url: https://www150.statcan.gc.ca/n1/pub/15-001-x/2011005/t003-eng.htm
- vintage: 2010, chained (2002) dollars, two vintages A/B (159,137m / 159,528m — vintage A used).

## CALIB:CA-resource-weights
- status: PARTIAL (outcome check only; draw tendencies not settable from a wrapper, so nothing is forced)
- value: Mineral anchors (StatCan Table 9.8, 2010, table units as published): iron ore 36,058 (shipments note), gold 91,024, silver 559,571, zinc 606. Forest composition (FRA 2010): primary 53%, planted 3%.
- library_section: 2. Natural resources and energy, Canada (Sources 15, 25); 3. Materials (Source 12 note)
- source: Statistics Canada, Canadian Economic Observer Table 9.8; FAO Global Forest Resources Assessment 2010.
- publisher: Statistics Canada; Food and Agriculture Organization
- url: https://www150.statcan.gc.ca/n1/pub/11-010-x/2011006/t048-eng.htm ; https://www.fao.org/4/al157e/al157e.pdf
- vintage: 2010 annual (Table 9.8); FRA 2010. NRCan annual table (2013 file parameter) gives DIFFERENT totals and is NOT used — see library Trap/vintage note.

## CALIB:CA-energy-mix
- status: FILLED WITH DEFINITION STATED (secondary-inclusive, not primary-only)
- value: RESD 2010 production shares: crude 29.3%, gas 28.4%, refined products 21.9%, primary electricity 7.5%, coal 7.1% (total ~21,213 PJ).
- library_section: 2. Natural resources and energy, Canada (Sources 10, 11)
- source: Statistics Canada, Report on Energy Supply and Demand in Canada (RESD) via The Daily, 13 Jan 2012; NRCan Energy Use Data Handbook reconciliation.
- publisher: Statistics Canada; Natural Resources Canada
- url: https://www.statcan.gc.ca:443/daily-quotidien/120113/dq120113b-eng.htm ; https://oee.rncan.gc.ca/corporate/statistics/neud/dpa/tableshandbook2/reconciliation.cfm?attr=4
- vintage: Calendar 2010, RESD presentation. SECONDARY-INCLUSIVE definition (Trap 3): refined products double-count crude already counted upstream. Primary-only shares must be derived via the NRCan reconciliation full table — pending, so these shares are reported with their definition, never as primary shares.

## CALIB:CA-deposit-cap
- status: UNFILLED
- value: None. No CDIC deposit-insurance cap figure was extracted in the library (money domain gaps: OSFI primary and CDIC releases not returned with verbatim URLs).
- library_section: 4. Money, banking, government finance (gaps)
- source: None in library.
- publisher: —
- url: —
- vintage: —

## CALIB:CA-cb-mandate
- status: FILLED (reference alongside engine policy rate; the formula is NOT retuned to hit it)
- value: Bank of Canada inflation target 2% throughout 2010. Policy path 2010: 0.25% held 20 Apr, 0.50% 1 Jun, 0.75% 20 Jul, 1.00% 8 Sep (Bank Rate = target + 25bp, deposit rate = target - 25bp).
- library_section: 4. Money, banking, government finance, Canada (Source 10)
- source: Bank of Canada, policy interest-rate announcements + Chronology of Crisis Response Measures (2010).
- publisher: Bank of Canada
- url: https://www.bankofcanada.ca/2010/07/?utility=news ; https://www.bankofcanada.ca/utility/chronology-of-crisis-response-measures/
- vintage: Calendar 2010 announcements. Daily effective overnight rate series (VALET) not returned — flagged in library.

## CALIB:CA-tax-legs
- status: PARTIAL (structure filled; rates/form unfilled)
- value: Structure: federal graduated income + provincial graduated income + GST/HST (federal consumption tax, provincial harmonisation varying by province) + municipal property. Transfer-dependence context: federal transfers ~20% of BC provincial revenue, ~31% of Manitoba provincial revenue (2010-11). No GST rate, no provincial rate schedule extracted.
- library_section: 4. Money, banking, government finance, Canada (Source 12, Fiscal Reference Tables)
- source: Department of Finance Canada, Fiscal Reference Tables.
- publisher: Department of Finance Canada
- url: https://www.canada.ca/en/department-finance/services/publications/fiscal-reference-tables/2022/part-5.html
- vintage: 2010-11 (federal FY 1 Apr 2010-31 Mar 2011). BC net debt vintage note: $32,225m (2022 vintage) vs $32,083m (2017 vintage) — vintage frozen as 2022.

## CALIB:CA-payer-shares
- status: PARTIAL (anchored hospital share + labelled residual)
- value: Routing shares used: provincial_plan 0.896, residual_other 0.104. The 0.896 is CIHI's provincial/territorial governments' share of hospital spending (2010). The 0.104 is NOT a payer: it is the unallocated residual (federal direct, private, other — not broken out in the library), carried so the identity balances and labelled as such in every table. Overall context (not the routing basis): public ~70% / private ~30% of total health spending (CIHI Oct 2010 forecast). Hospital/physician basket is universal first-dollar public cover (Canada Health Act principles).
- library_section: 8. Health, education, welfare, Canada (Sources 6, 7, 8)
- source: CIHI, National Health Expenditure Trends 1975-2010 (Oct 2010 release, forecast) and 1975-2012 (archived PDF, 2010 as history); Canada Health Act principles via PMC review of provincial pharmacare 2000-2010.
- publisher: Canadian Institute for Health Information; peer-reviewed review (PMC)
- url: https://Www.news-medical.net/news/20101029/Healthcare-costs-expected-to-reach-241916-billion-in-2010.aspx ; https://epe.lac-bac.gc.ca/100/201/301/liste_hebdomadaire/2012/full_list/w12-48F-F.html/collections/collection_2012/icis-cihi/H118-2-2012-eng.pdf?nodisclaimer=1 ; https://pmc.ncbi.nlm.nih.gov/articles/PMC3424261/
- vintage: 2010 forecast (Source 6: total C$191.6bn, hospitals C$55.3bn) vs 2012-vintage history (Source 7: hospitals C$56.3bn, 29.1%, provincial share 89.6%). The 89.6% figure is taken from the later vintage; the forecast figure is retained as the forecast-vs-actual note. No verbatim Health Canada URL was returned — Act text is SECONDARY in the library.

## CALIB:CA-non-core-private-share
- status: UNFILLED as a drug/dental/vision-specific rate
- value: None. Library gives national private ~30% of total health spending and drugs C$31.1bn (16.3% of total), but no private share OF drug/dental/vision spending (library gap 8: out-of-pocket split within the private ~30% not broken out in snippets — read full CIHI tables). Private payment is confined to non-core by structure (Source 8), but no rate is asserted.
- library_section: 8. Health, education, welfare, Canada (Sources 6, 8; gap 8)
- source: CIHI NHEX (see CA-payer-shares).
- publisher: Canadian Institute for Health Information
- url: — (see CA-payer-shares URLs)
- vintage: 2010.

## CALIB:CA-welfare
- status: PARTIAL (stocks/flows filled; replacement rates and duration UNFILLED, so the entitlement gap is uncomputable)
- value: EI Feb 2010 regular beneficiaries 698,840 (Jan 698,090; +11.4% on Feb 2009); initial/renewal claims Feb 2010 237,470. Social assistance: provincial program stocks only (ESDC 2009-2013 report, 31 March stocks); no national social-assistance total extracted. Scaled EI reference for a 27,000-person region: 698,840 x 27,000 / 34,005,274 = ~555 beneficiaries (derived arithmetic, labelled as a scaled reference, NOT an input target).
- library_section: 8. Health, education, welfare, Canada (Sources 33, 34)
- source: Statistics Canada, Employment Insurance Statistics, Feb 2010 (Daily, Apr 2010); ESDC, Social Assistance Statistical Report 2009-2013.
- publisher: Statistics Canada; Employment and Social Development Canada
- url: https://www150.statcan.gc.ca/n1/daily-quotidien/100422/t100422a1-eng.htm ; https://www.canada.ca/en/employment-social-development/services/social-assistance/reports/statistical-2009-2013.html
- vintage: February 2010 monthly stock (post-recession peak month — a single month, not a 2010 annual average; flagged as such). CPP/QPP + OAS replacement rates not extracted in the library.

## CALIB:CA-school-funding
- status: PARTIAL (levels filled; 2010/2011 per-student row missing)
- value: Public elementary/secondary enrolment 2010/2011: 5,051,760 (2009/2010: 5,074,669). Total expenditures per capita 2010/2011: C$1,715 (2009/2010: C$1,677). Per student 2009/2010: C$12,106 — the 2010/2011 row was NOT extracted (library gap 4) and is NOT carried forward as 2010/2011. Funding is provincial in structure.
- library_section: 8. Health, education, welfare, Canada (Sources 23, 25)
- source: Statistics Canada, Elementary-Secondary Education Survey (ESES); Pan-Canadian Education Indicators Program (PCEIP) expenditure tables.
- publisher: Statistics Canada
- url: — (library gives source names; ESES Daily release 2012/2013 and PCEIP tables — no verbatim URL returned for these rows in the extracts used)
- vintage: School year 2010/2011 (Sep 2010 headcount); per-student figure is 2009/2010, labelled as such.

## CALIB:CA-policing-form
- status: UNFILLED as a form (municipal vs RCMP-contract split for pilot town sizes not in library); strength reference filled as an outcome check
- value: Form: none asserted. Strength reference: 203 officers per 100,000 (69,068 officers, 15 May 2010, StatCan Police Administration Survey); civilians 80.4 per 100,000. Scaled reference for a 27,000-person region: ~55 sworn officers (derived arithmetic, check only).
- library_section: 10. Law, order, military, Canada (Source 7)
- source: Statistics Canada, Police Resources in Canada / Police Administration Survey 2010.
- publisher: Statistics Canada
- url: https://www150.statcan.gc.ca/n1/daily-quotidien/101215/t101215c1-eng.htm
- vintage: 15 May 2010 snapshot. 69,299 vs 69,068 vintage difference (0.3%) noted in library; 69,068 (time series) preferred.

## CALIB:CA-connected-share
- status: UNFILLED at country granularity
- value: None. Library telecom source (ITU S24) gives world and developed-nation aggregates only (developed 2010: mobile 116.1, mobile broadband 51.1, fixed broadband 24.6 per 100). The library FORBIDS substituting the developed-nation average for Canada. Country-level ITU/WDI values must be pulled before calibration.
- library_section: 9. Transport and infrastructure (Source S24)
- source: ITU, World Telecommunication/ICT Indicators Database and The World in 2010 (via US Census Statistical Abstract reproduction).
- publisher: International Telecommunication Union
- url: https://webarchive.library.unt.edu/web/20121019020103mp_/http://www.census.gov/compendium/statab/2012/tables/12s1391.pdf
- vintage: 2010 (world/developed aggregates only).

## CALIB:CA-equalisation-form
- status: PARTIAL (shape filled; formula unfilled)
- value: Shape: federal transfers to provinces, with transfer-dependence ~20% (BC) to ~31% (Manitoba) of provincial revenue in 2010-11. No equalisation formula (fiscal-capacity standard, per-capita entitlement rule) was extracted.
- library_section: 4. Money, banking, government finance, Canada (Source 12)
- source: Department of Finance Canada, Fiscal Reference Tables.
- publisher: Department of Finance Canada
- url: https://www.canada.ca/en/department-finance/services/publications/fiscal-reference-tables/2022/part-5.html
- vintage: 2010-11.

## CALIB:telecom-rebase-formula
- status: UNFILLED (shared across pilots)
- value: None. No re-base formula is asserted; telecom_rebase() returns the 1995 baseline un-re-based with status NOT_REBASED_CALIB_UNFILLED, and the 1995 signal is retained as the control series.
- library_section: 9. Transport and infrastructure (S24, country values missing)
- source: —
- publisher: —
- url: —
- vintage: —

