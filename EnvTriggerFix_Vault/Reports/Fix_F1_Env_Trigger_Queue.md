# Fix note — env trigger vs queued packages (red-team audit 2, F1)

Bug: `_maybe_policy_change` (the env_standard trigger) checked only
the per-policy cooldown, never queued packages, while
`_round_entries` already excluded queued policies from bargaining
rounds. A trigger move while a state package containing
env_standard was queued would head-block the package for at least
90 days (fresh cooldown) plus until env returned to exactly the
agreed old value, starving every state permit behind it in FIFO
and enacting a stale deal on clearance. Zero in-run impact so far
(no env package in either bureaucracy vault), but the builder's
"nearly unreachable" claim was false for the trigger path.

Fix (minimal, in `vespera/governments.py` only): new helper
`_queued_package_id` mirrors the `_round_entries` exclusion scan
(same kinds, same entry shape). In `_maybe_policy_change`, when
the trigger WOULD move env_standard and env_standard sits in a
queued package or unilateral item at the state government, the
move is skipped and logged — a `trigger_skips` record {day, gov,
policy, package_id, would_be, current} plus a GovEvent of kind
`trigger_skipped_queued` carrying government, policy, and
package_id — and the package entry is left untouched. The trigger
may fire for that policy again once it is no longer queued. No
policy change is recorded for a skip, and no fresh cooldown is
set (a cooldown here is exactly the 90-day head-block of F1).

Tabled for tribunal override (NOT implemented): packages dropping
stale entries on trigger moves (breaks whole-or-nothing, needs its
own decision); trigger moves themselves queued behind packages.

## Evidence in this worktree

- New tests: `tests/test_env_trigger_queue.py` (4 tests) —
  skip + log + package intact + no cooldown for a queued package
  and a queued unilateral package; trigger fires once the package
  leaves the queue; a package for another policy does not block
  the env trigger. All 4 pass.
- 75-day standard run (`EnvTriggerFix_Vault/`, seed 20261024,
  day-22 coal event): ops 148, capital $35,288.69, demographics
  27,018.792938123803, settlements 1.0 / 964.0, bail 44 / 14,
  prison 4 = 4, validation passed, gaps [], packages 5 (5
  enacted), policy changes 10, wages $1,811.23 — ZERO diffs vs
  the bureaucracy baseline on every headline figure. Reason,
  proved from the vault figures: the only env move is the day-4
  trigger move (before any package exists, day 30+), and no
  package contains env_standard (state pkg_002 is building_code
  only), so the guard's condition never held in the standard run
  and the guard never fired. The guard's behaviour itself is
  proved by the unit tests, not by this run.
- Determinism: PYTHONHASHSEED 0 vs 42 figures.json, zero
  differing keys.
- Full worktree suite: see the builder's report (run after this
  note was written); the new tests are included in it.

## Limitations

- The guard covers the env_standard trigger only, because it is
  the only trigger writer on policies. If a future trigger is
  added for another policy, it needs the same guard (the helper
  is policy-generic; the call site is not).
- `trigger_skips` is not dumped by `run_bureaucracy.py`
  (figures.json carries policy_changes only); the skip log is
  readable via the world object and the unit tests. A run script
  that dumps it is a follow-up, not part of this guard fix.
- Pre-fix checkpoints: `trigger_skips` is created lazily via
  getattr in the guard, so unpickled pre-fix worlds do not crash
  on a skip; `gov_events` follows the existing code's plain
  append pattern.
