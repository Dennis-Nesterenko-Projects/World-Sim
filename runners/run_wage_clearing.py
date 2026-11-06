"""RETIRED — wage clearing now lives in the backbone (D8 step 2).

``WageClearingWorld`` no longer exists as a working wrapper: wage
clearing is owned by ``EconomyWorld`` in every ``BailPrisonWorld``-
based chain, published on the shared construction world for every
layer to read.  Running this script raises, by design, instead of
silently producing a second wage authority.

Use ``run_wage_backbone.py`` for the backbone wage run
(``evidence/vaults/WageBackbone_Vault/``).
"""

from __future__ import annotations


def run() -> None:
    raise RuntimeError(
        "run_wage_clearing.py is retired (wage-backbone completion, "
        "D8 step 2).  Use run_wage_backbone.py instead.")


if __name__ == "__main__":
    run()
