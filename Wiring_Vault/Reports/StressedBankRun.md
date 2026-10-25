# Stressed bank run (labelled, NOT organic)

A second WiringWorld, seed 20261024, ran 60 days, then apply_bank_stress() defaulted every active loan of the operating bank through the institutions layer's own _default_loan path, plus a documented stress asset write-down taking equity $100 below zero.  The next backbone step failed the bank through the existing institutions failure rule, and the central-bank layer resolved it through its existing resolution path.  This is a stress test, not an organic run failure.

- Bank: Credit — Ironbridge — Capital Shortage
- Resolution day: 61
- Deposits at failure: $78.47
- Payout paid: $0.08
- Payout shortfall: $78.39
- Uninsured total: $0.00
- Deposit insurance fund after: $0.00 (premiums $0.08, payouts $0.08)

Note: the payout is tiny because the stressed bank had only just begun operating when stressed (deposits $78.47, one day of premiums collected), so the fund held almost nothing.  The $78.39 shortfall is the insured amount the fund could not cover — a real fund adequacy gap, not a rounding error.
