# Trust state machine — implementation and proof coverage

Government trust ONLY. Construction-authority trust keeps its own
+0.02/day reversion in construction.py, untouched.

## Fields (vespera/governments.py, Government dataclass, after `trust`)

trust_sanction_day, trust_cooldown_until, trust_pre_sanction,
trust_scar_cap, trust_fine_open, trust_fine_writeoff_day,
trust_clean_days, trust_scar_holder, trust_scar_day,
trust_cap_lifted. All live on the Government object (authority),
never on the holder — holder succession therefore cannot lose the
scar (test-proved).

## Transitions (GovernmentsWorld._advance_government_trust, called

from _fiscal_step in place of the old reversion loop)

- Clean: old behaviour exactly — if trust < 0.60, +0.02/day
  toward 0.60. (This is why the rule adds no drift when it never
  fires: the clean branch IS the old code.)
- Frozen: no trust movement at all. Frozen while
  day < trust_cooldown_until (sanction + 30) OR (fine open AND
  day < sanction_day + 60, the O4 cap).
- Scarred: +0.005/day toward trust_scar_cap (pre-sanction trust
  − 0.05, ratcheted via min() on repeat sanctions, clamped
  [0, 1]); clean days accumulate; trust stops at the cap.
- Cap lifted: after 90 clean days, cap cleared
  (trust_scar_cap = None, trust_cap_lifted = True, GovEvent
  "trust_cap_lifted"), then +0.005/day toward 0.60; on reaching
  0.60 all scar fields reset to defaults (Clean).
- O4 write-off: if a fine is still open at sanction_day + 60,
  trust_fine_open = False, trust_fine_writeoff_day = day, GovEvent
  "trust_fine_writeoff". The unpaid amount stays in
  fines_unpaid_total; only the freeze ends.
- Routed permits (_decide_routed): while frozen, the +0.01 trust
  bonus on approval and the −0.02 dip on denial are skipped
  (holder approval and reputation still move). While scarred,
  the approval bonus is clamped at the scar cap. In clean /
  cap-lifted states behaviour is the old min(1.0, trust + 0.01)
  / −0.02.

## Sanction unification (the "FIRST" in D16)

- corruption.py _convict: fine REVENUE stays pot-capped
  (gov.add_revenue + gov_fine_revenue only when fine_paid > 0).
  The SANCTION (holder influence −0.20, approval −0.30,
  gov.record_sanction → trust −0.15 floored at 0.0) now fires
  whenever gov is not None, regardless of fine_paid. The old rule
  skipped the entire sanction when fine_paid was 0.
- migration_settlement.py settlement conviction: revenue rule
  unchanged; trust cut −0.05 → unified −0.15 via
  authority.record_sanction(day, holder, fine_unpaid).
- Bribery-eligibility cooldown (_sanctioned_until, both layers)
  is set to day + 30 at conviction alongside trust_cooldown_until:
  agreement by construction, not by re-pointing the dict.

## Worked trajectory (single sanction, trust 0.60, fine paid in full)

Day 0 sanction → trust 0.45, cap 0.55, frozen days 0–29.
Day 30 scarred: +0.005/day → cap 0.55 reached day 49.
Days 50–119 clean days accumulate at the cap.
Day 119 cap lifted → +0.005/day toward 0.60.
Day 129 trust 0.60 → fields reset, Clean.
With an unpaid fine, frozen extends to day 59 (O4 write-off day
60), scarred from day 60, cap reached day 79, cap lifted day
149, 0.60 reached day 159. Test-proved (test_trust_rule.py:
frozen_blocks_reversion_then_scarred_recovery covers the paid
trajectory day by day; o4_writeoff covers the unpaid trajectory
to day 60).

## Proof coverage: tests vs in-run

| Behaviour | Tests | In-run (75d) |
|---|---|---|
| record_sanction fields, frozen state | yes | yes (5 authorities frozen) |
| Freeze blocks reversion (cooldown + fine-open) | yes | yes (trust flat during frozen windows) |
| Scarred recovery +0.005/day toward cap | yes | NO — no authority reaches scarred in 75d |
| 90-day cap lift, reset at 0.60 | yes | NO — needs 120+/150+ days |
| Second-sanction min() ratchet | yes | yes (northfield trust 0.48→0.03→0.00) |
| O4 write-off at sanction+60 | yes | NO — earliest day 78 > 75 |
| Holder succession keeps scar | yes | n/a (no succession in-run) |
| Pre-rule checkpoint compat (stripped attrs) | yes | n/a |
| Routed-permit frozen skip | yes | yes (trust flat across frozen windows incl. routed decision days; score effect in §2 of Attribution) |
| _convict unconditional at fine_paid=0 | yes | yes (4 zero-fine sanctions fired) |
| Settlement cut −0.15 | yes | yes (2 settlement convictions) |
| Fallback 0.60 unchanged + firewalled | yes | n/a |

## Checkpoint / resume

Trust fields are ordinary dataclass fields on Government objects
in the world graph, so they pickle with the world. Proved:
pickle round-trip at day 40 (5 sanctioned authorities) preserves
all scar fields exactly. Post-restore stepping to day 75 differs
from the uninterrupted run in exactly 3 totals keys, all one
migration-fuel float wobble (migset_fuel_available 3468.438 vs
3468.446, replenished persons/units to match, ~0.008 persons) —
and the identical first divergence (day 67, same key, same two
values) occurs between two fresh uninterrupted worlds in the same
process. So the wobble is pre-existing, not a checkpoint artifact
and not a trust artifact. No trust, conviction, permit, capital,
ops, bail, or prison key diverges post-restore.

## Isolation (Class R)

No zero-conviction 75-day seed was found in a 22-seed scan
(12–16 convictions per seed — corruption fires too often for a
clean window). Isolation therefore rests on: (a) the clean branch
of _advance_government_trust is literally the old reversion loop,
and _decide_routed with no frozen authority executes exactly the
old movements — the rule is provably a no-op until the first
sanction; (b) the attribution run's conviction subset property
(post ⊆ pre, section 1 of Attribution); (c) no sanctions-disabled
flag was added to production code to fake a control. A longer
isolation (e.g. a run with corruption formation suppressed at
the test harness level, not in production code) is possible but
was not needed: (a) is a code-identity argument, not a
statistical one.

## Multi-seed determinism

Seeds 0, 42, 12345, PYTHONHASHSEED 0 vs 1: totals, day-75 trust,
and conviction lists byte-identical in all three seeds.
