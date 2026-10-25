# Run Summary — Integration

- Run: 75 days, seed 20261024, towns Ironbridge 12,000 / Lakeside 9,000 / Harrowfield 6,000, single country Valdris only.
- One labelled run-scenario event only: day-22 Ironbridge coal seam thinning 300 -> 100.  No god-mode interventions were re-applied in this run.
- No hiring, payment, death, graduation, or damage outcome was scripted for a specific entity.

## Integration proof

- Unified labour: supply 12084.3, claims 4481.8, allocated 4481.8, shortage 0.0, shortage days 0, remaining 7602.5; military claim 150.0, allocated 150.0, shortage 0.0
- Labour backbone_employed: claims 3265.8, allocated 3265.8
- Labour security: claims 100.0, allocated 100.0
- Labour emergency: claims 172.0, allocated 172.0
- Labour health: claims 47.0, allocated 47.0
- Labour education: claims 325.0, allocated 325.0
- Labour infrastructure: claims 370.0, allocated 370.0
- Labour religion: claims 183.0, allocated 183.0
- Labour innovation: claims 11.0, allocated 11.0
- Labour individual_landlord: claims 8.0, allocated 8.0
- Unified money: benefit payments $307,620.70; distinct transfers counted once $314,096.64; duplicate records eliminated (tenant rent) $1,020.30; royalties $592.50
- Fund pension: in $317,363.11, out $285,104.59, balance $52,258.52, max discrepancy $0.00
- Fund unemployment: in $90,675.17, out $3,286.40, balance $97,388.77, max discrepancy $0.00
- Fund welfare: in $97,150.00, out $19,229.72, balance $102,920.28, max discrepancy $0.00
- Fund debt: in $4,863.13, out $2,050.87, balance $2,812.33, max discrepancy $0.06
- Fund landlord: in $1,020.30, out $425.75, balance $5,794.55, max discrepancy $0.00
- Unified deaths register: all-cause 48.7 = disease 11.7 + emergency 26.8 + other 10.2; excess 18.4; naive total 105.6; double-counted eliminated 56.9
- Unified graduates: injected 8442.8 (skill-weighted 6545.4, skill index 0.775); trade stock 254.9; skilled workforce with feed 8697.8 (without feed 254.9); workforce skill with feed 0.782 (without feed 1.000)
- Fire -> housing: damage 5110.0, applied 0.0316, unapplied 1950.0
- Pollution -> disease risk: risk 321.618 per 1,000 (base 319.260, pollution-attributable 2.358)
- Debt -> treasuries: backbone treasuries $312,716.30, integrated cash $315,528.63, integrated net $312,714.76

## Construction vs individualisation run

- Construction end state: 140 operations, construction investment capital $44,059.00, academia stage 4 (graduates 160).
- Individualisation run (comparison): 140 operations, stage 4.

## Honest caveats

- Labour allocation is an integrated record computed after each backbone step; the underlying layers have already run that day with their own staff, so in-run allocated equals claimed everywhere and shortage is 0 — shortage allocation is proved in tests with injected claims above supply, not from a run shortage.
- Money and debt transfers into family books and backbone treasuries stay ledger-only: both backbone identities are exact, and crediting a layer flow into either would break them unless the backbone were re-run with the new income.  The integrated ledger proves each fund's identity daily instead.
- Deaths: the register total is the demographics all-cause total; disease and emergency deaths are attributed within it, never added.  Layer deaths above the envelope are reported as attribution excess, not added.  Population accounting still uses demographics deaths only.
- Graduates: the register does NOT write into the trades ledger students path; writing school graduates into it as well would count the same graduate twice.
- Fire -> housing is the one real backbone write, bounded at 0.05 cumulative condition per town and floored at 0.10; settlement fire damage is unapplied (no housing stock).
- Pollution -> disease risk is a ledger index, not a case write; writing pollution-adjusted cases into outbreaks would double-count cases and feed disease deaths twice.
- Settlement grievance is a proxy index, not a backbone read: no backbone settlement grievance exists to read.
- Any connection, town, or outcome that did not occur in the run is proved in tests only and reported as a zero in Integration.md, not filled.
- Validation: passed: True; gaps: 0
- No LLM call, no voting, no god-mode interventions in this run, no rollback, no second country, no hardcoded ethnic identities, family names, company names, or individual names.
