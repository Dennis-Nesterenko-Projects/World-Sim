"""Env trigger vs queued packages (red-team audit 2, F1).

_maybe_policy_change (the env_standard trigger) used to check only
the per-policy cooldown, never queued packages, while _round_entries
already excluded queued policies from bargaining rounds. A trigger
move while a state package containing env_standard was queued would
head-block the package for at least 90 days (fresh cooldown) plus
until env returned to exactly the agreed old value, starving every
state permit behind it in FIFO. The fix: the trigger SKIPS a policy
in a queued package, logs the skip, and leaves the package alone.
The trigger may fire for that policy again once it is no longer
queued. Alternatives (packages dropping stale entries; trigger
moves queued behind packages) are tabled for tribunal override,
not implemented here.

GovernmentsWorld-direct tests (no full chain step), following
tests/test_bureaucracy.py.
"""

from world_sim.governments import GovernmentsWorld, STATE_ID


def _fresh():
    return GovernmentsWorld(seed=20261024)


def _state_with_env_package(govw, unilateral=False):
    """State government with env_standard 0.10 and one queued
    package entry moving env_standard 0.10 -> 0.25. Returns
    (state gov, package record)."""
    govw.day = 1
    gov = govw.governments[STATE_ID]
    assert gov.policies["env_standard"] == 0.10
    entry = {"kind": "policy", "policy": "env_standard", "old": 0.10,
             "new": 0.25, "stances": {}, "signal": 0.0}
    pkg = govw._enqueue_package(gov, [entry], unilateral=unilateral)
    return gov, pkg


def _arm_trigger(govw):
    """Green influence above the 0.20 tighten threshold with the
    env cooldown expired, so the trigger WOULD move 0.10 -> 0.25."""
    govw.factions["faction_green"]["influence"] = 0.25
    govw._policy_cooldown_until.pop((STATE_ID, "env_standard"), None)


def test_trigger_skips_queued_env_policy_and_logs_skip():
    govw = _fresh()
    gov, pkg = _state_with_env_package(govw)
    _arm_trigger(govw)
    govw._maybe_policy_change()
    # Policy did not move; package entry untouched, still queued.
    assert gov.policies["env_standard"] == 0.10
    assert pkg.status == "queued"
    assert len(gov.queue) == 1
    assert gov.queue[0].ref.entries[0]["policy"] == "env_standard"
    assert gov.queue[0].ref.entries[0]["old"] == 0.10
    assert gov.queue[0].ref.entries[0]["new"] == 0.25
    # No policy change recorded, and no fresh cooldown set (a
    # cooldown here is exactly the 90-day head-block of F1).
    assert not [c for c in govw.policy_changes
                 if c["policy"].endswith("env_standard")]
    assert (STATE_ID, "env_standard") \
        not in govw._policy_cooldown_until
    # Skip logged with government, policy, and package_id, in
    # both vault-readable places.
    assert len(govw.trigger_skips) == 1
    skip = govw.trigger_skips[0]
    assert skip["gov"] == STATE_ID
    assert skip["policy"] == "env_standard"
    assert skip["package_id"] == pkg.package_id
    assert skip["would_be"] == 0.25 and skip["current"] == 0.10
    assert [e for e in govw.gov_events
            if e.kind == "trigger_skipped_queued"
            and pkg.package_id in e.reason]


def test_trigger_skips_queued_unilateral_env_package():
    govw = _fresh()
    gov, pkg = _state_with_env_package(govw, unilateral=True)
    _arm_trigger(govw)
    govw._maybe_policy_change()
    assert gov.policies["env_standard"] == 0.10
    assert govw.trigger_skips[0]["package_id"] == pkg.package_id
    assert not [c for c in govw.policy_changes
                 if c["policy"].endswith("env_standard")]


def test_trigger_fires_once_package_no_longer_queued():
    govw = _fresh()
    gov, pkg = _state_with_env_package(govw)
    _arm_trigger(govw)
    govw._maybe_policy_change()
    assert gov.policies["env_standard"] == 0.10
    # Package leaves the queue (enacted elsewhere / cleared in
    # this fixture); the trigger may now fire for the policy.
    gov.queue = []
    govw._maybe_policy_change()
    assert gov.policies["env_standard"] == 0.25
    assert [c for c in govw.policy_changes
            if c["policy"].endswith("env_standard")
            and c["new"] == 0.25]


def test_trigger_not_blocked_by_package_for_other_policy():
    # The guard is per-policy: a queued building_code package must
    # not stop the env trigger.
    govw = _fresh()
    govw.day = 1
    gov = govw.governments[STATE_ID]
    entry = {"kind": "policy", "policy": "building_code", "old": 0.10,
             "new": 0.20, "stances": {}, "signal": 0.0}
    govw._enqueue_package(gov, [entry], unilateral=False)
    _arm_trigger(govw)
    govw._maybe_policy_change()
    assert gov.policies["env_standard"] == 0.25
    assert govw.trigger_skips == []
