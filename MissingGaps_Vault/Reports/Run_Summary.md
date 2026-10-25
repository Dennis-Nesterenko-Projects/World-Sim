# Run Summary — Missing gaps

- Run: 75 days, seed 20261024, towns Ironbridge 12,000 / Lakeside 9,000 / Harrowfield 6,000, single country Valdris only.
- One labelled run-scenario event only: day-22 Ironbridge coal seam thinning 300 -> 100.  No god-mode interventions were re-applied in this run.
- No care admission, hunger event, court case, welfare payment, or insurance rate was scripted for a specific entity.

## Missing-gaps proof

- Care: homes 5, residents 418.2, carers 50.0, cash $39,144.75
- Food: stock 9489.1, hunger days 58, hungry cum 33182.0, labour lost 3318.2
- Case register: 197 cases (security 95 + courts 156 - duplicate 54), prison 8 = security 8, end-to-end 23
- Income welfare: recipients 184.6 (proxy 417.7, overlap 2.9, distinct 602.3), payments $2,729.18, balance $119,420.82
- Fire pricing: policies 9, premiums $2,225.34, claims $2,828.11 (paid $2,828.11), funds $24,397.23

## Construction vs integration run

- Construction end state: 140 operations, construction investment capital $44,059.00, academia stage 4 (graduates 160).
- Integration run (comparison): 140 operations, capital $44,059.00, stage 4, graduates 160.

## Honest caveats

- All five systems are layer ledgers, seeded as documented primitives, never added to backbone totals; backbone ledgers are never mutated (except the integration layer's bounded fire -> housing write, which runs underneath and is not new here).
- Care carers are NOT subtracted from backbone construction labour ledgers (see MissingGaps.md, Care).
- Money transfers into family books and backbone treasuries stay ledger-only (both backbone identities are exact).
- Care health factor and food health multiplier are layer indices, never writes into health outbreaks.
- Settlement grievance, where used, is a proxy index, not a backbone read.
- Any system, town, or outcome that did not occur in the run is proved in tests only and reported as a zero in MissingGaps.md, not filled.
- Validation: passed: True; gaps: 0
- No LLM call, no voting, no god-mode interventions in this run, no rollback, no second country, no hardcoded ethnic identities, family names, company names, or individual names, and no real disease, disability, or condition name used as if it were simulated.
