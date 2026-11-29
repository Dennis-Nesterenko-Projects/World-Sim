"""The stock exchange for World-Sim (on top of world_sim/companies.py).

EMERGENCE (not day 0)
---------------------
* Proto-trading: share transfers between companies/banks are
  recorded once at least 5 companies are listed-eligible and at
  least 1 corporation exists (see eligible()).  Proto trades are
  real cash transfers at a formula price, logged, before any
  formal exchange exists.
* Formalisation thresholds: proto trading days >= 5, eligible
  companies >= 5, operating enterprises >= 20, town trust in the
  exchange town >= 0.50.  Then a charter is requested via the
  governments routed-permit machinery (like banks and courts),
  then premises (3 days, lumber 6 / metal 3 / housing 6, $300
  from the exchange town government -- a public institution
  build, like a court) and staff (5, from the skilled pool).
* Funding: listing fees ($100 per listing) and trading fees
  (1% of trade value, split: half to the exchange's own cash,
  half to the exchange town government as revenue).  All fees
  are reconciled to the exchange / government accounts.

LISTING (US-law distinction)
----------------------------
Corporations are the normal listing entities: a corporation
lists as a whole when it meets cash >= $1,000, cumulative member
profit >= $500, member workforce >= 10, and at least one member
operating.  A standalone company must INCORPORATE before it can
list (see CompaniesWorld._incorporate_company): it is not
listed directly, and no exception is used in this build.  A
corporation's member companies do not list separately while in
the corporation.  (The low-level _list() helper still lists a
company when called directly in tests; the policy that only
corporations list is enforced in _step_exchange, which is the
only path that lists in a run.)
Listing issues 1,000 shares.  Initial price = clamp(
(cash + cumulative profit) / 1,000, $1, $100) -- from earnings
and cash, not a fixed price.  The issuer initially holds all
1,000 shares as treasury shares; shares move to buyers on trades.
Ticker = first 3 letters of the company name (letters only,
upper-cased) + "-" + first 3 letters of the town, plus a
numeric suffix if that ticker is already taken.  No preset list.

SHARE REGISTER (always reconciles)
----------------------------------
shares issued = shares held by all holders + treasury shares,
for every listing, every day.  Market cap = price x shares
outstanding, where outstanding = issued - treasury.

TRADING AND PRICE DISCOVERY
---------------------------
Traders in THIS build are cash-holding entities plus pop
investor wealth pools: other companies/corporations, banks,
governments (where documented: the exchange town government may
buy, as a public investor, up to $500 per listing), and pop
wealth pools (PopWealthPool: one aggregate pool per town per
class tier, with its own reconciled cash account, labelled as
an aggregate proxy in every report -- NOT individual household
accounts, which come in the next milestone with household
budgets and families).  Pops do NOT buy shares individually in
this build; they invest only through their town/tier aggregate
pool, and pop holdings are reported separately from company and
bank holdings.
Each day, for each listing, up to 2 trades are attempted:
a buyer is chosen deterministically (by day and listing, from
eligible traders with cash), a seller is a current holder other
than the buyer, and the trade size is min(10% of the seller's
holding, 50 shares).  Price moves by a documented formula
(ECONOMIC INTEGRITY, ranks 6-8: the old +5% per buy trade was
a pure upward drift, since every trade here is a buy, and
drove regularly traded listings to the $200 clamp):
    new_price = clamp(old_price
        x (1 + 0.02 x earnings_signal + event_shock)
        + 0.10 x (fundamental - old_price), $0.50, $200)
where fundamental = clamp((entity cash + last-30-days profit)
    / 1000, $0.50, $200), earnings_signal =
clamp(profit_day / 1000, -1, 1) for the listed company that day,
and event_shock = -0.10 if the company paid a court fine that
day, 0 otherwise.  No fixed price, no scripted price path: the
path comes from fundamentals, earnings, and events.

DIVIDENDS AND FAILURE
---------------------
A listed company with cash above $1,000 and positive profit
over the last 30 days (ECONOMIC INTEGRITY: not cumulative-ever
profit) pays a dividend once per week (deterministic cadence):
5% of (cash - $1,000), distributed pro-rata to holders
(excluding treasury shares), as real cash transfers, reconciled.
Dividends and trading gains are taxed at the holder's existing
rate (corporate flat 21%, pop-pool personal tier rate, family
10%, government exempt), withheld from the holder's receipt and
routed to governments; trading gains use average-cost basis
per (ticker, holder), with current price as the fallback basis
when no basis was recorded.  Family direct trades (families
layer) are not taxed in this package: they bypass _trade, so
their gains have no cost-basis record here -- stated, not hidden.
A company whose cash goes negative after wages/taxes/fines and
which cannot raise a loan or issue shares enters distress in
the companies layer, then closes (bankruptcy) after a 10-day
grace period (DISTRESS_GRACE_DAYS); the exchange delists it the day it closes,
shareholders lose the remaining share value (logged, with the
last price and the shares held), and the listing is removed.
Distress/bankruptcy is proved in tests, and in the run if it
occurs organically (never scripted for a specific company).

No real LLM call, no voting, no families, no god-mode, no
rollback, no second country, no hardcoded names or tickers.
"""

from __future__ import annotations
from world_sim.neutral_gen import (
    PRIMARY_COUNTRY_ID,
)

import hashlib
import random
from dataclasses import dataclass, field
from typing import Dict, List, Optional

from world_sim.companies import (CompaniesWorld, Company,
                               CORPORATE_TAX_RATE,
                               personal_daily_tax_per_worker,
                               PERSONAL_INCOME_BY_TIER)


@dataclass
class Listing:
    entity_id: str
    company_id: str  # company id, or corporation id if is_corporation
    corporation_id: str = ""
    ticker: str = ""
    town: str = ""
    shares_issued: int = 1000
    price: float = 10.0
    price_history: List[float] = field(default_factory=list)
    listed_day: int = 0
    status: str = "listed"  # listed | delisted
    dividends_total: float = 0.0
    trades_total: int = 0
    last_price: float = 0.0
    is_corporation: bool = False
    # ECONOMIC INTEGRITY: tax actually withheld on this listing.
    dividends_tax_total: float = 0.0
    gain_tax_total: float = 0.0


@dataclass
class Trade:
    day: int
    ticker: str
    buyer: str
    seller: str
    shares: int
    price: float
    value: float
    fee: float
    # ECONOMIC INTEGRITY: capital-gain tax withheld from the
    # seller on this trade (0 for exempt / no-gain trades).
    # Families layer records share_sales NET of this tax, so
    # the family book (cash received) reconciles.
    gain_tax: float = 0.0


@dataclass
class Exchange:
    entity_id: str
    name: str
    town: str
    status: str = "building"  # building | operating | closed
    charter_day: Optional[int] = None
    formed_day: Optional[int] = None
    staff: float = 0.0
    cash: float = 0.0
    fees_total: float = 0.0


@dataclass
class PopWealthPool:
    """A pop investor wealth pool: an AGGREGATE proxy, NOT
    individual household accounts.

    Because pops have wealth they can spend, they should be able
    to invest -- but household budgets do not exist yet (next
    milestone, with families/dynasties), so there are no
    individual household savings accounts to draw from.  Each
    pool is therefore one town's wealth aggregate for one class
    tier, with its own reconciled cash account, clearly labelled
    as an aggregate proxy in every report.  Seeding: $2 per capita
    in the town, split by the fallback tier mix (70% low / 29%
    medium / 0.9% high / 0.1% elite, matching the courts-run
    class shape), as a proxy for pre-existing household savings
    that sits outside the tracked cash system before this layer
    (the same justification as service revenue, which is also
    paid by customers whose income is outside the tracked cash
    system until household budgets exist).  After seeding, every
    movement is a real cash transfer: pool cash falls on buys
    (plus fee), rises on sells and dividends, and never goes
    negative (trades check cash first).  Individual household /
    family investing comes in the next milestone with budgets
    and families; this pool must not be presented as that.
    """
    town: str
    tier: str
    cash: float = 0.0
    cash_start: float = 0.0
    seeded_day: int = 0


class ExchangeWorld:
    """CompaniesWorld plus an emergent stock exchange."""

    def __init__(self, seed: int = 20261024, countries=None):
        self.seed = seed
        self.day = 0
        self.comp = CompaniesWorld(seed=seed, countries=countries)
        self.rng = random.Random(seed + 31)
        # Passthroughs.
        self.base = self.comp.base
        self.cw = self.comp.cw
        self.svc = self.comp.svc
        self.gov = self.comp.gov
        self.inst = self.comp.inst
        self.trades = self.comp.trades
        self.registry = self.comp.registry
        # Exchange state.
        self.exchange: Optional[Exchange] = None
        # REGISTRY (phase 2): one exchange per country. The
        # legacy self.exchange / charter_pending /
        # charter_app_id / premises_days_remaining attrs mirror
        # the first entry entry so old readers and tests keep
        # working; first-entry-only worlds have exactly one entry.
        self.exchanges_by_country: Dict[str, Optional[Exchange]] = {}
        self.charter_pending_by_country: Dict[str, bool] = {}
        self.charter_app_by_country: Dict[str, Optional[str]] = {}
        self.premises_by_exchange: Dict[str, int] = {}
        self.proto_trading_days = 0
        self.listings: List[Listing] = []
        self.holdings: Dict[str, Dict[str, int]] = {}  # ticker -> holder -> shares
        self.trades_list: List[Trade] = []
        # Per-ticker holdings version, bumped ONLY when a trade
        # or listing changes that ticker's holdings (see _trade,
        # _list_entity, families _family_trade).  Families'
        # control check caches top-two holders per ticker at a
        # version and recomputes only when that ticker changed.
        self._holdings_version: Dict[str, int] = {}
        self.events: List[str] = []
        self.charter_pending = False
        self.charter_app_id: Optional[str] = None
        self.premises_days_remaining = 3
        self.delisted: List[str] = []
        self.shareholder_losses: List[str] = []
        self._listing_counter = 0
        self._prev_profit: Dict[str, float] = {}
        self._prev_fines: Dict[str, float] = {}
        self._profit_day: Dict[str, float] = {}
        self._fines_day: Dict[str, bool] = {}
        # ECONOMIC INTEGRITY: last-30-day profit history per
        # listing entity (for dividend eligibility + fundamental
        # price), average-cost basis per (ticker, holder), and
        # tax totals.  getattr guards are used at read sites so
        # a world unpickled from a pre-package checkpoint (which
        # lacks these fields) does not crash; its history simply
        # starts empty and its basis falls back to current price.
        self._profit_history: Dict[str, List[float]] = {}
        self._cost_basis: Dict[tuple, List[float]] = {}  # (ticker, holder) -> [shares, total_cost]
        self.dividend_tax_total: float = 0.0
        self.gain_tax_total: float = 0.0
        # Pop investor wealth pools (aggregate proxy, see
        # PopWealthPool): one per town per class tier.
        self.pop_pools: List[PopWealthPool] = self._seed_pop_pools()
        self._pop_pool_by_key: Dict[str, PopWealthPool] = {
            f"POP:{pool.town}:{pool.tier}": pool for pool in self.pop_pools}

    def _country_registry(self):
        from world_sim.country_registry import get_registry
        return get_registry(self.cw)

    def _town_country(self, town) -> Optional[str]:
        # Town -> country: registry backbone towns first, then
        # the settlement map published by ExpansionWorld on
        # cw, then the legacy fallback for town-less region
        # companies (the region *), which predate the registry
        # and traded as the first entry-economy entities. Anything
        # else stays unattributed (excluded, never guessed).
        reg = self._country_registry()
        c = reg.country_of_town(town) if town else None
        if c is not None:
            return c
        try:
            c = (getattr(self.cw, "settlement_country", {}) or {}).get(town)
        except Exception:
            c = None
        if c is not None:
            return c
        if town == "":
            return PRIMARY_COUNTRY_ID
        return None

    def _listing_country(self, listing) -> str:
        return self._town_country(listing.town) or PRIMARY_COUNTRY_ID

    def _exchange_for_country(self, country_id: str):
        by = getattr(self, "exchanges_by_country", None)
        if by is not None and country_id in by:
            return by[country_id]
        return self.exchange if country_id == PRIMARY_COUNTRY_ID else None

    def _buyer_country(self, buyer_id: str, obj) -> Optional[str]:
        """A buyer's country, or None if it cannot be attributed
        (unattributed buyers are EXCLUDED from a listing's
        eligible set — refusing beats guessing a country)."""
        reg = self._country_registry()
        if buyer_id.startswith("POP:"):
            parts = buyer_id.split(":")
            return reg.country_of_town(parts[1]) if len(parts) > 1 else None
        if buyer_id.startswith("GOV:"):
            return reg.government_country(buyer_id[4:])
        town = getattr(obj, "town", None)
        if town is not None:
            return self._town_country(town)
        return None

    def _seed_pop_pools(self) -> List[PopWealthPool]:
        # P2': the $2/capita seed is DELETED (seeded from
        # already-seeded pop pools: invented wealth, no payer).
        # Pop pools start empty; wealth arrives only through
        # traced flows (trades, dividends, family purchases).
        return []

    def _pop_pool(self, key: str) -> Optional[PopWealthPool]:
        # key format: "POP:<town>:<tier>"; pools are seeded once
        # and never replaced, so the dict is exact (scan fallback
        # only for a caller that appended a pool directly).
        pool = getattr(self, "_pop_pool_by_key", {}).get(key)
        if pool is not None:
            return pool
        parts = key.split(":")
        if len(parts) != 3:
            return None
        for pool in self.pop_pools:
            if pool.town == parts[1] and pool.tier == parts[2]:
                return pool
        return None

    def migrate_pop_holding_to_family(self, ticker: str, pop_key: str, family_id: str):
        """P2': move one POP: holding to a named family by purchase
        at the live listing price (real transfer, no allocation):
        the family pays the pool, shares re-key POP: -> FAM:.
        Returns the migration row, or None when the family cannot
        pay, the pool/holding/listing is missing, or shares are 0."""
        held = self.holdings.get(ticker, {})
        shares = int(held.get(pop_key, 0))
        if shares <= 0:
            return None
        fam = getattr(self, "family_accounts", {}).get(family_id)
        if fam is None:
            return None
        listing = next((l for l in self.listings if l.ticker == ticker), None)
        if listing is None:
            return None
        value = float(shares) * float(listing.price)
        if float(getattr(fam, "cash", 0.0)) < value:
            return None
        pool = self._pop_pool(pop_key)
        if pool is None:
            return None
        fam.cash -= value
        pool.cash += value
        held.pop(pop_key, None)
        fam_key = f"FAM:{family_id}"
        held[fam_key] = held.get(fam_key, 0) + shares
        basis = getattr(self, "_cost_basis", None)
        if isinstance(basis, dict):
            basis[(ticker, fam_key)] = [shares, value]
        versions = getattr(self, "_holdings_version", None)
        if isinstance(versions, dict):
            versions[ticker] = versions.get(ticker, 0) + 1
        row = {"ticker": ticker, "pop_key": pop_key, "family_id": family_id,
               "shares": shares, "price": float(listing.price), "value": value}
        rows = getattr(self, "pop_migration_rows", None)
        if rows is None:
            rows = self.pop_migration_rows = []
        rows.append(row)
        return row

    def migrate_all_pop_holdings(self) -> dict:
        """P2' driver: offer every POP: holding to a named family in
        the pool's town (first family by entity_id with enough cash).
        Holdings no family can pay stay POP: and are listed under
        "skipped": POP: holdings == 0 after P2' is then a build
        outcome, not a form guarantee."""
        moved = []
        skipped = []
        for ticker, held in list(self.holdings.items()):
            for pop_key in [k for k in list(held) if k.startswith("POP:")]:
                shares = int(held.get(pop_key, 0))
                if shares <= 0:
                    continue
                town = pop_key.split(":")[1] if len(pop_key.split(":")) > 1 else ""
                fams = [f for f in getattr(self, "family_accounts", {}).values()
                        if str(getattr(f, "town", "")) == town]
                fams.sort(key=lambda f: str(getattr(f, "entity_id", "")))
                row = None
                for fam in fams:
                    row = self.migrate_pop_holding_to_family(
                        ticker, pop_key, str(getattr(fam, "entity_id", "")))
                    if row is not None:
                        break
                if row is not None:
                    moved.append(row)
                else:
                    skipped.append({"ticker": ticker, "pop_key": pop_key,
                                    "shares": shares})
        return {"moved": moved, "skipped": skipped}

    def pop_holdings(self) -> Dict[str, Dict[str, int]]:
        """Pop investor holdings, separately from company/bank
        holdings: ticker -> pop pool key -> shares."""
        out: Dict[str, Dict[str, int]] = {}
        for ticker, held in self.holdings.items():
            pop = {k: v for k, v in held.items() if k.startswith("POP:")}
            if pop:
                out[ticker] = pop
        return out

    # -- passthroughs -------------------------------------------------
    @property
    def companies(self):
        return self.comp

    @property
    def utilities(self):
        return self.comp.utilities

    @property
    def waste_haulers(self):
        return self.comp.waste_haulers

    @property
    def town_industrial_waste(self):
        return self.comp.town_industrial_waste

    @property
    def town_household_overflow(self):
        return self.comp.town_household_overflow

    @property
    def waste_generated_by_stream(self):
        return self.comp.waste_generated_by_stream

    @property
    def waste_hauled_by_stream(self):
        return self.comp.waste_hauled_by_stream

    @property
    def site_refuse(self):
        return self.comp.site_refuse

    @property
    def town_demolition_refuse(self):
        return self.comp.town_demolition_refuse

    @property
    def town_disposal(self):
        return self.comp.town_disposal

    @property
    def refuse_generated_total(self):
        return self.comp.refuse_generated_total

    @property
    def refuse_hauled_total(self):
        return self.comp.refuse_hauled_total

    @property
    def refuse_stalled_sites(self):
        return self.comp.refuse_stalled_sites

    @property
    def tax_by_bracket(self):
        return self.comp.tax_by_bracket

    @property
    def tax_by_level(self):
        return self.comp.tax_by_level

    def operating_listings(self) -> List[Listing]:
        return [l for l in self.listings if l.status == "listed"]

    def eligible(self, comp: Company) -> bool:
        """Incorporation eligibility for a standalone company:
        size, profitability, workforce, and not in a corporation.
        Meeting this means the company can incorporate (and the
        resulting corporation can then list); it does NOT mean
        the standalone company itself lists -- see the listing
        policy in _step_exchange.  A corporation's members do
        not list separately; the corporation itself lists via
        eligible_corporation()."""
        return (comp.status == "operating" and comp.cash >= 1000.0
                and comp.profit_total >= 500.0 and comp.workforce >= 10
                and comp.corporation_id == "")

    def _corp_profit(self, corp) -> float:
        return sum(self.registry.companies[m].profit_total
                   for m in corp.member_ids
                   if m in self.registry.companies)

    def _corp_workforce(self, corp) -> float:
        return sum(self.registry.companies[m].workforce
                   for m in corp.member_ids
                   if m in self.registry.companies)

    def _corp_consolidated_cash(self, corp) -> float:
        """Consolidated corporation cash: the corporation's own
        cash plus its members' cash.  A corporation is a
        consolidated entity, so listing eligibility and initial
        price use the consolidated figure, not the corporation's
        own cash alone (which is only the 10%-of-excess member
        transfer at formation, typically a few hundred dollars,
        and would make almost no corporation listable)."""
        return corp.cash + sum(
            self.registry.companies[m].cash
            for m in corp.member_ids if m in self.registry.companies)

    def eligible_corporation(self, corp) -> bool:
        """Listing eligibility for a corporation as a whole,
        on consolidated cash / profit / workforce."""
        members_operating = any(
            self.registry.companies[m].status == "operating"
            for m in corp.member_ids if m in self.registry.companies)
        return (members_operating
                and self._corp_consolidated_cash(corp) >= 1000.0
                and self._corp_profit(corp) >= 500.0
                and self._corp_workforce(corp) >= 10)

    # -- listing-entity helpers (company or corporation) ------------
    def _entity_cash(self, listing: Listing) -> float:
        if listing.is_corporation:
            corp = self.registry.corporations.get(listing.company_id)
            return (self._corp_consolidated_cash(corp)
                    if corp is not None else 0.0)
        comp = self.registry.companies.get(listing.company_id)
        return comp.cash if comp is not None else 0.0

    def _entity_add_cash(self, listing: Listing, amount: float) -> None:
        if listing.is_corporation:
            corp = self.registry.corporations.get(listing.company_id)
            if corp is None:
                return
            if amount >= 0:
                corp.cash += amount
            else:
                # Dividend payment: from corporation cash first,
                # then member cash, so no single account goes
                # negative on its own.
                remaining = -amount
                take = min(remaining, max(0.0, corp.cash))
                corp.cash -= take
                remaining -= take
                for mid in corp.member_ids:
                    if remaining <= 0:
                        break
                    m = self.registry.companies.get(mid)
                    if m is not None and m.cash > 0:
                        t = min(remaining, m.cash)
                        m.cash -= t
                        remaining -= t
        else:
            comp = self.registry.companies.get(listing.company_id)
            if comp is not None:
                comp.cash += amount

    def _entity_status(self, listing: Listing) -> str:
        if listing.is_corporation:
            corp = self.registry.corporations.get(listing.company_id)
            if corp is None:
                return "closed"
            operating = any(
                self.registry.companies[m].status == "operating"
                for m in corp.member_ids if m in self.registry.companies)
            return "operating" if operating else "closed"
        comp = self.registry.companies.get(listing.company_id)
        return comp.status if comp is not None else "closed"

    def _entity_name(self, listing: Listing) -> str:
        if listing.is_corporation:
            corp = self.registry.corporations.get(listing.company_id)
            return corp.name if corp is not None else listing.company_id
        comp = self.registry.companies.get(listing.company_id)
        return comp.name if comp is not None else listing.company_id

    def _ticker_for(self, comp) -> str:
        letters = "".join(ch for ch in comp.name if ch.isalpha()).upper()
        town_letters = "".join(ch for ch in comp.town if ch.isalpha()).upper()
        base = f"{letters[:3]}-{town_letters[:3]}"
        existing = {l.ticker for l in self.listings}
        if base not in existing:
            return base
        n = 2
        while f"{base}{n}" in existing:
            n += 1
        return f"{base}{n}"

    def _register_reconciles(self, listing: Listing) -> bool:
        held = sum(self.holdings.get(listing.ticker, {}).values())
        return held == listing.shares_issued


    def _list_corp(self, corp, listed_ids=None) -> Optional[Listing]:
        return self._list_entity(corp, is_corp=True, listed_ids=listed_ids)

    def _list_entity(self, entity, is_corp: bool,
                     listed_ids=None) -> Optional[Listing]:
        # Phase reuse (Tier A item 9): when _step_exchange passes
        # the step-local listed-company set, membership replaces
        # the O(listings) scan; the set is updated on append
        # below, so the check stays exact. Direct callers (no
        # set) keep the original scan.
        if listed_ids is not None:
            if entity.entity_id in listed_ids:
                return None
        elif any(l.company_id == entity.entity_id and l.status == "listed"
                 for l in self.listings):
            return None
        profit = self._corp_profit(entity) if is_corp else entity.profit_total
        workforce = self._corp_workforce(entity) if is_corp else entity.workforce
        cash_for_price = (self._corp_consolidated_cash(entity)
                          if is_corp else entity.cash)
        self._listing_counter += 1
        price = min(100.0, max(1.0, (cash_for_price + profit) / 1000.0))
        ticker = self._ticker_for(entity)
        listing = Listing(
            entity_id=f"listing_{self._listing_counter:04d}",
            company_id=entity.entity_id, ticker=ticker, town=entity.town,
            price=price, last_price=price, listed_day=self.day,
            is_corporation=is_corp)
        listing.price_history.append(price)
        self.listings.append(listing)
        if listed_ids is not None:
            listed_ids.add(entity.entity_id)
        # Issuer holds all shares as treasury at listing.
        self.holdings[ticker] = {f"TREASURY:{entity.entity_id}": 1000}
        self._holdings_version[ticker] = 0
        # Listing fee: $100 to the exchange (or to the town gov
        # before the exchange operates).  For a corporation, the
        # fee is paid from corporation cash first, then from
        # member cash if corporation cash is short, so the fee
        # never drives corporation cash negative on its own.
        fee = 100.0
        if is_corp:
            from_corp = min(fee, max(0.0, entity.cash))
            entity.cash -= from_corp
            remaining = fee - from_corp
            for mid in entity.member_ids:
                if remaining <= 0:
                    break
                m = self.registry.companies.get(mid)
                if m is not None and m.cash > 0:
                    take = min(remaining, m.cash)
                    m.cash -= take
                    remaining -= take
        else:
            entity.cash -= fee
        # REGISTRY (phase 2): the listing fee goes to the
        # listing town's own country's operating exchange, or
        # to its town government before that exchange operates.
        _ex = self._exchange_for_country(
            self._country_registry().country_of_town(entity.town)
            or PRIMARY_COUNTRY_ID)
        if _ex is not None and _ex.status == "operating":
            _ex.cash += fee
            _ex.fees_total += fee
        else:
            gov = self.gov.governments.get(f"town_{entity.town.lower()}")
            if gov is not None:
                gov.add_revenue(fee)
        self.events.append(
            f"day {self.day}: LISTED {entity.name} as {ticker} at "
            f"${price:.2f} (cash ${entity.cash:,.2f}, profit "
            f"${profit:,.2f}, workforce {workforce:.0f}, "
            f"{'corporation' if is_corp else 'company'})")
        return listing

    def _inst_by_id(self) -> Dict[str, object]:
        """Institutions by entity_id, rebuilt when the list changes
        (formation appends) or the day changes; the list itself is
        tiny, so this is a lookup cache, not a totals change."""
        ids = tuple(i.entity_id for i in self.inst.institutions)
        cached = getattr(self, "_inst_by_id_cache", None)
        if cached is None or cached[0] != ids:
            cached = (ids, {i.entity_id: i for i in self.inst.institutions})
            self._inst_by_id_cache = cached
        return cached[1]

    # -- ECONOMIC INTEGRITY: investment-income tax ------------------
    def _holder_tax_rate(self, holder_key: str) -> float:
        """Tax rate for investment income, from EXISTING rules only:
        companies / corporations / banks pay the corporate flat
        21%; pop pools pay their tier's personal effective rate
        (low 10%, medium ~10.6%, high ~13.2%, elite ~19.3% from the
        graduated personal brackets); families pay 10% (first
        bracket, family tier is not tracked in this layer);
        governments are exempt (government to government)."""
        if holder_key.startswith("GOV:") or holder_key.startswith("TREASURY:"):
            return 0.0
        if holder_key.startswith("POP:"):
            try:
                tier = holder_key.rsplit(":", 1)[1]
                inc = PERSONAL_INCOME_BY_TIER.get(tier, 2.0)
                return personal_daily_tax_per_worker(tier) / inc if inc else 0.10
            except Exception:
                return 0.10
        if holder_key.startswith("FAM:"):
            return 0.10
        return CORPORATE_TAX_RATE

    def _deduct_holder_tax(self, holder_key: str, tax: float, town: str) -> None:
        """Deduct tax from a holder's cash and route it to
        governments (5/3/2/1 split, existing machinery).  For a
        bank, equity falls by the tax as well, so its balance
        sheet stays reconciled."""
        if tax <= 0:
            return
        if holder_key.startswith("FAM:"):
            fam = getattr(self, "family_accounts", {}).get(holder_key[4:])
            if fam is not None:
                fam.cash -= tax
        elif holder_key.startswith("POP:"):
            pool = self._pop_pool(holder_key)
            if pool is not None:
                pool.cash -= tax
        elif holder_key.startswith("CORP:"):
            corp = self.registry.corporations.get(holder_key[5:])
            if corp is not None:
                corp.cash -= tax
        elif holder_key.startswith("BANK:"):
            inst = self._inst_by_id().get(holder_key[5:])
            if inst is not None:
                inst.cash -= tax
                inst.equity -= tax
        elif holder_key.startswith("GOV:"):
            return
        else:
            comp = self.registry.companies.get(holder_key)
            if comp is not None:
                comp.cash -= tax
        try:
            self.comp._pay_tax_to_governments(town, tax, bracket_key="investment_income_tax")
        except Exception:
            pass

    def _trade(self, listing: Listing, buyer_id: str, buyer_name: str,
               seller_key: str, seller_name: str, shares: int) -> Optional[Trade]:
        """Execute one trade at the formula price, with fees.

        Buyer payment is by account type, so a bank buyer's
        balance sheet stays reconciled: cash falls by value +
        fee, share assets rise by value, equity falls by the fee
        (a trading expense).  A bank seller converts share
        assets back to cash at the trade value.
        """
        if shares <= 0:
            return None
        held = self.holdings.get(listing.ticker, {})
        if held.get(seller_key, 0) < shares:
            return None
        value = shares * listing.price
        fee = 0.01 * value
        # ECONOMIC INTEGRITY: seller cost basis before the trade
        # (average cost, for capital-gain tax).  Missing basis
        # (holdings created before this package, or in a test
        # by direct dict edit) falls back to the current price,
        # i.e. zero gain -- never a fabricated gain.
        _basis = getattr(self, "_cost_basis", {})
        _seller_basis = _basis.get((listing.ticker, seller_key))
        _seller_shares_before = held.get(seller_key, 0)
        _seller_cost_before = float(_seller_basis[1]) if _seller_basis else 0.0
        # Buyer pays.
        # HOOK (families layer, world_sim/families.py): a family
        # holder "FAM:<family_id>" pays from that family's cash.
        # FamiliesWorld sets self.family_accounts = {family_id:
        # Family}; absent the hook (all earlier runs/tests) no
        # FAM holder exists, so behaviour is unchanged.
        if buyer_id.startswith("FAM:"):
            fam = getattr(self, "family_accounts", {}).get(buyer_id[4:])
            if fam is None or fam.cash < value + fee:
                return None
            fam.cash -= value + fee
        elif buyer_id.startswith("POP:"):
            pool = self._pop_pool(buyer_id)
            if pool is None or pool.cash < value + fee:
                return None
            pool.cash -= value + fee
        elif buyer_id.startswith("CORP:"):
            corp = self.registry.corporations.get(buyer_id[5:])
            if corp is None or corp.cash < value + fee:
                return None
            corp.cash -= value + fee
        elif buyer_id.startswith("BANK:"):
            inst = self._inst_by_id().get(buyer_id[5:])
            if inst is None or inst.cash < value + fee:
                return None
            inst.cash -= value + fee
            inst.share_assets += value
            inst.equity -= fee
        elif buyer_id.startswith("GOV:"):
            gov = self.gov.governments.get(buyer_id[4:])
            if gov is None or gov.treasury < value + fee:
                return None
            gov.add_spending(value + fee)
        else:
            buyer_comp = self.registry.companies.get(buyer_id)
            if buyer_comp is None or buyer_comp.cash < value + fee:
                return None
            buyer_comp.cash -= value + fee
        if seller_key.startswith("TREASURY:"):
            # Treasury proceeds go to the listed entity itself:
            # a company, or a corporation for a corp listing.
            self._entity_add_cash(listing, value)
        elif seller_key.startswith("FAM:"):
            # HOOK (families layer): a family seller receives cash.
            fam = getattr(self, "family_accounts", {}).get(seller_key[4:])
            if fam is not None:
                fam.cash += value
        elif seller_key.startswith("POP:"):
            pool = self._pop_pool(seller_key)
            if pool is not None:
                pool.cash += value
        elif seller_key.startswith("CORP:"):
            corp = self.registry.corporations.get(seller_key[5:])
            if corp is not None:
                corp.cash += value
        elif seller_key.startswith("BANK:"):
            inst = self._inst_by_id().get(seller_key[5:])
            if inst is not None:
                before = inst.share_assets
                inst.cash += value
                inst.share_assets = max(0.0, before - value)
                # Capital gain (or loss, if the sale value is
                # below book value -- then gain is negative and
                # equity falls): without this, a bank that bought
                # low and sold high would gain cash with no
                # equity counterpart and the balance sheet would
                # break by the gain amount.
                gain = value - min(before, value)
                inst.equity += gain
        elif seller_key.startswith("GOV:"):
            gov = self.gov.governments.get(seller_key[4:])
            if gov is not None:
                gov.add_revenue(value)
        else:
            seller_comp = self.registry.companies.get(seller_key)
            if seller_comp is not None:
                seller_comp.cash += value
        # REGISTRY (phase 2): the trade fee follows the listing's
        # country — half to that country's operating exchange
        # (and half to its town government), or the whole fee
        # to the listing town government before it operates.
        # Sending an the second entry trade's fee to the first entry
        # exchange town government would be cross-country flow.
        _ex = self._exchange_for_country(self._listing_country(listing))
        if _ex is not None and _ex.status == "operating":
            _ex.cash += fee * 0.5
            _ex.fees_total += fee * 0.5
            gov = self.gov.governments.get(f"town_{_ex.town.lower()}")
            if gov is not None:
                gov.add_revenue(fee * 0.5)
        else:
            gov = self.gov.governments.get(f"town_{listing.town.lower()}")
            if gov is not None:
                gov.add_revenue(fee)
        held[seller_key] -= shares
        if held[seller_key] <= 0:
            del held[seller_key]
        held[buyer_id] = held.get(buyer_id, 0) + shares
        self._holdings_version[listing.ticker] = self._holdings_version.get(listing.ticker, 0) + 1
        # ECONOMIC INTEGRITY: capital-gain tax + cost-basis update.
        # Treasury (issuer proceeds) and governments are exempt;
        # a seller who is also the buyer gains nothing.
        _trade_gain_tax = 0.0
        _basis = getattr(self, "_cost_basis", None)
        if _basis is not None:
            if seller_key != buyer_id and not seller_key.startswith("TREASURY:") \
                    and not seller_key.startswith("GOV:"):
                if _seller_basis is not None and _seller_shares_before > 0:
                    _avg = _seller_cost_before / _seller_shares_before
                else:
                    _avg = listing.price
                _gain = max(0.0, value - _avg * shares)
                _tax = _gain * self._holder_tax_rate(seller_key)
                _trade_gain_tax = _tax
                if _tax > 0:
                    self._deduct_holder_tax(seller_key, _tax, listing.town)
                    listing.gain_tax_total += _tax
                    self.gain_tax_total += _tax
                _rem_shares = _seller_shares_before - shares
                if _rem_shares > 0 and _seller_basis is not None:
                    _basis[(listing.ticker, seller_key)] = [
                        float(_rem_shares),
                        _seller_cost_before - _avg * shares]
                else:
                    _basis.pop((listing.ticker, seller_key), None)
            _bkey = (listing.ticker, buyer_id)
            _old = _basis.get(_bkey)
            if _old is not None:
                _basis[_bkey] = [float(_old[0] + shares), float(_old[1] + value)]
            else:
                _basis[_bkey] = [float(shares), float(value)]
        trade = Trade(day=self.day, ticker=listing.ticker, buyer=buyer_name,
                      seller=seller_name, shares=shares,
                      price=listing.price, value=value, fee=fee,
                      gain_tax=_trade_gain_tax)
        self.trades_list.append(trade)
        listing.trades_total += 1
        return trade

    def _step_trading(self, op_entries=None, status_map=None) -> None:
        """One trading round per listed entity per day.

        Phase reuse (Tier A item 9): _step_exchange may pass the
        operating entries built after the listing phase — a list
        of (full-list index, listing) in full-list order — plus
        the entity-status map. Trading changes cash only, never
        listing or entity status, so the entries and the map
        stay exact through the round; the buyer-rotation formula
        still uses the full-list index, carried in the tuple.
        Direct callers (no entries) keep the original scan.

        The trade executes at the current price, then the price
        moves by the documented formula: imbalance (+1 for a buy
        trade) + earnings signal (daily profit / 1000, clamped
        [-1, 1]) + event shock (-0.10 if the entity paid a court
        fine today, -0.25 if it closed -- closed entities delist
        instead of trading, so the -0.25 shock is for a member
        closure inside a corporation listing).

        PERFORMANCE (2026-10-25 incremental-totals refactor, no
        rule change): the buyer order is built ONCE per trading
        day, in exactly the original order (companies, then
        corporations, then banks, then pop pools, then families),
        and each listing then counts eligible buyers from that
        order with live cash reads (cash changes during the
        round as trades settle, so eligibility is still read at
        the listing's turn, exactly as before).  The original
        rebuilt the full buyer tuple list per listing and called
        self.listings.index(listing) per listing (O(listings)
        each); both are gone.  The buyer index formula is
        unchanged: (day + full-list index) % len(buyers), where
        the full-list index is the listing's index in
        self.listings (not in the operating subset).
        """
        # Buyer order, once per day.  Each entry: (buyer_id,
        # buyer_name, cash object, exclude_id).  exclude_id is
        # the id that must not equal the listing's company_id
        # (companies and corporations only; banks, pools, and
        # families had no exclusion in the original loops).
        order = []
        for c in self.registry.companies.values():
            if c.status == "operating":
                order.append((c.entity_id, c.name, c, c.entity_id))
        for corp in self.registry.corporations.values():
            order.append((f"CORP:{corp.entity_id}", corp.name, corp, corp.entity_id))
        inst_by_id = {}
        for inst in self.inst.institutions:
            inst_by_id[inst.entity_id] = inst
            if inst.status == "operating":
                order.append((f"BANK:{inst.entity_id}", inst.name, inst, None))
        for pool in self.pop_pools:
            order.append((f"POP:{pool.town}:{pool.tier}",
                          f"Pop wealth pool — {pool.town} ({pool.tier})", pool, None))
        fam_accounts = getattr(self, "family_accounts", {})
        for fid, fam in fam_accounts.items():
            order.append((f"FAM:{fid}", fam.name, fam, None))
        # Buyer country, once per buyer per trading day. A buyer's
        # country is a pure function of (buyer_id, obj.town) and the
        # registry, constant within this round, so recomputing it
        # per (listing, buyer) pair in the eligibility loop below
        # repeats the same lookup listings x buyers times a day.
        # Precomputing here returns the identical value per buyer.
        buyer_country = {}
        for _bid, _bname, _obj, _excl in order:
            buyer_country[_bid] = self._buyer_country(_bid, _obj)
        if op_entries is not None:
            entries = op_entries
        else:
            entries = [(i, l) for i, l in enumerate(self.listings)
                       if l.status == "listed"]
        for full_idx, listing in entries:
            if status_map is not None:
                if status_map.get(listing.entity_id) != "operating":
                    continue
            elif self._entity_status(listing) != "operating":
                continue
            entity_name = self._entity_name(listing)
            held = self.holdings.get(listing.ticker, {})
            threshold = listing.price * 10
            # Single pass: collect the positions of eligible
            # buyers in the fixed order (ints only, no tuples),
            # then pick by the unchanged rotation formula.
            # Cash is read live at this listing's turn, exactly
            # as the original per-listing rebuild did.
            # REGISTRY (phase 2): domestic-only matching — a
            # buyer trades a listing only when the buyer's
            # country is the listing's country. Holdings stay
            # domestic by construction (treasury is domestic,
            # every trade is filtered), so no cross-border
            # principal ever moves. first-entry-only: every buyer
            # is the first entry, so eligibility is unchanged.
            _lc = self._listing_country(listing)
            eligible = []
            for _pos, (bid, _bname, obj, excl) in enumerate(order):
                if excl is not None and excl == listing.company_id:
                    continue
                if buyer_country[bid] != _lc:
                    continue
                if obj.cash > threshold:
                    eligible.append(_pos)
            if not eligible:
                continue
            idx = (self.day + full_idx) % len(eligible)
            buyer_id, buyer_name, _obj, _excl = order[eligible[idx]]
            seller_key = None
            seller_shares = 0
            for k, v in held.items():
                if k != buyer_id and v > 0:
                    seller_key, seller_shares = k, v
                    break
            if seller_key is None:
                continue
            if seller_key.startswith("TREASURY:"):
                seller_name = entity_name + " (treasury)"
            elif seller_key.startswith("FAM:"):
                fam = fam_accounts.get(seller_key[4:])
                seller_name = fam.name if fam is not None else seller_key
            elif seller_key.startswith("POP:"):
                seller_name = f"Pop wealth pool — {seller_key[4:]}"
            elif seller_key.startswith("CORP:"):
                seller_name = self.registry.corporations[seller_key[5:]].name
            elif seller_key.startswith("BANK:"):
                inst = inst_by_id.get(seller_key[5:])
                seller_name = inst.name if inst is not None else seller_key
            elif seller_key.startswith("GOV:"):
                seller_name = self.gov.governments[seller_key[4:]].name
            else:
                seller_name = self.registry.companies[seller_key].name
            shares = min(seller_shares, 50, max(1, seller_shares // 10))
            # Treasury sales go to the listed entity's cash via
            # _trade's TREASURY branch, which looks up the company
            # -- for a corporation listing, route treasury proceeds
            # to the corporation instead (handled in _trade by
            # checking is_corporation first).
            trade = self._trade(listing, buyer_id, buyer_name, seller_key,
                                seller_name, shares)
            if trade is None:
                continue
            profit_day = self._profit_day.get(listing.entity_id, 0.0)
            earnings_signal = max(-1.0, min(1.0, profit_day / 1000.0))
            shock = -0.10 if self._fines_day.get(listing.entity_id, False) else 0.0
            # ECONOMIC INTEGRITY: the old +5% per buy trade was a
            # pure upward drift (every trade here is a buy, so
            # imbalance was always +1) and drove any regularly
            # traded listing to the $200 clamp in ~60 traded days,
            # after which price could not move.  It is replaced
            # by mean reversion to a fundamental value: cash +
            # last-30-days profit, per 1,000 shares, clamped to
            # the same $0.50-$200 band.  Price still moves with
            # earnings and court-fine shocks, but it can fall
            # again when fundamentals fall, and it sits at $200
            # only when fundamentals are at $200 -- not because
            # trades pushed it there.  The clamp is kept, not
            # raised to a bigger dead number.
            _hist = getattr(self, "_profit_history", {}).get(listing.entity_id, [])
            _fundamental = min(200.0, max(0.50, (self._entity_cash(listing)
                                                + sum(_hist)) / 1000.0))
            new_price = (listing.price * (1 + 0.02 * earnings_signal + shock)
                         + 0.10 * (_fundamental - listing.price))
            listing.price = min(200.0, max(0.50, new_price))
            listing.last_price = listing.price
            listing.price_history.append(listing.price)

    def _step_dividends(self, op_list=None, status_map=None) -> None:
        """Weekly dividends for profitable listed entities.

        Phase reuse (Tier A item 9): _step_exchange may pass the
        operating list and entity-status map built after the
        listing phase. Dividends change cash only, never listing
        or entity status, so both stay exact; direct callers
        keep the original scans.
        """
        for listing in (op_list if op_list is not None
                        else self.operating_listings()):
            if status_map is not None:
                if status_map.get(listing.entity_id) != "operating":
                    continue
            elif self._entity_status(listing) != "operating":
                continue
            # Deterministic ticker offset: Python's hash() is randomised
            # per process, which made same-seed runs differ. Use md5.
            ticker_offset = int(hashlib.md5(listing.ticker.encode()).hexdigest(), 16) % 7
            if (self.day + ticker_offset) % 7 != 0:
                continue
            cash = self._entity_cash(listing)
            # ECONOMIC INTEGRITY: eligibility is on RECENT profit
            # (last 30 days), not cumulative-ever profit -- a
            # company that was profitable once no longer pays
            # dividends forever on that basis.  Direct calls in
            # tests with no profit history pay nothing (history
            # is built by _step_exchange).
            profit = sum(getattr(self, "_profit_history", {}).get(
                listing.entity_id, []))
            if cash <= 1000.0 or profit <= 0:
                continue
            total = 0.05 * (cash - 1000.0)
            held = self.holdings.get(listing.ticker, {})
            outstanding = sum(v for k, v in held.items()
                              if not k.startswith("TREASURY:"))
            if outstanding <= 0 or total <= 0:
                continue
            per_share = total / outstanding
            paid_total = 0.0
            for holder, shares in list(held.items()):
                if holder.startswith("TREASURY:") or shares <= 0:
                    continue
                amt = per_share * shares
                # ECONOMIC INTEGRITY: dividend withholding at the
                # holder's existing tax rate (corporate 21% /
                # personal tier rate / family 10%, government
                # exempt), routed to governments.  Holders receive
                # the NET amount, so holder cash identities hold;
                # paid_total stays GROSS (what the issuer paid),
                # and tax is tracked separately below.
                _tax = amt * self._holder_tax_rate(holder)
                _net = amt - _tax
                if _tax > 0:
                    try:
                        self.comp._pay_tax_to_governments(
                            listing.town, _tax, bracket_key="investment_income_tax")
                    except Exception:
                        pass
                    listing.dividends_tax_total += _tax
                    self.dividend_tax_total += _tax
                if holder.startswith("FAM:"):
                    # HOOK (families layer): family dividends.
                    fam = getattr(self, "family_accounts", {}).get(holder[4:])
                    if fam is not None:
                        fam.cash += _net
                        fam.dividends_total += _net
                elif holder.startswith("POP:"):
                    pool = self._pop_pool(holder)
                    if pool is not None:
                        pool.cash += _net
                elif holder.startswith("CORP:"):
                    corp = self.registry.corporations.get(holder[5:])
                    if corp is not None:
                        corp.cash += _net
                elif holder.startswith("BANK:"):
                    # Phase reuse (Tier A item 9): the cached
                    # _inst_by_id dict replaces the per-holder
                    # institutions scan; it rebuilds whenever
                    # the institution list changes, so it is
                    # exact, and _step_trading already uses it.
                    inst = self._inst_by_id().get(holder[5:])
                    if inst is not None:
                        # Dividend income: cash and equity both
                        # rise by the NET amount, so the balance
                        # sheet reconciles.
                        inst.cash += _net
                        inst.equity += _net
                elif holder.startswith("GOV:"):
                    gov = self.gov.governments.get(holder[4:])
                    if gov is not None:
                        gov.add_revenue(_net)
                else:
                    hc = self.registry.companies.get(holder)
                    if hc is not None:
                        hc.cash += _net
                paid_total += amt
            self._entity_add_cash(listing, -paid_total)
            if not listing.is_corporation:
                comp_obj = self.registry.companies.get(listing.company_id)
                if comp_obj is not None:
                    comp_obj.dividends_total += paid_total
            listing.dividends_total += paid_total
            self.events.append(
                f"day {self.day}: DIVIDEND {listing.ticker} paid "
                f"${paid_total:,.2f} (${per_share:.4f}/share) by "
                f"{self._entity_name(listing)}")

    def _step_delistings(self, op_list=None, status_map=None) -> None:
        """Delist listings whose entity has closed.

        Phase reuse (Tier A item 9): _step_exchange may pass the
        operating list and entity-status map built after the
        listing phase. Delisting changes listing status only,
        never entity status, so the map stays exact through
        this loop; direct callers keep the original scans.
        """
        for listing in (op_list if op_list is not None
                        else self.operating_listings()):
            if status_map is not None:
                if status_map.get(listing.entity_id) != "closed":
                    continue
            elif self._entity_status(listing) != "closed":
                continue
            listing.status = "delisted"
            held = self.holdings.get(listing.ticker, {})
            for holder, shares in held.items():
                if holder.startswith("TREASURY:"):
                    continue
                self.shareholder_losses.append(
                    f"day {self.day}: {listing.ticker} delisted: "
                    f"{holder} lost {shares} shares at last price "
                    f"${listing.price:.2f} (${shares * listing.price:,.2f})")
            self.delisted.append(listing.ticker)
            self.events.append(
                f"day {self.day}: DELISTED {listing.ticker} "
                f"({self._entity_name(listing)} bankrupt/closed)")

    def _advance_one_exchange_premises(self, _ex,
                                       allow_defer: bool = True) -> str:
        """Advance one building exchange's premises a day; returns
        "advanced" | "stalled" | "deferred". Lumber+metal
        warehouse lane (Q1 rule 9): lumber + metal are bought
        from the town's warehouses (a real sale at clearing +
        delivery fee), not drawn from the country pool; payer =
        the town government. A lumber/metal/housing_material-only
        shortage defers (no stall recorded) when allow_defer, for
        a same-day retry after the afternoon warehouse buy. On
        retry failure the countdown holds (no spending, no draw).
        TC7 double-count lane: housing_material is bought from
        the town's warehouses the same way. Body is the former
        inline premises block in step(), unchanged for
        non-deferred paths."""
        # Lumber+metal warehouse lane: the exchange premises
        # stalls when the town's warehouse has no lumber/metal
        # -- the old code drew them from the pool unconditionally
        # (clamped at 0) and the countdown proceeded, so the
        # exchange never stalled. A lumber/metal-only shortage
        # defers (no stall recorded) when allow_defer, for a
        # same-day retry after the afternoon warehouse buy; on
        # retry failure the countdown holds (no spending, no
        # draw). TC7 double-count lane: housing_material is
        # bought from the town's warehouses the same way.
        if (self.cw.warehouse_stock_in_town(
                _ex.town, "lumber") + 1e-9 < 2.0
                or self.cw.warehouse_stock_in_town(
                    _ex.town, "metal") + 1e-9 < 1.0
                or self.cw.warehouse_stock_in_town(
                    _ex.town, "housing_material") + 1e-9 < 2.0):
            if allow_defer:
                self.cw._defer_warehouse_draw("ExchangeWorld",
                                            _ex.entity_id)
                return "deferred"
            self.events.append(
                f"day {self.day}: exchange premises stalled in "
                f"{_ex.town}: lumber/metal short")
            return "stalled"
        gov = self.gov.governments.get(f"town_{_ex.town.lower()}")
        if gov is not None:
            gov.add_spending(100.0)
        self.cw.draw_from_warehouses(
            _ex.town, "lumber", 2.0, "government",
            f"town_{_ex.town.lower()}")
        self.cw.draw_from_warehouses(
            _ex.town, "metal", 1.0, "government",
            f"town_{_ex.town.lower()}")
        self.cw.draw_from_warehouses(
            _ex.town, "housing_material", 2.0, "government",
            f"town_{_ex.town.lower()}")
        _left = self.premises_by_exchange.get(_ex.entity_id, 3) - 1
        self.premises_by_exchange[_ex.entity_id] = _left
        if _ex is self.exchange:
            self.premises_days_remaining = _left
        if _left <= 0:
            lab, sk = self.svc._hire_staff(_ex.town, 5, 0.80)
            _ex.staff = lab + sk
            _ex.status = "operating" if _ex.staff > 0 else "closed"
            _ex.formed_day = self.day
            self.events.append(
                f"day {self.day}: STOCK EXCHANGE operating in "
                f"{_ex.town}: staff {_ex.staff:.0f}, "
                f"listings {len(self.operating_listings())}")
        return "advanced"

    def _retry_deferred_warehouse_draw(self, record) -> str:
        """Retry one deferred EXCHANGE premises draw with
        allow_defer=False (a lumber/metal short now is a real
        stall -- countdown holds)."""
        ex = next((e for e in self.exchanges_by_country.values()
                   if e is not None
                   and e.entity_id == record.get("entity_id", "")), None)
        if ex is None or ex.status != "building":
            return "stalled"
        return self._advance_one_exchange_premises(ex, allow_defer=False)

    def _step_exchange(self) -> None:
        # Pre-registry checkpoints lack the per-country attrs;
        # rebuild them from the legacy single-exchange attrs.
        if not hasattr(self, "exchanges_by_country"):
            self.exchanges_by_country = {}
            if self.exchange is not None:
                self.exchanges_by_country[PRIMARY_COUNTRY_ID] = self.exchange
        if not hasattr(self, "charter_pending_by_country"):
            self.charter_pending_by_country = {}
            if self.charter_pending:
                self.charter_pending_by_country[PRIMARY_COUNTRY_ID] = True
        if not hasattr(self, "charter_app_by_country"):
            self.charter_app_by_country = {}
            if self.charter_app_id:
                self.charter_app_by_country[PRIMARY_COUNTRY_ID] = self.charter_app_id
        if not hasattr(self, "premises_by_exchange"):
            self.premises_by_exchange = {}
            if self.exchange is not None:
                self.premises_by_exchange[self.exchange.entity_id] = \
                    self.premises_days_remaining
        # Daily profit / court-fine signals for price discovery:
        # compare today's cumulative profit/fines with yesterday's.
        # Phase reuse (Tier A item 9): the old code ran TWO loops
        # over operating_listings() — one to compute profit_day /
        # fines_day from yesterday's prev dicts, one to rebuild
        # the prev dicts from today's values (recomputing every
        # _corp_profit sum). The loops are merged into one: each
        # listing's profit/fines are read once, yesterday's prev
        # values are read from the untouched old dicts, and the
        # new prev dicts are built locally and assigned at the
        # end. No listing's computation reads another listing's
        # result, so the merge is exact.
        self._profit_day = {}
        self._fines_day = {}
        _prev_profit_new = {}
        _prev_fines_new = {}
        for listing in self.operating_listings():
            if listing.is_corporation:
                corp = self.registry.corporations.get(listing.company_id)
                profit = self._corp_profit(corp) if corp else 0.0
                fines = sum(self.registry.companies[m].fines_total
                            for m in corp.member_ids
                            if m in self.registry.companies) if corp else 0.0
            else:
                comp = self.registry.companies.get(listing.company_id)
                profit = comp.profit_total if comp else 0.0
                fines = comp.fines_total if comp else 0.0
            prev_p = getattr(self, "_prev_profit", {}).get(listing.entity_id, profit)
            prev_f = getattr(self, "_prev_fines", {}).get(listing.entity_id, fines)
            self._profit_day[listing.entity_id] = profit - prev_p
            self._fines_day[listing.entity_id] = fines > prev_f
            _prev_profit_new[listing.entity_id] = profit
            _prev_fines_new[listing.entity_id] = fines
            # ECONOMIC INTEGRITY: 30-day profit history (dividend
            # eligibility + fundamental price).  On a listing's
            # first day prev == current, so profit_day is 0 and
            # the history starts cleanly.
            _hist = getattr(self, "_profit_history", None)
            if _hist is not None:
                _h = _hist.setdefault(listing.entity_id, [])
                _h.append(self._profit_day[listing.entity_id])
                del _h[:-30]
        self._prev_profit = _prev_profit_new
        self._prev_fines = _prev_fines_new
        # Eligible companies and corporations today.
        eligible = [c for c in self.registry.companies.values()
                    if self.eligible(c)]
        eligible_corps = [co for co in self.registry.corporations.values()
                          if self.eligible_corporation(co)]
        ops = len(self.cw.operations)
        corps = len(self.registry.corporations)
        # Proto-trading: before any formal exchange, record a
        # proto trade day when thresholds for proto are met.
        if self.exchange is None:
            if len(eligible) + len(eligible_corps) >= 5 and corps >= 1 and ops >= 20:
                self.proto_trading_days += 1
        # LISTING POLICY (US-law distinction): only corporations
        # list in a run.  An eligible standalone company is
        # INCORPORATED first (via CompaniesWorld._incorporate_
        # company, up to 2 per day), and the resulting corporation
        # is listed the same day if it meets corporation
        # eligibility.  Standalone companies are never listed
        # directly by this step, and no exception is used.
        # Corporations formed by merger list directly.
        # Phase reuse (Tier A item 9): one set of listed
        # company ids replaces the O(listings) any() scan per
        # eligible company/corporation (and inside _list_entity);
        # _list_entity adds to the set on append, so a
        # corporation listed by the first loop is correctly
        # seen as listed by the second.
        listed_ids = {l.company_id for l in self.listings
                      if l.status == "listed"}
        for comp in eligible:
            if comp.entity_id not in listed_ids:
                corp = self.comp._incorporate_company(comp)
                if corp is not None and self.eligible_corporation(corp):
                    self._list_corp(corp, listed_ids=listed_ids)
        for corp in eligible_corps:
            if corp.entity_id not in listed_ids:
                self._list_corp(corp, listed_ids=listed_ids)
        # Formalisation: charter via routed permit, one exchange
        # per country, chartered in that country's largest town
        # (the first entry: the iron town, the documented choice; the loop
        # is registry order, so the first entry charters first and
        # keeps entity_id exchange_0001).
        for _entry in self._country_registry().entries.values():
            _cid = _entry.country_id
            if self._exchange_for_country(_cid) is not None:
                continue
            if self.charter_pending_by_country.get(_cid):
                continue
            if self.proto_trading_days < 5:
                continue
            town = max(_entry.towns,
                       key=lambda t: _entry.town_population[t])
            trust = self.cw.authorities[town].trust if town in self.cw.authorities else 0.0
            if trust >= 0.50:
                # Routed permit through governments machinery.
                try:
                    # Risk 0.10, not 0.30: an exchange is an office
                    # / market institution, not an industrial
                    # hazard.  At 0.30 the routed-permit machinery
                    # (correctly, for industrial hazards) counted
                    # high-risk faction opposition and the charter
                    # was denied repeatedly at score ~0.40 in one
                    # run, even with town trust 1.00.
                    app = self.gov._new_routed(
                        "Stock Exchange", [town], "institution",
                        "exchange", "Finance", 0.10, 5, 100.0)
                    self.charter_app_by_country[_cid] = app.entity_id
                    self.charter_pending_by_country[_cid] = True
                    if _cid == PRIMARY_COUNTRY_ID:
                        self.charter_app_id = app.entity_id
                        self.charter_pending = True
                    self.events.append(
                        f"day {self.day}: exchange charter requested "
                        f"(routed permit {app.entity_id}, town {town})")
                except Exception as exc:  # routed machinery unavailable
                    self.events.append(
                        f"day {self.day}: exchange charter request failed: {exc}")
                    self.charter_pending_by_country[_cid] = False
                    if _cid == PRIMARY_COUNTRY_ID:
                        self.charter_pending = False
        for _cid, _app_id in list(self.charter_app_by_country.items()):
            if not self.charter_pending_by_country.get(_cid):
                continue
            app = next((a for a in self.gov.routed_permits
                        if a.entity_id == _app_id), None)
            if app is None:
                continue
            _entry = self._country_registry().entries[_cid]
            _town = max(_entry.towns,
                        key=lambda t: _entry.town_population[t])
            if app.status in ("approved", "approved_with_conditions"):
                _n = len([e for e in self.exchanges_by_country.values()
                          if e is not None]) + 1
                _ex = Exchange(
                    entity_id=f"exchange_{_n:04d}",
                    name=f"{_entry.name} Stock Exchange",
                    town=_town, status="building",
                    charter_day=self.day)
                self.exchanges_by_country[_cid] = _ex
                self.premises_by_exchange[_ex.entity_id] = 3
                self.charter_pending_by_country[_cid] = False
                if _cid == PRIMARY_COUNTRY_ID:
                    self.exchange = _ex
                    self.charter_pending = False
                    self.premises_days_remaining = 3
                self.events.append(
                    f"day {self.day}: exchange chartered (score {app.score:.2f}); "
                    f"premises building")
            elif app.status == "denied":
                self.charter_pending_by_country[_cid] = False
                if _cid == PRIMARY_COUNTRY_ID:
                    self.charter_pending = False
                self.events.append(
                    f"day {self.day}: exchange charter denied; will retry "
                    f"after proto trading continues")
        # REGISTRY (phase 2): each building exchange spends from
        # its own town government and hires in its own town; the
        # shared materials stock is backbone stock, not country
        # money. first-entry-only: the single the iron town exchange,
        # same spending, same hiring, same countdown.
        for _ex in list(self.exchanges_by_country.values()):
            if _ex is None or _ex.status != "building":
                continue
            self._advance_one_exchange_premises(_ex)
        # Trading, dividends, delistings (proto listings trade too,
        # at formula prices, before formalisation -- that IS the
        # proto-trading record).
        # Phase reuse (Tier A item 9): one operating list, one
        # entity-status map, and one (full-list index, listing)
        # entry list, built AFTER the listing phase (charter and
        # premises append no listings) and passed to all three
        # phases. Trading changes cash only, dividends change
        # cash only, and delisting changes listing status only
        # — none changes entity status — so the map stays exact
        # through all three phases, and the entries preserve
        # full-list order and the buyer-rotation index. These
        # are step locals, never stored on self. The trading
        # eligible-buyer scan is deliberately NOT cached: cash
        # is read live per listing, and a seller in an earlier
        # trade becomes a richer buyer later in the same round.
        op_list = self.operating_listings()
        status_map = {l.entity_id: self._entity_status(l)
                      for l in op_list}
        op_entries = [(i, l) for i, l in enumerate(self.listings)
                      if l.status == "listed"]
        self._step_trading(op_entries=op_entries, status_map=status_map)
        self._step_dividends(op_list=op_list, status_map=status_map)
        self._step_delistings(op_list=op_list, status_map=status_map)

    def step(self) -> None:
        self.comp.step()
        self.day = self.comp.day
        self._step_exchange()

    def run(self, days: int) -> "ExchangeWorld":
        for _ in range(days):
            self.step()
        return self

    def validate(self):
        checks: List[str] = []
        gaps: List[str] = []
        for listing in self.listings:
            if listing.status == "listed":
                if not self._register_reconciles(listing):
                    gaps.append(f"{listing.ticker}: share register does not reconcile")
                else:
                    outstanding = listing.shares_issued - self.holdings[listing.ticker].get(
                        f"TREASURY:{listing.company_id}", 0)
                    checks.append(
                        f"{listing.ticker} ({listing.company_id}, listed day "
                        f"{listing.listed_day}): price ${listing.price:.2f}, "
                        f"outstanding {outstanding}, market cap "
                        f"${listing.price * outstanding:,.2f}, trades "
                        f"{listing.trades_total}, dividends "
                        f"${listing.dividends_total:,.2f}")
        for _ex in self.exchanges_by_country.values():
            if _ex is not None and _ex.status == "operating":
                checks.append(f"exchange operating in {_ex.town} "
                              f"since day {_ex.formed_day}, staff "
                              f"{_ex.staff:.0f}, fees "
                              f"${_ex.fees_total:,.2f}")
        for pool in self.pop_pools:
            if pool.cash < -1e-9:
                gaps.append(f"pop pool {pool.town}/{pool.tier} negative cash")
            else:
                checks.append(f"pop pool {pool.town}/{pool.tier}: "
                              f"cash ${pool.cash:,.2f} (seeded "
                              f"${pool.cash_start:,.2f}, aggregate proxy)")
        for listing in self.listings:
            if listing.status == "listed" and not listing.is_corporation:
                gaps.append(f"{listing.ticker}: standalone company listed "
                            f"without incorporation (policy violation)")
        passed, cchecks, cgaps = self.comp.validate()
        checks.extend(cchecks)
        gaps.extend(cgaps)
        return len(gaps) == 0, checks, gaps
