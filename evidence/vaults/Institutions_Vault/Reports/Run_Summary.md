# Emergent institutions run summary (75 days)

## Design (see vespera/institutions.py)
- Institutions emerge from a proto-practice, not a list: a bank from surplus margins + stalled construction sites + informal lending, a union from workforce + grievance + displaced workers.  Formalisation needs ALL documented thresholds (bank: 10 active days, 15 transactions, $1,500 pooled, trust >= 0.50, >= 5 operations in town; union: 7 active days, workforce >= 120, grievance >= 0.55, displaced >= 20 or an emergent group), then a government charter (routed permit, town level), then premises building (materials / cost / days, stalled if materials short), then staff drawn from the town labour pool.
- Interest emerges: rate = 0.03 + 0.15 * demand / (demand + supply), floored 0.03, capped 0.25, recorded at each loan origination, so the rate moves with deposits vs demand (a raw demand/supply ratio would saturate at the cap, since total stalled-site capital need dwarfs deposits).
- Money conservation (banks): deposits are deducted from construction capital, loan disbursements add principal back to it, repayments deduct principal + interest from it, defaults remove principal from loans and equity. Validation checks cash + loans == deposits + equity.

## Formal institutions formed
- Labour — Ironbridge — Shortage (union, Ironbridge, operating): proto day 2, charter day 17, formed day 19, staff 5, legitimacy 0.60, rules {'charter': 1.0, 'members': 1.0, 'reporting': 1.0}, premises stalled 0 days, members 102, fund $790, dues $2,896, support paid $2,106
- Credit — Ironbridge — Capital Shortage (bank, Ironbridge, operating): proto day 25, charter day 53, formed day 56, staff 10, legitimacy 0.65, rules {'charter': 1.0, 'members': 1.0, 'reporting': 1.0}, premises stalled 0 days, deposits $2,405, loans outstanding $2,757, equity $1,278, cash $927, defaults 0, default loss $0, depositor loss $0, loans made 8, rate history [(56, 0.1731), (57, 0.1692), (58, 0.1691), (59, 0.1689), (60, 0.1674)] ... [(71, 0.1252), (72, 0.1202), (73, 0.1258), (74, 0.109), (75, 0.1219)]
- Labour — Lakeside — Shortage (union, Lakeside, operating): proto day 53, charter day 68, formed day 70, staff 5, legitimacy 0.60, rules {'charter': 1.0, 'members': 1.0, 'reporting': 1.0}, premises stalled 0 days, members 126, fund $0, dues $379, support paid $379
- Labour — Harrowfield — Shortage (union, Harrowfield, operating): proto day 58, charter day 73, formed day 75, staff 5, legitimacy 0.60, rules {'charter': 1.0, 'members': 1.0, 'reporting': 1.0}, premises stalled 0 days, members 100, fund $16, dues $50, support paid $34

## Bank loans
- Loans made: 8, active: 7, repaid: 1, defaulted: 0
- Loan-funded openings (target site opened within 21 days of its loan): 7
  - Day 57: Credit — Ironbridge — Capital Shortage -> Ironbridge Grain-to-Food Construction Site #1 in Ironbridge: loan loan_001 $518 at 17.31%
  - Day 65: Credit — Ironbridge — Capital Shortage -> Ironbridge Herbs-to-Medicine Construction Site #3 in Ironbridge: loan loan_002 $526 at 16.75%
  - Day 68: Credit — Ironbridge — Capital Shortage -> Ironbridge Coal-to-Fuel Construction Site #3 in Ironbridge: loan loan_003 $590 at 15.36%
  - Day 69: Credit — Ironbridge — Capital Shortage -> Ironbridge Coal-to-Coal Construction Site #8 in Ironbridge: loan loan_004 $634 at 14.77%
  - Day 71: Credit — Ironbridge — Capital Shortage -> Ironbridge Coal-to-Energy Construction Site #8 in Ironbridge: loan loan_005 $602 at 13.80%
  - Day 73: Credit — Ironbridge — Capital Shortage -> Ironbridge Grain-to-Food Construction Site #4 in Ironbridge: loan loan_006 $629 at 12.02%
  - Day 74: Credit — Ironbridge — Capital Shortage -> Ironbridge Iron Ore-to-Iron Ore Construction Site #9 in Ironbridge: loan loan_007 $503 at 12.58%

## Proto-institutions and blocked formations
- union Ironbridge: proto day 2, 16 active days, 16 transactions, pooled $250, charter approved
- bank Lakeside: proto day 21, 55 active days, 657 transactions, pooled $4,822, charter none
- bank Ironbridge: proto day 25, 29 active days, 915 transactions, pooled $1,982, charter approved
- bank Harrowfield: proto day 38, 38 active days, 382 transactions, pooled $3,506, charter none
- union Lakeside: proto day 53, 16 active days, 16 transactions, pooled $237, charter approved
- union Harrowfield: proto day 58, 16 active days, 16 transactions, pooled $204, charter approved
- Blocked reasons logged: 136 (sample: ['day 2 union proto Ironbridge: not formalised: active days 1 < 7', 'day 3 union proto Ironbridge: not formalised: active days 2 < 7', 'day 4 union proto Ironbridge: not formalised: active days 3 < 7', 'day 5 union proto Ironbridge: not formalised: active days 4 < 7', 'day 6 union proto Ironbridge: not formalised: active days 5 < 7'])

## Unified / governments end state (backbone not broken)
- Construction operations: 169 across 14 outputs: {'power_distribution': 2, 'iron_ore': 10, 'coal': 9, 'timber': 7, 'metal': 7, 'tools': 27, 'energy': 8, 'housing_material': 18, 'medicine': 22, 'food': 15, 'lumber': 16, 'cloth': 15, 'furniture': 10, 'fuel': 3}
- Mines: 26, generators: 8, distributors: 2, lines: 2
- Grid delivered vs demand at end: {'Ironbridge': (527.1, 85.9, 441.2, 0.58), 'Lakeside': (278.2, 0.0, 278.2, 0.5), 'Harrowfield': (192.9, 3.9, 189.0, 0.51)}
- Lantern assembly output (last day): 21.11 (quota 48), store price: $190.73
- Construction capital: $60,508.01, unified workforce: 2,980.20, graduates: 280, academia stage: 4
- Government budgets: Government of Valdris $80,562 (start $120,000, revenue $10,362, spending $49,800); Central Province $17,867 (start $30,000, revenue $6,617, spending $18,750); Northfield County $9,751 (start $15,000, revenue $3,751, spending $9,000); Southport County $6,993 (start $15,000, revenue $993, spending $9,000); Ironbridge Town Council $5,175 (start $5,000, revenue $2,425, spending $2,250); Lakeside Town Council $3,447 (start $5,000, revenue $697, spending $2,250); Harrowfield Town Council $3,301 (start $5,000, revenue $551, spending $2,250)
- Government policy changes: [{'day': 4, 'trigger': 'Green Accord influence 0.22 >= 0.2', 'policy': 'state env_standard', 'old': 0.1, 'new': 0.25, 'reference_score_before': 0.499, 'reference_score_after': 0.472, 'effect': 'later high-risk routed permit scores fall; state environmental standard tightens for all permits in Central Province'}]
- Validation passed: True; gaps: none
- Entity notes written incrementally: 57

## What was NOT built / honest caveats
- No LLM call, no voting/elections, no families/dynasties, no god-mode force/spawn notes, no second country, no rollback, no quarterly/yearly reports.
- No central bank and no deposit insurance: a failed bank's depositors lose the shortfall, and that loss is the recorded consequence.  A central bank could itself emerge from repeated bank failures in a future milestone.
- Courts, insurance and market exchanges were NOT built as the second institution: the union was chosen because its proto (workforce grievance + displaced workers) already exists in the backbone, whereas courts need a dispute-event model and insurance needs a loss-history model that do not exist yet.  Those remain future institution kinds for the same engine.
- Union support is an overlay effect on existing displaced groups (grievance/resentment fall when support is paid), not a second wage system in the construction world; bank premises are a simplified building phase (materials / cost / days, stalled if materials short), not a full construction-world site, so a bank premises cannot be double-counted as an enterprise site.
- Bank deposits are a share of town operating margins transferred from construction capital, not individual enterprise or household savings accounts: household deposits are not yet modelled separately.
