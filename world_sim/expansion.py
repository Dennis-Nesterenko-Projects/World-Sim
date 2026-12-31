"""In-country expansion for World-Sim, on top of the media backbone.

WHAT WAS MISSING, AND WHAT THIS ADDS
--------------------------------------
the first entry had exactly three towns for every milestone, and no
way to grow: population pressure, unmet service demand, and
crowding had nowhere to go.  This layer adds expansion
*inside* the first entry only — a new town, and (where the run
reaches it) a new county — under the same country
government, the same currency, and the same national
systems.  There are NO borders, customs, tariffs, exchange
rates, interconnectors, or inter-country trade here, and
none is built: a new town inside the first entry is a new
administrative/geographic unit of the first entry, not a new
country, and the existing country/state/county governments
remain the only national-scale governments.

FORMATION IS A PROCESS, NOT AN APPEARANCE
------------------------------------------
A settlement goes proto -> charter -> building ->
operating, exactly as insurers, transport companies, and
media outlets formed before it:

  * Pressure.  Each day, for each original town, pressure
    is measured from backbone state, not invented: crowding
    (town population / occupied housing units) >= 4.0
    persons per occupied unit, unmet service demand
    (services layer last_stats, summed over needs) >= 40
    units/day, and town grievance (governments layer)
    >= 0.50.  A town counts as pressured only when all
    three hold; a candidate starts only after a town has
    been pressured for PRESSURE_DAYS consecutive days.
    (Housing vacancy alone is NOT the trigger: in the
    media run vacancy sits near 12%, above the 5% housing
    target, while occupied units still hold ~4.2 persons
    each and service unmet demand runs ~60-90/day per
    town — the pressure is crowding plus unmet demand,
    not a vacant-stock shortage, and the thresholds say
    so.)
  * Charter, routed by scale, as in the governments
    layer: if the settlement's origin towns all sit in
    one county, the county government charters it; if
    they span counties, the state (the state)
    charters it.  The charter score is
    0.5 * authority trust + 0.5 * holder approval, and
    the bar is 0.50.  A denied charter resets the
    pressure counters and is logged, not retried silently
    the next day.  This is a permit/charter decision by
    an existing government, never a vote.
  * Building.  Premises/infrastructure take BUILDING_DAYS
    days; the settlement government (below) pays the
    initial housing build cost, so a settlement cannot
    open with houses it never paid for.
  * Operating.  Migrants arrive daily from the origin
    towns.  Migrants are aggregate population, not named
    individuals, and they are NOT created population:
    every migrant is subtracted from an origin town's
    remaining population in the expansion ledger, so
    origin-remaining + settlement populations sum exactly
    to the original 27,000 (validated).

MIGRATION HAS A REAL BACKBONE EFFECT — AND A STATED LIMIT
------------------------------------------------------------
When migrants leave an origin town, the rental units they
occupied become vacant in the backbone housing stock:
origin stock rental_pop falls by migrants / 4 (the
backbone's 4-person household proxy) and vacant rises by
the same amount, total stock unchanged, so the housing
stock check (components sum to total) still passes and
the next day's backbone rent update sees the higher
vacancy rate.  That is a real effect on the backbone
ledger, not a shadow number.

The stated limit is the other direction: backbone town
populations are the constant TOWN_POPULATION tuple, and
backbone service demand, transport demand, and media
audience are computed from those constants, not from
the expansion ledger's remaining population.  So the
relief measured in this layer is the backbone vacancy
rate and rent path in the origin towns (vacancy rises
because freed units stay vacant in the backbone stock,
and the next day's rent update sees it), NOT a
backbone service-demand fall — feeding remaining
population back into backbone demand is a documented
future hook, and it is not claimed here.  Crowding in
the expansion ledger (remaining population per
occupied unit) is reported but is NOT claimed as
relief: migrants leave at exactly 4 persons per freed
unit, so that ratio barely moves; the relief is the
vacant units and the rent path, and the run summary
says so.

SETTLEMENT LEDGERS, NOT REGISTRY COMPANIES — WHY
--------------------------------------------------
Settlement enterprises, the settlement government, and
transport links are expansion-layer ledgers with their
own reconciled cash, NOT Company objects in the shared
registry.  The registry's town-keyed lookups assume the
three backbone towns (TOWN_POPULATION, county maps,
service demand), and registering a company in a fourth
town would silently feed it into backbone sponsor,
advertiser, and party selections that were never built
for it.  Promoting settlement enterprises to registry
Companies once the registry is town-agnostic is a
documented future hook; in this build their balances
reconcile exactly in the expansion validation instead,
and that limitation is stated, not hidden.

  * Settlement government: a standalone ledger, seeded
    at $5,000 — the same scale as an existing town
    council's seed treasury, a primitive like every other
    seed in this codebase, NOT deducted from a backbone
    county treasury (deducting it would break the
    backbone governments' exact budget reconciliation,
    which checks treasury = start + revenue - spending
    on its own treasuries).  Revenue is settlement
    enterprise tax (1% of revenue town tax + 21%
    corporate tax on cumulative profit, incremental,
    both credited to the settlement government in this
    layer; splitting the corporate share up to county /
    state / country is the same future hook as the
    registry promotion) plus housing contributions:
    each arriving household (4 migrants) contributes
    one unit's build cost ($18.20) to the government,
    which is exactly what its unit costs to build — so
    housing builds are funded by arrivals, not by
    draining the services budget, and the contribution
    is tracked separately in the government balance.
    Spending is $30/day town services (the backbone
    town spending line) plus housing build costs plus
    enterprise seeds.  The government balance is
    validated exactly.
  * Settlement enterprises: general spec rows
    (general_goods, general_services, transport_link),
    not a preset business list.  They form at population
    thresholds (goods 400, services 700, transport
    500 — the transport link enterprise is the link
    operator), with a $500 seed from the settlement
    government, 5 staff drawn from settlement residents,
    revenue = staff x $12/day (goods/services) or fares
    + freight (transport), wages $2/staff/day,
    maintenance $5/day, and distress/closure after 10
    negative-cash days (staff released to residents,
    which changes nothing about population — staff are
    residents, not extra people).
  * Settlement housing: units are built, not conjured.
    Initial stock at opening is 110 units for the 400
    opening migrants (4 persons/unit, 10 vacant), paid
    at the backbone housing build unit cost
    ($364 / 20 units = $18.20/unit).  Thereafter units
    are built up to 10/day when migrants make them
    needed (needed = ceil(population / 4) - stock),
    if the government treasury covers the cost; if it
    cannot, building stalls and the shortfall is
    reported as unhoused residents (population - 4 x
    stock), not hidden by inflating the stock.
  * Transport links: one link per origin town, with a
    distance generated deterministically from the
    settlement/origin pair (md5, 50-99 km — a spec row,
    not a preset route list).  Daily passenger demand is
    settlement population x 0.02 plus origin population
    x 0.001; freight demand is enterprises x 2/day.
    Travel time is ceil(distance / 60) days, capacity
    100 passengers/day per link; passengers/freight
    reconcile as generated = delivered + in transit +
    queued.  Fares ($5/passenger) and freight ($2/unit)
    are the transport enterprise's revenue, reconciled
    in its balance.
  * Media/communication coverage: the settlement has
    no backbone media company (the media layer iterates
    the three backbone towns), so coverage is reported
    honestly as coverage via origin-town outlets:
    settlement audience share = population x print
    penetration (0.08) when any origin town has an
    operating outlet, otherwise 0.  It is a derived
    coverage figure, not a fabricated outlet.

NEW COUNTY — TESTS ONLY IN A 75-DAY RUN
-----------------------------------------
A settlement may be promoted to a new county (a
standalone ledger, named from the settlement, seeded
like a town government) when its population reaches
COUNTY_POP_MIN = 2,000.  No settlement reaches that in
75 days at the migration rates above, so county
formation is proved in tests only and reported as a
zero in the run — not filled with a county that never
formed.  A new state layer is not reached at all: the
settlement sits inside an existing county (or, for a
multi-county settlement, under the existing state),
and creating a second state inside the first entry would need
a population and administrative scale this run does
not reach; it is not built here.

MIGRATION FLOW RECORD, CAPS, BACKBONE (Step 2 L2)
-------------------------------------------------
Every attempted migration flow is recorded append-only on
the expansion world (migration_flow, beside
migrants_by_origin): one row per (day, origin, destination,
kind) attempt, kind initial/daily/return/merge, with
requested (pre-cap ask), moved, both caps in persons
(rental_cap_persons, remaining_cap_persons), cap_reason
derived from caps versus requested (none/rental/remaining/
both), dest_kind (settlement/town), and treasury_contrib
(the existing settlement government credit, units x
UNIT_BUILD_COST; no payer exists -- migration mints that
treasury money, so no chain-complete claim is made).
Requested > 0 with moved == 0 is recorded (cap evidence);
no request issued (brake-held, pre-open, settlement cap)
is no row, so the record proves attempted flows only,
never total migration demand. Return rows (settlement ->
origin town) and merge rows (settlement -> host
settlement) are recorded where close/merge bypass the
mover. No cohort-mix field is stored and no cohort-vector
identity is claimed: arrivals mix is weighted by pinned
town population, not by actual per-origin moved shares
(mix-weight honesty is filed to Step 2 L3). Inter-town
migration does not exist here (TC12, filed to L3);
dest_kind town rows are return rows only.

Caps are declared in their existing form, not re-formed.
The rental-fuel cap BINDS: per-origin rental units x
PERSONS_PER_UNIT (4) persons, rental ceiling 15% of
households at day 1, replenished 0.2%/day of vacant units
capped at that ceiling -- recycled fuel: a move turns
rental into vacant, replenishment turns vacant back into
rental, so the same housing recycles into new fuel. The
remaining-population cap is pinned base minus net
migrants; births never refill it, cumulative moved can
never exceed the pinned-base total, and it never binds at
360 days; long-horizon binding by construction is filed.
The old fixed-pool form is already replaced; the residual
is these two day-1 ceilings, declared honest, never
closed unqualified. The growth brake reads the same fuel
function as the cap (_available_rental_migrants, one
formula source: sum of rental units x 4 persons).
Expiry: the Step 2 L3 dispatch brief rules cap
re-form/eligible-stock in/split/defer-with-expiry
explicitly; in any case a cap re-form panel is owed
before any 1080-day/3-year run claim or L5 closing,
whichever first.

Backbone settlement population is cumulative net migrants
(sum of flow moved in minus return/merge out), derived
and non-canonical permanent until re-ruled; settlement
cohorts equal backbone plus cumulative settlement
natural change (births minus deaths), the exact residual
reconciled in the demographics reader. Natural-change
rows are not migration flow rows. Live backbone readers
(non-canonical is not inert): expansion housing builds,
enterprise thresholds, county promotion, link demand,
media coverage, lifecycle triggers and validate;
demographics migration delta and validate; settlement
backbone courts/services/utilities/media demand;
towns-capital totals and validate; unified/security/
vehicle population reads; fixture conservation.

STEP 2 L3a — INTER-TOWN MIGRATION, CAP RE-FORM (register 6168-6170)
-------------------------------------------------
The L2 cap declaration above is the `_l3_off` legacy form; live
code supersedes it. Three independent inter-town channels
(wage on published_blended, grievance, hunger on
food_hunger_share_prev where that layer exists) share
k=1/360/day, no threshold, no summed score, within-country
pinned towns only — never hunger-dict keys, because settlements
sit in that dict at 1.0. Absent hunger is a recorded absent
state, never 0.0. Crowding is diagnostic only. All voluntary
requests for a day (channels + settlement daily/initial) come
from one snapshot; origin remaining and destination vacant caps
bind pro-rata, rental binds nothing and rental replenishment is
off live. Leavers free occupied pop units at actual occupancy,
rental/owner pro-rata; arrivals rent vacant units; family stock
is untouched. Settlement close returns actual per-origin stock
in full (the net-mbo clamp is deleted), merge moves the record
whole. Demographics owns cohorts and applies flow rows exactly
once. The settlement flat inflow is still a preset and still
most of the movers; families do not move, voluntary return and
settlement distress do not exist here, and magnitude is filed,
never tuned.

STEP 2 L3b -- HUNGER SEAM BOTH DIRECTIONS (register 6179-6182)
-----------------------------------------------------------------
The flat daily preset leaves the live path (``_l3b_off`` only).
Operating settlements compete in the hunger channel only, inside
the existing k*remaining*max_differential outflow split pro-rata,
so settlement count cannot grow total hunger outflow. Wage is
never read for a settlement (global bands x skill mix, a
composition artefact, not an offer) and grievance is recorded
absent, never defaulted. Eligibility is operating + hunger key
present + snapshot population > 0: the food layer publishes
hunger 0.0 when need is 0, so an emptied settlement would read
as the best-fed place in the world without the population guard.
need_today is not published to this closed set; population > 0
is the ruled equivalent, because need is 0 at the food step
exactly when place population was 0 then, a settlement founded
at 400 gets need > 0 the same day its key appears, and an
emptied settlement cannot refill without passing this guard.
A live path where population > 0 coexists with need-0 hunger
is a panel stop, not a quiet extra condition.

Voluntary return runs the other way on the same snapshot:
k*max(0, migrants_by_origin[origin])*positive hunger
differential per settlement-origin pair, vacant-capped with
inter-town flow. That allocates flow by origin stock; no
person-level origin memory exists, so nobody claims the same
people go home. Every voluntary origin is capped by
min(backbone stock, start-of-day cohort total) with one
pro-rata factor across all its requests that day, which makes
the 720-day cohort crash unreachable by construction.
Founding keeps the 400 charter preset, split by live remaining
through the shared cap; the growth brake is untouched.
Settlements stagnate at founding size until Step 3 gives them
jobs and food. That is the finding, never a tuning prompt.

BIRTHS-REFILL -- LIVE BACKBONE STOCK (register 6193-6197)
-------------------------------------------------------------
The L2/L3 declarations above are the ``_births_off`` form; live
code supersedes them where they say births never refill the
backbone, settlement population is cumulative net migrants, or
closure returns the migrant ledger. The cap never bound (0 of
8,053 origin-days) and closure deleted +4.647 (F5) / +15.363
(earth, per seed) people while the identity held to 1e-11:
people born in a settlement stayed in its cohorts, never entered
``s.population``, and the close rows returned only the migrant
ledger, so the retirement deleted the difference without any
validator seeing it.

Demographics now publishes a day-stamped natural snapshot before
the base step, and expansion stays the sole writer of its stock.
Towns derive remaining as (pinned base - net migrants) + natural
through yesterday, in exactly that order. Settlements apply the
snapshot delta to ``s.population`` once a day, before the L3
delta baseline, so every direct reader sees living people and the
delta checks never read natural change as flow. The cohort cap
stays min(live backbone, cohort total): the terms are equal at
day start to dust, and the guard is what makes that checkable.
An absent snapshot in a world nobody armed is backbone-only and
recorded absent; armed and missing, stamped for the wrong day,
or missing a place raises before the base step.

Flow rows move the people who are actually there. Closure
allocates live stock pro-rata by positive migrant shares
(arithmetic, not lineage), with founding shares from the initial
flow rows as the fallback and a loud error when neither exists;
merge gives the host everyone while its own natural counter stays
its own. Voluntary return scales with the same allocated live
basis. Retired births and deaths stay in the totals through the
retirement records, because fixing closure without preserving
that history would break the global identity by exactly the
people just rescued. Backbone readers -- migration outflow and
caps, founding shares, growth brake, crowding_remaining (the L3
differentials), leaver housing, settlement thresholds and
housing, and the service readers on remaining -- now read living
stock through yesterday. Pressure crowding too, since the
pinned-reader lane (register 6216-6218): _crowding delegates to
crowding_remaining (same-day remaining over occupied units,
CROWDING_MIN 4.0 = PERSONS_PER_UNIT, unmoved), and first-entry
backbone demand (transport/services/media/telecom, grievance
weights, capital staff, trades denominator) reads living
population at yesterday's refresh via world_state.
live_town_population. Named readers still pinned: the L3-off
branch, demographics settlement mix, exchange charter,
membership tests, landlord cache, construction/quick-start --
population isn't live everywhere, and settlements/second-entry/
earth fixtures have none of the backbone systems at all.
``_births_off`` restores the parent whole, leak included, and the older off flags imply it.

LIMITATIONS, STATED PLAINLY
----------------------------
- Migrants and settlement residents are aggregate
  population, not named individuals; no family moves
  to a settlement in this build (families stay in their
  backbone towns), and individual pop landlords /
  family migration are not claimed.
- One candidate settlement at a time; at most two
  settlements in a run (the second needs a fresh
  10-day pressure run after the first charters).
- Backbone demand reads yesterday's refresh (see above);
  settlements/second-entry/earth have no such systems.
- No real LLM call, no voting, no second country, no
  god-mode, no rollback, no ageing, no hardcoded ethnic
  identities, family names, company names, or town /
  county / state names.  Settlement names are generated
  from the parent county + an ordinal, not a preset
  list.  Deterministic offsets use hashlib.md5, never
  Python hash().
"""

from __future__ import annotations
from world_sim.neutral_gen import (
    PRIMARY_COUNTRY_ID,
)

import hashlib
import math
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from world_sim.governments import STATE_ID
from world_sim.media import MediaWorld
from world_sim.services import TOWNS, TOWN_POPULATION
from world_sim.wage_service import published_blended_wage as _wage_for
from world_sim.world_state import housing_stock

PERSONS_PER_UNIT = 4.0
# Step 2 L3a: one shared mobility coefficient, pre-registered
# with its derivation in the panel synthesis (a 100% differential
# e-folds an origin in about a sim-year). No per-channel dial,
# no threshold, never adjusted after seeing magnitudes.
L3_MOBILITY_K = 1.0 / 360.0
L3_CHANNELS = ("wage", "grievance", "hunger")
CROWDING_MIN = 4.0
UNMET_MIN = 40.0
GRIEVANCE_MIN = 0.50
PRESSURE_DAYS = 10
CHARTER_DAYS = 3
CHARTER_SCORE_MIN = 0.50
BUILDING_DAYS = 5
INITIAL_MIGRANTS = 400.0
DAILY_MIGRANTS_PER_ORIGIN = 4.0
INITIAL_HOUSING_UNITS = 110
UNIT_BUILD_COST = 18.20  # backbone housing build: $364 / 20 units
MAX_BUILDS_PER_DAY = 10
GOV_SEED = 5_000.0
GOV_SERVICES_PER_DAY = 30.0
ENTERPRISE_SEED = 500.0
ENTERPRISE_STAFF = 5
ENTERPRISE_REV_PER_STAFF = 12.0
WAGE_PER_DAY = 2.0
MAINT_PER_DAY = 5.0
TOWN_TAX_RATE = 0.01
CORPORATE_TAX_RATE = 0.21
DISTRESS_GRACE_DAYS = 10
MAX_SETTLEMENTS = 2
COUNTY_POP_MIN = 2_000.0
# Migration-fuel replenishment (2026-10-26, ranks 1-2 package):
# rental_pop is a HOUSING STOCK category, not population, so
# converting vacant units back to rental units creates no
# persons: the people who later move are still subtracted
# from origin-remaining population, and the expansion ledger
# still sums to exactly 27,000 (see validate()).  The source
# is real: origin towns build housing (housing layer builds
# 20 units/project when vacancy < 12%) and migration itself
# frees rental units to vacant, so vacant stock is a real,
# growing pool; a small daily share is re-let as households
# re-form in origin towns (children leaving home, new
# households forming).  The rate is a flow rate on a real
# stock, not a preset persons/day: 0.2% of vacant units/day,
# capped at each origin's initial rental stock (15% of
# households), so rental_pop can cycle vacant -> rental ->
# migrant -> vacant indefinitely but never exceed its day-1
# ceiling.  Daily migration pauses when fuel hits 0 (the
# _move_migrants cap) and resumes as fuel rebuilds, so
# settlements grow in pulses rather than stopping dead at
# the old 4,050-person exhaustion point.
VACANT_TO_RENTAL_RATE = 0.002
# Settlement lifecycle (2026-10-26, ranks 1-2 package):
# a settlement can CLOSE (abandonment / return migration)
# or MERGE into a larger settlement in the same county.
# Closure trigger: settlement government treasury below
# -$5,000 for 30 consecutive days (spending $30/day with
# enterprise tax revenue below it) AND no county promotion
# (a county seat cannot close without orphaning its county).
# Merger trigger: population below 400 for 30 consecutive
# days while another operating settlement in the same county
# has population above 1,000.  On closure, population returns
# to origins in proportion to that settlement's net migrant
# shares (migrants_by_origin is net, so origin-remaining
# rises by exactly the returned amount and the ledger still
# sums to 27,000); enterprises close; a negative treasury is
# written off (recorded, not transferred to the backbone,
# because backbone treasuries are separate ledgers) and a
# positive treasury is recorded as closed surplus, likewise
# not transferred.  On merger, population, enterprises and
# treasury move to the absorbing settlement, whose county
# and name are unchanged.  Both rules are tested by forced
# trigger; in-run settlement populations only grow (there
# is no settlement population-decline mechanism in the
# expansion model), so in-run closures/mergers are expected
# to be 0 and are reported as such.
SETTLEMENT_CLOSURE_DEBT = -5_000.0
SETTLEMENT_CLOSURE_DAYS = 30
SETTLEMENT_MERGER_POP_MAX = 400.0
SETTLEMENT_MERGER_HOST_POP_MIN = 1_000.0
# Town-spawn brake (2026-10-25 RULE CHANGE, "brake first"):
# In population_growth mode the old trigger (demographics
# total >= 27,005 and births > deaths) is permanently true
# once population grows at all, and there was no total cap,
# so a new town was founded roughly every 9 days from a
# handful of net births — six new towns from ~19 net people
# in a 75-day run, 37 settlements averaging ~109 people in
# a 360-day pilot, 0 counties.  That is not how human
# settlement works: people fill existing towns first, and a
# new town needs enough migrants and a viable population to
# support services before another town is founded.
# The brake is grow-existing-towns-first, ONE mechanism:
# a growth-triggered candidate only starts when the
# youngest operating settlement has reached
# MIN_YOUNGEST_SETTLEMENT_POP people AND enough rental
# migrants are actually available to found it (at least
# INITIAL_MIGRANTS persons).  1,000 is chosen because it
# supports every settlement enterprise spec (general_goods
# 400, transport_link 500, general_services 700) with
# margin — below that, founding another town would spread
# migrants thinner instead of filling the last town.
# The brake applies ONLY to growth-triggered starts: a
# pressure-triggered start in "pressure" (or "both") mode
# bypasses it, so pressure mode is preserved exactly.
# COUNTY_POP_MIN is unchanged at 2,000.
MIN_YOUNGEST_SETTLEMENT_POP = 1_000.0
COUNTY_SEED = 5_000.0
FARE_PER_PAX = 5.0
FREIGHT_PER_UNIT = 2.0
LINK_CAPACITY_PER_DAY = 100.0
LINK_SPEED_KM_PER_DAY = 60.0
PRINT_PENETRATION = 0.08

# Enterprise spec rows: (population threshold, kind label).
ENTERPRISE_SPECS: Dict[str, Dict[str, float]] = {
    "general_goods": {"pop_min": 400.0},
    "general_services": {"pop_min": 700.0},
    "transport_link": {"pop_min": 500.0},
}




def md5_offset(key: str) -> int:
    return int(hashlib.md5(key.encode()).hexdigest(), 16)


@dataclass
class SettlementEnterprise:
    name: str
    spec: str
    status: str = "operating"  # operating | distressed | closed
    staff: float = ENTERPRISE_STAFF
    seed_capital: float = ENTERPRISE_SEED
    cash: float = ENTERPRISE_SEED
    revenue_total: float = 0.0
    wages_total: float = 0.0
    maint_total: float = 0.0
    taxes_total: float = 0.0
    profit_total: float = 0.0
    tax_paid_total: float = 0.0
    # Settlement-backbone outflows tracked so the enterprise
    # cash identity stays exact (ranks 1-2): advertising paid
    # to a settlement media outlet, and corruption payments
    # to a county authority holder.
    ad_spend_total: float = 0.0
    corrupt_payment_total: float = 0.0
    distress_days: int = 0
    formed_day: Optional[int] = None


@dataclass
class LinkInTransit:
    origin: str
    pax: float
    goods: float
    days_remaining: int


@dataclass
class SettlementLink:
    origin: str
    distance_km: float = 0.0
    travel_days: int = 1
    pax_generated: float = 0.0
    pax_delivered: float = 0.0
    goods_generated: float = 0.0
    goods_delivered: float = 0.0
    fare_revenue: float = 0.0
    freight_revenue: float = 0.0
    in_transit: List[LinkInTransit] = field(default_factory=list)
    queue_pax: float = 0.0
    queue_goods: float = 0.0


@dataclass
class NewCounty:
    name: str
    settlement_name: str
    seed_capital: float = COUNTY_SEED
    treasury: float = COUNTY_SEED
    formed_day: Optional[int] = None


@dataclass
class Settlement:
    settlement_id: str
    name: str
    county_id: str
    county_name: str
    origins: Tuple[str, ...]
    dominant_origin: str
    status: str = "proto"  # proto | charter | building | operating
    trigger: str = "pressure"  # 'pressure' | 'population_growth'
    charter_authority_id: str = ""
    charter_level: str = ""
    charter_score: float = 0.0
    charter_day: Optional[int] = None
    formed_day: Optional[int] = None
    days_in_stage: int = 0
    population: float = 0.0
    migrants_total: float = 0.0
    migrants_by_origin: Dict[str, float] = field(default_factory=dict)
    housing_total: float = 0.0
    housing_built: float = 0.0
    gov_treasury: float = GOV_SEED
    gov_revenue_total: float = 0.0
    gov_contrib_total: float = 0.0
    gov_spending_total: float = 0.0
    gov_building_total: float = 0.0
    gov_seeds_total: float = 0.0
    gov_merged_total: float = 0.0  # treasury absorbed via merger
    enterprises: List[SettlementEnterprise] = field(default_factory=list)
    links: List[SettlementLink] = field(default_factory=list)
    counties: List[NewCounty] = field(default_factory=list)
    # Lifecycle (2026-10-26, ranks 1-2): closure/merger state.
    # migrants_by_origin (world and per-settlement) is NET
    # (gross moved minus returned) and drives
    # remaining_population(), so returning people restores
    # origin-remaining exactly.  migrants_total stays the
    # gross history for a closed settlement; returned_total
    # is the gross returned amount.
    returned_total: float = 0.0
    closed_day: Optional[int] = None
    closure_reason: str = ""
    debt_written_off: float = 0.0
    surplus_on_close: float = 0.0
    lifecycle_distress_days: int = 0
    merged_into: str = ""

    @property
    def occupied_units(self) -> float:
        return min(self.housing_total, math.ceil(self.population / PERSONS_PER_UNIT))

    @property
    def vacant_units(self) -> float:
        return max(0.0, self.housing_total - self.occupied_units)

    @property
    def unhoused(self) -> float:
        return max(0.0, self.population - PERSONS_PER_UNIT * self.housing_total)

    @property
    def vacancy_rate(self) -> float:
        return self.vacant_units / self.housing_total if self.housing_total > 0 else 0.0


class ExpansionWorld:
    """MediaWorld + in-country settlement expansion."""

    def __init__(self, seed: int = 20261024, countries=None):
        self.seed = seed
        self.day = 0
        self.media = MediaWorld(seed=seed, countries=countries)
        self.trans = self.media.trans
        self.prop = self.media.prop
        self.ins = self.media.ins
        self.housing = self.media.housing
        self.fam = self.media.fam
        self.comp = self.media.comp
        self.cw = self.media.cw
        self.svc = self.media.svc
        self.gov = self.media.gov
        self.inst = self.media.inst
        self.registry = self.media.registry
        self.families = self.media.families
        self.events: List[str] = []
        # GRIEVANCE-TRUTH AUDIT: fallback flag (see _grievance).
        self.grievance_fallback_used: bool = False
        self.grievance_fallback_towns: List[str] = []
        self.settlements: List[Settlement] = []
        # Towns + capital hook (2026-10-25): expansion mode is a
        # documented setting, NOT a code rewrite.  "pressure" is
        # the original behaviour and the default, preserved
        # exactly.  "population_growth" starts candidates on
        # population growth alone (flag set by the wrapping
        # layer from demographics state, see world_sim/
        # towns_capital.py); "both" allows either trigger.
        # max_settlements_limit is the cap for this world:
        # MAX_SETTLEMENTS (2) by default; the population-
        # growth option sets it to float("inf") — no total
        # cap, one candidate at a time still.
        self.expansion_mode: str = "pressure"
        self.max_settlements_limit: float = float(MAX_SETTLEMENTS)
        self._pop_growth_ready: bool = False
        self._counter = 0
        self._growth_brake_blocked_days: int = 0
        self._pressure_days: Dict[str, int] = {t: 0 for t in self._union_towns()}
        self._candidate: Optional[Settlement] = None
        self._candidate_proto_town: str = ""
        self.total_migrants: float = 0.0
        self.migrants_by_origin: Dict[str, float] = {t: 0.0 for t in self._union_towns()}
        # Step 2 L2 flow record: append-only, full retention,
        # one dict row per attempted flow (see module
        # docstring). Plain list of dicts, pickles with the
        # world; pre-L2 pickles lack it and every read/write
        # site lazy-inits via getattr default [].
        self.migration_flow: List[dict] = []
        # Step 2 L3a controls. _l3_off restores the dispatch
        # parent whole (channels, row cohorts, rental fuel +
        # replenishment, housing occupation, close clamp).
        # _l3_selectivity_off keeps flows/caps with flat cohort
        # propensities (demographics reads it); _l3_cap_only is
        # the disclosed cap-only probe flag, gated by _l3_off.
        self._l3_off: bool = False
        # L3b controls. _l3b_off restores the L3a parent whole
        # (flat daily, pinned initial shares, no cohort cap, no
        # return, settlements out of the hunger set);
        # _l3b_return_off separates return for attribution.
        self._l3b_off: bool = False
        self._l3b_return_off: bool = False
        # Births-refill (register 6193-6197). _births_off restores
        # the dispatch parent whole, closure leak included; it
        # joins the off-set by default (6159(3)), so _l3_off and
        # _l3b_off imply it and every older off anchor keeps its
        # numbers. Snapshot/applied/retired state lazy-inits on
        # use as well, because old pickles lack all of it.
        self._births_off: bool = False
        self._births_snapshot: Optional[dict] = None
        self._births_provider_expected: bool = False
        self._births_applied: Dict[str, float] = {}
        self._births_retired_applied: Dict[str, float] = {}
        self._births_pending_retirements: List[dict] = []
        self._l3_selectivity_off: bool = False
        self._l3_cap_only: bool = False
        self.l3_day_records: List[dict] = []
        self._l3_plan: Optional[dict] = None
        # Step 2 L4 controls. _l4_off skips selection whole
        # (parent exact, counters included). The relocation
        # record is its own list, never migration_flow:
        # demographics moves cohorts for any migration_flow
        # row with moved > 0, so a separate container is
        # excluded from the validator / mbo / cohort writer
        # by construction. Lazy-init at every site for old
        # pickles.
        self._l4_off: bool = False
        self.family_relocation_flow: List[dict] = []
        self.l4_counters: Dict[str, int] = {}
        self.l4_fare_total: float = 0.0
        self.origin_vacant_freed: Dict[str, float] = {t: 0.0 for t in self._union_towns()}
        # Rank 1 replenishment: day-1 rental ceiling per origin
        # (15% of households), captured before any migration.
        self.rental_cap: Dict[str, float] = {
            t: self.housing.stocks[t].rental_pop for t in self._union_towns()}
        self.replenished_units_total: float = 0.0
        self.returned_total: float = 0.0
        self.closed_settlements: int = 0
        self.merged_settlements: int = 0
        self.debt_written_off_total: float = 0.0
        self.surplus_on_close_total: float = 0.0
        self._rent_at_first_operating: Dict[str, float] = {}
        self._crowding_at_first_operating: Dict[str, float] = {}
        # POPULATION REFRESH (tribunal Q-PR-1, base-pinning): the
        # migration base per town, pinned at creation from the live
        # population (== seed value on fresh worlds). _town_population
        # reads this base, never the refreshed Town.population, so
        # remaining_population keeps exactly its current semantics
        # (base - net migrants) and the refresh cannot corrupt its
        # own source on day 2. Pre-refresh pickles lack this
        # attribute; the refresh pins it lazily at first refresh
        # (see world_sim/population_refresh.py).
        self._migration_base: Dict[str, float] = {
            t: self._town_population(t) for t in self._union_towns()}

    def _next_id(self, prefix: str) -> str:
        self._counter += 1
        return f"{prefix}_{self._counter:04d}"

    # -- pressure -------------------------------------------------------
    def _pinned_is_off(self) -> bool:
        # One transient switch on the shared cw (never
        # checkpointed; register 6201/6216-6218).
        return bool(getattr(getattr(self, "cw", None),
                            "_pinned_off", False))

    def _crowding(self, town: str) -> float:
        # One crowding function: live delegates to
        # crowding_remaining (same-day remaining / occupied;
        # housing_stock and stocks[town] are the same record).
        # _pinned_off restores the pinned-base parent exactly.
        if not self._pinned_is_off():
            return self.crowding_remaining(town)
        stock = housing_stock(self.housing, town)
        occupied = stock.total - stock.vacant
        if occupied <= 0:
            return 0.0
        return self._town_population(town) / occupied

    def _unmet(self, town: str) -> float:
        stats = getattr(self.svc, "last_stats", {}) or {}
        total = 0.0
        for (t, _need), s in stats.items():
            if t == town:
                total += s.get("unmet", 0.0)
        return total

    def _grievance(self, town: str) -> float:
        # GRIEVANCE-TRUTH AUDIT (D8 step 4): 0.0 was already
        # the correct fallback value; only the labelling is
        # new, so a reader can tell measured 0.0 from fallback.
        try:
            return float(self.gov.town_grievance(town))
        except Exception:
            self.grievance_fallback_used = True
            towns = getattr(self, "grievance_fallback_towns", None)
            if towns is None:
                towns = []
                self.grievance_fallback_towns = towns
            if town not in towns:
                towns.append(town)
            return 0.0

    def _pressured_towns(self) -> List[str]:
        out = []
        for town in self._union_towns():
            if (self._crowding(town) >= CROWDING_MIN
                    and self._unmet(town) >= UNMET_MIN
                    and self._grievance(town) >= GRIEVANCE_MIN):
                out.append(town)
        return out

    def _county_name(self, county_id: str) -> str:
        gov = self.gov.governments.get(county_id)
        return gov.name if gov is not None else county_id

    # -- candidate lifecycle --------------------------------------------
    def _start_candidate(self, dominant: str, pressured: List[str],
                         trigger: str = "pressure") -> None:
        # REGISTRY (phase 2): pressure origins are filtered to
        # the dominant town's country — a settlement never
        # mixes origins across countries (no cross-border
        # migration mechanism exists yet). County/state come
        # from the registry, not the first entry literals.
        from world_sim.country_registry import get_registry
        _reg = get_registry(self.cw)
        if trigger == "pressure":
            _dc = _reg.country_of_town(dominant) or PRIMARY_COUNTRY_ID
            pressured = [t for t in pressured
                         if (_reg.country_of_town(t) or PRIMARY_COUNTRY_ID) == _dc]
        counties = {_reg.town_county(t) for t in pressured}
        if len(counties) == 1:
            county_id = next(iter(counties))
            level, authority_id = "county", county_id
        else:
            county_id = _reg.town_county(dominant)
            _entry = _reg.entry_for_town(dominant)
            level, authority_id = "state", (
                _entry.state_id if _entry is not None else STATE_ID)
        n = len(self.settlements) + 1
        name = f"{self._county_name(county_id)} New Town {n}"
        cand = Settlement(
            settlement_id=self._next_id("settlement"),
            name=name, county_id=county_id,
            county_name=self._county_name(county_id),
            origins=tuple(pressured), dominant_origin=dominant,
            status="charter", trigger=trigger,
            charter_level=level,
            charter_authority_id=authority_id)
        self._candidate = cand
        self.events.append(
            f"day {self.day}: expansion candidate {name}: proto complete "
            f"in {dominant} (origins {list(pressured)}, trigger "
            f"{trigger}, charter routed to {level} authority "
            f"{authority_id})")

    # -- town-spawn brake --------------------------------------------

    # -- Step 2 L3a migration ----------------------------------------
    def _l3_enabled(self) -> bool:
        return not getattr(self, "_l3_off", False)

    def _l3b_enabled(self) -> bool:
        return self._l3_enabled() and not getattr(self, "_l3b_off", False)

    def _births_enabled(self) -> bool:
        # One flag, in the off-set by default: the legacy delta
        # path (_l3_off) would read ingested natural change as
        # migration, and _l3b_off anchors predate this lane, so
        # both imply births off. _births_off alone restores the
        # immediate parent.
        return self._l3b_enabled() and not getattr(
            self, "_births_off", False)

    def _births_live_snapshot(self):
        """Today's natural snapshot, or None when unarmed/off.

        None means absent -- backbone-only stock, never a
        measured 0.0. Callers that need the loud form go through
        _births_check_snapshot.
        """
        if not self._births_enabled():
            return None
        snap = getattr(self, "_births_snapshot", None)
        return snap if isinstance(snap, dict) else None

    def _births_dict(self, name: str) -> dict:
        out = getattr(self, name, None)
        if not isinstance(out, dict):
            out = {}
            setattr(self, name, out)
        return out

    def _births_check_snapshot(self, expected_day: int):
        """Loud versus absent, before any base-step work.

        Unarmed and absent is a legitimate standalone world.
        Armed and missing, stamped for the wrong day, or missing
        a town or operating settlement raises: the failure to
        fear isn't a crash, it's a live chain running
        backbone-only for 360 days looking plausible.
        """
        if not self._births_enabled():
            return None
        snap = getattr(self, "_births_snapshot", None)
        armed = bool(getattr(self, "_births_provider_expected", False))
        if not isinstance(snap, dict):
            if armed:
                raise ValueError(
                    "births snapshot absent in an armed demographics world")
            return None
        if int(snap.get("day", -1)) != int(expected_day):
            raise ValueError(
                f"births snapshot stamped day {snap.get('day')}, "
                f"expected {expected_day}")
        natural = snap.get("natural") or {}
        missing = [t for t in self._union_towns() if t not in natural]
        missing += [s.settlement_id for s in self.settlements
                    if s.status == "operating"
                    and s.settlement_id not in natural]
        if missing:
            raise ValueError(
                f"births snapshot missing live places {missing}")
        return snap

    def _births_ingest(self, expected_day: int) -> None:
        """Apply today's natural snapshot to settlement stock.

        Runs inside demographics' publish, before _l3_before
        captures the delta baseline. Towns derive their natural
        term from the snapshot on every read, so only settlements
        carry an applied counter; the delta form means a repeated
        publish of the same day moves nothing twice.
        """
        snap = self._births_check_snapshot(expected_day)
        if snap is None:
            return
        applied = self._births_dict("_births_applied")
        for s in self.settlements:
            if s.status != "operating":
                continue
            natural = float(snap["natural"][s.settlement_id])
            delta = natural - float(applied.get(s.settlement_id, 0.0))
            s.population += delta
            applied[s.settlement_id] = natural

    def _births_allocate_live(self, s, live: float, shares=None,
                              loud: bool = True) -> dict:
        """Allocate live stock pro-rata by positive migrant shares.

        Negative-share towns get nothing, and their world ledger
        doesn't move. No positive shares falls back to the
        founding shares in the initial flow rows for this
        settlement (seed_mix is cohort bands, not origins).
        Neither is a loud error at closure, never an equal split;
        voluntary return passes loud=False because a hand-built
        settlement with no ledger and no founding rows simply
        has nobody who can return, and its look-counters say so.
        """
        if live == 0.0:
            return {}
        raw = dict(s.migrants_by_origin if shares is None else shares)
        pos = {t: float(v) for t, v in raw.items() if float(v) > 0}
        if not pos:
            founding: Dict[str, float] = {}
            for row in getattr(self, "migration_flow", None) or []:
                if (row.get("kind") == "initial"
                        and row.get("destination_id") == s.settlement_id
                        and float(row.get("moved", 0.0)) > 0):
                    founding[row["origin_id"]] = (
                        founding.get(row["origin_id"], 0.0)
                        + float(row["moved"]))
            pos = {t: v for t, v in founding.items() if v > 0}
        if not pos:
            if loud:
                raise ValueError(
                    f"births close: {s.settlement_id} holds {live} "
                    "people with no positive migrant shares and no "
                    "founding flow rows")
            return {}
        total = sum(pos.values())
        return {t: live * v / total for t, v in pos.items()}

    def _births_stash_retirement(self, s, kind: str, live: float,
                                 ledger: dict, moved: dict,
                                 host=None) -> None:
        """Pending retirement info for demographics to fold in.

        Expansion knows what the rows actually moved; demographics
        owns the record. Applied natural moves live -> retired
        here, at the call, or a re-formed settlement would inherit
        a negative delta on its first ingest.
        """
        pending = getattr(self, "_births_pending_retirements", None)
        if not isinstance(pending, list):
            pending = self._births_pending_retirements = []
        applied = self._births_dict("_births_applied")
        retired = self._births_dict("_births_retired_applied")
        own = float(applied.pop(s.settlement_id, 0.0))
        retired[s.settlement_id] = (
            float(retired.get(s.settlement_id, 0.0)) + own)
        pending.append({
            "kind": kind,
            "settlement_id": s.settlement_id,
            "settlement": s.name,
            "day": int(self.day),
            "live_at_call": float(live),
            "migrants_by_origin_at_call": {
                t: float(v) for t, v in ledger.items()},
            "actual_moved_by_row": {
                t: float(v) for t, v in moved.items()},
            "actual_moved": float(sum(moved.values())),
            "applied_natural": own,
            "host_settlement_id": (
                host.settlement_id if host is not None else None),
        })

    def _l3_country(self, town: str) -> str:
        from world_sim.country_registry import get_registry
        return get_registry(self.cw).country_of_town(town) or PRIMARY_COUNTRY_ID

    def _l3_snapshot(self) -> dict:
        snap = {}
        for t in self._union_towns():
            st = self.housing.stocks[t]
            snap[t] = {
                "remaining": float(self.remaining_population(t)),
                "vacant": float(st.vacant),
                "rental_pop": float(st.rental_pop),
                "owner_pop": float(st.owner_pop),
                "occupied_pop": float(st.rental_pop + st.owner_pop),
                "rental_cap_persons": max(0.0, float(st.rental_pop)) * PERSONS_PER_UNIT,
                "crowding_remaining": float(self.crowding_remaining(t)),
            }
        if self._l3b_enabled():
            # Start-of-day cohort totals, published by demographics
            # before base.step() (exact: cohorts still hold d-1
            # values and rows apply against that stock). Standalone
            # expansion has no provider and records it absent; a
            # live demographics world missing it is loud.
            prov = getattr(self, "_l3b_cohort_totals", None)
            expected = bool(getattr(
                self, "_l3b_cohort_provider_expected", False))
            if expected and not isinstance(prov, dict):
                raise ValueError(
                    "L3b cohort provider absent in a live demographics world")
            for t in self._union_towns():
                total = prov.get(t) if isinstance(prov, dict) else None
                if expected and total is None:
                    raise ValueError(f"L3b cohort provider missing town {t!r}")
                snap[t]["cohort_total"] = (
                    float(total) if total is not None else None)
                snap[t]["cohort_provider_present"] = isinstance(prov, dict)
            for s in self.settlements:
                if s.status != "operating":
                    continue
                total = (prov.get(s.settlement_id)
                         if isinstance(prov, dict) else None)
                # A settlement demographics has not seeded yet
                # (hand-built fixture) carries cohort_total None:
                # backbone cap only, recorded, never invented.
                snap[s.settlement_id] = {
                    "remaining": float(s.population),
                    "population": float(s.population),
                    "vacant": float(s.vacant_units),
                    "housing_total": float(s.housing_total),
                    "status": s.status,
                    "migrants_by_origin": {
                        t: float(v)
                        for t, v in s.migrants_by_origin.items()},
                    "cohort_total": float(total) if total is not None else None,
                    "cohort_provider_present": isinstance(prov, dict),
                }
        return snap

    def _l3b_settlement_state(self, snap, hd, hunger_present, towns):
        """Eligibility + absent records for settlements today.

        Guard, load-bearing: operating + hunger key present +
        snapshot population > 0 (see module docstring for the
        need-0 equivalence). Wage is never read here and
        _grievance is never called on a settlement; both are
        filed as exclusions with reasons and look-counters."""
        eligible, excluded, operating = [], [], []
        for s in self.settlements:
            pop = float(snap.get(s.settlement_id, {}).get(
                "population", s.population))
            key = bool(hunger_present and s.name in hd)
            if s.status == "operating":
                operating.append(s.settlement_id)
            if s.status != "operating":
                reason = "not_operating"
            elif not key:
                reason = "absent"
            elif pop <= 0:
                reason = "population_zero"
            else:
                eligible.append(s)
                continue
            excluded.append({"settlement_id": s.settlement_id,
                             "status": s.status, "population": pop,
                             "hunger_key_present": key, "reason": reason})
        cand = self._candidate
        state = {
            "cohort_provider_present": bool(
                towns and snap[towns[0]].get("cohort_provider_present")),
            "settlements_operating": operating,
            "eligible_hunger": [s.settlement_id for s in eligible],
            "excluded": excluded,
            # Opening-day snapshot has no key and is not eligible,
            # full stop; filed so proof can see the look.
            "candidate": ({"settlement_id": cand.settlement_id,
                           "status": cand.status,
                           "hunger_key_present": bool(
                               hunger_present and cand.name in hd),
                           "eligible": False,
                           "reason": ("absent" if not (
                               hunger_present and cand.name in hd)
                               else "not_operating_at_snapshot")}
                          if cand is not None else None),
            "settlement_exclusions": {
                "wage": {"count": len(operating),
                         "reason": "wage_not_offer_composition_artefact",
                         "evaluated": 0},
                "grievance": {
                    "present": False,
                    "reason": "no_settlement_grievance_writer",
                    "evaluated": 0,
                    "eligible_pair_days": len(towns) * len(operating),
                    "count": len(operating)},
                "hunger_absent_key": {
                    "count": sum(1 for e in excluded
                                 if e["reason"] == "absent"),
                    "reason": "absent"},
            },
            "return_off": bool(getattr(self, "_l3b_return_off", False)),
        }
        return eligible, state

    def _l3_channel_requests(self, snap: dict):
        """Inter-town requests + look-counters from one snapshot.

        Eligible places are pinned towns within country, never
        signal-dict keys. Hunger absence is recorded as absent
        (evaluated 0), never defaulted to a measured 0.0; a
        present dict missing an eligible town raises."""
        towns = list(self._union_towns())
        countries = {t: self._l3_country(t) for t in towns}
        pairs = [(o, d) for o in towns for d in towns
                 if o != d and countries[o] == countries[d]]
        signals = {
            "wage": {t: float(_wage_for(self.cw, t)) for t in towns},
            "grievance": {t: float(self._grievance(t)) for t in towns},
        }
        hd = getattr(self.cw, "food_hunger_share_prev", None)
        hunger_present = isinstance(hd, dict) and bool(hd)
        excluded = sorted(k for k in hd if k not in towns) if hunger_present else []
        if hunger_present:
            missing = [t for t in towns if t not in hd]
            if missing:
                raise ValueError(
                    f"L3 hunger dict present but missing eligible towns {missing}")
            signals["hunger"] = {t: float(hd[t]) for t in towns}
        record = {"day": self.day, "channels": {},
                  "hunger_excluded_settlement_keys": len(excluded),
                  "cap_only": bool(getattr(self, "_l3_cap_only", False)),
                  "snapshot": snap}
        requests = []
        l3b = self._l3b_enabled()
        eligible_settlements = []
        if l3b:
            # A town falling back to grievance 0.0 is the same fake
            # as a settlement one; naming an eligible town is loud.
            bad = [t for t in getattr(self, "grievance_fallback_towns", [])
                   if t in towns]
            if bad:
                raise ValueError(
                    f"L3b grievance fallback names eligible towns {bad}")
            eligible_settlements, record["l3b"] = \
                self._l3b_settlement_state(snap, hd, hunger_present, towns)
            if not hunger_present:
                n_op = len(record["l3b"]["settlements_operating"])
                for key in ("hunger_inflow", "voluntary_return"):
                    record["l3b"][key] = {
                        "present": False, "reason": "no_food_layer",
                        "eligible_settlement_days": n_op,
                        "eligible_pair_days": n_op * len(towns),
                        "evaluated": 0, "positive": 0,
                        "positive_caps": 0, "pairs": []}
        def diff_of(ch, o, d):
            a, b = signals[ch][o], signals[ch][d]
            if ch == "wage":
                return (b - a) / a if a > 0 else 0.0
            return a - b
        for ch in L3_CHANNELS:
            if ch == "hunger" and not hunger_present:
                record["channels"][ch] = {
                    "present": False, "reason": "no_food_layer",
                    "eligible_pair_days": len(pairs), "evaluated": 0,
                    "positive": 0, "positive_caps": 0, "pairs": []}
                continue
            rows = []
            for o, d in pairs:
                dif = diff_of(ch, o, d)
                rows.append({"origin_id": o, "destination_id": d,
                             "differential": dif,
                             "signal_origin": signals[ch][o],
                             "signal_destination": signals[ch][d],
                             "caps_positive": bool(
                                 snap[o]["remaining"] > 0
                                 and snap[d]["vacant"] * PERSONS_PER_UNIT > 0)})
            record["channels"][ch] = {
                "present": True, "eligible_pair_days": len(pairs),
                "evaluated": len(rows),
                "positive": sum(1 for r in rows if r["differential"] > 0),
                "positive_caps": sum(1 for r in rows
                                     if r["differential"] > 0 and r["caps_positive"]),
                "pairs": rows}
            sett_rows = []
            if l3b and ch == "hunger":
                for o in towns:
                    for s in eligible_settlements:
                        if self._settlement_country(s) != countries[o]:
                            continue
                        dif = signals[ch][o] - float(hd[s.name])
                        sett_rows.append({
                            "origin_id": o,
                            "destination_id": s.settlement_id,
                            "dest_kind": "settlement",
                            "differential": dif,
                            "signal_origin": signals[ch][o],
                            "signal_destination": float(hd[s.name]),
                            "settlement_population_snapshot":
                                snap[s.settlement_id]["population"],
                            "caps_positive": bool(snap[o]["remaining"] > 0)})
                record["l3b"]["hunger_inflow"] = {
                    "present": True,
                    "eligible_settlement_days": len(eligible_settlements),
                    "eligible_pair_days": len(sett_rows),
                    "evaluated": len(sett_rows),
                    "positive": sum(1 for r in sett_rows
                                    if r["differential"] > 0),
                    "positive_caps": sum(
                        1 for r in sett_rows if r["differential"] > 0
                        and r["caps_positive"]),
                    "pairs": sett_rows}
            if record["cap_only"]:
                continue
            for o in towns:
                pos = [r for r in rows if r["origin_id"] == o
                       and r["differential"] > 0]
                pos += [r for r in sett_rows if r["origin_id"] == o
                        and r["differential"] > 0]
                rem = max(0.0, snap[o]["remaining"])
                if not pos or rem <= 0:
                    continue
                mx = max(r["differential"] for r in pos)
                total_dif = sum(r["differential"] for r in pos)
                outflow = L3_MOBILITY_K * rem * mx
                for r in pos:
                    is_sett = r.get("dest_kind") == "settlement"
                    req = {
                        "origin_id": o, "destination_id": r["destination_id"],
                        "dest_kind": "settlement" if is_sett else "town",
                        "kind": "voluntary_inflow" if is_sett else "inter_town",
                        "channel": ch,
                        "requested": outflow * r["differential"] / total_dif,
                        "differential": r["differential"],
                        "signal_origin": r["signal_origin"],
                        "signal_destination": r["signal_destination"],
                        "max_differential": mx,
                        "differential_sum": total_dif}
                    if is_sett:
                        sid = r["destination_id"]
                        req["settlement_population_snapshot"] = \
                            snap[sid]["population"]
                        req["settlement_vacant_units_snapshot"] = \
                            snap[sid]["vacant"]
                    requests.append(req)
        if l3b and hunger_present:
            ret_rows = []
            for s in eligible_settlements:
                ss = snap[s.settlement_id]
                origins = list(dict.fromkeys(
                    list(s.origins) + list(ss["migrants_by_origin"])))
                # Births-refill: the return basis is live stock
                # allocated by positive migrant shares, so
                # settlement-born people can leave too. The row
                # records the ledger and the allocated basis both;
                # off keeps the per-origin ledger as the basis.
                basis = (self._births_allocate_live(
                    s, float(ss["population"]),
                    shares=ss["migrants_by_origin"], loud=False)
                    if self._births_enabled() else {})
                for t in origins:
                    if t not in towns:
                        continue
                    stock = float(ss["migrants_by_origin"].get(t, 0.0))
                    live_basis = (float(basis.get(t, 0.0))
                                  if self._births_enabled() else stock)
                    dif = float(hd[s.name]) - signals["hunger"][t]
                    ret_rows.append({
                        "origin_id": s.settlement_id, "destination_id": t,
                        "differential": dif,
                        "signal_origin": float(hd[s.name]),
                        "signal_destination": signals["hunger"][t],
                        "mbo_stock_snapshot": stock,
                        "live_basis_snapshot": live_basis,
                        "settlement_population_snapshot": ss["population"],
                        "caps_positive": bool(
                            live_basis > 0 and ss["population"] > 0
                            and snap[t]["vacant"] * PERSONS_PER_UNIT > 0)})
            record["l3b"]["voluntary_return"] = {
                "present": True,
                "eligible_settlement_days": len(eligible_settlements),
                "eligible_pair_days": len(ret_rows),
                "evaluated": len(ret_rows),
                "positive": sum(1 for r in ret_rows
                                if r["differential"] > 0
                                and r["live_basis_snapshot"] > 0),
                "positive_caps": sum(
                    1 for r in ret_rows if r["differential"] > 0
                    and r["caps_positive"]),
                "pairs": ret_rows}
            if not record["cap_only"] and not getattr(
                    self, "_l3b_return_off", False):
                for r in ret_rows:
                    amt = (L3_MOBILITY_K
                           * max(0.0, r["live_basis_snapshot"])
                           * max(0.0, r["differential"]))
                    if amt <= 0:
                        continue
                    sid = r["origin_id"]
                    requests.append({
                        "origin_id": sid,
                        "destination_id": r["destination_id"],
                        "dest_kind": "town", "kind": "voluntary_return",
                        "channel": "hunger", "requested": amt,
                        "differential": r["differential"],
                        "signal_origin": r["signal_origin"],
                        "signal_destination": r["signal_destination"],
                        "max_differential": r["differential"],
                        "differential_sum": r["differential"],
                        "mbo_stock_snapshot": r["mbo_stock_snapshot"],
                        **({"live_basis_snapshot":
                            r["live_basis_snapshot"]}
                           if self._births_enabled() else {}),
                        "settlement_population_snapshot":
                            snap[sid]["population"],
                        "settlement_vacant_units_snapshot": snap[sid]["vacant"]})
        crowd = []
        for o, d in pairs:
            crowd.append({"origin_id": o, "destination_id": d,
                          "crowding_remaining_origin": snap[o]["crowding_remaining"],
                          "crowding_remaining_destination": snap[d]["crowding_remaining"],
                          "differential": snap[o]["crowding_remaining"]
                          - snap[d]["crowding_remaining"]})
        record["channels"]["crowding"] = {
            "present": True, "driver": False,
            "eligible_pair_days": len(pairs), "evaluated": len(crowd),
            "positive": sum(1 for r in crowd if r["differential"] > 0),
            "positive_caps": sum(
                1 for r in crowd if r["differential"] > 0
                and snap[r["origin_id"]]["remaining"] > 0
                and snap[r["destination_id"]]["vacant"] > 0),
            "pairs": crowd}
        return requests, record

    def _l3_allocate(self, requests: list, snap: dict) -> list:
        """Shared caps pro-rata: origin remaining first as a cap
        type, then destination vacant (towns only). No entity
        order priority; every factor lands on the request so
        moved recomputes from the record alone."""
        for r in requests:
            r["origin_cap_factor"] = 1.0
            r["destination_cap_factor"] = 1.0
            r["destination_cap_persons"] = (
                max(0.0, snap[r["destination_id"]]["vacant"]) * PERSONS_PER_UNIT
                if r["dest_kind"] == "town" else None)
        by_origin = {}
        for r in requests:
            by_origin[r["origin_id"]] = by_origin.get(r["origin_id"], 0.0) + r["requested"]
        for r in requests:
            total = by_origin[r["origin_id"]]
            osnap = snap[r["origin_id"]]
            cap = max(0.0, osnap["remaining"])
            if self._l3b_enabled():
                # One identity, all origins: min(backbone stock,
                # cohort total), one pro-rata factor across every
                # voluntary request from that origin today.
                kind = "population" if "population" in osnap else "remaining"
                cohort = osnap.get("cohort_total")
                if cohort is not None and max(0.0, cohort) < cap:
                    cap, kind = max(0.0, cohort), "cohort_stock"
                r["origin_cap_persons"] = cap
                r["origin_cap_kind"] = kind
                r["cohort_total_snapshot"] = cohort
                r["cohort_provider_present"] = bool(
                    osnap.get("cohort_provider_present"))
            r["origin_request_total"] = total
            if total > cap and total > 0:
                r["origin_cap_factor"] = cap / total
            r["moved"] = r["requested"] * r["origin_cap_factor"]
        by_dest = {}
        for r in requests:
            if r["dest_kind"] == "town":
                by_dest[r["destination_id"]] = by_dest.get(r["destination_id"], 0.0) + r["moved"]
        for r in requests:
            r["destination_request_total"] = (
                by_dest.get(r["destination_id"]) if r["dest_kind"] == "town" else None)
            if r["dest_kind"] == "town":
                total = by_dest[r["destination_id"]]
                cap = r["destination_cap_persons"]
                if total > cap and total > 0:
                    r["destination_cap_factor"] = cap / total
                    r["moved"] *= r["destination_cap_factor"]
            o, d = r["origin_cap_factor"] < 1.0, r["destination_cap_factor"] < 1.0
            okind = r.get("origin_cap_kind", "remaining")
            r["cap_reason"] = (f"{okind}+vacant" if o and d else
                               okind if o else "vacant" if d else "none")
        return requests

    def _l3_plan_day(self) -> dict:
        snap = self._l3_snapshot()
        requests, record = self._l3_channel_requests(snap)
        def add_settlement(s, migrants, kind):
            for t, amt in migrants.items():
                if amt > 0:
                    req = {
                        "origin_id": t, "destination_id": s.settlement_id,
                        "dest_kind": "settlement", "kind": kind,
                        "channel": None, "requested": float(amt),
                        "differential": None, "signal_origin": None,
                        "signal_destination": None,
                        "max_differential": None, "differential_sum": None}
                    if self._l3b_enabled() and kind == "initial":
                        req["initial_planned_persons"] = INITIAL_MIGRANTS
                        req["founding_share_basis"] = "live_remaining"
                        req["crowding_excess_persons"] = (
                            snap[t]["remaining"]
                            - PERSONS_PER_UNIT * snap[t]["occupied_pop"])
                    requests.append(req)
        cand = self._candidate
        opening = cand is not None and (
            cand.status == "held"
            or (cand.status == "building"
                and cand.days_in_stage + 1 >= BUILDING_DAYS))
        initial = {}
        if opening:
            initial[cand.settlement_id] = self._initial_migrants(cand, snap)
            add_settlement(cand, initial[cand.settlement_id], "initial")
            if not self._l3b_enabled():
                # _l3b_off only: a settlement opening today also
                # steps today, so its flat daily request belongs
                # in the same snapshot.
                add_settlement(cand, {t: DAILY_MIGRANTS_PER_ORIGIN
                                      for t in cand.origins}, "daily")
        if not self._l3b_enabled():
            for s in self.settlements:
                if s.status == "operating":
                    add_settlement(s, {t: DAILY_MIGRANTS_PER_ORIGIN
                                       for t in s.origins}, "daily")
        self._l3_allocate(requests, snap)
        records = getattr(self, "l3_day_records", None)
        if records is None:
            records = self.l3_day_records = []
        records.append(record)
        plan = {"snapshot": snap, "initial": initial, "requests": {
            (r["kind"], r["origin_id"], r["destination_id"], r["channel"]): r
            for r in requests}}
        self._l3_plan = plan
        return plan

    def _l3_housing_out(self, town: str, moved: float, snap: dict) -> dict:
        """Free leaver units at actual occupancy, pro-rata."""
        st = self.housing.stocks[town]
        rem = snap[town]["remaining"]
        occupied = snap[town]["occupied_pop"]
        units = occupied * moved / rem if rem > 0 and moved > 0 else 0.0
        rental = units * snap[town]["rental_pop"] / occupied if occupied > 0 else 0.0
        owner = units - rental
        st.rental_pop -= rental
        st.owner_pop -= owner
        st.vacant += units
        self.origin_vacant_freed[town] += units
        return {"rental_units_freed": rental, "owner_units_freed": owner,
                "origin_occupied_pop_units": occupied,
                "origin_remaining_snapshot": rem}

    def _l3_row_extra(self, r: dict, snap: dict, housing: dict,
                      occupied_units: float = 0.0,
                      unhoused_units: float = 0.0) -> dict:
        dest = r["destination_id"]
        return {
            "channel": r.get("channel"),
            "differential": r.get("differential"),
            "signal_origin": r.get("signal_origin"),
            "signal_destination": r.get("signal_destination"),
            "max_differential": r.get("max_differential"),
            "differential_sum": r.get("differential_sum"),
            "destination_cap_persons": r.get("destination_cap_persons"),
            "origin_request_total": r.get("origin_request_total"),
            "destination_request_total": r.get("destination_request_total"),
            "origin_cap_factor": r.get("origin_cap_factor", 1.0),
            "destination_cap_factor": r.get("destination_cap_factor", 1.0),
            "destination_vacant_snapshot": (
                snap[dest]["vacant"] if dest in snap else None),
            "vacant_units_occupied": occupied_units,
            "unhoused_units": unhoused_units,
            **{k: r[k] for k in (
                "origin_cap_persons", "origin_cap_kind",
                "cohort_total_snapshot", "cohort_provider_present",
                "mbo_stock_snapshot", "live_basis_snapshot",
                "settlement_population_snapshot",
                "settlement_vacant_units_snapshot",
                "crowding_excess_persons", "initial_planned_persons",
                "founding_share_basis") if k in r},
            **housing}

    def _l3_apply_inter_town(self, plan: dict) -> float:
        snap, total = plan["snapshot"], 0.0
        for r in plan["requests"].values():
            if r["kind"] != "inter_town":
                continue
            moved, o, d = float(r["moved"]), r["origin_id"], r["destination_id"]
            housing = self._l3_housing_out(o, moved, snap) if moved > 0 else {
                "rental_units_freed": 0.0, "owner_units_freed": 0.0,
                "origin_occupied_pop_units": snap[o]["occupied_pop"],
                "origin_remaining_snapshot": snap[o]["remaining"]}
            units = moved / PERSONS_PER_UNIT
            if moved > 0:
                dst = self.housing.stocks[d]
                dst.vacant -= units
                dst.rental_pop += units
                # Net-out algebra: arrivals refill remaining.
                self.migrants_by_origin[o] += moved
                self.migrants_by_origin[d] -= moved
                self.total_migrants += moved
                total += moved
            self._record_flow(
                o, d, "town", "inter_town", r["requested"], moved,
                snap[o]["rental_cap_persons"],
                max(0.0, snap[o]["remaining"]), r["cap_reason"], 0.0,
                extra=self._l3_row_extra(r, snap, housing, units))
        return total

    def _l3b_apply_settlement_flows(self, plan: dict) -> float:
        """Hunger inflow + voluntary return from today's plan,
        alongside inter-town and before candidate lifecycle.

        Returnees occupy moved/4 vacant into rental (the shared
        allocator already capped them there); settlement housing
        does not shrink. Forced close/merge stay outside the
        cohort cap and run later, on the stock return left."""
        snap, total = plan["snapshot"], 0.0
        by_id = {s.settlement_id: s for s in self.settlements}
        for r in plan["requests"].values():
            if r["kind"] not in ("voluntary_inflow", "voluntary_return"):
                continue
            moved, o, d = float(r["moved"]), r["origin_id"], r["destination_id"]
            if r["kind"] == "voluntary_inflow":
                s = by_id[d]
                housing = self._l3_housing_out(o, moved, snap) if moved > 0 else {
                    "rental_units_freed": 0.0, "owner_units_freed": 0.0,
                    "origin_occupied_pop_units": snap[o]["occupied_pop"],
                    "origin_remaining_snapshot": snap[o]["remaining"]}
                contrib = ((moved / PERSONS_PER_UNIT) * UNIT_BUILD_COST
                           if moved > 0 else 0.0)
                if moved > 0:
                    s.gov_treasury += contrib
                    s.gov_contrib_total += contrib
                    s.population += moved
                    s.migrants_total += moved
                    s.migrants_by_origin[o] = (
                        s.migrants_by_origin.get(o, 0.0) + moved)
                    self.total_migrants += moved
                    self.migrants_by_origin[o] += moved
                    total += moved
                self._record_flow(
                    o, d, "settlement", "voluntary_inflow", r["requested"],
                    moved, snap[o]["rental_cap_persons"],
                    max(0.0, snap[o]["remaining"]), r["cap_reason"], contrib,
                    extra=self._l3_row_extra(r, snap, housing))
            else:
                s = by_id[o]
                housing = {"rental_units_freed": 0.0, "owner_units_freed": 0.0,
                           "origin_occupied_pop_units": None,
                           "origin_remaining_snapshot": snap[o]["population"]}
                units = moved / PERSONS_PER_UNIT
                if moved > 0:
                    dst = self.housing.stocks[d]
                    dst.vacant -= units
                    dst.rental_pop += units
                    s.population -= moved
                    s.migrants_by_origin[d] = (
                        s.migrants_by_origin.get(d, 0.0) - moved)
                    self.migrants_by_origin[d] -= moved
                    self.total_migrants += moved
                    total += moved
                self._record_flow(
                    o, d, "town", "voluntary_return", r["requested"],
                    moved, None, max(0.0, snap[o]["population"]),
                    r["cap_reason"], 0.0,
                    extra=self._l3_row_extra(r, snap, housing, units))
        return total

    def l3_validate_flow(self) -> dict:
        """Recompute net migrants_by_origin from flow rows alone.

        net_out = rows out of a town (inter_town/initial/daily)
        minus rows into it (inter_town/return); merge rows never
        touch town books. Diagnostic return, amounts never
        adjusted; proof asserts on the residuals."""
        flow = getattr(self, "migration_flow", None) or []
        towns = set(self._union_towns())
        net = {t: 0.0 for t in towns}
        for row in flow:
            moved = float(row["moved"])
            if row["kind"] == "merge":
                continue
            if row["origin_id"] in towns:
                net[row["origin_id"]] += moved
            if row["destination_id"] in towns:
                net[row["destination_id"]] -= moved
        residuals = {t: abs(net[t] - float(self.migrants_by_origin.get(t, 0.0)))
                     for t in towns}
        return {"net_out_from_rows": net, "residuals": residuals,
                "residual": max(residuals.values(), default=0.0),
                "rows": len(flow)}

    def _available_rental_migrants(self) -> float:
        """Persons actually available to migrate: rental units in
        the origin stocks x PERSONS_PER_UNIT.  This is finite
        at any moment but replenishes as vacant units are
        re-let (see _replenish_rental); it is never replenished
        by invented persons."""
        # Reporting total over union towns (migration_settlement
        # totals only); fuel itself is drawn per origin town.
        # L3a live: rental binds nothing voluntary, founding
        # included, so fuel is live remaining; _l3_off keeps
        # the rental form exactly.
        if self._l3_enabled():
            return sum(max(0.0, self.remaining_population(t))
                       for t in self._union_towns())
        return sum(self.housing.stocks[t].rental_pop for t in self._union_towns()) * PERSONS_PER_UNIT

    def _replenish_rental(self) -> float:
        """Re-let a share of vacant origin units as rental units.
        Source: real vacant stock — day-1 vacancy plus units
        freed by migration itself plus units built by the
        housing layer (which builds into vacant).  Capped at
        each origin's day-1 rental ceiling, so rental stock
        cycles but never grows beyond its initial share.
        Returns units replenished."""
        total = 0.0
        for town in self._union_towns():
            stock = self.housing.stocks[town]
            headroom = max(0.0, self.rental_cap[town] - stock.rental_pop)
            if headroom <= 0 or stock.vacant <= 0:
                continue
            units = min(headroom, stock.vacant * VACANT_TO_RENTAL_RATE)
            if units <= 0:
                continue
            stock.vacant -= units
            stock.rental_pop += units
            total += units
        self.replenished_units_total += total
        return total

    def _youngest_operating_settlement(self) -> Optional[Settlement]:
        operating = [s for s in self.settlements if s.status == "operating"]
        if not operating:
            return None
        return max(operating,
                   key=lambda s: s.formed_day if s.formed_day is not None else 0)

    def _growth_brake_pass(self) -> bool:
        """True only if existing towns are filled first: no
        operating settlement yet, or the youngest operating
        settlement has reached MIN_YOUNGEST_SETTLEMENT_POP,
        and at least INITIAL_MIGRANTS persons are available
        to found the new town."""
        youngest = self._youngest_operating_settlement()
        if youngest is not None and youngest.population < MIN_YOUNGEST_SETTLEMENT_POP:
            return False
        if self._available_rental_migrants() < INITIAL_MIGRANTS:
            return False
        return True

    def _step_candidate(self) -> None:
        cand = self._candidate
        if cand is None:
            return
        # Held candidate (see _open_settlement): re-checked
        # daily, opens as soon as migrants are available.
        # It is held, not dropped, and it blocks the next
        # candidate (one candidate at a time) while held.
        if cand.status == "held":
            if self._open_settlement(cand):
                self._candidate = None
            return
        cand.days_in_stage += 1
        if cand.status == "charter":
            if cand.days_in_stage >= CHARTER_DAYS:
                auth = self.gov.governments.get(cand.charter_authority_id)
                if auth is not None:
                    cand.charter_score = 0.5 * auth.trust + 0.5 * auth.holder.approval
                else:
                    cand.charter_score = 0.0
                if cand.charter_score >= CHARTER_SCORE_MIN:
                    cand.status = "building"
                    cand.days_in_stage = 0
                    cand.charter_day = self.day
                    self.events.append(
                        f"day {self.day}: CHARTER APPROVED for {cand.name} "
                        f"by {cand.charter_level} authority "
                        f"{cand.charter_authority_id} (score "
                        f"{cand.charter_score:.2f} >= {CHARTER_SCORE_MIN:.2f})")
                else:
                    self.events.append(
                        f"day {self.day}: CHARTER DENIED for {cand.name} "
                        f"by {cand.charter_level} authority "
                        f"{cand.charter_authority_id} (score "
                        f"{cand.charter_score:.2f} < {CHARTER_SCORE_MIN:.2f}); "
                        f"pressure counters reset")
                    self._candidate = None
                    self._pressure_days = {t: 0 for t in self._union_towns()}
        elif cand.status == "building":
            if cand.days_in_stage >= BUILDING_DAYS:
                if self._open_settlement(cand):
                    self._candidate = None
                # else: held, not cleared — see _step_candidate.

    def _initial_migrants(self, cand: Settlement,
                          snap: Optional[dict] = None) -> Dict[str, float]:
        if self._l3b_enabled():
            # 400 charter preset kept, split by live remaining at
            # snapshot through the shared origin cap, so an
            # emptied town is never billed for founders it does
            # not have. No rounding: requested recomputes exact.
            rem = {t: max(0.0, float(
                snap[t]["remaining"] if snap and t in snap
                else self.remaining_population(t))) for t in cand.origins}
            total_rem = sum(rem.values())
            if total_rem <= 0:
                return {t: 0.0 for t in cand.origins}
            return {t: INITIAL_MIGRANTS * rem[t] / total_rem
                    for t in cand.origins}
        total_pop = sum(self._town_population(t) for t in cand.origins)
        shares: Dict[str, float] = {}
        assigned = 0.0
        for town in cand.origins:
            share = round(INITIAL_MIGRANTS * TOWN_POPULATION[town] / total_pop, 2)
            shares[town] = share
            assigned += share
        # Remainder (rounding) goes to the dominant origin.
        shares[cand.dominant_origin] = round(
            shares[cand.dominant_origin] + (INITIAL_MIGRANTS - assigned), 2)
        return shares

    def _record_flow(self, origin_id, destination_id, dest_kind, kind,
                     requested, moved, rental_cap_persons,
                     remaining_cap_persons, cap_reason,
                     treasury_contrib, extra=None) -> None:
        """Append one migration flow row (Step 2 L2, record-only).

        Fields are exact and closed: day, origin_id,
        destination_id, dest_kind, kind, requested, moved,
        rental_cap_persons, remaining_cap_persons, cap_reason,
        treasury_contrib. Shortfall (requested - moved) is
        derived by readers, never stored. Lazy-init keeps
        pre-L2 checkpoint loads working: a missing attribute
        starts an empty record, never a crash."""
        flow = getattr(self, "migration_flow", None)
        if flow is None:
            flow = self.migration_flow = []
        row = {
            "day": self.day,
            "origin_id": origin_id,
            "destination_id": destination_id,
            "dest_kind": dest_kind,
            "kind": kind,
            "requested": float(requested),
            "moved": float(moved),
            "rental_cap_persons": rental_cap_persons,
            "remaining_cap_persons": remaining_cap_persons,
            "cap_reason": cap_reason,
            "treasury_contrib": float(treasury_contrib),
        }
        if extra is not None:
            # L3a rows carry a stable append-only id plus channel,
            # caps and housing inputs; legacy/off rows keep the
            # exact L2 key set and read channel=None by absence.
            row["row_id"] = len(flow)
            row.update(extra)
        flow.append(row)

    def _move_migrants(self, settlement: Settlement,
                       migrants: Dict[str, float],
                       kind: str = "daily") -> float:
        """Move migrants into a settlement; free their origin rental
        units in the backbone housing stock.  Returns migrants moved.
        Records one flow row per origin attempt (Step 2 L2),
        including requested > 0 with moved == 0."""
        if self._l3_enabled():
            return self._l3_move_migrants(settlement, migrants, kind)
        moved = 0.0
        for town, amt in migrants.items():
            if amt <= 0:
                continue
            requested = float(amt)
            units = amt / PERSONS_PER_UNIT
            stock = self.housing.stocks[town]
            # Both caps in persons, recorded pre-move: rental
            # units x PERSONS_PER_UNIT, and remaining
            # population (pinned base minus net migrants).
            rental_cap_persons = max(0.0, stock.rental_pop) * PERSONS_PER_UNIT
            remaining_cap_persons = max(
                0.0, self.remaining_population(town))
            # Aggregate migrants occupied rental units; never take
            # more rental units than the origin stock holds, and
            # never take more people than remain in the origin
            # (the remaining-population guard: migration cannot
            # empty an origin below zero even if rental units
            # were replenished past the remaining population).
            units = min(units, max(0.0, stock.rental_pop))
            amt = units * PERSONS_PER_UNIT
            amt = min(amt, max(0.0, self.remaining_population(town)))
            units = amt / PERSONS_PER_UNIT
            # cap_reason derived from caps versus requested,
            # never free text: a cap binds only when it is the
            # moved amount and below the request.
            if amt >= requested:
                cap_reason = "none"
            else:
                rental_binds = rental_cap_persons == amt
                remaining_binds = remaining_cap_persons == amt
                if rental_binds and remaining_binds:
                    cap_reason = "both"
                elif rental_binds:
                    cap_reason = "rental"
                elif remaining_binds:
                    cap_reason = "remaining"
                else:
                    cap_reason = "none"
            if amt <= 0:
                self._record_flow(
                    town, settlement.settlement_id, "settlement", kind,
                    requested, 0.0, rental_cap_persons,
                    remaining_cap_persons, cap_reason, 0.0)
                continue
            stock.rental_pop -= units
            stock.vacant += units
            # Arriving households fund their unit: one unit
            # build cost per 4 migrants, to the settlement
            # government (tracked, see module docstring).
            contrib = units * UNIT_BUILD_COST
            settlement.gov_treasury += contrib
            settlement.gov_contrib_total += contrib
            settlement.population += amt
            settlement.migrants_total += amt
            settlement.migrants_by_origin[town] = (
                settlement.migrants_by_origin.get(town, 0.0) + amt)
            self.total_migrants += amt
            self.migrants_by_origin[town] += amt
            self.origin_vacant_freed[town] += units
            moved += amt
            self._record_flow(
                town, settlement.settlement_id, "settlement", kind,
                requested, amt, rental_cap_persons,
                remaining_cap_persons, cap_reason, contrib)
        return moved


    def _l3_move_migrants(self, settlement: Settlement,
                          migrants: Dict[str, float],
                          kind: str = "daily") -> float:
        """Settlement-bound voluntary moves under L3a caps.

        Uses today's snapshot plan when the step built one; a
        direct call outside a step snapshots and allocates its
        own requests, so tests exercise the same algebra."""
        plan = getattr(self, "_l3_plan", None)
        planned = {}
        if plan is not None:
            planned = {t: plan["requests"].get(
                (kind, t, settlement.settlement_id, None))
                for t in migrants}
            if not all(v is not None for v in planned.values()):
                plan, planned = None, {}
        if plan is None:
            snap = self._l3_snapshot()
            requests = [{
                "origin_id": t, "destination_id": settlement.settlement_id,
                "dest_kind": "settlement", "kind": kind, "channel": None,
                "requested": float(a), "differential": None,
                "signal_origin": None, "signal_destination": None,
                "max_differential": None, "differential_sum": None}
                for t, a in migrants.items() if a > 0]
            self._l3_allocate(requests, snap)
            planned = {r["origin_id"]: r for r in requests}
        else:
            snap = plan["snapshot"]
        moved_total = 0.0
        for town, amt in migrants.items():
            if amt <= 0:
                continue
            r = planned[town]
            moved = float(r["moved"])
            housing = self._l3_housing_out(town, moved, snap) if moved > 0 else {
                "rental_units_freed": 0.0, "owner_units_freed": 0.0,
                "origin_occupied_pop_units": snap[town]["occupied_pop"],
                "origin_remaining_snapshot": snap[town]["remaining"]}
            contrib = (moved / PERSONS_PER_UNIT) * UNIT_BUILD_COST if moved > 0 else 0.0
            if moved > 0:
                settlement.gov_treasury += contrib
                settlement.gov_contrib_total += contrib
                settlement.population += moved
                settlement.migrants_total += moved
                settlement.migrants_by_origin[town] = (
                    settlement.migrants_by_origin.get(town, 0.0) + moved)
                self.total_migrants += moved
                self.migrants_by_origin[town] += moved
                moved_total += moved
            self._record_flow(
                town, settlement.settlement_id, "settlement", kind,
                r["requested"], moved, snap[town]["rental_cap_persons"],
                max(0.0, snap[town]["remaining"]), r["cap_reason"], contrib,
                extra=self._l3_row_extra(r, snap, housing))
        return moved_total

    def _open_settlement(self, cand: Settlement) -> bool:
        """Open a settlement.  Returns True on opening.
        GUARD: if no migrants can move (migration fuel
        exhausted), the settlement does NOT open empty:
        it is held (status "held", not appended, no housing
        paid for, no government spending started), kept as
        the single candidate, and re-checked daily until
        migrants are available.  Held is not dropped and
        not silently retried as a new candidate.
        Migrants are moved before the housing cost is
        deducted (order only — final treasury is identical
        to the old order: seed + contributions - cost)."""
        plan = getattr(self, "_l3_plan", None) or {}
        planned_initial = (plan.get("initial") or {}).get(cand.settlement_id)
        moved = self._move_migrants(
            cand, planned_initial or self._initial_migrants(cand),
            kind="initial")
        if moved <= 0:
            cand.status = "held"
            cand.days_in_stage = 0
            self.events.append(
                f"day {self.day}: SETTLEMENT PAUSED: {cand.name} "
                f"has no migrants available; held, not opened, "
                f"re-checked daily")
            return False
        cand.status = "operating"
        _bsnap = self._births_live_snapshot()
        if _bsnap is not None:
            # Founding today: natural zero, stated in the snapshot
            # and the applied counter, never defaulted by a reader.
            _bsnap["natural"][cand.settlement_id] = 0.0
            self._births_dict("_births_applied")[cand.settlement_id] = 0.0
        cand.formed_day = self.day
        cand.days_in_stage = 0
        # Initial housing, paid by the settlement government.
        cand.housing_total = float(INITIAL_HOUSING_UNITS)
        cand.housing_built = float(INITIAL_HOUSING_UNITS)
        cost = INITIAL_HOUSING_UNITS * UNIT_BUILD_COST
        cand.gov_treasury -= cost
        cand.gov_building_total += cost
        self.settlements.append(cand)
        if not self._rent_at_first_operating:
            self._rent_at_first_operating = {
                t: self.housing.stocks[t].rent for t in self._union_towns()}
            self._crowding_at_first_operating = {
                t: self._crowding(t) for t in self._union_towns()}
        self.events.append(
            f"day {self.day}: SETTLEMENT OPERATING: {cand.name} in "
            f"{cand.county_name} (trigger {cand.trigger}, origins {list(cand.origins)}, "
            f"migrants moved {moved:,.0f}, population "
            f"{cand.population:,.0f}, housing {cand.housing_total:.0f} "
            f"units, gov treasury ${cand.gov_treasury:,.2f})")
        # Pressure counters reset so a second settlement needs a
        # fresh pressure run after this one charters.
        self._pressure_days = {t: 0 for t in self._union_towns()}
        return True

    # -- operating settlements -------------------------------------------
    def _step_settlement(self, s: Settlement) -> None:
        if not self._l3b_enabled():
            # Flat daily preset, _l3b_off / legacy only. Live
            # settlement inflow is the hunger channel, applied
            # from the day plan before this step.
            daily = {t: DAILY_MIGRANTS_PER_ORIGIN for t in s.origins}
            self._move_migrants(s, daily, kind="daily")
        # Housing builds: keep 4 persons/unit, if the treasury
        # covers the backbone unit cost.
        needed = math.ceil(s.population / PERSONS_PER_UNIT) - s.housing_total
        if needed > 0:
            affordable = int(s.gov_treasury // UNIT_BUILD_COST)
            build = min(int(needed), MAX_BUILDS_PER_DAY, affordable)
            if build > 0:
                cost = build * UNIT_BUILD_COST
                s.housing_total += build
                s.housing_built += build
                s.gov_treasury -= cost
                s.gov_building_total += cost
        # Town services spending (backbone town spending line).
        # Spending is a real outflow even into debt, as in the
        # backbone (treasuries may go negative = debt).
        s.gov_treasury -= GOV_SERVICES_PER_DAY
        s.gov_spending_total += GOV_SERVICES_PER_DAY
        # Enterprises: form at population thresholds.
        for spec, cfg in ENTERPRISE_SPECS.items():
            if s.population < cfg["pop_min"]:
                continue
            if any(e.spec == spec and e.status != "closed" for e in s.enterprises):
                continue
            if s.gov_treasury < ENTERPRISE_SEED:
                continue
            s.gov_treasury -= ENTERPRISE_SEED
            s.gov_seeds_total += ENTERPRISE_SEED
            ent = SettlementEnterprise(
                name=f"{s.name} {spec.replace('_', ' ').title()}",
                spec=spec, formed_day=self.day)
            s.enterprises.append(ent)
            self.events.append(
                f"day {self.day}: settlement enterprise in {s.name}: "
                f"{ent.name} (seed ${ENTERPRISE_SEED:,.2f} from "
                f"settlement government)")
        # Links: one per origin town, created at opening.
        if not s.links:
            for origin in s.origins:
                dist = 50 + (md5_offset(f"{s.name}|{origin}") % 50)
                s.links.append(SettlementLink(
                    origin=origin, distance_km=float(dist),
                    travel_days=max(1, math.ceil(dist / LINK_SPEED_KM_PER_DAY))))
        # Generate link demand first, so the transport enterprise
        # books the same day's fares/freight (no end-of-run lag
        # between link revenue and enterprise revenue).
        self._step_links(s)
        # Operate enterprises.
        for ent in list(s.enterprises):
            if ent.status == "closed":
                continue
            if ent.spec == "transport_link":
                self._operate_link_enterprise(s, ent)
            else:
                revenue = ent.staff * ENTERPRISE_REV_PER_STAFF
                self._operate_enterprise(s, ent, revenue)
        # New county promotion (tests only at 75-day scale).
        if s.population >= COUNTY_POP_MIN and not s.counties:
            county = NewCounty(
                name=f"{s.name} County", settlement_name=s.name,
                formed_day=self.day)
            s.counties.append(county)
            self.events.append(
                f"day {self.day}: NEW COUNTY formed: {county.name} "
                f"(settlement {s.name} population {s.population:,.0f} "
                f">= {COUNTY_POP_MIN:,.0f})")

    def _tax_enterprise(self, s: Settlement, ent: SettlementEnterprise,
                        revenue: float, profit_day: float) -> float:
        """Town tax 1% of revenue + corporate 21% on cumulative
        profit (incremental), both to the settlement government.
        HOOK (ranks 1-2 settlement corruption): the wrapping
        layer sets settlement_tax_waivers (enterprise name ->
        expiry day) for enterprises whose tax was bought off;
        a waived enterprise pays 0 today and the waived amount
        is recorded on settlement_tax_waived for the wrapper
        to read.  Absent the hook the dict is empty and
        taxation is exactly as before."""
        waivers = getattr(self, "settlement_tax_waivers", {}) or {}
        if ent.name in waivers and self.day <= waivers[ent.name]:
            town_tax = TOWN_TAX_RATE * revenue
            if profit_day != 0:
                ent.profit_total += profit_day
            due = CORPORATE_TAX_RATE * max(0.0, ent.profit_total)
            corp = max(0.0, due - ent.tax_paid_total)
            waived = town_tax + corp
            if not hasattr(self, "settlement_tax_waived"):
                self.settlement_tax_waived = {}
            self.settlement_tax_waived[ent.name] = (
                self.settlement_tax_waived.get(ent.name, 0.0) + waived)
            return 0.0
        town_tax = TOWN_TAX_RATE * revenue
        if profit_day != 0:
            ent.profit_total += profit_day
        due = CORPORATE_TAX_RATE * max(0.0, ent.profit_total)
        corp = max(0.0, due - ent.tax_paid_total)
        total_tax = town_tax + corp
        ent.taxes_total += total_tax
        ent.tax_paid_total += corp
        s.gov_treasury += total_tax
        s.gov_revenue_total += total_tax
        return total_tax

    def _operate_enterprise(self, s: Settlement, ent: SettlementEnterprise,
                            revenue: float) -> None:
        # Wage backbone: settlement pays the mean published
        # blended wage (settlements are not in the signal).
        wages = ent.staff * _wage_for(self.cw, s.name)
        maint = MAINT_PER_DAY
        ent.cash += revenue - wages - maint
        ent.revenue_total += revenue
        ent.wages_total += wages
        ent.maint_total += maint
        tax = self._tax_enterprise(s, ent, revenue, revenue - wages - maint)
        ent.cash -= tax
        self._distress_check(s, ent)

    def _operate_link_enterprise(self, s: Settlement, ent: SettlementEnterprise) -> None:
        revenue = sum(l.fare_revenue + l.freight_revenue for l in s.links)
        # Link revenue is cumulative on the links; take only
        # today's increment via the enterprise's own tracker:
        # links report cumulative, so compute the increment
        # against what this enterprise has already booked.
        booked = getattr(ent, "_link_revenue_booked", 0.0)
        today_revenue = revenue - booked
        ent._link_revenue_booked = revenue  # type: ignore[attr-defined]
        # Wage backbone: settlement pays the mean published
        # blended wage (settlements are not in the signal).
        wages = ent.staff * _wage_for(self.cw, s.name)
        maint = MAINT_PER_DAY
        ent.cash += today_revenue - wages - maint
        ent.revenue_total += today_revenue
        ent.wages_total += wages
        ent.maint_total += maint
        tax = self._tax_enterprise(s, ent, today_revenue,
                                   today_revenue - wages - maint)
        ent.cash -= tax
        self._distress_check(s, ent)

    def _distress_check(self, s: Settlement, ent: SettlementEnterprise) -> None:
        if ent.cash < 0:
            ent.distress_days += 1
            ent.status = "distressed"
            if ent.distress_days >= DISTRESS_GRACE_DAYS:
                ent.status = "closed"
                self.events.append(
                    f"day {self.day}: settlement enterprise CLOSED in "
                    f"{s.name}: {ent.name}")
        else:
            ent.distress_days = 0
            ent.status = "operating"

    def _step_links(self, s: Settlement) -> None:
        # Deliver in-transit passengers/freight first.
        for link in s.links:
            still = []
            for item in link.in_transit:
                item.days_remaining -= 1
                if item.days_remaining <= 0:
                    link.pax_delivered += item.pax
                    link.goods_delivered += item.goods
                else:
                    still.append(item)
            link.in_transit = still
        # Generate today's demand, subject to link capacity.
        n_links = max(1, len(s.links))
        for link in s.links:
            origin_pop = (TOWN_POPULATION[link.origin]
                          if self._pinned_is_off()
                          else self.remaining_population(link.origin))
            pax_demand = (s.population * 0.02 + origin_pop * 0.001) / n_links
            goods_demand = (len([e for e in s.enterprises if e.status != "closed"]) * 2.0) / n_links
            pax_room = max(0.0, LINK_CAPACITY_PER_DAY - link.queue_pax)
            goods_room = max(0.0, LINK_CAPACITY_PER_DAY - link.queue_goods)
            pax_send = min(pax_demand + link.queue_pax, LINK_CAPACITY_PER_DAY)
            goods_send = min(goods_demand + link.queue_goods, LINK_CAPACITY_PER_DAY)
            link.queue_pax = max(0.0, pax_demand + link.queue_pax - pax_send)
            link.queue_goods = max(0.0, goods_demand + link.queue_goods - goods_send)
            link.pax_generated += pax_send
            link.goods_generated += goods_send
            link.fare_revenue += pax_send * FARE_PER_PAX
            link.freight_revenue += goods_send * FREIGHT_PER_UNIT
            if pax_send > 0 or goods_send > 0:
                link.in_transit.append(LinkInTransit(
                    origin=link.origin, pax=pax_send, goods=goods_send,
                    days_remaining=link.travel_days))

    # -- coverage ---------------------------------------------------------
    def media_coverage_for(self, s: Settlement) -> float:
        """Settlement audience share via origin-town outlets:
        population x print penetration when any origin town has
        an operating media outlet, else 0.  Derived, not an
        outlet in the settlement."""
        if any(m.town in s.origins and m.status == "operating"
               for m in self.media.companies):
            return s.population * PRINT_PENETRATION
        return 0.0

    def _union_towns(self):
        # REGISTRY (phase 2): backbone towns in registry order
        # (first-entry-only: the services TOWNS literal, same order).
        try:
            return list(self.cw.towns)
        except Exception:
            return list(TOWNS)

    def _reg_entries(self):
        # Registry entries in order (first-entry-only: [the first entry]).
        from world_sim.country_registry import get_registry
        try:
            return get_registry(self.cw).entries_in_order()
        except Exception:
            return []

    def _town_population(self, town: str) -> float:
        # PINNED BASE (population refresh, tribunal Q-PR-1): the
        # migration base, not the live refreshed value. Without
        # this, remaining_population would double-subtract migrants
        # on day 2 (refresh sets pop = base - M, then remaining
        # would recompute as pop - M = base - 2M).
        try:
            base = getattr(self, "_migration_base", None)
            if base is not None and town in base:
                return float(base[town])
            return float(self.cw.towns[town].population)
        except Exception:
            return float(TOWN_POPULATION[town])

    def _settlement_country(self, settlement) -> str:
        # Country of a settlement = country of its first origin
        # town (origins are same-country by the formation
        # guards in step()/_start_candidate); fallback to its
        # county's entry, else the first entry for legacy objects.
        from world_sim.country_registry import get_registry
        reg = get_registry(self.cw)
        for origin in (getattr(settlement, "origins", []) or []):
            c = reg.country_of_town(origin)
            if c is not None:
                return c
        entry = reg.entry_for_county(
            getattr(settlement, "county_id", ""))
        return entry.country_id if entry is not None else PRIMARY_COUNTRY_ID

    def remaining_population(self, town: str) -> float:
        # REGISTRY (phase 2): day-1 population from the cw Town
        # (the second entry towns have no services TOWN_POPULATION
        # entry — the old lookup KeyErrored on them).
        # Births-refill: (base - net migrants) + natural through
        # yesterday, in exactly that order -- E0 measured 8,640
        # town-days bit-exact this way and 1,125 different if the
        # natural term moves inside the subtraction. No snapshot
        # is the parent expression alone, not that expression
        # plus 0.0, so standalone and off keep their bits.
        backbone = (self._town_population(town)
                    - self.migrants_by_origin.get(town, 0.0))
        snap = self._births_live_snapshot()
        if snap is None or town not in (snap.get("natural") or {}):
            return backbone
        return backbone + float(snap["natural"][town])

    def crowding_remaining(self, town: str) -> float:
        stock = self.housing.stocks[town]
        occupied = stock.total - stock.vacant
        if occupied <= 0:
            return 0.0
        return self.remaining_population(town) / occupied

    # -- one day ----------------------------------------------------------
    def step(self) -> None:
        self.day = self.media.day + 1
        self._births_check_snapshot(self.day)
        self.media.step()
        self.day = self.media.day
        # REGISTRY (phase 2): settlement -> country map on the
        # shared cw, so inner layers (exchange buyer
        # attribution) can place settlement-town buyers without
        # guessing. Settlements never change country, so a
        # one-day lag for a brand-new settlement is harmless.
        try:
            self.cw.settlement_country = {
                s.name: self._settlement_country(s)
                for s in self.settlements}
        except Exception:
            pass
        # Rank 1: re-let vacant origin units before any
        # migration today, so today's fuel includes today's
        # replenishment.
        self._replenish_step()
        # Pressure tracking (all towns, every day).
        pressured = self._pressured_towns()
        for town in self._union_towns():
            if town in pressured:
                self._pressure_days[town] += 1
            else:
                self._pressure_days[town] = 0
        # L3a migration phase: one snapshot for every voluntary
        # request today, inter-town applied from it, settlement
        # initial/daily consumed from the same plan below.
        self._l3_plan = None
        if self._l3_enabled():
            _plan = self._l3_plan_day()
            self._l3_apply_inter_town(_plan)
            if self._l3b_enabled():
                self._l3b_apply_settlement_flows(_plan)
        # Candidate lifecycle.  In "pressure" mode this is the
        # original behaviour exactly.  In "population_growth"
        # mode pressure alone never starts a candidate: only
        # the growth flag (set by the wrapping layer from
        # demographics state) does.  In "both" mode either
        # trigger starts one; a candidate started while
        # pressure is also ready is attributed to pressure
        # (the conservative attribution — growth-only
        # attribution is proved in population_growth mode,
        # where pressure cannot start a candidate at all).
        if self._candidate is None:
            if len(self.settlements) < self.max_settlements_limit:
                ready = [t for t in self._union_towns() if self._pressure_days[t] >= PRESSURE_DAYS]
                growth = (self._pop_growth_ready
                          and self.expansion_mode in ("population_growth", "both"))
                if self.expansion_mode == "pressure":
                    start = bool(ready)
                elif self.expansion_mode == "population_growth":
                    start = growth
                else:  # "both"
                    start = bool(ready) or growth
                if start:
                    growth_triggered = (
                        self.expansion_mode == "population_growth"
                        or (growth and not ready))
                    # Town-spawn brake: growth-triggered starts
                    # only.  Pressure-triggered starts bypass
                    # it, so pressure mode is preserved exactly.
                    if growth_triggered and not self._growth_brake_pass():
                        self._growth_brake_blocked_days += 1
                    elif growth_triggered:
                        # Population growth is country-wide:
                        # origins are all backbone towns, the
                        # dominant origin is the largest town,
                        # and the charter therefore routes to
                        # the state (origins span counties).
                        # REGISTRY LIMITATION (phase 2): the
                        # growth flag is world-global
                        # (towns_capital reads global
                        # demographics totals), so growth
                        # settlements still form in the first entry
                        # only. Per-country growth flags and
                        # per-country growth settlements are
                        # future work; the second entry growth
                        # settlements are evidenced zero.
                        origins = list(TOWNS)
                        dominant = max(
                            origins,
                            key=lambda t: (TOWN_POPULATION[t]
                                           if self._pinned_is_off()
                                           else self.remaining_population(t)))
                        self._start_candidate(dominant, origins, "population_growth")
                    else:
                        dominant = max(ready, key=lambda t: self._crowding(t))
                        self._start_candidate(dominant, pressured, "pressure")
        else:
            self._step_candidate()
        # Operating settlements.
        for s in list(self.settlements):
            if s.status == "operating":
                self._step_settlement(s)
                self._check_settlement_lifecycle(s)
        self._l3_plan = None
        self._l4_relocation_step()

    # -- Step 2 L4: unhoused-family relocation --------------------
    _L4_COUNTER_KEYS = (
        "family_days_looked", "unhoused_family_days",
        "vacant_dest_days", "moves", "blocked_office",
        "blocked_owner", "blocked_by_cash", "blocked_no_carrier",
        "blocked_no_vacancy", "controls_moved")

    def _l4_relocation_step(self) -> None:
        """Move unhoused families to vacant units, if any exist.

        Canonical zero, stated plainly: 0 unhoused families on
        any day in all four census cells (both worlds, both
        seeds), vacancy >= 147.1 units in every town. The
        mechanism is real and its incidence is unobserved; no
        stock was shrunk and no threshold tuned to make it fire
        (O7). A real-path scenario proves the move itself.

        Runs at the end of step(), after migration and the
        candidate lifecycle. Housing already assigned today
        inside media.step() and only assigns status == "", so
        unhoused persists to here, and today's fares are in
        trans.last_fare.

        Selection is housing_status == "unhoused" only, from a
        snapshot taken at the start of this step, one move per
        family per day, in entity_id order. Office holders do
        not move (blocked_office); a family that somehow owns a
        unit does not move either (blocked_owner -- owners
        can't be unhoused by construction, so this is a guard,
        not an observed case). Company controls do NOT block:
        ownership at a distance is ordinary and the company
        doesn't move, but controls_moved files how often it
        happens. Destination is the other union town with the
        most vacant units (snapshot vacant minus moves already
        made today, at least 1 left), tie-break union order,
        among towns a live carrier actually serves from the
        origin. No hunger / wage / grievance scoring.

        The fare is the last fare that carrier actually charged
        on that route, times the members on the family record.
        No new dial, no borrowed settlement constant. A family
        that can't pay stays (blocked_by_cash): no mint, no
        waiver, no negative cash. Capacity is bypassed and
        filed by name -- the family is never injected into the
        minted purpose queue, and l4_fare_total stays separate
        from trans.fare_total, which counts that minted queue.
        Nothing frees at the origin, because an unhoused family
        holds no unit; the destination goes through live
        _assign_rental, so tenure here is unhoused -> renting
        only.

        Accounting is record-only. Rows go in
        family_relocation_flow with cohort_persons=0.0
        explicit: families are not reconciled against cohorts,
        and this step doesn't pretend they are. The births
        panel owns that relationship.
        """
        if getattr(self, "_l4_off", False):
            return
        counters = getattr(self, "l4_counters", None)
        if counters is None:
            counters = self.l4_counters = {}
        for key in self._L4_COUNTER_KEYS:
            counters.setdefault(key, 0)
        flow = getattr(self, "family_relocation_flow", None)
        if flow is None:
            flow = self.family_relocation_flow = []
        towns = list(self._union_towns())
        families = list(self.housing.families.values())
        vacant_snap = {t: float(self.housing.stocks[t].vacant)
                       for t in towns}
        counters["family_days_looked"] += len(families)
        counters["vacant_dest_days"] += sum(
            1 for t in towns if vacant_snap[t] >= 1.0)
        eligible = sorted(
            (f for f in families
             if getattr(f, "housing_status", "") == "unhoused"),
            key=lambda f: f.entity_id)
        counters["unhoused_family_days"] += len(eligible)
        if not eligible:
            return
        last_fare = getattr(self.trans, "last_fare", None) or {}
        moves_today = {t: 0 for t in towns}
        for fam in eligible:
            origin = fam.town
            if fam.office:
                counters["blocked_office"] += 1
                continue
            if self.housing._family_unit(fam.entity_id) is not None:
                counters["blocked_owner"] += 1
                continue
            vacant_dests = [
                t for t in towns if t != origin
                and vacant_snap.get(t, 0.0) - moves_today[t] >= 1.0]
            if not vacant_dests:
                counters["blocked_no_vacancy"] += 1
                continue
            from world_sim.entity_purse import ba3_off
            if not ba3_off(self):
                # 6442 assignment identity: dest/carrier
                # assigned at relocation eligibility from
                # existing towns/carriers, dest vacancy
                # desc then carrier fare asc, entity_id
                # tiebreak; record persisted on the family,
                # fare leg paired below. No serving carrier
                # -> named unresolved, no move, no mint.
                _options = []
                for _d in vacant_dests:
                    _carriers = [tc for tc in self.trans.companies
                                 if tc.town == origin
                                 and tc.status in ("operating", "distressed")
                                 and (tc.company_id, origin, _d) in last_fare]
                    if _carriers:
                        _options.append((_d, min(
                            _carriers, key=lambda c: (
                                float(last_fare[(c.company_id, origin, _d)]),
                                str(c.company_id)))))
                if not _options:
                    from world_sim.entity_purse import note_counter
                    note_counter(self, "relocation_unresolved")
                    counters["blocked_no_carrier"] += 1
                    continue
                dest, tc = max(
                    _options,
                    key=lambda od: (vacant_snap[od[0]] - moves_today[od[0]],
                                    -towns.index(od[0])))
                fam.relocation_destination_id = dest
                fam.relocation_carrier_id = tc.company_id
            else:
                options = []
                for dest in vacant_dests:
                    carriers = sorted(
                        (tc for tc in self.trans.companies
                         if tc.town == origin
                         and tc.status in ("operating", "distressed")
                         and (tc.company_id, origin, dest) in last_fare),
                        key=lambda tc: tc.company_id)
                    if carriers:
                        options.append((dest, carriers[0]))
                if not options:
                    counters["blocked_no_carrier"] += 1
                    continue
                dest, tc = max(
                    options,
                    key=lambda od: (vacant_snap[od[0]] - moves_today[od[0]],
                                    -towns.index(od[0])))
            fare_per_pax = float(last_fare[(tc.company_id, origin, dest)])
            members = len(fam.members)
            fare = fare_per_pax * members
            if fam.cash < fare:
                counters["blocked_by_cash"] += 1
                continue
            comp = self.registry.companies[tc.company_id]
            fam.cash -= fare
            # Credit shape mirrors transport._step_movement
            # exactly, minus fare_total (the minted purpose
            # queue's counter). tc.revenue_total must carry it
            # or the transport balance validator rightly gaps.
            comp.cash += fare
            comp.revenue_total += fare
            tc.revenue_total += fare
            tc.trips_total += 1
            tc.pax_carried += members
            self.l4_fare_total = getattr(self, "l4_fare_total", 0.0) + fare
            fam.town = dest
            fam.housing_status = ""
            self.housing._assign_rental(fam)
            if getattr(fam, "housing_status", "") != "renting":
                raise ValueError(
                    f"L4 relocation: {fam.entity_id} moved to {dest!r} "
                    f"with snapshot vacant {vacant_snap[dest]} and "
                    f"{moves_today[dest]} moves already today, but "
                    f"_assign_rental left it "
                    f"{getattr(fam, 'housing_status', '')!r}")
            moves_today[dest] += 1
            counters["moves"] += 1
            if fam.controls:
                counters["controls_moved"] += 1
            flow.append({
                "day": self.day,
                "kind": "family_relocation",
                "family_id": fam.entity_id,
                "origin_id": origin,
                "destination_id": dest,
                "members": members,
                "cohort_persons": 0.0,
                "fare": fare,
                "fare_per_pax": fare_per_pax,
                "company_id": tc.company_id,
                "vacant_origin_snapshot": vacant_snap.get(origin),
                "vacant_dest_snapshot": vacant_snap[dest],
            })

    # -- settlement lifecycle (ranks 1-2) -----------------------------
    def _replenish_step(self) -> None:
        """Daily replenishment call, placed before candidate /
        settlement steps so today's re-let units are available
        to today's migration.  Kept as its own method so tests
        can drive it without a full step."""
        if self._l3_enabled():
            return
        self._replenish_rental()

    def _births_close_settlement(self, s: Settlement, reason: str) -> None:
        """Close on live stock: the rows move actual people.

        The whole live amount goes back pro-rata by positive
        migrant shares, so settlement-born people return with
        everyone else and a negative-natural settlement returns
        fewer than its ledger. The old L3 check (shares sum to
        population) no longer holds by design; what replaces it
        is sum(allocated) == live, checked before any row moves.
        Zero live stock writes no rows and records anyway.
        """
        live = float(s.population)
        if live < -1e-6:
            raise ValueError(
                f"births close: {s.settlement_id} live stock {live} "
                "is negative beyond dust")
        live = max(0.0, live)
        ledger = dict(s.migrants_by_origin)
        allocated = self._births_allocate_live(s, live) if live > 0 else {}
        if abs(sum(allocated.values()) - live) > 1e-6:
            raise ValueError(
                f"births close: allocated {sum(allocated.values())} "
                f"!= live stock {live}")
        for town, back in allocated.items():
            if back <= 0:
                continue
            self.migrants_by_origin[town] = (
                self.migrants_by_origin.get(town, 0.0) - back)
            st = self.housing.stocks[town]
            want = back / PERSONS_PER_UNIT
            occupied = min(max(0.0, st.vacant), want)
            st.vacant -= occupied
            st.rental_pop += occupied
            self._record_flow(
                s.settlement_id, town, "town", "return",
                back, back, None, None, "none", 0.0,
                extra={"channel": None, "differential": None,
                       "signal_origin": None,
                       "signal_destination": None,
                       "max_differential": None,
                       "differential_sum": None,
                       "destination_cap_persons": None,
                       "origin_request_total": None,
                       "destination_request_total": None,
                       "origin_cap_factor": 1.0,
                       "destination_cap_factor": 1.0,
                       "destination_vacant_snapshot": None,
                       "vacant_units_occupied": occupied,
                       "unhoused_units": want - occupied,
                       "rental_units_freed": 0.0,
                       "owner_units_freed": 0.0,
                       "origin_occupied_pop_units": None,
                       "origin_remaining_snapshot": None,
                       "live_at_call": live,
                       "mbo_stock_snapshot": float(ledger.get(town, 0.0)),
                       "live_basis_snapshot": float(back)})
        self._births_stash_retirement(s, "close", live, ledger, allocated)
        s.migrants_by_origin = {t: 0.0 for t in self._union_towns()}
        s.population = 0.0
        for ent in s.enterprises:
            ent.status = "closed"
        if s.gov_treasury < 0:
            s.debt_written_off = -s.gov_treasury
            self.debt_written_off_total += s.debt_written_off
        elif s.gov_treasury > 0:
            s.surplus_on_close = s.gov_treasury
            self.surplus_on_close_total += s.surplus_on_close
        s.gov_treasury = 0.0
        s.returned_total += live
        self.returned_total += live
        s.closed_day = self.day
        s.closure_reason = reason
        s.status = "closed"
        self.closed_settlements += 1
        self.events.append(
            f"day {self.day}: SETTLEMENT CLOSED: {s.name} ({reason}); "
            f"{live:,.0f} people returned to origins; "
            f"debt written off ${s.debt_written_off:,.2f}, "
            f"surplus recorded ${s.surplus_on_close:,.2f}")

    def _births_merge_settlement(self, s: Settlement, host: Settlement) -> None:
        """Merge on live stock.

        The host gains everyone actually there, and its migrant
        ledger gains the guest's ledger only, negatives included.
        The host's applied natural stays its own, because the
        guest's natural change arrived through the flow row and
        counting it again as host natural would double it.
        """
        live = float(s.population)
        if live < -1e-6:
            raise ValueError(
                f"births merge: {s.settlement_id} live stock {live} "
                "is negative beyond dust")
        live = max(0.0, live)
        ledger = dict(s.migrants_by_origin)
        moved = {host.settlement_id: live} if live > 0 else {}
        if live > 0:
            self._record_flow(
                s.settlement_id, host.settlement_id, "settlement",
                "merge", live, live, None, None, "none", 0.0,
                extra={"channel": None, "differential": None,
                       "signal_origin": None, "signal_destination": None,
                       "max_differential": None, "differential_sum": None,
                       "destination_cap_persons": None,
                       "origin_request_total": None,
                       "destination_request_total": None,
                       "origin_cap_factor": 1.0,
                       "destination_cap_factor": 1.0,
                       "destination_vacant_snapshot": None,
                       "vacant_units_occupied": 0.0, "unhoused_units": 0.0,
                       "rental_units_freed": 0.0, "owner_units_freed": 0.0,
                       "origin_occupied_pop_units": None,
                       "origin_remaining_snapshot": None,
                       "live_at_call": live})
        self._births_stash_retirement(
            s, "merge", live, ledger, moved, host=host)
        for town, amt in ledger.items():
            host.migrants_by_origin[town] = (
                host.migrants_by_origin.get(town, 0.0) + amt)
        host.population += live
        host.migrants_total += live
        host.gov_treasury += s.gov_treasury
        host.gov_merged_total += s.gov_treasury
        moved_ents = [e for e in s.enterprises if e.status != "closed"]
        host.enterprises.extend(moved_ents)
        s.migrants_by_origin = {t: 0.0 for t in self._union_towns()}
        s.population = 0.0
        s.gov_treasury = 0.0
        for ent in s.enterprises:
            if ent not in moved_ents:
                ent.status = "closed"
        s.closed_day = self.day
        s.closure_reason = "merged"
        s.merged_into = host.name
        s.status = "closed"
        self.merged_settlements += 1
        self.events.append(
            f"day {self.day}: SETTLEMENT MERGED: {s.name} into "
            f"{host.name} ({live:,.0f} people)")

    def _close_settlement(self, s: Settlement, reason: str) -> None:
        """Close a settlement: population returns to origins by
        net migrant share, enterprises close, treasury settles
        (debt written off / surplus recorded, neither
        transferred to the backbone).  Ledger-conserving:
        migrants_by_origin falls by the returned amount, so
        origin-remaining rises by exactly that amount."""
        if self._births_enabled():
            return self._births_close_settlement(s, reason)
        returned = s.population
        shares = dict(s.migrants_by_origin)
        if self._l3_enabled() and abs(sum(shares.values()) - returned) > 1e-6:
            raise ValueError(
                f"L3 close: per-origin stock {sum(shares.values())} != "
                f"settlement population {returned}")
        for town, amt in shares.items():
            if self._l3_enabled():
                # Full actual stock; net mbo may go negative.
                back = float(amt)
                if back > 0:
                    self.migrants_by_origin[town] -= back
                    st = self.housing.stocks[town]
                    want = back / PERSONS_PER_UNIT
                    occupied = min(max(0.0, st.vacant), want)
                    st.vacant -= occupied
                    st.rental_pop += occupied
                    self._record_flow(
                        s.settlement_id, town, "town", "return",
                        back, back, None, None, "none", 0.0,
                        extra={"channel": None, "differential": None,
                               "signal_origin": None,
                               "signal_destination": None,
                               "max_differential": None,
                               "differential_sum": None,
                               "destination_cap_persons": None,
                               "origin_request_total": None,
                               "destination_request_total": None,
                               "origin_cap_factor": 1.0,
                               "destination_cap_factor": 1.0,
                               "destination_vacant_snapshot": None,
                               "vacant_units_occupied": occupied,
                               "unhoused_units": want - occupied,
                               "rental_units_freed": 0.0,
                               "owner_units_freed": 0.0,
                               "origin_occupied_pop_units": None,
                               "origin_remaining_snapshot": None})
                continue
            back = min(amt, self.migrants_by_origin.get(town, 0.0))
            self.migrants_by_origin[town] -= back
            if back > 0:
                # Return flow row (Step 2 L2): close bypasses
                # _move_migrants, so record here. Requested ==
                # moved == amount returned to this town; no
                # cap applies, no treasury contribution.
                self._record_flow(
                    s.settlement_id, town, "town", "return",
                    back, back, None, None, "none", 0.0)
        s.migrants_by_origin = {t: 0.0 for t in self._union_towns()}
        s.population = 0.0
        for ent in s.enterprises:
            ent.status = "closed"
        if s.gov_treasury < 0:
            s.debt_written_off = -s.gov_treasury
            self.debt_written_off_total += s.debt_written_off
        elif s.gov_treasury > 0:
            s.surplus_on_close = s.gov_treasury
            self.surplus_on_close_total += s.surplus_on_close
        s.gov_treasury = 0.0
        s.returned_total += returned
        self.returned_total += returned
        s.closed_day = self.day
        s.closure_reason = reason
        s.status = "closed"
        self.closed_settlements += 1
        self.events.append(
            f"day {self.day}: SETTLEMENT CLOSED: {s.name} ({reason}); "
            f"{returned:,.0f} people returned to origins; "
            f"debt written off ${s.debt_written_off:,.2f}, "
            f"surplus recorded ${s.surplus_on_close:,.2f}")

    def _merge_settlement(self, s: Settlement, host: Settlement) -> None:
        """Merge a small settlement into a larger one in the
        same county: population, net migrant shares, treasury
        and enterprises move to the host; the small settlement
        closes with reason 'merged' and no population returns
        to origins (it moves, it does not disperse).  The
        transferred treasury is recorded on the host as
        gov_merged_total (a separate line, so the host's
        treasury identity stays exact); the host's own
        revenue/spending history is not polluted with the
        absorbed settlement's history."""
        if self._births_enabled():
            return self._births_merge_settlement(s, host)
        moved = s.population
        if self._l3_enabled() and abs(
                sum(s.migrants_by_origin.values()) - moved) > 1e-6:
            raise ValueError(
                f"L3 merge: per-origin stock "
                f"{sum(s.migrants_by_origin.values())} != population {moved}")
        if moved > 0:
            # Merge flow row (Step 2 L2): merge bypasses
            # _move_migrants, so record here. Requested ==
            # moved == host gain; no cap applies, no treasury
            # contribution (treasury transfer is the existing
            # gov_merged_total line, not a flow contribution).
            self._record_flow(
                s.settlement_id, host.settlement_id, "settlement",
                "merge", moved, moved, None, None, "none", 0.0,
                extra=({"channel": None, "differential": None,
                        "signal_origin": None, "signal_destination": None,
                        "max_differential": None, "differential_sum": None,
                        "destination_cap_persons": None,
                        "origin_request_total": None,
                        "destination_request_total": None,
                        "origin_cap_factor": 1.0,
                        "destination_cap_factor": 1.0,
                        "destination_vacant_snapshot": None,
                        "vacant_units_occupied": 0.0, "unhoused_units": 0.0,
                        "rental_units_freed": 0.0, "owner_units_freed": 0.0,
                        "origin_occupied_pop_units": None,
                        "origin_remaining_snapshot": None}
                       if self._l3_enabled() else None))
        for town, amt in s.migrants_by_origin.items():
            host.migrants_by_origin[town] = (
                host.migrants_by_origin.get(town, 0.0) + amt)
        host.population += moved
        host.migrants_total += moved
        host.gov_treasury += s.gov_treasury
        host.gov_merged_total += s.gov_treasury
        moved_ents = [e for e in s.enterprises if e.status != "closed"]
        host.enterprises.extend(moved_ents)
        s.migrants_by_origin = {t: 0.0 for t in self._union_towns()}
        s.population = 0.0
        s.gov_treasury = 0.0
        for ent in s.enterprises:
            if ent not in moved_ents:
                ent.status = "closed"
        s.closed_day = self.day
        s.closure_reason = "merged"
        s.merged_into = host.name
        s.status = "closed"
        self.merged_settlements += 1
        self.events.append(
            f"day {self.day}: SETTLEMENT MERGED: {s.name} into "
            f"{host.name} ({moved:,.0f} people)")

    def _check_settlement_lifecycle(self, s: Settlement) -> None:
        """Daily lifecycle check for an operating settlement.
        A county seat (s.counties non-empty) cannot close, so
        it never accrues closure distress.  Distress accrues
        only while the trigger condition holds continuously;
        it resets when the condition clears."""
        if s.status != "operating":
            return
        distress = False
        reason = ""
        if not s.counties and s.gov_treasury < SETTLEMENT_CLOSURE_DEBT:
            distress = True
            reason = "treasury distress"
        host = None
        if s.population < SETTLEMENT_MERGER_POP_MAX:
            for other in self.settlements:
                if (other is not s and other.status == "operating"
                        and other.county_id == s.county_id
                        and other.population >= SETTLEMENT_MERGER_HOST_POP_MIN):
                    host = other
                    distress = True
                    reason = "merger"
                    break
        if distress:
            s.lifecycle_distress_days += 1
        else:
            s.lifecycle_distress_days = 0
            return
        if s.lifecycle_distress_days >= SETTLEMENT_CLOSURE_DAYS:
            if reason == "merger" and host is not None:
                self._merge_settlement(s, host)
            elif reason == "treasury distress":
                self._close_settlement(s, reason)
            s.lifecycle_distress_days = 0

    def run(self, days: int) -> "ExpansionWorld":
        for _ in range(days):
            self.step()
        return self

    # -- validation -------------------------------------------------------
    def validate(self):
        checks: List[str] = []
        gaps: List[str] = []
        passed, base_checks, base_gaps = self.media.validate()
        checks.extend(base_checks)
        gaps.extend(base_gaps)
        # Population conservation: no created population.
        # REGISTRY (phase 2): partitioned per country (a
        # settlement counts toward its origins' country) plus
        # the global union check. first-entry-only: the global
        # check is identical to the old one.
        from world_sim.country_registry import get_registry
        _reg = get_registry(self.cw)
        # Births-refill: the expectation is day 1 plus the
        # snapshot's natural, never the sum over places still live
        # at validate time. On a closure day the closed
        # settlement's natural change lives in the towns' migrant
        # ledger, so a live-place sum would fail by exactly the
        # retired amount. The snapshot froze live and retired
        # natural at publication, which is why it closes.
        _bsnap = self._births_live_snapshot()
        def _country_natural(_cid, _etowns):
            if _bsnap is None:
                return 0.0
            _nat = _bsnap.get("natural") or {}
            _out = sum(float(_nat.get(t, 0.0)) for t in _etowns)
            _by_id = {s.settlement_id: s for s in self.settlements}
            for _sid, _v in _nat.items():
                _s = _by_id.get(_sid)
                if _s is not None and self._settlement_country(_s) == _cid:
                    _out += float(_v)
            for _sid, _v in (_bsnap.get("retired_natural") or {}).items():
                _s = _by_id.get(_sid)
                if _s is not None and self._settlement_country(_s) == _cid:
                    _out += float(_v)
            return _out
        for _entry in _reg.entries_in_order():
            _etowns = _entry.towns
            _eset = [s for s in self.settlements
                     if self._settlement_country(s) == _entry.country_id]
            _etotal = (sum(self.remaining_population(t) for t in _etowns)
                       + sum(s.population for s in _eset))
            _eday1 = (sum(self._town_population(t) for t in _etowns)
                      + _country_natural(_entry.country_id, _etowns))
            if abs(_etotal - _eday1) > 1.0:
                gaps.append(f"population does not conserve in "
                            f"{_entry.country_id}: {_etotal:,.2f} != {_eday1:,.2f}")
            else:
                checks.append(f"population conserves in "
                              f"{_entry.country_id}: {_etotal:,.0f} = {_eday1:,.0f}")
        total = sum(self.remaining_population(t) for t in self._union_towns()) + sum(
            s.population for s in self.settlements)
        _day1 = (sum(self._town_population(t) for t in self._union_towns())
                 + (float(_bsnap.get("global_natural", 0.0))
                    if _bsnap is not None else 0.0))
        if abs(total - _day1) > 1.0:
            gaps.append(f"population does not conserve: {total:,.2f} != "
                        f"{_day1:,.2f}")
        else:
            checks.append(f"population conserves: remaining "
                          f"{sum(self.remaining_population(t) for t in self._union_towns()):,.0f} + "
                          f"settlements {sum(s.population for s in self.settlements):,.0f} = "
                          f"{total:,.0f}")
        # Origin housing stocks still sum to total.
        for town in self._union_towns():
            stock = self.housing.stocks[town]
            err = stock.check()
            if err:
                gaps.append(f"origin housing {err}")
        # Settlement balances.
        for s in self.settlements:
            if s.status == "closed":
                # Closed settlements settle outside the gov
                # identity: treasury is 0, debt written off or
                # surplus recorded, population 0.
                if s.population != 0.0 or s.gov_treasury != 0.0:
                    gaps.append(f"{s.name}: closed settlement still "
                                f"holds population/treasury")
                else:
                    checks.append(f"{s.name} closed ({s.closure_reason}): "
                                  f"population 0, treasury 0, returned "
                                  f"{s.returned_total:,.0f}")
                continue
            expected_gov = (GOV_SEED + s.gov_revenue_total + s.gov_contrib_total
                            + s.gov_merged_total
                            - s.gov_spending_total
                            - s.gov_building_total - s.gov_seeds_total)
            if abs(s.gov_treasury - expected_gov) > 1.0:
                gaps.append(f"{s.name}: gov balance off by "
                            f"${s.gov_treasury - expected_gov:,.2f}")
            else:
                checks.append(f"{s.name} gov: treasury ${s.gov_treasury:,.2f} = "
                              f"seed ${GOV_SEED:,.2f} + revenue "
                              f"${s.gov_revenue_total:,.2f} + housing contributions "
                              f"${s.gov_contrib_total:,.2f} + merged "
                              f"${s.gov_merged_total:,.2f} - services "
                              f"${s.gov_spending_total:,.2f} - building "
                              f"${s.gov_building_total:,.2f} - seeds "
                              f"${s.gov_seeds_total:,.2f}")
            if abs(s.vacant_units - (s.housing_total - s.occupied_units)) > 1e-6:
                gaps.append(f"{s.name}: housing vacancy accounting off")
            for ent in s.enterprises:
                expected = (ent.seed_capital + ent.revenue_total - ent.wages_total
                            - ent.maint_total - ent.taxes_total
                            - ent.ad_spend_total - ent.corrupt_payment_total)
                if ent.status != "closed" and abs(ent.cash - expected) > 1.0:
                    gaps.append(f"{ent.name}: enterprise balance off by "
                                f"${ent.cash - expected:,.2f}")
            for link in s.links:
                in_transit_pax = sum(i.pax for i in link.in_transit)
                in_transit_goods = sum(i.goods for i in link.in_transit)
                if abs(link.pax_generated - (link.pax_delivered + in_transit_pax + link.queue_pax)) > 1.0:
                    gaps.append(f"{s.name} link {link.origin}: passengers do not reconcile")
                if abs(link.goods_generated - (link.goods_delivered + in_transit_goods + link.queue_goods)) > 1.0:
                    gaps.append(f"{s.name} link {link.origin}: freight does not reconcile")
        checks.append(f"settlements operating: "
                      f"{len([s for s in self.settlements if s.status == 'operating'])}")
        checks.append(f"total migrants: {self.total_migrants:,.0f}")
        return len(gaps) == 0, checks, gaps
