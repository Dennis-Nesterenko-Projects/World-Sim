"""LEGACY SHIM — wage clearing has moved into the backbone (D8 step 2).

The wrapper-era module (``WageClearingWorld`` over ``BailPrisonWorld``)
is RETIRED, not kept as a second authority.  The clearing rule now
lives in ``world_sim/wage_service.py`` (pure functions, verbatim port
of this module's rule) and is owned by ``EconomyWorld``: it computes
the wage at the end of each day from the construction ledgers and
publishes it on the shared construction world for every layer to
read at the operative blended wage, with a uniform one-day lag.

This file is kept, not deleted silently, so old imports fail LOUDLY
instead of silently resolving to a second wage authority:

* ``WageClearingWorld(...)`` raises ``RuntimeError`` directing the
  caller to the backbone chain (any ``BailPrisonWorld``-based world
  now carries clearing wages in its economy layer).
* The pure rule functions and constants are re-exported from
  ``wage_service`` unchanged, so pure-function tests and callers
  that never instantiated the wrapper keep passing.
* ``run_wage_clearing.py`` is likewise a retirement notice pointing
  at ``run_wage_backbone.py``.
"""

from __future__ import annotations

from world_sim.wage_service import (
    BASE_BAND_WAGE,
    BASE_FLAT_WAGE,
    BAND_MULTIPLIERS,
    MAX_DAILY_MOVE,
    NEUTRAL_FREE_SHARE,
    SENSITIVITY,
    SKILLED_SHARE,
    WAGE_CAP_FACTOR,
    WAGE_FLOOR_FACTOR,
    adjust_wage,
    clamp,
    free_shares_from_ledgers,
    target_wage,
)

__all__ = [
    "BASE_BAND_WAGE",
    "BASE_FLAT_WAGE",
    "BAND_MULTIPLIERS",
    "MAX_DAILY_MOVE",
    "NEUTRAL_FREE_SHARE",
    "SENSITIVITY",
    "SKILLED_SHARE",
    "WAGE_CAP_FACTOR",
    "WAGE_FLOOR_FACTOR",
    "WageClearingWorld",
    "adjust_wage",
    "clamp",
    "free_shares_from_ledgers",
    "target_wage",
]


class WageClearingWorld:
    """Retired wrapper.  Instantiation is an error, by design.

    The wage authority is now ``EconomyWorld`` in the backbone
    chain: build a ``BailPrisonWorld`` (or any world wrapping it)
    and read ``economy.band_wage`` / ``cw.wage_blended_by_town``.
    Keeping a working wrapper alongside the backbone would mean
    two wage authorities in one run, which is exactly the gap
    the backbone build closes.
    """

    def __init__(self, *args, **kwargs):  # noqa: ARG002
        raise RuntimeError(
            "WageClearingWorld is retired (wage-backbone completion, "
            "D8 step 2): wage clearing now lives in EconomyWorld "
            "(world_sim/wage_service.py).  Build a BailPrisonWorld-"
            "based world instead and read its economy wage; see "
            "run_wage_backbone.py."
        )
