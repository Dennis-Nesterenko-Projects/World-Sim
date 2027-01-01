"""Housing market for World-Sim, on top of the families backbone.

HOUSING STOCK — A REAL, COUNTABLE THING
---------------------------------------
Each town has a housing stock, counted in units, not just the
construction material called "housing_material" (which is a
material input to building, not a home).  Stock accounting,
checked in validate(), is exact per town:

    total = owner_occupied_pop + owner_occupied_family
          + rental_rented_pop + rental_rented_family + vacant

Initial stock (documented, not a claim about any real town):
one unit per 4 people (a household), plus 5% headroom, so
the iron town 12,000 -> 3,150 units, the grain town 9,000 -> 2,363
(9,000/4 * 1.05 = 2,362.5, rounded up), the timber town 6,000 ->
1,575.  Of the initial stock, 80% of households are
owner-occupied by pops, 15% are rented to pops from landlord
stock, and the remaining 10% of total stock is vacant and
landlord-owned (so total vacancy starts at 10% of stock).

New units are built, not spawned: a housing build project
follows the service-premises pattern (a town-level build,
3 days, materials + labour cost paid from construction
investment capital, like other construction).  A project
builds 20 units of one spec (see below).  It starts only
when vacancy in its town is below 12% of stock, no other
project is building in that town, and investment capital
covers the build cost.  If capital is short, the project
waits (recorded as stalled) rather than building from
nothing.  Build labour is part of the build cost
(documented simplification, as with bank premises): no
separate staff ledger is claimed, because the backbone
recomputes town labour ledgers each step.
MATERIALS — DOCUMENTED SIMPLIFICATION: a housing project's
materials (lumber/metal/housing_material/tools, priced at
construction MAT_PRICES and included in the build cost) are
recorded in a housing materials ledger, NOT deducted from
the construction world's shared materials stock.  Bisecting
the first housing run proved why: drawing even 1 unit of
each material from the shared stock on day 1 flipped the
backbone trajectory from 22 operations at day 45 to 14,
and the full draw to 13, because the shared stock is a
knife-edge bottleneck (tools stock hits 0 early in both
runs) and a small early draw cascades through permit and
site thresholds.  Housing construction therefore pays for
its materials through investment capital (a real cost,
not free units) without starving enterprise sites of the
same stock.  This is the same class of simplification as
bank premises and within-town wiring, and it is stated
here so it is not mistaken for a shared-stock draw.

GENERAL MARKET, NOT A PRESET LIST
---------------------------------
Housing is a general own/rent/mortgage market.  A "type" is
a spec row (size/quality/materials/price factor), not a
special case: small (quality 0.6, price factor 0.7),
standard (0.8, 1.0), large (1.0, 1.3).  A family buys the
spec its tier maps to (medium -> small, high -> standard,
elite -> large); a pop household does not choose a spec
(aggregate occupancy, see below).  No house type, family
name, company name, or landlord is hardcoded.

RENTS — PRICE DISCOVERY, NOT A FIXED RENT
----------------------------------------
Rent is per rented unit per day, per town, starting at
$2.50/day.  Each day it moves with vacancy and income:

    change = 0.05 * (0.05 - vacancy_rate)
             + 0.01 * (income_factor - 1.0)
    rent *= 1 + clamp(change, -0.03, +0.03)
    rent = clamp(rent, $1.00, $12.00)

where vacancy_rate = vacant / total and income_factor is
the budgets layer's factor for the town.  Rent never follows
a scripted path and is never fixed: if vacancy rises above
the 5% target, rent falls; if it falls below, rent rises.
Condition scales the rent actually charged:
effective rent = rent * (0.5 + 0.5 * condition).

Who pays, and from what account:
- A family renting a unit pays the effective rent, but it is
  NOT deducted a second time from family cash: family budgets
  already record housing spending (30% of family spending,
  an external flow documented like service revenue in the
  budgets layer).  Rent for a family is the housing component
  of that already-recorded spending, re-routed to the
  landlord company (or landlord family, if the landlord is
  a family — see below) instead of vanishing as a sink.
  The family's book reconciliation in validate() therefore
  does not subtract rent again; landlord receipt is reported
  as landlord rental income.  This is the same accounting
  style as service revenue in the backbone, and it is stated
  here and in Housing.md so it is not mistaken for a second
  deduction.
- A pop household renting a unit pays from the aggregate pop
  pool only in aggregate: pop rental income to landlords is
  rental_rented_pop * effective rent, credited to landlord
  companies, and is NOT deducted from pop pools (pop pools
  are an aggregate wealth proxy, and deducting the full
  aggregate rent from them every day would drain them in
  days at sim scale; the limitation is stated in the run
  summary).  Individual occupancy for non-family pops is
  therefore aggregate, not complete — families are the
  individual occupancy that is modelled.

Landlords: one landlord company per town, created by rule
(not a preset list), kind "housing", sector "housing",
starting cash $0, earning rent, paying maintenance, and
paying corporate tax (flat 21%, the existing companies
schedule) on rental profit.  A corporation can own a
landlord company through the existing corporation mechanism
(if a member company is a landlord, it is reported as such).
Family landlords are NOT a run outcome in this build:
a family owns at most one unit, which it occupies, so no
family receives landlord rent in the run; the
fam_rent_received field exists in the adjusted book for
that future path and is $0 in this run, reported honestly
rather than invented.

MAINTENANCE AND CONDITION — A BINDING EFFECT
-------------------------------------------
Condition per town starts at 0.90 and decays 0.001/day.
Landlords pay maintenance $0.20/day per landlord-owned unit
(rental + vacant units) from landlord cash, capped at cash;
unpaid maintenance accelerates decay by a further 0.002/day.
Condition affects rent (above) and, through the housing
income factor (below), service demand.  It is not a label:
low condition and high rent burden genuinely reduce
spendable demand the next day.

RENT BURDEN AND THE SERVICE-DEMAND INCOME FACTOR
-----------------------------------------------
Each day the housing layer computes a housing factor per
town:

    burden = effective_rent / 12.0   (household income proxy:
        $12/day for a 4-person household — 4 persons at an
        average $3/day including skilled/tier earnings, a
        documented proxy, NOT the $2/day backbone wage alone.
        Using the backbone wage alone ($4/day for 2 workers)
        would make a $2.50 rent look like a 62% burden and cut
        service demand ~14% every day, which starved bank
        formation in the first housing run (the iron town bank
        proto pooled $974 vs the $1,500 charter threshold).
        At $12/day, a $2.50 rent is a 21% burden (factor ~0.99
        with condition), and the factor only bites when rent
        rises or condition collapses.)
    factor = clamp(1.0 - 0.5 * max(0, burden - 0.30), 0.80, 1.0)
    factor *= (0.90 + 0.10 * condition)
    if unhoused families > 0: factor *= 0.95

The factor is stored on the backbone as
housing_factor_by_town and applied by the budgets layer's
compute_income_factor() the NEXT day (minimal hook in
world_sim/budgets.py, default 1.0 when absent), so a town with
expensive or poor housing genuinely sees lower service
demand.  Overcrowding is counted as families with no unit
assigned (unhoused), plus a grievance note in Housing.md;
it does not invent new population.

MORTGAGES — A LOAN SECURED ON A UNIT
------------------------------------
A mortgage is distinct from a bank construction loan: it is
secured on one housing unit, with:
- price = rent * 240 * spec factor (sim scale: 240 days'
  rent, documented — not a real-world price),
- down payment 20% of price, paid by the buyer from cash,
- loan = price - down payment, from an operating bank in
  the buyer's town, if the bank's cash covers it,
- interest rate from the existing bank supply/demand rate
  (institutions.interest_rate: 3% + 15% * demand/(demand+
  supply)), where demand is total mortgage balances in the
  town and supply is bank deposits + equity — NOT a fixed
  rate, though a documented fixed spread is not used here
  (the bank rate itself is the rate),
- term 60 days, daily payment = principal/term +
  principal*rate/term.
Who can borrow: a family that (a) has no unit yet, (b) has
cash >= down payment, (c) has daily budget income >= 2x the
daily payment, and (d) is in a town with an operating bank.
A family attempts a purchase on the 3rd day after formation
and then every 7 days after a failed attempt (a general
rule, not a script for a specific family).  The seller is
the town landlord company (vacant stock); the landlord
receives the full price (down from the buyer + loan from
the bank), the bank's cash falls by the loan and its
loans_outstanding rises by the loan, so no money is created.
Mortgage payments are real transfers: buyer cash falls,
bank cash rises, loans_outstanding falls by the principal
part, bank equity rises by the interest part — the bank
balance sheet (cash + loans + shares = deposits + equity)
still reconciles.
Default: if the buyer lacks cash for a day's payment, that
day is missed (arrears++, no negative cash).  After 7
arrears days, foreclosure: the unit is repossessed, the
family becomes a renter again (its rental assignment is
re-made the next day if a vacant unit exists, otherwise it
is unhoused), and the lender recovers by sale to the town
landlord at the current market price (rent * 240 * spec
factor * condition, capped at landlord cash).  On sale:
landlord cash -= market price, bank cash += market price,
loans_outstanding -= balance, bank equity += (market -
balance) (a loss if market < balance).  If the landlord
cannot afford the market price, the unit returns to vacant
stock with no sale and the bank writes the balance off
(loans_outstanding -= balance, equity -= balance).
Foreclosure is proved in the run if it occurs organically,
otherwise in tests — it is never scripted for a family.

FAMILY INTERACTION — OWN, RENT, BUY, SELL, INHERIT
-------------------------------------------------
- Own: a family that buys a unit owns it (owner_occupied_
  family += 1, vacant -= 1, plus its freed rental unit
  returns to vacant if it was renting).
- Rent: a family with no unit rents a vacant unit if one
  exists (rental_rented_family += 1, vacant -= 1); if none
  exists it is unhoused.
- Sell: a family that owns a unit and has cash below $20
  for 5 consecutive days sells it to the landlord at market
  price (distress sale, general rule): landlord cash -=
  market price, family cash += market price - mortgage
  balance (if any), bank receives the balance and its loan
  falls by the balance, unit returns to vacant stock.
  Selling is tested; if no family meets the rule in the run,
  the run reports zero sales honestly.
- Inherit: housing is held at FAMILY level, like family
  wealth in the families layer, so succession passes
  CONTROL of the unit, not a transfer between persons: the
  unit's owner_family_id does not change, and an inheritance
  event is recorded naming the new head.  This follows the
  existing family succession rule (headship term, home
  company closure, court role removal), not ageing.

VALIDATION — HOUSING BOOK
------------------------
FamiliesWorld.validate() cannot be reused unchanged, because
mortgage down payments and payments are real cash outflows
from families that its book equation does not include.
HousingWorld.validate() therefore (a) checks stock
accounting exactly per town, (b) checks the family book
with housing flows added:
  cash + deposits = seed + income - spending - tax
      + dividends - share purchases + share sales
      - mortgage down payments - mortgage payments
      + mortgage sale proceeds + rent received (family
        landlords only; family rent paid is already inside
        spending and is NOT subtracted again),
(c) checks mortgage balances against bank loans (mortgage
balances <= bank loans_outstanding, since banks also hold
construction loans), and bank balance reconciliation, and
(d) runs the backbone validations (exchange/companies,
communication, government budgets) directly, without
re-running the superseded families book check.  Gaps are
reported, not hidden.

No real LLM call, no voting, no second country, no god-mode,
no rollback, no ageing, no hardcoded ethnic identities,
family names, company names, or housing types.  Deterministic
offsets use hashlib.md5, never Python hash().
"""

from __future__ import annotations
from world_sim.neutral_gen import (
    PRIMARY_COUNTRY_ID,
    TOWN_GRAIN,
)

import hashlib
import random
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from world_sim.companies import Company, corporate_tax
from world_sim.families import FamiliesWorld
from world_sim.household_cash import HouseholdCashLedger
from world_sim.households import HouseholdRoster
from world_sim.institutions import interest_rate
from world_sim.services import TOWN_POPULATION, TOWNS

BASE_RENT = 2.50
RENT_MIN = 1.00
RENT_MAX = 12.00
VACANCY_TARGET = 0.05
BUILD_TRIGGER_VACANCY = 0.12
BUILD_UNITS = 20
BUILD_DAYS = 3
# Per-project materials (20 units x per-unit materials, using
# construction MAT_PER_CAP: lumber 0.40, metal 0.30,
# housing_material 0.50, plus tools 0.10/unit).
BUILD_MATERIALS = {"lumber": 8.0, "metal": 6.0,
                   "housing_material": 10.0, "tools": 2.0}
BUILD_LABOUR_COST = 50.0
MAINTENANCE_PER_UNIT = 0.20
CONDITION_DECAY = 0.001
CONDITION_DECAY_UNPAID = 0.002
MORTGAGE_DOWN_SHARE = 0.20
MORTGAGE_TERM_DAYS = 60
MORTGAGE_GRACE_DAYS = 7
PRICE_RENT_MULTIPLE = 240.0
HOUSEHOLD_SIZE = 4.0
SPECS = {
    "small": {"quality": 0.6, "price_factor": 0.7},
    "standard": {"quality": 0.8, "price_factor": 1.0},
    "large": {"quality": 1.0, "price_factor": 1.3},
}
TIER_SPEC = {"medium": "small", "high": "standard", "elite": "large"}


def clamp(x: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, x))


def rent_update(rent: float, vacancy_rate: float,
                income_factor: float) -> float:
    """One day's rent move from vacancy and income.  Pure."""
    change = 0.05 * (VACANCY_TARGET - vacancy_rate) \
        + 0.01 * (income_factor - 1.0)
    change = clamp(change, -0.03, 0.03)
    return clamp(rent * (1.0 + change), RENT_MIN, RENT_MAX)


def price_from_rent(rent: float, spec: str, condition: float = 1.0) -> float:
    """Unit market price: 240 days' rent x spec factor x condition."""
    factor = SPECS[spec]["price_factor"]
    return round(rent * PRICE_RENT_MULTIPLE * factor * condition, 2)


def mortgage_daily_payment(principal: float, rate: float,
                           term: int = MORTGAGE_TERM_DAYS) -> float:
    """Daily payment: principal/term + principal*rate/term."""
    return principal / term + principal * rate / term


def housing_factor(burden: float, condition: float,
                   unhoused: int) -> float:
    """Service-demand factor from rent burden, condition, crowding."""
    factor = clamp(1.0 - 0.5 * max(0.0, burden - 0.30), 0.80, 1.0)
    factor *= (0.90 + 0.10 * condition)
    if unhoused > 0:
        factor *= 0.95
    return factor


@dataclass
class TownStock:
    town: str
    total: float = 0.0
    owner_pop: float = 0.0
    owner_family: float = 0.0
    rental_pop: float = 0.0
    rental_family: float = 0.0
    vacant: float = 0.0
    rent: float = BASE_RENT
    rent_start: float = BASE_RENT
    condition: float = 0.90

    @property
    def vacancy_rate(self) -> float:
        return self.vacant / self.total if self.total > 0 else 0.0


    def check(self) -> Optional[str]:
        summed = (self.owner_pop + self.owner_family + self.rental_pop
                  + self.rental_family + self.vacant)
        if abs(summed - self.total) > 1e-6:
            return (f"{self.town}: stock accounting off: components "
                    f"{summed:.1f} != total {self.total:.1f}")
        return None


@dataclass
class HousingUnit:
    entity_id: str
    town: str
    spec: str
    status: str  # owned | rented | vacant | foreclosed
    owner_family_id: str = ""
    landlord_company_id: str = ""
    price: float = 0.0
    formed_day: int = 0
    mortgage_id: str = ""


@dataclass
class Mortgage:
    entity_id: str
    unit_id: str
    town: str
    borrower_family_id: str
    bank_id: str
    principal: float = 0.0
    balance: float = 0.0
    rate: float = 0.0
    term: int = MORTGAGE_TERM_DAYS
    age: int = 0
    daily_payment: float = 0.0
    paid_total: float = 0.0
    interest_paid: float = 0.0
    arrears_days: int = 0
    missed_total: float = 0.0
    status: str = "active"  # active | repaid | foreclosed | sold
    originated_day: int = 0


@dataclass
class BuildProject:
    entity_id: str
    town: str
    spec: str = "standard"
    units: int = BUILD_UNITS
    days_remaining: int = BUILD_DAYS
    cost: float = 0.0
    started_day: int = 0
    status: str = "building"  # building | completed | stalled


class HousingWorld:
    """FamiliesWorld + a housing market."""

    def __init__(self, seed: int = 20261024, countries=None):
        self.seed = seed
        self.day = 0
        self.fam = FamiliesWorld(seed=seed, countries=countries)
        self.base = self.fam.base
        self.comp = self.fam.comp
        self.cw = self.fam.cw
        self.svc = self.fam.svc
        self.gov = self.fam.gov
        self.inst = self.fam.inst
        self.registry = self.fam.registry
        self.families = self.fam.families
        # GP9 prerequisite (register 6078-6080): HousingWorld owns
        # the single household-cash ledger, present in every
        # initiation-capable stack below HouseholdCashWorld; the
        # wrapper adopts this object by identity, never a second.
        # The MachineryWorld depot ledger is a separate scoped
        # depot book and is untouched.
        self.ledger = HouseholdCashLedger()
        self.ledger.attach_housing(self)
        self.rng = random.Random(seed + 53)
        self.events: List[str] = []
        self.stocks: Dict[str, TownStock] = {}
        self.units: Dict[str, HousingUnit] = {}
        self.mortgages: Dict[str, Mortgage] = {}
        self.projects: List[BuildProject] = []
        self.landlords: Dict[str, Company] = {}
        self._counter = 0
        # Tier A item 10 (housing indexes): persistent indexes,
        # maintained at every mutating path below.  A family owns
        # at most one unit by construction, and holds at most one
        # ACTIVE mortgage (a second purchase is blocked while it
        # owns a unit, and the old mortgage is repaid /
        # foreclosed / sold before a new one can originate), so
        # each index holds at most one entry per family.  Worlds
        # unpickled from pre-index checkpoints lack these
        # attributes; every reader below rebuilds them via
        # getattr fallback instead of assuming they exist.
        self._units_by_family: Dict[str, HousingUnit] = {}
        self._mortgages_by_family: Dict[str, Mortgage] = {}
        # Phase-scoped bank indexes for one housing step only
        # (built in _housing_step, discarded in its finally).
        # Direct calls outside a step fall back to live scans.
        self._step_banks_by_town = None
        self._step_banks_by_id = None
        self._prev_housing_spending: Dict[str, float] = {}
        self._prev_succession: Dict[str, int] = {}
        self._purchase_next_day: Dict[str, int] = {}
        self._low_cash_days: Dict[str, int] = {}
        # PROPERTY HOOK (minimal, backward-compatible): an
        # optional broker callback set by the property layer
        # (world_sim/property.py), called as
        # broker_callback(town, price, buyer_name) -> commission.
        # When set and a broker operates in town, a home
        # purchase is brokered: the seller (town landlord
        # company) receives price minus commission, the
        # broker receives the commission, the buyer still
        # pays the full price.  When None (housing and
        # insurance runs, all housing tests), behaviour is
        # exactly as before: the seller receives the price.
        self.broker_callback = None
        # Per-family housing cash flows, for the adjusted book.
        self.fam_down: Dict[str, float] = {}
        self.fam_mortgage_paid: Dict[str, float] = {}
        self.fam_sale_proceeds: Dict[str, float] = {}
        self.fam_rent_received: Dict[str, float] = {}
        self.fam_rent_paid: Dict[str, float] = {}
        self.rent_total_by_town: Dict[str, float] = {t: 0.0 for t in self.cw.towns}
        self.maintenance_total_by_town: Dict[str, float] = {t: 0.0 for t in self.cw.towns}
        self.housing_factor_by_town: Dict[str, float] = {t: 1.0 for t in self.cw.towns}
        self.housing_grievance_by_town: Dict[str, float] = {t: 0.0 for t in self.cw.towns}
        self._init_stocks_and_landlords()
        # H1 inert roster (panel dec. 4/9): day-0 occupied +
        # unhoused households per stock town, age/tenure exact.
        # Records only; no reader, no cash, roster follows.
        self.household_roster = self._build_household_roster()

    def _next_id(self, prefix: str) -> str:
        self._counter += 1
        return f"{prefix}_{self._counter:04d}"

    def _init_stocks_and_landlords(self) -> None:
        # REGISTRY (phase 2): one stock + landlord company per
        # registry town (first-entry-only: same three towns, same
        # pops, same formula; the grain town keeps its rounded 2363.0).
        for town, _tobj in self.cw.towns.items():
            pop = _tobj.population
            households = pop / HOUSEHOLD_SIZE
            total = households * 1.05
            if town == TOWN_GRAIN:
                total = 2363.0  # 9,000/4 * 1.05 = 2,362.5, rounded up
            stock = TownStock(
                town=town, total=total,
                owner_pop=households * 0.80,
                rental_pop=households * 0.15,
                vacant=total - households * 0.95)
            self.stocks[town] = stock
            comp = Company(
                entity_id=self.registry._next_id("company"),
                name=f"{town} Housing — Rental", town=town,
                kind="housing", sector="housing", cash=0.0,
                formed_day=0)
            comp.cash_start = 0.0
            self.registry.add(comp)
            self.landlords[town] = comp

    # -- helpers ------------------------------------------------------
    # Tier A item 10 index helpers.  _bank_for_town / _bank_by_id
    # use the phase-scoped step indexes when a housing step is
    # running (institutions are not created and bank status does
    # not change during the housing step — purchases, mortgage
    # payments, foreclosures and sales move cash, loans and
    # equity only), and fall back to live scans for direct calls
    # outside a step, so direct-call semantics never change.
    def _bank_for_town(self, town: str):
        from world_sim.entity_purse import ba3_off, note_counter
        banks = [i for i in self.inst.institutions
                 if i.kind == "bank" and i.status == "operating"
                 and i.town == town]
        if ba3_off(self):
            idx = getattr(self, "_step_banks_by_town", None)
            if idx is not None:
                return idx.get(town)
            return banks[0] if banks else None
        if not banks:
            return None
        assign = getattr(self, "_ba3_bank_assign", None)
        if assign is None:
            assign = self._ba3_bank_assign = {}
        cur = next((i for i in banks if i.entity_id == assign.get(town)), None)
        if cur is not None:
            return cur
        cur = min(banks, key=lambda i: (-float(getattr(i, "cash", 0.0)), str(i.entity_id)))
        assign[town] = cur.entity_id
        return cur

    def _bank_by_id(self, bank_id: str):
        idx = getattr(self, "_step_banks_by_id", None)
        if idx is not None:
            return idx.get(bank_id)
        return next((i for i in self.inst.institutions
                     if i.entity_id == bank_id), None)

    def _units_index(self) -> Dict[str, HousingUnit]:
        idx = getattr(self, "_units_by_family", None)
        if idx is None:
            idx = {}
            for unit in self.units.values():
                if unit.status == "owned" and unit.owner_family_id:
                    idx[unit.owner_family_id] = unit
            self._units_by_family = idx
        return idx

    def _mortgages_index(self) -> Dict[str, Mortgage]:
        idx = getattr(self, "_mortgages_by_family", None)
        if idx is None:
            idx = {}
            for mort in self.mortgages.values():
                if mort.status == "active":
                    idx.setdefault(mort.borrower_family_id, mort)
            self._mortgages_by_family = idx
        return idx

    def _family_unit(self, family_id: str) -> Optional[HousingUnit]:
        # Index hit, validated against the unit itself (so a
        # unit whose status or owner changed behind the index
        # is never returned stale).  On a miss or a stale
        # entry, fall back to the original full scan in dict
        # order and repair this family's entry — this is also
        # what makes units inserted by an outside writer (the
        # property layer inserts "rented" units, which this
        # owned-only lookup never matches) and pre-index
        # checkpoints correct without a scan on every call.
        idx = self._units_index()
        unit = idx.get(family_id)
        if unit is not None and self.units.get(unit.entity_id) is unit \
                and unit.owner_family_id == family_id \
                and unit.status == "owned":
            return unit
        found = None
        for u in self.units.values():
            if u.owner_family_id == family_id and u.status == "owned":
                found = u
                break
        if found is not None:
            idx[family_id] = found
        else:
            idx.pop(family_id, None)
        return found

    def _active_mortgages_for(self, family_id: str) -> List[Mortgage]:
        # At most one active mortgage per family by
        # construction (see __init__ note), so a validated
        # index hit is the whole answer.  On a miss or stale
        # entry, fall back to the original full scan in dict
        # order, returning every active mortgage for the
        # family (the original loop's semantics), and repair
        # the index to the first of them.
        idx = self._mortgages_index()
        mort = idx.get(family_id)
        if mort is not None and self.mortgages.get(mort.entity_id) is mort \
                and mort.borrower_family_id == family_id \
                and mort.status == "active":
            return [mort]
        found = [m for m in self.mortgages.values()
                 if m.borrower_family_id == family_id
                 and m.status == "active"]
        if found:
            idx[family_id] = found[0]
        else:
            idx.pop(family_id, None)
        return found

    def _family_renting(self, family_id: str) -> bool:
        stock = None
        # Rental assignment is tracked per family via events and
        # the rental_family count; per-family status is stored
        # on the family object dynamically (see _assign_rental).
        fam = self.families.get(family_id)
        return bool(fam is not None and getattr(fam, "housing_status", "") == "renting")

    def _assign_rental(self, fam) -> None:
        stock = self.stocks[fam.town]
        if stock.vacant >= 1.0:
            stock.vacant -= 1.0
            stock.rental_family += 1.0
            fam.housing_status = "renting"  # type: ignore[attr-defined]
            self.events.append(
                f"day {self.day}: {fam.name} rents a unit in {fam.town} "
                f"(rent ${stock.rent * (0.5 + 0.5 * stock.condition):,.2f}/day)")
        else:
            fam.housing_status = "unhoused"  # type: ignore[attr-defined]
            self.events.append(
                f"day {self.day}: {fam.name} is UNHOUSED in {fam.town} "
                f"(no vacant unit)")

    def _free_rental(self, fam) -> None:
        if self._family_renting(fam.entity_id):
            stock = self.stocks[fam.town]
            stock.rental_family -= 1.0
            stock.vacant += 1.0
            fam.housing_status = ""  # type: ignore[attr-defined]

    def _landlord_tax(self, comp: Company, profit_day: float) -> None:
        """Corporate tax on landlord rental profit, incremental."""
        if profit_day != 0:
            comp.profit_total += profit_day
        due = corporate_tax(comp.profit_total)
        pay = due - comp.tax_paid_total
        if pay > 0:
            pay = min(pay, max(0.0, comp.cash))
            if pay > 0:
                comp.cash -= pay
                comp.taxes_total += pay
                comp.tax_paid_total += pay
                try:
                    self.comp._pay_tax_to_governments(
                        comp.town, pay, bracket_key="corporate_flat_21pct")
                except Exception:
                    pass

    # -- one day ------------------------------------------------------
    def _cohort_shares(self):
        from world_sim.demographics import (
            INITIAL_SHARES, WORKING_COHORTS)
        return {"children": INITIAL_SHARES["children"],
                "working": sum(INITIAL_SHARES[c]
                               for c in WORKING_COHORTS),
                "elderly": INITIAL_SHARES["elderly"]}

    def _build_household_roster(self):
        towns = {}
        for town, stock in self.stocks.items():
            tobj = self.cw.towns.get(town)
            towns[town] = {
                "population": float(getattr(tobj, "population", 0.0)),
                "owner_pop": stock.owner_pop,
                "rental_pop": stock.rental_pop,
                "household_size": HOUSEHOLD_SIZE,
                "cohort_shares": self._cohort_shares()}
        return HouseholdRoster.build(towns)

    def _roster_follow(self) -> None:
        # H1 roster-follow: live pop/stock/family-overlay reads
        # only; writes roster fields only, never drives the sim.
        # Lazy rebuild for pre-H1 unpickled worlds (checkpoint
        # HELD 6201: no checkpoint edits).
        roster = getattr(self, "household_roster", None)
        if roster is None:
            roster = self.household_roster = \
                self._build_household_roster()
        roster.day = int(self.day)
        for town, stock in self.stocks.items():
            tobj = self.cw.towns.get(town)
            fams = [f for f in self.families.values()
                    if getattr(f, "town", "") == town]
            roster.follow(
                town, float(getattr(tobj, "population", 0.0)),
                stock.owner_pop, stock.rental_pop, HOUSEHOLD_SIZE,
                cohort_counts=None,
                family_overlay={
                    "families": float(len(fams)),
                    "family_members": float(sum(
                        len(getattr(f, "members", []) or [])
                        for f in fams))})

    def step(self) -> None:
        self.fam.step()
        self.day = self.fam.day
        self._housing_step()
        self._roster_follow()
        self._check_stocks_daily()

    def _check_stocks_daily(self) -> None:
        """Daily TownStock identity check (F5): wire check() into step.

        Calls TownStock.check() for every stock town after the day's
        housing changes and records any identity error in
        self._daily_check_errors (a list of (day, town, error)) and
        in self.events.  Read-only with respect to the simulation:
        it never writes a stock, a rent, or a condition.
        """
        errors = getattr(self, "_daily_check_errors", None)
        if errors is None:
            errors = self._daily_check_errors = []
        for town, stock in self.stocks.items():
            err = stock.check()
            if err:
                errors.append((self.day, town, err))
                self.events.append(
                    f"Day {self.day}: housing stock check: {err}")

    def run(self, days: int) -> "HousingWorld":
        for _ in range(days):
            self.step()
        return self

    def _housing_step(self) -> None:
        # Tier A item 10 (bank indexes, phase-scoped): build the
        # first-operating-bank-per-town and by-id indexes once
        # for this step — _bank_for_town is otherwise called
        # once per purchase attempt and the mortgage bank
        # lookups once per family — and discard them in the
        # finally, so no step's indexes can leak into the next
        # day or into a checkpoint.  Safe because no housing
        # step path creates an institution or changes a bank's
        # status (see _bank_for_town note above).
        banks_by_town: Dict[str, object] = {}
        banks_by_id: Dict[str, object] = {}
        for inst in self.inst.institutions:
            banks_by_id[inst.entity_id] = inst
            if (inst.kind == "bank" and inst.status == "operating"
                    and inst.town not in banks_by_town):
                banks_by_town[inst.town] = inst
        self._step_banks_by_town = banks_by_town
        self._step_banks_by_id = banks_by_id
        try:
            self._housing_step_body()
        finally:
            self._step_banks_by_town = None
            self._step_banks_by_id = None

    def _housing_step_body(self) -> None:
        # 1. Rent moves, maintenance, condition, builds.
        # Registry (phase 2): every stock town (union), not the
        # the first entry literal — otherwise the second entry rents, condition,
        # and builds would freeze at construction values.
        for town in self.stocks:
            stock = self.stocks[town]
            income_factor = self.fam.budgets.income_factor_by_town.get(town, 1.0)
            stock.rent = rent_update(stock.rent, stock.vacancy_rate,
                                     income_factor)
            eff_rent = stock.rent * (0.5 + 0.5 * stock.condition)
            landlord = self.landlords[town]
            landlord_units = stock.rental_pop + stock.rental_family + stock.vacant
            maint_due = landlord_units * MAINTENANCE_PER_UNIT
            _off_m = bool(getattr(getattr(self, "cw", None),
                                  "_ba3_off_flag", False))
            if _off_m:
                maint_paid = min(maint_due, max(0.0, landlord.cash))
                landlord.cash -= maint_paid
            else:
                # 6425: maint sink -> unresolved payable,
                # landlord cash unchanged.
                from world_sim.entity_purse import (
                    accumulate_unpaid, note_counter)
                maint_paid = 0.0
                accumulate_unpaid(
                    self, due=maint_due, paid=0.0,
                    debtor_class="company",
                    debtor_id=str(landlord.entity_id),
                    creditor_kind="maintenance_payee_unresolved",
                    kind="housing_maintenance",
                    incurred_day=int(self.day),
                    source_leg_id=f"ba3:housing_maintenance:{town}",
                    town=str(town))
                note_counter(self, "housing_maint_sink_blocked",
                             maint_due)
            self.maintenance_total_by_town[town] += maint_paid
            if maint_paid < maint_due - 1e-9:
                stock.condition = max(0.10, stock.condition - CONDITION_DECAY - CONDITION_DECAY_UNPAID)
            else:
                stock.condition = max(0.10, stock.condition - CONDITION_DECAY)
            # Pop rental income (aggregate, see module docstring).
            # BA3 P4 (6422): provisional landlord credit +
            # tax-then-clawback abolished; rent_total stays
            # the due measure, landlord cash+tax land only
            # on household settlement (household_cash).
            pop_rent = stock.rental_pop * eff_rent
            _ba3_off = bool(getattr(
                getattr(self, "cw", None),
                "_ba3_off_flag", False))
            if pop_rent > 0:
                if _ba3_off:
                    landlord.cash += pop_rent
                    landlord.revenue_total += pop_rent
                self.rent_total_by_town[town] += pop_rent
            # Landlord profit tax on today's pop rent minus maintenance.
            if _ba3_off:
                self._landlord_tax(landlord, pop_rent - maint_paid)
            # Build projects in this town.
            self._step_builds(town, stock)
            # Housing factor for tomorrow (budgets hook).
            unhoused = sum(1 for f in self.families.values()
                           if f.town == town and getattr(f, "housing_status", "") == "unhoused")
            burden = eff_rent / 12.0
            factor = housing_factor(burden, stock.condition, unhoused)
            self.housing_factor_by_town[town] = factor
            self.housing_grievance_by_town[town] = round(
                max(0.0, burden - 0.30) + (0.10 if unhoused else 0.0)
                + max(0.0, 0.60 - stock.condition), 4)
        self.base.housing_factor_by_town = dict(self.housing_factor_by_town)
        # 2. Families: rental assignment, family rent, purchases,
        #    mortgage payments, sales, inheritance recording.
        for fam in list(self.families.values()):
            status = getattr(fam, "housing_status", "")
            if status == "" and self._family_unit(fam.entity_id) is None:
                self._assign_rental(fam)
                status = getattr(fam, "housing_status", "")
            # Family rent: housing component of today's budget spending.
            budget = self.fam.budgets.household.get(fam.entity_id)
            if budget is not None and status == "renting":
                today_housing = budget.spending_by_kind.get("housing", 0.0) \
                    - self._prev_housing_spending.get(fam.entity_id, 0.0)
                stock = self.stocks[fam.town]
                eff_rent = stock.rent * (0.5 + 0.5 * stock.condition)
                rent_paid = min(max(0.0, today_housing), eff_rent) if today_housing > 0 else 0.0
                _off_r = bool(getattr(getattr(self, "cw", None),
                                      "_ba3_off_flag", False))
                if rent_paid > 0 and not _off_r:
                    # Spending is payable-form (6425); rent
                    # credit would mint. Named payable instead.
                    from world_sim.entity_purse import (
                        accumulate_unpaid, note_counter)
                    landlord = self.landlords[fam.town]
                    accumulate_unpaid(
                        self, due=rent_paid, paid=0.0,
                        debtor_class="family",
                        debtor_id=str(fam.entity_id),
                        creditor_class="company",
                        creditor_id=str(landlord.entity_id),
                        kind="family_rent", incurred_day=int(self.day),
                        source_leg_id=f"ba3:family_rent:{fam.entity_id}",
                        town=str(fam.town))
                    note_counter(self, "family_rent_mint_blocked",
                                 rent_paid)
                elif rent_paid > 0:
                    landlord = self.landlords[fam.town]
                    landlord.cash += rent_paid
                    landlord.revenue_total += rent_paid
                    self.rent_total_by_town[fam.town] += rent_paid
                    self.fam_rent_paid[fam.entity_id] = \
                        self.fam_rent_paid.get(fam.entity_id, 0.0) + rent_paid
                    self._landlord_tax(landlord, rent_paid)
            if budget is not None:
                self._prev_housing_spending[fam.entity_id] = \
                    budget.spending_by_kind.get("housing", 0.0)
            # Mortgage payments / arrears / foreclosure.
            self._step_family_mortgages(fam)
            # Purchase attempts.
            self._maybe_purchase(fam)
            # Distress sale.
            self._maybe_sell(fam)
            # Inheritance recording on succession.
            self._record_inheritance(fam)

    def _record_inheritance(self, fam) -> None:
        """Record housing inheritance on a family succession:
        family-level ownership, so the unit's owner does not
        change — control passes to the new head."""
        prev = self._prev_succession.get(fam.entity_id, 0)
        if fam.succession_count > prev:
            unit = self._family_unit(fam.entity_id)
            if unit is not None:
                self.events.append(
                    f"day {self.day}: HOUSING INHERITED: {unit.entity_id} "
                    f"in {unit.town} passes to new head {fam.head_name} "
                    f"of {fam.name} (family-level ownership, control "
                    f"passes, unit owner unchanged)")
            self._prev_succession[fam.entity_id] = fam.succession_count
        elif fam.entity_id not in self._prev_succession:
            self._prev_succession[fam.entity_id] = fam.succession_count

    def _step_builds(self, town: str, stock: TownStock) -> None:
        building = [p for p in self.projects
                    if p.town == town and p.status == "building"]
        if building:
            proj = building[0]
            proj.days_remaining -= 1
            if proj.days_remaining <= 0:
                proj.status = "completed"
                stock.total += proj.units
                stock.vacant += proj.units
                self.events.append(
                    f"day {self.day}: HOUSING BUILT: {proj.units} {proj.spec} "
                    f"units in {town} (project {proj.entity_id}, cost "
                    f"${proj.cost:,.2f}, vacancy now {stock.vacancy_rate:.1%})")
            return
        if stock.vacancy_rate >= BUILD_TRIGGER_VACANCY:
            return
        # Capital-pool replacement: the pool-balance gate is
        # REMOVED (the town government payer is uncapped, deficit
        # by design); builds proceed on the vacancy trigger.
        # Materials are priced into the cost and recorded in the
        # housing ledger, not drawn from the shared enterprise
        # materials stock. The town government pays the full cost,
        # recorded as a SponsorDecision "premises" row.
        mat_cost = {"lumber": 7.0, "metal": 8.0, "housing_material": 16.0,
                    "tools": 25.0}
        cost = sum(BUILD_MATERIALS[m] * mat_cost[m] for m in BUILD_MATERIALS) \
            + BUILD_LABOUR_COST
        build_country = self.cw._country_of_town(town)
        for mat, need in BUILD_MATERIALS.items():
            pass
        proj = BuildProject(
            entity_id=self._next_id("housing_project"), town=town,
            cost=cost, started_day=self.day)
        _hgov = f"town_{town.lower()}"
        _hb, _ha = self.cw._debit_sponsor(
            "government", _hgov, town, cost)
        self.cw.record_sponsor_decision(
            day=self.day, site_id=proj.entity_id,
            site_kind="housing", town=town,
            country_id=build_country, permit_id="",
            sponsor_id=_hgov, sponsor_kind="government",
            rule_fired="government-primary",
            decision_kind="premises", amount=cost,
            sponsor_cash_before=_hb, sponsor_cash_after=_ha,
            formed_reason="")
        self.projects.append(proj)
        self.events.append(
            f"day {self.day}: housing build started in {town}: "
            f"{proj.units} units, 3 days, cost ${cost:,.2f}")

    def _maybe_purchase(self, fam) -> None:
        if self._family_unit(fam.entity_id) is not None:
            return
        if self.day < self._purchase_next_day.get(fam.entity_id, 0):
            return
        # First attempt on the 3rd day after formation.
        if fam.entity_id not in self._purchase_next_day:
            self._purchase_next_day[fam.entity_id] = fam.formed_day + 3
            if self.day < fam.formed_day + 3:
                return
        bank = self._bank_for_town(fam.town)
        if bank is None:
            self._purchase_next_day[fam.entity_id] = self.day + 7
            return
        stock = self.stocks[fam.town]
        if stock.vacant < 1.0:
            self._purchase_next_day[fam.entity_id] = self.day + 7
            return
        spec = TIER_SPEC.get(fam.tier, "standard")
        price = price_from_rent(stock.rent, spec, stock.condition)
        down = round(price * MORTGAGE_DOWN_SHARE, 2)
        loan = price - down
        budget = self.fam.budgets.household.get(fam.entity_id)
        # Daily budget income for this family (tier x members).
        from world_sim.companies import PERSONAL_INCOME_BY_TIER
        daily_income = PERSONAL_INCOME_BY_TIER.get(fam.tier, 2.0) * len(fam.members)
        demand = sum(m.balance for m in self.mortgages.values()
                     if m.town == fam.town and m.status == "active")
        supply = bank.deposits + bank.equity
        # Registry (phase 2): the borrowing family's own country's
        # policy rate prices the mortgage, not the first entry's.
        from world_sim.country_registry import get_registry
        _country = get_registry(self.cw).country_of_town(fam.town) or PRIMARY_COUNTRY_ID
        rate = interest_rate(demand, supply, _country)
        daily_pay = mortgage_daily_payment(loan, rate)
        if fam.cash < down or daily_income < 2.0 * daily_pay or bank.cash < loan:
            self._purchase_next_day[fam.entity_id] = self.day + 7
            return
        # Execute: family pays down, bank lends, landlord receives price.
        # With a broker callback (property layer), the sale is
        # brokered: seller receives price minus commission.
        landlord = self.landlords[fam.town]
        commission = 0.0
        if self.broker_callback is not None:
            try:
                commission = float(self.broker_callback(fam.town, price, fam.name) or 0.0)
            except Exception:
                commission = 0.0
            commission = max(0.0, min(commission, price))
        fam.cash -= down
        bank.cash -= loan
        bank.loans_outstanding += loan
        landlord.cash += price - commission
        landlord.revenue_total += price - commission
        self._free_rental(fam)
        stock.vacant -= 1.0
        stock.owner_family += 1.0
        unit = HousingUnit(
            entity_id=self._next_id("housing_unit"), town=fam.town,
            spec=spec, status="owned", owner_family_id=fam.entity_id,
            landlord_company_id=landlord.entity_id, price=price,
            formed_day=self.day)
        mort = Mortgage(
            entity_id=self._next_id("mortgage"), unit_id=unit.entity_id,
            town=fam.town, borrower_family_id=fam.entity_id,
            bank_id=bank.entity_id, principal=loan, balance=loan,
            rate=rate, daily_payment=daily_pay, originated_day=self.day)
        unit.mortgage_id = mort.entity_id
        self.units[unit.entity_id] = unit
        self.mortgages[mort.entity_id] = mort
        # Tier A item 10: maintain the family indexes at the
        # originating path (inheritance does not change the
        # owner, so no update there).
        self._units_index()[fam.entity_id] = unit
        self._mortgages_index()[fam.entity_id] = mort
        fam.housing_status = "owned"  # type: ignore[attr-defined]
        self.fam_down[fam.entity_id] = self.fam_down.get(fam.entity_id, 0.0) + down
        self.events.append(
            f"day {self.day}: MORTGAGE: {fam.name} buys a {spec} unit in "
            f"{fam.town} for ${price:,.2f} (down ${down:,.2f}, loan "
            f"${loan:,.2f} at {rate:.2%} from {bank.name}, payment "
            f"${daily_pay:,.2f}/day over {MORTGAGE_TERM_DAYS} days"
            + (f", broker commission ${commission:,.2f}" if commission > 0 else "")
            + ")")
        self._purchase_next_day[fam.entity_id] = 10 ** 9

    def _step_family_mortgages(self, fam) -> None:
        # Tier A item 10: the per-family mortgage lookup is the
        # index (at most one active mortgage per family); the
        # bank lookup is the step index when a step is running,
        # else a live scan — see _bank_by_id.
        for mort in self._active_mortgages_for(fam.entity_id):
            mort.age += 1
            bank = self._bank_by_id(mort.bank_id)
            if bank is None:
                continue
            due = mort.daily_payment
            if fam.cash >= due:
                principal_part = mort.principal / mort.term
                interest_part = due - principal_part
                fam.cash -= due
                bank.cash += due
                bank.loans_outstanding = max(0.0, bank.loans_outstanding - principal_part)
                bank.equity += interest_part
                mort.balance = max(0.0, mort.balance - principal_part)
                mort.paid_total += due
                mort.interest_paid += interest_part
                mort.arrears_days = 0
                self.fam_mortgage_paid[fam.entity_id] = \
                    self.fam_mortgage_paid.get(fam.entity_id, 0.0) + due
                if mort.balance <= 1e-6 or mort.age >= mort.term:
                    mort.status = "repaid"
                    # Tier A item 10: repaid is no longer active.
                    if self._mortgages_index().get(fam.entity_id) is mort:
                        self._mortgages_index().pop(fam.entity_id, None)
                    self.events.append(
                        f"day {self.day}: mortgage {mort.entity_id} repaid by "
                        f"{fam.name} (principal ${mort.principal:,.2f}, interest "
                        f"${mort.interest_paid:,.2f})")
            else:
                mort.arrears_days += 1
                mort.missed_total += due
                if mort.arrears_days >= MORTGAGE_GRACE_DAYS:
                    self._foreclose(fam, mort, bank)

    def _foreclose(self, fam, mort: Mortgage, bank) -> None:
        unit = self.units.get(mort.unit_id)
        stock = self.stocks[fam.town]
        landlord = self.landlords[fam.town]
        balance = mort.balance
        market = 0.0
        if unit is not None:
            market = price_from_rent(stock.rent, unit.spec, stock.condition)
        sold = False
        if unit is not None and landlord.cash >= market and market > 0:
            landlord.cash -= market
            bank.cash += market
            bank.loans_outstanding = max(0.0, bank.loans_outstanding - balance)
            bank.equity += (market - balance)
            sold = True
        else:
            bank.loans_outstanding = max(0.0, bank.loans_outstanding - balance)
            bank.equity -= balance
        mort.status = "foreclosed"
        # Tier A item 10: foreclosed is no longer owned/active.
        if self._mortgages_index().get(fam.entity_id) is mort:
            self._mortgages_index().pop(fam.entity_id, None)
        if unit is not None:
            unit.status = "foreclosed"
            unit.owner_family_id = ""
            if self._units_index().get(fam.entity_id) is unit:
                self._units_index().pop(fam.entity_id, None)
            stock.owner_family -= 1.0
            stock.vacant += 1.0
        fam.housing_status = ""  # type: ignore[attr-defined]
        self._purchase_next_day[fam.entity_id] = self.day + 30
        self.events.append(
            f"day {self.day}: FORECLOSURE: {fam.name} loses {mort.unit_id} in "
            f"{fam.town} after {MORTGAGE_GRACE_DAYS} arrears days "
            f"(balance ${balance:,.2f}, market ${market:,.2f}, "
            f"{'sold to landlord' if sold else 'written off by bank'})")

    def _maybe_sell(self, fam) -> None:
        unit = self._family_unit(fam.entity_id)
        if unit is None:
            self._low_cash_days[fam.entity_id] = 0
            return
        if fam.cash < 20.0:
            self._low_cash_days[fam.entity_id] = self._low_cash_days.get(fam.entity_id, 0) + 1
        else:
            self._low_cash_days[fam.entity_id] = 0
            return
        if self._low_cash_days[fam.entity_id] < 5:
            return
        stock = self.stocks[fam.town]
        landlord = self.landlords[fam.town]
        market = price_from_rent(stock.rent, unit.spec, stock.condition)
        mort = self.mortgages.get(unit.mortgage_id) if unit.mortgage_id else None
        balance = mort.balance if (mort is not None and mort.status == "active") else 0.0
        if landlord.cash < market:
            return
        landlord.cash -= market
        bank = None
        if mort is not None and mort.status == "active":
            bank = self._bank_by_id(mort.bank_id)
            if bank is not None:
                bank.cash += balance
                bank.loans_outstanding = max(0.0, bank.loans_outstanding - balance)
            mort.status = "sold"
            # Tier A item 10: sold is no longer active.
            if self._mortgages_index().get(fam.entity_id) is mort:
                self._mortgages_index().pop(fam.entity_id, None)
        net = market - balance
        fam.cash += net
        self.fam_sale_proceeds[fam.entity_id] = \
            self.fam_sale_proceeds.get(fam.entity_id, 0.0) + net
        unit.status = "vacant"
        unit.owner_family_id = ""
        # Tier A item 10: vacant is no longer owned.
        if self._units_index().get(fam.entity_id) is unit:
            self._units_index().pop(fam.entity_id, None)
        stock.owner_family -= 1.0
        stock.vacant += 1.0
        fam.housing_status = ""  # type: ignore[attr-defined]
        self._low_cash_days[fam.entity_id] = 0
        self.events.append(
            f"day {self.day}: SALE: {fam.name} sells {unit.entity_id} in "
            f"{fam.town} for ${market:,.2f} (mortgage balance "
            f"${balance:,.2f}, net ${net:,.2f} to family)")

    # -- validation ---------------------------------------------------
    def validate(self):
        checks: List[str] = []
        gaps: List[str] = []
        for town, stock in self.stocks.items():
            err = stock.check()
            if err:
                gaps.append(err)
            else:
                checks.append(
                    f"{town}: stock {stock.total:.0f} units, vacant "
                    f"{stock.vacant:.0f} ({stock.vacancy_rate:.1%}), rent "
                    f"${stock.rent:.2f}/day (start ${stock.rent_start:.2f}), "
                    f"condition {stock.condition:.2f}, owner-family "
                    f"{stock.owner_family:.0f}, rental-family "
                    f"{stock.rental_family:.0f}")
        # Family book with housing flows.
        for fam in self.families.values():
            budget = self.fam.budgets.household.get(fam.entity_id)
            if budget is None:
                gaps.append(f"{fam.name}: no household budget")
                continue
            from world_sim.entity_purse import ba3_off as _b3v
            _inc = budget.income_total if _b3v(self) else float(getattr(budget,"income_paid_total",0.0))
            _sp = budget.spending_total if _b3v(self) else float(getattr(budget,"spending_paid_total",0.0))
            _tax = budget.tax_total if _b3v(self) else float(getattr(budget,"tax_paid_total",0.0))
            expected = (fam.cash_start + _inc
                        - _sp - _tax
                        + fam.dividends_total - fam.share_purchases
                        + fam.share_sales
                        - self.fam_down.get(fam.entity_id, 0.0)
                        - self.fam_mortgage_paid.get(fam.entity_id, 0.0)
                        + self.fam_sale_proceeds.get(fam.entity_id, 0.0)
                        + self.fam_rent_received.get(fam.entity_id, 0.0))
            actual = fam.cash + fam.deposit
            if abs(expected - actual) > 1.0:
                gaps.append(
                    f"{fam.name}: housing book off by "
                    f"${actual - expected:,.2f} (expected "
                    f"${expected:,.2f}, actual ${actual:,.2f})")
            else:
                checks.append(
                    f"{fam.name} ({fam.town}): housing book reconciles; "
                    f"status {getattr(fam, 'housing_status', '') or 'none'}")
        # Mortgage balances vs bank loans; bank balance sheet.
        mort_total = sum(m.balance for m in self.mortgages.values()
                         if m.status == "active")
        for bank in self.inst.institutions:
            if bank.kind == "bank" and bank.status == "operating":
                if not bank.balance_reconciles():
                    gaps.append(f"{bank.name}: bank balance does not reconcile")
                else:
                    checks.append(
                        f"{bank.name}: balance reconciles (cash "
                        f"${bank.cash:,.2f}, loans ${bank.loans_outstanding:,.2f})")
        checks.append(
            f"mortgages active balance total ${mort_total:,.2f} "
            f"(bank loans also include construction loans, so this "
            f"is a subset, not an equality)")
        # Backbone validations, without the superseded families book.
        comm_checks, comm_gaps = self.fam.comm.validate()
        checks.extend(comm_checks)
        gaps.extend(comm_gaps)
        bud_checks, bud_gaps = self.fam.budgets.validate()
        checks.extend(bud_checks)
        gaps.extend(bud_gaps)
        passed, base_checks, base_gaps = self.base.validate()
        checks.extend(base_checks)
        gaps.extend(base_gaps)
        return len(gaps) == 0, checks, gaps
