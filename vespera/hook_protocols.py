"""Docs-only hook shapes (QB10, coupling think tank E6).

This module documents the shapes of four cross-module hooks. It is
documentation, not wiring: nothing in the simulation imports this
module, no live code is changed by it, and no behaviour depends on
it. If a hook's shape changes in live code, this file must be
updated to match — but nothing enforces that, which is exactly why
it is docs-only and must never be cited as a guarantee.

Shapes verified against code at 0f5c97d (file:line cites in each
Protocol's docstring). A Protocol here describes what the *provider*
object exposes, not a function to call directly, except for the
broker callback, which is itself callable.
"""

from __future__ import annotations

from typing import Any, Mapping, Protocol


class FamilyAccountsProvider(Protocol):
    """An object exposing the family-accounts hook.

    Shape: ``family_accounts`` is a mapping from family id to that
    family's account record. FamiliesWorld sets it on the shared base
    (``families.py:270``: ``self.base.family_accounts = {}``; filled
    at ``families.py:428``), and the exchange layer reads it via
    ``getattr(self, "family_accounts", {}).get(key)``
    (``exchange.py:661, 721, 758, 907, 1071``). Readers tolerate a
    missing attribute by falling back to an empty mapping.
    """

    family_accounts: Mapping[str, Any]


class IncomeFactorsProvider(Protocol):
    """An object exposing the income-factor-by-town hook.

    Shape: ``income_factor_by_town`` maps town name to a float factor.
    The budgets layer owns it (``budgets.py:174``:
    ``Dict[str, float]``; updated at ``budgets.py:270-287``) and
    publishes it onto the services layer (``budgets.py:286``).
    Readers take ``.get(town, 1.0)`` (``housing.py:698``,
    ``services.py:455``), so a missing town means factor 1.0.
    """

    income_factor_by_town: Mapping[str, float]


class HousingFactorsProvider(Protocol):
    """An object exposing the housing-factor-by-town hook.

    Shape: ``housing_factor_by_town`` maps town name to a float factor.
    The housing layer owns it (``housing.py:480``:
    ``Dict[str, float]`` over towns; updated at ``housing.py:727``
    and published at ``housing.py:731``). The budgets layer reads it
    via ``getattr(self.base, "housing_factor_by_town", {})``
    (``budgets.py:279``), so a missing attribute means an empty
    mapping, not an error.
    """

    housing_factor_by_town: Mapping[str, float]


class BrokerCallback(Protocol):
    """A home-sale broker callback: ``(town, price, buyer_name)``.

    Shape verified at ``housing.py:463`` (comment:
    ``broker_callback(town, price, buyer_name) -> commission``) and
    ``housing.py:871-873`` (call site). The property layer assigns
    it (``property.py:336``: ``self.housing.broker_callback``). The
    call site coerces the result with ``float(... or 0.0)`` inside a
    ``try/except`` that also yields 0.0, so a callback may return a
    falsy value and the sale still proceeds unbrokered in effect.
    """

    def __call__(self, town: str, price: float, buyer_name: str) -> float: ...
