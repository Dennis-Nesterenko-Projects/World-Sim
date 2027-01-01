"""Companies, corporations, bracket taxes, and utilities for World-Sim.

BACKGROUND (why this layer exists)
----------------------------------
Before this module, companies existed only in fragments: lantern
supply-chain nodes had Company cash, service businesses had business
cash, grid generators/distributors had operating cash, and banks had
cash/deposits/loans -- but construction enterprises had NO individual
cash account.  They shared one construction-capital pool, and court
fines/damages ($51,068 in the courts run) were paid largely from that
pool, draining every enterprise at once: the courts run ended with
29 operations and capital $1,753, against 157 operations and $43,747
in the services run.  This module is the fix, not a decoration layer.

DESIGN (all documented, all reconciled)
---------------------------------------
* Every operating enterprise gets a Company with its OWN cash:
  construction operations, service businesses, lantern node companies,
  generators, and distributors, plus utility and waste-hauling
  companies created by this layer.
* Construction funding is by NAMED SPONSOR, not a pool
  (capital-pool replacement): every construction site is funded
  by a registry Company (cash-gated at the full capital cost) or
  a government treasury (uncapped, deficit by design), picked by
  rule at site creation and recorded in
  ConstructionWorld.sponsor_decisions (one row per event; see
  construction.py SponsorDecision). The construction-capital pool
  is deleted: no seed, no per-country balance, no
  investment-transfer channel. Operating margins go to the
  operating company's cash (the construction earnings booking
  lands there directly); the margin on sold units is retained by
  the country government treasury (the pool's successor as
  construction funder), never double-paid to the company. Seeds
  and premises are paid by their ruled sponsor (town government
  for warehouse/store/utility/hauler/telecom seeds; the
  company's own cash for warehouse/store premises) and recorded
  as SponsorDecision rows.
* Court payments come from the defendant's company/corporation cash
  first (hook in world_sim/courts.py _account/_pay, active only when
  CompaniesWorld sets courts.company_registry).  A party with no
  tracked cash account (pop group, "Offender -- <town>", applicant
  group) pays $0 -- assessed but unpaid -- never from shared capital.
  Payments to untracked payees are recorded as unpaid, not
  created (courts _pay, "none" branch).
* CORPORATION vs COMPANY, per US law: a company is the generic
  business entity (including unincorporated / LLC-like entities,
  documented as such); a corporation is an incorporated, legally
  separate entity, owned by shareholders, with limited liability,
  board management, and perpetual existence.  Corporations form
  by merger (2+ companies, same town/sector, thresholds) or by
  single-company incorporation (a standalone company meeting
  listing thresholds incorporates into a new corporation); they
  are the normal listing entities on the exchange, and a
  standalone company must incorporate before listing -- no
  exception is used in this build.
* COMPANY BUDGETS (Dennis: budgets = all three -- household/family,
  company, government budget planning; THIS build does company
  budgets only): every company/corporation has a documented
  daily budget plan (planned revenue, wages, maintenance, tax,
  investment) against which actual daily averages are reported,
  with variance, in Companies.md.  Household/family budgets and
  full government budget planning are next-milestone work (with
  families/dynasties) and are NOT built here.
* UTILITIES, public-leaning by default: utilities are town
  government-owned or government-chartered (town government funds
  their premises, they operate as public service companies).
  A government policy change via faction influence (NOT voting)
  can convert a utility to private operation (billing price
  x1.20, reported as private); corruption as a mechanism is NOT
  modelled -- the privatisation trigger is faction influence +
  low town trust as a policy-pressure factor, and a full
  corruption model is next-milestone work.

TAXES WITH BRACKETS (replaces the flat 11% for company taxation)
---------------------------------------------------------------
The old system was flat 11% only: country 5% + state 3% + county 2%
+ town 1% on construction margins and service revenue, deducted from
construction capital / business cash, plus $200 per routed permit
approval; no brackets, no progressive rates.

(a) Company/corporation income tax -- FLAT 21% on cumulative
profit (revenue minus wages, maintenance, interest, fines, as
tracked per company).  Current US federal corporate tax is a
flat 21% rate, NOT a graduated schedule, so this build does NOT
claim a graduated corporate bracket exists in current US federal
law.  The 21% is used as the combined-rate benchmark, split
across levels by the simulation's 5/3/2/1 sharing rule (see
below) -- that split is NOT a claim that US federal + state +
local combined rates equal exactly 21% in any particular state.
Tax due on cumulative profit is computed each day and only the
increment over tax already paid is levied that day.
(b) Personal/wage income tax -- graduated brackets, US-inspired,
on income by CLASS TIER, in the two-layer amendment (corporate
tax flat 21%; personal tax graduated via tier incomes): wages
are $2/worker/day in the backbone, so a per-person income bracket
on the backbone wage alone would put every worker in the same
bracket and be useless. Tier daily incomes are the personal-tax
input (household budgets exist in budgets.py but do not supply
per-person wage data): low $2/day, medium $4/day, high $10/day,
elite $30/day.  Annualised (x365) and taxed by a simplified
US-inspired graduated schedule -- first $1,000 at 10%,
$1,000-$3,000 at 12%, $3,000-$10,000 at 22%, above $10,000 at 24%
-- which is NOT current US federal law in full (more brackets,
deductions, and state schedules exist in reality).  Effective
daily tax per worker: low $0.20, medium ~$0.43, high ~$1.32,
elite ~$5.78 (from the bracket calculation, not flat tier rates).
The tax is withheld by the employer company, using the town's
tier mix (from the trades class tiers) as the weight, and paid
to governments.  This is documented as a proxy, not as
individual household taxation.

Split across government levels: bracket-tax revenue (both systems)
is split country/state/county/town in the SAME 5/3/2/1 ratio as the
old flat tax (shares 5/11, 3/11, 2/11, 1/11 of the bracket total).
Budgets reconcile exactly: the backbone's flat tax for the day is
reversed out of government revenue/treasuries and back into
investment capital before the bracket tax is levied from company
cash, so no company pays both the flat and the bracket tax, and no
government receives both.  The $200 routed-permit fee is unchanged
(it is a fee, not a profit tax).

UTILITIES (water, sewage, garbage -- plus waste hauling, separate)
----------------------------------------------------------------
Electricity was the only utility: generators, lines, distributors,
wholesale $4 / retail $6.  Water was only a town water_supply number
gating hydro formation; sewage and garbage did not exist at all.
Each utility here is a Company with its own cash (billing revenue
minus wages/maintenance), staff from the town labour pool, and a
simplified premises build (3 days, lumber 6 / metal 3 / housing 6,
$200 paid by the town government for municipal utilities -- public
works, like academia -- not by investment capital).  Within-town
pipe/network detail is NOT modelled, as with within-town grid
distribution; that simplification is stated plainly.

* WATER: per town.  Demand = population x 0.01 + enterprises x 1.0
  units/day.  Capacity = staff x 30 units/day.  Price $0.50/unit
  delivered.  Shortfall factor = 0.5 + 0.5 x delivered/demand,
  applied the NEXT day through the construction grid hook
  (water_factor_by_town multiplies the grid power factor), so a
  water shortfall genuinely slows production.  The 0.5 floor is
  justified the same way as the grid floor: a town never loses
  ALL production to a utility shortfall, it runs degraded.
* SEWAGE: per town.  Wastewater = population x 0.008 + enterprises
  x 0.5 units/day.  Capacity = staff x 20.  Price $0.40/unit treated.
  Untreated sewage raises next-day health-service demand via the
  services hook: multiplier = 1 + 0.5 x shortfall share, and adds
  to a tracked utility-grievance overlay for the town.
* GARBAGE (municipal): per town.  Waste = population x 0.005 +
  enterprises x 0.3 units/day.  Capacity = staff x 15.  Price
  $0.50/unit collected (raised from $0.30: at $0.30 a small-town
  garbage utility's revenue did not cover wages + maintenance
  and it closed every time).  Uncollected waste raises the town's
  utility-grievance overlay and, when shortfall share > 0.50,
  lowers authority trust by 0.005/day (a real permit effect).
* Utility billing revenue is a documented production margin (a
  service produced and paid for by customers whose income is
  outside the tracked cash system, exactly as service-business
  revenue is treated), NOT a transfer from a tracked account --
  because household budgets do not exist yet.  Wages and
  maintenance are paid out of it.  A utility whose cash is
  negative for 5 consecutive days closes: staff are released to
  the labour pool, delivered goes to 0, and shortfall effects
  follow.  In the run this is a failure mode, not a script.

WASTE HAULING, GENERALISED (not a "junk" type)
----------------------------------------------
There was NO demolition, NO refuse/debris generation, and NO
waste hauling anywhere before this module: closures only
salvaged half the tool stock and displaced workers.  Dennis's
junk-hauling example was an instance of a general principle --
ANY by-product waste stream creates hauling demand -- not a
junk-only business type, and this layer implements the general
mechanism.  Construction/demolition refuse is one stream among
those modelled, reported by stream, not a special category.
Municipal garbage collection remains a separate public utility
(see above); only its uncollected overflow enters hauling demand.

Streams modelled (all through the same hauling-demand mechanism,
same threshold, same $2/unit price, same disposal destination):
  construction ....... sites generate refuse while building at
                       0.50 x materials consumed that day
                       (materials-delivered delta, per site)
  demolition ......... a closure/demolition generates debris at
                       closure of 2.0 x capacity (a documented
                       proxy for built materials; tools already
                       salvaged separately are NOT double-counted)
  industrial ......... every operating enterprise generates
                       0.2 units/day of generic by-product waste
                       (offcuts, slag, packaging -- a rate, not
                       a preset product list) in its town
  household_overflow . household waste the municipal garbage
                       utility did not collect (its shortfall);
                       the garbage utility remains the primary
                       collector, haulers handle overflow
Waste is a stock with a location (per site, per town pool, per
town stream stock), not a number that vanishes.
* Formation: a waste-hauling business forms ONLY when TOTAL
  unmet hauling demand in its town (all streams summed)
  crosses 20 units, plus a 3-day premises build (lumber 2 /
  metal 2, $150 from investment capital as a documented
  investment transfer) and staff (3) from the town labour pool.
  A second hauler forms at 50 units.  It is a private market
  business (a Company with its own cash), capacity = staff x 5
  units/day, price $2/unit hauled.  Payer: the construction
  site's investment capital for site/site-pool refuse, the town
  government for demolition, industrial, and household-overflow
  refuse -- all real transfers, reconciled.  Hauling priority:
  site refuse first (it blocks construction), then site pool,
  demolition, industrial, household overflow.
* Consequence (binding, not just grievance): a site whose refuse
  stock is >= 5 units stalls the NEXT day (construction hook:
  refuse_blocked_sites), and a town whose demolition-refuse stock
  is >= 100 units blocks all its sites (refuse_blocked_towns).
  Hauled waste goes to a town disposal stock (counted, not
  recycled: recovery rate 0% in this build, so no free materials).
* If no site is refuse-stalled in the run, the stall effect is
  proved in tests and stated plainly -- it is not invented.

GENERALISATION RULE FOR THIS WHOLE BUILD
----------------------------------------
Where Dennis gave an example, this build implements the general
mechanism and uses the example only as a test case: companies
are not a preset list (every enterprise gets one); tax brackets
are a general schedule, not a real country's code; utilities are
a spec table (kind -> demand rates, capacity, price, staff), so
a new utility type is a new spec row, not a code change; tickers
and corporation names are generated, not listed.  A business
type previously audited as "blocked" is treated as blocked UNTIL
its prerequisites exist, not as a standing ban: e.g. bail bonds
was blocked for lack of courts/bail/prisons -- courts now exist,
so bail bonds is no longer blocked by courts, but it is still
unformed because bail and prison prerequisites still do not
exist; insurance, by contrast, forms from live loss sources
(see insurance.md), not from a single loss-history model.
The run summary
says this where it matters, instead of repeating "blocked" as if
it were permanent.

CORPORATIONS AND THE EXCHANGE live in world_sim/exchange.py;
this module owns the company registry, taxes, utilities, and
waste hauling.  Communication/tech trees are NOT built here:
they are recorded as the next milestone after companies (see
MEMORY.md) and are deliberately excluded from this build.

No real LLM call, no voting, no families/dynasties, no god-mode
force/spawn, no rollback, no second country, no hardcoded ethnic
identities, company/corporation names, or ticker lists.  Names are
generated from town + sector + founding enterprise.
"""

from __future__ import annotations
from world_sim.neutral_gen import (
    STATE_ID,
)

import hashlib
import random
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from world_sim.construction import (
    CFacility, CORE_GOODS, _ba1_off, _ba4_off, _successor_off)
from world_sim.courts import JusticeWorld
from world_sim.modules import ModuleBook
from world_sim.services import SERVICE_NEEDS, TOWN_POPULATION, TOWNS
from world_sim.wage_service import published_blended_wage as _wage_for
from world_sim.world_state import town_population

# ---------------------------------------------------------------- taxes
# US-law structure, simplified (see module docstring for the full
# note -- these are NOT a claim of current US federal/state law
# in full, and the corporate rate is NOT a graduated schedule).
#
# CORPORATE income tax: FLAT 21% on cumulative profit.  Current
# US federal corporate tax is a flat 21% rate (not a graduated
# schedule), so this build uses the flat rate as its combined-rate
# benchmark, split across country/state/county/town by the
# simulation's 5/3/2/1 sharing rule.  That split is the
# simulation's intergovernmental sharing, NOT a claim that US
# federal + state + local combined rates equal exactly 21% in any
# particular state.
CORPORATE_TAX_RATE = 0.21

# PERSONAL/wage income tax: graduated brackets, US-inspired.
# Brackets are on ANNUAL income (upper bound of band, rate):
# a simplified US-inspired graduated schedule (10%, 12%, 22%,
# 24%), NOT current US federal law in full (which has more
# brackets, deductions, and state schedules).
PERSONAL_BRACKETS: List[Tuple[float, float]] = [
    (1000.0, 0.10),
    (3000.0, 0.12),
    (10000.0, 0.22),
    (float("inf"), 0.24),
]

# Personal income by class tier (the live personal-tax mechanism
# in the two-layer amendment: corporate tax flat 21%, personal
# tax graduated PERSONAL_BRACKETS applied to tier incomes).
# The backbone wage is $2/day for all workers, so a per-person
# income bracket on the backbone wage alone would put every
# worker in the same bracket and be useless; tier income remains
# the personal-tax input (household budgets exist in budgets.py
# but do not supply per-person wage data).
PERSONAL_INCOME_BY_TIER: Dict[str, float] = {
    "low": 2.0, "medium": 4.0, "high": 10.0, "elite": 30.0,
}

from world_sim.country_registry import FIRST_ENTRY, get_registry
# Government split of bracket-tax revenue, in the old 5/3/2/1 ratio.
# REGISTRY (D8 step 10): views onto the first entry entry, not literals.
GOV_SPLIT = FIRST_ENTRY.gov_split
TOWN_COUNTY = FIRST_ENTRY.town_county
WAGE_PER_DAY = 2.0
# Store opening-seed principal: town government funds this at
# store formation (seed row). H3 FAIL panel 2026-12-25: store
# payroll debits only cash above this principal (inventory
# principal senior to payroll); unpaid accrues junior arrears.
# Existing seed amount named, no new dial. Sunset discharged
# Step 3 FIRMS panel 6284: 6282 form kept, never precedent
# for other kinds (generators get no seed/floor).
STORE_SEED_PRINCIPAL = 1000.0
# Distress grace period for market companies and waste haulers:
# 10 days of negative cash before bankruptcy (utilities keep a
# 5-day failure rule, as documented in their section).  The grace
# exists because a company can be temporarily unprofitable while
# its inputs (food, materials) are short, and recover when supply
# arrives; bankruptcy is for sustained insolvency, not one bad day.
DISTRESS_GRACE_DAYS = 10

# Refuse lane (pool-programme item #4): fee + generation rates +
# thresholds, filed verbatim (O7: never tuned). The literals they
# replace lived inline at the use sites; the constants are the
# single source of truth.
HAULING_FEE_PER_UNIT = 2.0
SITE_REFUSE_RATE = 0.50
DEMOLITION_DEBRIS_RATE = 2.0
INDUSTRIAL_WASTE_RATE = 0.2
HAULER_FORMATION_THRESHOLDS = ((20, 1), (50, 2), (100, 3), (200, 4))
SITE_STALL_THRESHOLD = 5.0
TOWN_BLOCK_THRESHOLD = 100.0
RECYCLING_RECOVERY_RATE = 0.05
REFUSE_STREAMS = ("construction", "demolition", "industrial",
                  "household_overflow")

# Lumber+metal warehouse lane (housing fix-2/fix-3 values carried):
# standing warehouse-owner cash floor, topped up daily from country
# construction capital. $2,000 buys one full 100-unit capacity refill
# at the observed clearing ~$20. A flat per-warehouse floor, not a
# one-time seed and not a buffer target: _step_warehouses tops every
# non-closed warehouse back up to the floor each day, so share-
# purchase / insurance bleed and settlement lag can never strand the
# warehouse with zero buy cash again.
WAREHOUSE_CASH_FLOOR = 2000.0
# Lumber+metal warehouse lane (housing fix-3): one float-fill per
# warehouse for the standing floor. Cumulative top-ups per
# warehouse never exceed the warehouse's realized lumber+metal
# trade surplus (sold - bought, $) plus this float: early the surplus
# is ~0, so top-ups are bounded by the float and site-formation
# capital survives (fix-2 drew $13.5k and lost one lumber
# completion); later the earned surplus raises the cap. The
# $1,000 formation seed is separate and is not counted here.
WAREHOUSE_TRADE_FLOAT = 1000.0


def bracket_tax(annual_income: float) -> float:
    """Total personal tax due on an annual income, by the
    graduated PERSONAL_BRACKETS.  (Kept under the name
    bracket_tax because earlier code and tests use it for the
    personal schedule; corporate tax is corporate_tax(), flat.)"""
    if annual_income <= 0:
        return 0.0
    tax = 0.0
    lower = 0.0
    for upper, rate in PERSONAL_BRACKETS:
        if annual_income <= lower:
            break
        tax += (min(annual_income, upper) - lower) * rate
        lower = upper
    return tax


def corporate_tax(cumulative_profit: float) -> float:
    """Corporate tax due on a cumulative profit: flat 21%."""
    if cumulative_profit <= 0:
        return 0.0
    return CORPORATE_TAX_RATE * cumulative_profit


def personal_daily_tax_per_worker(tier: str) -> float:
    """Daily personal tax for one worker in a tier, from the
    graduated brackets applied to that tier's annualised income
    (daily income x 365), divided back to a daily amount."""
    daily_income = PERSONAL_INCOME_BY_TIER[tier]
    annual = daily_income * 365.0
    return bracket_tax(annual) / 365.0


def personal_tax_rate_for_town(tier_counts: Dict[str, float]) -> float:
    """Weighted personal-tax effective rate for a town's tier mix:
    for each tier, (daily tax per worker / daily income), weighted
    by tier population.  Low tier: $0.20/$2 = 10%; medium:
    ~$0.43/$4 = 10.6%; high: ~$1.32/$10 = 13.2%; elite:
    ~$5.78/$30 = 19.3% (from the graduated brackets)."""
    total = sum(tier_counts.values())
    if total <= 0:
        return 0.0
    weighted = 0.0
    for tier, income in PERSONAL_INCOME_BY_TIER.items():
        share = tier_counts.get(tier, 0.0) / total
        weighted += share * (personal_daily_tax_per_worker(tier) / income)
    return weighted


# ---------------------------------------------------------------- entities

@dataclass
class Company:
    entity_id: str
    name: str
    town: str
    kind: str  # construction | service | lantern | generator |
               # distributor | utility_water | utility_sewage |
               # utility_garbage
    source_id: str = ""  # operation / business / node id, if any
    sector: str = ""
    cash: float = 0.0
    cash_start: float = 0.0
    revenue_total: float = 0.0
    wages_total: float = 0.0
    taxes_total: float = 0.0
    fines_total: float = 0.0
    dividends_total: float = 0.0
    profit_total: float = 0.0  # cumulative profit for bracket tax
    tax_paid_total: float = 0.0  # bracket tax already paid
    workforce: float = 0.0
    status: str = "operating"  # operating | distressed | closed
    formed_day: int = 0
    corporation_id: str = ""
    distress_days: int = 0
    # Utility fields (only for utility/waste companies).
    staff: float = 0.0
    staff_lab: float = 0.0
    staff_skilled: float = 0.0
    capacity: float = 0.0
    delivered_total: float = 0.0
    demand_total: float = 0.0
    negative_days: int = 0
    # COMPANY BUDGET PLAN (daily, documented in the module
    # docstring): planned revenue, wages, maintenance, tax, and
    # investment for a typical day, set from current capacity /
    # workforce in _merge_day.  Companies.md reports actual daily
    # averages against this plan, with variance.  Household/family
    # budgets and full government budget planning are NEXT-
    # milestone work (with families/dynasties) and are NOT built
    # here; company budgets are built so they do not contradict
    # them (a company budget is a plan for the company's own cash,
    # not a household or government budget).
    budget_revenue_day: float = 0.0
    budget_wages_day: float = 0.0
    budget_maintenance_day: float = 0.0
    budget_tax_day: float = 0.0
    budget_investment_day: float = 0.0
    # Legal form (US-law distinction): "standalone" is the generic
    # business entity (including unincorporated / LLC-like
    # entities); a company in a corporation is incorporated via
    # that corporation.  Standalone companies must incorporate
    # before listing (see _incorporate_company).
    legal_form: str = "standalone"
    # Module lane: attached module ids only (base ruling Q1).
    module_ids: List[str] = field(default_factory=list)


@dataclass
class Corporation:
    """A corporation under the US-law distinction (see module
    docstring): an incorporated, legally separate entity, owned
    by shareholders, with limited liability, board management,
    and perpetual existence.  A standalone Company is the generic
    business entity (including unincorporated / LLC-like entities,
    documented as such); a Corporation is the incorporated form,
    and corporations are the normal listing entities on the
    exchange -- a standalone company must incorporate before it
    can list (no exception is used in this build).
    - limited_liability: a member company's court liabilities are
      paid from that company's cash plus corporation cash, never
      from another member's cash, and never beyond the
      corporation's own cash (no unlimited parent bailout).
    - perpetual: the corporation does NOT automatically close when
      a member company closes; it persists with its cash and can
      acquire new members.  No dissolution mechanism is built in
      this run, so corporations persist to the end of the run.
    - board: the managing board, recorded as the founding member
      company names (board management at corporation level: cash
      moves, listings, and dividends for a corporation listing are
      decided at corporation level, not by individual members).
    """
    entity_id: str
    name: str
    town: str
    sector: str
    member_ids: List[str] = field(default_factory=list)
    cash: float = 0.0
    cash_start: float = 0.0
    fines_paid: float = 0.0  # court liabilities paid from corp cash
    transfers_total: float = 0.0
    formed_day: int = 0
    board: List[str] = field(default_factory=list)
    incorporated_day: int = 0
    limited_liability: bool = True
    perpetual: bool = True
    # Budget plan (daily, see Company budget fields): sum of
    # member companies' daily budget plans, recomputed in
    # _merge_day.
    budget_revenue_day: float = 0.0
    budget_wages_day: float = 0.0
    budget_maintenance_day: float = 0.0
    budget_tax_day: float = 0.0
    budget_investment_day: float = 0.0


@dataclass
class Utility:
    """A municipal utility company, tracked alongside its Company.

    Ownership defaults to public-leaning: town government-owned
    or government-chartered (town government funds the premises,
    the utility operates as a public service company).  A
    government policy change via faction influence (NOT voting)
    can convert it to private operation (see
    _step_privatisation): billing price rises 20% (private
    markup) and the utility is then reported as private.
    Corruption as a mechanism is NOT modelled in this build --
    the privatisation trigger is faction influence + low town
    trust as a policy-pressure factor, explicitly NOT a corruption
    model; a full corruption model is next-milestone work.
    """
    company_id: str
    kind: str  # water | sewage | garbage
    town: str
    status: str = "building"  # building | operating | closed
    proto_day: int = 0
    premises_days_remaining: int = 3
    # Lumber+metal warehouse lane: days the premises build stalled
    # for want of warehouse lumber/metal (no warehouse / no stock
    # in town).
    premises_stalled_days: int = 0
    # Lumber+metal warehouse lane: the $500 seed is held in
    # country construction capital until the first successful draw
    # day (paid in _advance_one_utility), not at formation.
    seed_paid: bool = False
    formed_day: Optional[int] = None
    delivered_today: float = 0.0
    demand_today: float = 0.0
    shortfall_today: float = 0.0
    billed_total: float = 0.0
    ownership: str = "public"  # public | private
    privatised_day: Optional[int] = None
    price_multiplier: float = 1.0


@dataclass
class WasteHauler:
    company_id: str
    town: str
    status: str = "building"  # building | operating | closed
    premises_days_remaining: int = 3
    # Lumber+metal warehouse lane: days the premises build stalled
    # for want of warehouse lumber/metal; $500 seed held until the
    # first successful draw day (paid in _advance_one_waste_hauler).
    premises_stalled_days: int = 0
    seed_paid: bool = False
    formed_day: Optional[int] = None
    hauled_total: float = 0.0
    hauled_today: float = 0.0
    revenue_total: float = 0.0


@dataclass
class Warehouse:
    """A warehouse company that stores building materials
    (lumber+metal warehouse lane, register 4441-4451 Q1 rule 3):
    formed on unmet site / premises lumber+metal demand in its
    town, one per town. The company buys lumber and metal at
    clearing from its own cash and sells them to construction
    sites and building premises in the same town at clearing +
    delivery fee. The facility record in ConstructionWorld is
    the stock authority (same entity_id as the company); its
    status mirrors this dataclass."""
    company_id: str
    town: str
    status: str = "building"  # building | operating | closed
    premises_days_remaining: int = 3
    formed_day: Optional[int] = None

@dataclass
class Store:
    """A store company that sells food at retail (chain design Q2):
    formed on measured unmet household food demand in its town,
    one per town. The company buys food at clearing from its own
    cash and sells it to households in the same town at clearing +
    delivery fee. The facility record in ConstructionWorld is
    the stock authority (same entity_id as the company); its
    status mirrors this dataclass."""
    company_id: str
    town: str
    status: str = "building"  # building | operating | closed
    premises_days_remaining: int = 3
    formed_day: Optional[int] = None


# ---------------------------------------------------------------- registry

class CompanyRegistry:
    """The unified company registry, also the courts payment hook.

    JusticeWorld.company_registry points here.  company_for_party()
    is what courts._account uses; court_payments_today /
    court_unpaid_today / court_to_untracked_today are filled by
    courts._pay and read (then cleared) by CompaniesWorld each day.
    """

    def __init__(self) -> None:
        self.companies: Dict[str, Company] = {}
        self.corporations: Dict[str, Corporation] = {}
        self.by_name: Dict[str, str] = {}
        self.by_source: Dict[str, str] = {}
        self.court_payments_today: List[Tuple[str, float, str]] = []
        self.court_unpaid_today: List[Tuple[str, float, str]] = []
        self.court_to_untracked_today: List[Tuple[str, float, str]] = []
        self._counter = 0

    def _next_id(self, prefix: str) -> str:
        self._counter += 1
        return f"{prefix}_{self._counter:04d}"

    def add(self, comp: Company) -> Company:
        self.companies[comp.entity_id] = comp
        self.by_name[comp.name] = comp.entity_id
        if comp.source_id:
            self.by_source[comp.source_id] = comp.entity_id
        return comp

    def company_for_party(self, party: str) -> Optional[Company]:
        """Company for a court party name, or None.

        Exact company name, or "Manager -- <company name>" (the
        white-collar defendant form).  Service-business and
        operation names are company names in this layer, because
        every operating enterprise gets a Company of the same name.
        """
        cid = self.by_name.get(party)
        if cid is not None:
            return self.companies.get(cid)
        if party.startswith("Manager — "):
            cid = self.by_name.get(party[len("Manager — "):])
            if cid is not None:
                return self.companies.get(cid)
        return None

    def company_for_source(self, source_id: str) -> Optional[Company]:
        cid = self.by_source.get(source_id)
        return self.companies.get(cid) if cid else None


# ---------------------------------------------------------------- BA4
# Panel 6448 remedy helpers. Each leg: named payer debit ==
# named creditor credit (1e-6), insufficient cash -> named
# payable (BA3 form), never mint, never generic pool.

def _ba4_counter(cw, key, n=1):
    c = getattr(cw, "ba4_counters", None)
    if c is None:
        c = cw.ba4_counters = {}
    c[key] = c.get(key, 0) + n
    return c[key]


def ba4_pay_draw(cw, comp, sup, cost, day, town, item):
    """Operator pays supplier draw cost from real cash.

    Supplier None: zero debit, zero credit, zero payable.
    Insufficient: paid = cash floor, remainder named payable
    operator-debtor supplier-creditor kind input_draw.
    Returns paid amount; debit == credit == paid."""
    cost = float(cost)
    if sup is None or cost <= 0.0:
        return 0.0
    paid = min(cost, max(0.0, float(comp.cash)))
    comp.cash -= paid
    sup.cash += paid
    sup.revenue_total = float(getattr(sup, "revenue_total", 0.0)) + paid
    if cost - paid > 1e-12:
        from world_sim.entity_purse import accumulate_unpaid
        accumulate_unpaid(
            cw, due=cost, paid=paid,
            debtor_class="company", debtor_id=comp.entity_id,
            debtor_kind=getattr(comp, "kind", "company"),
            creditor_class="company", creditor_id=sup.entity_id,
            creditor_kind=getattr(sup, "kind", "company"),
            kind="input_draw", incurred_day=int(day),
            source_leg_id=f"ba4-draw:{comp.entity_id}:{sup.entity_id}:{item}",
            town=town)
        _ba4_counter(cw, "draw_payable")
    _ba4_counter(cw, "draw_paid")
    return paid


def ba4_sponsor_subsidy(cw, comp, margin, margin_on_sold, debit_sponsor,
                        sponsor_kind, sponsor_id, town):
    """Mine/farm sponsor subsidy capped at |negative sold margin|.

    Excess loss (margin below -|negative sold|) stays seller-borne:
    comp cash rises by subsidy only, sponsor debit == subsidy.
    Returns (subsidy, sponsor_before, sponsor_after)."""
    cap = abs(min(0.0, float(margin_on_sold)))
    subsidy = min(max(0.0, -float(margin)), cap)
    if subsidy <= 0.0:
        return 0.0, None, None
    before, after = debit_sponsor(sponsor_kind, sponsor_id, town, subsidy)
    comp.cash += subsidy
    _ba4_counter(cw, "sponsor_subsidy")
    return subsidy, before, after


def ba4_settle_2b(cw, registry, op, comp, qty_cap, day):
    """Distributor pays producer full price incl margin (2b leg).

    Sale rows: cw.distributor_2b_settlements_prev_day, each linked
    buyer_id (distributor company) / seller_id / seller_op_id /
    qty / clearing_price. Qty settled once, capped at qty_cap
    (the sold-map 2b qty already counted in sold_qty).
    Insufficient distributor cash: paid pro-rata, remainder named
    payable distributor-debtor producer-creditor, margin component
    inside price (no duplicate margin payable).
    Returns (margin_paid, allocation_rows)."""
    rows = getattr(cw, "distributor_2b_settlements_prev_day", None) or []
    remaining = float(qty_cap)
    margin_paid = 0.0
    alloc = []
    for r in rows:
        if remaining <= 1e-12:
            break
        if str(r.get("seller_op_id", "")) != op.entity_id:
            continue
        buyer_id = str(r.get("buyer_id", "") or "")
        buyer = registry.companies.get(buyer_id) if registry else None
        if buyer is None or not buyer_id:
            continue
        qty = min(float(r.get("qty", 0.0)), remaining)
        if qty <= 0.0:
            continue
        price = float(r.get("clearing_price", r.get("price", 0.0)) or 0.0)
        if price <= 0.0:
            price = float(getattr(op, "price", 0.0) or 0.0)
        amount = qty * price
        if amount <= 0.0:
            continue
        paid = min(amount, max(0.0, float(buyer.cash)))
        buyer.cash -= paid
        comp.cash += paid
        if amount - paid > 1e-12:
            from world_sim.entity_purse import accumulate_unpaid
            accumulate_unpaid(
                cw, due=amount, paid=paid,
                debtor_class="company", debtor_id=buyer_id,
                debtor_kind=getattr(buyer, "kind", "distributor"),
                creditor_class="company", creditor_id=comp.entity_id,
                creditor_kind=getattr(comp, "kind", "company"),
                kind="distributor_2b_sale", incurred_day=int(day),
                source_leg_id=f"ba4-2b:{buyer_id}:{comp.entity_id}:{op.entity_id}",
                town=op.town)
            _ba4_counter(cw, "distributor_2b_payable")
        frac = paid / amount if amount > 0 else 0.0
        on_sold = qty * float(op.margin)
        mpaid = on_sold * frac if op.margin >= 0 else on_sold
        margin_paid += mpaid
        alloc.append({
            "day": int(r.get("day", day - 1)), "kind": "distributor_2b",
            "buyer_id": buyer_id, "seller_id": comp.entity_id,
            "seller_op_id": op.entity_id,
            "good": str(r.get("good", op.output)),
            "qty": qty, "margin_rate": float(op.margin),
            "margin_on_sold": on_sold, "margin_paid": mpaid,
            "paid_fraction": frac, "amount_paid": paid,
            "amount_requested": amount})
        remaining -= qty
        _ba4_counter(cw, "distributor_2b_paid")
    if alloc:
        all_alloc = getattr(cw, "ba4_2b_allocations", None)
        if all_alloc is None:
            all_alloc = cw.ba4_2b_allocations = []
        all_alloc.extend(alloc)
    return margin_paid, alloc


# ---------------------------------------------------------------- world

class CompaniesWorld:
    """JusticeWorld plus companies, bracket taxes, utilities."""

    # Step 3 FIRMS (6284): _firms_off True = parent form
    # (grid generators bankruptcy-exempt, no estate rows).
    _firms_off = False
    # Step 4 TRADE (6287): _trade_off True = parent form
    # (enterprise power mint filed paid 0, no payer debit).
    _trade_off = False
    # Remainders Lane B R5 (register 6305 Q3/6306):
    # _lane_b_off True = parent (merge146) exact: ops wage
    # trace proved=False,
    # net credited 0, no un-net/debit legs.
    _lane_b_off = False

    def __init__(self, seed: int = 20261024, countries=None):
        self.seed = seed
        self.day = 0
        self.base = JusticeWorld(seed=seed, countries=countries)
        self.base.company_registry = CompanyRegistry()  # type: ignore[attr-defined]
        self.registry = self.base.company_registry
        self.rng = random.Random(seed + 23)
        # Module lane records (module record + owner preference +
        # pressure record), stepped by F5World.step.
        self.modules = ModuleBook(seed=seed)
        # Backwards-compatible passthroughs for the backbone.
        self.cw = self.base.cw
        # TC13: publish the company registry on the shared cw so the
        # fiscal step (GovernmentsWorld shares this cw) can find the
        # owning company for each taxed operation. Same bulletin-board
        # precedent as country_registry / staff_register on cw.
        self.cw.company_registry = self.registry
        self.svc = self.base.svc
        self.gov = self.base.gov
        self.inst = self.base.inst
        self.trades = self.base.trades
        # Taxes.
        self.tax_by_bracket: Dict[str, float] = {
            "corporate_flat_21pct": 0.0,
            "personal_low": 0.0, "personal_medium": 0.0,
            "personal_high": 0.0, "personal_elite": 0.0}
        self.tax_by_level: Dict[str, float] = {
            "country": 0.0, "state": 0.0, "county": 0.0, "town": 0.0}
        self.tax_events: List[str] = []
        # Utilities.
        self.utilities: List[Utility] = []
        # Lumber+metal warehouse lane: one warehouse company per
        # town (see _step_warehouses).
        self.warehouses: List[Warehouse] = []
        # Store lane: one store company per town
        # (see _step_stores).
        self.stores: List[Store] = []
        self.utility_proto_days: Dict[Tuple[str, str], int] = {}
        self.utility_grievance: Dict[str, float] = {t: 0.0 for t in self.cw.towns}
        self.water_factor_by_town: Dict[str, float] = {t: 1.0 for t in self.cw.towns}
        # Waste hauling, GENERALISED (see module docstring): ANY
        # by-product waste stream creates hauling demand through
        # the same mechanism.  Streams modelled here:
        #   construction -- refuse generated by building sites
        #   demolition -- debris generated by enterprise closures
        #   industrial -- by-products of operating enterprises
        #   household_overflow -- household waste the municipal
        #     garbage utility did not collect (its shortfall)
        # Construction/demolition refuse was Dennis's example;
        # it is one stream among these, not a special category,
        # and the hauler is a generic waste hauler, not a
        # "junk" type.  Municipal garbage collection itself
        # remains a separate public utility (see _step_utilities);
        # only its uncollected overflow enters hauling demand.
        self.site_refuse: Dict[str, float] = {}  # site id -> units
        self.town_demolition_refuse: Dict[str, float] = {t: 0.0 for t in self.cw.towns}
        self.town_industrial_waste: Dict[str, float] = {t: 0.0 for t in self.cw.towns}
        self.town_household_overflow: Dict[str, float] = {t: 0.0 for t in self.cw.towns}
        # Refuse lane: fee ledger + shortfall record + per-site
        # generation/haul accumulators (R2/R3/R6 evidence). The fee
        # rows mirror market.transfer_log shape (day/kind/town/
        # buyer/seller/amount = paid / requested = billed fee / tax).
        self.refuse_fee_rows: List[Dict] = []
        self.refuse_fee_shortfalls: List[Dict] = []
        self.refuse_tax_skipped: List[Dict] = []
        self.refuse_fees_paid_total: float = 0.0
        self.refuse_fees_tax_total: float = 0.0
        self.site_refuse_generated: Dict[str, float] = {}
        self.site_refuse_hauled: Dict[str, float] = {}
        # TC9: 5% recycling draw per town (communication.py),
        # for the disposal identity in validate().
        self.recycled_recovered_by_town: Dict[str, float] = {t: 0.0 for t in self.cw.towns}
        self.waste_haulers: List[WasteHauler] = []
        # Lumber+metal warehouse lane: floor top-up books, per
        # warehouse company id (housing fix-3 pattern).
        self._warehouse_topup_total: Dict[str, float] = {}
        self._warehouse_topup_days: Dict[str, int] = {}
        self._warehouse_topup_shortfall_total: Dict[str, float] = {}
        self._warehouse_topup_shortfall_days: Dict[str, int] = {}
        self.refuse_generated_total: float = 0.0
        self.refuse_hauled_total: float = 0.0
        self.waste_generated_by_stream: Dict[str, float] = {
            "construction": 0.0, "demolition": 0.0,
            "industrial": 0.0, "household_overflow": 0.0}
        self.waste_hauled_by_stream: Dict[str, float] = {
            "construction": 0.0, "demolition": 0.0,
            "industrial": 0.0, "household_overflow": 0.0}
        self.refuse_stalled_sites: List[str] = []  # site ids stalled by refuse
        # PERFORMANCE (Tier A item 6, no rule change): cursor into
        # the backbone timeline for the refuse-stall scan in
        # step(). The timeline is append-only and every append
        # uses the construction day at append time, so entries
        # before the cursor all have day < the day being scanned
        # and cannot match it. _timeline_cursor is the index just
        # past the last scanned entry; _timeline_cursor_start /
        # _timeline_cursor_day remember where the current day's
        # scan started, so a repeat scan for the same day (not a
        # run path — base.step() advances the day) re-scans from
        # the same start, exactly as the old full scan did.
        # Plain ints, pickled with the world; pre-cursor
        # checkpoints fall back via getattr to 0 / None, which
        # degrades to a full scan for one step.
        self._timeline_cursor = 0
        self._timeline_cursor_start = 0
        self._timeline_cursor_day = None
        self.events: List[str] = []
        self.court_paid_from_company_total: float = 0.0
        self.court_unpaid_total: float = 0.0
        self.court_to_untracked_total: float = 0.0
        self.capital_court_payments_total: float = 0.0  # always 0 with registry
        self.mine_subsidies_total: float = 0.0
        # :19942 spot margin record: one row per margin-booked
        # operation per day, appended in _merge_day (single source;
        # the runner vaults and MarketWorld.validate() read it from
        # here and from the shared cw, where it is published each
        # day). Row keys: day, operation_id, town, output_basis
        # ("actual" | "capacity"), margin_rate, margin_due,
        # sold_qty, margin_on_sold, margin_paid_to_company,
        # true_up ("", "closure", "terminal"; :23601).
        self.spot_margin_rows: List[Dict[str, object]] = []
        # Household-cash wage trace (SETT item 13): today + cumulative,
        # keyed kind -> town -> {gross, withholding, net_credited,
        # proved, reason}. Record only; the ledger credits pools.
        self.wage_trace_today: Dict[str, Dict[str, Dict[str, object]]] = {}
        self.wage_trace_cum: Dict[str, Dict[str, Dict[str, object]]] = {}
        # Wage lane leg 1 (gaps-log:15651): per-operation wage bills
        # for today, recorded at the wage-bill site so the
        # per-payment trace can name employer and recipient.
        # Record only; no cash, tax, or decision changes here.
        # Each bill: {day, employer_id, employer_name,
        # employer_kind, town, workforce, wage_rate, amount}.
        self.wage_payment_bills_today: List[dict] = []
        self.corporation_formed_days: List[int] = []
        # Corruption-layer tax-waiver hook (world_sim/corruption.py):
        # company ids whose NEXT corporate tax levy is waived.
        # Empty by default, so all earlier runs are unchanged.
        # The waiver advances tax_paid_total as if paid (so the
        # tax is waived, not merely deferred) but moves no cash
        # and pays no government — see _levy_taxes.
        self.corruption_tax_waivers: set = set()
        self.corruption_tax_waived: Dict[str, float] = {}
        self._site_materials_snapshot: Dict[str, float] = {}
        self._site_town_snapshot: Dict[str, str] = {}
        self._op_capacity_snapshot: Dict[str, Tuple[float, str]] = {}
        self._recorded_closures: set = set()
        self._op_ids_snapshot: set = set()
        self._biz_cash_snapshot: Dict[str, float] = {}
        self._biz_cost_snapshot: Dict[str, float] = {}
        self._biz_rev_snapshot: Dict[str, float] = {}
        self._op_cash_snapshot: Dict[str, float] = {}
        self._lantern_cash_snapshot: Dict[str, float] = {}
        self._corp_merges_today: int = 0
        self._incorporations_today: int = 0

    # -- passthroughs -------------------------------------------------
    @property
    def courts(self):
        return self.base.courts

    @property
    def disputes(self):
        return self.base.disputes

    def ensure_modules(self) -> "ModuleBook":
        """Module records, re-created for pre-module checkpoints."""
        book = getattr(self, "modules", None)
        if book is None:
            book = ModuleBook(seed=self.seed)
            self.modules = book
        return book

    def operating_companies(self) -> List[Company]:
        return [c for c in self.registry.companies.values()
                if c.status in ("operating", "distressed")]

    @property
    def town_disposal(self) -> Dict[str, float]:
        """Derived disposal stock: sum of yard-facility stock per town.

        Refuse lane: the stored disposal dict is deleted; the sink
        is the yard facilities' stock. This read-only view keeps the
        exchange.py / run_companies.py readers working without edits
        (both files are outside this lane's set). It is a data
        descriptor (setter raises), so a stale dict restored from an
        old checkpoint never shadows it. Writers must deposit into
        a yard facility instead.
        """
        out: Dict[str, float] = {t: 0.0 for t in self.cw.towns}
        for fac in self.cw.facilities.values():
            if getattr(fac, "kind", None) != "yard":
                continue
            for qty in getattr(fac, "stock", {}).values():
                if fac.town in out:
                    out[fac.town] += float(qty)
        return out

    @town_disposal.setter
    def town_disposal(self, value) -> None:
        raise AttributeError(
            "town_disposal is derived from yard facility stock; "
            "deposit refuse into a yard facility instead")

    # -- snapshots before the backbone step ---------------------------
    def _snapshot(self) -> None:
        cw = self.cw
        self._site_materials_snapshot = {
            sid: sum(s.materials_delivered.values())
            for sid, s in cw.sites.items()}
        # Refuse lane: the snapshot ACCUMULATES (update, not
        # replace) so an opened site's refuse keeps its town until
        # the hauler clears it -- a replaced snapshot forgets the
        # town the day after the site opens and the refuse strands.
        self._site_town_snapshot.update(
            {sid: s.town for sid, s in cw.sites.items()})
        self._op_ids_snapshot = set(cw.operations.keys())
        self._biz_cash_snapshot = {b.entity_id: b.cash
                                   for b in self.svc.businesses}
        self._biz_cost_snapshot = {b.entity_id: b.cost_total
                                   for b in self.svc.businesses}
        self._biz_rev_snapshot = {b.entity_id: b.revenue_total
                                  for b in self.svc.businesses}
        self._op_cash_snapshot = {oid: op.cash
                                  for oid, op in cw.operations.items()}
        # Lantern companies live in the unified world's lantern
        # supply-chain world (uw.lantern.companies), if present.
        lan = getattr(self.base.uw, "lantern", None)
        companies = getattr(lan, "companies", {}) if lan is not None else {}
        if isinstance(companies, dict):
            self._lantern_cash_snapshot = {
                cid: getattr(c, "cash", 0.0) for cid, c in companies.items()}
        else:
            self._lantern_cash_snapshot = {}

    def _sync_companies_from_backbone(self) -> None:
        """Create a Company for every new operating enterprise.

        Construction operations, service businesses, and grid
        generator/distributor operations are created here with the
        SAME name as the backbone entity, so court party names map
        to them.  Lantern node companies are created lazily from
        the unified world's node dict when it is available; if the
        unified world exposes no nodes, lantern companies are
        simply absent and that is reported, not invented.
        """
        cw = self.cw
        for op in cw.operations.values():
            if self.registry.company_for_source(op.entity_id) is not None:
                continue
            kind = ("generator" if op.kind == "generator" else
                    "distributor" if op.kind == "distributor" else
                    "construction")
            comp = Company(
                entity_id=self.registry._next_id("company"),
                name=op.name, town=op.town, kind=kind,
                source_id=op.entity_id, sector=op.sector,
                cash=op.cash if kind in ("generator", "distributor") else 0.0,
                workforce=op.workforce, formed_day=self.day)
            comp.cash_start = comp.cash
            self.registry.add(comp)
        for biz in self.svc.businesses:
            if biz.status != "operating":
                continue
            if self.registry.company_for_source(biz.entity_id) is not None:
                continue
            # Cash starts at 0, NOT biz.cash: _merge_day adds
            # today's revenue minus wages (net of the reversed flat
            # tax) to company cash, so starting at biz.cash would
            # double-count the opening day's net.
            comp = Company(
                entity_id=self.registry._next_id("company"),
                name=biz.name, town=biz.town, kind="service",
                source_id=biz.entity_id, sector=biz.need,
                cash=0.0, workforce=biz.staff, formed_day=self.day)
            comp.cash_start = comp.cash
            self.registry.add(comp)
        # Lantern companies: only if the unified world exposes
        # them (uw.lantern.companies).  Town is derived from the
        # company name where it names a town, else "" (documented:
        # lantern companies predate town attribution in the
        # supply-chain layer); workforce is the sum of required
        # workers over that company's nodes.
        lan = getattr(self.base.uw, "lantern", None)
        companies = getattr(lan, "companies", {}) if lan is not None else {}
        nodes = getattr(lan, "nodes", {}) if lan is not None else {}
        if isinstance(companies, dict):
            for cid, lco in companies.items():
                if self.registry.company_for_source(str(cid)) is not None:
                    continue
                name = getattr(lco, "name", str(cid))
                town = next((t for t in TOWNS if t in name), "")
                wf = 0.0
                if isinstance(nodes, dict):
                    wf = sum(getattr(n, "required_workers", 0.0)
                             for n in nodes.values()
                             if getattr(n, "company_id", "") == cid)
                comp = Company(
                    entity_id=self.registry._next_id("company"),
                    name=name, town=town, kind="lantern",
                    source_id=str(cid), sector="lantern",
                    cash=getattr(lco, "cash", 0.0),
                    workforce=wf, formed_day=self.day)
                comp.cash_start = comp.cash
                self.registry.add(comp)

    # -- taxes ----------------------------------------------------------
    def _gov_ids_for_town(self, town: str) -> Dict[str, str]:
        # PERFORMANCE (2026-10-25 refactor, no rule change):
        # this mapping is static per town (TOWN_COUNTY is a
        # module constant) but was rebuilt as a fresh dict on
        # every tax payment (~600k calls in the 360-day
        # profile).  Cache per town; a town not in TOWN_COUNTY
        # still raises KeyError exactly as before.
        cache = getattr(self, "_gov_ids_cache", None)
        if cache is None:
            cache = {}
            self._gov_ids_cache = cache
        ids = cache.get(town)
        if ids is None:
            # REGISTRY (phase 2): a town's governments come from
            # its own entry; the first entry mapping below is the
            # legacy fallback for towns no entry claims (which
            # still raises KeyError on TOWN_COUNTY exactly as
            # before). Paying an the second entry company's tax to
            # the first entry treasuries would be cross-country leakage.
            entry = get_registry(self.cw).entry_for_town(town)
            if entry is None:
                ids = {"country": FIRST_ENTRY.government_id,
                       "state": STATE_ID,
                       "county": TOWN_COUNTY[town],
                       "town": f"town_{town.lower()}"}
            else:
                ids = {"country": entry.government_id,
                       "state": entry.state_id,
                       "county": entry.town_county[town],
                       "town": entry.town_government_id(town)}
            cache[town] = ids
        return ids

    def _pay_tax_to_governments(self, town: str, amount: float,
                                bracket_key: Optional[str] = None,
                                tier_key: Optional[str] = None) -> None:
        """Split a tax payment to governments in the 5/3/2/1 ratio."""
        if amount <= 0:
            return
        ids = self._gov_ids_for_town(town)
        # Registry (phase 2): the split shares come from the
        # town's own entry (same 5/3/2/1 values today, but the
        # entry is the owner of the mapping, not the first entry view).
        _entry = get_registry(self.cw).entry_for_town(town)
        _split = _entry.gov_split if _entry is not None else GOV_SPLIT
        for level, share in _split.items():
            gid = ids[level]
            gov = self.gov.governments.get(gid)
            if gov is not None:
                gov.add_revenue(amount * share)
            self.tax_by_level[level] += amount * share
        if bracket_key:
            self.tax_by_bracket[bracket_key] += amount
        if tier_key:
            self.tax_by_bracket[tier_key] += amount

    def _tier_counts(self, town: str) -> Dict[str, float]:
        """Class-tier counts for a town, from the trades layer."""
        try:
            tiers = self.trades.class_tiers(town)  # type: ignore[attr-defined]
        except Exception:
            tiers = {}
        if isinstance(tiers, dict) and tiers:
            out = {}
            for k, v in tiers.items():
                if isinstance(v, dict):
                    out[k] = float(v.get("count", v.get("size", 0.0)))
                else:
                    out[k] = float(v)
            return out
        # Fallback tier mix (documented): 70% low / 29% medium /
        # under 1% high/elite, matching the courts-run class shape.
        # Registry (phase 2): cw Town population (union towns).
        pop = self.cw.towns[town].population if town in self.cw.towns \
            else TOWN_POPULATION[town]
        return {"low": pop * 0.70, "medium": pop * 0.29,
                "high": pop * 0.009, "elite": pop * 0.001}

    def _levy_taxes(self, comp: Company, profit_day: float,
                    wage_bill_day: float, flat_tax_day: float,
                    withholding_in_wage_bill: bool = False) -> float:
        """Bracket profit tax + personal withholding for one company.

        Returns the personal withholding actually paid to
        governments (household-cash wage trace: the trace needs
        the capped, actually-paid withholding, not the uncapped
        formula amount). Step 6 GOVERNANCE (register 6294):
        proved callers whose gross wage already left company
        cash pass withholding_in_wage_bill=True -- withholding
        is part of gross (household net = gross - withholding,
        treasuries +withholding), never a second debit on top.
        Margin-netted callers keep the parent form. _gov_off
        restores the parent second-debit trajectory exact.

        flat_tax_day is accepted for call-site compatibility and
        IGNORED: the flat tax the backbone took for this company
        today (construction margins / service revenue) is a real
        payment that stays in the treasuries. The reversal that
        used to return it to the construction-capital pool is
        deleted with the pool (capital-pool replacement): the
        reversal debited treasuries and credited the pool, which
        created money -- treasuries -amount x 0.11 while the pool
        +amount. Lantern/generator/distributor companies have
        flat_tax_day 0 in the backbone and are taxed on their
        cash-flow profit through the same brackets (their
        profit_day is their source-cash delta, which is already
        net of wages).
        """
        # Corporate tax: flat 21% on cumulative profit, levied
        # incrementally (due minus already paid), capped at cash.
        if profit_day != 0:
            comp.profit_total += profit_day
        due = corporate_tax(comp.profit_total)
        tax_today = due - comp.tax_paid_total
        if tax_today > 0 and comp.entity_id in self.corruption_tax_waivers:
            # Corruption hook: corporate tax waived for one levy.
            # tax_paid_total advances (waiver, not deferral), but
            # no cash leaves the company and no government is
            # paid; personal withholding below still applies.
            self.corruption_tax_waived[comp.entity_id] = (
                self.corruption_tax_waived.get(comp.entity_id, 0.0) + tax_today)
            comp.tax_paid_total += tax_today
            self.corruption_tax_waivers.discard(comp.entity_id)
            tax_today = 0.0
        if tax_today > 0:
            # Tax is capped at available cash: a company with no
            # cash pays what it has, and the remainder stays due
            # (tax_paid_total only advances by what was paid), so
            # tax alone never drives a company into bankruptcy.
            tax_today = min(tax_today, max(0.0, comp.cash))
            comp.cash -= tax_today
            comp.taxes_total += tax_today
            comp.tax_paid_total += tax_today
            self._pay_tax_to_governments(comp.town, tax_today,
                                         bracket_key="corporate_flat_21pct")
            self.tax_events.append(
                f"day {self.day}: {comp.name} corporate tax ${tax_today:,.2f} "
                f"(cumulative profit ${comp.profit_total:,.2f}, flat 21%)")
        # Personal withholding: graduated brackets on tier income.
        # WAGE-BACKBONE FIX: workforce is the company's ACTUAL
        # headcount (comp.workforce, set from operation workforce
        # or business staff immediately before _levy_taxes is
        # called), split by the town's tier mix; each tier's
        # workers pay that tier's daily tax per worker.  Capped at
        # available cash.  The old derivation (wage bill / $2.00)
        # was only correct at exactly $2.00: at a $2.50 skilled
        # wage it invented 25% phantom workers, at $1.50 it
        # deleted 25%.  Grid companies still pay no personal
        # withholding here: their wage_bill_day is 0.0 (wages are
        # inside backbone grid cash), so the guard below skips
        # them exactly as before — the fix changes the headcount
        # derivation, not which paths are withheld on.
        withholding_total = 0.0
        if wage_bill_day > 0:
            _in_gross = bool(withholding_in_wage_bill) and not getattr(
                self, "_gov_off", False)
            tiers = self._tier_counts(comp.town)
            total = sum(tiers.values()) or 1.0
            workforce = float(getattr(comp, "workforce", 0.0) or 0.0)
            for tier in PERSONAL_INCOME_BY_TIER:
                share = tiers.get(tier, 0.0) / total
                amt = workforce * share * personal_daily_tax_per_worker(tier)
                if _in_gross:
                    # Cap at the wage bill: net >= 0, and the
                    # gross already left company cash today.
                    amt = min(amt, max(0.0, wage_bill_day
                                       - withholding_total))
                else:
                    amt = min(amt, max(0.0, comp.cash))
                if amt > 0:
                    if not _in_gross:
                        comp.cash -= amt
                    comp.taxes_total += amt
                    withholding_total += amt
                    self._pay_tax_to_governments(
                        comp.town, amt, tier_key=f"personal_{tier}")
        return withholding_total

    def _lane_b_ops_leg(self, comp, town: str, wage_bill: float,
                        withholding: float) -> dict:
        """Lane B R5 ops leg (register 6303), atomic.

        Withholding levy is cash (ops _levy_taxes calls pass
        no withholding_in_wage_bill: comp.cash debited,
        governments credited, capped at cash) -> branch (i):
        un-net == explicit debit == net credited
        (gross - existing withholding), withholding leg
        parent-identical, company cash unchanged by the leg.
        Called AFTER the levy so tax caps read parent cash;
        un-net+debit in one step before any closure reader.
        Closed employer / explicit no-households town: no
        legs, net filed unpaid. _lane_b_off: parent form.
        Identity: gross = withholding + net_credited + unpaid.
        """
        gross = float(wage_bill); wh = float(withholding)
        net_due = max(0.0, gross - wh)
        unpaid = gross - wh - net_due
        fam_towns = getattr(self, "_lane_b_family_towns", None)
        # 6438: ops leg parent form both BA3 on/off;
        # earner assignment is ledger members-weighted split.
        if getattr(self, "_lane_b_off", False):
            return {"net_due": net_due, "net_credited": 0.0,
                    "unpaid": net_due + unpaid, "debit": 0.0,
                    "unnet": 0.0, "proved": False,
                    "reason": "margin-netted: wage bill already netted in operating margin, no separate cash outflow (construction.py:29-30, :3757)"}
        if (getattr(comp, "status", "") == "closed"
                or (fam_towns is not None
                    and town not in fam_towns)):
            return {"net_due": net_due, "net_credited": 0.0,
                    "unpaid": net_due + unpaid, "debit": 0.0,
                    "unnet": 0.0, "proved": True,
                    "reason": "ops wage unpaid filed: closed employer or no households in town, no debit or credit leg"}
        comp.cash += net_due
        comp.cash -= net_due
        return {"net_due": net_due, "net_credited": net_due,
                "unpaid": unpaid, "debit": net_due,
                "unnet": net_due, "proved": True,
                "reason": "ops wage un-netted and debited net in same step; withholding levied cash in same call"}

    # -- household-cash wage trace (SETT item 13, first gate) --------
    def _record_wage_trace(self, kind: str, town: str, gross: float,
                           withholding: float, proved: bool,
                           reason: str, net_credited=None,
                           unpaid: float = 0.0, debit: float = 0.0,
                           unnet: float = 0.0) -> None:
        """Record one day's traced wage kind/town (record only).

        Today and cumulative stores accumulate gross, withholding,
        and net credited (net is decided by the ledger: gross -
        withholding for proved kinds, 0.0 for unproved kinds).
        Stores are created lazily so worlds unpickled from
        pre-trace checkpoints gain them on first use. No cash,
        tax, or decision changes here.
        """
        net = (float(net_credited) if net_credited is not None
               else max(0.0, float(gross) - float(withholding))
               if proved else 0.0)
        for attr in ("wage_trace_today", "wage_trace_cum"):
            store = getattr(self, attr, None)
            if store is None:
                store = {}
                setattr(self, attr, store)
            per_town = store.setdefault(kind, {})
            prior = per_town.get(town)
            if prior is None:
                per_town[town] = {
                    "gross": float(gross),
                    "withholding": float(withholding),
                    "net_credited": net,
                    "unpaid": float(unpaid),
                    "debit": float(debit),
                    "unnet": float(unnet),
                    "proved": bool(proved),
                    "reason": reason,
                }
            else:
                prior["gross"] += float(gross)
                prior["withholding"] += float(withholding)
                prior["net_credited"] += net
                prior["unpaid"] = prior.get("unpaid", 0.0) + float(unpaid)
                prior["debit"] = prior.get("debit", 0.0) + float(debit)
                prior["unnet"] = prior.get("unnet", 0.0) + float(unnet)
                prior["proved"] = bool(proved)
                prior["reason"] = reason

    # -- investment capital ---------------------------------------------
    # -- corporations -----------------------------------------------------
    def _try_form_corporations(self) -> None:
        """Emergent corporation formation (no preset list).

        Rule: two operating companies in the SAME town and SAME
        sector, each with cash >= $500 and combined workforce
        >= 25, merge into a corporation named from town + sector
        + founding enterprise.  At most one corporation per day
        (deterministic order: town, then sector, then name), so
        formation is organic but bounded.  The corporation's own
        cash is funded by a documented member transfer: 10% of
        each member's cash above $500.
        """
        if self._corp_merges_today >= 1:
            return
        by_key: Dict[Tuple[str, str], List[Company]] = {}
        for comp in self.operating_companies():
            if comp.corporation_id or comp.kind in ("utility_water",
                                                    "utility_sewage",
                                                    "utility_garbage",
                                                    "waste_hauling",
                                                    "lantern"):
                # Lantern companies are excluded: they are a
                # pre-existing integrated supply chain, not
                # independent enterprises seeking a merger; letting
                # them merge on day 1 (their $500,000 starting
                # balances meet every threshold instantly) would
                # make "emergent" corporation formation trivial.
                continue
            by_key.setdefault((comp.town, comp.sector), []).append(comp)
        for (town, sector), members in sorted(by_key.items()):
            ready = [c for c in members if c.cash >= 500.0]
            if len(ready) < 2:
                continue
            ready.sort(key=lambda c: c.name)
            a, b = ready[0], ready[1]
            if a.workforce + b.workforce < 25:
                continue
            founder = a.name
            corp = Corporation(
                entity_id=self.registry._next_id("corp"),
                name=f"{town} {sector} Corporation — {founder}",
                town=town, sector=sector,
                member_ids=[a.entity_id, b.entity_id],
                formed_day=self.day)
            for m in (a, b):
                contrib = 0.10 * max(0.0, m.cash - 500.0)
                m.cash -= contrib
                corp.cash += contrib
                corp.transfers_total += contrib
                m.corporation_id = corp.entity_id
                m.legal_form = "incorporated"
            corp.cash_start = corp.cash
            corp.board = [a.name, b.name]
            corp.incorporated_day = self.day
            self.registry.corporations[corp.entity_id] = corp
            self.corporation_formed_days.append(self.day)
            self._corp_merges_today = 1
            self.events.append(
                f"day {self.day}: corporation formed: {corp.name} "
                f"from {a.name} + {b.name} (cash ${corp.cash:,.2f})")
            return

    def _incorporate_company(self, comp: Company) -> Optional[Corporation]:
        """Incorporate a single standalone company into a new
        corporation, so it can list on the exchange (US-law
        distinction: standalone companies must incorporate before
        listing; no exception is used in this build).

        Rule: the company must be operating, standalone, NOT a
        utility/waste/lantern company (those are excluded from
        corporation mergers for the same reasons as above), with
        cash >= $1,000, cumulative profit >= $500, and workforce
        >= 10 -- the same thresholds as listing eligibility, so
        incorporation is the step that turns an eligible company
        into a listable corporation.  At most 2 incorporations
        per day (separate from the 1 merger per day).  The
        corporation is a new legal entity owned by shareholders,
        board-managed (board = the founding company), with limited
        liability and perpetual existence (see Corporation).
        Its cash is funded by the same documented member transfer
        as mergers: 10% of the member's cash above $500.
        """
        if self._incorporations_today >= 2:
            return None
        if (comp.status != "operating" or comp.corporation_id
                or comp.kind in ("utility_water", "utility_sewage",
                                 "utility_garbage", "waste_hauling",
                                 "lantern")):
            return None
        if not (comp.cash >= 1000.0 and comp.profit_total >= 500.0
                and comp.workforce >= 10):
            return None
        corp = Corporation(
            entity_id=self.registry._next_id("corp"),
            name=f"{comp.town} {comp.sector} Corporation — {comp.name}",
            town=comp.town, sector=comp.sector,
            member_ids=[comp.entity_id], formed_day=self.day)
        contrib = 0.10 * max(0.0, comp.cash - 500.0)
        comp.cash -= contrib
        corp.cash += contrib
        corp.transfers_total += contrib
        comp.corporation_id = corp.entity_id
        comp.legal_form = "incorporated"
        corp.cash_start = corp.cash
        corp.board = [comp.name]
        corp.incorporated_day = self.day
        self.registry.corporations[corp.entity_id] = corp
        self.corporation_formed_days.append(self.day)
        self._incorporations_today += 1
        self.events.append(
            f"day {self.day}: incorporated: {comp.name} -> "
            f"{corp.name} (cash ${corp.cash:,.2f})")
        return corp

    def _corp_cash_moves(self) -> None:
        """Corporations move cash between member companies.

        Rule: if a member is distressed (cash < 0) and the
        corporation has cash, the corporation covers up to its
        cash to bring the member to $0; if a member has cash
        above $2,000 it contributes 5% of the excess to the
        corporation.  No unlimited bailout: moves are capped at
        the corporation's (or member's) actual cash.
        """
        for corp in self.registry.corporations.values():
            for mid in list(corp.member_ids):
                m = self.registry.companies.get(mid)
                if m is None or m.status == "closed":
                    continue
                if m.cash < 0 and corp.cash > 0:
                    amt = min(-m.cash, corp.cash)
                    corp.cash -= amt
                    m.cash += amt
                    corp.transfers_total += amt
                    self.events.append(
                        f"day {self.day}: {corp.name} covered "
                        f"${amt:,.2f} of {m.name}'s shortfall")
                elif m.cash > 2000.0:
                    amt = 0.05 * (m.cash - 2000.0)
                    m.cash -= amt
                    corp.cash += amt
                    corp.transfers_total += amt

    def _trade_power_debit(self, op, comp) -> None:
        """Step 4 TRADE (6287): enterprise power payer.
        Debit payer Company cash by today's stamped
        op.power_cost ($6 x enterprise delivered share)
        where the town grid distributor payee exists;
        absent payee due filed unpaid, never destroyed.
        Distributor retail mint is then funded household
        + enterprise; wholesale debit/receipt already in
        grid delta. Full debit: distress handles negative.
        Lazy rows/counters, checkpoint HELD waiver 0."""
        due = float(getattr(op, "power_cost", 0.0) or 0.0)
        if due <= 0.0 or getattr(self, "_trade_off", False):
            return
        payee = None
        for _o in self.cw.operations.values():
            # BA1 gate B1 identity: a grid distributor op that
            # opened after today's grid step has no retail
            # counter yet -- it delivered nothing today, so
            # enterprise due files absent-payee, never paid
            # against a mint that never accrued.
            if (_o.kind == "distributor" and _o.town == op.town
                    and getattr(_o, "enterprise_retail_cum",
                                None) is not None):
                payee = _o; break
        rows = getattr(self, "trade_power_rows_cum", None)
        if rows is None:
            rows = self.trade_power_rows_cum = []
            self.trade_power_due_cum = 0.0
            self.trade_power_paid_cum = 0.0
            self.trade_power_absent_cum = 0.0
        paid = due if payee is not None else 0.0
        if paid:
            comp.cash -= paid
        self.trade_power_due_cum += due
        self.trade_power_paid_cum += paid
        self.trade_power_absent_cum += due - paid
        rows.append({
            "day": int(self.day), "town": str(op.town),
            "payer_company_id": str(comp.entity_id),
            "payer_op_id": str(op.entity_id),
            "payee_op_id": str(payee.entity_id) if payee else "",
            "units": due / 6.0, "tariff": 6.0,
            "due": due, "paid": paid, "unpaid": due - paid})

    # -- daily merge after the backbone step ------------------------------
    def _merge_day(self) -> None:
        """Sweep today's backbone flows into company cash, levy
        bracket taxes, and record court payments.

        Court payments were already deducted from company cash by
        the courts hook during the backbone step; they are NOT
        re-deducted here.  This method adds only the day's
        operating flows (margins, service revenue/wages, grid
        cash deltas, lantern cash deltas) and the tax adjustments.
        """
        cw = self.cw
        # Court payments recorded by the hook this day.
        for cid, paid, _town in self.registry.court_payments_today:
            self.court_paid_from_company_total += paid
        for _party, amt, _town in self.registry.court_unpaid_today:
            self.court_unpaid_total += amt
        for _party, paid, _town in self.registry.court_to_untracked_today:
            self.court_to_untracked_total += paid
        self.registry.court_payments_today.clear()
        self.registry.court_unpaid_today.clear()
        self.registry.court_to_untracked_today.clear()

        # Construction + grid companies: margin / cash delta.
        for op in list(cw.operations.values()):
            comp = self.registry.company_for_source(op.entity_id)
            if comp is None:
                continue
            comp.workforce = op.workforce
            if op.kind in ("generator", "distributor"):
                delta = op.cash - self._op_cash_snapshot.get(op.entity_id, op.cash)
                # op.cash already includes wholesale/retail flows;
                # wages/maintenance for grid ops are inside the
                # backbone's grid cash handling, so delta IS profit.
                comp.cash += delta
                comp.revenue_total += max(0.0, delta)
                _withholding = self._levy_taxes(comp, delta, 0.0, 0.0)
                # TC2: the generator's fuel payment goes to the
                # supplier mine's owning company (T16 supplier-
                # credit pattern: cash + revenue_total, no tax
                # levy on the pass-through -- the fiscal base is
                # the netted delta, unchanged). The fuel cost was
                # already debited from the generator company via
                # the op.cash delta above; this is the receipt
                # leg, never a second debit. Rows live on cw
                # (tc2_credit_rows), separate from
                # _t16_credit_rows so the transform settlement
                # recomputation stays transform-only.
                _tc2_day = getattr(cw, "_tc2_fuel_day", None)
                _tc2_rec = _tc2_day().get(self.day, {}) if _tc2_day is not None else {}
                _tc2_ent = _tc2_rec.get("draws", {}).get(op.entity_id, {})
                if _tc2_ent.get("cost_total", 0.0) > 0.0:
                    _tc2_rows = getattr(cw, "tc2_credit_rows", None)
                    if _tc2_rows is None:
                        _tc2_rows = cw.tc2_credit_rows = []
                    for _item, _d in sorted(_tc2_ent.get("draws", {}).items()):
                        _sup = self.registry.company_for_source(_d["supplier_eid"])
                        if _sup is None:
                            continue
                        _sup.cash += float(_d["cost"])
                        _sup.revenue_total += float(_d["cost"])
                        _tc2_rows.append({
                            "day": int(self.day),
                            "operation_id": op.entity_id,
                            "town": op.town,
                            "input": _item,
                            "qty": float(_d["qty"]),
                            "cost": float(_d["cost"]),
                            "supplier_town": _d["supplier_town"],
                            "supplier_eid": _d["supplier_eid"],
                            "supplier_company_id": _sup.entity_id})
                # Wage trace (household cash): grid wages sit inside
                # backbone grid cash; wage_bill_day is 0.0.
                self._record_wage_trace(
                    "grid", op.town, 0.0, _withholding, False,
                    "wage_bill_day 0.0: wages inside backbone grid cash")
            else:
                # FOOD CHAIN (D8 step 11a): grain/food operations
                # earn on yesterday's published actual output, not
                # capacity -- the same actuals construction booked
                # that morning, so the investment-capital separation
                # (capital -= margin as the company += margin) stays
                # exact instead of drifting by (capacity - actual)
                # x margin every day.  Without a food layer (or on
                # day 1, before the first publish) the booking is
                # exactly the old capacity x margin.
                _actual_prev = getattr(cw, "food_actual_prev", None) or {}
                if op.output in ("grain", "food") and op.entity_id in _actual_prev:
                    output_basis = float(_actual_prev[op.entity_id])
                    basis_kind = "actual"
                else:
                    output_basis = op.capacity
                    basis_kind = "capacity"
                margin_due = output_basis * op.margin
                # :19942: net the margin on units already sold on
                # the spot market, so a sold unit is paid once, by
                # its buyer. _merge_day runs BEFORE the market day
                # (step-order finding, build report), so the sales
                # visible at booking time are yesterday's, published
                # by MarketWorld onto the shared cw. Sold qty is
                # capped at the booking basis: the unsold qty is
                # floored at 0, never negative. The netted margin
                # is the _levy_taxes profit input below, same call
                # shape. In pre-fix control the market records no
                # sales, so sold is 0 and the margin books in full
                # (old behaviour).
                # :23625: net the margin on units sold outside spot
                # too -- contract flow deliveries (buyer paid in
                # full via _transfer "contract_delivery") and Phase
                # 2 distributor buys (distributor paid in full via
                # _transfer "distributor_buy"). Each leg's take is
                # capped in fixed order (spot, contract, Phase 2)
                # against the booking basis, so the netted total
                # equals min(spot + contract + Phase 2, basis) and
                # never exceeds it; the legs draw from one flow, so
                # a unit is sold once. Phase 2b buys are recorded
                # in distributor_2b_qty and NEVER netted (SE panel
                # register 3410-3423, B 5-0): the 2b buy is
                # cash-neutral by design, the household sale is
                # shadow (handling fee only), and the food-layer
                # earnings booking into capital is the producer's
                # only payment for those units -- netting would pay
                # the producer zero times for consumed units.
                _sold_prev = getattr(cw, "spot_sold_prev_day", None) or {}
                _contract_prev = getattr(
                    cw, "contract_sold_prev_day", None) or {}
                _dist2_prev = getattr(
                    cw, "distributor_bought_prev_day", None) or {}
                _dist2b_prev = getattr(
                    cw, "distributor_bought_2b_prev_day", None) or {}
                _ba4 = not _ba4_off(cw)
                if _ba4:
                    # BA4: sold uncapped (carry earns sale day,
                    # once); 2b qty counts once as distributor
                    # sale leg. Paid fraction from market
                    # allocation rows: shortfall pro-rata only.
                    _spot_qty = float(_sold_prev.get(op.entity_id, 0.0))
                    _contract_qty = float(
                        _contract_prev.get(op.entity_id, 0.0))
                    _dist2_qty = float(
                        _dist2_prev.get(op.entity_id, 0.0))
                    _dist2b_qty = float(
                        _dist2b_prev.get(op.entity_id, 0.0))
                    sold_qty = (_spot_qty + _contract_qty
                                + _dist2_qty + _dist2b_qty)
                    _dist2_qty = _dist2_qty + _dist2b_qty
                else:
                    _remaining = float(output_basis)
                    _spot_qty = min(
                        float(_sold_prev.get(op.entity_id, 0.0)),
                        _remaining)
                    _remaining -= _spot_qty
                    _contract_qty = min(
                        float(_contract_prev.get(op.entity_id, 0.0)),
                        _remaining)
                    _remaining -= _contract_qty
                    _dist2_qty = min(
                        float(_dist2_prev.get(op.entity_id, 0.0)),
                        _remaining)
                    sold_qty = _spot_qty + _contract_qty + _dist2_qty
                    _dist2b_qty = float(
                        _dist2b_prev.get(op.entity_id, 0.0))
                margin_on_sold = sold_qty * op.margin
                if _ba4:
                    _alloc = getattr(
                        cw, "ba4_margin_alloc_prev_day", None) or []
                    _paid_margin = None
                    _alloc_qty = 0.0
                    for _a in _alloc:
                        if str(_a.get("seller_op_id", "")) == op.entity_id:
                            _paid_margin = float(
                                _paid_margin or 0.0) + float(
                                _a.get("margin_paid", 0.0))
                            _alloc_qty += float(_a.get("qty", 0.0))
                    margin = float(_paid_margin or 0.0)
                    if _dist2b_qty > 0:
                        # Panel 6448 A: distributor pays producer
                        # full price incl margin; insufficient ->
                        # named payable; qty sold once (cap).
                        _m2b, _a2b = ba4_settle_2b(
                            cw, self.registry, op, comp,
                            _dist2b_qty, int(self.day))
                        margin += _m2b
                    # Negative sold margin: seller bears full
                    # loss, never floored, unsold no offset.
                    if op.margin < 0 and sold_qty > 0:
                        margin = margin_on_sold
                else:
                    margin = margin_due - margin_on_sold
                # Transform-16020 Q1(b): the day's recorded input
                # draw cost for this operation (step() recorded it;
                # 0.0 when nothing was drawn). The credit follows
                # the draw exactly, never a recomputation from
                # capacity (capacity != effective_capacity, and
                # metal/lumber draws are stock-capped).
                _t16_day = cw._t16_draw_day().get(self.day, {})
                _t16_ent = _t16_day.get("draws", {}).get(
                    op.entity_id, {})
                _t16_draw_cost = float(
                    _t16_ent.get("cost_total", 0.0))
                self.spot_margin_rows.append({
                    "day": int(self.day), "operation_id": op.entity_id,
                    "town": op.town, "output_basis": basis_kind,
                    "margin_rate": op.margin, "margin_due": margin_due,
                    "sold_qty": sold_qty, "margin_on_sold": margin_on_sold,
                    "margin_paid_to_company": margin, "true_up": "",
                    "margin_unsold_unpaid": margin_due - margin_on_sold,
                    "margin_paid_sold": margin,
                    "margin_unpaid_sold": margin_on_sold - margin,
                    "sale_day": int(self.day) - 1,
                    "good": op.output,
                    "seller_company_id": comp.entity_id,
                    "contract_sold_qty": _contract_qty,
                    "distributor_sold_qty": _dist2_qty,
                    "distributor_2b_qty": _dist2b_qty})
                self.cw.spot_margin_rows = self.spot_margin_rows
                # New-data lane (panel 4064-4078 Q2): independent
                # actual-output record. _merge_day is the SOLE writer:
                # one entry per booking row, (day, op) -> the basis
                # actually booked (food_actual_prev for grain/food,
                # capacity otherwise) + the margin rate snapshotted
                # at booking. Derived from the booking basis, NEVER
                # from spot_margin_rows (circular: a forged row would
                # move the record with it). Stored separately from
                # spot_margin_rows; the fiscal step and the readers
                # never write it. Town + country at write time, so
                # the actual-output check iterates the record's keys
                # and never looks the op up (Q4 condition).
                _aod = getattr(self, "actual_output_by_day", None)
                if _aod is None:
                    _aod = self.actual_output_by_day = {}
                _aod_day = _aod.setdefault(int(self.day), {})
                _aod_day[op.entity_id] = {
                    "actual": float(output_basis),
                    "margin_rate": float(op.margin),
                    "town": str(op.town),
                    "country": str(
                        get_registry(cw).country_of_town(op.town) or ""),
                    # R2 follow-up lane (panel 4281-4299 Q2): sold
                    # legs, written at booking time from the same
                    # computed values as the spot row -- never from
                    # spot_margin_rows. A post-booking forgery of
                    # the spot row cannot move the record.
                    "sold_qty": float(sold_qty),
                    "margin_on_sold": float(margin_on_sold),
                    "margin_paid_to_company": float(margin),
                }
                self.cw.actual_output_by_day = _aod
                # Wage backbone: operation wage bill at the town's
                # operative blended wage (yesterday's published
                # wage), not the flat $2.00 constant.
                wage_bill = op.workforce * _wage_for(self.cw, op.town)
                comp.wages_total += wage_bill
                # Wage lane leg 1: record this operation's bill for
                # the per-payment trace (employer = the operating
                # company, amount = the bill just booked, same
                # float, no rounding). Grid ops book no bill here
                # (their wage_bill_day is 0.0); services, utilities,
                # and haulers keep their own aggregate traces.
                _ops_bill = {
                    "day": int(self.day),
                    "employer_id": str(comp.entity_id),
                    "employer_name": str(comp.name),
                    "employer_kind": "ops",
                    "town": str(op.town),
                    "workforce": float(op.workforce),
                    "wage_rate": float(_wage_for(self.cw, op.town)),
                    "amount": float(wage_bill),
                    # H1 E diagnostic: embedded wage term x
                    # washout basis (basis - sold), never income.
                    "e_embedded": float(getattr(op, "formation_wage_term", 0.0) or 0.0) * (float(output_basis) - float(sold_qty)),
                    "margin": float(op.margin),
                    "margin_without_wage": float(getattr(op, "margin_without_wage", 0.0) or 0.0),
                    "basis": float(output_basis),
                    "sold_qty": float(sold_qty),
                }
                self.wage_payment_bills_today.append(_ops_bill)
                # CAPITAL-POOL REPLACEMENT (washout): the
                # construction earnings booking already credited
                # this company with (margin_due + draw_cost).
                # The washout removes the parts that do not belong
                # to the company:
                #   - draw_cost -> the input suppliers (paid below
                #     via the _t16 rows, as before);
                #   - margin_on_sold -> the country government
                #     treasury (the pool's successor as
                #     construction funder). The buyer ALSO pays
                #     margin_on_sold to the company via the spot
                #     sale, so the company must NOT keep the
                #     booking's copy -- :19942, a sold unit is
                #     paid once, by its buyer. (Keeping margin_due
                #     in the company double-pays margin_on_sold
                #     -- booking + sale -- and starves
                #     construction funding.)
                # The company keeps margin (net). No separate
                # receipt leg: the booking already put margin_due
                # in company cash, and this washout leaves margin.
                _wash_country = (get_registry(cw).country_of_town(op.town)
                                 or "")
                _wash_entry = (get_registry(cw).entries.get(_wash_country)
                               if _wash_country else None)
                _wash_gov = (_wash_entry.government_id
                             if _wash_entry is not None
                             else f"town_{op.town.lower()}")
                if _ba4_off(cw):
                    if margin_on_sold != 0.0:
                        cw._credit_government(_wash_gov, margin_on_sold)
                    comp.cash -= (margin_on_sold + _t16_draw_cost)
                # BA4 P3: washout abolished, zero margin cash.
                # Seller already received paid margin in price.
                _neg_basis = margin if _ba4_off(cw) else margin
                if op.kind in ("mine", "farm") and _neg_basis < 0:
                    # Mines and farms are cost centres by backbone
                    # design (construction.py: "their value is in
                    # enabling downstream production; the site
                    # sponsor absorbs the deficit"). The deficit
                    # is therefore a documented sponsor subsidy,
                    # not company insolvency: the site sponsor
                    # (the town government -- mine/farm take the
                    # government-primary rule) pays the shortfall
                    # in full (uncapped, deficit by design), the
                    # mine's / farm's cash stays at 0. Without
                    # this, every mine bankrupts in days and the
                    # material chain collapses -- which is exactly
                    # what an early version of this layer did, and
                    # what farms did before this branch was
                    # extended to them (day-57 farms bankrupting
                    # by day 70 in the first food-chain run).
                    # The company already holds margin (net) from
                    # the booking minus the washout above, so only
                    # the subsidy itself is added here (the live
                    # code's `margin + subsidy` receipt counted a
                    # margin leg the booking had not yet paid).
                    _sgov_kind = (op.sponsor_kind or "government")
                    _sgov_id = (op.sponsor_id
                                or f"town_{op.town.lower()}")
                    if _ba4_off(cw):
                        subsidy = -margin
                        _sb, _sa = cw._debit_sponsor(
                            _sgov_kind, _sgov_id, op.town, subsidy)
                        comp.cash += subsidy
                    else:
                        # Panel 6448 C: cap = |negative sold|,
                        # debit == credit, excess seller-borne.
                        subsidy, _sb, _sa = ba4_sponsor_subsidy(
                            cw, comp, margin, margin_on_sold,
                            cw._debit_sponsor, _sgov_kind, _sgov_id,
                            op.town)
                    cw.record_sponsor_decision(
                        day=self.day, site_id=op.entity_id,
                        site_kind=op.kind, town=op.town,
                        country_id=_wash_country, permit_id="",
                        sponsor_id=_sgov_id, sponsor_kind=_sgov_kind,
                        rule_fired=(op.sponsor_rule
                                    or "government-primary"),
                        decision_kind="subsidy", amount=subsidy,
                        sponsor_cash_before=_sb, sponsor_cash_after=_sa,
                        formed_reason=op.formed_reason)
                    self.mine_subsidies_total += subsidy
                    comp.revenue_total += max(0.0, margin + subsidy)
                    _withholding = self._levy_taxes(
                        comp, margin + subsidy, wage_bill,
                        0.0 if not _ba4_off(cw) else margin * 0.11)
                else:
                    comp.revenue_total += margin
                    flat = 0.0 if not _ba4_off(cw) else margin * 0.11
                    _withholding = self._levy_taxes(
                        comp, margin, wage_bill, flat)
                # Transform-16020 Q1(b) split: the recorded input
                # cost goes to the SUPPLIER's owning company cash
                # (company_for_source, never op.cash), per input,
                # from the day's draw record. The margin above went
                # to the buyer company; capital was debited gross.
                # The supplier receipt is a pass-through of input
                # cost, not profit: cash + revenue_total, no tax
                # levy on it (the fiscal base is the netted margin,
                # unchanged). Mine/farm operations never draw
                # (their output is not a transform), so their
                # subsidy branch above is untouched.
                if _t16_draw_cost > 0.0:
                    _t16_rows = getattr(cw, "_t16_credit_rows", None)
                    if _t16_rows is None:
                        _t16_rows = cw._t16_credit_rows = []
                    for _item, _d in sorted(
                            _t16_ent.get("draws", {}).items()):
                        _sup = self.registry.company_for_source(
                            _d["supplier_eid"])
                        if _sup is None:
                            continue  # BA4 P4 supplier None zero
                        _cost = float(_d["cost"])
                        if _ba4_off(cw):
                            _paid_draw = _cost
                            _sup.cash += _paid_draw
                            _sup.revenue_total += _paid_draw
                        else:
                            _paid_draw = ba4_pay_draw(
                                cw, comp, _sup, _cost, int(self.day),
                                op.town, _item)
                        _t16_rows.append({
                            "day": int(self.day),
                            "operation_id": op.entity_id,
                            "town": op.town,
                            "input": _item,
                            "qty": float(_d["qty"]),
                            "cost": _cost,
                            "paid": _paid_draw,
                            "payer_company_id": comp.entity_id,
                            "supplier_town": _d["supplier_town"],
                            "supplier_eid": _d["supplier_eid"],
                            "supplier_company_id": _sup.entity_id})
                # Lane B R5 (register 6303): atomic
                # un-net+debit net after the cash withholding
                # levy; see _lane_b_ops_leg.
                _leg = self._lane_b_ops_leg(
                    comp, op.town, wage_bill, _withholding)
                _ops_bill.update({
                    "withholding": float(_withholding),
                    "net_due": _leg["net_due"],
                    "unpaid": _leg["unpaid"],
                    "debit": _leg["debit"],
                    "unnet": _leg["unnet"]})
                self._record_wage_trace(
                    "ops", op.town, wage_bill, _withholding,
                    _leg["proved"], _leg["reason"],
                    net_credited=_leg["net_credited"],
                    unpaid=_leg["unpaid"], debit=_leg["debit"],
                    unnet=_leg["unnet"])
                self._trade_power_debit(op, comp)
        # :23601 closure true-up: sales whose operation closed
        # before the next day's margin booking have no next-day row;
        # book the clawback rows here, after the loop netted
        # yesterday's sales for the operations still present.
        self._book_closure_true_ups()

        # Service companies.
        from world_sim.services import SERVICE_NEEDS as _NEEDS
        for biz in self.svc.businesses:
            comp = self.registry.company_for_source(biz.entity_id)
            if comp is None:
                continue
            if biz.status != "operating":
                comp.status = "closed" if biz.status == "closed" else comp.status
                continue
            # Public service businesses (libraries) are
            # government-funded: their cost is paid by the town
            # government in the backbone, their cash never moves,
            # they pay no profit tax, and they are exempt from
            # bankruptcy (they close only via the backbone's
            # low-days rule).  Treating their government cost as
            # a company wage bill would bankrupt every library.
            if _NEEDS[biz.need].funding == "public":
                comp.workforce = biz.staff
                continue
            comp.workforce = biz.staff
            rev_day = biz.revenue_total - self._biz_rev_snapshot.get(biz.entity_id, 0.0)
            cost_day = biz.cost_total - self._biz_cost_snapshot.get(biz.entity_id, 0.0)
            flat_day = rev_day * 0.11
            wage_day = max(0.0, cost_day - flat_day)
            # biz.cash already moved by revenue - wages - flat tax,
            # but company cash is separate: it receives revenue
            # minus wages (the flat tax is reversed out of
            # government revenue in _levy_taxes, not paid again).
            # Net: company cash += revenue - wages - bracket - personal.
            comp.cash += rev_day - wage_day
            comp.revenue_total += rev_day
            comp.wages_total += wage_day
            profit_day = rev_day - wage_day
            _withholding = self._levy_taxes(
                comp, profit_day, wage_day, flat_day,
                withholding_in_wage_bill=True)
            # Wage trace (household cash): wage_day leaves company
            # cash; withholding leaves to governments in the levy.
            self._record_wage_trace(
                "services", comp.town, wage_day, _withholding, True,
                "wage leaves company cash; withholding levied in same call")
            # P1b: per-payment bill for the family credit. The
            # workforce split (1.0 x wage_day) is a decomposition
            # placeholder the builder must replace with the live
            # headcount split; employer, town, amount, withholding
            # are exact. wage_service validates amount ==
            # workforce * wage_rate, which 1.0 x amount satisfies.
            # VP1 (live headcount split): workforce is the live
            # headcount (comp.workforce = biz.staff); wage_day is
            # a cost residual, so the per-worker rate is derived
            # (round-trip error ~1 ULP, far inside the 1e-9
            # validator); staff 0 keeps the 1.0 placeholder.
            _wf = float(comp.workforce)
            _wr = float(wage_day) / _wf if _wf > 0.0 else float(wage_day)
            _wf = _wf if _wf > 0.0 else 1.0
            self.wage_payment_bills_today.append({
                "day": int(self.day), "employer_id": str(comp.entity_id),
                "employer_name": str(comp.name), "employer_kind": "services",
                "town": str(comp.town), "workforce": _wf,
                "wage_rate": _wr, "amount": float(wage_day),
                "withholding": float(_withholding)})
        # Lantern companies: cash delta is their operating flow.
        # They are NOT bracket-taxed in this build (their cash
        # model predates the tax layer and includes large starting
        # balances); this limitation is stated in the run summary.
        lan = getattr(self.base.uw, "lantern", None)
        companies = getattr(lan, "companies", {}) if lan is not None else {}
        if isinstance(companies, dict):
            for cid, lco in companies.items():
                comp = self.registry.company_for_source(str(cid))
                if comp is None:
                    continue
                delta = getattr(lco, "cash", 0.0) - self._lantern_cash_snapshot.get(str(cid), 0.0)
                comp.cash += delta
                comp.revenue_total += max(0.0, delta)

        # Corporation cover BEFORE distress: a member with a
        # corporation that has cash is rescued by the corporation
        # first, and only bankrupts if the corporation cannot cover
        # it either.  (Running this after distress would bankrupt
        # members that their own corporation could have saved.)
        self._corp_cash_moves()
        # Distress / bankruptcy (proved in tests; may fire in run).
        # Step 3 FIRMS (6284): grid generators enter distress
        # like every other firm -- sustained negative cash
        # retires the plant (estate row in _bankrupt, salvage/
        # displaced via _close_operation, replacement via
        # try_form_generator + F1 gate). Grid distributor stays
        # exempt, named utility-of-last-resort: its replacement
        # is shortfall-gated and closure could strand the
        # household power-paid leg with no re-formation;
        # re-panel if its cash is negative >= grace days.
        # A market distributor carries no source_id: standalone,
        # distress like any other company (Gap 2).
        for comp in self.operating_companies():
            if comp.kind == "distributor" and comp.source_id:
                continue
            if (comp.kind == "generator" and comp.source_id
                    and getattr(self, "_firms_off", False)):
                continue
            if comp.cash < 0:
                comp.distress_days += 1
                if comp.distress_days == 1:
                    comp.status = "distressed"
                    self.events.append(
                        f"day {self.day}: {comp.name} in distress "
                        f"(cash ${comp.cash:,.2f})")
            else:
                comp.distress_days = 0
                if comp.status == "distressed":
                    comp.status = "operating"
            if comp.distress_days >= DISTRESS_GRACE_DAYS:
                self._bankrupt(comp, f"insolvent for {DISTRESS_GRACE_DAYS} days")

        self._try_form_corporations()
        self._update_budgets()
        # Bankruptcies in this merge closed backbone operations
        # after the pre-merge closure record: record their
        # demolition debris now (deduplicated by _record_closures).
        self._record_closures()

    # :23601 terminal/closure margin true-up ----------------------
    def _book_true_up_row(self, sale_day: int, op_id: str, town: str,
                          sold_qty: float, margin_rate: float,
                          kind: str, contract_qty: float = 0.0,
                          distributor_qty: float = 0.0,
                          distributor_2b_qty: float = 0.0
                          ) -> Dict[str, object]:
        """Book one true-up margin row and claw the margin back.

        A true-up row nets a (sale_day, operation) pair whose sales
        never got a next-day ordinary row: the operation closed
        before the next day's margin booking ("closure", booked by
        _book_closure_true_ups in _merge_day) or the run ended on
        the sale day ("terminal", booked once by true_up_terminal
        from the runner). margin_due is 0.0: the margin was already
        paid to the company when the sale day's output was booked
        (the construction earnings booking); the row records only
        the clawback of the margin on the sold part.
        margin_paid_to_company is negative on_sold: the country
        government treasury is credited back (the pool's successor
        -- the same destination as the washout's margin_on_sold,
        so a closed op's true-up and an operating op's washout
        agree; without this row the margin is paid twice --
        :23601). The clawback is a booking transfer, not a profit
        event: no _levy_taxes call, tax stays as paid. The closed
        company's cash balance persists on its record (the
        bankruptcy write-off is a log line only), so the debit
        lands there like on any operating company; no money is
        created or destroyed (treasury + company cash unchanged in
        total). The formula is sign-agnostic: a negative-margin
        operation's negative on_sold credits its cash and debits
        the treasury.
        """
        on_sold = float(sold_qty) * float(margin_rate)
        row: Dict[str, object] = {
            "day": int(sale_day), "operation_id": str(op_id),
            "town": str(town), "output_basis": "",
            "margin_rate": float(margin_rate),
            "margin_due": 0.0, "sold_qty": float(sold_qty),
            "margin_on_sold": on_sold,
            "margin_paid_to_company": (
                on_sold if not _ba4_off(self.cw) else -on_sold),
            "margin_unsold_unpaid": -on_sold,
            "margin_paid_sold": (
                on_sold if not _ba4_off(self.cw) else -on_sold),
            "margin_unpaid_sold": 0.0,
            "true_up": kind,
            "contract_sold_qty": float(contract_qty),
            "distributor_sold_qty": float(distributor_qty),
            "distributor_2b_qty": float(distributor_2b_qty),
        }
        self.spot_margin_rows.append(row)
        self.cw.spot_margin_rows = self.spot_margin_rows
        comp = self.registry.company_for_source(str(op_id))
        if comp is None:
            raise ValueError(
                f"true-up {kind}: no company for operation {op_id}")
        if _ba4_off(self.cw):
            comp.cash -= on_sold
            _tu_country = (get_registry(self.cw).country_of_town(str(town))
                           or "")
            _tu_entry = (get_registry(self.cw).entries.get(_tu_country)
                         if _tu_country else None)
            _tu_gov = (_tu_entry.government_id if _tu_entry is not None
                       else f"town_{str(town).lower()}")
            if on_sold != 0.0:
                self.cw._credit_government(_tu_gov, on_sold)
        # BA4 P3: true-up clawback abolished, zero margin cash.
        return row

    def _book_closure_true_ups(self) -> None:
        """Book closure true-up rows for yesterday's sales of closed operations.

        Runs at the end of the margin loop in _merge_day, when the
        loop has just netted yesterday's sales for the operations
        still present. A (sale_day, operation) pair is unnetted when
        the operation closed before this day's booking: backbone
        closures (_allocation_and_closures) happen before _merge_day
        each day, and distress bankruptcies close operations after
        the margin loop, so either path leaves the last sale day's
        sales without a next-day row. The booking is coverage-rule
        based, not path-based: for every (operation, qty) in the
        union of cw.spot_sold_prev_day, cw.contract_sold_prev_day
        and cw.distributor_bought_prev_day it nets qty minus
        whatever today's ordinary row already covered (a capped
        row's remainder, not a duplicate), priced at the
        operation's last margin row's rate and town. Phase 2b is
        NOT in the union: never netted, nothing to claw back
        (panel 3410-3423, B 5-0). A pair with no margin-row
        history has no rate
        to price with and is skipped here; MarketWorld.validate()'s
        coverage check flags it loudly instead of passing silently.
        Each (sale_day, operation) gets at most one true-up row.
        """
        # :23625: the sold reference is the union of the three
        # netted legs (spot + contract flow + Phase 2 buys), with
        # the per-leg split kept so the clawback row carries the
        # same leg columns as an ordinary row.
        _spot_prev = getattr(self.cw, "spot_sold_prev_day", None) or {}
        _contract_prev = getattr(
            self.cw, "contract_sold_prev_day", None) or {}
        _dist2_prev = getattr(
            self.cw, "distributor_bought_prev_day", None) or {}
        if not _ba4_off(self.cw):
            _d2b = getattr(
                self.cw, "distributor_bought_2b_prev_day", None) or {}
            _dist2_prev = dict(_dist2_prev)
            for _k, _v in _d2b.items():
                _dist2_prev[_k] = _dist2_prev.get(_k, 0.0) + float(_v)
        _legs: Dict[str, Tuple[float, float, float]] = {}
        for _oid, _q in _spot_prev.items():
            _a, _b, _c = _legs.get(str(_oid), (0.0, 0.0, 0.0))
            _legs[str(_oid)] = (_a + float(_q), _b, _c)
        for _oid, _q in _contract_prev.items():
            _a, _b, _c = _legs.get(str(_oid), (0.0, 0.0, 0.0))
            _legs[str(_oid)] = (_a, _b + float(_q), _c)
        for _oid, _q in _dist2_prev.items():
            _a, _b, _c = _legs.get(str(_oid), (0.0, 0.0, 0.0))
            _legs[str(_oid)] = (_a, _b, _c + float(_q))
        sold_prev = {oid: sum(v) for oid, v in _legs.items()}
        if not sold_prev:
            return
        sale_day = int(self.day) - 1
        today_rows: Dict[str, Dict[str, object]] = {}
        last_row: Dict[str, Dict[str, object]] = {}
        booked = set()
        for r in self.spot_margin_rows:
            oid = str(r["operation_id"])
            if r.get("true_up"):
                booked.add((int(r["day"]), oid))
            if int(r["day"]) == int(self.day) and not r.get("true_up"):
                today_rows[oid] = r
            if oid not in last_row or int(r["day"]) > int(last_row[oid]["day"]):
                last_row[oid] = r
        for oid, qty in sorted(sold_prev.items()):
            qty = float(qty)
            if qty <= 0.0:
                continue
            oid = str(oid)
            if (sale_day, oid) in booked:
                continue
            # The remainder's leg split: today's ordinary row took
            # each leg in fixed order (spot, contract, Phase 2),
            # so the remainder per leg is the leg qty minus the
            # row's take on that leg (0.0 when no row booked).
            _s_leg, _c_leg, _d_leg = _legs[oid]
            _t = today_rows.get(oid)
            if _t is not None:
                _cov_c = float(_t.get("contract_sold_qty", 0.0))
                _cov_d = float(_t.get("distributor_sold_qty", 0.0))
                _cov_s = float(_t["sold_qty"]) - _cov_c - _cov_d
            else:
                _cov_s = _cov_c = _cov_d = 0.0
            _rem_s = max(0.0, _s_leg - _cov_s)
            _rem_c = max(0.0, _c_leg - _cov_c)
            _rem_d = max(0.0, _d_leg - _cov_d)
            remainder = _rem_s + _rem_c + _rem_d
            if remainder <= 1e-6:
                continue
            last = last_row.get(oid)
            if last is None:
                continue
            self._book_true_up_row(
                sale_day, oid, str(last["town"]), remainder,
                float(last["margin_rate"]), "closure",
                contract_qty=_rem_c, distributor_qty=_rem_d)

    def true_up_terminal(self, sold_by_op, day: int, contract_by_op=None,
                         distributor_by_op=None) -> Dict[str, object]:
        """Net the final day's sales: the run's terminal true-up.

        Called exactly once by the runner, immediately after the day
        loop and before validation (the admitted single-use
        exception, ruling register 2934-2973). The final day's sales
        have no next-day booking, so without this call the margin on
        them is paid twice (:23601). Books one "terminal" row per
        (day, operation) pair with day == `day` and qty > 0, priced
        at the operation's last margin row's rate and town (or the
        live operation's margin/town when it never had a row), and
        claws the margin back through _book_true_up_row. A pair that
        already has a true-up row is skipped (an operation closing
        on the final day gets one row, not two). Idempotent: a
        second call books nothing. No figures are computed here and
        no CSVs are written; the runner validates afterwards.
        :23625: `sold_by_op` is the SPOT dict; the other netted
        legs arrive via `contract_by_op` / `distributor_by_op`
        (the runner passes the market's three dicts). The union is
        built here; each terminal row carries its leg split (the
        full leg qtys -- no ordinary row exists for the final day).
        Phase 2b is never passed here: never netted, never clawed
        back. Legacy callers passing only the spot dict get leg
        columns of 0.0.
        """
        booked = {(int(r["day"]), str(r["operation_id"]))
                  for r in self.spot_margin_rows if r.get("true_up")}
        last_row: Dict[str, Dict[str, object]] = {}
        for r in self.spot_margin_rows:
            oid = str(r["operation_id"])
            if oid not in last_row or int(r["day"]) > int(last_row[oid]["day"]):
                last_row[oid] = r
        rows_booked = 0
        terminal_total = 0.0
        _contract = contract_by_op or {}
        _dist2 = distributor_by_op or {}
        _pairs: Dict[Tuple[int, str], Tuple[float, float, float]] = {}
        for (d, oid), q in sold_by_op.items():
            _s, _c, _t = _pairs.get((int(d), str(oid)), (0.0, 0.0, 0.0))
            _pairs[(int(d), str(oid))] = (_s + float(q), _c, _t)
        for (d, oid), q in _contract.items():
            _s, _c, _t = _pairs.get((int(d), str(oid)), (0.0, 0.0, 0.0))
            _pairs[(int(d), str(oid))] = (_s, _c + float(q), _t)
        for (d, oid), q in _dist2.items():
            _s, _c, _t = _pairs.get((int(d), str(oid)), (0.0, 0.0, 0.0))
            _pairs[(int(d), str(oid))] = (_s, _c, _t + float(q))
        for (d, oid), (_s_leg, _c_leg, _d_leg) in sorted(_pairs.items()):
            if int(d) != int(day):
                continue
            qty = _s_leg + _c_leg + _d_leg
            if float(qty) <= 0.0:
                continue
            oid = str(oid)
            if (int(day), oid) in booked:
                continue
            last = last_row.get(oid)
            if last is not None:
                rate = float(last["margin_rate"])
                town = str(last["town"])
            else:
                live = self.cw.operations.get(oid)
                if live is None:
                    raise ValueError(
                        f"true-up terminal: no margin rate for {oid} on day {day}")
                rate = float(live.margin)
                town = str(live.town)
            self._book_true_up_row(int(day), oid, town, float(qty), rate,
                                   "terminal", contract_qty=_c_leg,
                                   distributor_qty=_d_leg)
            terminal_total += float(qty) * rate
            rows_booked += 1
        return {"rows_booked": rows_booked, "terminal_total": terminal_total}

    def _update_budgets(self) -> None:
        """Company budget plans (daily) and corporation sums.

        Planned revenue: construction = capacity x margin;
        service = staff x rate_per_worker x base_price (from
        SERVICE_NEEDS); utility/waste = staff x rate x price
        (utility specs / $2 per hauled unit); grid = current cash
        delta is volatile, so grid budgets use 0 revenue with a
        note in Companies.md; lantern = 0 (pre-existing chain,
        its own planning, not this layer).  Planned wages =
        workforce/staff x $2/day — DELIBERATELY kept at the flat
        rate under the wage backbone (design §1e): the plan is
        the flat-wage baseline, so the budget variance check
        (actual > planned x 1.20 triggers hiring restraint) now
        also fires on wage-driven variance, which is the
        intended interaction, not a bug.  Actual wage bills in
        the merge use the clearing wage; only the plan stays
        flat.  The waste-hauling revenue formula (staff x 5.0 x
        2.0) is a fee formula, not a wage — never converted.
        Maintenance = $5/day for
        utilities, else 0; planned tax = 21% of max(0, revenue -
        wages - maintenance) for taxable companies; planned
        investment = daily equivalent of the weekly reinvestment
        rule (10% of cash above $500, /7) when cash > $500.
        Actuals in Companies.md are daily averages (totals /
        days operating), variance = actual - planned.
        """
        for comp in self.registry.companies.values():
            if comp.status == "closed":
                continue
            revenue = 0.0
            wages = 0.0
            maintenance = 0.0
            if comp.kind == "construction":
                op = self.cw.operations.get(comp.source_id)
                if op is not None:
                    revenue = op.capacity * op.margin
                wages = comp.workforce * WAGE_PER_DAY
            elif comp.kind == "service":
                biz = next((b for b in self.svc.businesses
                            if b.entity_id == comp.source_id), None)
                if biz is not None:
                    need = SERVICE_NEEDS.get(biz.need)
                    if need is not None:
                        revenue = biz.staff * need.rate_per_worker * need.base_price
                    wages = biz.staff * WAGE_PER_DAY
            elif comp.kind.startswith("utility_"):
                spec = self._utility_specs().get(
                    comp.kind.replace("utility_", ""))
                if spec is not None:
                    revenue = comp.capacity * spec["price"]
                wages = comp.staff * WAGE_PER_DAY
                maintenance = 5.0
            elif comp.kind == "waste_hauling":
                revenue = comp.staff * 5.0 * 2.0
                wages = comp.staff * WAGE_PER_DAY
            comp.budget_revenue_day = revenue
            comp.budget_wages_day = wages
            comp.budget_maintenance_day = maintenance
            _biz = next((b for b in self.svc.businesses
                         if b.entity_id == comp.source_id), None)
            _is_public_service = (
                comp.kind == "service" and _biz is not None
                and SERVICE_NEEDS.get(_biz.need) is not None
                and SERVICE_NEEDS[_biz.need].funding == "public")
            if comp.kind in ("lantern",) or _is_public_service:
                # Libraries pay no profit tax; lantern companies
                # are not bracket-taxed in this build.
                comp.budget_tax_day = 0.0
            else:
                comp.budget_tax_day = CORPORATE_TAX_RATE * max(
                    0.0, revenue - wages - maintenance)
            comp.budget_investment_day = (
                0.10 * max(0.0, comp.cash - 500.0) / 7.0
                if comp.cash > 500.0 and comp.kind != "lantern" else 0.0)
        for corp in self.registry.corporations.values():
            members = [self.registry.companies[m] for m in corp.member_ids
                       if m in self.registry.companies]
            corp.budget_revenue_day = sum(m.budget_revenue_day for m in members)
            corp.budget_wages_day = sum(m.budget_wages_day for m in members)
            corp.budget_maintenance_day = sum(m.budget_maintenance_day for m in members)
            corp.budget_tax_day = sum(m.budget_tax_day for m in members)
            corp.budget_investment_day = sum(m.budget_investment_day for m in members)

    def _bankrupt(self, comp: Company, reason: str) -> None:
        """Close a company: workers displaced (not deleted),
        shareholders lose remaining value (logged by the
        exchange layer, which delists it), listing removed there.
        """
        comp.status = "closed"
        # Step 3 FIRMS estate filing (6284, generator only):
        # negative cash is a filed write-off, never silent,
        # minted, pooled, or treasury-credited. Company and
        # operation ledgers both named (mirror delta means
        # they diverge); balances persist on the closed
        # company record, the operation record is deleted by
        # _close_operation below. Lazy rows: checkpoint HELD.
        if comp.kind == "generator" and comp.source_id:
            _op = self.cw.operations.get(comp.source_id)
            _op_cash = float(_op.cash) if _op is not None else 0.0
            _rows = getattr(self, "firm_estate_rows_cum", None)
            if _rows is None:
                _rows = self.firm_estate_rows_cum = []
            _rows.append({
                "day": int(self.day), "town": str(comp.town),
                "company_id": str(comp.entity_id),
                "kind": str(comp.kind),
                "source_id": str(comp.source_id),
                "comp_cash": float(comp.cash),
                "op_cash": _op_cash,
                "comp_writeoff": -min(float(comp.cash), 0.0),
                "op_writeoff": -min(_op_cash, 0.0),
                "distress_days": int(comp.distress_days),
                "reason": str(reason)})
        # Close the underlying backbone entity too, so it stops
        # generating margins/revenue and its workers are displaced
        # by the backbone's own closure machinery (not deleted).
        if comp.kind in ("construction", "generator", "distributor"):
            op = self.cw.operations.get(comp.source_id)
            if op is not None:
                self.cw._close_operation(op, "bankruptcy: company insolvent")
        elif comp.kind == "service":
            biz = next((b for b in self.svc.businesses
                        if b.entity_id == comp.source_id), None)
            if biz is not None and biz.status == "operating":
                self.svc._close_business(biz, "bankruptcy: company insolvent")
        led = self.cw.ledgers.get(comp.town)
        if led is not None and comp.kind == "service":
            led.employed_lab = max(0.0, led.employed_lab - comp.staff_lab)
            led.employed_skilled = max(0.0, led.employed_skilled - comp.staff_skilled)
        self.events.append(
            f"day {self.day}: BANKRUPTCY: {comp.name} ({comp.town}) "
            f"closed: {reason}; workforce {comp.workforce:.0f} displaced, "
            f"not deleted; remaining cash ${comp.cash:,.2f} written off")
        # Exchange delisting is handled by the exchange layer's
        # own bankruptcy hook (it reads company status each day).

    # -- utilities ----------------------------------------------------------
    def _advance_one_utility(self, town, kind, spec, util,
                             allow_defer: bool = True) -> str:
        """Advance one building utility a day; returns "advanced" |
        "stalled" | "deferred". Lumber+metal warehouse lane (Q1
        rule 9): lumber + metal are bought from the town's
        warehouses (a real sale at clearing + delivery fee), not
        drawn from the country pool. No warehouse stock -> the
        premises defers (no stall recorded) when allow_defer, for
        a same-day retry after the afternoon warehouse buy; the
        $500 seed is paid on the first successful draw day (Q2b
        "hold seed"). TC7 double-count lane: housing_material is
        bought from the town's warehouses the same way. Body is
        the former _step_utilities building
        branch, unchanged for non-deferred paths."""
        # Lumber+metal warehouse lane (Q1 rule 9): lumber +
        # metal are bought from the town's warehouses (a real
        # sale at clearing + delivery fee), not drawn from the
        # country pool. No warehouse stock -> the premises
        # stalls the day (no draws, no decrement), like the
        # courts stall.
        if (self.cw.warehouse_stock_in_town(
                town, "lumber") + 1e-9 < 2.0
                or self.cw.warehouse_stock_in_town(
                    town, "metal") + 1e-9 < 1.0
                or self.cw.warehouse_stock_in_town(
                    town, "housing_material") + 1e-9 < 2.0):
            # A lumber/metal/housing_material-only shortage defers to the
            # post-buy retry instead of stalling -- the
            # warehouse buy lands this afternoon. No stall is
            # recorded on deferral.
            if allow_defer:
                self.cw._defer_warehouse_draw("CompaniesWorld",
                                            util.company_id)
                return "deferred"
            util.premises_stalled_days += 1
            return "stalled"
        # Capital-pool replacement: the town government pays
        # the $200/3-per-day premises (uncapped), recorded as a
        # "premises" row.
        _pgov = f"town_{town.lower()}"
        _pb, _pa = self.cw._debit_sponsor(
            "government", _pgov, town, 200.0 / 3.0)
        self.cw.record_sponsor_decision(
            day=self.day, site_id=util.company_id,
            site_kind=util.kind, town=town,
            country_id=self.cw._country_of_town(town), permit_id="",
            sponsor_id=_pgov, sponsor_kind="government",
            rule_fired="government-primary", decision_kind="premises",
            amount=200.0 / 3.0, sponsor_cash_before=_pb,
            sponsor_cash_after=_pa, formed_reason="")
        if not util.seed_paid:
            # The $500 seed is paid now, on the first day the
            # warehouse has stock -- the company buys its first
            # 2.0 lumber + 1.0 metal today and settles them today.
            # Capital-pool replacement: the town government pays
            # (uncapped), recorded as a "seed" row.
            _ugov = f"town_{town.lower()}"
            _ub, _ua = self.cw._debit_sponsor(
                "government", _ugov, town, 500.0)
            self.cw.record_sponsor_decision(
                day=self.day, site_id=util.company_id,
                site_kind=util.kind, town=town,
                country_id=self.cw._country_of_town(town), permit_id="",
                sponsor_id=_ugov, sponsor_kind="government",
                rule_fired="government-primary", decision_kind="seed",
                amount=500.0, sponsor_cash_before=_ub,
                sponsor_cash_after=_ua, formed_reason="")
            self.registry.companies[util.company_id].cash += 500.0
            util.seed_paid = True
        self.cw.draw_from_warehouses(
            town, "lumber", 2.0, "company", util.company_id)
        self.cw.draw_from_warehouses(
            town, "metal", 1.0, "company", util.company_id)
        self.cw.draw_from_warehouses(
            town, "housing_material", 2.0, "company", util.company_id)
        util.premises_days_remaining -= 1
        if util.premises_days_remaining <= 0:
            comp = self.registry.companies[util.company_id]
            lab, sk = self.svc._hire_staff(town, spec["staff"], 0.30)
            comp.staff_lab, comp.staff_skilled = lab, sk
            comp.staff = lab + sk
            comp.workforce = comp.staff
            comp.capacity = comp.staff * spec["rate"]
            util.status = "operating" if comp.staff > 0 else "closed"
            util.formed_day = self.day
            self.events.append(
                f"day {self.day}: {kind} utility operating in "
                f"{town}: staff {comp.staff:.0f}, capacity "
                f"{comp.capacity:.0f} units/day")
        return "advanced"

    def _advance_one_waste_hauler(self, hauler,
                                  allow_defer: bool = True) -> str:
        """Advance one building waste hauler a day; returns
        "advanced" | "stalled" | "deferred". Lumber+metal
        warehouse lane (Q1 rule 9): lumber + metal are bought
        from the town's warehouses (a real sale at clearing +
        delivery fee), not drawn from the country pool. No
        warehouse stock -> defer (allow_defer) for a same-day
        retry after the afternoon warehouse buy; the $500 seed
        is paid on the first successful draw day. Body is the
        former _step_waste_hauling building branch."""
        comp = self.registry.companies[hauler.company_id]
        if (self.cw.warehouse_stock_in_town(
                hauler.town, "lumber") + 1e-9 < 2.0 / 3.0
                or self.cw.warehouse_stock_in_town(
                    hauler.town, "metal") + 1e-9 < 2.0 / 3.0):
            if allow_defer:
                self.cw._defer_warehouse_draw("CompaniesWorld",
                                            hauler.company_id)
                return "deferred"
            hauler.premises_stalled_days += 1
            return "stalled"
        # Capital-pool replacement: the town government pays
        # the $50/day premises (uncapped) and the $500 seed, each
        # recorded as a SponsorDecision row.
        _hgov = f"town_{hauler.town.lower()}"
        _hb, _ha = self.cw._debit_sponsor(
            "government", _hgov, hauler.town, 50.0)
        self.cw.record_sponsor_decision(
            day=self.day, site_id=hauler.company_id,
            site_kind="waste_hauling", town=hauler.town,
            country_id=self.cw._country_of_town(hauler.town),
            permit_id="", sponsor_id=_hgov, sponsor_kind="government",
            rule_fired="government-primary", decision_kind="premises",
            amount=50.0, sponsor_cash_before=_hb,
            sponsor_cash_after=_ha, formed_reason="")
        if not hauler.seed_paid:
            _hb2, _ha2 = self.cw._debit_sponsor(
                "government", _hgov, hauler.town, 500.0)
            self.cw.record_sponsor_decision(
                day=self.day, site_id=hauler.company_id,
                site_kind="waste_hauling", town=hauler.town,
                country_id=self.cw._country_of_town(hauler.town),
                permit_id="", sponsor_id=_hgov, sponsor_kind="government",
                rule_fired="government-primary", decision_kind="seed",
                amount=500.0, sponsor_cash_before=_hb2,
                sponsor_cash_after=_ha2, formed_reason="")
            comp.cash += 500.0
            hauler.seed_paid = True
        self.cw.draw_from_warehouses(
            hauler.town, "lumber", 2.0 / 3.0, "company",
            hauler.company_id)
        self.cw.draw_from_warehouses(
            hauler.town, "metal", 2.0 / 3.0, "company",
            hauler.company_id)
        hauler.premises_days_remaining -= 1
        if hauler.premises_days_remaining <= 0:
            lab, sk = self.svc._hire_staff(hauler.town, 3, 0.20)
            comp.staff_lab, comp.staff_skilled = lab, sk
            comp.staff = lab + sk
            comp.workforce = comp.staff
            # Capacity 5 units/staff/day (not 3): at 3,
            # haulers were always exhausted by site and
            # demolition refuse, so household overflow
            # (last in priority) was never hauled at all.
            comp.capacity = comp.staff * 5.0
            hauler.status = "operating" if comp.staff > 0 else "closed"
            hauler.formed_day = self.day
            self.events.append(
                f"day {self.day}: waste-hauling business operating "
                f"in {hauler.town}: staff {comp.staff:.0f}, "
                f"capacity {comp.capacity:.1f} units/day")
        return "advanced"

    def _retry_deferred_warehouse_draw(self, record) -> str:
        """Retry one deferred COMPANIES premises draw (utility or
        waste hauler) with allow_defer=False (a lumber/metal short
        now is a real stall). Returns the _advance_one_* outcome.
        The record's entity_id is the premises company id."""
        util = next((u for u in self.utilities
                     if u.company_id == record.get("entity_id", "")), None)
        if util is not None:
            spec = self._utility_specs().get(util.kind)
            if spec is None:
                return "stalled"
            return self._advance_one_utility(util.town, util.kind,
                                             spec, util,
                                             allow_defer=False)
        hauler = next((h for h in self.waste_haulers
                       if h.company_id == record.get("entity_id", "")),
                      None)
        if hauler is not None:
            return self._advance_one_waste_hauler(hauler,
                                                  allow_defer=False)
        return "stalled"

    def _utility_specs(self) -> Dict[str, dict]:
        return {
            "water": {"per_capita": 0.01, "per_enterprise": 1.0,
                      "rate": 30.0, "price": 0.50, "staff": 5},
            "sewage": {"per_capita": 0.008, "per_enterprise": 0.5,
                       "rate": 20.0, "price": 0.40, "staff": 5},
            "garbage": {"per_capita": 0.005, "per_enterprise": 0.3,
                        "rate": 15.0, "price": 0.50, "staff": 5},
        }

    def _utility_demand(self, kind: str, town: str) -> float:
        spec = self._utility_specs()[kind]
        ops = sum(1 for e in self.cw.operations.values() if e.town == town)
        # Registry (phase 2): town population from the cw Town
        # object (union towns), not the first entry literal view.
        pop = self.cw.towns[town].population if town in self.cw.towns \
            else TOWN_POPULATION[town]
        return pop * spec["per_capita"] + ops * spec["per_enterprise"]

    def _step_utilities(self) -> None:
        specs = self._utility_specs()
        for town in self.cw.towns:
            ops_here = sum(1 for e in self.cw.operations.values() if e.town == town)
            for kind, spec in specs.items():
                util = next((u for u in self.utilities
                             if u.town == town and u.kind == kind), None)
                # A closed utility is removed so a replacement can
                # form organically (same proto + premises rules);
                # otherwise a town that lost its garbage utility
                # could never get another one.
                if util is not None and util.status == "closed":
                    self.utilities.remove(util)
                    self.utility_proto_days[(town, kind)] = 0
                    util = None
                if util is None:
                    if ops_here >= 5:
                        key = (town, kind)
                        self.utility_proto_days[key] = self.utility_proto_days.get(key, 0) + 1
                        if self.utility_proto_days[key] >= 3:
                            # Municipal public works: premises paid
                            # by the town government, staff from
                            # the town labour pool.
                            gov = self.gov.governments.get(f"town_{town.lower()}")
                            comp = Company(
                                entity_id=self.registry._next_id("company"),
                                name=f"{town} {kind.title()} Utility",
                                town=town, kind=f"utility_{kind}",
                                sector="utilities", formed_day=self.day)
                            self.registry.add(comp)
                            util = Utility(company_id=comp.entity_id, kind=kind,
                                           town=town, status="building",
                                           proto_day=self.day)
                            self.utilities.append(util)
                            self.events.append(
                                f"day {self.day}: {kind} utility premises "
                                f"building in {town} (public works, "
                                f"town government funded)")
                    continue
                if util.status == "building":
                    self._advance_one_utility(town, kind, spec, util)
                    continue
                if util.status != "operating":
                    continue
                comp = self.registry.companies[util.company_id]
                demand = self._utility_demand(kind, town)
                delivered = min(comp.capacity, demand)
                shortfall = max(0.0, demand - delivered)
                # Privatised utilities charge a 20% private markup
                # (see _step_privatisation); public utilities charge
                # the spec price. P2 wiring: water scarcity raises
                # the price through the environment layer's
                # published utility multiplier (1.0 when the
                # environment step has not published one).
                scarcity = getattr(
                    self.cw, "env_utility_multiplier_by_town", {}).get(
                        town, 1.0)
                price = spec["price"] * util.price_multiplier * scarcity
                revenue = delivered * price
                # Wage backbone: operative blended wage for the
                # utility's town (cash deduction, clearing wage).
                wages = comp.staff * _wage_for(self.cw, town)
                maintenance = 5.0
                comp.cash += revenue - wages - maintenance
                comp.revenue_total += revenue
                comp.wages_total += wages
                # Municipal utilities pay bracket profit tax like
                # other companies (maintenance is a cost, so
                # profit = revenue - wages - maintenance).
                _withholding = self._levy_taxes(
                    comp, revenue - wages - maintenance, wages, 0.0,
                    withholding_in_wage_bill=True)
                # Wage trace (household cash): wages leave company
                # cash; withholding leaves to governments in levy.
                self._record_wage_trace(
                    "utilities", town, wages, _withholding, True,
                    "wages leave company cash; withholding levied in same call")
                # P1b: per-payment bill for the family credit (see the
                # services site: workforce split is a placeholder).
                # VP1 (live headcount split): exact -- wages =
                # comp.staff * _wage_for(self.cw, town) above.
                self.wage_payment_bills_today.append({
                    "day": int(self.day), "employer_id": str(comp.entity_id),
                    "employer_name": str(comp.name), "employer_kind": "utilities",
                    "town": str(town), "workforce": float(comp.staff),
                    "wage_rate": _wage_for(self.cw, town), "amount": float(wages),
                    "withholding": float(_withholding)})
                comp.delivered_total += delivered
                comp.demand_total += demand
                util.delivered_today = delivered
                util.demand_today = demand
                util.shortfall_today = shortfall
                util.billed_total += revenue
                # Shortfall effects (documented, next-day hooks).
                share = (shortfall / demand) if demand > 0 else 0.0
                if kind == "water":
                    self.water_factor_by_town[town] = 0.5 + 0.5 * (delivered / demand) if demand > 0 else 1.0
                if kind == "sewage":
                    self.svc.health_demand_multiplier = getattr(
                        self.svc, "health_demand_multiplier", {})
                    self.svc.health_demand_multiplier[town] = 1.0 + 0.5 * share
                    self.utility_grievance[town] += share * 0.02
                if kind == "garbage":
                    self.utility_grievance[town] += share * 0.02
                    # TC9: collected garbage is disposed, not
                    # vanished -- the utility's delivered flow
                    # enters the town disposal stock the same day.
                    # Refuse lane: collected garbage enters the
                    # town's disposal yard (household_overflow
                    # stream, form F2) the same day; the yard is
                    # chartered on demand when none has room.
                    if delivered > 0:
                        self._deposit_refuse(
                            town, "household_overflow", delivered)
                        # Delivered garbage bypasses the haul: it is
                        # tracked by the utility's delivered_total
                        # and checked by the TC9 disposal identity,
                        # NOT counted in generated (generated is the
                        # shortfall only -- the flow the hauler
                        # moves -- so generated == hauled +
                        # remaining closes on staging).
                    # GENERALISED HAULING: uncollected household
                    # waste does not vanish -- it becomes hauling
                    # demand (household_overflow stream) for the
                    # generic waste haulers, who haul it to
                    # disposal.  The garbage utility remains the
                    # primary collector; haulers handle overflow.
                    if shortfall > 0:
                        self.town_household_overflow[town] += shortfall
                        self.waste_generated_by_stream["household_overflow"] += shortfall
                        self.refuse_generated_total += shortfall
                    if share > 0.50:
                        auth = self.cw.authorities.get(town)
                        if auth is not None:
                            auth.trust = max(0.0, auth.trust - 0.005)
                # Insolvency failure mode.
                if comp.cash < 0:
                    comp.negative_days += 1
                    if comp.negative_days >= 5:
                        util.status = "closed"
                        comp.status = "closed"
                        led = self.cw.ledgers.get(town)
                        if led is not None:
                            led.employed_lab = max(0.0, led.employed_lab - comp.staff_lab)
                            led.employed_skilled = max(0.0, led.employed_skilled - comp.staff_skilled)
                        self.events.append(
                            f"day {self.day}: {kind} utility in {town} "
                            f"closed insolvent; staff released, delivered 0")
                else:
                    comp.negative_days = 0

    def _step_privatisation(self) -> None:
        """Utility privatisation via government policy change.

        Utilities default to public-leaning (town government-owned
        or government-chartered, town government funded the
        premises).  A policy change -- via faction influence, NOT
        voting -- can convert a utility to private company
        operation.  Trigger (documented, policy-pressure factor,
        NOT a corruption model): the strongest faction's
        influence is >= 0.80 AND the town authority's trust is
        < 0.40.  Corruption as a mechanism is NOT modelled here:
        no bribe, no corrupt actor, no corruption transfer; a
        full corruption model is next-milestone work, and this
        trigger must not be described as corruption.
        Effect: ownership public -> private, billing price x1.20
        (private markup, applied from the next day's billing in
        _step_utilities), and the utility is reported as private
        thereafter.  Privatisation is one-way in this build (no
        renationalisation mechanism is built).
        """
        factions = getattr(self.gov, "factions", {}) or {}
        max_influence = 0.0
        for f in factions.values():
            if isinstance(f, dict):
                max_influence = max(max_influence, f.get("influence", 0.0))
        for util in self.utilities:
            if util.status != "operating" or util.ownership != "public":
                continue
            auth = self.cw.authorities.get(util.town)
            trust = auth.trust if auth is not None else 1.0
            if max_influence >= 0.80 and trust < 0.40:
                util.ownership = "private"
                util.privatised_day = self.day
                util.price_multiplier = 1.20
                self.events.append(
                    f"day {self.day}: {util.kind} utility in "
                    f"{util.town} privatised by policy change "
                    f"(faction influence {max_influence:.2f}, town "
                    f"trust {trust:.2f}; policy, NOT voting; "
                    f"corruption NOT modelled)")

    # -- waste hauling / refuse ----------------------------------------------
    def _generate_industrial_waste(self) -> None:
        """Industrial by-product waste: every operating enterprise
        generates 0.2 units/day of generic by-product waste
        (offcuts, slag, packaging, and similar by-products --
        a rate, not a preset product list) in its town.  This is
        the stream that makes hauling general: it exists whether
        or not any construction is happening, and it flows
        through the same hauling-demand mechanism as construction
        and demolition refuse."""
        ops_by_town: Dict[str, int] = {}
        for op in self.cw.operations.values():
            ops_by_town[op.town] = ops_by_town.get(op.town, 0) + 1
        for town, count in ops_by_town.items():
            gen = INDUSTRIAL_WASTE_RATE * count
            self.town_industrial_waste[town] += gen
            self.waste_generated_by_stream["industrial"] += gen
            self.refuse_generated_total += gen

    def _refuse_from_sites(self) -> None:
        """Generate site refuse from today's materials consumption,
        and demolition debris from today's closures."""
        # Refuse lane: the town pool is deleted, so an opened
        # site's refuse STAYS on site_refuse[sid] (it still needs
        # hauling, it just no longer blocks that site). Nothing is
        # popped here, so opened-site refuse never vanishes (R2);
        # the hauler's site leg resolves its town from the
        # accumulative _site_town_snapshot.
        # Site refuse: 0.50 x materials delivered today per site.
        # (Raised from 0.25: at 0.25 a site's refuse rarely reached
        # the 5-unit stall threshold before the hauler cleared it,
        # so the binding stall effect never fired in the run.)
        for sid, site in self.cw.sites.items():
            today = sum(site.materials_delivered.values())
            prev = self._site_materials_snapshot.get(sid, today)
            consumed = max(0.0, today - prev)
            if consumed > 0:
                gen = SITE_REFUSE_RATE * consumed
                self.site_refuse[sid] = self.site_refuse.get(sid, 0.0) + gen
                self.site_refuse_generated[sid] = (
                    self.site_refuse_generated.get(sid, 0.0) + gen)
                self.waste_generated_by_stream["construction"] += gen
                self.refuse_generated_total += gen
        # Demolition debris: 2.0 x capacity for operations that
        # closed today (present in the snapshot, gone now).
        # Closures are detected in _merge_day via the op-id diff
        # before it is overwritten; see _record_closures().

    def _record_closures(self) -> None:
        """Demolition debris for operations closed this day.

        Capacity is recovered from the pre-step snapshot of
        operations (kept in _op_capacity_snapshot by _snapshot
        via the construction world).  If a capacity cannot be
        recovered, no debris is invented for that closure.
        """
        caps = getattr(self, "_op_capacity_snapshot", {})
        recorded = getattr(self, "_recorded_closures", set())
        for oid in self._op_ids_snapshot - set(self.cw.operations.keys()):
            if oid in recorded:
                continue
            recorded.add(oid)
            cap, town = caps.get(oid, (0.0, ""))
            if cap > 0 and town:
                debris = DEMOLITION_DEBRIS_RATE * cap
                self.town_demolition_refuse[town] += debris
                self.waste_generated_by_stream["demolition"] += debris
                self.refuse_generated_total += debris
                self.events.append(
                    f"day {self.day}: demolition debris {debris:.1f} units "
                    f"in {town} from a closed operation (capacity {cap:.1f})")

    def _total_hauling_demand(self, town: str) -> float:
        """Unmet hauling demand in a town, across ALL waste
        streams -- the general formation signal.  No stream is
        privileged: a town with only industrial waste, or only
        household overflow, forms a hauler on the same threshold
        as a town with only construction refuse."""
        return (self._site_refuse_in_town(town)
                + self.town_demolition_refuse[town]
                + self.town_industrial_waste[town]
                + self.town_household_overflow[town])


    # -- refuse disposal yards (pool-programme item #4) ---------------
    def _site_refuse_in_town(self, town: str) -> float:
        """Site refuse (live + opened sites) in `town`. An opened
        site's town comes from the accumulative snapshot."""
        total = 0.0
        for sid, v in self.site_refuse.items():
            site = self.cw.sites.get(sid)
            if site is not None:
                if site.town == town:
                    total += v
            elif self._site_town_snapshot.get(sid) == town:
                total += v
        return total

    def _refuse_charterer(self, town: str) -> Tuple[str, str]:
        """Yard charterer for `town`: the town government, else the
        country government (gov-missing fallback, form F5). The
        registry always names a country government, so a charterer
        always resolves; a yard is never ownerless."""
        govw = getattr(self, "gov", None)
        govs = getattr(govw, "governments", {}) if govw is not None else {}
        town_gid = f"town_{town.lower()}"
        if town_gid in govs:
            return town_gid, "government"
        entry = get_registry(self.cw).entry_for_town(town)
        if entry is not None:
            return entry.government_id, "government"
        return town_gid, "government"

    def _yard_facilities(self, town: str) -> List["CFacility"]:
        """Operating yard facilities in `town`, entity_id order."""
        return sorted(
            (f for f in self.cw.facilities.values()
             if f.town == town and f.kind == "yard"
             and f.status == "operating"),
            key=lambda f: f.entity_id)

    def _charter_yard(self, town: str) -> "CFacility":
        """Charter a disposal yard in `town` (formation trigger:
        unmet disposal need; overflow: a second yard when the
        town's yards are full). Born operating -- a yard is fenced
        land, not a building; no premises to build. Born empty,
        capacity DISPOSAL_CAPACITY_UNITS per stream, provisions
        {"fenced"} (the only provisions a yard records, so the
        refuse rows must require a subset of {"fenced"})."""
        from world_sim.construction import DISPOSAL_CAPACITY_UNITS
        owner_id, owner_kind = self._refuse_charterer(town)
        fac = CFacility(
            entity_id=self.registry._next_id("yard"),
            town=town, kind="yard",
            owner_id=owner_id, owner_kind=owner_kind,
            capacity={s: DISPOSAL_CAPACITY_UNITS
                      for s in REFUSE_STREAMS},
            stock={}, provisions={"fenced"},
            formed_day=self.day, status="operating")
        self.cw.facilities[fac.entity_id] = fac
        self.events.append(
            f"day {self.day}: disposal yard chartered in {town} "
            f"(owner {owner_id})")
        return fac

    def _disposal_yard_for(self, town: str, stream: str) -> "CFacility":
        """The yard a `stream` write in `town` lands in: the first
        operating yard with remaining capacity for the stream, else
        a freshly chartered overflow yard. Never returns None."""
        for fac in self._yard_facilities(town):
            if self.cw.warehouse_capacity_remaining(fac, stream) > 0:
                return fac
        return self._charter_yard(town)

    def _deposit_refuse(self, town: str, stream: str,
                        qty: float) -> Optional["CFacility"]:
        """Deposit `qty` of `stream` refuse into the town's yard.
        Books the facility bought ledger (inflow) so the CFacility
        identity (bought - sold == stock - stock0) stays exact.
        Splits across overflow yards if one yard's remaining
        capacity is short (a single deposit never overfills)."""
        remaining = float(qty)
        last = None
        while remaining > 0:
            fac = self._disposal_yard_for(town, stream)
            room = self.cw.warehouse_capacity_remaining(fac, stream)
            take = min(remaining, room)
            if take <= 0:
                # Defensive: _disposal_yard_for charters a fresh
                # yard with full capacity when none has room, so
                # room > 0 always; break rather than loop forever.
                break
            fac.stock[stream] = float(fac.stock.get(stream, 0.0)) + take
            fac.bought[stream] = fac.bought.get(stream, 0.0) + take
            remaining -= take
            last = fac
        return last

    def _step_disposal_yards(self) -> None:
        """Proactive yard formation: any town holding refuse with
        no operating yard having room for it charters a yard; a
        town whose yards are full charters an overflow yard. Runs
        before _step_utilities so the day's garbage delivery finds
        a yard. The lazy _deposit_refuse path is the backstop for
        same-day generation."""
        for town in self.cw.towns:
            held = {
                "construction": self._site_refuse_in_town(town),
                "demolition": self.town_demolition_refuse.get(town, 0.0),
                "industrial": self.town_industrial_waste.get(town, 0.0),
                "household_overflow":
                    self.town_household_overflow.get(town, 0.0),
            }
            if not any(v > 0 for v in held.values()):
                continue
            yards = self._yard_facilities(town)
            for stream, qty in held.items():
                if qty <= 0:
                    continue
                if not any(self.cw.warehouse_capacity_remaining(f, stream) > 0
                           for f in yards):
                    self._charter_yard(town)
                    break

    def _refuse_fee_tax_rate(self, town: str) -> Tuple[float, Dict[str, float]]:
        """Transaction-tax rate for a refuse fee in `town`, from the
        same sources as MarketWorld._tax_rate_total (government
        policies + registry entry tax rates; defaults 0.05 / 0.03 /
        0.02 / 0.01). The market is unreachable from this layer
        (live probe: no attribute path from CompaniesWorld), so the
        rate is re-derived here rather than read off a MarketWorld.
        """
        govw = getattr(self, "gov", None)
        govs = getattr(govw, "governments", {}) if govw is not None else {}
        reg = get_registry(self.cw)
        entry = reg.entry_for_town(town) if reg is not None else None
        if entry is None:
            country_rate = 0.05
            state_rate, county_rate = 0.03, 0.02
        else:
            cgov = govs.get(entry.government_id)
            country_rate = float(cgov.policies.get(
                "base_tax_rate", entry.tax_rates["country"])) \
                if cgov is not None else entry.tax_rates["country"]
            state_rate = entry.tax_rates["state"]
            county_rate = entry.tax_rates["county"]
        tgov = govs.get(f"town_{town.lower()}")
        town_fee = float(tgov.policies.get("local_fee", 0.01)) \
            if tgov is not None else 0.01
        rates = {"country": country_rate, "state": state_rate,
                 "county": county_rate, "town": town_fee}
        return sum(rates.values()), rates

    def _settle_haul_fee(self, payer_kind: str, town: str, stream: str,
                         hauler: "WasteHauler", seller: "Company",
                         amount: float, payer_id: str = "",
                         rule_fired: str = "") -> Tuple[float, float, bool]:
        """Settle one haul fee (HAULING_FEE_PER_UNIT x take) by the
        named _transfer semantics. The MarketWorld is unreachable
        from this layer (live probe), so the payment follows the
        transport_leg-sanctioned pattern: market._transfer when a
        market IS attached to self.base, else a cash fallback that
        replicates _transfer exactly (paid, tax split, seller net,
        tier credits, backstop record). Returns (paid, tax,
        covered). When the payer cannot cover the fee, NOTHING
        moves, the shortfall is recorded (refuse_fee_shortfalls),
        and the caller must NOT apply the take (R3: paid == billed
        or FAIL, never an unpaid remainder). Government payers always
        cover in full (deficit by design, follow-on panel #7 Q2):
        the cap below applies to company payers only. The payer is the
        hauled site's sponsor for the construction stream
        (payer_kind "company" + sponsor id, or "government" +
        town government id) and the town government for the town
        streams. "capital" is gone: a legacy "capital" payer
        resolves to the town government. A successful payment is
        recorded as a SponsorDecision row (decision_kind "daily",
        site_id "" -- the haul is identified in refuse_fee_rows,
        not attributed to a site's capital_spent).
        """
        fee = float(amount)
        if fee <= 0:
            return 0.0, 0.0, True
        # D1 cap site: quote the payer balance BEFORE any move.
        country = self.cw._country_of_town(town)
        town_gid = f"town_{town.lower()}"
        govw = getattr(self, "gov", None)
        govs = getattr(govw, "governments", {}) if govw is not None else {}
        if payer_kind == "company":
            _pcomp = self.registry.companies.get(payer_id)
            balance = float(_pcomp.cash) if _pcomp is not None else 0.0
            payer_id = payer_id or ""
        else:
            # "government" (and legacy "capital", which resolves
            # to the town government): the town government
            # treasury, live or via the cw fallback ledger.
            payer_kind = "government"
            payer_id = town_gid
            balance = float(self.cw._government_treasury(town_gid))
        if payer_kind == "government":
            # Follow-on panel #7 Q2 (register 5944-5951): the
            # government leg settles the FULL fee even when the
            # treasury is negative (deficit by design); the cap
            # below applies to the company leg only.
            paid = fee
        else:
            paid = min(fee, max(0.0, balance))
            if paid < fee - 1e-9:
                self.refuse_fee_shortfalls.append({
                    "day": self.day, "town": town, "stream": stream,
                    "hauler": hauler.company_id, "fee": fee,
                    "paid": paid, "payer_kind": payer_kind})
                self.events.append(
                    f"day {self.day}: refuse fee shortfall in {town} "
                    f"({stream}): billed ${fee:.2f}, payer holds "
                    f"${balance:.2f} -- haul skipped")
                return 0.0, 0.0, False
        # Market path (transport_leg pattern): only when a market
        # is attached to self.base. Never true in the canonical
        # chain (probe), kept for compositions that attach one.
        transfer = getattr(self.base, "_transfer", None)
        if transfer is not None:
            from world_sim.market import _GovernmentBuyer
            if payer_kind == "company":
                # The sponsor Company itself is the buyer
                # (_transfer accepts any object with .cash).
                buyer = self.registry.companies.get(payer_id)
                buyer_key = f"company:{payer_id}"
            else:
                buyer = _GovernmentBuyer(self.base, town_gid)
                buyer_key = f"government:{town_gid}"
            if buyer is None:
                self.refuse_fee_shortfalls.append({
                    "day": self.day, "town": town, "stream": stream,
                    "hauler": hauler.company_id, "fee": fee,
                    "paid": 0.0, "payer_kind": payer_kind})
                return 0.0, 0.0, False
            paid, tax = transfer(buyer, seller, fee, town,
                                 "refuse_haul_fee")
            if paid < fee - 1e-9:
                self.refuse_fee_shortfalls.append({
                    "day": self.day, "town": town, "stream": stream,
                    "hauler": hauler.company_id, "fee": fee,
                    "paid": paid, "payer_kind": payer_kind})
                return paid, tax, False
            self.cw.record_sponsor_decision(
                day=self.day, site_id="", site_kind=stream, town=town,
                country_id=country, permit_id="", sponsor_id=payer_id,
                sponsor_kind=payer_kind,
                rule_fired=(rule_fired or ("company-pick"
                                            if payer_kind == "company"
                                            else "government-primary")),
                decision_kind="daily", amount=paid,
                sponsor_cash_before=balance,
                sponsor_cash_after=balance - paid, formed_reason="")
            self.refuse_fee_rows.append({
                "day": self.day, "kind": "refuse_haul_fee",
                "town": town, "stream": stream,
                "hauler": hauler.company_id, "buyer": buyer_key,
                "seller": seller.entity_id,
                "amount": paid, "requested": fee,
                "tax": tax, "payer_kind": payer_kind})
            self.refuse_fees_paid_total += paid
            self.refuse_fees_tax_total += tax
            return paid, tax, True
        # Cash fallback: replicates _transfer exactly.
        total_rate, rates = self._refuse_fee_tax_rate(town)
        tax = paid * total_rate
        if payer_kind == "company":
            _pcomp = self.registry.companies.get(payer_id)
            if _pcomp is not None:
                _pcomp.cash -= paid
            buyer_key = f"company:{payer_id}"
        else:
            self.cw._debit_sponsor(
                "government", town_gid, town, paid)
            buyer_key = f"government:{town_gid}"
        self.cw.record_sponsor_decision(
            day=self.day, site_id="", site_kind=stream, town=town,
            country_id=country, permit_id="", sponsor_id=payer_id,
            sponsor_kind=payer_kind,
            rule_fired=(rule_fired or ("company-pick"
                                        if payer_kind == "company"
                                        else "government-primary")),
            decision_kind="daily", amount=paid,
            sponsor_cash_before=balance,
            sponsor_cash_after=balance - paid, formed_reason="")
        seller.cash += paid - tax
        # Tax split to tier treasuries (mirror _transfer._pay):
        # country -> entry government, state -> entry state,
        # county -> the town's county, town -> town government. A
        # missing tier is RECORDED (refuse_tax_skipped), never
        # silently defaulted; validate() fails loud on a skip.
        reg = get_registry(self.cw)
        entry = reg.entry_for_town(town) if reg is not None else None
        county_gov = entry.town_county[town] if entry is not None else None

        def _pay_tier(gid, share, level):
            if gid is not None and gid in govs:
                govs[gid].add_revenue(paid * share)
            else:
                self.refuse_tax_skipped.append({
                    "day": self.day, "kind": "refuse_haul_fee",
                    "town": town, "level": level, "amount": paid,
                    "tax_share": paid * share,
                    "reason": "no government for town share"})

        if entry is not None:
            _pay_tier(entry.government_id, rates["country"], "country")
            _pay_tier(entry.state_id, rates["state"], "state")
        else:
            for _level, _share in (("country", rates["country"]),
                                   ("state", rates["state"])):
                self.refuse_tax_skipped.append({
                    "day": self.day, "kind": "refuse_haul_fee",
                    "town": town, "level": _level, "amount": paid,
                    "tax_share": paid * _share,
                    "reason": "town in neither registry nor settlement map"})
        _pay_tier(county_gov, rates["county"], "county")
        _pay_tier(town_gid, rates["town"], "town")
        self.refuse_fee_rows.append({
            "day": self.day, "kind": "refuse_haul_fee",
            "town": town, "stream": stream,
            "hauler": hauler.company_id, "buyer": buyer_key,
            "seller": seller.entity_id,
            "amount": paid, "requested": fee,
            "tax": tax, "payer_kind": payer_kind})
        self.refuse_fees_paid_total += paid
        self.refuse_fees_tax_total += tax
        return paid, tax, True

    def _step_waste_hauling(self) -> None:
        # Formation: total unmet hauling demand (all streams)
        # scales the hauler count -- 1 at >= 20, 2 at >= 50,
        # 3 at >= 100, 4 at >= 200 -- so a large town's demand
        # is not capped at two haulers while its lowest-priority
        # stream (household overflow) starves.  The stream that
        # produced the demand does not matter for formation --
        # that is the point of the general mechanism.
        for town in self.cw.towns:
            total_refuse = self._total_hauling_demand(town)
            operating = [h for h in self.waste_haulers
                         if h.town == town and h.status == "operating"]
            building = [h for h in self.waste_haulers
                        if h.town == town and h.status == "building"]
            target = 0
            for threshold, count in HAULER_FORMATION_THRESHOLDS:
                if total_refuse >= threshold:
                    target = count
            if target > len(operating) + len(building):
                comp = Company(
                    entity_id=self.registry._next_id("company"),
                    name=f"{town} Waste Hauling",
                    town=town, kind="waste_hauling", sector="waste",
                    formed_day=self.day)
                self.registry.add(comp)
                self.waste_haulers.append(WasteHauler(
                    company_id=comp.entity_id, town=town))
                self.events.append(
                    f"day {self.day}: waste-hauling business premises "
                    f"building in {town} (total hauling demand "
                    f"{total_refuse:.1f} units, target {target} haulers)")
        # Premises, then hauling.
        for hauler in list(self.waste_haulers):
            comp = self.registry.companies[hauler.company_id]
            # hauled_today is today's take: a hauler that does not
            # run this step (building, closed) reports 0, never a
            # stale value from its last operating day.
            hauler.hauled_today = 0.0
            if hauler.status == "building":
                self._advance_one_waste_hauler(hauler)
                continue
            if hauler.status != "operating":
                continue
            capacity = comp.capacity
            hauled = 0.0
            fees_received = 0.0
            # Hauling priority: site refuse first (it blocks
            # construction), then demolition, industrial, and
            # household overflow -- all through the same mechanism,
            # $2/unit, into the town's disposal yard. The pool leg
            # is gone (the pool dict is deleted): the site leg IS
            # the facility leg now, and the town-stream legs haul
            # from pre-haul staging into the yard.
            for sid in sorted(list(self.site_refuse.keys())):
                if hauled >= capacity:
                    break
                site = self.cw.sites.get(sid)
                if site is not None:
                    if site.town != hauler.town:
                        continue
                elif self._site_town_snapshot.get(sid) != hauler.town:
                    continue
                stock = self.site_refuse.get(sid, 0.0)
                if stock <= 0:
                    continue
                take = min(stock, capacity - hauled)
                fee = HAULING_FEE_PER_UNIT * take
                # Payer: the hauled site's sponsor (company or
                # town government); an opened site's sponsor comes
                # from its operation; unknown -> town government.
                if site is not None:
                    _pk = site.sponsor_kind or "government"
                    _pid = (site.sponsor_id
                            or f"town_{hauler.town.lower()}")
                    _rule = (site.sponsor_rule or "government-primary")
                else:
                    _op = self.cw.operations.get(
                        sid.replace("site_", "ent_", 1))
                    if _op is not None and _op.sponsor_id:
                        _pk = _op.sponsor_kind
                        _pid = _op.sponsor_id
                        _rule = (_op.sponsor_rule
                                 or "government-primary")
                    else:
                        _pk = "government"
                        _pid = f"town_{hauler.town.lower()}"
                        _rule = "government-primary"
                paid, tax, covered = self._settle_haul_fee(
                    _pk, hauler.town, "construction",
                    hauler, comp, fee, payer_id=_pid, rule_fired=_rule)
                if not covered:
                    continue
                self.site_refuse[sid] = stock - take
                self.site_refuse_hauled[sid] = (
                    self.site_refuse_hauled.get(sid, 0.0) + take)
                hauled += take
                fees_received += paid - tax
                self.waste_hauled_by_stream["construction"] += take
                self._deposit_refuse(
                    hauler.town, "construction", take)
            # Town-level streams, in priority order. Payer for
            # all three is the town government (public collection
            # of demolition, industrial, and uncollected household
            # waste -- per-enterprise billing is not tracked, so
            # a per-company payer would be invented; the town
            # government payer is documented and reconciled). The
            # treasury resolves live or via the cw fallback ledger
            # when no GovernmentsWorld is attached (no pool
            # fallback).
            for stream, staging in (
                    ("demolition", self.town_demolition_refuse),
                    ("industrial", self.town_industrial_waste),
                    ("household_overflow",
                     self.town_household_overflow)):
                if hauled >= capacity:
                    break
                stock = staging.get(hauler.town, 0.0)
                if stock <= 0:
                    continue
                take = min(stock, capacity - hauled)
                fee = HAULING_FEE_PER_UNIT * take
                paid, tax, covered = self._settle_haul_fee(
                    "government", hauler.town, stream, hauler, comp, fee,
                    payer_id=f"town_{hauler.town.lower()}",
                    rule_fired="government-primary")
                if not covered:
                    continue
                staging[hauler.town] = stock - take
                hauled += take
                fees_received += paid - tax
                self.waste_hauled_by_stream[stream] += take
                self._deposit_refuse(hauler.town, stream, take)
            # Wage backbone: operative blended wage for the
            # hauler's town (cash deduction, clearing wage).
            wages = comp.staff * _wage_for(self.cw, hauler.town)
            comp.cash -= wages
            comp.wages_total += wages
            # Revenue and profit are on fees RECEIVED, not billed:
            # a fee shortfall is a recorded FAIL and the haul is
            # skipped, never an unpaid remainder.
            comp.revenue_total += fees_received
            hauler.hauled_today = hauled
            hauler.hauled_total += hauled
            hauler.revenue_total += fees_received
            self.refuse_hauled_total += hauled
            # Junk haulers pay bracket tax on hauling profit too.
            _withholding = self._levy_taxes(
                comp, fees_received - wages, wages, 0.0,
                withholding_in_wage_bill=True)
            # Wage trace (household cash): wages leave company cash
            # (comp.cash -= wages above); withholding in the levy.
            self._record_wage_trace(
                "haulers", hauler.town, wages, _withholding, True,
                "wages leave company cash; withholding levied in same call")
            # P1b: per-payment bill for the family credit (see the
            # services site: workforce split is a placeholder).
            # VP1 (live headcount split): exact -- wages =
            # comp.staff * _wage_for(self.cw, hauler.town) above.
            self.wage_payment_bills_today.append({
                "day": int(self.day), "employer_id": str(comp.entity_id),
                "employer_name": str(comp.name), "employer_kind": "haulers",
                "town": str(hauler.town), "workforce": float(comp.staff),
                "wage_rate": _wage_for(self.cw, hauler.town), "amount": float(wages),
                "withholding": float(_withholding)})
            if comp.cash < 0:
                comp.negative_days += 1
                if comp.negative_days >= DISTRESS_GRACE_DAYS:
                    hauler.status = "closed"
                    comp.status = "closed"
                    led = self.cw.ledgers.get(hauler.town)
                    if led is not None:
                        led.employed_lab = max(0.0, led.employed_lab - comp.staff_lab)
                        led.employed_skilled = max(0.0, led.employed_skilled - comp.staff_skilled)
                    self.events.append(
                        f"day {self.day}: waste-hauling business in "
                        f"{hauler.town} closed insolvent")
            else:
                comp.negative_days = 0

    def _step_warehouses(self) -> None:
        # Lumber+metal warehouse lane (register 4441-4451 Q1 rules
        # 3/5/6) + tools warehouse lane (re-parenting panel #2,
        # register 4489-4496, Q1): formation on unmet
        # lumber+metal+tools demand in the town -- sites' remaining
        # need (lumber + metal combined, tools separately) +
        # operations' tool deficits (tools only) + building
        # utilities' daily need (2.0 lumber + 1.0 metal each) --
        # at >= 20 units (hauler precedent), ONE warehouse per town
        # (any status blocks a second).
        # The facility record is created at formation (empty,
        # building); the company builds its premises for 3 days
        # (capital $50/day ONLY -- no physical lumber/metal draw:
        # the first warehouse in a town has no warehouse to buy
        # from, and a pool draw would fail the static check) and
        # starts trading when operating. Cash seed $1,000 from
        # the town government (founding funder, uncapped, recorded
        # as a SponsorDecision "seed" row): a warehouse with zero
        # cash buys nothing (Q1 rule 6). Capacity 100.0 units per
        # good (flat per-facility value, WAREHOUSE_CAPACITY_UNITS).
        for town in self.cw.towns:
            if any(w.town == town for w in self.warehouses):
                continue
            demand = 0.0
            for site in self.cw.sites.values():
                if site.town != town or not site.duration:
                    continue
                for _g in ("lumber", "metal", "housing_material"):
                    demand += max(0.0, site.materials_required.get(
                        _g, 0.0)
                        - site.materials_delivered.get(_g, 0.0))
                # Tools warehouse lane: the site's remaining tools
                # need (tools_required - tools_delivered).
                demand += max(0.0, site.tools_required
                              - getattr(site, "tools_delivered", 0.0))
            # Tools warehouse lane: the town's operations' tool
            # deficits (tool_required - tool_stock) -- a tools-only
            # town (ops wearing tools, no sites) still forms a
            # warehouse, so op replenishment has a facility to
            # draw from.
            for op in self.cw.operations.values():
                if op.town != town or op.tool_required <= 0:
                    continue
                demand += max(0.0, op.tool_required - op.tool_stock)
            for util in self.utilities:
                if util.town == town and util.status == "building":
                    demand += 3.0
            if demand < 20.0:
                continue
            comp = Company(
                entity_id=self.registry._next_id("company"),
                name=f"{town} Warehouse",
                town=town, kind="warehouse",
                sector="storage", formed_day=self.day)
            self.registry.add(comp)
            # Capital-pool replacement: the town government
            # funds the $1000 seed (uncapped, founding funder),
            # recorded as a "seed" row.
            _wgov = f"town_{town.lower()}"
            _wb, _wa = self.cw._debit_sponsor(
                "government", _wgov, town, 1000.0)
            self.cw.record_sponsor_decision(
                day=self.day, site_id=comp.entity_id,
                site_kind="warehouse", town=town,
                country_id=self.cw._country_of_town(town), permit_id="",
                sponsor_id=_wgov, sponsor_kind="government",
                rule_fired="government-primary", decision_kind="seed",
                amount=1000.0, sponsor_cash_before=_wb,
                sponsor_cash_after=_wa, formed_reason="")
            comp.cash += 1000.0
            self.warehouses.append(Warehouse(
                company_id=comp.entity_id, town=town,
                formed_day=self.day))
            # BA1: capacity assigned at formation for all 15
            # core goods, flat 100.0/good stated capacity rule
            # (WAREHOUSE_CAPACITY_UNITS); ba1_off = parent dict.
            _wh_cap = ({"lumber": 100.0, "metal": 100.0,
                        "tools": 100.0, "housing_material": 100.0}
                       if _ba1_off(self.cw) else
                       {g: 100.0 for g in CORE_GOODS})
            self.cw.facilities[comp.entity_id] = CFacility(
                entity_id=comp.entity_id, town=town, kind="warehouse",
                owner_id=comp.entity_id, owner_kind="company",
                capacity=_wh_cap,
                stock={}, provisions={"covered", "dry"},
                formed_day=self.day)
            self.events.append(
                f"day {self.day}: warehouse formed in {town} "
                f"(unmet lumber+metal+tools+housing_material demand {demand:.1f} units)")
        # BA1: legacy warehouse facilities gain all-core
        # capacity exactly once (setdefault no-op thereafter).
        if not _ba1_off(self.cw):
            for _fac in self.cw.facilities.values():
                if _fac.kind == "warehouse":
                    for _g in CORE_GOODS:
                        _fac.capacity.setdefault(_g, 100.0)
        # Premises, then operating.
        for wh in list(self.warehouses):
            comp = self.registry.companies[wh.company_id]
            if wh.status == "building":
                # Capital-pool replacement: premises are paid from
                # the warehouse Company's own cash ($50/day).
                # Short -- the premises day stalls (no decrement),
                # it is not paid from a pool.
                if comp.cash >= 50.0:
                    _pb = float(comp.cash)
                    comp.cash -= 50.0
                    self.cw.record_sponsor_decision(
                        day=self.day, site_id=comp.entity_id,
                        site_kind="warehouse", town=wh.town,
                        country_id=self.cw._country_of_town(wh.town),
                        permit_id="", sponsor_id=comp.entity_id,
                        sponsor_kind="company",
                        rule_fired="company-pick",
                        decision_kind="premises", amount=50.0,
                        sponsor_cash_before=_pb,
                        sponsor_cash_after=float(comp.cash),
                        formed_reason="")
                    # No physical lumber/metal draw for the
                    # warehouse's own premises (see formation
                    # comment above): the first warehouse in a town
                    # has no warehouse to buy from.
                    wh.premises_days_remaining -= 1
                if wh.premises_days_remaining <= 0:
                    lab, sk = self.svc._hire_staff(wh.town, 3, 0.20)
                    comp.staff_lab, comp.staff_skilled = lab, sk
                    comp.staff = lab + sk
                    comp.workforce = comp.staff
                    # Capacity 5 units/staff/day (hauler precedent):
                    # the warehouse delivers with its own staff.
                    comp.capacity = comp.staff * 5.0
                    wh.status = "operating" if comp.staff > 0 else "closed"
                    fac = self.cw.facilities.get(wh.company_id)
                    if fac is not None:
                        fac.status = wh.status
                    self.events.append(
                        f"day {self.day}: warehouse operating in "
                        f"{wh.town}: staff {comp.staff:.0f}")
        # Standing cash floor (housing fix-2/fix-3 pattern): every
        # non-closed warehouse is topped back up to
        # WAREHOUSE_CASH_FLOOR each day by its founding sponsor
        # (the town government, uncapped) within the EXISTING
        # revolving cap (surplus + WAREHOUSE_TRADE_FLOAT); the
        # cap is preserved, the pool term is gone. Any shortfall
        # against the cap is recorded, never silently covered. A
        # building warehouse is topped up too: the floor is
        # standing from formation, so the first buy (the day the
        # warehouse starts operating) is never cash-capped.
        for wh in list(self.warehouses):
            if wh.status == "closed":
                continue
            comp = self.registry.companies.get(wh.company_id)
            if comp is None:
                continue
            _short = WAREHOUSE_CASH_FLOOR - float(comp.cash)
            if _short <= 0:
                continue
            # The floor is funded from the warehouse's own
            # realized lumber+metal+tools-trade surplus plus one
            # float-fill -- never by an uncapped draw on country
            # construction capital. REVOLVING (lumber+metal E12):
            # the cap bounds OUTSTANDING support -- top-ups minus
            # sales revenue repaid -- not the lifetime draw. A
            # lifetime cap kills the warehouse once the float is
            # spent (measured: derate consumes ~40% of bought
            # stock as recorded loss, surplus stays 0, cash 0.0
            # from ~day 40, no buys/sales ever again). Each sale
            # frees line capacity, so the warehouse revolves
            # through the stocking cycle; exposure stays bounded
            # by surplus + $1000 float at every moment.
            _fac = self.cw.facilities.get(wh.company_id)
            _surplus = 0.0
            _sold_amt = 0.0
            if _fac is not None:
                _sold_amt = float(getattr(
                    _fac, "trade_sold_amount", 0.0))
                _surplus = max(0.0, _sold_amt - float(getattr(
                    _fac, "trade_bought_amount", 0.0)))
            _cap = _surplus + WAREHOUSE_TRADE_FLOAT
            _outstanding = max(0.0, self._warehouse_topup_total.get(
                wh.company_id, 0.0) - _sold_amt)
            _top = min(_short, max(0.0, _cap - _outstanding))
            if _top <= 0:
                self._warehouse_topup_shortfall_total[wh.company_id] = (
                    self._warehouse_topup_shortfall_total.get(
                        wh.company_id, 0.0) + _short)
                self._warehouse_topup_shortfall_days[wh.company_id] = (
                    self._warehouse_topup_shortfall_days.get(
                        wh.company_id, 0) + 1)
                continue
            if _top < _short:
                self._warehouse_topup_shortfall_total[wh.company_id] = (
                    self._warehouse_topup_shortfall_total.get(
                        wh.company_id, 0.0) + (_short - _top))
                self._warehouse_topup_shortfall_days[wh.company_id] = (
                    self._warehouse_topup_shortfall_days.get(
                        wh.company_id, 0) + 1)
            # Capital-pool replacement: the founding sponsor
            # (town government) funds the top-up within the
            # revolving cap, recorded as a "topup" row.
            _tgov = f"town_{wh.town.lower()}"
            _tb, _ta = self.cw._debit_sponsor(
                "government", _tgov, wh.town, _top)
            self.cw.record_sponsor_decision(
                day=self.day, site_id=comp.entity_id,
                site_kind="warehouse", town=wh.town,
                country_id=self.cw._country_of_town(wh.town),
                permit_id="", sponsor_id=_tgov, sponsor_kind="government",
                rule_fired="government-primary", decision_kind="topup",
                amount=_top, sponsor_cash_before=_tb,
                sponsor_cash_after=_ta, formed_reason="")
            comp.cash += _top
            self._warehouse_topup_total[wh.company_id] = (
                self._warehouse_topup_total.get(wh.company_id, 0.0)
                + _top)
            self._warehouse_topup_days[wh.company_id] = (
                self._warehouse_topup_days.get(wh.company_id, 0) + 1)

    # Store formation never draws construction capital below the
    # in-flight site-advance wave: seed-B wave cost $3623.41 over
    # days 12-15 (capital $3623.41 -> $0.00), so the reserve covers
    # it with margin. Panel #6 Seat B mechanism.
    STORE_CAPITAL_RESERVE = 4000.0

    def _step_stores(self) -> None:
        # Store lane (chain design Q2): formation on measured
        # unmet household food demand in the town -- yesterday's
        # published hunger share (cw.food_hunger_share_prev,
        # food_chain.py section 6: unmet_today / need_today, one-day
        # lag, same prev pattern as food_actual_prev) times today's
        # household need (live town population x
        # FOOD_NEED_PER_PERSON 0.10, food_chain.py:105) -- at
        # >= 20 units (hauler/warehouse precedent), ONE store per
        # town (any status blocks a second).
        # The facility record is created at formation (empty,
        # building); the company builds its premises for 3 days
        # (capital $50/day ONLY -- no physical food draw: the first
        # store in a town has no store to buy from) and starts
        # trading when operating. Cash seed $1,000 from the town
        # government (founding funder, uncapped, recorded as a
        # SponsorDecision "seed" row): a store with zero cash buys
        # nothing (warehouse Q1 rule 6).
        # Capacity 100.0 units of food (flat per-facility value,
        # WAREHOUSE_CAPACITY_UNITS, construction.py:145). No
        # standing cash floor: market.py trade_bought/trade_sold
        # accrual (:1547, :2372-2381) covers lumber/metal/tools/
        # housing_material only, so a food floor's funding cap
        # would strand after the $1,000 float; the floor is a later
        # market.py extension, not copied here.
        # Successor S1 both-off (register 6132): no tools /
        # housing_material shelf capacity is added at formation
        # or by the legacy setdefault below -- legacy food-only
        # capacity exact. Single-link controls keep the shelf.
        _shelf_off = _successor_off(self.cw)
        for town in self.cw.towns:
            _town_stores = [s for s in self.stores
                            if s.town == town]
            _replacement = False
            if _town_stores:
                # H3 closure fallback (register 6282): a
                # replacement may form only after an H3
                # counter closure in this town (filed
                # h3_closure_day, payments-live only, so
                # payments-off parent form exact), no
                # operating/building store, and a distributor
                # present in town. Demand bar below unchanged.
                if any(s.status in ("operating", "building")
                       for s in _town_stores):
                    continue
                if not any(getattr(
                        self.registry.companies.get(s.company_id),
                        "h3_closure_day", None)
                        for s in _town_stores):
                    continue
                if not any(
                        c.kind == "distributor" and c.town == town
                        and c.status != "closed"
                        for c in self.registry.companies.values()):
                    continue
                _replacement = True
            share = float(getattr(
                self.cw, "food_hunger_share_prev", {}).get(town, 0.0))
            need = float(town_population(self.cw.towns[town])) * 0.10
            demand = share * need
            if demand < 20.0:
                continue
            # Fix #8 (panel #12 Q2(d)): the capital-headroom gate
            # is REMOVED. Probe (fix11-repin-probe.json, hcw_360):
            # stores_formed 0; first demand fires day 11 in all
            # three towns (demand 144-246, bar 20.0); treasuries
            # then Corshire 444.50, Fenley -3898.35, Wenland
            # -948.87, all below the $5,000 bar; day-1 treasuries
            # already 4654-4754 (< $5,000); day-360 treasuries
            # Fenley -1,344,763 / Wenland -518,105 /
            # Corshire -430,089. Lowering the bar cannot work
            # (below $1,000 at first demand, negative forever
            # after); funding treasuries cannot work (a flow
            # draining to -$1.3M, not a stock). The gate's
            # rationale is dead: the $1,000 seed is a
            # _debit_sponsor("government", ...) debit and
            # government sponsors run deficits by design
            # (construction.py:1448-1510 docstring), so the seed
            # never draws construction capital and cannot stall
            # site advances (also government-funded, uncapped).
            # STORE_CAPITAL_RESERVE (4000.0) is now unused; left
            # in place (outside the fix #8 closed set to remove).
            comp = Company(
                entity_id=self.registry._next_id("company"),
                name=f"{town} Store",
                town=town, kind="store",
                sector="storage", formed_day=self.day)
            self.registry.add(comp)
            # Capital-pool replacement: the town government
            # funds the $1000 seed (uncapped, founding funder),
            # recorded as a "seed" row.
            _sgov = f"town_{town.lower()}"
            _sb, _sa = self.cw._debit_sponsor(
                "government", _sgov, town,
                STORE_SEED_PRINCIPAL)
            self.cw.record_sponsor_decision(
                day=self.day, site_id=comp.entity_id,
                site_kind="store", town=town,
                country_id=self.cw._country_of_town(town), permit_id="",
                sponsor_id=_sgov, sponsor_kind="government",
                rule_fired="government-primary", decision_kind="seed",
                amount=STORE_SEED_PRINCIPAL,
                sponsor_cash_before=_sb,
                sponsor_cash_after=_sa, formed_reason="")
            comp.cash += STORE_SEED_PRINCIPAL
            if _replacement:
                # Floor dies for replacement (6282): payroll
                # prepaid-or-cut senior, seed mint filed in
                # sponsor row above, generation filed here.
                comp.store_replacement = True
                comp.store_generation = len(_town_stores) + 1
            self.stores.append(Store(
                company_id=comp.entity_id, town=town,
                formed_day=self.day))
            # BA1: store capacity all 15 core flat 100.0/good;
            # ba1_off = parent shelf dict exact.
            _store_cap = (
                ({"food": 100.0} if _shelf_off else
                 {"food": 100.0, "tools": 100.0,
                  "housing_material": 100.0})
                if _ba1_off(self.cw) else
                {g: 100.0 for g in CORE_GOODS})
            self.cw.facilities[comp.entity_id] = CFacility(
                entity_id=comp.entity_id, town=town, kind="store",
                owner_id=comp.entity_id, owner_kind="company",
                capacity=_store_cap,
                stock={}, provisions={"covered", "dry"},
                formed_day=self.day)
            self.events.append(
                f"day {self.day}: store formed in {town} "
                f"(unmet household food demand {demand:.1f} units)")
        # Successor S1 (register 6130): legacy store
        # facilities gain the building-goods shelf capacity
        # exactly once (setdefault is a no-op thereafter).
        for _fac in self.cw.facilities.values():
            if _fac.kind == "store" and not _shelf_off:
                _fac.capacity.setdefault("tools", 100.0)
                _fac.capacity.setdefault("housing_material", 100.0)
            # BA1: legacy store facilities gain all-core
            # capacity exactly once.
            if _fac.kind == "store" and not _ba1_off(self.cw):
                for _g in CORE_GOODS:
                    _fac.capacity.setdefault(_g, 100.0)
        # Premises, then operating.
        for st in list(self.stores):
            comp = self.registry.companies[st.company_id]
            if st.status == "building":
                # Capital-pool replacement: premises are paid from
                # the store Company's own cash ($50/day). Short --
                # the premises day stalls (no decrement), it is
                # not paid from a pool.
                if comp.cash >= 50.0:
                    _pb = float(comp.cash)
                    comp.cash -= 50.0
                    self.cw.record_sponsor_decision(
                        day=self.day, site_id=comp.entity_id,
                        site_kind="store", town=st.town,
                        country_id=self.cw._country_of_town(st.town),
                        permit_id="", sponsor_id=comp.entity_id,
                        sponsor_kind="company",
                        rule_fired="company-pick",
                        decision_kind="premises", amount=50.0,
                        sponsor_cash_before=_pb,
                        sponsor_cash_after=float(comp.cash),
                        formed_reason="")
                    # No physical food draw for the store's own
                    # premises (see formation comment above): the
                    # first store in a town has no store to buy from.
                    st.premises_days_remaining -= 1
                if st.premises_days_remaining <= 0:
                    lab, sk = self.svc._hire_staff(st.town, 3, 0.20)
                    comp.staff_lab, comp.staff_skilled = lab, sk
                    comp.staff = lab + sk
                    comp.workforce = comp.staff
                    # Capacity 5 units/staff/day (hauler precedent):
                    # the store delivers with its own staff.
                    comp.capacity = comp.staff * 5.0
                    st.status = "operating" if comp.staff > 0 else "closed"
                    fac = self.cw.facilities.get(st.company_id)
                    if fac is not None:
                        fac.status = st.status
                    self.events.append(
                        f"day {self.day}: store operating in "
                        f"{st.town}: staff {comp.staff:.0f}")

    # -- refuse blocks for tomorrow's backbone step --------------------------
    def _set_refuse_blocks(self) -> None:
        blocked_sites = {sid for sid, stock in self.site_refuse.items()
                         if stock >= SITE_STALL_THRESHOLD
                         and sid in self.cw.sites}
        blocked_towns = {t for t, stock in self.town_demolition_refuse.items()
                         if stock >= TOWN_BLOCK_THRESHOLD}
        self.cw.refuse_blocked_sites = blocked_sites  # type: ignore[attr-defined]
        self.cw.refuse_blocked_towns = blocked_towns  # type: ignore[attr-defined]
        # Record which sites are actually stalled by refuse: a
        # site that is blocked AND did not progress is confirmed
        # in the next day's merge by comparing progress; here we
        # record the blocked set, and the run report counts a
        # site as refuse-stalled if it appears in the backbone's
        # stall log with a refuse reason.

    # -- one day ---------------------------------------------------------------
    def step(self) -> None:
        # Yesterday's water factor and refuse blocks apply to
        # today's backbone step through the hooks.
        self.cw.water_factor_by_town = dict(self.water_factor_by_town)  # type: ignore[attr-defined]
        self._set_refuse_blocks()
        self._snapshot()
        # Household-cash wage trace: today starts empty each step.
        self.wage_trace_today = {}
        # Wage lane leg 1: today's per-operation bills likewise.
        self.wage_payment_bills_today = []
        self._op_capacity_snapshot = {
            oid: (op.capacity, op.town)
            for oid, op in self.cw.operations.items()}
        self._corp_merges_today = 0
        self._incorporations_today = 0
        self.base.step()
        self.day = self.base.day
        self._sync_companies_from_backbone()
        self._record_closures()
        self._refuse_from_sites()
        self._merge_day()
        self._step_disposal_yards()
        self._step_utilities()
        self._step_privatisation()
        self._generate_industrial_waste()
        self._step_waste_hauling()
        self._step_warehouses()
        self._step_stores()
        # Refuse-stall confirmation: backbone timeline entries
        # today with a refuse reason (LogEntry.reason, not detail).
        # CURSOR (Tier A item 6): scan only the slice appended
        # since the previous scan, not the whole ever-growing
        # timeline. Entries before the cursor have day < self.day
        # (append-only, every append dated at append time), so
        # they cannot match the day filter. Fallback: if any
        # sliced entry is dated after today (out-of-order append,
        # never in a run), fall back to a full scan that day and
        # park the cursor at the first future-dated entry, so a
        # later day's slice still sees it.
        _timeline = self.cw.timeline
        _cursor = getattr(self, "_timeline_cursor", 0)
        if _cursor > len(_timeline):
            _cursor = len(_timeline)
        if getattr(self, "_timeline_cursor_day", None) == self.day:
            _start = getattr(self, "_timeline_cursor_start", _cursor)
        else:
            _start = _cursor
            self._timeline_cursor_start = _start
            self._timeline_cursor_day = self.day
        if _start > len(_timeline):
            _start = len(_timeline)
        _slice = _timeline[_start:]
        _scan = _slice
        _future_at = None
        for _i, _entry in enumerate(_slice):
            _eday = getattr(_entry, "day", None)
            if _eday is not None and _eday > self.day:
                _future_at = _start + _i
                break
        if _future_at is not None:
            _scan = _timeline
        for entry in _scan:
            if getattr(entry, "day", None) == self.day and "refuse" in getattr(entry, "reason", ""):
                self.refuse_stalled_sites.append(entry.entity_id)
        if _future_at is not None:
            self._timeline_cursor = _future_at
        else:
            self._timeline_cursor = len(_timeline)
        # Water factor for tomorrow is set in _step_utilities;
        # if no water utility operates in a town, factor stays 1.0
        # (no utility, no shortfall effect -- not a hidden 0).

    def run(self, days: int) -> "CompaniesWorld":
        for _ in range(days):
            self.step()
        return self

    # -- validation ---------------------------------------------------------------
    def validate(self):
        checks: List[str] = []
        gaps: List[str] = []
        # Share-register reconciliation is the exchange layer's
        # job; here: company cash is never NaN, corporations own
        # 1+ companies (1-member corporations are single-company
        # incorporations, 2+ are mergers -- see _incorporate_
        # company), utilities/waste have a company each.
        for comp in self.registry.companies.values():
            if comp.cash != comp.cash:  # NaN
                gaps.append(f"{comp.name}: cash is NaN")
        for corp in self.registry.corporations.values():
            if len(corp.member_ids) < 1:
                gaps.append(f"{corp.name}: corporation with no members")
            else:
                checks.append(f"{corp.name} ({corp.town}, {corp.sector}): "
                              f"{len(corp.member_ids)} members, cash "
                              f"${corp.cash:,.2f}")
        for util in self.utilities:
            if util.status == "operating":
                comp = self.registry.companies[util.company_id]
                checks.append(f"{util.kind} utility ({util.town}, operating): "
                              f"delivered {util.delivered_today:.1f} vs demand "
                              f"{util.demand_today:.1f} today, billed "
                              f"${util.billed_total:,.2f} total")
        for hauler in self.waste_haulers:
            if hauler.status == "operating":
                checks.append(f"waste hauling ({hauler.town}, operating): "
                              f"hauled {hauler.hauled_total:.1f} units total")
        for stream in ("construction", "demolition", "industrial",
                       "household_overflow"):
            checks.append(f"waste stream {stream}: generated "
                          f"{self.waste_generated_by_stream[stream]:.1f}, "
                          f"hauled {self.waste_hauled_by_stream[stream]:.1f}")
        # TC9: cumulative disposal identity per town -- every
        # unit that entered the disposal stock (garbage
        # delivered by the utility + waste hauled) minus the
        # one-time 5% recycling recovery must equal the stock,
        # at 1e-6. The write set is closed: garbage branch
        # (delivered), haulers (take), recycling draw
        # (communication.py). Delivered is summed over the
        # registry (kind "utility_garbage"), NOT over
        # self.utilities: a closed utility is removed from
        # that list (companies.py:2197) while its company
        # keeps its delivered_total, so the utility-based
        # sum would undercount after a closure.
        for town in self.cw.towns:
            delivered = sum(
                comp.delivered_total
                for comp in self.registry.companies.values()
                if comp.kind == "utility_garbage"
                and comp.town == town)
            hauled = sum(
                hauler.hauled_total for hauler in self.waste_haulers
                if hauler.town == town)
            recovered = getattr(
                self, "recycled_recovered_by_town", {}).get(town, 0.0)
            expected = delivered + hauled - recovered
            actual = self.town_disposal.get(town, 0.0)
            if abs(actual - expected) > 1e-6:
                gaps.append(f"TC9 disposal identity gap in {town}: "
                            f"disposal {actual:.6f} != delivered "
                            f"{delivered:.6f} + hauled {hauled:.6f} - "
                            f"recovered {recovered:.6f}")
            else:
                checks.append(f"TC9 disposal reconciles in {town}: "
                              f"{actual:.1f} = delivered {delivered:.1f} "
                              f"+ hauled {hauled:.1f} - recovered "
                              f"{recovered:.1f}")
        # TC9: per-stream conservation -- generated == hauled +
        # remaining stock, at 1e-6. Remaining stock per stream is
        # SOURCE-SIDE stock only -- what has not been hauled yet:
        # construction = site refuse; demolition = town demolition
        # refuse (pre-haul staging); industrial = town industrial
        # waste (staging); household_overflow = town household
        # overflow (staging). The yard stock is the DISPOSAL SINK
        # (hauled material accumulates there); it is checked by
        # the disposal identity above, never counted here -- the
        # first restatement counted it in both places and the
        # identity double-counted every hauled unit.
        _remaining = {
            "construction": sum(self.site_refuse.values()),
            "demolition": sum(self.town_demolition_refuse.values()),
            "industrial": sum(self.town_industrial_waste.values()),
            "household_overflow": sum(
                self.town_household_overflow.values()),
        }
        for stream in ("construction", "demolition", "industrial",
                       "household_overflow"):
            _gen = self.waste_generated_by_stream[stream]
            _hau = self.waste_hauled_by_stream[stream]
            _rem = _remaining[stream]
            if abs(_gen - (_hau + _rem)) > 1e-6:
                gaps.append(f"TC9 waste stream {stream} does not "
                            f"conserve: generated {_gen:.6f} != hauled "
                            f"{_hau:.6f} + remaining {_rem:.6f}")
            else:
                checks.append(f"TC9 waste stream {stream} conserves: "
                              f"generated {_gen:.1f} = hauled {_hau:.1f} "
                              f"+ remaining {_rem:.1f}")
        # Capital was never drained by a court payment when the
        # registry is active: court payments from capital are 0
        # by construction (unknown parties pay $0, companies pay
        # from company/corp cash, treasuries pay from treasuries).
        checks.append(f"court payments from shared capital: "
                      f"${self.capital_court_payments_total:,.2f} (registry active)")
        checks.append(f"court payments from company/corp cash: "
                      f"${self.court_paid_from_company_total:,.2f}; "
                      f"assessed but unpaid (no cash account): "
                      f"${self.court_unpaid_total:,.2f}")
        # Refuse lane: a fee shortfall (paid < billed) or a skipped
        # tax-tier credit is a FAIL, never a silent remainder.
        for _sf in getattr(self, "refuse_fee_shortfalls", []):
            gaps.append(f"refuse fee shortfall in {_sf['town']} "
                        f"({_sf['stream']}): billed ${_sf['fee']:.2f}, "
                        f"paid ${_sf['paid']:.2f}")
        for _sk in getattr(self, "refuse_tax_skipped", []):
            gaps.append(f"refuse fee tax skipped in {_sk['town']} "
                        f"({_sk['level']}): ${_sk['tax_share']:.2f}")
        passed, tchecks, tgaps = self.base.validate()
        checks.extend(tchecks)
        gaps.extend(tgaps)
        return len(gaps) == 0, checks, gaps
