# Fertility -- design, factor table, and what was NOT built

Full design is in the header of vespera/fertility.py; every day's factor value is in Entities/fertility.md.

## How births move

- Base rate unchanged: fertile band (young + prime working-age) x 0.012 / 0.50 = 0.024 per fertile person per year, /360 per day.
- Each day, before the base step, the wrapper measures 14 signals the sim already computes, turns each into a bounded multiplier, and sets every cohort's fertility_multiplier to their product, clamped to [0.70, 1.30].  A settlement created during a step keeps 1.0 for its first day.
- The inner-module change is only TownCohorts.fertility_multiplier (default 1.0) in demographics.py; without it a wrapper cannot reach births, which are computed inside DemographicsWorld.step().

## Factor table (signal day 1 -> day 75, factor day 1 -> day 75)

| factor | signal | factor | bounds | direction |
|---|---|---|---|---|
| food | 0.5000 -> 0.6514 | 1.0000 -> 0.9546 | [0.85, 1.15] | down |
| income | 1.0000 -> 0.8726 | 1.0000 -> 0.9809 | [0.92, 1.08] | up |
| wealth | 1.0000 -> 0.7241 | 1.0000 -> 0.9724 | [0.95, 1.05] | up |
| housing | 0.9047 -> 0.8570 | 0.9891 -> 0.9986 | [0.9, 1.1] | down |
| health | 0.0000 -> 0.0650 | 1.0000 -> 0.9838 | [0.85, 1.0] | down |
| employment | 0.0000 -> 0.1190 | 1.0500 -> 1.0202 | [0.85, 1.05] | down |
| security | 0.3000 -> 0.6000 | 1.0000 -> 0.9400 | [0.9, 1.05] | down |
| cohesion | 0.7500 -> 0.8500 | 1.0000 -> 1.0200 | [0.95, 1.05] | up |
| trust | 0.5979 -> 0.5937 | 0.9996 -> 0.9987 | [0.9, 1.1] | up |
| fear | 0.3000 -> 0.4742 | 1.0000 -> 0.9565 | [0.85, 1.05] | down |
| radicalisation | 0.2500 -> 0.3857 | 1.0000 -> 0.9661 | [0.85, 1.05] | down |
| dependency | 0.5625 -> 0.5653 | 0.9975 -> 0.9969 | [0.9, 1.1] | down |
| cost_of_living | 1.0000 -> 1.1326 | 1.0000 -> 0.9735 | [0.9, 1.05] | down |
| displacement | 0.0000 -> 0.0000 | 1.0000 -> 1.0000 | [0.9, 1.0] | down |

## Limits and gaps, stated plainly

- Female education/contraception, childcare, partnership rates, and cohort child mortality are real-life fertility factors the sim does not measure in a usable form; they are NOT included, and inventing them would be worse than omitting them.
- Town grievance is saturated at ~0.90-0.95 from day 1 in this chain, so it carries no variation to read; cohesion is the social signal used instead.
- Income and wealth are indexed to their first measured values (wealth's reference is the first non-zero day, since no families exist at day 0) because the sim has no absolute poverty line.
