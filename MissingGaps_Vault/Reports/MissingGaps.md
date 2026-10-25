# Missing gaps

Five systems, all previously identified, none yet built before this run. All five are layer ledgers, seeded as documented primitives, never added to backbone totals, and backbone ledgers are never mutated (except the integration layer's bounded fire -> housing write, which runs underneath and is not new here).

## Care

- Homes operating: 5; capacity 418.2; residents 418.2; carers 50.0; cash $39,144.75 (allocations $41,323.43, wages $6,418.00, supplies $5,760.69)
- Harrowfield: operating, capacity 84.0, residents 84.0, carers 10.0, cash $8,403.55, care health factor 0.984
- Ironbridge: operating, capacity 168.1, residents 168.1, carers 21.0, cash $11,753.67, care health factor 0.985
- Lakeside: operating, capacity 126.1, residents 126.1, carers 15.0, cash $10,143.05, care health factor 0.984
- Northfield County New Town 2: operating, capacity 20.0, residents 20.0, carers 2.0, cash $3,954.24, care health factor 0.976
- Southport County New Town 1: operating, capacity 20.0, residents 20.0, carers 2.0, cash $4,890.24, care health factor 0.981
- Care demand = elderly x 0.20 + population x 0.02 (generic need index, no real condition names).  Carers train in 5 days, target residents / 8.  Care health factor = 1 - 0.05 x coverage, a layer index, never a write into health outbreaks.  Carers are capped in the sense that their target is small against the labour supply, but are NOT subtracted from backbone construction labour ledgers (the integration labour allocation is computed from the wrapped backbone's own layers, and this layer's carers are not in it).

## Food security

- Stock total: 9489.1; inflow cum 972009.3; consumption cum 995909.0; unmet cum 16591.0; hunger days 58; hungry cum 33182.0; labour lost 3318.2
- Harrowfield: stock 2943.0, inflow factor 0.490, hunger days 0, hungry cum 0.0, labour lost 0.0, health multiplier 1.000
- Ironbridge: stock 0.0, inflow factor 0.465, hunger days 41, hungry cum 32202.9, labour lost 3220.3, health multiplier 1.008
- Lakeside: stock 6410.0, inflow factor 0.493, hunger days 0, hungry cum 0.0, labour lost 0.0, health multiplier 1.000
- Northfield County New Town 2: stock 0.0, inflow factor 0.462, hunger days 17, hungry cum 979.1, labour lost 97.9, health multiplier 1.003
- Southport County New Town 1: stock 136.1, inflow factor 0.492, hunger days 0, hungry cum 0.0, labour lost 0.0, health multiplier 1.000
- Hunger day = desired consumption cannot be met from stock plus inflow (unmet > 0).  Hungry persons = unmet / 0.50 units per person per day.  Health multiplier = 1 + 0.20 x hunger share (layer index, not a health write).  Labour lost = hungry persons x 0.10 (layer ledger).

## Case register

- Security cases: 95; courts disputes: 156; duplicate eliminated: 54; register cases: 197
- By stage: investigation 5, court 4, prison 8, closed 180; end-to-end 23
- Prison count, one count: register 8 = security prisons 8.  Courts detained records are pre-trial detention, never added to prison.
- Before integration, summing the two pipelines double-counted every backbone dispute that the security pipeline imported (54 in the 75-day security run, and this run's duplicate count above).  After, each case has one id, one origin, one stage, one outcome.

## Income welfare

- Income recipients (paid): 184.6; income recipients (before overlap): 187.5; proxy recipients: 417.7; overlap: 2.9; distinct recipients: 602.3; payments $2,729.18; balance $119,420.82
- Harrowfield: recipients 29.6, proxy 47.0, overlap 0.3, distinct 76.5, payments $238.77, balance $25,757.82
- Ironbridge: recipients 107.1, proxy 137.0, overlap 1.3, distinct 244.1, payments $1,974.22, balance $41,673.93
- Lakeside: recipients 36.8, proxy 92.0, overlap 0.4, distinct 128.8, payments $388.81, balance $34,433.57
- Northfield County New Town 2: recipients 4.9, proxy 59.0, overlap 0.4, distinct 63.9, payments $58.57, balance $7,975.03
- Southport County New Town 1: recipients 6.2, proxy 82.7, overlap 0.5, distinct 89.0, payments $68.81, balance $9,580.47
- Rule: threshold $2.00/day (old flat wage); eligible pool = unskilled workers ($1.50/day); take-up 10% of that pool.  The income rule RUNS ALONGSIDE the proxy rule as a separate fund; overlap = income recipients x proxy share of town population (expected share, assuming independence, documented); only income-paid recipients (income - overlap) are paid from the income fund, so no household is paid twice and no household is counted twice in the distinct total.

## Fire insurance pricing

- Fire history records (this run): 76; fire damage total: 5110.0
- Policies: 9; premiums $2,225.34; claims $2,828.11 (paid $2,828.11); funds $24,397.23; shortfall days 0
- Harrowfield: priced, premium $1.06/day, coverage $100.00, deductible $10.00, window count 10, mean severity $28.00, policies 1
- Ironbridge: priced, premium $0.80/day, coverage $148.57, deductible $14.86, window count 7, mean severity $74.29, policies 5
- Lakeside: priced, premium $1.33/day, coverage $116.67, deductible $11.67, window count 6, mean severity $58.33, policies 1
- Northfield County New Town 2: priced, premium $32.92/day, coverage $225.71, deductible $22.57, window count 7, mean severity $112.86, policies 1
- Southport County New Town 1: priced, premium $20.00/day, coverage $160.00, deductible $16.00, window count 6, mean severity $80.00, policies 1
- Pricing rule, exactly as documented in the insurance milestone: >=3 losses in the last 30 days, premium = (window total / 30 / holders) x 1.25 clamped $0.10-$50/day, coverage = 2 x mean severity clamped $100-$500, deductible = 10% of coverage clamped $10-$50.  Holders = families in town + operating service businesses in town (the insurance layer's holder definition, with service businesses as the in-chain operating-enterprise count, because the insurance registry is not in this wrap chain).  Policyholders = holders // 2 (50% take-up, documented).  Claims = max(0, min(coverage, damage) - deductible), capped at the fund balance.
