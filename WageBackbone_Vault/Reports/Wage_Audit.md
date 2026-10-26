# Wage backbone -- money identities audit (design §3)

Method: a fresh 75-day BailPrisonWorld run (seed 20261024, day-22 coal event, same config as run_wage_backbone.py) with diagnostic wrappers around CompaniesWorld._merge_day / _levy_taxes / _reverse_flat_tax / _corp_cash_moves / _investment_transfers / _try_form_corporations / _step_waste_hauling. The wrappers RECORD flows; they change no rule. Full series in the harness output (audit run, not a vault file).

## A. Merge-day cash identity (per company, per day)

- Checked 2921 company-days with a levy record; violations (tolerance $1e-6): 0.
- Identity verified: dCash == profit_day - bracket - personal + corporation-cover moves + investment/formcorp moves, where profit_day is the merge path's profit (operation margin, mine margin+subsidy, grid delta, service revenue-wages). For operation companies the wage is already netted inside the margin (formation wage); the clearing wage enters their books as the wages_total booking, verified separately below.
- Wage-bill booking mismatches (wages_total delta vs recorded wage_bill_day sum): 0 -- every booked wage bill equals the clearing-wage bill actually deducted, never $2.00 flat.
- Two in-merge flows the naive identity misses, both accounted for in the check: corporation cover (members above $2,000 contribute 5% of excess to the corporation; distressed members are covered) and investment transfers + corporation formations, which also run inside _merge_day. Without those two, the naive check flags 421 company-days; with them, 0.

## B. Per-kind reversal audit (D18, re-run post-wage)

- Flat claimed in merge (sum of flat_day over all levy calls): $56,897.84.
- Flat actually reversed (sum of _reverse_flat_tax amounts): $57,414.06.
- Flat claimed on positive claims only: $57,414.06 -- EXACTLY equal to reversed. Every positive flat claim is reversed in full.
- Flat claimed on negative claims (mine margins below zero x 0.11): $-516.22 -- these reverse $0 by design (_reverse_flat_tax early-returns on amount <= 0). This fully explains reversed > flat claimed (+$516.22).
- Bracket (corporate 21% cash actually paid): $111,115.50; personal withholding (actual headcount): $9,616.89.
- D18(a) as literally written (bracket + reversed == fiscal flat): gap $111,631.72 -- DOES NOT HOLD, and cannot hold structurally: bracket is 21% of profit, an independent tax, not a component of flat. What holds instead, and is the substantive content of D18: (i) reversed == flat claimed on every positive claim; (ii) the flat WAS taken upstream in both suspect paths -- services: the services step deducts tax = revenue x 0.11 from business cash and pays governments (services.py), and the merge flat_day = rev_day x 0.11 is computed on the same rev_day; construction: the governments fiscal step deducts margins x 0.11 from construction capital into treasuries (governments.py _fiscal_step, also inside capital_spent_total), and the merge flat_day = margin x 0.11 is the same margin. The reversal therefore returns money actually taken, in both paths; it creates nothing. This reading is pre-existing (the flat/reversal code predates the wage build); the wage build changes the amounts only.
- Service-company suspect case, re-checked explicitly: flat_day = rev_day x 0.11 with wage_day = cost_day - flat_day from the cost snapshot. Upstream, cost_day = service wages + service tax, and service tax = rev_day x 0.11, so wage_day == upstream service wages exactly. The snapshot derivation closes under clearing wages (wage_bill mismatches 0 above include all service companies). The service wage_day total in the audit is the clearing-wage wage bill, not $2.00.
- Per-kind series (flat / reversed / bracket / personal / calls) -- see figures: construction Ironbridge flat $8,878.50 reversed $9,340.35 (difference is the mine-negative adjustment, see above), Lakeside $3,907.79 / $3,940.45, Harrowfield $4,403.82 / $4,425.52; service Ironbridge $25,718.33 / $25,718.33 exact, Lakeside $6,635.45 / $6,635.45 exact, Harrowfield $7,353.95 / $7,353.95 exact; grid/utility/telecom/waste flat $0 (no flat to reverse -- grid excluded from the fiscal margin base, utilities/waste levied outside the merge with flat_day 0).

## C. Construction capital walk

- Start $10,000.00 -> end $45,139.87.
- Earned (sum capacity x margin) $156,273.76; tracked spent (site spend + fiscal tax + housing, i.e. capital_spent_total) $120,864.55; merge margins removed $156,273.76 (exactly equal to earned -- every operating margin is transferred to its company once per day it exists).
- Reversed flat returned to capital $57,414.06; mine subsidies $4,692.87; capital-paid waste fees $2,615.98 (raw waste-phase capital delta $3,515.98 minus premises below); waste-hauler premises $50/day x 18 building-days observed at phase start (approximate: same-phase formations add days not counted here); company investment transfers into capital $100,883.99 (recorded total $101,783.99 net of premises).
- Walk predicted end $39,224.64; residual $5,915.23.
- Residual decomposition (measured from final state, not assumed): court awards to untracked payees held in the capital pool +$17,468.40 (companies registry court_to_untracked_total; payer-side capital payments $0 in this run); institutions net -$4,342.54 (loans made $2,760.91 - deposits $2,753.30 - repayments $863.37 - union dues $3,486.78); remainder -$7,210.63 is services premises daily costs (services.py funds premises from capital with NO entry in capital_spent_total) plus any smaller uncounted flow. The design §3.4 formula (delta = margins - site spend - subsidies) cannot close on its own: it omits investment transfers, reversals, waste fees, courts, institutions, and services premises. The walk above is the fuller accounting; the residual is bounded and its two largest parts are measured, not hidden.
- Wage vs formation-rate decomposition of the capital move vs the flat baseline ($44,469.96, 136 ops): end capital +$669.91 (+1.5%) while ops +14 (+10.3%), so capital per operation FALLS $327.72 -> $300.93. The move is formation-led (more, smaller operations under clearing wages), not margin-led: earned total $156,273.76 is spread over more operations. A per-operation formation-wage decomposition is NOT recoverable post-hoc (formation-day wages are not stored per operation) -- stated as a limitation, not papered over.

## D. Lag identity

- Operative bands on day D equal the published next bands of day D-1 for all 74 transitions: violations 0.

## E. Bail escrow + prison

- Bail: set 38, posted 12, refunded 10, forfeited 2; escrow identity gap $0.00e+00 (posted - refunded - forfeited - held = 0).
- Prison register 2.0 = security 2.0: gap 0.
- Validation passed: True; gaps: [].

## F. Insurer identity (D17 NOT landed)

- D17 (insurer bracket tax) has not landed: insurers remain untaxed in this build, as before. Their wage bills now use the clearing wage (insurance.py read site converted; insurer wages_total is inside the company wages total in figures.json). The untaxed-insurer gap is therefore stated with clearing wages in the wages delta, per design §3.6 either-way clause: insurer profit (premiums - claims - clearing wages) is untaxed, exactly as it was untaxed with $2.00 wages. No insurer tax figure is claimed.

## G. No double-count

- The economy wage bill is a reporting aggregate (economy totals only) and is never added to company wage bills: BailPrisonWorld.totals() does not carry economy keys at all (known item-9 finding), and the run script reads economy totals separately. Construction margins are counted once: earned into capital at the construction step, removed from capital at the merge when paid to the company (investment-capital separation, companies.py) -- proved by merge margins == earned exactly above.
