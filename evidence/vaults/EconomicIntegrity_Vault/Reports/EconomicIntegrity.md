# Economic integrity -- design, rules, and what was NOT built

## Rank 6 decisions

- Media influence stock: decay 2%/day, cap 0.25 per faction, applied after the outlet loop (gross delta still reported in faction_delta_by_faction).  Stance stays frozen at formation (not changed in this package).
- Best-medium outlet selection: _media_for_town returns the highest-rank operating outlet, so wiring upgrades add at most one outlet per medium step instead of one every 3 days.
- Policy: 90-day cooldown, tighten 0.10 -> 0.25 at Green >= 0.20 (original first change preserved), then to 0.40 at >= 0.35, loosen one step below 0.10.  _policy_changed is now a has-ever-changed flag only, not a gate.
- NOT built: decay of non-media faction influence (permit-driven influence in governments.py still only rises, capped at 1.0) -- so total faction influence can still reach 1.0 from permits alone; only the media-attributable part is now bounded and fading.  Stated, not hidden.

## Rank 7 decisions

- Price: mean reversion 10%/traded day to fundamental = (entity cash + last-30-days profit) / 1,000, clamped $0.50-$200; earnings signal and court-fine shock kept, +5% buy drift removed.  Clamp kept, not raised.
- Dividends: eligibility on last-30-days profit > 0 (not cumulative-ever); amount still 5% of (cash - $1,000) weekly.
- Tax: dividends and trading gains withheld at existing rates (corporate 21%, pop-pool personal tier rate, family 10%, government exempt), routed to governments via _pay_tax_to_governments; holders receive net, issuers pay gross, so identities hold.  Trading gains use average-cost basis per (ticker, holder), current price as fallback basis when none was recorded.
- NOT built: tax on family direct trades (families.py bypasses _trade, so no cost-basis record exists for them); tax on a holder whose basis predates this package (fallback = current price, zero gain).  Stated, not hidden.

## Rank 8 decisions

- Re-issue: issue = max(0, shortfall - principal - written_off_total), capped at $10,000 as before.  Written-off principal is shielded, so a default is not restored the next day; new borrowing covers only new deficit or re-borrowing of amounts actually repaid.
- Net report: treasury - interest_due (integrated net), per government and total in EconomyWorld.totals().  The old treasury - total_owed figure is no longer used as the net position.
- NOT redone: the demographic debt identity fix (interest_repaid_total, repaid_total = principal only) -- that accounting is unchanged and its test still passes; this package fixes default behaviour and the net report only.
- NOT built: a full debt-restructuring / creditor system (haircut negotiation, maturity, secondary market) -- default here is still a mechanical 50% write-off after 30 negative days.
