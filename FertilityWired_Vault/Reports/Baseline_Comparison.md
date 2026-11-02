# Baseline comparison: food chain vs transport-leg control

Control = fresh TransportLegWorld-only run, same seed, days,
and day-22 coal event.  Doc baseline (transport-leg vault) is
reference only.

| Figure | Food chain | Control | Doc baseline |
|---|---|---|---|
| Operations | 143 | 152 | 148 |
| Capital | $8,280.54 | $49,870.72 | $35,173.53 |
| Demographics | 27006.472016362517 | 27007.731010578456 | 27018.79 |
| Settlements | 1.0/1072.0 | 1.0/964.0 | 1/964.0 |
| Bail | 46.0/16.0 | 50.0/17.0 | 44/14 |
| Prison | 7.0 = 7.0 | 5.0 = 5.0 | 4 = 4 |

## Attribution (every move explained, not just listed)

- Farm/processor earnings follow actual output, not capacity:
  idling processors earn 0 (and pay idle wages) instead of
  capacity x margin; farms earn on harvested grain at a
  negative margin (mine pattern).  See fc_food_idle_wages and
  the earnings booking check in Validation.md.
- Institutions no longer spend cash on void food: hospitals
  and stations keep that cash (D-F4); their food comes from
  town stocks instead.  NOTE: institution cash is separate
  from the construction shared pool, so this does NOT move
  the Capital row above -- that move is actual-vs-capacity
  earnings, farm subsidies, and idle wages, plus RNG.
- Grievance reads delivered supply (D-F11).  Within-run,
  Ironbridge fell 0.96 -> 0.8827 over 75 days, but at day 75
  it is still ABOVE the capacity-flow control (0.8611):
  delivered supply is still tiny against need, and the
  other grievance components plus RNG differ between the
  runs.  The grievance benefit requires production scale,
  not just the switch -- reported as a consequence, not
  as an improvement at this stage.
- RNG stream shifts where farm formation draws (construction
  rng choice per farm capacity): downstream site capacities
  move slightly vs control even where food is not the cause.
- All other moves (settlement timing, ops count, demographics
  via fertility-independent paths) are knock-ons of the above
  and are reported as such, not attributed to food directly.

## Control grievance (capacity-flow food_share, for contrast)

- Ironbridge: 0.8735
- Lakeside: 1.0
- Harrowfield: 1.0

Food-chain grievance per town per snapshot is in Town_Tables.md.
