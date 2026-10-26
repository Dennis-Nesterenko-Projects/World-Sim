# Audience — before/after readership

## Old rule (what readers did before this build)

Every operating outlet held the full flat audience for its
medium (town population x medium penetration), regardless of
how many outlets the town had. Two outlets in one town meant
two full audiences; every outlet added its full faction delta;
every outlet filed news; price convergence applied once per
outlet. The "best outlet" helper picked one outlet for the
town by medium rank.

## New rule (this build)

Readers choose. Per town per day, the addressable audience is
town population x the best penetration among operating
outlets, split by weight = credibility x stance affinity x
price factor. A lone outlet keeps fraction 1.0 and its old
audience exactly; multi-outlet towns split one audience.

## Day-75 readership (split vs old flat)

| Town / outlet | Medium | Stance | Status | Split audience | Old flat | Share |
|---|---|---|---|---|---|---|
| Ironbridge Print News | print | industrial | operating | 1,060.29 | 960.00 | 0.4418 |
| Ironbridge Broadcast News | broadcast | industrial | operating | 1,339.71 | 2,400.00 | 0.5582 |
| Lakeside Print News | print | industrial | operating | 667.36 | 720.00 | 0.3708 |
| Lakeside Broadcast News | broadcast | industrial | operating | 762.25 | 1,800.00 | 0.4235 |
| Lakeside Broadcast News (green) | broadcast | green | operating, niche | 370.39 | 1,800.00 | 0.2058 |
| Harrowfield Print News | print | industrial | operating | 755.83 | 480.00 | 0.6299 |
| Harrowfield Broadcast News | broadcast | industrial | closed, distress | 0.00 | 1,200.00 | 0.0000 |
| Harrowfield Broadcast News (green) | broadcast | green | distressed, niche | 444.17 | 1,200.00 | 0.3701 |

Notes:

- A print outlet's split audience can EXCEED its old flat
  audience (Ironbridge print 1,060 vs 960; Harrowfield print
  756 vs 480). That is correct under the split model: the
  town's reached population is set by the best medium
  present (broadcast, 0.20), and print takes its share of
  that larger reached population. The split is of the
  town's reach, not of each medium's own penetration.
- The Harrowfield niche outlet survives at share 0.3701
  while the main broadcast outlet closed on cash distress
  (not audience loss): split subscription revenue fell for
  the main outlet when the niche took share, and its cash
  went negative past the 10-day grace. That is audience
  choice biting through money, not through the audience
  closure rule.
- No audience closure fired in 75 days. The lowest live
  share at day 75 is 0.2058 (Lakeside niche), well above
  the 0.10 threshold. With 2-3 outlets per town and
  weights in a narrow band (credibility 0.70-0.95,
  affinity floored at 0.20, price factor 0.75-0.95), a
  sub-0.10 share needs a fourth outlet or a much weaker
  one. The mechanism is unit-proved (a forced 5% share
  closes after the 14-day grace), and the threshold's
  in-run reachability is honestly rare at current outlet
  counts -- it is a guard against future collapse, not a
  frequent event. Lowering the threshold to force firings
  would be tuning the guard to the test, not to the town.

## Formation from demand, in-run

Two niche outlets formed, both green-stance, both in towns
where green sector affinity (health enterprises) cleared
0.25 while no green outlet existed. No niche formed in
Ironbridge (green affinity below 0.25 there; industrial
already served). No outlet formed into a saturated town:
the demand gate (unserved >= 5% of town population) was
satisfied on every formation on the current three-medium
ladder, as designed -- its bite is against duplicates and
ladder extensions, stated in code, not claimed as a live
constraint in this run.
