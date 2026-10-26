# Organic acquisitions -- design, results, and what was NOT built

Full design is in the header of vespera/acquisitions.py; every attempt with its calculation is in Entities/acquisitions.md.

## How an acquisition happens

- A motive fires only after its measured condition has held for 5 consecutive days (shortfall, profitability + cash, downstream profit, distress, granted patents, or transport activity).
- Candidates are scanned from the world as it is (operating companies, their town/sector/cash/profit/workforce/status, listed corporations by market cap).  No candidate list, no named targets.
- Gain = target workforce x margin per unit x 90 days x diminishing factor - price - integration cost; margin from TRANSFORMS prices minus input costs ($2/worker-day proxy for non-goods sectors).  Proceed only if gain > 0 and payback <= 180 days.
- Valuation: listed corporation = market cap (price x shares outstanding) + 20% premium; unlisted = cash + cumulative profit + 20%; distressed = 50% of book, floored at $50, never negative.  Technology licence fee = $200 flat.
- Affordability: buyer cash must cover price + integration + $500 reserve.  Acceptance is a deterministic md5 draw (0.80, 0.90 distressed) with a negotiated band (+10% re-offer); refusals carry a 30-day pair cooldown.
- Control: the target joins the buyer's corporation (created if needed, board = buyer first) or, for a listed corporation, its board is set to the buyer; cash-sweep/shortfall mechanics then apply to company members.

## Limits and gaps, stated plainly

- NO shareholder buyout: the price is paid to the target entity, existing shareholders keep their shares and future dividends.  Paying every shareholder individually is not modelled.
- NO output-allocation priority: a subsidiary's backbone operation still sells through town/country pools; first-allocation to the buyer would need a backbone refactor.
- NO lab ownership or patent transfer: technology is an exclusive licence (50% of future royalties of the lab's granted patents, transferred daily with the lab licensing total adjusted by the same amount so the lab cash identity holds).  The patent holder stays the lab.
- NO acquisition of a company already in another corporation (would desynchronise the exchange mirror), no utility or lantern targets, no government acquisitions (governments buy stakes via the existing $500/listing exchange route only), no nationalisation.
- Workforce attrition is a cash integration cost only: company workforce is re-derived by the base layer daily, so a headcount cut here would be overwritten and is not faked.
- Distribution gain is cash-flow based, not price-spread based: general-goods distributors do not exist, so there are no per-route goods prices to measure a spread from; transport companies and power distributors, as they actually exist, are the targets.
