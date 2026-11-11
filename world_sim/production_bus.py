"""Production reader bus (F4, roadmap Step 0).

One pure function, ``read_production``. No class, no state, no step,
no record. The bus is a reader, not a stock.

It reads production actuals only, counted once at the farm and
processor edge: the per-town cumulative grain and food production
published by FoodChainWorld (``grain_produced_cum`` written at the
farm harvest, ``food_produced_cum`` written at the processor).
The bus returns the per-day delta per town per good, plus value at
the live clearing price when one exists. It also reads the
movement totals alongside (TransportLegWorld, BorderCoreWorld,
MarketWorld, and IntegrationWorld when present) and refuses to
read when any required movement key is absent: a disabled layer
publishes base-only totals, and the bus must not pass on them.

Value uses the live clearing price computed at market.py:1012-1020
and stored per market day record at market.py:1486, never the fixed
REF_PRICE table at market.py:195. Grain is a raw input, not a
marketed good (market GOODS are the TRANSFORMS keys at
market.py:194; grain is not one), so no market day record and no
clearing price exists for grain: its price and value are None,
never invented.

The bus never reads market filled, never reads any ``shared_*``
key as stock, writes no production, writes no stock, decrements
nothing, and steps nothing. A missing town, a missing cumulative
key, or a missing movement key raises KeyError: the bus returns
no default on nonempty stepped production.

Non-certification: passing on grain plus food does NOT certify
the other 8 TRANSFORMS goods or settlement production.
"""

from __future__ import annotations

from typing import Dict, List, Mapping, Optional, Sequence, Tuple

GOODS: Tuple[str, str] = ("grain", "food")

_CUM_KEY = {
    "grain": "grain_produced_cum",
    "food": "food_produced_cum",
}

# Movement keys the bus requires when a totals context is supplied.
# A disabled layer returns base-only totals, which lack these keys.
_REQUIRED_CONTEXT_KEYS = {
    "leg": ("shipped_qty",),
    "border": ("cb_tariff_moves",),
    "market": ("market_market_days",),
    "integration": ("labour_supply_total",),
}


def _require_context(context: Mapping[str, Mapping[str, float]]) -> None:
    for layer in ("leg", "border", "market"):
        if layer not in context:
            raise KeyError(f"production context missing {layer!r} totals")
        for key in _REQUIRED_CONTEXT_KEYS[layer]:
            if key not in context[layer]:
                raise KeyError(
                    f"production context missing {key!r} in {layer!r} totals"
                )
    integration = context.get("integration")
    if integration is not None:
        for key in _REQUIRED_CONTEXT_KEYS["integration"]:
            if key not in integration:
                raise KeyError(
                    f"production context missing {key!r} in integration totals"
                )


def read_production(
    day: int,
    towns: Sequence[str],
    current_cum: Mapping[str, Mapping[str, float]],
    previous_cum: Mapping[str, Mapping[str, float]],
    clearing_prices: Mapping[Tuple[str, str], Optional[float]],
    context: Optional[Mapping[str, Mapping[str, float]]] = None,
) -> List[Dict[str, object]]:
    """Read one stepped day of production, per town per good.

    ``current_cum`` and ``previous_cum`` map each backbone town to
    its live cumulative production (``grain_produced_cum``,
    ``food_produced_cum``), as published by FoodChainWorld town
    state. ``clearing_prices`` maps ``(town, good)`` to the live
    clearing price for that day, or None when no market day record
    exists. ``context``, when supplied, maps layer names to that
    layer totals and is checked for the required movement keys.

    Missing towns, missing cumulative keys, missing movement keys,
    or a falling cumulative raise; no default is ever returned.

    Returns one row per town per good: day, town, good, quantity
    (the day delta), clearing_price, value (quantity times the
    live clearing price, or None when no clearing price exists).
    """
    if day < 1:
        raise ValueError(f"read_production day must be >= 1, got {day}")
    towns = list(towns)
    if not towns:
        raise ValueError("read_production needs at least one town")
    if context is not None:
        _require_context(context)
    rows: List[Dict[str, object]] = []
    for town in towns:
        if town not in current_cum:
            raise KeyError(f"production snapshot missing town {town!r}")
        if town not in previous_cum:
            raise KeyError(f"previous production snapshot missing town {town!r}")
        cur = current_cum[town]
        prev = previous_cum[town]
        for good in GOODS:
            key = _CUM_KEY[good]
            if key not in cur:
                raise KeyError(f"production snapshot missing {key!r} for {town!r}")
            if key not in prev:
                raise KeyError(
                    f"previous production snapshot missing {key!r} for {town!r}"
                )
            quantity = float(cur[key]) - float(prev[key])
            if quantity < 0.0:
                raise ValueError(
                    f"cumulative production fell for {town!r} {good!r}: "
                    f"{prev[key]} -> {cur[key]}"
                )
            price = clearing_prices.get((town, good))
            if price is not None:
                price = float(price)
                if price < 0.0:
                    raise ValueError(
                        f"negative clearing price for {town!r} {good!r}: {price}"
                    )
            value = quantity * price if price is not None else None
            rows.append(
                {
                    "day": int(day),
                    "town": town,
                    "good": good,
                    "quantity": quantity,
                    "clearing_price": price,
                    "value": value,
                }
            )
    return rows
