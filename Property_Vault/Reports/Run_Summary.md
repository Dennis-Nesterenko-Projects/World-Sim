# Run Summary — Property roles

- Run: 75 days, seed 20261024, towns Ironbridge 12,000 / Lakeside 9,000 / Harrowfield 6,000, single country Valdris only.
- One labelled run-scenario event only: day-22 Ironbridge coal seam thinning 300 -> 100.
- No management contract, brokered sale, or individual landlord purchase was scripted for a specific entity.

## Property proof

- Property management firms: 3 formed; operating at end: 3; first: (6, 'Harrowfield Property Management in Harrowfield'); managed units: all town landlord portfolios in towns with an operating firm, plus every individual landlord unit in those towns; management fees collected: $14,597.46.
- Realtors/brokers: 1 formed; operating at end: 1; first: (61, 'Ironbridge Realty in Ironbridge'); brokered sales: 5 (commissions $57.08); first brokered sale: (68, 'home_purchase in Ironbridge: $271.78, commission $8.15').
- Individual landlords: 1 unit(s) created; rented at end: 1; first: (68, 'Marsh family — Ironbridge in Ironbridge (large, $504.74)'); rent gross $12.26.
- Direct sales (property layer): 0; first: ('none in run', '').
- Brokered home purchases: 4; brokered landlord purchases: 1.

## Construction vs insurance run

- Construction end state: 159 operations, construction investment capital $18,539.57, academia stage 4 (graduates 220).
- Insurance backbone in this run: 3 insurers operating, 1500 policies sold, 223 claims paid.
- Insurance run (comparison): 159 operations, stage 4, capital $22,857.23, 3 insurers, 1,448 policies, 179 claims paid.

## Honest caveats

- Broker coverage is Ironbridge-only in this run: Lakeside and Harrowfield turnover (builds + mortgages + sales) stayed below the 8 bar, so no broker formed there — reported as a zero, not filled. Lakeside/Harrowfield have no operating bank, hence no home mortgages, which is most of the turnover gap.
- Only one individual landlord unit formed in this run (Ironbridge). Family landlords need a home they own plus cash/wealth above the documented thresholds, and most owning families only cleared those bars late in the run. More landlord units, mortgage repayments, distress sales, and foreclosures are proved in tests only.
- Managed-vs-unmanaged vacancy (1 vs 2 days to re-let) is proved in tests only: every landlord unit in this run sits in a managed town, so there is no unmanaged unit in-run to compare against.
- Brokered-vs-direct price difference is the 3% commission itself (a real cost to the seller); faster sale through a broker is NOT claimed — sale timing was not measured separately.
- Individual landlords here are families only. Aggregate pop landlords (a wealth pool renting out a unit) are NOT built and NOT claimed; a pop-pool landlord would be a labelled proxy, not an individual landlord.
- Tenant identity is aggregate (a pop household), not a named family tenant; the landlord unit's tenant is not a family in the families layer.
- One landlord unit per family, one firm per town per role, in this build (documented simplifications).
- Management-firm and broker balance sheets include backbone flows (insurance premiums, weekly investment-capital sweeps, court payments) tracked by cash snapshots around the backbone step; home-purchase commissions earned inside the backbone step are stripped out of the backbone delta so they are not double-counted.
- Validation: passed; gaps: []
- No LLM call, no voting, no god-mode, no rollback, no second country, no hardcoded ethnic identities, family names, company names, or firm names.
