# GT Australia — CALIB provenance

Every filled value cites the library section, source, publisher,
URL, and vintage it came from. A value filled from memory or a
search snippet would FAIL this pilot on audit; unfilled values are
listed below with their blocking reason, and their shadows are NOT
computed.

## Filled

### CALIB:AU-cohort-mix
- Library: census/demographics, Australia (S17, S18, S20).
- Sources: ABS 2011 Census QuickStats (https://www.abs.gov.au — see
  library for verbatim URLs); ABS Australian Demographic Statistics
  cat. 3101.0, March/June 2010 (preliminary); ABS Household and
  Family Projections cat. 3236.0.
- Publisher: Australian Bureau of Statistics. Vintage: 2011 proxy
  for cohort shares (0-14 19.3%, 65+ 14.0%, median 37, sex
  49.4/50.6); mean household size 2.63 (2011 proxy, secondary —
  verify against ABS tables). 2010 ERP final vintage noted in
  library (22,172,469 in a 2015 table) is a stock, not used as a
  pilot input (pilot towns are 27,000 by convention).

### CALIB:AU-energy-mix
- Library: resources/energy, Australia.
- Source: BREE / Australian Energy Statistics, 2012 update
  summary (AES table). Publisher: Bureau of Resources and Energy
  Economics (Australian Government). Vintage: financial year
  2010-11 (Trap 2: FY != calendar 2010). Values: oil 36.0%, coal
  34.9%, natural gas 24.8%, renewables 4.3% of ~6,100 PJ.

### CALIB:AU-payer-shares
- Library: health/education/welfare, Australia (AIHW sources 9-11).
- Source: AIHW Health Expenditure Australia 2015-16, Table 3.1
  (funding split, current prices). Publisher: Australian Institute
  of Health and Welfare. Vintage: 2010-11 as history in a 2015-16
  publication. Values (A$m): Commonwealth 56,676; states/
  territories + local 34,490; insurance funds 9,841; individuals
  23,199; other 7,406; total 131,612. Shares are exact
  component/total fractions. LABELLED as a funding-split proxy
  for payer shares at treatment (treatment-level split not
  broken out separately in the library).

### CALIB:AU-tax-legs — PARTIAL
- Library: money/banking/government finance, Australia (#20, #21).
- Sources: Australian Government Treasury Budget 2010-11 at a
  Glance + Pre-election Economic and Fiscal Outlook 2010
  (FORECAST vintage); Final Budget Outcome Appendix B (OUTCOME,
  accrual, later vintage). Publisher: Australian Government
  Treasury. Vintage: 2010-11. Filled: tier structure
  (federal/state/local) + Commonwealth ratios (revenue 21.8% of
  GDP, expenses 25.2%, fiscal balance -3.7%; transfers to
  states/local 13.9% of expenses, 2009-10 function split, nearest
  year). NOT filled: GST redistribution formula, state
  payroll/stamp shares, local rates share — so AU leg shares are
  NOT computed.

### CALIB:AU-school-funding — PARTIAL
- Library: health/education/welfare, Australia (ABS sources 26-27).
- Sources: ABS Schools Australia 2010 cat. 4221.0; ABS 2020 media
  release with 2010 comparators. Publisher: ABS. Vintage: August
  2010 census; affiliation shares retrospective (2020 release
  reporting 2010). Filled: affiliation shares (government 65.6%,
  Catholic 20.3%, independent 14.0%), retention 78.0%. NOT filled:
  funding mix in dollars.

### CALIB:AU-resource-weights — tendency descriptors only, NOT applied
- Library: resources/energy + materials/industry, Australia.
- Sources: RBA Bulletin March 2011 (resource exports > 1/3 of
  total exports; Queensland + New South Wales ~90% of black-coal
  reserves, ~95% of production); ABS Australian Industry 8155.0
  (mining IVA, manufacturing subdivision IVA shares); RBA RDP
  2011-08 (mining revenue shares coal 29%, iron ore 23%, oil and
  gas 18%). The generator takes no weight hints without an inner
  change, so NO weight is applied; the vault reports the drawn
  mix instead (spec §2.1).

## Unfilled (shadow NOT computed, blocking reason)

- **CALIB:AU-sector-shares**: Annual-average sector shares not extracted; NAICS-ANZSIC bridge G1 missing (library labour §6 G1/G4).
- **CALIB:AU-deposit-cap**: No Australian deposit-guarantee cap figure extracted.
- **CALIB:AU-cb-mandate**: Cash-rate path known; RBA mandate target value not extracted.
- **CALIB:AU-gap-share**: Bulk-billing/gap split not broken out; individuals' 17.63% is ALL out-of-pocket, not a gap share.
- **CALIB:AU-welfare**: No replacement rate/duration extracted; DSP and Age Pension stocks only (DSP 792,581 at 30 June 2010; Age Pension 2.153m, 78% of 65+).
- **CALIB:AU-super-accrual**: No contribution/accrual rate extracted. Superannuation shadow NOT computed; divergence series NOT started.
- **CALIB:AU-award-floor**: Labour §6 G11: separate flagged pull. A floor must NOT be inferred from the AWE mean wage.
- **CALIB:AU-connected-share**: Country-level ITU 2010 penetrations flagged missing (S24); developed-nation average must NOT be substituted.
- **CALIB:telecom-rebase-formula**: Shared formula unfilled; telecom reported on the 1995 signal as the control series (NOT_REBASED_CALIB_UNFILLED).
- **CALIB:AU-GST-redistribution-form**: GST redistribution formula not extracted.
- **CALIB:AU-tax-legs**: PARTIAL: tier structure + Commonwealth ratios filled; GST redistribution formula, state payroll/stamp shares, and local rates share NOT extracted — AU leg shares are therefore NOT computed, and the tax shadow reports backbone collection by tier instead.
- **CALIB:AU-school-funding**: PARTIAL: affiliation shares filled; funding mix (government vs fee/private dollars) NOT extracted.
