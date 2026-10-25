# Corruption — payments, decisions, detection, consequences

Corruption is a general mechanism, not a preset scandal list: an interested company pays an office-holder with discretion over a decision (permit, utility privatisation, corporate tax), the decision changes in the payer's favour, detection is a daily draw whose probability moves with oversight, media credibility, court legitimacy, and grievance, and conviction (after a 3-day investigation) fines 2x the payment from the holder's benefit ledger into the authority government's treasury and sanctions the holder (influence -0.20, approval -0.30, authority trust -0.15).  Utility privatisation by payment is reported separately from privatisation by the policy proxy (faction >= 0.80 + trust < 0.40); the policy path is NOT re-labelled as corruption.  The holder benefit ledger is this layer's account, because backbone office-holders have no cash account of their own; fines unpaid for lack of benefit funds are reported, never taken from elsewhere.

## Decisions by kind

- permit_flip: 6 decisions, payments $450.00, outcome-changed 4, detected 6, convicted 6, fines paid $450.00
- utility_privatisation: 3 decisions, payments $225.00, outcome-changed 3, detected 2, convicted 2, fines paid $150.00
- tax_waiver: 7 decisions, payments $354.98, outcome-changed 5, detected 7, convicted 7, fines paid $354.98

## Decisions by town

- Ironbridge: 4 decisions, payments $300.00, outcome-changed 4, convicted 3
- Lakeside: 6 decisions, payments $366.88, outcome-changed 5, convicted 6
- Harrowfield: 6 decisions, payments $363.10, outcome-changed 3, convicted 6

## All decisions

- Day 12 permit_flip in Harrowfield: Harrowfield Housing — Rental paid $75.00 to Mayor Samuel Ortiz of Harrowfield (town_harrowfield); status convicted, detected day 15, convicted day 18, fine due $150.00, paid $75.00, unpaid $75.00; outcome-changed True; denied permit permit_harrowfield_coal_3_40 (coal) re-filed as permit_harrowfield_coal_12_86 with corrupt appeal bonus 0.30; corrupt reapplication APPROVED on day 19 (was denied)
- Day 12 permit_flip in Lakeside: Lakeside General Store paid $75.00 to Mayor Priya Nair of Lakeside (town_lakeside); status convicted, detected day 15, convicted day 18, fine due $150.00, paid $75.00, unpaid $75.00; outcome-changed True; denied permit permit_lakeside_coal_3_43 (coal) re-filed as permit_lakeside_coal_12_87 with corrupt appeal bonus 0.30; corrupt reapplication APPROVED on day 19 (was denied)
- Day 23 utility_privatisation in Ironbridge: Ironbridge Steel Supply paid $75.00 to Mayor Tomas Keller of Ironbridge (town_ironbridge); status convicted, detected day 32, convicted day 35, fine due $150.00, paid $150.00, unpaid $0.00; outcome-changed True; garbage utility in Ironbridge privatised by payment (price x1.20 from next billing); billed at flip $93.15
- Day 28 tax_waiver in Harrowfield: Harrowfield Timber-to-Lumber Works #1 paid $20.00 to County Executive Nora Whitfield (county_northfield); status convicted, detected day 43, convicted day 46, fine due $40.00, paid $0.00, unpaid $40.00, tax waived $6.55; outcome-changed True; corporate tax waived $6.55 on day 29; government revenue lost by that amount
- Day 28 tax_waiver in Lakeside: Lakeside Timber-to-Lumber Works #1 paid $28.83 to County Executive Dario Fontaine (county_southport); status convicted, detected day 40, convicted day 43, fine due $57.66, paid $0.00, unpaid $57.66, tax waived $11.59; outcome-changed True; corporate tax waived $11.59 on day 29; government revenue lost by that amount
- Day 32 utility_privatisation in Ironbridge: Ironbridge Steel Supply paid $75.00 to Mayor Tomas Keller of Ironbridge (town_ironbridge); status convicted, detected day 33, convicted day 36, fine due $150.00, paid $0.00, unpaid $150.00; outcome-changed True; sewage utility in Ironbridge privatised by payment (price x1.20 from next billing); billed at flip $479.00
- Day 35 tax_waiver in Lakeside: Lakeside Timber-to-Lumber Works #1 paid $38.05 to County Executive Dario Fontaine (county_southport); status convicted, detected day 36, convicted day 39, fine due $76.10, paid $66.88, unpaid $9.22; outcome-changed False; tax waiver expired unused (no corporate tax due in window); payment not refunded
- Day 36 tax_waiver in Harrowfield: Harrowfield Timber-to-Lumber Works #1 paid $43.10 to County Executive Nora Whitfield (county_northfield); status convicted, detected day 40, convicted day 43, fine due $86.20, paid $0.00, unpaid $86.20; outcome-changed False; tax waiver expired unused (no corporate tax due in window); payment not refunded
- Day 37 tax_waiver in Ironbridge: Personal Care — Ironbridge — Care Shortage paid $75.00 to County Executive Nora Whitfield (county_northfield); status convicted, detected day 38, convicted day 41, fine due $150.00, paid $138.10, unpaid $11.90, tax waived $337.77; outcome-changed True; corporate tax waived $337.77 on day 38; government revenue lost by that amount
- Day 49 permit_flip in Harrowfield: Harrowfield Housing — Rental paid $75.00 to Ortiz kin 1 (town_harrowfield); status convicted, detected day 55, convicted day 58, fine due $150.00, paid $150.00, unpaid $0.00; outcome-changed False; corrupt reapplication permit_harrowfield_metal_49_334 denied again on day 75; payment not refunded
- Day 54 permit_flip in Harrowfield: Harrowfield Housing — Rental paid $75.00 to Ortiz kin 1 (town_harrowfield); status convicted, detected day 57, convicted day 60, fine due $150.00, paid $0.00, unpaid $150.00; outcome-changed False; corrupt reapplication permit_harrowfield_metal_54_354 denied again on day 75; payment not refunded
- Day 54 permit_flip in Lakeside: Lakeside General Store paid $75.00 to Nair kin 2 (town_lakeside); status convicted, detected day 57, convicted day 60, fine due $150.00, paid $150.00, unpaid $0.00; outcome-changed True; denied permit permit_lakeside_coal_45_303 (coal) re-filed as permit_lakeside_coal_54_355 with corrupt appeal bonus 0.30; corrupt reapplication APPROVED on day 63 (was denied)
- Day 59 permit_flip in Lakeside: Lakeside General Store paid $75.00 to Nair kin 2 (town_lakeside); status convicted, detected day 66, convicted day 69, fine due $150.00, paid $0.00, unpaid $150.00; outcome-changed True; denied permit permit_lakeside_fuel_50_336 (fuel) re-filed as permit_lakeside_fuel_59_385 with corrupt appeal bonus 0.30; corrupt reapplication APPROVED on day 67 (was denied)
- Day 67 utility_privatisation in Ironbridge: Ironbridge Steel Supply paid $75.00 to Keller kin 3 (town_ironbridge); status active; outcome-changed True; water utility in Ironbridge privatised by payment (price x1.20 from next billing); billed at flip $3,200.00
- Day 70 tax_waiver in Lakeside: Personal Care — Lakeside — Care Shortage paid $75.00 to Fontaine kin 1 (county_southport); status convicted, detected day 72, convicted day 75, fine due $150.00, paid $75.00, unpaid $75.00, tax waived $257.76; outcome-changed True; corporate tax waived $257.76 on day 71; government revenue lost by that amount
- Day 71 tax_waiver in Harrowfield: Repair Services — Harrowfield — Repair Shortage paid $75.00 to Whitfield kin 2 (county_northfield); status convicted, detected day 72, convicted day 75, fine due $150.00, paid $75.00, unpaid $75.00, tax waived $153.76; outcome-changed True; corporate tax waived $153.76 on day 72; government revenue lost by that amount

## Privatisation: corruption-driven vs policy-driven

- Ironbridge water: private, day 67, path corruption, price x1.20, billed total $3,920.00
- Ironbridge sewage: private, day 32, path corruption, price x1.20, billed total $2,543.00
- Ironbridge garbage: private, day 23, path corruption, price x1.20, billed total $2,175.75
- Harrowfield water: private, day 58, path policy proxy, price x1.20, billed total $853.20
- Harrowfield sewage: private, day 58, path policy proxy, price x1.20, billed total $488.16
- Harrowfield garbage: private, day 58, path policy proxy, price x1.20, billed total $378.36
- Lakeside water: private, day 68, path policy proxy, price x1.20, billed total $499.80
- Lakeside sewage: private, day 68, path policy proxy, price x1.20, billed total $290.64
- Lakeside garbage: private, day 68, path policy proxy, price x1.20, billed total $225.54

## Benefit ledgers and fines

- county_northfield (Northfield County): benefits held $0.00, fines received $213.10
- county_southport (Southport County): benefits held $0.00, fines received $141.88
- town_harrowfield (Harrowfield Town Council): benefits held $0.00, fines received $225.00
- town_ironbridge (Ironbridge Town Council): benefits held $75.00, fines received $150.00
- town_lakeside (Lakeside Town Council): benefits held $0.00, fines received $225.00

- Payments total: $1,029.98 = benefits held $75.00 + fines paid $954.98; fines unpaid $954.98; tax waived $767.44

## Corruption events

- day 12: CORRUPT DECISION (permit_flip) in Harrowfield: Harrowfield Housing — Rental paid $75.00 to holder Mayor Samuel Ortiz of Harrowfield (Harrowfield Town Council); payer cash $2,447.87 -> $2,372.87. denied permit permit_harrowfield_coal_3_40 (coal) re-filed as permit_harrowfield_coal_12_86 with corrupt appeal bonus 0.30
- day 12: CORRUPT DECISION (permit_flip) in Lakeside: Lakeside General Store paid $75.00 to holder Mayor Priya Nair of Lakeside (Lakeside Town Council); payer cash $532,153.66 -> $532,078.66. denied permit permit_lakeside_coal_3_43 (coal) re-filed as permit_lakeside_coal_12_87 with corrupt appeal bonus 0.30
- day 15: CORRUPTION DETECTED in Harrowfield: permit_flip decision corrupt_0023 (payment $75.00, holder Mayor Samuel Ortiz of Harrowfield); investigation 3 days
- day 15: CORRUPTION DETECTED in Lakeside: permit_flip decision corrupt_0024 (payment $75.00, holder Mayor Priya Nair of Lakeside); investigation 3 days
- day 18: CORRUPTION CONVICTION in Harrowfield: permit_flip decision corrupt_0023: fine due $150.00, paid $75.00 from holder benefit ledger to Harrowfield Town Council treasury, unpaid $75.00; holder Mayor Samuel Ortiz of Harrowfield sanctioned (influence/approval/trust cut)
- day 18: CORRUPTION CONVICTION in Lakeside: permit_flip decision corrupt_0024: fine due $150.00, paid $75.00 from holder benefit ledger to Lakeside Town Council treasury, unpaid $75.00; holder Mayor Priya Nair of Lakeside sanctioned (influence/approval/trust cut)
- day 19: corrupt permit flip SUCCEEDED in Harrowfield: permit_harrowfield_coal_12_86 approved (source permit_harrowfield_coal_3_40 was denied)
- day 19: corrupt permit flip SUCCEEDED in Lakeside: permit_lakeside_coal_12_87 approved (source permit_lakeside_coal_3_43 was denied)
- day 23: CORRUPT DECISION (utility_privatisation) in Ironbridge: Ironbridge Steel Supply paid $75.00 to holder Mayor Tomas Keller of Ironbridge (Ironbridge Town Council); payer cash $498,265.59 -> $498,190.59. garbage utility in Ironbridge privatised by payment (price x1.20 from next billing); billed at flip $93.15
- day 28: CORRUPT DECISION (tax_waiver) in Harrowfield: Harrowfield Timber-to-Lumber Works #1 paid $20.00 to holder County Executive Nora Whitfield (Northfield County); payer cash $130.44 -> $110.44. corporate tax waiver set for next backbone day
- day 28: CORRUPT DECISION (tax_waiver) in Lakeside: Lakeside Timber-to-Lumber Works #1 paid $28.83 to holder County Executive Dario Fontaine (Southport County); payer cash $192.19 -> $163.36. corporate tax waiver set for next backbone day
- day 29: corrupt tax waiver REALISED in Harrowfield: Harrowfield Timber-to-Lumber Works #1 tax waived $6.55
- day 29: corrupt tax waiver REALISED in Lakeside: Lakeside Timber-to-Lumber Works #1 tax waived $11.59
- day 32: CORRUPTION DETECTED in Ironbridge: utility_privatisation decision corrupt_0038 (payment $75.00, holder Mayor Tomas Keller of Ironbridge); investigation 3 days
- day 32: CORRUPT DECISION (utility_privatisation) in Ironbridge: Ironbridge Steel Supply paid $75.00 to holder Mayor Tomas Keller of Ironbridge (Ironbridge Town Council); payer cash $500,152.76 -> $500,077.76. sewage utility in Ironbridge privatised by payment (price x1.20 from next billing); billed at flip $479.00
- day 33: CORRUPTION DETECTED in Ironbridge: utility_privatisation decision corrupt_0041 (payment $75.00, holder Mayor Tomas Keller of Ironbridge); investigation 3 days
- day 35: CORRUPTION CONVICTION in Ironbridge: utility_privatisation decision corrupt_0038: fine due $150.00, paid $150.00 from holder benefit ledger to Ironbridge Town Council treasury, unpaid $0.00; holder Mayor Tomas Keller of Ironbridge sanctioned (influence/approval/trust cut)
- day 35: CORRUPT DECISION (tax_waiver) in Lakeside: Lakeside Timber-to-Lumber Works #1 paid $38.05 to holder County Executive Dario Fontaine (Southport County); payer cash $253.67 -> $215.62. corporate tax waiver set for next backbone day
- day 36: CORRUPTION CONVICTION in Ironbridge: utility_privatisation decision corrupt_0041: fine due $150.00, paid $0.00 from holder benefit ledger to Ironbridge Town Council treasury, unpaid $150.00; holder Mayor Tomas Keller of Ironbridge sanctioned (influence/approval/trust cut)
- day 36: CORRUPTION DETECTED in Lakeside: tax_waiver decision corrupt_0042 (payment $38.05, holder County Executive Dario Fontaine); investigation 3 days
- day 36: CORRUPT DECISION (tax_waiver) in Harrowfield: Harrowfield Timber-to-Lumber Works #1 paid $43.10 to holder County Executive Nora Whitfield (Northfield County); payer cash $287.32 -> $244.23. corporate tax waiver set for next backbone day
- day 37: CORRUPT DECISION (tax_waiver) in Ironbridge: Personal Care — Ironbridge — Care Shortage paid $75.00 to holder County Executive Nora Whitfield (Northfield County); payer cash $13,529.31 -> $13,454.31. corporate tax waiver set for next backbone day
- day 38: CORRUPTION DETECTED in Ironbridge: tax_waiver decision corrupt_0044 (payment $75.00, holder County Executive Nora Whitfield); investigation 3 days
- day 38: corrupt tax waiver REALISED in Ironbridge: Personal Care — Ironbridge — Care Shortage tax waived $337.77
- day 39: CORRUPTION CONVICTION in Lakeside: tax_waiver decision corrupt_0042: fine due $76.10, paid $66.88 from holder benefit ledger to Southport County treasury, unpaid $9.22; holder County Executive Dario Fontaine sanctioned (influence/approval/trust cut)
- day 40: CORRUPTION DETECTED in Lakeside: tax_waiver decision corrupt_0040 (payment $28.83, holder County Executive Dario Fontaine); investigation 3 days
- day 40: CORRUPTION DETECTED in Harrowfield: tax_waiver decision corrupt_0043 (payment $43.10, holder County Executive Nora Whitfield); investigation 3 days
- day 41: CORRUPTION CONVICTION in Ironbridge: tax_waiver decision corrupt_0044: fine due $150.00, paid $138.10 from holder benefit ledger to Northfield County treasury, unpaid $11.90; holder County Executive Nora Whitfield sanctioned (influence/approval/trust cut)
- day 43: CORRUPTION DETECTED in Harrowfield: tax_waiver decision corrupt_0039 (payment $20.00, holder County Executive Nora Whitfield); investigation 3 days
- day 43: CORRUPTION CONVICTION in Lakeside: tax_waiver decision corrupt_0040: fine due $57.66, paid $0.00 from holder benefit ledger to Southport County treasury, unpaid $57.66; holder County Executive Dario Fontaine sanctioned (influence/approval/trust cut)
- day 43: CORRUPTION CONVICTION in Harrowfield: tax_waiver decision corrupt_0043: fine due $86.20, paid $0.00 from holder benefit ledger to Northfield County treasury, unpaid $86.20; holder County Executive Nora Whitfield sanctioned (influence/approval/trust cut)
- day 46: CORRUPTION CONVICTION in Harrowfield: tax_waiver decision corrupt_0039: fine due $40.00, paid $0.00 from holder benefit ledger to Northfield County treasury, unpaid $40.00; holder County Executive Nora Whitfield sanctioned (influence/approval/trust cut)
- day 49: CORRUPT DECISION (permit_flip) in Harrowfield: Harrowfield Housing — Rental paid $75.00 to holder Ortiz kin 1 (Harrowfield Town Council); payer cash $6,721.37 -> $6,646.37. denied permit permit_harrowfield_metal_40_274 (metal) re-filed as permit_harrowfield_metal_49_334 with corrupt appeal bonus 0.30
- day 54: CORRUPT DECISION (permit_flip) in Harrowfield: Harrowfield Housing — Rental paid $75.00 to holder Ortiz kin 1 (Harrowfield Town Council); payer cash $6,484.49 -> $6,409.49. denied permit permit_harrowfield_metal_45_307 (metal) re-filed as permit_harrowfield_metal_54_354 with corrupt appeal bonus 0.30
- day 54: CORRUPT DECISION (permit_flip) in Lakeside: Lakeside General Store paid $75.00 to holder Nair kin 2 (Lakeside Town Council); payer cash $589,790.48 -> $589,715.48. denied permit permit_lakeside_coal_45_303 (coal) re-filed as permit_lakeside_coal_54_355 with corrupt appeal bonus 0.30
- day 55: CORRUPTION DETECTED in Harrowfield: permit_flip decision corrupt_0045 (payment $75.00, holder Ortiz kin 1); investigation 3 days
- day 57: CORRUPTION DETECTED in Harrowfield: permit_flip decision corrupt_0047 (payment $75.00, holder Ortiz kin 1); investigation 3 days
- day 57: CORRUPTION DETECTED in Lakeside: permit_flip decision corrupt_0048 (payment $75.00, holder Nair kin 2); investigation 3 days
- day 58: CORRUPTION CONVICTION in Harrowfield: permit_flip decision corrupt_0045: fine due $150.00, paid $150.00 from holder benefit ledger to Harrowfield Town Council treasury, unpaid $0.00; holder Ortiz kin 1 sanctioned (influence/approval/trust cut)
- day 59: CORRUPT DECISION (permit_flip) in Lakeside: Lakeside General Store paid $75.00 to holder Nair kin 2 (Lakeside Town Council); payer cash $598,043.82 -> $597,968.82. denied permit permit_lakeside_fuel_50_336 (fuel) re-filed as permit_lakeside_fuel_59_385 with corrupt appeal bonus 0.30
- day 60: CORRUPTION CONVICTION in Harrowfield: permit_flip decision corrupt_0047: fine due $150.00, paid $0.00 from holder benefit ledger to Harrowfield Town Council treasury, unpaid $150.00; holder Ortiz kin 1 sanctioned (influence/approval/trust cut)
- day 60: CORRUPTION CONVICTION in Lakeside: permit_flip decision corrupt_0048: fine due $150.00, paid $150.00 from holder benefit ledger to Lakeside Town Council treasury, unpaid $0.00; holder Nair kin 2 sanctioned (influence/approval/trust cut)
- day 63: corrupt permit flip SUCCEEDED in Lakeside: permit_lakeside_coal_54_355 approved (source permit_lakeside_coal_45_303 was denied)
- day 66: CORRUPTION DETECTED in Lakeside: permit_flip decision corrupt_0050 (payment $75.00, holder Nair kin 2); investigation 3 days
- day 67: corrupt permit flip SUCCEEDED in Lakeside: permit_lakeside_fuel_59_385 approved (source permit_lakeside_fuel_50_336 was denied)
- day 67: CORRUPT DECISION (utility_privatisation) in Ironbridge: Ironbridge Steel Supply paid $75.00 to holder Keller kin 3 (Ironbridge Town Council); payer cash $506,272.65 -> $506,197.65. water utility in Ironbridge privatised by payment (price x1.20 from next billing); billed at flip $3,200.00
- day 69: CORRUPTION CONVICTION in Lakeside: permit_flip decision corrupt_0050: fine due $150.00, paid $0.00 from holder benefit ledger to Lakeside Town Council treasury, unpaid $150.00; holder Nair kin 2 sanctioned (influence/approval/trust cut)
- day 70: CORRUPT DECISION (tax_waiver) in Lakeside: Personal Care — Lakeside — Care Shortage paid $75.00 to holder Fontaine kin 1 (Southport County); payer cash $1,887.63 -> $1,812.63. corporate tax waiver set for next backbone day
- day 71: corrupt tax waiver REALISED in Lakeside: Personal Care — Lakeside — Care Shortage tax waived $257.76
- day 71: CORRUPT DECISION (tax_waiver) in Harrowfield: Repair Services — Harrowfield — Repair Shortage paid $75.00 to holder Whitfield kin 2 (Northfield County); payer cash $4,128.93 -> $4,053.93. corporate tax waiver set for next backbone day
- day 72: CORRUPTION DETECTED in Lakeside: tax_waiver decision corrupt_0053 (payment $75.00, holder Fontaine kin 1); investigation 3 days
- day 72: CORRUPTION DETECTED in Harrowfield: tax_waiver decision corrupt_0054 (payment $75.00, holder Whitfield kin 2); investigation 3 days
- day 72: corrupt tax waiver REALISED in Harrowfield: Repair Services — Harrowfield — Repair Shortage tax waived $153.76
- day 75: CORRUPTION CONVICTION in Lakeside: tax_waiver decision corrupt_0053: fine due $150.00, paid $75.00 from holder benefit ledger to Southport County treasury, unpaid $75.00; holder Fontaine kin 1 sanctioned (influence/approval/trust cut)
- day 75: CORRUPTION CONVICTION in Harrowfield: tax_waiver decision corrupt_0054: fine due $150.00, paid $75.00 from holder benefit ledger to Northfield County treasury, unpaid $75.00; holder Whitfield kin 2 sanctioned (influence/approval/trust cut)
