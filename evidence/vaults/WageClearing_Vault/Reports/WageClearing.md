# Labour-market wage clearing -- design, results, and what was NOT built

Full design is in the header of vespera/wage_clearing.py; every day's signal and wage is in Entities/wages.md.

## How a wage moves

- Signal (measured daily, after the base step): pool-weighted free skilled and free lab shares from the construction ledgers of the three backbone towns. Settlements have no construction ledgers and are excluded, stated in the module header.
- Target = base band wage x (1 + 0.60 x (0.75 - free_share)), clipped to [0.60, 1.60] x base. Skilled and professional use the skilled signal; unskilled uses the lab signal. Base bands are the economy's own: unskilled $1.50, skilled $2.50, professional $4.00.
- The clearing wage moves toward its target by at most 1% of the current wage per day, rounded to 4dp.
- Effect channel: EconomyWorld.band_wage, which the base step reads daily for its wage bill, price-index wage component, real wage, and (via the bail self-post limit) bail posting capacity. The write happens after today's base step, so it takes effect in tomorrow's bill -- a one-day lag, stated.

## Limits and gaps, stated plainly

- Company and service wage bills in layers that read WAGE_PER_DAY = 2.00 as a module constant still use $2.00. A wrapper cannot move a constant without editing those modules. Making clearing reach company wage bills is a future BACKBONE change (replace WAGE_PER_DAY reads with the economy band wage or a wage service); it is not faked here.
- The 0.75 neutral free share is a documented clearing reference constant, not a measured quantity. The wage itself is never preset: it is computed daily from the measured free share.
- No named workers, no scripted wage outcome, no preset wage list.
