"""Counties, a state/province, and the country as REAL government actors.

Built on top of ``world_sim.unified_world.UnifiedWorld`` without
rewriting it.  The unified world already had towns that act
(population, labour, mayors, town-council permits, grid) but:

* counties were name + parent + coordinates only,
* there was NO state layer at all (the region is geography /
  weather ABOVE the country, not a state government),
* the country government was influence scores + a flat +0.10
  backing for inter-town lines + army loyalty, with no ongoing
  fiscal or policy system,
* suburbs and the continent were (and remain) geography only.

HIERARCHY, EXACTLY (no renaming of existing entities)
-----------------------------------------------------
continent (geography only)
  region (geography/weather only -- NOT a state)
    country
      state/province (NEW layer, below the country, covering
        BOTH counties.  One province, not one per county,
        because a two-county single-country world does not
        need two state governments, and cross-county facilities
        then route to exactly one state government.  Its name
        is deliberately distinct from the region name: the
        region is the geographic area above the country, the
        province is the government below it.)
        iron county -> iron town, timber town
        grain county -> grain town
          towns -> suburbs (geography only)

Office-holders: Chancellor (existing, country),
Governor (NEW, state/province), County Executives (NEW, one
per county), and the three existing mayors (towns).  New
holders are new named characters, not silent re-uses of a
mayor as a county executive.

FISCAL SYSTEM (documented, not hidden)
---------------------------------------
* Country treasury starts at $120,000.  That is the detailed
  world's emergency-reserves figure (120, in its million-USD
  units) reconciled to the unified world's dollar scale, in
  which construction capital starts at $10,000 and a day's
  operating margins are a few thousand dollars.  It is NOT
  $120,000,000: using the literal millions figure would make
  the country treasury meaningless beside every other cash
  pool in the unified world.  The reconciliation is stated
  here and in the run summary, not buried.
* State starts at $30,000, each county at $15,000, each town
  at $5,000.  Those are seed treasuries, primitives like the
  construction capital seed.
* Revenue, per day, is a tax on that day's construction-world
  operating margins (sum of capacity x margin for operations
  other than generators/distributors, the same base the
  construction world adds to its capital): country 5%, state
  3%, county 2% (on operations in its towns only), town 1%
  (on operations in its town only).  Total burden is therefore
  11% of margins, plus a $200 fee to the routing government
  for each routed permit approval.  The tax IS deducted from
  construction capital that day, so it is a real transfer,
  not a second counting of the same money -- the governments'
  treasuries rise by exactly the amount construction capital
  falls by, plus permit fees (paid by applicants, outside
  construction capital).  Generator/distributor cash is NOT
  taxed here, because it is wholesale/retail power cash, not
  operating margins.
* Spending, per day: country = army upkeep $200 + grid backing
  $100 if any line operates + subsidy $400 when the country
  grievance (before subsidy) exceeds 0.65; state = $150
  infrastructure + $100 services; county = $50 roads + $40
  sheriff + $30 services; town = $30 services.  Cash may go
  negative: that is debt, not bankruptcy, in this milestone.
  Budget reconciliation (end = start + revenue - spending)
  is checked in validate() and in tests.

POLICIES AND SERVICES (each level has at least one of each,
and each one actually changes a number, not a counter)
----------------------------------------------------------------
* Country: base_tax_rate (0.05, the revenue rate above) and
  safety_standard_floor (0.10, a floor under the safety
  component of routed scores).  Service: army upkeep funds
  the army's patrol capacity in reports; subsidy (above)
  lowers town grievance by 0.10 on subsidy days.
* State: env_standard (starts 0.10) and building_code
  (starts 0.10).  env_standard enters every routed permit
  score as effective_safety = authority safety_weight +
  env_standard x 0.5, so tightening it lowers high-risk
  scores.  Service: state infrastructure funding is the
  state spending line; when it is cut (treasury-driven
  austerity, see below) the state service factor falls and
  town grievance rises.
* County: road_policy (road_factor, starts 1.0) and
  sheriff_policy (sheriff_factor, starts 1.0).  Road factor
  is the county road service: approved county roads raise
  it by 0.05 (cap 1.2); if county road spending is cut by
  austerity it falls to 0.5 and town grievance rises by
  (1 - road_factor) x 0.10.  Sheriff factor scales the
  reported patrol effectiveness of the police in that
  county's towns (base patrol x sheriff_factor).
* Town: local_fee (0.01, the town tax rate) and the existing
  town-council permit traits (economic/safety/trust).

Austerity: if a government's treasury is negative at the
start of a day, its spending that day is halved and its
service factor falls (roads to 0.5 for counties, state
service factor to 0.5).  In a normal run treasuries stay
positive, so service factors stay at 1.0 -- the mechanism
is proved in tests by forcing a negative treasury, not by
pretending it happened in the run.

PERMIT ROUTING BY SCALE (the core proof)
----------------------------------------
* 1 town, ordinary facility -> town council.
* >1 town, all in one county -> county government, with
  town councils as interested parties (their trust enters
  the net-interested term via faction/council support).
* >1 town, different counties -> state/province government.
* National facility (grid backbone, army infrastructure,
  country water authority) -> country government.
Routed scores EXTEND the construction world's formula, they
do not replace it silently.  The extension terms are:
  + office_holder_influence: (holder influence - 0.5) x 0.20
  + state_env: risk is multiplied by (safety_weight +
    env_standard x 0.5) instead of safety_weight alone
  + country_backing: +0.05 if the facility is national
    grid infrastructure and a country grid permit was
    previously approved (grid_backing), else 0.
All other terms (baseline, economic, safety, applicant
influence, identity, reputation, net interested, trust,
saturation, appeal) are the construction formula, with the
routing government's traits in place of the town authority's.
Thresholds are the same: >=0.70 approve, >=0.55 conditions,
>=0.40 delay (max 2 delays, then conditions), else deny.

POLICY CHANGE BY FACTION INFLUENCE, NEVER BY VOTING
---------------------------------------------------
The first entry's faction influences move by rule
from permit outcomes: a denied high-risk (risk >= 0.30)
site raises the green faction's influence by 0.01; an approved
industrial-sector site raises the industrial faction by 0.005;
a denied workforce-heavy (>= 20 workers) site raises
the labour faction by 0.01.  When the green faction's influence
reaches 0.20 (from 0.12), the state env_standard tightens
from 0.10 to 0.25, and every later high-risk routed score
falls by risk x (0.25 - 0.10) x 0.5 x 1.20.  The change,
its trigger, and a before/after reference score are
recorded in policy_changes.

No LLM call, no voting, no hardcoded ethnic/union names,
no families/dynasties, no god-mode force/spawn notes, no
no rollback/branch-restore.  History is
incremental only (unified timeline + governments events +
daily reports), as in the unified run.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set, Tuple

from world_sim.households import shadow_wage
from world_sim.country_registry import FIRST_ENTRY, default_registry
from world_sim.neutral_gen import (
    CAPITAL_TOWN,
    COUNTY_GRAIN_ID,
    COUNTY_IRON_ID,
    COUNTY_IRON_NAME,
    COUNTRY_NAME,
    PRIMARY_COUNTRY_ID,
    TOWN_GRAIN,
    TOWN_IRON,
    TOWN_TIMBER,
)
from world_sim.unified_world import (
    CHARACTERS, GEOGRAPHY, TOWNS, PRIMARY_FACTIONS, UnifiedWorld,
)
from world_sim.voting import VotingRecords
from world_sim.wage_service import published_blended_wage as _wage_for
from world_sim.world_state import live_town_population

# ------------------------------------------------------------------ mapping
# REGISTRY (D8 step 10): these names are views onto the single-source
# first registry entry — same objects, same values, same insertion
# order as the old literals. Do NOT reintroduce literal copies here;
# the entry in world_sim/country_registry.py is the only source.
TOWN_COUNTY = FIRST_ENTRY.town_county
COUNTY_TOWNS = FIRST_ENTRY.county_towns
COUNTY_NAME = FIRST_ENTRY.county_names
STATE_ID = FIRST_ENTRY.state_id
STATE_NAME = FIRST_ENTRY.state_name
TOWN_POPULATION = FIRST_ENTRY.town_population

# Fiscal constants (see module docstring).
COUNTRY_TREASURY_START = FIRST_ENTRY.treasury_starts["country"]
STATE_TREASURY_START = FIRST_ENTRY.treasury_starts["state"]
COUNTY_TREASURY_START = FIRST_ENTRY.treasury_starts["county"]
TOWN_TREASURY_START = FIRST_ENTRY.treasury_starts["town"]
TAX_RATES = FIRST_ENTRY.tax_rates
ROUTED_PERMIT_FEE = 200.0
GREEN_THRESHOLD = 0.20
GREEN_ENV_OLD = 0.10
GREEN_ENV_NEW = 0.25
# ECONOMIC INTEGRITY (ranks 6-8): policy is repeatable, not
# once-ever.  A change requires 90 days since the last change
# (cooldown, so daily noise cannot flip policy), tightening to
# 0.25 at >= 0.20 (the original first change, preserved exactly),
# then to 0.40 only at >= 0.35, and loosening only below 0.10
# (hysteresis: 0.20 up / 0.10 down, so influence hovering at a
# threshold cannot oscillate policy).
POLICY_COOLDOWN_DAYS = 90
GREEN_TIGHTEN_HIGH = 0.35
GREEN_LOOSEN_LOW = 0.10
GREEN_ENV_MAX = 0.40
ROUTED_DAYS = (1, 15, 30, 45, 60)
# D16 trust persistence. Construction-authority trust keeps its own
# +0.02/day reversion (construction.py) and is NOT scarred by this rule.
TRUST_SCAR_RECOVERY_PER_DAY = 0.005
TRUST_CLEAN_DAYS_TO_LIFT_CAP = 90
# O4 (adopted design recommendation): a fine that is never paid stops
# freezing the authority at sanction_day + cooldown (30) + 30 days of
# non-payment = sanction_day + 60. The unpaid amount stays a permanent
# ledger entry (fines_unpaid_total); only the freeze expires.
TRUST_FINE_FREEZE_CAP_DAYS = 60

# Bureaucratic capacity + multi-policy bargaining (D8 step 7).
# Capacity unit is staff-days, ported from the courts template
# (courts.py: staff x cases-per-staff-day): a government has staff,
# hired from the town skilled pool, and a daily throughput of
# staff x BUR_STAFF_DAYS_PER_STAFF staff-days. Item weights are the
# design §6 C1 proposed starting values (permit 1, enactment 3,
# package record 1); if the evidence run never queues, the weights
# are too low and the build has proven nothing (calibration gate).
BUR_STAFF_DAYS_PER_STAFF = 1.0
BUR_STAFF_TARGET_START = 2.0
BUR_PERMIT_COST = 1.0
BUR_ENACTMENT_COST = 3.0
BUR_PACKAGE_RECORD_COST = 1.0
BUR_STAGNATION_MULT = 3.0
BUR_STAGNATION_DAYS = 10
BUR_STAGNATION_DURATION = 30
BUR_ROUND_DAYS = 30
BUR_BREAKDOWN_COOLDOWN_EXTRA = 30
BUR_LOSS_CAP_MULT = 2.0
BUR_AGREE_THRESHOLD = 0.0
BUR_BREAKDOWN_APPROVAL_COST = 0.02
BUR_BREAKDOWN_INFLUENCE_SHIFT = 0.005
BUR_UNILATERAL_APPROVAL_COST = 0.05
BUR_UNILATERAL_TRUST_COST = 0.05
BUR_UNILATERAL_GRIEVANCE = 0.02
BUR_UNILATERAL_GRIEVANCE_DECAY = 0.001
BUR_UNILATERAL_SUPPORT_MARGIN = 0.05
BUR_DISCRETION_MAX = 0.10
# GP-A (register 4842-4857, re-set 4858-4868): per-dyad external posture
# + treaty records. Every figure below is a filed constant with a
# build-tree justification in the build report; none is tuned after
# filing (O7 binds: zero treaties under the filed figures is a
# finding, never a re-tune). T/P/C come from the BUILD-tree
# two-country harness distributions, post-decay (correction C-R1).
GP_A_DISCOUNT_FACTOR = 0.99  # one filed constant in (0, 1), all dyads
GP_A_TREATY_TENSION_T = 0.5  # tension > T, single number in (0, 1.0]
GP_A_POSTURE_P_RANGE = (0.20, 0.80)  # p = econ share of a in (a, b)
GP_A_POSTURE_C_RANGE = (0.30, 0.90)  # c = 0.5*tension + 0.25*tariff + 0.25*trade_share
GP_A_POSTURE_SCORE_WEIGHT = 0.20  # score_routed posture term weight
GP_A_TREATY_SCORE_BONUS = 0.05  # score_routed treaty term, live treaty only
# GP-D (register 5177-5186, re-rule 5187-5196): demand signal (GP12) +
# alliance (GP7) + violation (GP3). Filed constants, same pattern as
# GP_A_*: values stated in the build report, never tuned after filing
# (O7 binds). (1) GP12 mobilisation rate: demand debit = staff x rate
# x DECLARATION_FIRST_MONTH_DAYS (war.py:1421, 30.0) -- NOT the $2.00
# declaration figure (war.py:1420). (2) Alliance reliability: initial
# + floor (honour iff reliability >= floor) + honour/abandon steps.
# (3) Violation reputation decrement (floor 0.30, :1237/:1308 pattern).
GP_D_MOBILISATION_RATE = 0.50  # $ per staff per day
GP_D_ALLIANCE_RELIABILITY_INITIAL = 0.80
GP_D_ALLIANCE_RELIABILITY_FLOOR = 0.50
GP_D_ALLIANCE_RELIABILITY_HONOUR_STEP = 0.05
GP_D_ALLIANCE_RELIABILITY_ABANDON_STEP = 0.05
GP_D_VIOLATION_REPUTATION_DECREMENT = 0.05
# GP-E (register 5328-5337): bargaining + initiation + offer
# window. Filed constants, never tuned (O7). (1) Initiation
# margin: war payoff must beat the best believed deal by this
# much; also the settlement side-payment rate (5% of the stake)
# and the accept/reject threshold. (2) Offer window: a
# proposed offer lapses after this many days unanswered.
GP_E_INITIATION_MARGIN = 0.05
GP_E_OFFER_WINDOW_DAYS = 7
# People-first leaders (register 6072-6074 design, 6105-6108
# dispatch): country-head holder persons only, ordered pair
# (x, y) = x disposition toward y, lazy on first live diplomacy
# contact. Filed constants, never tuned (O7): contact step 0.05
# per field, clamp [0, 1] after each update; decay 0.01/day
# toward prior (trust 0.50, others 0.00), no RNG. Table rows:
# kind -> ((direction, field, sign), ...), direction ab = event
# dyad (a, b) holders pa->pb, ba = pb->pa. One contact record
# per ordered-pair update, live call order, accumulate.
LEADER_CONTACT_STEP = 0.05
LEADER_DECAY_RATE = 0.01
LEADER_PRIORS = (("trust", 0.50), ("friendship", 0.0),
                 ("grudge", 0.0), ("rivalry", 0.0))
LEADER_CONTACT_DELTAS = {
    "formation": (("ab", "trust", 1), ("ab", "friendship", 1)),
    "upgrade": (("ab", "trust", 1), ("ab", "friendship", 1)),
    "demand": (("ba", "grudge", 1), ("ba", "rivalry", 1),
               ("ab", "rivalry", 1)),
    "propose": (("ab", "friendship", 1),),
    "accept": (("ba", "trust", 1), ("ba", "friendship", 1),
               ("ab", "trust", 1), ("ab", "friendship", 1)),
    "reject": (("ab", "grudge", 1), ("ab", "rivalry", 1),
               ("ba", "rivalry", 1)),
    "sanction_impose": (("ba", "grudge", 1), ("ba", "rivalry", 1),
                        ("ab", "grudge", 1)),
    "sanction_lift": (("ab", "trust", 1), ("ba", "trust", 1),
                      ("ba", "friendship", 1)),
    "violation": (("ab", "trust", -1), ("ab", "grudge", 1)),
    "honour": (("ab", "trust", 1), ("ab", "friendship", 1)),
    "abandon": (("ab", "trust", -1), ("ab", "grudge", 1)),
    "initiation": (("ab", "rivalry", 1), ("ba", "grudge", 1),
                   ("ba", "rivalry", 1)),
}
# One staff step is worth one policy-step unit in stance terms:
# policy deltas are 0.10-0.20, so an unscaled staff stance
# (influence x share, up to ~0.9) would swamp every policy stance
# and every package would be "staff + one policy". 0.10 keeps a
# staff step comparable to a band step without inventing a sector
# alignment for staffing (the share IS the alignment).
BUR_STAFF_STANCE_SCALE = 0.10
# Per-policy hysteresis bands (design §6 B8, build-time table published
# here and in the vault; the tribunal may override any band). Every
# live policy value today sits inside its band, so no enactment moves
# a value on day 1 by construction.
POLICY_BANDS = {
    "env_standard": [0.10, 0.25, 0.40],
    "building_code": [0.10, 0.20, 0.30],
    "safety_standard_floor": [0.10, 0.20, 0.30],
    "road_policy": [0.80, 1.00, 1.20],
    "sheriff_policy": [0.80, 1.00, 1.20],
    "base_tax_rate": [0.03, 0.05, 0.07],
    "local_fee": [0.005, 0.01, 0.02],
    "subsidy_threshold": [0.55, 0.65, 0.75],
}
# Per-policy alignment sign for an INCREASE in the policy value,
# derived ONLY from existing faction fields (design §3.2):
# opposes_high_risk -> +1 on safety/risk-reducing increases;
# supported_sectors -> -1 on cost/tax/fee increases falling on those
# sectors, +1 on employment-expanding increases (roads) in them;
# supports_workforce -> +1 on safety, employment, and subsidy
# expansions. The fiscal faction carries no field that supplies a
# stance, so their alignment is 0 everywhere: they are bystanders in
# this build, never givers or takers, and their influence still counts
# as 0 in weighted support. staff_target alignment is dynamic (share
# of queued-permit workforce in supported sectors), computed at
# round time, never a table entry. tariff_schedule has NO entry: it
# is a named slot only (design §6 B7) and is never a candidate.
POLICY_ALIGNMENT = {
    "env_standard": {"faction_green": 1, "faction_industrial": -1},
    "building_code": {"faction_green": 1, "faction_industrial": -1,
                      "faction_labour": 1},
    "safety_standard_floor": {"faction_green": 1, "faction_labour": 1,
                              "faction_industrial": -1},
    "road_policy": {"faction_industrial": 1, "faction_labour": 1},
    "sheriff_policy": {"faction_green": 1},
    "base_tax_rate": {"faction_industrial": -1, "faction_agrarian": -1},
    "local_fee": {"faction_industrial": -1, "faction_agrarian": -1},
    "subsidy_threshold": {"faction_labour": -1},
}
# Policies whose stance weight grows with town grievance (design
# §3.2: a high-grievance town's factions weigh employment and safety
# policies more heavily). Multiplier = 1 + 0.5 x mean grievance of the
# government's towns, applied to stance magnitude for these policies.
BUR_GRIEVANCE_WEIGHTED_POLICIES = (
    "env_standard", "building_code", "safety_standard_floor",
    "road_policy", "subsidy_threshold")

# Vault-facing effect text per policy (design §2.3): where a dial
# was disconnected, this is where its wiring is stated.
_POLICY_EFFECTS = {
    "env_standard": "later high-risk routed permit scores move with "
                    "state environmental standard for all permits in the state",
    "building_code": "Construction-sector routed permits score "
                      "(building_code - 0.10) x 0.5 higher safety",
    "safety_standard_floor": "floor under every authority's safety "
                               "weight in routed permit scoring",
    "road_policy": "county road_factor = road_base x road_policy (cap 1.2)",
    "sheriff_policy": "county sheriff_factor = sheriff_base x sheriff_policy (cap 1.2)",
    "base_tax_rate": "country share of daily construction margins",
    "local_fee": "town share of that town's daily construction margins",
    "subsidy_threshold": "country grievance level that triggers the $400/day subsidy",
}


def trust_state(gov: "Government", day: int) -> str:
    """One of clean | frozen | scarred | cap_lifted for a government.

    getattr fallbacks cover pre-rule checkpoints: an object without
    scar attributes is clean. The 0.60 trust fallback used by
    corruption detection (G8) never reaches this function, because it
    is only ever called with a real Government object — a missing
    government acquires no scar record.
    """
    if getattr(gov, "trust_cap_lifted", False):
        return "cap_lifted"
    sday = getattr(gov, "trust_sanction_day", None)
    if sday is None:
        return "clean"
    if day < getattr(gov, "trust_cooldown_until", 0):
        return "frozen"
    if getattr(gov, "trust_fine_open", False) \
            and day < sday + TRUST_FINE_FREEZE_CAP_DAYS:
        return "frozen"
    if getattr(gov, "trust_scar_cap", None) is not None:
        return "scarred"
    return "clean"


@dataclass
class OfficeHolder:
    entity_id: str
    name: str
    office: str
    influence: float
    approval: float


@dataclass
class Government:
    entity_id: str
    name: str
    level: str  # country | state | county | town
    towns: Tuple[str, ...]
    holder: OfficeHolder
    treasury: float
    start_treasury: float
    revenue_total: float = 0.0
    spending_total: float = 0.0
    tax_rate: float = 0.0
    economic_weight: float = 0.70
    safety_weight: float = 0.60
    political_weight: float = 0.60
    trust: float = 0.60
    # Trust scar state (D16 trust rule, government trust only).
    # Every field lives on the Government object (authority-attached),
    # never on the holder, so holder succession inherits the scar:
    # the office was disgraced, not just the person. Construction-
    # authority trust (construction.py) is untouched by this rule.
    trust_sanction_day: Optional[int] = None
    trust_cooldown_until: int = 0
    trust_pre_sanction: Optional[float] = None
    trust_scar_cap: Optional[float] = None
    trust_fine_open: bool = False
    trust_fine_writeoff_day: Optional[int] = None
    trust_clean_days: int = 0
    trust_scar_holder: Optional[str] = None
    trust_scar_day: Optional[int] = None
    trust_cap_lifted: bool = False
    precedent_fear: float = 0.40
    reputation: float = 0.60
    policies: Dict[str, float] = field(default_factory=dict)
    # Bureaucratic capacity (D8 step 7): staff hired from the town
    # skilled pool (employed_skilled moves with hiring/release, so
    # staffing genuinely competes with enterprises for labour).
    # staff_target is bargainable (§3.3); staff moves toward it at
    # most 1/day. staff_by_town tracks where hires sit, so release
    # returns exactly the hired headcount to the pool.
    staff: float = 0.0
    staff_target: float = BUR_STAFF_TARGET_START
    staff_by_town: Dict[str, float] = field(default_factory=dict)
    wages_total: float = 0.0
    queue: List["QueueItem"] = field(default_factory=list)
    queue_enqueued: int = 0
    queue_executed: int = 0
    backlog_days_over: int = 0
    stagnated: bool = False
    stagnation_until: int = 0
    stagnation_count: int = 0
    # Voting v1 records phase (design §0, gaps V10/V11): regime-kind
    # property, selection-method field, appointer and parent pointer.
    # Defaults are the formation holding status: a formation record
    # silent on mechanism records "appointed", never democratic.
    # Existing governments (including all of the first entry) stay
    # "appointed" holding until affirmatively determined otherwise.
    # Pre-vote checkpoints lack these attributes; readers must use
    # getattr fallbacks defaulting to "appointed" / None.
    regime_kind: str = "appointed"
    selection_method: str = "appointed"
    appointer_id: Optional[str] = None
    parent_gov_id: Optional[str] = None

    def daily_capacity(self) -> float:
        """Staff-days of decisions per day (0 while stagnated)."""
        if getattr(self, "stagnated", False):
            return 0.0
        return float(getattr(self, "staff", 0.0)) * BUR_STAFF_DAYS_PER_STAFF

    def queue_cost(self) -> float:
        """Outstanding staff-days waiting in this authority's queue
        (remaining work, not original cost — a half-worked package
        counts its unworked half, so the stagnation line reads the
        backlog that is actually still waiting)."""
        total = 0.0
        for item in getattr(self, "queue", []) or []:
            rem = getattr(item, "cost_remaining", None)
            total += float(rem if rem is not None else getattr(item, "cost", 0.0))
        return total

    def record_sanction(self, day: int, holder_name: str,
                        fine_unpaid: float) -> None:
        """D16 unconditional sanction, authority-attached.

        Applies the -0.15 trust cut and records the scar. The caller
        still owns the holder influence/approval cuts and the fine
        revenue (pot-capped); this method owns only the trust stock
        and its scar clock, so both sanction paths (standalone and
        settlement) write the same record. Second sanction ratchets
        the cap via min(): a second sanction never raises the cap.
        getattr fallbacks cover pre-rule checkpoints, whose
        Government objects lack these attributes entirely.
        """
        pre = float(getattr(self, "trust", 0.60))
        new_cap = pre - 0.05
        old_cap = getattr(self, "trust_scar_cap", None)
        if old_cap is not None:
            new_cap = min(old_cap, new_cap)
        self.trust = max(0.0, pre - 0.15)
        self.trust_pre_sanction = pre
        self.trust_scar_cap = max(0.0, min(1.0, new_cap))
        self.trust_sanction_day = day
        self.trust_scar_day = day
        self.trust_cooldown_until = day + 30
        self.trust_clean_days = 0
        self.trust_cap_lifted = False
        self.trust_scar_holder = holder_name
        self.trust_fine_open = fine_unpaid > 0
        self.trust_fine_writeoff_day = None

    def add_revenue(self, amount: float) -> None:
        self.treasury += amount
        self.revenue_total += amount

    def add_spending(self, amount: float) -> None:
        self.treasury -= amount
        self.spending_total += amount

    def reconciles(self, tol: float = 0.01) -> bool:
        return abs(self.treasury - (self.start_treasury + self.revenue_total
                                    - self.spending_total)) <= tol


@dataclass
class RoutedPermit:
    entity_id: str
    facility: str
    towns: Tuple[str, ...]
    kind: str  # town_facility | road | power_line | national_grid
    output: str
    sector: str
    risk: float
    workforce: float
    margin: float
    national: bool = False
    submitted_day: int = 0
    review_days: int = 3
    decision_day: int = 3
    routing_level: str = "town"
    authority_id: str = ""
    authority_name: str = ""
    status: str = "pending"  # pending | delayed | approved | approved_with_conditions | denied
    score: float = 0.0
    score_breakdown: Dict[str, float] = field(default_factory=dict)
    delay_count: int = 0
    support: float = 0.0
    opposition: float = 0.0


@dataclass
class GovEvent:
    day: int
    kind: str
    name: str
    reason: str


@dataclass
class TaxPayment:
    """One taxed operation's fiscal-step payment for one day (TC13).

    Record-only daily rows: tax_due is the operation's margin share
    times the entry's effective rates; tax_paid is capped at the
    owning enterprise's cash on hand at payment time; tax_uncollected
    is the remainder, never collected from the pool, never written
    off. paid_country/state/county/town are the paid amount's split
    in the same proportions as the due split. The treasury credit
    for the day equals the sum of tax_paid over the day's rows.
    """
    day: int
    enterprise: str  # company entity_id, "" when no company owns the op
    operation: str  # operation entity_id
    town: str
    country: str
    tax_due: float
    tax_paid: float
    tax_uncollected: float
    paid_country: float
    paid_state: float
    paid_county: float
    paid_town: float


@dataclass
class QueueItem:
    """One unit of government work waiting in an authority's queue.

    kind: "permit" (ref is a RoutedPermit), "package" or "unilateral"
    (ref is a package dict). cost is staff-days. Work accumulates
    on the head item day by day (cost_remaining falls by the day's
    spare capacity); the item executes only when its remaining
    work hits zero. This matters because a package costs 7-13
    staff-days while a 2-person authority has capacity 2/day: a
    package that had to fit in one day could NEVER execute and
    would block its whole queue forever (found in the first 75-day
    run: all 5 packages stuck queued, institution charters starved
    behind them). A permit's decision day is read live from the
    permit itself, so a delayed permit re-enqueued with a new
    decision_day is eligible only from that day; review work may
    accumulate before the day, but the decision fires no earlier
    than it. Pre-capacity checkpoints lack cost_remaining; it
    defaults to the full cost on first touch (see _decide_routed).
    """
    kind: str
    cost: float
    ref: object
    enqueued_day: int = 0
    cost_remaining: Optional[float] = None

    def __post_init__(self):
        if self.cost_remaining is None:
            self.cost_remaining = self.cost


@dataclass
class PackageRecord:
    """A bargained package: agreed whole, enacted whole, or not at all."""
    package_id: str
    gov_id: str
    entries: List[Dict]  # {kind: policy|staff, policy?, old, new}
    day_agreed: int
    status: str = "queued"  # queued | enacted | dropped
    day_enacted: Optional[int] = None
    unilateral: bool = False


@dataclass
class PostureRecord:
    """GP-A (GP1): one government's per-dyad external posture, one
    row per ordered dyad per stepped day, written by
    GovernmentsWorld._step_posture_and_treaties. p = live treasury
    share of a in (a, b); c = conflict pressure from live tension,
    live tariff rates and live settlement value; stake = settlement
    value in the trailing 7-day window (0.0 when no trade)."""
    dyad: Tuple[str, str]
    day: int
    stake: float
    p: float
    c: float
    discount_factor: float


@dataclass
class TreatyRecord:
    """GP-A (GP2): one live agreement record. kind admits "alliance"
    (register 4842-4857 Q1). The writer fires only under the re-set
    trigger (register 4858-4868 Q2): tension > T AND p/c inside the
    filed ranges, both seeds, both directions of every ordered dyad.
    GP-D (Q3): an accord upgrades in place to kind "alliance" (one
    record per ordered dyad, ever -- the GP2 seen-set); alliance_day
    is the upgrade day, None while the record is an accord."""
    parties: Tuple[str, str]
    kind: str  # accord | alliance
    terms: Dict[str, float]
    formed_day: int
    tension_at_formation: float
    p_at_formation: float
    c_at_formation: float
    alliance_day: Optional[int] = None


@dataclass
class DemandRecord:
    """GP-D (GP12/Q1): one dyadic demand signal. Written by
    GovernmentsWorld._step_posture_and_treaties when the filed GP-A
    tension threshold re-fires on a dyad with no demand yet for that
    ordered dyad; content derived from live posture/tension rows, no
    preset demand list. Readers: (a) the recipient dyad's
    _step_posture_and_treaties (a demand inside the trailing 7-day
    window blocks accord formation); (b) public demands file an
    attributed NewsSignal via MediaWorld._queue_news, consumed by
    _step_tension as grievance; private demands reach (a) + (c) only;
    (c) the Q2 debit reads mobilisation_cost. Attribution fields
    mirror NewsSignal (media.py:333): sender_actor is the sender
    country, content_id is unique per demand, provenance names the
    writer + sender + day."""
    dyad: Tuple[str, str]  # (sender, recipient)
    day: int
    sender: str
    public: bool
    mobilisation_cost: float
    sender_actor: str = ""
    content_id: str = ""
    provenance: str = ""
    sender_person: str = ""  # sending holder entity_id (6106 Q6)


@dataclass
class BargainOffer:
    """GP-E (GP4/Q1): one dyadic bargain offer. Written by
    GovernmentsWorld._step_posture_and_treaties when the filed
    treaty trigger re-fires on a dyad holding a live treaty;
    read by the same stepper on the delivery day (day_sent + 1),
    when it resolves to accept or reject. Accept writes the
    settlement terms into the live treaty (Q2) and ends the
    fighting (Q7); reject leaves the engagement advancing.
    Attribution fields mirror DemandRecord/NewsSignal."""
    dyad: Tuple[str, str]  # (sender, recipient)
    day_sent: int
    day_delivered: int  # day_sent + 1
    kind: str  # propose | accept | reject
    stake_share: float
    side_payment: float
    sender_actor: str = ""
    content_id: str = ""
    provenance: str = ""
    sender_person: str = ""  # proposing holder entity_id (6106 Q6)


@dataclass
class DyadReputationRecord:
    """GP-F (GP19): one government's per-dyad reputation — b's
    standing as seen by a, one record per ordered dyad (a, b),
    updated in place on the named events (TreatyRecord
    precedent). The reader is score_routed (Q7); the writers
    are treaty formation (initial value), violation (cut),
    honour (rise) and abandon (cut)."""
    dyad: Tuple[str, str]  # ordered (a, b): b's standing as seen by a
    value: float
    day: int  # last updated day
    event: str  # formation | violation | honour | abandon


@dataclass
class DyadicSanctionRecord:
    """GP-F (GP14): one dyadic sanction — a coercive instrument
    one state applies to another. Imposed by the sender on a
    live treaty violation (7-broken-day test); lifted when the
    breach clears. Sender cost is debited via _gp_d_debit (F3
    row, no record without it); target cost is the measured duty
    increase on the dyad's trailing-7-day trade (trade value x
    one tariff step). The trade-blocking reader lives in
    BorderCoreWorld._move_tariffs (Q2)."""
    dyad: Tuple[str, str]  # (sender, target), ordered
    day: int  # imposed day
    sender_cost: float
    target_cost: float
    terms: Dict[str, float]  # live treaty terms at impose
    compliance_condition: str  # breach clause: tariff_up | permit_denied
    broken_days: int  # trailing-7d breach count at impose
    status: str  # active | lifted
    day_lifted: Optional[int] = None
    sender_actor: str = ""
    content_id: str = ""
    provenance: str = ""
    sender_person: str = ""  # imposing holder entity_id (6106 Q6)


@dataclass
class LeaderPairRecord:
    """People-first leaders (6105-6108): one ordered pair of
    country-head holder persons, pair (x, y) = x disposition
    toward y. Lazy-created on first live diplomacy contact;
    succession is a structural reset (new holder = new pair at
    prior, old pair retained and decaying, no inheritance)."""
    pair: Tuple[str, str]  # (person_x, person_y) entity_ids
    trust: float = 0.50
    friendship: float = 0.0
    grudge: float = 0.0
    rivalry: float = 0.0
    last_contact_day: int = 0


@dataclass
class LeaderContactRecord:
    """One ordered-pair contact update (replay unit): seq is
    len(store) at append, kind names the live diplomacy event,
    dyad is the country dyad (a, b) the event fired on."""
    seq: int
    day: int
    pair: Tuple[str, str]
    kind: str
    dyad: Tuple[str, str]
    provenance: str = ""


class GovernmentsWorld:
    """UnifiedWorld plus county / state / country governments."""

    def __init__(self, seed: int = 20261024, countries=None):
        self.seed = seed
        self.day = 0
        # REGISTRY (D8 step 10, phase 2): one registry object for
        # the world, the first entry plus any extra entries
        # (collision-checked at add_country). countries=None is
        # the legacy first-entry-only world; UnifiedWorld
        # receives the SAME
        # object so town/ledger construction and government
        # construction cannot disagree about the country set.
        reg = default_registry()
        for extra in countries or []:
            reg.add_country(extra)
        self.registry = reg
        self.unified = UnifiedWorld(seed=seed, registry=reg)
        # Mutable faction influences (copies of the first entry's five).
        self.factions: Dict[str, Dict] = {}
        for fac in PRIMARY_FACTIONS:
            self.factions[fac.entity_id] = {
                "name": fac.name, "influence": float(fac.influence),
                "supported_sectors": tuple(fac.supported_sectors),
                "opposes_high_risk": fac.opposes_high_risk,
                "supports_workforce": fac.supports_workforce,
            }
        self.governments: Dict[str, Government] = {}
        self._build_governments()
        # REGISTRY (D8 step 10): publish the world's registry onto
        # the shared cw object (wage-publish and StaffRegister
        # precedent). Outer wrappers alias this same cw, so every
        # layer reads one registry. UnifiedWorld already published
        # this same object; re-asserting it here keeps the
        # publication in one visible place.
        assert self.unified.cw.country_registry is self.registry
        self.routed_permits: List[RoutedPermit] = []
        self.gov_events: List[GovEvent] = []
        self.policy_changes: List[Dict] = []
        # TC13 tax-payment record: one row per taxed operation per
        # stepped day (see TaxPayment). Plain dataclass rows, so the
        # record survives checkpoint save/load with the world graph.
        self.tax_payments: List[TaxPayment] = []
        # GP-A (GP1/GP2): stores live on GovernmentsWorld, never
        # fields on Government (register 4842-4857 Q1).
        self.posture_records: List[PostureRecord] = []
        self.treaties: List[TreatyRecord] = []
        # GP-D (GP12/Q1): dyadic demand records + writer state. The
        # breach-day lists are per ordered dyad, days on which the
        # counterparty raised a tariff or denied a permit; violated
        # holds treaty keys already recorded, so one treaty yields
        # one violation + one reputation cut.
        self.demands: List[DemandRecord] = []
        self._demand_seq: int = 0
        self._gp_d_breach_days: Dict[Tuple[str, str], List[int]] = {}
        self._gp_d_violated_treaties: Set[str] = set()
        # GP-E (GP4/Q1/Q6): bargain offers + writer state.
        # _gp_e_initiated_dyads holds ordered dyads that already
        # initiated a war (one initiation per dyad, ever: the
        # declaration cost is charged in full on every call).
        self.offers: List[BargainOffer] = []
        self._gp_e_offer_seq: int = 0
        self._gp_e_initiated_dyads: Set[Tuple[str, str]] = set()
        # GP-F (GP14/GP19): per-dyad reputation records + dyadic
        # sanction records (stores live on GovernmentsWorld, never
        # fields on Government — GP-A Q1 precedent). One
        # DyadReputationRecord per ordered dyad, updated in place;
        # one DyadicSanctionRecord per imposed sanction (active
        # until the breach clears, then lifted).
        self.dyad_reputations: List[DyadReputationRecord] = []
        self.sanctions: List[DyadicSanctionRecord] = []
        # People-first leaders (6106 Q4): pair + contact stores
        # beside dyad_reputations; getattr lazy-init accessors
        # cover pre-lane checkpoints.
        self.leader_pairs: List[LeaderPairRecord] = []
        self.leader_contacts: List[LeaderContactRecord] = []
        self._gp_f_sanction_seq: int = 0
        # GP5-r (register 6060-6062): GovernmentsWorld owns its own
        # InformationGraph (private types + priors). Never attached
        # to WarLayer.information_graph (leak writer stays inert).
        # _gp5r_seen_signal_ids: each delivered signal consumed
        # once, by content_id. Counters reconcile exact:
        # consumed == updated + skipped.
        from world_sim.core.graphs import InformationGraph
        self.information_graph = InformationGraph()
        self._gp5r_seen_signal_ids: Set[str] = set()
        self._gp5r_signal_cursor: int = 0
        self._gp5r_media = None
        self._gp5r_counts: Dict[str, int] = {
            "consumed": 0, "updated": 0, "skipped": 0,
            "seeds": 0, "type_writes": 0}
        # Fiscal-step treasury credit per day, measured from the
        # treasury objects themselves (revenue_total delta around
        # the fiscal credit calls): {day: {"country": ..,
        # "state": .., "county": .., "town": ..}}. validate()
        # checks the record against these deltas.
        self.fiscal_tax_revenue_by_day: Dict[int, Dict[str, float]] = {}
        # Coverage census (:23632): per-day taxable-op census, written
        # by the fiscal step alongside the tax rows: {day: {operation:
        # tax_due}}. validate() + the tax recomputation check every
        # census entry has a row; a day with a nonzero treasury fiscal
        # credit and no rows is an orphaned credit. Plain nested dicts,
        # so the record survives checkpoint save/load with the world
        # graph (TC13 record pattern). Never derived from the rows.
        self.tax_census_by_day: Dict[int, Dict[str, float]] = {}
        # Charge-time rate record (:23646 fix 2, second fix-first
        # panel, register 3963-3986 Q1): per-day rate sum the fiscal
        # step actually charged, {day: {country: {town: rate_sum}}}.
        # Written by the fiscal step alongside the census; the §3.1
        # readers look up rate_sum_recorded(day, country, town) here
        # — never from a bare _effective_tax_rates() call at validate
        # time, which returns end-of-run rates. Keyed (country,
        # town), never town alone. Record-only; no arithmetic change.
        # Plain nested dicts, so the record survives checkpoint
        # save/load with the world graph (TC13 record pattern).
        self.tax_rate_sum_by_day: Dict[int, Dict[str, Dict[str, float]]] = {}
        # Fiscal-paid ledger (:23632 fix, panel 3448-3639 Q1(b)):
        # per-day per-company sum of tax_paid for fiscal-step
        # payments only: {day: {company entity_id: sum tax_paid}}.
        # Written by the fiscal step alongside the rows/census/
        # credit; validate() + the tax recomputation check it
        # against sum rows.tax_paid per (company, day). Record-only;
        # no arithmetic change. Plain nested dicts, so the record
        # survives checkpoint save/load with the world graph
        # (TC13 record pattern).
        self.tax_fiscal_paid_by_company_day: Dict[int, Dict[str, float]] = {}
        # Voting v1 records phase (design §12): pure-records state
        # owned by GovernmentsWorld, exactly as bargaining state
        # already lives here. Records only: no step() hook, no
        # counting, no certification, no seating, no policy movement.
        # Policy still moves by faction influence only.
        self.voting = VotingRecords()
        # RED-TEAM AUDIT 2, F1: env-trigger skips, one per skipped
        # move, each {day, gov, policy, package_id, would_be,
        # current}. Read by the vault note; never a policy change
        # itself (skipped moves must not appear in policy_changes).
        self._policy_changed = False
        # Per-policy cooldowns (generalised _maybe_policy_change):
        # (gov_id, policy) -> day the policy may next change.
        self._policy_cooldown_until: Dict[Tuple[str, str], int] = {}
        # Bargaining state (D8 step 7): rounds, packages, log.
        self.bargaining_log: List[Dict] = []
        self.packages: List[PackageRecord] = []
        self._package_counter: int = 0
        # Unilateral-action grievance penalty by town (decays
        # BUR_UNILATERAL_GRIEVANCE_DECAY/day in step()).
        self.unilateral_penalty: Dict[str, float] = {}
        self._queues_reconciled: bool = False
        # Bargaining rounds: every 30 days per government, staggered
        # by government order so not every authority bargains the
        # same day (design §6 B1).
        self._next_round_day: Dict[str, int] = {
            gid: BUR_ROUND_DAYS + idx
            for idx, gid in enumerate(self.governments)}
        self.road_factor: Dict[str, float] = {
            cid: 1.0 for cid in self.registry.counties_in_order()}
        self.sheriff_factor: Dict[str, float] = {
            cid: 1.0 for cid in self.registry.counties_in_order()}
        # Factor BASES (from approvals / austerity); the effective
        # factors above are base x policy, refreshed in _fiscal_step
        # and after road approvals, so a policy change moves the
        # live factor without compounding daily.
        self.road_base: Dict[str, float] = {
            cid: 1.0 for cid in self.registry.counties_in_order()}
        self.sheriff_base: Dict[str, float] = {
            cid: 1.0 for cid in self.registry.counties_in_order()}
        self.state_service_factor: float = 1.0
        self.state_service_factor_by_country: Dict[str, float] = {
            cid: 1.0 for cid in self.registry.entries}
        self.grid_backing: float = 0.10  # unified world's line backing
        # Lane E fiscal trace (register 6317): fixed/subsidy/wage
        # debit rows (payee-absent uncredited named, wage shadow)
        # + fiscal-end treasury snapshots (floor breaches named).
        # _lane_e_off = parent form exact (no rows recorded).
        self._lane_e_off = False
        self.lane_e_rows: List[Dict] = []
        self.lane_e_snapshots: List[Dict] = []
        self.subsidy_active: bool = False
        self.subsidy_active_by_country: Dict[str, bool] = {
            cid: False for cid in self.registry.entries}
        # Permits decided so far, by id: construction permits are
        # CREATED pending and DECIDED days later, so tracking by
        # list length would miss every decision (the original bug
        # that kept the green faction's influence flat at 0.12).
        self._cw_permits_decided: set = set()
        self._routed_counter: int = 0

    # -- setup --------------------------------------------------------
    def _registry(self):
        """This world's registry, or a default one-entry registry
        for objects unpickled from pre-registry checkpoints (whose
        __init__ never ran the phase-2 code)."""
        reg = getattr(self, "registry", None)
        return reg if reg is not None else default_registry()

    def _lane_e_record(self, row: Dict) -> None:
        if getattr(self, "_lane_e_off", False):
            return
        rows = getattr(self, "lane_e_rows", None)
        if rows is None:
            rows = self.lane_e_rows = []
        rows.append(row)

    def lane_e_trace(self) -> Dict:
        rows = getattr(self, "lane_e_rows", []) or []
        snaps = getattr(self, "lane_e_snapshots", []) or []
        fixed = [r for r in rows if r["link"] == "fixed"]
        wage = [r for r in rows if r["link"] == "wage"]
        def fixed_ok(r):
            expect = r["nominal"] * (0.5 if r["austerity"] else 1.0)
            if r["level"] == "town":
                expect = r["nominal"]  # asymmetry filed, register 6317
            return (abs(r["amount"] - expect) <= 1e-6
                    and abs(r["amount"] - r["uncredited_named"]) <= 1e-6
                    and r["credited_shadow"] == 0.0
                    and r["payee"] == "absent_uncredited")
        def wage_ok(r):
            return (abs(r["amount"] - r["credited_shadow"]) <= 1e-6
                    and r["uncredited_named"] == 0.0
                    and r["payee"] == "households_shadow")
        def country_ok(r):
            if r["level"] != "country":
                return True
            return abs(r["amount"] - r["army_paid"] - r["grid_paid"]
                       - r["subsidy_paid"]) <= 1e-6
        by_level = {}
        for lvl in ("country", "state", "county", "town"):
            lr = [r for r in fixed if r["level"] == lvl]
            by_level[lvl] = {
                "rows": len(lr), "total": sum(r["amount"] for r in lr),
                "austerity_rows": sum(1 for r in lr if r["austerity"]),
                "neg_before_rows": sum(
                    1 for r in lr if r["treasury_before"] < 0)}
        gov_floor = {}
        for snap in snaps:
            g = gov_floor.setdefault(snap["gov"], {
                "level": snap["level"], "min": snap["treasury"],
                "neg_days": 0, "days": 0})
            g["min"] = min(g["min"], snap["treasury"])
            g["neg_days"] += 1 if snap["treasury"] < 0 else 0
            g["days"] += 1
        neg_before_govs = {r["gov"] for r in fixed
                           if r["treasury_before"] < 0}
        floor_ok = all(
            gov_floor[g]["min"] < 0
            for g in neg_before_govs if g in gov_floor)
        return {
            "fixed_rows": len(fixed),
            "fixed_total": sum(r["amount"] for r in fixed),
            "fixed_by_level": by_level,
            "subsidy_days": sum(1 for r in fixed
                                if r.get("subsidy_nominal", 0.0) > 0),
            "subsidy_paid": sum(r.get("subsidy_paid", 0.0) for r in fixed),
            "wage_rows": len(wage),
            "wage_total": sum(r["amount"] for r in wage),
            "uncredited_named_total": sum(
                r["uncredited_named"] for r in rows),
            "credited_shadow_total": sum(
                r["credited_shadow"] for r in rows),
            "gov_floor": gov_floor,
            "proved": bool(rows) and floor_ok and all(
                fixed_ok(r) and country_ok(r) for r in fixed)
            and all(wage_ok(r) for r in wage),
        }

    def _build_governments(self) -> None:
        # REGISTRY (D8 step 10, phase 2): one government set per
        # registry entry, in registry order. Every entry builds
        # from its own holder/weight fields, which its generator
        # must supply — a missing field refuses loudly rather
        # than mirroring another entry's holder into this country.
        for entry in self._registry().entries.values():
            self._build_entry_governments(entry)

    def _build_entry_governments(self, entry) -> None:
        def _holder(tup, what):
            if not tup or not tup[0]:
                raise ValueError(
                    f"country entry {entry.country_id!r} is missing "
                    f"its {what} holder; refusing to mirror the first entry")
            return OfficeHolder(tup[0], tup[1], tup[2], tup[3], tup[4])
        for cid in entry.county_towns:
            if cid not in entry.county_holders:
                raise ValueError(
                    f"country entry {entry.country_id!r} is missing "
                    f"a holder for county {cid!r}")
            if cid not in entry.county_safety:
                raise ValueError(
                    f"country entry {entry.country_id!r} is missing "
                    f"a safety weight for county {cid!r}")
        for town in entry.towns:
            if town not in entry.town_holders:
                raise ValueError(
                    f"country entry {entry.country_id!r} is missing "
                    f"a holder for town {town!r}")
            if town not in entry.town_weights:
                raise ValueError(
                    f"country entry {entry.country_id!r} is missing "
                    f"weights for town {town!r}")
        all_towns = entry.towns
        self.governments[entry.government_id] = Government(
            entry.government_id, f"Government of {entry.name}", "country",
            all_towns, _holder(entry.country_holder, "country"),
            entry.treasury_starts["country"],
            entry.treasury_starts["country"],
            tax_rate=entry.tax_rates["country"], economic_weight=0.75,
            safety_weight=0.60, political_weight=0.60,
            policies={"base_tax_rate": entry.tax_rates["country"],
                      "safety_standard_floor": 0.10,
                      "subsidy_threshold": 0.65,
                      "tariff_schedule": 0.0})
        self.governments[entry.state_id] = Government(
            entry.state_id, entry.state_name, "state", all_towns,
            _holder(entry.state_holder, "state"),
            entry.treasury_starts["state"],
            entry.treasury_starts["state"],
            tax_rate=entry.tax_rates["state"], economic_weight=0.70,
            safety_weight=0.60, political_weight=0.60,
            policies={"env_standard": GREEN_ENV_OLD, "building_code": 0.10})
        for cid, towns in entry.county_towns.items():
            self.governments[cid] = Government(
                cid, entry.county_names[cid], "county", tuple(towns),
                _holder(entry.county_holders[cid], "county"),
                entry.treasury_starts["county"],
                entry.treasury_starts["county"],
                tax_rate=entry.tax_rates["county"], economic_weight=0.70,
                safety_weight=entry.county_safety[cid],
                political_weight=0.60,
                policies={"road_policy": 1.0, "sheriff_policy": 1.0})
        for town in entry.towns:
            (eid, name, title, infl, appr) = entry.town_holders[town]
            (econ, safe) = entry.town_weights[town]
            self.governments[entry.town_government_id(town)] = Government(
                entry.town_government_id(town), f"{town} Town Council",
                "town", (town,),
                OfficeHolder(eid, name, title, infl, appr),
                entry.treasury_starts["town"],
                entry.treasury_starts["town"],
                tax_rate=entry.tax_rates["town"], economic_weight=econ,
                safety_weight=safe, political_weight=0.60,
                policies={"local_fee": 0.01})
    # -- routing ------------------------------------------------------
    def route_permit(self, towns: Tuple[str, ...], national: bool = False,
                     kind: str = "") -> Tuple[str, str]:
        """Return (routing level, government id) for a facility.

        Registry-scoped (D8 step 10, phase 2): a town set spanning
        two countries REFUSES (ValueError) instead of guessing a
        routing authority — the border core must attribute such a
        facility, this layer must not silently route it to the
        first entry. A national kind with towns routes to those
        towns' country; a national kind with NO towns keeps the
        legacy first-entry default (unattributed national
        applications predate the registry; the border core must
        attribute them).
        """
        reg = self._registry()
        towns = tuple(towns)
        if national or kind in ("national_grid", "army", "water_authority"):
            if towns:
                cids = {reg.country_of_town(t) for t in towns}
                cids.discard(None)
                if len(cids) > 1:
                    raise ValueError(
                        "route_permit refuses a national facility "
                        f"spanning countries: {towns}")
                if cids:
                    return "country", reg.entries[next(iter(cids))].government_id
            return "country", FIRST_ENTRY.government_id
        if len(towns) <= 1:
            town = towns[0] if towns else CAPITAL_TOWN
            return "town", f"town_{town.lower()}"
        cids = {reg.country_of_town(t) for t in towns}
        if len(cids) > 1:
            raise ValueError(
                f"route_permit refuses a facility spanning countries: {towns}")
        counties = {reg.town_county(t) for t in towns}
        if None in counties:
            raise ValueError(
                f"route_permit refuses unknown towns: {towns}")
        if len(counties) == 1:
            return "county", next(iter(counties))
        cid = next(iter(cids)) if cids else PRIMARY_COUNTRY_ID
        return "state", reg.entries[cid].state_id

    def _faction_support_opposition(self, app: RoutedPermit) -> Tuple[float, float]:
        support, opposition = 0.0, 0.0
        for fac in self.factions.values():
            if app.sector in fac["supported_sectors"]:
                support = min(0.30, support + fac["influence"] * 0.10)
            if fac["supports_workforce"] and app.workforce >= 20:
                support = min(0.30, support + fac["influence"] * 0.05)
            if fac["opposes_high_risk"] and app.risk >= 0.30:
                opposition = min(0.30, opposition + fac["influence"] * 0.10)
        return support, opposition

    def _gp_d_ledger(self):
        """HouseholdCashLedger reachable through the wrapping
        HouseholdCashWorld, or None. The F3 row for a GP-D debit is
        written on this ledger; with no wrapper in the chain there
        is no row to write, so the demand is not written either
        (demand + debit + F3 row are one atomic write)."""
        hcw = self.unified._find_outer_world("HouseholdCashWorld")
        if hcw is None:
            return None
        return getattr(hcw, "ledger", None)

    def _household_cash_ledger(self):
        """The single household-cash ledger for war declaration
        (GP9 prerequisite, register 6078-6080): owned by the
        HousingWorld in this stack, adopted by identity by any
        wrapping HouseholdCashWorld. Present bare and wired;
        resolver reads HousingWorld.families at call time.
        Pre-prerequisite pickle (housing without the attribute,
        wrapper holding the ledger): the wrapper ledger is
        attached to housing, single-ifying the resumed stack.
        No housing and no wrapper -> None, and declare_war
        fails loud. GP-D demand/sanction scope is unchanged:
        _gp_d_ledger above stays wrapper-gated."""
        housing = self.unified._find_outer_world("HousingWorld")
        hcw = self.unified._find_outer_world("HouseholdCashWorld")
        if housing is not None:
            ledger = getattr(housing, "ledger", None)
            if ledger is None:
                ledger = getattr(hcw, "ledger", None)
                if ledger is None:
                    from world_sim.household_cash import (
                        HouseholdCashLedger)
                    ledger = HouseholdCashLedger()
                housing.ledger = ledger
            ledger.attach_housing(housing)
            return ledger
        return getattr(hcw, "ledger", None)

    def _gp_d_debit(self, gov, country_id: str, amount: float, day: int,
                    ledger=None):
        """GP-D (Q2/Q4): debit amount from the sender country's
        treasury via add_spending AND record the F3 DebitRow on the
        mobilisation edge. Returns the row, or None when no debit
        was made (amount <= 0, or no ledger reachable). Bare
        add_spending alone is never the record -- the F3 row is
        required, and without it the caller writes nothing. town is
        the sender country identifier (scope marker, re-rule
        5187-5196: DebitRow.town is mandatory, mobilisation is
        country-level, no capital/seat field exists)."""
        if amount <= 0.0:
            return None
        if ledger is None:
            ledger = self._gp_d_ledger()
        if ledger is None:
            return None
        before = float(gov.treasury)
        gov.add_spending(amount)
        after = float(gov.treasury)
        return ledger.record_mobilisation_debit(
            day=day, town=str(country_id), kind="mobilisation",
            amount=float(amount), gov_id=gov.entity_id, gov_name=gov.name,
            treasury_before=before, treasury_after=after)

    def _gp_d_live_demand(self, dyad, start: int, day: int) -> bool:
        """A demand for dyad inside the trailing window [start, day]."""
        return any(d.dyad == dyad and start <= d.day <= day
                   for d in self.demands)

    def _gp_f_step_dyad(self, a, b, by_id, day, trade_value) -> None:
        """GP-F (GP14/Q3): one dyad's sanction step per stepped
        day. Impose: a live treaty whose trailing-7-day breach
        count is >= PEACE_VIOLATION_DAYS and no active sanction
        for the dyad -> the sender imposes a sanction (sender
        cost debited via _gp_d_debit, F3 row atomic with the
        record — no row, no record, mirroring the demand writer;
        target cost is the measured duty increase on the dyad's
        trailing-7-day trade, trade value x one tariff step).
        Lift: an active sanction whose breach count fell below
        the threshold lifts (no cost). One sanction per violation
        episode; a new episode imposes a new record. No live
        treaty -> no sanction (the compliance condition is the
        treaty; the breach detector runs earlier in the same
        step, so the violated clause is already in the terms)."""
        from world_sim.war import PEACE_VIOLATION_DAYS
        live_treaty = self.treaty_for(a, b)
        if live_treaty is None:
            return
        breach_days = self._gp_d_breach_days.get((a, b), [])
        broken = len(breach_days)
        active = [s for s in self.sanctions
                  if s.dyad == (a, b) and s.status == "active"]
        if broken >= PEACE_VIOLATION_DAYS and not active:
            gov_a = self.governments.get(by_id[a].government_id)
            gov_b = self.governments.get(by_id[b].government_id)
            if gov_a is None or gov_b is None:
                return
            if float(gov_a.staff) <= 0.0:
                return
            if "tariff_up" in live_treaty.terms:
                clause = "tariff_up"
            elif "permit_denied" in live_treaty.terms:
                clause = "permit_denied"
            else:
                return  # no violation recorded yet: no sanction
            from world_sim.border_core import TARIFF_STEP
            from world_sim.war import (DECLARATION_FIRST_MONTH_DAYS,
                                       PEACE_VIOLATION_DAYS)
            amount = (float(gov_a.staff) * GP_D_MOBILISATION_RATE
                      * DECLARATION_FIRST_MONTH_DAYS)
            row = self._gp_d_debit(gov_a, a, amount, day)
            if row is None:
                return
            target_cost = round(float(trade_value) * TARIFF_STEP, 2)
            self._gp_f_sanction_seq += 1
            record = DyadicSanctionRecord(
                dyad=(a, b), day=day, sender_cost=float(amount),
                target_cost=target_cost,
                terms=dict(live_treaty.terms),
                compliance_condition=clause, broken_days=int(broken),
                status="active",
                sender_actor=a,
                content_id=(f"sanction:{day}:{a}:{b}:"
                            f"{self._gp_f_sanction_seq}"),
                provenance=f"GovernmentsWorld:{a}:{day}",
                sender_person=self._country_holder_person(a))
            self.sanctions.append(record)
            self._record_leader_contact(
                "sanction_impose", a, b, day)
        elif broken < PEACE_VIOLATION_DAYS and active:
            for s in active:
                s.status = "lifted"
                s.day_lifted = day
                self._record_leader_contact(
                    "sanction_lift", a, b, day)

    def _step_posture_and_treaties(self) -> None:
        """GP-A: one PostureRecord row per ordered dyad per stepped day
        (GP1) + the treaty writer (GP2, re-set trigger 4858-4868 Q2).

        Runs after _decide_routed, so a permit decision on day d
        reads the day-(d-1) posture row; the tension read is the
        latest BorderCoreWorld level (previous day's write on the
        first days, same-day thereafter — GovernmentsWorld steps
        before BorderCoreWorld._step_tension each day). Returns early
        with no rows on the canonical runner (one registry entry)
        and when no BorderCoreWorld is reachable, so the canonical
        md5 cannot move through this path. Trade is RECORDED as a
        diagnostic (stake / trade_share), never a trigger leg.
        """
        border = self.unified._find_outer_world("BorderCoreWorld")
        if border is None:
            return
        entries = self._registry().entries_in_order()
        cids = [e.country_id for e in entries]
        if len(cids) < 2:
            return
        by_id = {e.country_id: e for e in entries}
        day = self.day
        # GP-D cross-module reads, lazy (war.py / media.py import
        # lazily to avoid a module cycle; cf. _step_war).
        from world_sim.media import NewsSignal
        from world_sim.war import (
            DECLARATION_FIRST_MONTH_DAYS, PEACE_VIOLATION_DAYS,
            record_peace_violation)
        start = day - 7 + 1  # trailing 7-day window, same as tension
        for a in cids:
            for b in cids:
                if a == b:
                    continue
                dyad = (a, b)
                gov_a = self.governments.get(by_id[a].government_id)
                gov_b = self.governments.get(by_id[b].government_id)
                if gov_a is None or gov_b is None:
                    continue
                econ_a = float(gov_a.treasury)
                econ_b = float(gov_b.treasury)
                total = econ_a + econ_b
                p = (econ_a / total) if total > 0 else 0.5
                p = min(1.0, max(0.0, p))
                tension = float(border._tension_level(a, b))
                rates = [v for (imp_c, _g), v in border.tariffs.items()
                         if imp_c == b]
                tariff_mean = (sum(rates) / len(rates)) if rates else 0.0
                trade_value = 0.0
                trade_total = 0.0
                for s in border.settlements:
                    if s.get("day", 0) < start or s.get("day", 0) > day:
                        continue
                    v = float(s.get("value_dollars", 0.0))
                    trade_total += v
                    if s.get("direction") == dyad:
                        trade_value += v
                trade_share = (trade_value / trade_total) if trade_total > 0 else 0.0
                c = min(1.0, max(0.0, 0.5 * tension + 0.25 * tariff_mean
                                  + 0.25 * trade_share))
                self.posture_records.append(PostureRecord(
                    dyad=dyad, day=day, stake=round(trade_value, 2),
                    p=round(p, 6), c=round(c, 6),
                    discount_factor=GP_A_DISCOUNT_FACTOR))
                # Re-set treaty trigger: tension + posture ONLY.
                # Leaders R1 (6106 Q5): pair_term(a->b) adjusts
                # the trigger leg only; demand leg below and
                # tension_at_formation stay raw tension; the
                # bargain propose gate inherits this trigger var
                # with no second term.
                tension_adj = tension + \
                    self._leader_pair_term_countries(a, b)
                trigger = (
                    tension_adj > GP_A_TREATY_TENSION_T
                    and GP_A_POSTURE_P_RANGE[0] <= p
                    <= GP_A_POSTURE_P_RANGE[1]
                    and GP_A_POSTURE_C_RANGE[0] <= c
                    <= GP_A_POSTURE_C_RANGE[1])
                live_treaty = self.treaty_for(a, b)
                if trigger and live_treaty is None \
                        and not self._gp_d_live_demand(dyad, start, day):
                    # GP-D (Q1a): a demand inside the trailing window
                    # blocks accord formation for the dyad.
                    self.treaties.append(TreatyRecord(
                        parties=dyad, kind="accord",
                        terms={"stake_share": round(p, 6),
                               "side_payment": 0.0},
                        formed_day=day,
                        tension_at_formation=round(tension, 6),
                        p_at_formation=round(p, 6),
                        c_at_formation=round(c, 6)))
                    # GP-F (GP19/Q4): treaty formation writes the
                    # initial per-dyad reputation for (a, b) — b's
                    # standing as seen by a starts at b's live
                    # single-authority reputation (a live figure,
                    # not a tuned constant).
                    self.write_dyad_reputation(
                        a, b, float(gov_b.reputation), day, "formation")
                elif trigger and live_treaty is not None \
                        and live_treaty.kind == "accord" \
                        and live_treaty.formed_day < day:
                    # GP-D (Q3): the filed trigger re-fires on a dyad
                    # holding a live accord -- the accord upgrades in
                    # place to an alliance (one record per ordered
                    # dyad, ever). Terms stay the live dict.
                    live_treaty.kind = "alliance"
                    live_treaty.alliance_day = day
                    self._record_leader_contact(
                        "upgrade", a, b, day)
                # GP-D (Q1/Q2): demand writer. One demand per ordered
                # dyad, ever; fires when the filed tension threshold
                # holds and the sender has staff to mobilise. The
                # debit + F3 row come first -- no record without them.
                if tension > GP_A_TREATY_TENSION_T \
                        and not any(d.dyad == dyad for d in self.demands) \
                        and float(gov_a.staff) > 0.0:
                    amount = (float(gov_a.staff)
                              * GP_D_MOBILISATION_RATE
                              * DECLARATION_FIRST_MONTH_DAYS)
                    row = self._gp_d_debit(gov_a, a, amount, day)
                    if row is not None:
                        self._demand_seq += 1
                        demand = DemandRecord(
                            dyad=dyad, day=day, sender=a, public=True,
                            mobilisation_cost=float(amount),
                            sender_actor=a,
                            content_id=(
                                f"demand:{day}:{a}:{b}:{self._demand_seq}"),
                            provenance=f"GovernmentsWorld:{a}:{day}",
                            sender_person=
                            self._country_holder_person(a))
                        self.demands.append(demand)
                        self._record_leader_contact(
                            "demand", a, b, day)
                        # GP-D (Q1b): public demands file an
                        # attributed NewsSignal, consumed by
                        # _step_tension as grievance. No MediaWorld
                        # on the standalone harness: the leg is
                        # skipped there, the demand still stands.
                        media = self.unified._find_outer_world(
                            "MediaWorld")
                        if media is not None and by_id[a].towns \
                                and by_id[b].towns:
                            try:
                                delay = media.fam.comm.delay_days.get(
                                    by_id[a].towns[0], 1)
                            except Exception:
                                delay = 1
                            media._queue_news(NewsSignal(
                                day_sent=day, day_delivered=day + delay,
                                from_town=by_id[a].towns[0],
                                to_town=by_id[b].towns[0],
                                grievance=tension))
                # GP-D (Q5/Q6): breach detector. One broken day per
                # trailing-window day on which the counterparty (b)
                # raised a tariff on the dyad or denied a permit for
                # a's goods into b -- the two behaviours _step_tension
                # already measures. At broken_days >= 7 the violation
                # is written via record_peace_violation and the
                # violator's reputation is cut in the same step. One
                # violation + one cut per treaty. Tariff moves land a
                # day late (written after the gov step), so the window
                # scan reads the raw lists, not the day.
                live_treaty = self.treaty_for(a, b)
                if live_treaty is not None:
                    tariff_days = set()
                    deny_days = set()
                    for m in border.tariff_moves:
                        if start <= m.get("day", 0) <= day \
                                and m.get("country") == b \
                                and m.get("direction") == "up" \
                                and not m.get("sanction"):
                            # GP-F (GP14/Q2): a sanction-forced
                            # tariff rise is the response to a
                            # breach, not a breach — it must not
                            # count as a fresh breach (no
                            # escalation spiral).
                            tariff_days.add(int(m["day"]))
                    for permit in border.permits.values():
                        if start <= permit.last_scored_day <= day \
                                and permit.imp_country == b \
                                and border._country_of_town(
                                    permit.exporter_town) == a \
                                and permit.decision == "denied":
                            deny_days.add(int(permit.last_scored_day))
                    breach_days = tariff_days | deny_days
                    self._gp_d_breach_days[dyad] = sorted(breach_days)
                    broken = len(breach_days)
                    treaty_key = (f"{live_treaty.parties[0]}:"
                                  f"{live_treaty.parties[1]}:"
                                  f"{live_treaty.formed_day}")
                    if broken >= PEACE_VIOLATION_DAYS \
                            and treaty_key not in \
                            self._gp_d_violated_treaties:
                        sec = self.unified._find_outer_world(
                            "SecurityForcesWorld")
                        layer = (sec.war_layer if sec is not None
                                 else None)
                        if layer is not None:
                            clause = ("tariff_up" if len(tariff_days)
                                      >= len(deny_days)
                                      else "permit_denied")
                            record_peace_violation(
                                layer, treaty_key, clause, broken, False)
                            live_treaty.terms[clause] = float(broken)
                            rep_before = float(gov_b.reputation)
                            gov_b.reputation = max(
                                0.30, rep_before
                                - GP_D_VIOLATION_REPUTATION_DECREMENT)
                            # GP-F (GP19/Q4/Q7): the violation cut
                            # lands on the (a, b) dyad record too —
                            # b's standing as seen by a falls by the
                            # filed decrement (the single-authority
                            # cut above is kept: the GP-D settling
                            # tests assert it). The register :1306
                            # flag discharges here: the dyad record
                            # now carries the violation.
                            cur = self.dyad_reputation_for(a, b)
                            base = (cur.value if cur is not None
                                    else rep_before)
                            self.write_dyad_reputation(
                                a, b, max(
                                    0.30, base
                                    - GP_D_VIOLATION_REPUTATION_DECREMENT),
                                day, "violation")
                            self._gp_d_violated_treaties.add(treaty_key)
                # GP-E (Q4/Q1/Q6): trajectory row, bargain offer
                # propose/resolve, war initiation -- one call per
                # ordered dyad per stepped day.
                self._gp_e_step_dyad(a, b, by_id, day, tension, p, c,
                                     trade_value, trigger)
                # GP-F (GP14): sanction impose/lift -- one call per
                # ordered dyad per stepped day.
                self._gp_f_step_dyad(a, b, by_id, day, trade_value)

    def _gp_e_force_power(self, sec, layer, country):
        """GP-E (Q4): a country's mean force effectiveness and
        mean morale (1.0 each when it fields no forces)."""
        forces = [f for f in getattr(sec, "forces", {}).values()
                  if self._registry().country_of_town(f.town) == country]
        if not forces:
            return 1.0, 1.0
        eff = sum(float(f.effectiveness()) for f in forces) / len(forces)
        morale = sum(layer.morale_of(f.force_id) for f in forces) / len(forces)
        return eff, morale

    def _gp5r_graph(self):
        """GP5-r graph, lazy-created for unpickled pre-GP5-r worlds."""
        graph = getattr(self, "information_graph", None)
        if graph is None:
            from world_sim.core.graphs import InformationGraph
            graph = InformationGraph()
            self.information_graph = graph
            self._gp5r_seen_signal_ids = set()
            self._gp5r_signal_cursor = 0
            self._gp5r_media = None
            self._gp5r_counts = {
                "consumed": 0, "updated": 0, "skipped": 0,
                "seeds": 0, "type_writes": 0}
        return graph

    def _gp5r_seed(self, observer, target, day) -> None:
        from world_sim.agents.memory import seed_private_type_prior
        if seed_private_type_prior(self._gp5r_graph(), observer,
                                   target, day):
            self._gp5r_counts["seeds"] += 1

    def _gp5r_consume_signals(self, day) -> None:
        """GP5-r evidence: delivered faction-kind DelayedSignals,
        read-only via media.fam.comm.signals_delivered (precedent
        delay_days read in the demand writer). Sender = counterpart
        (signal.sender_actor), observer = country of to_town.
        Each content_id consumed once; consumed == updated +
        skipped exact. Media absent -> prior stands. The faction
        value is the global mean influence: climate evidence
        attributed to the sender, not a sender measurement; the
        actor can be wrong. Price/radical kinds never consumed."""
        # MediaWorld resolved once and cached (the outer-world
        # walk is graph-wide; per-dyad-day resolution would tax
        # every stepped day). Absent media retries next day.
        media = getattr(self, "_gp5r_media", None)
        if media is None:
            media = self.unified._find_outer_world("MediaWorld")
            if media is None:
                return
            self._gp5r_media = media
        try:
            signals = media.fam.comm.signals_delivered
        except Exception:
            return
        from world_sim.agents.memory import update_private_type_prior
        graph = self._gp5r_graph()
        reg = self._registry()
        cids = {e.country_id for e in reg.entries_in_order()}
        # signals_delivered is append-only; scan only past the
        # cursor (seen-set still guards duplicates exact).
        cursor = getattr(self, "_gp5r_signal_cursor", 0)
        if cursor > len(signals):
            cursor = 0
        fresh = list(signals[cursor:])
        self._gp5r_signal_cursor = len(signals)
        for signal in fresh:
            content_id = getattr(signal, "content_id", None)
            if content_id in self._gp5r_seen_signal_ids:
                continue
            self._gp5r_seen_signal_ids.add(content_id)
            self._gp5r_counts["consumed"] += 1
            observer = reg.country_of_town(
                getattr(signal, "to_town", None))
            target = getattr(signal, "sender_actor", None)
            if (getattr(signal, "kind", None) != "faction"
                    or observer not in cids or target not in cids
                    or observer == target):
                self._gp5r_counts["skipped"] += 1
                continue
            self._gp5r_seed(observer, target, day)
            update_private_type_prior(
                graph, observer, target, signal.value,
                signal.provenance, day)
            self._gp5r_counts["updated"] += 1

    def _gp_e_step_dyad(self, a, b, by_id, day, tension, p, c,
                        trade_value, trigger) -> None:
        """GP-E (Q4/Q1/Q6): one dyad's bargaining step per stepped
        day. (1) Trajectory: one projected-power row per ordered
        dyad (Q4). (2) Offer resolve: a pending propose due today
        accepts or rejects (Q1). (3) Offer propose: the filed
        treaty trigger re-firing on a live treaty proposes terms
        (Q1). (4) Initiation: war payoff beating the best believed
        deal by the filed margin declares war (Q6). No WarLayer
        yet (no _step_war has run) means no trajectory, no offer,
        no initiation -- the step is a no-op that day."""
        sec = self.unified._find_outer_world("SecurityForcesWorld")
        layer = sec.war_layer if sec is not None else None
        if layer is None:
            return
        from world_sim.war import (
            LINE_TRAVELLED, combat_power, record_power_trajectory)
        dyad = (a, b)
        gov_a = self.governments.get(by_id[a].government_id)
        gov_b = self.governments.get(by_id[b].government_id)
        if gov_a is None or gov_b is None:
            return
        # (1) Trajectory (Q4): posture-implied projected power.
        eff_a, morale_a = self._gp_e_force_power(sec, layer, a)
        eff_b, morale_b = self._gp_e_force_power(sec, layer, b)
        projected_a = combat_power(eff_a, p, LINE_TRAVELLED, morale_a)
        projected_b = combat_power(eff_b, 1.0 - p, LINE_TRAVELLED,
                                   morale_b)
        total = projected_a + projected_b
        share_a = (projected_a / total) if total > 0 else 0.5
        record_power_trajectory(layer, dyad, day, projected_a,
                                projected_b, share_a, p, c)
        # GP5-r (register 6060-6062): private types both directions
        # (true projected shares; share_b = 1 - share_a), prior
        # seed a->b if absent, then consume delivered faction
        # signals so initiation below reads the posterior. Type
        # records stay in the graph's private store: excluded
        # from beliefs/packet, opponent-read forbidden.
        from world_sim.core.graphs import PrivateTypeRecord
        graph = self._gp5r_graph()
        graph.record_private_type(PrivateTypeRecord(
            actor_id=a, counterpart_id=b, value=share_a,
            day=float(day)))
        graph.record_private_type(PrivateTypeRecord(
            actor_id=b, counterpart_id=a, value=1.0 - share_a,
            day=float(day)))
        self._gp5r_counts["type_writes"] += 2
        self._gp5r_seed(a, b, day)
        self._gp5r_consume_signals(day)
        # (2) Offer resolve (Q1): a pending propose due today.
        for offer in list(self.offers):
            if offer.dyad != dyad or offer.kind != "propose":
                continue
            if offer.day_delivered != day:
                continue
            self._gp_e_resolve_offer(offer, layer, by_id, day)
        # (3) Offer propose (Q1): trigger re-firing on a live treaty.
        live_treaty = self.treaty_for(a, b)
        pending = any(
            o.dyad == dyad and o.kind == "propose"
            and day <= o.day_sent + GP_E_OFFER_WINDOW_DAYS
            for o in self.offers)
        if trigger and live_treaty is not None and not pending:
            self._gp_e_offer_seq += 1
            self.offers.append(BargainOffer(
                dyad=dyad, day_sent=day, day_delivered=day + 1,
                kind="propose", stake_share=round(p, 6),
                side_payment=round(
                    trade_value * GP_E_INITIATION_MARGIN, 2),
                sender_actor=a,
                content_id=(
                    f"bargain:{day}:{a}:{b}:{self._gp_e_offer_seq}"),
                provenance=f"GovernmentsWorld:{a}:{day}",
                sender_person=self._country_holder_person(a)))
            self._record_leader_contact("propose", a, b, day)
        # (4) Initiation (Q6): war payoff beats the best believed
        # deal by the filed margin.
        if dyad not in self._gp_e_initiated_dyads:
            self._gp_e_maybe_initiate(a, b, by_id, day, layer)

    def _gp_e_resolve_offer(self, offer, layer, by_id, day) -> None:
        """GP-E (Q1/Q2/Q7): resolve a pending propose due today.
        The recipient accepts when its war payoff does NOT beat
        the deal by the filed margin; otherwise it rejects.
        Accept writes the settlement terms into the live treaty
        and ends the fighting; reject leaves the engagement
        advancing."""
        from world_sim.war import terminate_civil_war
        a, b = offer.dyad
        # Recipient b's war payoff: latest projected share for (b, a).
        war_b = 0.5
        for row in reversed(layer.war_rounds.power_trajectories):
            if row.dyad == (b, a):
                war_b = row.share_a
                break
        # Recipient b's deal: its share of the division plus the
        # side payment as a share of the stake.
        stake = 0.0
        for row in reversed(self.posture_records):
            if row.dyad == (a, b) and row.day == offer.day_sent:
                stake = row.stake
                break
        deal_b = 1.0 - offer.stake_share
        if stake > 0:
            deal_b += offer.side_payment / stake
        # Leaders R2 (6106 Q5): reject iff war-deal clears the
        # margin plus pair_term(b->a), current holders at
        # resolve; contact lands after the kind mutation and
        # never feeds its own decision.
        if war_b - deal_b >= GP_E_INITIATION_MARGIN + \
                self._leader_pair_term_countries(b, a):
            offer.kind = "reject"
            self._record_leader_contact("reject", a, b, day)
            return
        offer.kind = "accept"
        self._record_leader_contact("accept", a, b, day)
        live_treaty = self.treaty_for(a, b)
        if live_treaty is not None:
            live_treaty.terms["stake_share"] = offer.stake_share
            live_treaty.terms["side_payment"] = offer.side_payment
        # End the fighting in both countries' towns (Q7).
        towns = set(by_id[a].towns) | set(by_id[b].towns)
        for eng in list(layer.engagements):
            if eng.status == "active" and eng.place in towns:
                layer.settle_engagement(eng, day)
        for cw in list(layer.war_rounds.civil_wars):
            if cw.country in (a, b) and cw.stage == "war":
                war_id = f"{cw.country}:{cw.insurgent_id}"
                terminate_civil_war(layer, cw, war_id=war_id)
                radical = layer.radicals.get(cw.insurgent_id)
                layer._gp_e_ceasefire_acts[war_id] = (
                    radical.acts if radical is not None else 0)

    def _gp_e_maybe_initiate(self, a, b, by_id, day, layer) -> None:
        """GP-E (Q6): declare war when a's expected war payoff
        beats its best believed deal by the filed margin. The
        deal is the live treaty's stake_share; with no accord
        the baseline is the projected future share (linear
        extrapolation over the trailing 7-day trajectory). One
        initiation per ordered dyad, ever."""
        from world_sim.war import declare_war
        dyad = (a, b)
        rows = [r for r in layer.war_rounds.power_trajectories
                if r.dyad == dyad]
        if not rows:
            return
        # GP5-r reader (register 6060-6062): once a's prior about b
        # has been updated (confidence above the 0.50 seed), war
        # value is a's believed own share, 1 - posterior(a->b).
        # Seed alone / no prior -> parent share_a byte-identical.
        # Deal side, margin, one-initiation-per-dyad unchanged.
        from world_sim.agents.memory import (
            PRIVATE_TYPE_ATTRIBUTE, PRIVATE_TYPE_COMPONENT,
            UNKNOWN_PROVENANCE_CONFIDENCE)
        prior = self._gp5r_graph().get_belief(
            a, b, PRIVATE_TYPE_COMPONENT, PRIVATE_TYPE_ATTRIBUTE)
        if prior is not None and float(prior.confidence) > \
                UNKNOWN_PROVENANCE_CONFIDENCE:
            war_value = 1.0 - float(prior.believed_value)
        else:
            war_value = rows[-1].share_a
        live_treaty = self.treaty_for(a, b)
        if live_treaty is not None:
            deal_value = float(live_treaty.terms.get("stake_share", 0.5))
        else:
            window = [r for r in rows if day - 6 <= r.day <= day]
            if len(window) >= 2:
                deal_value = window[-1].share_a + (
                    window[-1].share_a - window[0].share_a)
            else:
                deal_value = rows[-1].share_a
            deal_value = min(1.0, max(0.0, deal_value))
        # Leaders R3 (6106 Q5): declare iff war-deal clears the
        # margin plus pair_term(a->b); contact only after
        # declare_war returns and the initiated add lands.
        if war_value - deal_value < GP_E_INITIATION_MARGIN + \
                self._leader_pair_term_countries(a, b):
            return
        gov_a = self.governments.get(by_id[a].government_id)
        if gov_a is None:
            return
        declare_war(layer, a, f"war:{a}:{b}:{day}",
                    staff=float(gov_a.staff), scope="limited", day=day,
                    government=gov_a,
                    household_cash_ledger=self._household_cash_ledger(),
                    towns=list(by_id[a].towns))
        self._gp_e_initiated_dyads.add(dyad)
        self._record_leader_contact("initiation", a, b, day)

    def posture_for(self, a: str, b: str) -> Optional[PostureRecord]:
        """Latest PostureRecord for ordered dyad (a, b), or None."""
        for row in reversed(self.posture_records):
            if row.dyad == (a, b):
                return row
        return None

    def treaty_for(self, a: str, b: str) -> Optional[TreatyRecord]:
        """Latest live TreatyRecord for ordered dyad (a, b), or None."""
        for t in reversed(self.treaties):
            if t.parties == (a, b):
                return t
        return None

    def dyad_reputation_for(self, a: str,
                            b: str) -> Optional[DyadReputationRecord]:
        """Latest DyadReputationRecord for ordered dyad (a, b), or None."""
        for r in reversed(self.dyad_reputations):
            if r.dyad == (a, b):
                return r
        return None

    # -- people-first leaders (6105-6108) --------------------------
    def _leader_pairs_store(self) -> List[LeaderPairRecord]:
        store = getattr(self, "leader_pairs", None)
        if store is None:
            store = []
            self.leader_pairs = store
        return store

    def _leader_contacts_store(self) -> List[LeaderContactRecord]:
        store = getattr(self, "leader_contacts", None)
        if store is None:
            store = []
            self.leader_contacts = store
        return store

    def _country_holder_person(self, country_id) -> str:
        """6105 Q3: registry -> government_id -> country-level
        holder entity_id; any missing link returns "" and no
        person is ever invented."""
        entry = self._registry().entries.get(country_id)
        if entry is None:
            return ""
        gov = self.governments.get(entry.government_id)
        if gov is None or gov.level != "country":
            return ""
        pid = getattr(getattr(gov, "holder", None),
                      "entity_id", "")
        return pid if isinstance(pid, str) and pid else ""

    def leader_pair_for(self, pa: str, pb: str):
        for rec in self._leader_pairs_store():
            if rec.pair == (pa, pb):
                return rec
        return None

    def _leader_pair_term(self, pa: str, pb: str) -> float:
        """6106 Q5: clamp(0.10*((trust-0.50) + 0.5*friendship
        - 0.5*grudge - 0.5*rivalry), -0.05, +0.05); exactly 0.0
        at prior, for unknown/empty/self pairs, and when no
        pair record exists."""
        if not pa or not pb or pa == pb:
            return 0.0
        rec = self.leader_pair_for(pa, pb)
        if rec is None:
            return 0.0
        term = 0.10 * ((rec.trust - 0.50)
                       + 0.5 * rec.friendship
                       - 0.5 * rec.grudge
                       - 0.5 * rec.rivalry)
        return min(0.05, max(-0.05, term))

    def _leader_pair_term_countries(self, a: str, b: str) -> float:
        return self._leader_pair_term(
            self._country_holder_person(a),
            self._country_holder_person(b))

    def _record_leader_contact(self, kind: str, a: str, b: str,
                               day: int) -> None:
        """6105 Q1: apply the filed two-field table for one live
        diplomacy event on country dyad (a, b); one contact
        record per ordered-pair update, fields clamped [0, 1]
        after each update, unknown/self holders skipped with
        no pair and no record."""
        pa = self._country_holder_person(a)
        pb = self._country_holder_person(b)
        deltas = LEADER_CONTACT_DELTAS[kind]
        directions = []
        for direction, _field, _sign in deltas:
            if direction not in directions:
                directions.append(direction)
        pairs = self._leader_pairs_store()
        contacts = self._leader_contacts_store()
        for direction in directions:
            x, y = (pa, pb) if direction == "ab" else (pb, pa)
            if not x or not y or x == y:
                continue
            rec = self.leader_pair_for(x, y)
            if rec is None:
                rec = LeaderPairRecord(pair=(x, y),
                                       last_contact_day=day)
                pairs.append(rec)
            for d2, field_name, sign in deltas:
                if d2 != direction:
                    continue
                value = getattr(rec, field_name) + \
                    sign * LEADER_CONTACT_STEP
                setattr(rec, field_name,
                        min(1.0, max(0.0, value)))
            rec.last_contact_day = day
            contacts.append(LeaderContactRecord(
                seq=len(contacts), day=day, pair=(x, y),
                kind=kind, dyad=(a, b),
                provenance=f"GovernmentsWorld:{kind}:{a}:{b}:{day}"))

    def _decay_leader_pairs(self) -> None:
        """6106 Q4: unconditional daily decay toward prior, all
        pairs incl. ex-holders, iterated unrounded, no RNG."""
        for rec in self._leader_pairs_store():
            for field_name, prior in LEADER_PRIORS:
                value = getattr(rec, field_name)
                setattr(rec, field_name,
                        value + (prior - value) * LEADER_DECAY_RATE)

    def write_dyad_reputation(self, a: str, b: str, value: float,
                              day: int, event: str) -> DyadReputationRecord:
        """GP-F (GP19/Q4/Q7): set the per-dyad reputation for
        ordered dyad (a, b) — b's standing as seen by a — to
        value, creating the record if none exists. One record per
        ordered dyad, updated in place (TreatyRecord precedent).
        The caller computes the value from a filed constant or a
        live figure; this method records it."""
        rec = self.dyad_reputation_for(a, b)
        if rec is None:
            rec = DyadReputationRecord(dyad=(a, b), value=float(value),
                                       day=day, event=event)
            self.dyad_reputations.append(rec)
        else:
            rec.value = float(value)
            rec.day = day
            rec.event = event
        # Leaders hook (6105 Q2): formation / violation / honour /
        # abandon contacts land here only; explicit contact calls
        # for formation/violation are forbidden (double-count).
        if event in ("formation", "violation", "honour", "abandon"):
            self._record_leader_contact(event, a, b, day)
        return rec

    def score_routed(self, app: RoutedPermit, gov: Government, dyad: Optional[Tuple[str, str]] = None) -> Tuple[str, float, Dict[str, float]]:
        """Extension of the construction permit formula (see docstring)."""
        cw = self.unified.cw
        sector_wf = sum(e.workforce for e in cw.operations.values()
                        if e.town in app.towns and e.sector == app.sector)
        applicant_influence = min(1.0, sector_wf / 500.0)
        identity = 0.0
        for fac in cw.factions:
            if fac.town in app.towns and fac.sector != app.sector:
                identity = max(identity, fac.influence * 0.5)
        identity = min(0.50, identity)
        # REGISTRY (phase 2): the state env standard and country
        # safety floor come from the application's own country
        # (single-country by route_permit); empty town lists keep
        # the first-entry legacy. Reading first-entry policy for
        # a second-entry facility would be cross-country leakage.
        _entry = self._registry().entry_for_town(app.towns[0]) \
            if app.towns else None
        _state_id = _entry.state_id if _entry else STATE_ID
        _country_id = _entry.government_id if _entry else FIRST_ENTRY.government_id
        env = self.governments[_state_id].policies["env_standard"]
        # Policy connections (D8 step 7): the country safety floor
        # binds under the authority's safety weight (at today's
        # bands 0.10-0.30 vs weights >= 0.50 it never binds yet —
        # connected, not yet load-bearing, stated in the vault);
        # the state building code tightens the safety term for
        # Construction-sector facilities only. At default values
        # (floor 0.10, building_code 0.10) both terms are exactly
        # the old formula, so no baseline figure moves through
        # this path alone.
        safety_floor = self.governments[_country_id].policies.get(
            "safety_standard_floor", 0.10)
        effective_safety = max(gov.safety_weight, safety_floor) + env * 0.5
        building_adj = 0.0
        if app.sector == "Construction":
            building_adj = (self.governments[_state_id].policies.get(
                "building_code", 0.10) - 0.10) * 0.5
            effective_safety += building_adj
        economic = min(1.0, app.workforce / 50.0) * 0.5 + min(1.0, max(0.0, app.margin) / 10.0) * 0.5
        support, opposition = self._faction_support_opposition(app)
        net = max(-0.30, min(0.30, support - opposition))
        same_count = sum(1 for e in cw.operations.values()
                         if e.town in app.towns and e.sector == app.sector)
        saturation = -gov.precedent_fear * 0.05 if same_count >= 5 else 0.0
        holder_term = (gov.holder.influence - 0.5) * 0.20
        backing = 0.05 if (app.kind == "national_grid" and self.grid_backing > 0.10) else 0.0
        # GP-A (GP1/GP2): the live posture reader. A dyad is passed
        # only by cross-border callers (BorderCoreWorld._trader_permit);
        # domestic callers pass none and both terms are exactly 0.0.
        posture_term = 0.0
        treaty_term = 0.0
        if dyad is not None:
            row = self.posture_for(dyad[0], dyad[1])
            if row is not None:
                posture_term = (row.p - 0.5) * GP_A_POSTURE_SCORE_WEIGHT
            if self.treaty_for(dyad[0], dyad[1]) is not None:
                treaty_term = GP_A_TREATY_SCORE_BONUS
        # GP-F (GP19/Q7): for dyad callers the dyadic term REPLACES
        # the single-authority term (same 0.40 weight, same
        # thresholds); domestic callers (dyad is None) keep the
        # existing gov.reputation term. No dyad record yet (no
        # treaty formed) -> fall back to gov.reputation. Adding
        # both would double-count reputation.
        rep_for_score = float(gov.reputation)
        if dyad is not None:
            drec = self.dyad_reputation_for(dyad[0], dyad[1])
            if drec is not None:
                rep_for_score = float(drec.value)
        score = (0.50
                 + economic * gov.economic_weight * 0.30
                 - app.risk * effective_safety * 1.20
                 + applicant_influence * gov.political_weight * 0.40
                 - identity * gov.political_weight * 0.40
                 + (rep_for_score - 0.5) * 0.40
                 + net
                 + (gov.trust - 0.5) * 0.20
                 + saturation + holder_term + backing
                 + posture_term + treaty_term)
        score = max(0.0, min(1.0, score))
        breakdown = {
            "baseline": 0.50, "economic": round(economic * gov.economic_weight * 0.30, 3),
            "safety_risk": round(-app.risk * effective_safety * 1.20, 3),
            "applicant_influence": round(applicant_influence * gov.political_weight * 0.40, 3),
            "identity_distance": round(-identity * gov.political_weight * 0.40, 3),
            "reputation": round((rep_for_score - 0.5) * 0.40, 3),
            "net_interested": round(net, 3), "support": round(support, 3),
            "opposition": round(opposition, 3),
            "trust": round((gov.trust - 0.5) * 0.20, 3),
            "saturation": round(saturation, 3),
            "office_holder": round(holder_term, 3),
            "country_backing": round(backing, 3),
            "posture": round(posture_term, 3),
            "treaty": round(treaty_term, 3),
            "effective_safety": round(effective_safety, 3),
            "safety_floor": round(safety_floor, 3),
            "building_code_adj": round(building_adj, 3),
        }
        if score >= 0.70:
            decision = "approved"
        elif score >= 0.55:
            decision = "approved_with_conditions"
        elif score >= 0.40 and app.delay_count < 2:
            decision = "delayed"
        elif score >= 0.40:
            decision = "approved_with_conditions"
        else:
            decision = "denied"
        return decision, score, breakdown

    # -- routed permits ----------------------------------------------
    def _new_routed(self, facility: str, towns: Tuple[str, ...], kind: str,
                    output: str, sector: str, risk: float, workforce: float,
                    margin: float, national: bool = False) -> RoutedPermit:
        level, gid = self.route_permit(towns, national=national, kind=kind)
        gov = self.governments[gid]
        self._routed_counter += 1
        app = RoutedPermit(
            entity_id=f"routed_{self._routed_counter:03d}",
            facility=facility, towns=towns, kind=kind, output=output,
            sector=sector, risk=risk, workforce=workforce, margin=margin,
            national=national, submitted_day=self.day, review_days=3,
            decision_day=self.day + 3, routing_level=level,
            authority_id=gid, authority_name=gov.name)
        self.routed_permits.append(app)
        # Bureaucratic capacity: the permit ENTERS the authority's
        # queue; its decision day is the day the queue reaches it,
        # never earlier than the scheduled review day. The queue
        # item's eligibility is read live from decision_day, so a
        # delayed permit re-enqueued with a new decision_day waits
        # for that day, and a test that overrides decision_day is
        # honoured exactly as the old direct path honoured it.
        gov.queue.append(QueueItem("permit", BUR_PERMIT_COST, app,
                                   enqueued_day=self.day))
        gov.queue_enqueued += 1
        self.gov_events.append(GovEvent(
            self.day, "routed_permit_applied", facility,
            f"{facility} applied at {level} level to {gov.name} "
            f"({gov.holder.name}), towns {', '.join(towns)}, decision day {app.decision_day}"))
        return app

    def _generate_routed(self) -> None:
        if self.day not in ROUTED_DAYS:
            return
        self._new_routed(f"{TOWN_IRON} Workshop", (TOWN_IRON,), "town_facility",
                         "tools", "Tools", 0.05, 20.0, 2.8)
        self._new_routed(f"{COUNTY_IRON_NAME} Inter-town Road", (TOWN_IRON, TOWN_TIMBER),
                         "road", "transport", "Construction", 0.15, 40.0, 1.0)
        self._new_routed(f"{TOWN_IRON}-{TOWN_GRAIN} Power Line", (TOWN_IRON, TOWN_GRAIN),
                         "power_line", "energy", "Energy", 0.15, 30.0, 1.5)
        self._new_routed(f"{COUNTRY_NAME} National Grid Backbone", tuple(FIRST_ENTRY.towns),
                         "national_grid", "energy", "Energy", 0.20, 50.0, 2.0,
                         national=True)

    # -- bureaucratic capacity: queue processing ----------------------
    def _reconcile_queues(self) -> None:
        """Enqueue any decided-pending permit not in a queue.

        Covers pre-capacity checkpoints (whose permits predate the
        queue) and permits constructed directly in tests: a permit
        with status pending/delayed that no queue holds is enqueued
        at its authority with its live decision_day as eligibility.
        Runs once per world; later permits enqueue at creation.
        """
        if getattr(self, "_queues_reconciled", False):
            return
        self._queues_reconciled = True
        queued_ids = set()
        for gov in self.governments.values():
            for item in getattr(gov, "queue", []) or []:
                if item.kind == "permit":
                    queued_ids.add(id(item.ref))
        for app in self.routed_permits:
            if app.status in ("pending", "delayed") \
                    and id(app) not in queued_ids:
                gov = self.governments[app.authority_id]
                gov.queue.append(QueueItem("permit", BUR_PERMIT_COST, app,
                                           enqueued_day=self.day))
                gov.queue_enqueued += 1

    def _decide_routed(self) -> None:
        """Process every authority's queue (capacity-gated decisions).

        Strict FIFO within an authority, in government order. Work
        accumulates on the head item: each day's spare capacity
        reduces its cost_remaining, and it executes only when the
        remainder hits zero (a multi-day package takes several days
        at small capacity — it is never required to fit one day).
        A permit's decision fires only once its work is done AND
        its decision day has arrived; capacity delays a decision,
        it never changes its score (design §3.4). A package at the
        head whose entries are blocked (cooldown, or a live value
        moved since agreement) stays at the head, consumes no
        capacity, and stops that authority for the day — packages
        enact whole or not at all. Stagnated authorities process
        nothing (see _stagnation_check). Queue identity (validate):
        enqueued == executed + queued, per authority, no item lost
        or duplicated.
        """
        self._reconcile_queues()
        for gov in self.governments.values():
            if getattr(gov, "stagnated", False):
                self._stagnation_recovery(gov)
                continue
            self._stagnation_check(gov)
            if getattr(gov, "stagnated", False):
                continue
            remaining = gov.daily_capacity()
            while gov.queue and remaining > 0:
                item = gov.queue[0]
                if item.kind != "permit" \
                        and not self._package_enactable(gov, item.ref):
                    break
                rem = getattr(item, "cost_remaining", None)
                if rem is None:
                    rem = float(item.cost)
                    item.cost_remaining = rem
                work = min(remaining, rem)
                remaining -= work
                rem -= work
                item.cost_remaining = rem
                if rem > 0:
                    break
                if item.kind == "permit" \
                        and self.day < item.ref.decision_day:
                    # Review done, decision day not yet reached:
                    # wait at the head, consuming no more capacity.
                    break
                gov.queue.pop(0)
                gov.queue_executed += 1
                if item.kind == "permit":
                    self._decide_one(item.ref, gov)
                else:
                    self._enact_package(gov, item.ref)

    def _stagnation_check(self, gov: Government) -> None:
        """Courts-ported stagnation: backlog over 3x capacity, 10 days.

        Backlog is staff-days waiting; capacity is staff-days/day.
        On stagnation the authority's staff is released to the
        skilled pool (employed_skilled falls by exactly the hired
        headcount, per town), trust and reputation each fall 0.05
        once, and the authority processes nothing for
        BUR_STAGNATION_DURATION days. Recovery (see
        _stagnation_recovery) is time + treasury based: with zero
        processing while stagnated, a backlog can never fall on its
        own, so the design's literal "backlog falls below capacity"
        condition is unimplementable as written — this deviation is
        stated here and in the vault, not hidden.
        """
        cap = float(getattr(gov, "staff", 0.0)) * BUR_STAFF_DAYS_PER_STAFF
        cost = gov.queue_cost()
        if cost > BUR_STAGNATION_MULT * cap:
            gov.backlog_days_over = getattr(gov, "backlog_days_over", 0) + 1
        else:
            gov.backlog_days_over = 0
        if gov.backlog_days_over >= BUR_STAGNATION_DAYS \
                and not getattr(gov, "stagnated", False):
            self._release_staff(gov)
            gov.stagnated = True
            gov.stagnation_until = self.day + BUR_STAGNATION_DURATION
            gov.stagnation_count = getattr(gov, "stagnation_count", 0) + 1
            gov.trust = max(0.0, gov.trust - 0.05)
            gov.reputation = max(0.30, gov.reputation - 0.05)
            self.gov_events.append(GovEvent(
                self.day, "government_stagnant", gov.name,
                f"{gov.name} stagnated: backlog {cost:.1f} staff-days "
                f"over 3x capacity for {BUR_STAGNATION_DAYS} days; "
                f"staff released, trust and reputation -0.05"))

    def _stagnation_recovery(self, gov: Government) -> None:
        if self.day < getattr(gov, "stagnation_until", 0):
            return
        if gov.treasury >= 0:
            gov.stagnated = False
            gov.backlog_days_over = 0
            self.gov_events.append(GovEvent(
                self.day, "government_recovered", gov.name,
                f"{gov.name} recovers from stagnation (treasury "
                f"non-negative after {BUR_STAGNATION_DURATION} days); "
                f"hiring resumes toward target {gov.staff_target:.0f}"))
        else:
            gov.stagnation_until = self.day + BUR_STAGNATION_DURATION
            self.gov_events.append(GovEvent(
                self.day, "government_stagnation_extended", gov.name,
                f"{gov.name} stagnation extended 30 days: treasury "
                f"still negative (${gov.treasury:,.2f})"))

    def _decide_one(self, app: RoutedPermit, gov: Government) -> None:
        decision, score, breakdown = self.score_routed(app, gov)
        app.score, app.score_breakdown = score, breakdown
        app.support, app.opposition = breakdown["support"], breakdown["opposition"]
        if decision == "delayed":
            app.status = "delayed"
            app.delay_count += 1
            app.decision_day = self.day + 3
            # Re-review costs work: the delayed permit re-enters
            # the queue tail at full permit cost.
            gov.queue.append(QueueItem("permit", BUR_PERMIT_COST, app,
                                       enqueued_day=self.day))
            gov.queue_enqueued += 1
            self.gov_events.append(GovEvent(
                self.day, "routed_permit_delayed", app.facility,
                f"delayed at {app.routing_level} level ({gov.name}): score {score:.2f}"))
            return
        app.status = decision
        # D16/O5: a frozen government moves no trust at all — not
        # the approval bonus, not the denial dip (holder approval
        # and reputation still move; they are not trust). In
        # scarred recovery the approval bonus already exists, so
        # it applies, clamped at the scar cap so it cannot buy
        # the authority out of its own scar.
        frozen = trust_state(gov, self.day) == "frozen"
        if decision in ("approved", "approved_with_conditions"):
            gov.add_revenue(ROUTED_PERMIT_FEE)
            gov.holder.approval = min(1.0, gov.holder.approval + 0.01)
            if not frozen:
                cap = getattr(gov, "trust_scar_cap", None)
                new_trust = gov.trust + 0.01
                if cap is not None:
                    new_trust = min(cap, new_trust)
                gov.trust = min(1.0, new_trust)
            if app.kind == "road":
                for town in app.towns:
                    cid = self._registry().town_county(town)
                    self.road_base[cid] = min(1.2, self.road_base[cid] + 0.05)
                self._refresh_factors()
            if app.kind == "national_grid":
                self.grid_backing = min(0.30, self.grid_backing + 0.05)
                gov.add_spending(500.0)  # national infrastructure outlay
        else:
            gov.holder.approval = max(0.0, gov.holder.approval - 0.02)
            if not frozen:
                gov.trust = max(0.0, gov.trust - 0.02)
            gov.reputation = max(0.30, gov.reputation - 0.02)
            if app.risk >= 0.30:
                self.factions["faction_green"]["influence"] = min(
                    1.0, self.factions["faction_green"]["influence"] + 0.01)
        self.gov_events.append(GovEvent(
            self.day, f"routed_permit_{decision}", app.facility,
            f"decided at {app.routing_level} level by {gov.name} "
            f"({gov.holder.name}, influence {gov.holder.influence:.2f}, "
            f"approval {gov.holder.approval:.2f}): score {score:.2f}, "
            f"breakdown {breakdown}"))

    # -- factions / policy --------------------------------------------
    def _update_factions_from_cw_permits(self) -> None:
        cw = self.unified.cw
        for app in cw.permits:
            if app.status not in ("approved", "approved_with_conditions", "denied"):
                continue
            if app.entity_id in self._cw_permits_decided:
                continue
            self._cw_permits_decided.add(app.entity_id)
            # Risk for cw permits mirrors the construction formula.
            if app.kind == "generator":
                risk = {"coal": 0.30, "hydro": 0.15, "solar": 0.05,
                        "wind": 0.10, "gas": 0.20}.get(app.generator_type, 0.15)
            else:
                risk = 0.30 if app.output in ("metal", "fuel", "energy") or app.kind in ("mine", "energy") else 0.15 if app.output in ("tools", "housing_material", "furniture") else 0.05
            if app.status == "denied" and risk >= 0.30:
                self.factions["faction_green"]["influence"] = min(
                    1.0, self.factions["faction_green"]["influence"] + 0.01)
            if app.status in ("approved", "approved_with_conditions") and app.sector in (
                    "Metal", "Tools", "Energy", "Construction", "Timber", "Mine"):
                self.factions["faction_industrial"]["influence"] = min(
                    1.0, self.factions["faction_industrial"]["influence"] + 0.005)
            if app.status == "denied" and app.workforce >= 20:
                self.factions["faction_labour"]["influence"] = min(
                    1.0, self.factions["faction_labour"]["influence"] + 0.01)
        # Propagate to the construction world's primary factions, so
        # the unified permit scores themselves move with the same
        # influence dynamics in later days.
        for fac in cw.primary_factions:
            if fac.entity_id in self.factions:
                fac.influence = self.factions[fac.entity_id]["influence"]

    def _queued_package_id(self, gov: Government,
                           policy: str) -> Optional[str]:
        """Package id if `policy` sits in a queued package or
        unilateral item at `gov`, else None. Mirrors the exclusion
        scan in _round_entries (same kinds, same entry shape) so
        the trigger and the rounds agree on what counts as queued.
        getattr fallbacks cover pre-bargaining checkpoints, whose
        queue items carry no package records.
        """
        for item in getattr(gov, "queue", []) or []:
            if item.kind in ("package", "unilateral"):
                for e in getattr(item.ref, "entries", []) or []:
                    if e.get("kind") == "policy" \
                            and e.get("policy") == policy:
                        pid = getattr(item.ref, "package_id", None)
                        return pid if pid is not None \
                            else "unknown-package"
        return None

    def _maybe_policy_change(self) -> None:
        # ECONOMIC INTEGRITY: repeatable with cooldown + hysteresis.
        # Generalised (D8 step 7): the cooldown is now per policy,
        # shared with bargaining enactments, so a policy moved by a
        # package cannot also move by trigger within 90 days. The
        # env_standard trigger itself is UNCHANGED — same thresholds,
        # same bands, same reference-score record — so when no
        # package is agreed, env behaviour is byte-identical to the
        # pre-bargaining run. RED-TEAM AUDIT 2, F1 adds exactly one
        # guard below: a trigger move that would hit a policy in a
        # queued package is skipped and logged, mirroring
        # _round_entries (see the guard comment at the skip).
        # _policy_changed is kept as a "has ever
        # changed" flag only; it no longer gates further changes.
        # The gate itself reads the per-policy
        # dict (the old global gate would block a county policy
        # because the state env policy moved, which is wrong once
        # policies are per-government).
        if self.day < self._policy_cooldown_until.get(
                (STATE_ID, "env_standard"), 0):
            return
        green = self.factions["faction_green"]["influence"]
        state = self.governments[STATE_ID]
        old = state.policies["env_standard"]
        new = None
        trigger = ""
        if green >= GREEN_THRESHOLD:
            if old < GREEN_ENV_NEW:
                new, trigger = GREEN_ENV_NEW, f"{self.factions['faction_green']['name']} influence {green:.2f} >= {GREEN_THRESHOLD}"
            elif green >= GREEN_TIGHTEN_HIGH and old < GREEN_ENV_MAX:
                new, trigger = GREEN_ENV_MAX, f"{self.factions['faction_green']['name']} influence {green:.2f} >= {GREEN_TIGHTEN_HIGH}"
        elif green < GREEN_LOOSEN_LOW:
            if old > GREEN_ENV_NEW:
                new, trigger = GREEN_ENV_NEW, f"{self.factions['faction_green']['name']} influence {green:.2f} < {GREEN_LOOSEN_LOW}"
            elif old > GREEN_ENV_OLD:
                new, trigger = GREEN_ENV_OLD, f"{self.factions['faction_green']['name']} influence {green:.2f} < {GREEN_LOOSEN_LOW}"
        if new is None or new == old:
            return
        # RED-TEAM AUDIT 2, F1: the env trigger is a second writer
        # on queued packages. _round_entries already excludes
        # queued policies from bargaining rounds; the trigger must
        # mirror that exclusion, or a trigger move while a state
        # package containing env_standard is queued head-blocks
        # the package for at least 90 days (fresh cooldown) plus
        # until env returns to exactly the agreed old value,
        # starving every state permit behind it in FIFO and
        # enacting a stale deal on clearance. So: skip the move,
        # log it, leave the package untouched. The trigger may
        # fire for this policy again once it is no longer queued.
        # (Alternatives — packages dropping stale entries, trigger
        # moves queued behind packages — are tabled for tribunal
        # override, not implemented here.)
        queued_pid = self._queued_package_id(state, "env_standard")
        if queued_pid is not None:
            self.gov_events.append(GovEvent(
                self.day, "trigger_skipped_queued", state.name,
                f"env_standard trigger skipped: env_standard in "
                f"queued package {queued_pid} at {state.name} "
                f"(would move {old} -> {new}); package entry "
                f"untouched"))
            return
        self._apply_policy_change(state, "env_standard", new, trigger, None)

    def _apply_policy_change(self, gov: Government, policy: str, new: float,
                             trigger: str, package_id: Optional[str]) -> None:
        """Enact one policy entry: value, cooldown, vault record, event.

        For env_standard the reference high-risk score before/after
        is computed exactly as the old trigger path computed it. For
        other policies the record carries the policy-table effect
        text instead (no reference score exists for a dial that
        steers treasuries or factors, and inventing one would be a
        false precision). package_id is None for trigger and
        unilateral-adjacent changes, else the package's id, so a
        package is auditable as one deal.
        """
        old = gov.policies[policy]
        ref_before = ref_after = None
        if policy == "env_standard":
            ref = RoutedPermit("ref", "Reference High-risk Site", (TOWN_IRON,),
                               "town_facility", "metal", "Metal", 0.30, 25.0, 2.6,
                               submitted_day=self.day, decision_day=self.day)
            _, ref_before, _ = self.score_routed(
                ref, self.governments[f"town_{TOWN_IRON.lower()}"])
        gov.policies[policy] = new
        if policy == "env_standard":
            ref = RoutedPermit("ref", "Reference High-risk Site", (TOWN_IRON,),
                               "town_facility", "metal", "Metal", 0.30, 25.0, 2.6,
                               submitted_day=self.day, decision_day=self.day)
            _, ref_after, _ = self.score_routed(
                ref, self.governments[f"town_{TOWN_IRON.lower()}"])
        self._policy_changed = True
        self._policy_cooldown_until[(gov.entity_id, policy)] = (
            self.day + POLICY_COOLDOWN_DAYS)
        change = {"day": self.day, "trigger": trigger,
                  "policy": f"{gov.level} {policy}", "old": old, "new": new,
                  "package_id": package_id,
                  "effect": _POLICY_EFFECTS.get(policy, "policy dial moved")}
        if ref_before is not None:
            change["reference_score_before"] = round(ref_before, 3)
            change["reference_score_after"] = round(ref_after, 3)
        self.policy_changes.append(change)
        self.gov_events.append(GovEvent(
            self.day, "policy_change", f"{gov.name} {policy}",
            f"{trigger}: {policy} {old} -> {new}"
            + (f" (package {package_id})" if package_id else "")
            + (f"; reference high-risk score {ref_before:.3f} -> "
               f"{ref_after:.3f}" if ref_before is not None else "")))

    # -- bargaining -------------------------------------------------------
    def _policy_signal(self, gov: Government, policy: str) -> float:
        """Candidate signal for one policy at one government (vault).

        Signals are diagnostic, not gates: every in-band step is a
        candidate regardless of its signal. Signals that live in
        another layer (sheriff case volume lives in courts) are
        reported as proxies and labelled so in the vault, never
        faked from an unrelated count.
        """
        if policy == "env_standard":
            return round(self.factions["faction_green"]["influence"], 4)
        if policy == "building_code":
            return float(sum(
                1 for p in self.routed_permits
                if p.sector == "Construction"
                and p.status in ("denied", "delayed")
                and p.submitted_day >= self.day - 30))
        if policy == "safety_standard_floor":
            return float(sum(
                1 for p in self.routed_permits
                if p.risk >= 0.30 and p.status in ("denied", "delayed")
                and p.submitted_day >= self.day - 30))
        if policy == "road_policy":
            return round(getattr(self, "road_base", {}).get(
                COUNTY_IRON_ID if gov.entity_id == COUNTY_IRON_ID
                else COUNTY_GRAIN_ID, 1.0), 4) \
                if gov.level == "county" else 0.0
        if policy == "sheriff_policy":
            # PROXY, labelled: case volume lives in the courts layer,
            # which this layer cannot see; county grievance is the
            # visible demand-side signal for patrol pressure.
            return round(self.county_grievance(gov.entity_id), 4) \
                if gov.level == "county" else 0.0
        if policy == "base_tax_rate":
            return round(gov.treasury, 2)
        if policy == "local_fee":
            return round(gov.treasury, 2)
        if policy == "subsidy_threshold":
            return round(self.country_grievance(), 4)
        if policy == "staff_target":
            return round(gov.queue_cost(), 2)
        return 0.0

    def _staff_alignment(self, gov: Government) -> Dict[str, float]:
        """Dynamic staff-target alignment: share of queued-permit
        workforce in each faction's supported sectors. A faction
        with pending permits in its sectors wants faster decisions
        (+ share); with an empty queue every faction's staff stance
        is 0 and staff cannot join a package that round. This is
        derived from queue state, not a table entry.
        """
        queued = [item.ref for item in getattr(gov, "queue", []) or []
                  if item.kind == "permit"]
        total_wf = sum(float(getattr(p, "workforce", 0.0)) for p in queued)
        if total_wf <= 0:
            return {}
        out: Dict[str, float] = {}
        for fid, fac in self.factions.items():
            share = sum(float(getattr(p, "workforce", 0.0)) for p in queued
                        if p.sector in fac["supported_sectors"]) / total_wf
            if share > 0:
                out[fid] = round(share, 6)
        return out

    def _round_entries(self, gov: Government) -> List[Dict]:
        """Candidate entries for one bargaining round at one government.

        One step inside the policy's band per direction, per policy
        (cooldown-expired, not already in a queued package, tariff
        slot excluded), plus staff-target steps. Stance for faction f
        on entry e = influence_f x alignment_f(e) x |delta| x
        grievance multiplier (safety/employment policies only).
        Entries are sorted by (policy, new) so pair scanning is
        deterministic and hash-seed independent.
        """
        entries: List[Dict] = []
        queued_policies = set()
        for item in getattr(gov, "queue", []) or []:
            if item.kind in ("package", "unilateral"):
                for e in item.ref.entries:
                    if e["kind"] == "policy":
                        queued_policies.add(e["policy"])
        mean_griev = 0.0
        if gov.towns:
            mean_griev = sum(self.town_grievance(t) for t in gov.towns) \
                / len(gov.towns)
        for policy in sorted(gov.policies):
            if policy == "tariff_schedule":
                continue
            if policy not in POLICY_BANDS or policy in queued_policies:
                continue
            if self.day < self._policy_cooldown_until.get(
                    (gov.entity_id, policy), 0):
                continue
            old = gov.policies[policy]
            bands = POLICY_BANDS[policy]
            if old not in bands:
                # Off-band values (e.g. a test fixture) cannot step
                # adjacently; skip rather than crash on index().
                continue
            for new in (b for b in bands if b != old):
                # Only ADJACENT band steps are candidates: a package
                # moves a dial one step, never jumps the whole band.
                if bands.index(new) not in (bands.index(old) - 1,
                                            bands.index(old) + 1):
                    continue
                direction = 1 if new > old else -1
                mult = (1.0 + 0.5 * mean_griev) \
                    if policy in BUR_GRIEVANCE_WEIGHTED_POLICIES else 1.0
                stances = {}
                for fid, fac in self.factions.items():
                    align = POLICY_ALIGNMENT.get(policy, {}).get(fid, 0)
                    if align:
                        stances[fid] = round(
                            fac["influence"] * align * direction
                            * abs(new - old) * mult, 6)
                entries.append({"kind": "policy", "policy": policy,
                                "old": old, "new": new,
                                "stances": stances,
                                "signal": self._policy_signal(gov, policy)})
        # Staff target: steps of 1, no upper cap (design §6 C2: no cap
        # beyond the skilled pool and the wage bill). Stance scaled
        # by BUR_STAFF_STANCE_SCALE (see the constant's comment).
        staff_align = self._staff_alignment(gov)
        for new_target in (gov.staff_target - 1.0, gov.staff_target + 1.0):
            if new_target < 0:
                continue
            direction = 1 if new_target > gov.staff_target else -1
            stances = {fid: round(self.factions[fid]["influence"] * share
                                  * direction * BUR_STAFF_STANCE_SCALE, 6)
                       for fid, share in staff_align.items()}
            entries.append({"kind": "staff", "policy": "staff_target",
                            "old": gov.staff_target, "new": new_target,
                            "stances": stances,
                            "signal": self._policy_signal(gov, "staff_target")})
        entries.sort(key=lambda e: (e["policy"], e["new"]))
        return entries

    @staticmethod
    def _package_agrees(entries: List[Dict], factions: Dict) -> Tuple[bool, float, Dict[str, float]]:
        """Agreement test: weighted support > 0 AND loss cap.

        Weighted support = sum over factions of (net gain x
        influence). Loss cap: no faction's net loss may exceed 2x
        its largest single gain in the package (a faction with no
        gain may lose nothing). Returns (agrees, weighted, nets).
        """
        nets: Dict[str, float] = {}
        for e in entries:
            for fid, s in e["stances"].items():
                nets[fid] = round(nets.get(fid, 0.0) + s, 6)
        weighted = round(sum(nets.get(fid, 0.0) * fac["influence"]
                             for fid, fac in factions.items()), 6)
        if weighted <= BUR_AGREE_THRESHOLD:
            return False, weighted, nets
        for fid, net in nets.items():
            if net >= 0:
                continue
            best_gain = max([e["stances"].get(fid, 0.0) for e in entries
                             if e["stances"].get(fid, 0.0) > 0] or [0.0])
            if -net > BUR_LOSS_CAP_MULT * best_gain + 1e-9:
                return False, weighted, nets
        return True, weighted, nets

    def _assemble_package(self, gov: Government,
                          entries: List[Dict]) -> Optional[List[Dict]]:
        """Largest-weight agreeing package from complementary pairs.

        Scans every pair of entries from different policies; a pair
        agrees only under _package_agrees. The best agreeing pair
        (highest weighted support, ties broken by the sorted entry
        order) is then greedily extended with further entries while
        agreement holds and weighted support rises. A round with no
        agreeing pair produces no package — that is a correct
        outcome (breakdown), never patched with a fallback deal.
        """
        best: Optional[Tuple[float, Tuple[Dict, ...]]] = None
        for i in range(len(entries)):
            for j in range(i + 1, len(entries)):
                if entries[i]["policy"] == entries[j]["policy"]:
                    continue
                pair = [entries[i], entries[j]]
                agrees, weighted, _ = self._package_agrees(
                    pair, self.factions)
                if not agrees:
                    continue
                key = (weighted, tuple((e["policy"], e["new"])
                                       for e in pair))
                if best is None or key > best[0]:
                    best = (key, tuple(pair))
        if best is None:
            return None
        chosen = list(best[1])
        _, weighted, _ = self._package_agrees(chosen, self.factions)
        while True:
            used = {e["policy"] for e in chosen}
            improved = None
            for e in entries:
                if e["policy"] in used:
                    continue
                trial = chosen + [e]
                agrees, w2, _ = self._package_agrees(trial, self.factions)
                if agrees and w2 > weighted + 1e-9:
                    if improved is None or w2 > improved[0]:
                        improved = (w2, e)
            if improved is None:
                break
            chosen.append(improved[1])
            weighted = improved[0]
        return chosen

    def _bargaining_round(self, gov: Government) -> None:
        # REGISTRY (phase 2): bargaining is faction-driven, and
        # factions exist only for the first entry (D3:
        # second-entry factions are emergent, none at start).
        # A non-first-entry government
        # therefore holds no faction round — its round day still
        # advances so the schedule stays live for the day emergent
        # factions arrive. Its queue still executes via
        # _decide_routed; only round assembly is skipped.
        if self._registry().government_country(gov.entity_id) not in (
                None, PRIMARY_COUNTRY_ID):
            self._next_round_day[gov.entity_id] = self.day + BUR_ROUND_DAYS
            return
        """One bargaining round at one government (design §3.2).

        Frozen authorities sign no package (D16/O5: frozen moves no
        trust, and a frozen holder signs nothing new); unilateral
        action remains available at enactment with doubled approval
        cost and no trust move. Breakdown: approval -0.02, +0.005
        influence to the largest loser of the best pair, next round
        in 60 days (30-day cadence + 30-day cooldown). Agreement:
        the package enters the capacity queue whole; bargaining
        never gates on queue length (design §3.3: propose freely,
        queue honestly).
        """
        frozen = trust_state(gov, self.day) == "frozen"
        entries = [] if frozen else self._round_entries(gov)
        chosen = self._assemble_package(gov, entries) if entries else None
        if chosen is not None:
            self._enqueue_package(gov, chosen, unilateral=False)
            self._next_round_day[gov.entity_id] = self.day + BUR_ROUND_DAYS
            return
        # No package: a BREAKDOWN (with its costs) only when at
        # least one cross-policy pair was actually considered and
        # none agreed. A round with candidates but no cross-policy
        # pair at all — e.g. every policy locked in a queued package
        # so only staff steps remain — is not a breakdown: charging
        # approval for failing to agree a second package while the
        # first is still being worked would be double punishment.
        # It logs as round_no_pair, costs nothing, next round +30.
        cross_pairs = [(entries[i], entries[j])
                       for i in range(len(entries))
                       for j in range(i + 1, len(entries))
                       if entries[i]["policy"] != entries[j]["policy"]]
        if frozen:
            self.bargaining_log.append({
                "day": self.day, "gov": gov.entity_id,
                "kind": "round_skipped_frozen"})
            self._next_round_day[gov.entity_id] = self.day + BUR_ROUND_DAYS
        elif cross_pairs:
            best_pair, best_weighted = None, None
            for a, b in cross_pairs:
                _, w, nets = self._package_agrees([a, b], self.factions)
                if best_weighted is None or w > best_weighted:
                    best_weighted, best_pair = w, nets
            loser = None
            if best_pair:
                loser = min(best_pair, key=lambda f: best_pair[f])
            gov.holder.approval = max(
                0.0, gov.holder.approval - BUR_BREAKDOWN_APPROVAL_COST)
            if loser is not None and best_pair[loser] < 0:
                self.factions[loser]["influence"] = min(
                    1.0, self.factions[loser]["influence"]
                    + BUR_BREAKDOWN_INFLUENCE_SHIFT)
            self.bargaining_log.append({
                "day": self.day, "gov": gov.entity_id, "kind": "breakdown",
                "largest_loser": loser,
                "approval_cost": BUR_BREAKDOWN_APPROVAL_COST,
                "influence_shift": BUR_BREAKDOWN_INFLUENCE_SHIFT
                if loser is not None and best_pair[loser] < 0 else 0.0})
            self.gov_events.append(GovEvent(
                self.day, "bargaining_breakdown", gov.name,
                f"bargaining broke down at {gov.name}: holder approval "
                f"-{BUR_BREAKDOWN_APPROVAL_COST}, largest loser "
                f"{loser} influence +{BUR_BREAKDOWN_INFLUENCE_SHIFT}; "
                f"next round in 60 days"))
            self._next_round_day[gov.entity_id] = (
                self.day + BUR_ROUND_DAYS + BUR_BREAKDOWN_COOLDOWN_EXTRA)
        elif entries:
            self.bargaining_log.append({
                "day": self.day, "gov": gov.entity_id,
                "kind": "round_no_pair"})
            self._next_round_day[gov.entity_id] = self.day + BUR_ROUND_DAYS
        else:
            self._next_round_day[gov.entity_id] = self.day + BUR_ROUND_DAYS
        # Unilateral action (design §3.2): the holder may enact ONE
        # entry outside a package when its weighted support clears
        # a margin. It queues like any enactment (capacity gates
        # enactment, never the proposal); costs are paid at
        # enactment, doubled approval + no trust move while frozen.
        singles = [e for e in entries
                   if sum(s * self.factions[f]["influence"]
                          for f, s in e["stances"].items())
                   > BUR_UNILATERAL_SUPPORT_MARGIN]
        if singles:
            best = max(singles, key=lambda e: (
                sum(s * self.factions[f]["influence"]
                    for f, s in e["stances"].items()),
                e["policy"], e["new"]))
            self._enqueue_package(gov, [best], unilateral=True)

    def _enqueue_package(self, gov: Government, entries: List[Dict],
                         unilateral: bool) -> PackageRecord:
        self._package_counter += 1
        pid = f"pkg_{self._package_counter:03d}"
        cost = sum(BUR_ENACTMENT_COST for _ in entries) \
            + BUR_PACKAGE_RECORD_COST
        rec = PackageRecord(pid, gov.entity_id, entries, self.day,
                            unilateral=unilateral)
        self.packages.append(rec)
        gov.queue.append(QueueItem("unilateral" if unilateral else "package",
                                   cost, rec, enqueued_day=self.day))
        gov.queue_enqueued += 1
        givers = {f: round(n, 4) for f, n in
                  self._package_agrees(entries, self.factions)[2].items()}
        self.bargaining_log.append({
            "day": self.day, "gov": gov.entity_id,
            "kind": "unilateral_queued" if unilateral else "package_agreed",
            "package_id": pid, "entries": [
                {"kind": e["kind"], "policy": e["policy"],
                 "old": e["old"], "new": e["new"]} for e in entries],
            "cost": cost, "nets": givers})
        self.gov_events.append(GovEvent(
            self.day, "unilateral_queued" if unilateral else "package_agreed",
            gov.name,
            f"{'unilateral action' if unilateral else 'package'} {pid} "
            f"agreed at {gov.name} (cost {cost:.0f} staff-days, queued): "
            f"{[(e['policy'], e['old'], e['new']) for e in entries]}"))
        return rec

    def _package_enactable(self, gov: Government, pkg: PackageRecord) -> bool:
        """A package enacts whole or not at all: every policy entry
        must be out of cooldown and still at its agreed old value
        (a policy moved meanwhile holds the whole package at the
        head of the queue, consuming no capacity, until it clears).
        Staff entries have no cooldown and never block.
        """
        for e in pkg.entries:
            if e["kind"] != "policy":
                continue
            if self.day < self._policy_cooldown_until.get(
                    (gov.entity_id, e["policy"]), 0):
                return False
            if gov.policies.get(e["policy"]) != e["old"]:
                return False
        return True

    def _enact_package(self, gov: Government, pkg: PackageRecord) -> None:
        for e in pkg.entries:
            if e["kind"] == "policy":
                self._apply_policy_change(
                    gov, e["policy"], e["new"],
                    f"package {pkg.package_id} enacted"
                    + (" (unilateral)" if pkg.unilateral else ""),
                    pkg.package_id)
            else:
                gov.staff_target = float(e["new"])
                self.gov_events.append(GovEvent(
                    self.day, "staff_target_changed", gov.name,
                    f"staff target {e['old']:.0f} -> {e['new']:.0f} at "
                    f"{gov.name} via package {pkg.package_id}"))
        if pkg.unilateral:
            frozen = trust_state(gov, self.day) == "frozen"
            appr_cost = BUR_UNILATERAL_APPROVAL_COST * (2 if frozen else 1)
            gov.holder.approval = max(0.0, gov.holder.approval - appr_cost)
            if not frozen:
                gov.trust = max(0.0, gov.trust - BUR_UNILATERAL_TRUST_COST)
            for town in gov.towns:
                self.unilateral_penalty[town] = round(
                    self.unilateral_penalty.get(town, 0.0)
                    + BUR_UNILATERAL_GRIEVANCE, 4)
            self.gov_events.append(GovEvent(
                self.day, "unilateral_enacted", gov.name,
                f"unilateral action {pkg.package_id} enacted at "
                f"{gov.name}: approval -{appr_cost:.2f}"
                + (" (frozen: trust unmoved, approval doubled)"
                   if frozen else f", trust -{BUR_UNILATERAL_TRUST_COST:.2f}")
                + f", town grievance +{BUR_UNILATERAL_GRIEVANCE:.2f}"))
        pkg.status = "enacted"
        pkg.day_enacted = self.day
        self.bargaining_log.append({
            "day": self.day, "gov": gov.entity_id,
            "kind": "unilateral_enacted" if pkg.unilateral
            else "package_enacted",
            "package_id": pkg.package_id})

    def _bargaining_rounds(self) -> None:
        for gid, gov in self.governments.items():
            if self.day >= self._next_round_day.get(gid, BUR_ROUND_DAYS):
                self._bargaining_round(gov)

    # -- staffing, wages, factors ---------------------------------------
    def _release_staff(self, gov: Government) -> None:
        """Return hired headcount to the skilled pool, exactly."""
        cw = self.unified.cw
        for town, n in list(getattr(gov, "staff_by_town", {}).items()):
            if n <= 0:
                continue
            led = cw.ledgers.get(town)
            if led is not None:
                led.employed_skilled = max(0.0, led.employed_skilled - n)
        gov.staff_by_town = {}
        gov.staff = 0.0

    def _staffing_and_wages(self) -> None:
        """Hiring, austerity attrition, and wages (design §3.1, §4).

        Runs at the START of _fiscal_step, before the spending
        lines: attrition under a negative treasury reduces staff
        first, so the wage bill in the same step is already the
        post-attrition bill (wages for staff who no longer exist
        would break the treasury identity). Hiring is at most
        1/day toward target, only from free skilled labour in the
        government's towns, and only while the treasury is
        non-negative. Wages are staff x the clearing blended wage
        (mean over the government's towns; the $2.00 fallback in
        wage_service applies ONLY when EconomyWorld has not
        published a wage yet, e.g. a standalone GovernmentsWorld
        test without the economy layer — in the chain the clearing
        wage is published). Wages go through add_spending, so the
        treasury identity reconciles exactly.
        """
        cw = self.unified.cw
        for gov in self.governments.values():
            if gov.treasury < 0 and gov.staff > 0:
                # Attrition: release 1 staff, last-hired town first.
                for town in reversed(list(gov.staff_by_town)):
                    n = gov.staff_by_town[town]
                    if n <= 0:
                        continue
                    take = min(1.0, n)
                    led = cw.ledgers.get(town)
                    if led is not None:
                        led.employed_skilled = max(
                            0.0, led.employed_skilled - take)
                    gov.staff_by_town[town] = n - take
                    gov.staff = max(0.0, gov.staff - take)
                    break
            if gov.treasury >= 0 and gov.staff < gov.staff_target:
                need = min(1.0, gov.staff_target - gov.staff)
                for town in gov.towns:
                    if need <= 0:
                        break
                    led = cw.ledgers.get(town)
                    if led is None:
                        continue
                    take = min(need, max(0.0, led.free_skilled))
                    if take <= 0:
                        continue
                    led.employed_skilled += take
                    gov.staff_by_town[town] = \
                        gov.staff_by_town.get(town, 0.0) + take
                    gov.staff += take
                    need -= take
            if gov.staff > 0:
                rate = sum(_wage_for(cw, t) for t in gov.towns) \
                    / len(gov.towns)
                wage = gov.staff * rate
                _tb = float(gov.treasury)
                gov.add_spending(wage)
                self._lane_e_record({
                    "link": "wage", "day": self.day,
                    "gov": gov.entity_id, "level": gov.level,
                    "amount": float(wage), "staff": float(gov.staff),
                    "treasury_before": _tb,
                    "credited_shadow": float(wage), "uncredited_named": 0.0,
                    "payee": "households_shadow"})
                gov.wages_total += wage
                shadow_wage(self, gov.towns[0] if gov.towns else "", "government", getattr(gov, "entity_id", "") if hasattr(gov, "entity_id") else "", wage, gov.staff, "published_blended_mean", "public_table")

    def _refresh_factors(self) -> None:
        """Effective road/sheriff factors = base x policy (cap 1.2).

        At default policies (1.0) the effective factors are exactly
        the old factors, so no baseline figure moves through this
        path alone; a bargained policy change moves the live factor
        from the next refresh (fiscal step, or immediately after a
        road approval).
        """
        for cid in self._registry().counties_in_order():
            gov = self.governments[cid]
            self.road_factor[cid] = min(
                1.2, self.road_base[cid] * gov.policies.get("road_policy", 1.0))
            self.sheriff_factor[cid] = min(
                1.2, self.sheriff_base[cid] * gov.policies.get("sheriff_policy", 1.0))

    def _effective_tax_rates(self, country_id=None) -> Dict[str, float]:
        """Country rate from policy, state/county fixed, towns per fee.

        country_id=None is the legacy first-entry call (same dict, same
        order, same values: the entry's tax_rates IS the old
        TAX_RATES view object). A country_id scopes every leg to
        that entry's governments and towns.
        """
        reg = self._registry()
        entry = reg.entries[country_id or PRIMARY_COUNTRY_ID]
        rates = {"country": self.governments[entry.government_id].policies.get(
            "base_tax_rate", entry.tax_rates["country"]),
            "state": entry.tax_rates["state"],
            "county": entry.tax_rates["county"]}
        for town in entry.towns:
            rates[f"town_{town}"] = self.governments[
                entry.town_government_id(town)].policies.get(
                    "local_fee", entry.tax_rates["town"])
        return rates

    def bureaucracy_register(self) -> Dict[str, Dict]:
        """Per-government capacity/bargaining state for the vault."""
        out = {}
        for gid, gov in self.governments.items():
            out[gid] = {
                "name": gov.name, "level": gov.level,
                "staff": round(gov.staff, 2),
                "staff_target": round(gov.staff_target, 2),
                "daily_capacity": round(gov.daily_capacity(), 2),
                "queue_items": len(gov.queue),
                "queue_cost": round(gov.queue_cost(), 2),
                "queue_enqueued": gov.queue_enqueued,
                "queue_executed": gov.queue_executed,
                "backlog_days_over": gov.backlog_days_over,
                "stagnated": gov.stagnated,
                "stagnation_count": gov.stagnation_count,
                "wages_total": round(gov.wages_total, 2),
                "treasury": round(gov.treasury, 2),
                "next_round_day": self._next_round_day.get(gid),
            }
        return out

    # -- grievance ------------------------------------------------------
    def town_grievance(self, town: str) -> float:
        base = self.unified.cw.town_grievance(town)
        # Per-town tax effect (D8 step 7): country base_tax_rate +
        # state 0.03 + county 0.02 + this town's local_fee, all x
        # 0.5. At defaults (0.05/0.01) this is exactly the old
        # 0.11 x 0.5 = 0.055; a bargained tax/fee change moves the
        # town's grievance through the same channel.
        # REGISTRY (phase 2): every leg reads the town's OWN
        # country — rates, subsidy flag, service factor, and road
        # county all resolve through the registry. For first-entry
        # towns this is the old computation exactly.
        reg = self._registry()
        cid = reg.country_of_town(town) or PRIMARY_COUNTRY_ID
        rates = self._effective_tax_rates(cid)
        tax_effect = (rates["country"] + rates["state"]
                      + rates["county"] + rates[f"town_{town}"]) * 0.5
        # REGISTRY (phase 2, legacy-API rule): for the first entry the
        # plain attrs stay authoritative (tests and old callers
        # set subsidy_active / state_service_factor directly;
        # _fiscal_step_country syncs them from the dict, so the
        # live run agrees either way). Other countries read
        # their dict entries.
        subsidy_by = getattr(self, "subsidy_active_by_country", None)
        if cid == PRIMARY_COUNTRY_ID:
            _sub = self.subsidy_active
        elif subsidy_by is not None:
            _sub = subsidy_by.get(cid, False)
        else:
            _sub = False
        subsidy_effect = 0.10 if _sub else 0.0
        # :23646 fix 4 (fourth fix-first panel, register 3995-4008
        # Q1(b)): a town with no county record (unattributed town)
        # takes road 1.0 — the road_factor start value, zero road
        # penalty, neutral, no invented county. The pre-fix line
        # raised KeyError: None here (town_county -> None), which
        # crashed validate() before the §3.1 predicate could fail
        # loud. A real county present in the registry but absent
        # from road_factor still raises KeyError: <county>.
        _county = reg.town_county(town)
        road = self.road_factor[_county] if _county is not None else 1.0
        ssf_by = getattr(self, "state_service_factor_by_country", None)
        if cid == PRIMARY_COUNTRY_ID:
            ssf = self.state_service_factor
        elif ssf_by is not None:
            ssf = ssf_by.get(cid, 1.0)
        else:
            ssf = 1.0
        service_penalty = max(0.0, (1.0 - road) * 0.10) + max(
            0.0, (1.0 - ssf) * 0.05)
        penalty = getattr(self, "unilateral_penalty", {}).get(town, 0.0)
        return round(min(1.0, max(0.0, base + tax_effect - subsidy_effect
                                  + service_penalty + penalty)), 4)

    def _grievance_weights(self, towns, pinned):
        # Pinned-reader lane: grievance weights read living
        # population (yesterday's refresh) via the one helper;
        # union towns present in cw.towns get live weights too.
        cw = self.unified.cw
        return {t: live_town_population(cw, t, "grievance", pinned[t])
                for t in towns}

    def county_grievance(self, county_id: str) -> float:
        reg = self._registry()
        entry = reg.entry_for_county(county_id)
        if entry is None:
            towns = COUNTY_TOWNS[county_id]
            pops = TOWN_POPULATION
        else:
            towns = entry.county_towns[county_id]
            pops = entry.town_population
        weights = self._grievance_weights(towns, pops)
        total = sum(weights[t] for t in towns)
        if total == 0.0:
            # Zero-people county: 0.0 grievance, recorded as
            # such, never an invented mean.
            return 0.0
        return round(sum(self.town_grievance(t) * weights[t]
                         for t in towns) / total, 4)

    def country_grievance(self, country_id=None) -> float:
        # country_id=None is the legacy first-entry aggregate (same
        # towns, same weights). A country_id scopes the aggregate
        # to that entry's towns.
        reg = self._registry()
        entry = reg.entries[country_id or PRIMARY_COUNTRY_ID]
        weights = self._grievance_weights(entry.towns,
                                          entry.town_population)
        total = sum(weights.values())
        if total == 0.0:
            return 0.0
        return round(sum(self.town_grievance(t) * weights[t]
                         for t in entry.towns) / total, 4)

    def _country_grievance_before_subsidy(self, country_id=None) -> float:
        # Same aggregation, without the subsidy effect (which is
        # decided from this figure, so it cannot be circular).
        # Per-country flag: first-entry legacy callers pass None.
        cid = country_id or PRIMARY_COUNTRY_ID
        # The first entry reads the legacy attr (see town_grievance), so
        # the before-subsidy figure must clear that attr, not
        # just the dict entry (which town_grievance would ignore).
        by = getattr(self, "subsidy_active_by_country", None)
        if cid == PRIMARY_COUNTRY_ID or by is None:
            saved = self.subsidy_active
            self.subsidy_active = False
            val = self.country_grievance(cid)
            self.subsidy_active = saved
        else:
            saved = by.get(cid, False)
            by[cid] = False
            val = self.country_grievance(cid)
            by[cid] = saved
        return val

    # -- trust persistence (D16) --------------------------------------
    def _advance_government_trust(self, gov: Government) -> None:
        """One day of the trust state machine for one government.

        Clean: old behaviour, +0.02/day toward 0.60 (the only state
        in which the old rule survives). Frozen: no movement at all
        — not reversion, not routed-permit approval/denial trust
        movement (those are skipped in _decide_routed for frozen
        governments); only a new sanction moves trust, via
        record_sanction. Scarred: +0.005/day toward the scar cap,
        clean days accumulate. Cap lifted (90 clean days): +0.005/day
        toward 0.60; on reaching 0.60 all scar fields reset (Clean).
        Denial dips in _decide_routed are NOT negative trust events
        for clean days: only convictions reset clean days, and a
        conviction re-enters Frozen via record_sanction anyway.
        """
        day = self.day
        # O4 write-off, recorded once: a fine still unpaid at
        # sanction_day + 60 stops freezing the authority. The unpaid
        # amount stays in the fines_unpaid_total ledger; only the
        # freeze expires, and clean days begin from here.
        sday = getattr(gov, "trust_sanction_day", None)
        if getattr(gov, "trust_fine_open", False) and sday is not None \
                and day >= sday + TRUST_FINE_FREEZE_CAP_DAYS \
                and getattr(gov, "trust_fine_writeoff_day", None) is None:
            gov.trust_fine_open = False
            gov.trust_fine_writeoff_day = day
            self.gov_events.append(GovEvent(
                day, "trust_fine_writeoff", gov.name,
                f"unpaid fine from day {sday} sanction stops freezing "
                f"{gov.name} (O4 cap: cooldown + 30 days non-payment); "
                f"unpaid amount remains a ledger entry, clean days "
                f"begin"))
        state = trust_state(gov, day)
        if state == "clean":
            if gov.trust < 0.60:
                gov.trust = min(0.60, gov.trust + 0.02)
            return
        if state == "frozen":
            return
        if state == "scarred":
            cap = getattr(gov, "trust_scar_cap", None)
            gov.trust = min(cap, gov.trust + TRUST_SCAR_RECOVERY_PER_DAY)
            gov.trust_clean_days = getattr(gov, "trust_clean_days", 0) + 1
            if gov.trust_clean_days >= TRUST_CLEAN_DAYS_TO_LIFT_CAP:
                gov.trust_scar_cap = None
                gov.trust_cap_lifted = True
                self.gov_events.append(GovEvent(
                    day, "trust_cap_lifted", gov.name,
                    f"90 clean days reached: scar cap lifted for "
                    f"{gov.name}, recovery toward 0.60 resumes at "
                    f"+0.005/day"))
            return
        # cap_lifted: slower forgiveness, not a return to 8-day
        # forgiveness — the post-lift rate stays +0.005/day.
        if gov.trust < 0.60:
            gov.trust = min(0.60, gov.trust + TRUST_SCAR_RECOVERY_PER_DAY)
        if gov.trust >= 0.60:
            gov.trust_sanction_day = None
            gov.trust_cooldown_until = 0
            gov.trust_pre_sanction = None
            gov.trust_scar_cap = None
            gov.trust_fine_open = False
            gov.trust_fine_writeoff_day = None
            gov.trust_clean_days = 0
            gov.trust_scar_holder = None
            gov.trust_scar_day = None
            gov.trust_cap_lifted = False

    # -- fiscal step ----------------------------------------------------
    def _fiscal_step(self) -> None:
        cw = self.unified.cw
        # Pre-registry checkpoints lack the per-country dicts;
        # rebuild them from the legacy single-value attrs.
        if not hasattr(self, "subsidy_active_by_country"):
            self.subsidy_active_by_country = {
                PRIMARY_COUNTRY_ID: self.subsidy_active}
        if not hasattr(self, "state_service_factor_by_country"):
            self.state_service_factor_by_country = {
                PRIMARY_COUNTRY_ID: self.state_service_factor}
        # Staffing and wages FIRST: attrition under a negative
        # treasury shrinks staff before the wage bill is computed
        # (design §4 proof), and hiring is gated on the treasury
        # before today's spending lines are applied. Staffing
        # iterates ALL governments (each hires from its own towns'
        # pools), so it is already per-country by construction.
        self._staffing_and_wages()
        # REGISTRY (phase 2): the money half of the fiscal step runs
        # once per country, over that country's operations and
        # governments only. The old code taxed every operation at
        # first-entry rates into first-entry treasuries; in a
        # two-country world that is cross-country leakage, so each
        # entry taxes its own towns' margins at its own rates into
        # its own treasuries. For the first entry the arithmetic
        # is the old arithmetic exactly (same margins, same rates,
        # same fixed spending lines, same grid rule: every line is
        # a first-entry line when only the first entry exists).
        reg = self._registry()
        for entry in reg.entries.values():
            self._fiscal_step_country(entry, cw)
        # Legacy single-value attrs track the first entry.
        self.subsidy_active = self.subsidy_active_by_country.get(
            PRIMARY_COUNTRY_ID, False)
        self.state_service_factor = self.state_service_factor_by_country.get(
            PRIMARY_COUNTRY_ID, 1.0)
        # Trust persistence (D16 state machine). Construction
        # authorities keep their own +0.02/day reversion; this loop
        # is government trust only.
        for gov in self.governments.values():
            self._advance_government_trust(gov)
        if not getattr(self, "_lane_e_off", False):
            snaps = getattr(self, "lane_e_snapshots", None)
            if snaps is None:
                snaps = self.lane_e_snapshots = []
            for gov in self.governments.values():
                snaps.append({"day": self.day, "gov": gov.entity_id,
                              "level": gov.level,
                              "treasury": float(gov.treasury)})

    def _fiscal_step_country(self, entry, cw) -> None:
        towns = set(entry.towns)
        # Country grievance before subsidy decides the subsidy,
        # against the country's own subsidy_threshold policy (was a
        # hardcoded 0.65; default 0.65, so no baseline figure moves).
        threshold = self.governments[entry.government_id].policies.get(
            "subsidy_threshold", 0.65)
        subsidy = self._country_grievance_before_subsidy(
            entry.country_id) > threshold
        self.subsidy_active_by_country[entry.country_id] = subsidy
        # Taxes (TC13): each taxed enterprise pays its own tax out
        # of its own cash (per-operation rows below); nothing is
        # deducted from construction capital. The per-level rates
        # are policy-driven; at defaults the total burden is
        # exactly the old 0.11. S0: each country's tax credits its
        # OWN treasuries — crediting the second entry's tax to the
        # first entry's treasuries would be cross-country leakage.
        rates = self._effective_tax_rates(entry.country_id)
        # :23646 fix 2 (register 3963-3986 Q1(a)): record the
        # charge-time rate sum per (day, country, town) — the
        # per-op leg sum rates["country"] + rates["state"] +
        # rates["county"] + rates[f"town_{town}"], never
        # sum(rates.values()) (dict-sum trap: the dict holds one
        # town leg per town in the entry). Written before the per-op
        # loop, so the recorded sum is exactly the sum used to charge
        # every op this day. Pure audit record.
        _rate_by_day = getattr(self, "tax_rate_sum_by_day", None)
        if _rate_by_day is None:
            _rate_by_day = self.tax_rate_sum_by_day = {}
        _day_rates = _rate_by_day.setdefault(self.day, {})
        _country_rates = _day_rates.setdefault(entry.country_id, {})
        for _town in entry.towns:
            _country_rates[_town] = (
                rates["country"] + rates["state"] + rates["county"]
                + rates[f"town_{_town}"])
        # TC13: the fiscal-step tax is paid by the taxed enterprises
        # themselves, out of their own cash — never from the capital
        # pool. Per operation with margin > 0, tax_due is the
        # operation's margin share (prior-day netted margin, :23646
        # base (c)) times the entry's effective rates, split per
        # level exactly as the old total_tax / add_revenue lines
        # computed it. Payment is capped at cash on hand; the unpaid
        # remainder is recorded as uncollected, never collected from
        # the pool, never written off. Operations with margin <= 0
        # owe zero.
        # The company registry rides the shared cw (published by
        # CompaniesWorld; None in a governments-only world, where
        # every due is recorded uncollected and treasuries are
        # credited nothing). Step order (measured live on the
        # canonical chain): this fiscal step runs BEFORE
        # CompaniesWorld._merge_day credits the day's margins, so
        # the cash visible at payment time is yesterday's — a
        # one-day lag, documented as the design's timing. The flat
        # base lags the same day: it reads yesterday's booked
        # netted margin (:23646 base (c)).
        comp_reg = getattr(cw, "company_registry", None)
        rows = getattr(self, "tax_payments", None)
        if rows is None:
            rows = self.tax_payments = []
        rev_by_day = getattr(self, "fiscal_tax_revenue_by_day", None)
        if rev_by_day is None:
            rev_by_day = self.fiscal_tax_revenue_by_day = {}
        census_by_day = getattr(self, "tax_census_by_day", None)
        if census_by_day is None:
            census_by_day = self.tax_census_by_day = {}
        _day_census = census_by_day.setdefault(self.day, {})
        _fiscal_paid = getattr(
            self, "tax_fiscal_paid_by_company_day", None)
        if _fiscal_paid is None:
            _fiscal_paid = self.tax_fiscal_paid_by_company_day = {}
        _day_ledger = _fiscal_paid.setdefault(self.day, {})
        # Treasury revenue deltas for this entry's credit calls,
        # measured on the treasury objects themselves.
        _rev_before = {gid: gov.revenue_total
                       for gid, gov in self.governments.items()}
        # :23646 (panel 3883-3899 Q1, base (c)): the flat base is the
        # op's PRIOR-DAY NETTED MARGIN (margin_due - margin_on_sold
        # as booked in _merge_day), not capacity x margin. The
        # fiscal step runs BEFORE _merge_day credits the day's
        # margins, so the rows visible here are through yesterday;
        # the base is a prior-day flow with a one-day lag. Booking
        # rows only (true_up == ""); true-up rows carry negative
        # margin_paid_to_company and must never enter the base.
        # Missing op -> 0.0 (no prior-day booking, e.g. day 1).
        _netted_prev = {}
        for _r in (getattr(cw, "spot_margin_rows", None) or []):
            if int(_r.get("day", -1)) != self.day - 1:
                continue
            if str(_r.get("true_up", "")) != "":
                continue
            _oid = str(_r.get("operation_id", ""))
            _netted_prev[_oid] = (
                _netted_prev.get(_oid, 0.0)
                + float(_r.get("margin_paid_to_company", 0.0)))
        for op in cw.operations.values():
            if op.town not in towns:
                continue
            if op.kind in ("generator", "distributor"):
                continue
            if op.margin <= 0:
                continue
            base = max(0.0, _netted_prev.get(op.entity_id, 0.0))
            due_country = base * rates["country"]
            due_state = base * rates["state"]
            due_county = base * rates["county"]
            due_town = base * rates[f"town_{op.town}"]
            tax_due = due_country + due_state + due_county + due_town
            comp = (comp_reg.company_for_source(op.entity_id)
                    if comp_reg is not None else None)
            if comp is None:
                tax_paid = 0.0
            else:
                tax_paid = min(tax_due, max(0.0, comp.cash))
                if tax_paid > 0:
                    comp.cash -= tax_paid
                    comp.taxes_total += tax_paid
                    comp.tax_paid_total += tax_paid
            factor = (tax_paid / tax_due) if tax_due > 0 else 0.0
            paid_country = due_country * factor
            paid_state = due_state * factor
            paid_county = due_county * factor
            paid_town = due_town * factor
            self.governments[entry.government_id].add_revenue(paid_country)
            self.governments[entry.state_id].add_revenue(paid_state)
            self.governments[entry.town_county[op.town]].add_revenue(
                paid_county)
            self.governments[entry.town_government_id(op.town)].add_revenue(
                paid_town)
            rows.append(TaxPayment(
                day=self.day,
                enterprise=comp.entity_id if comp is not None else "",
                operation=op.entity_id, town=op.town,
                country=entry.country_id, tax_due=tax_due,
                tax_paid=tax_paid, tax_uncollected=tax_due - tax_paid,
                paid_country=paid_country, paid_state=paid_state,
                paid_county=paid_county, paid_town=paid_town))
            _day_census[op.entity_id] = (
                _day_census.get(op.entity_id, 0.0) + tax_due)
            if comp is not None:
                _day_ledger[comp.entity_id] = (
                    _day_ledger.get(comp.entity_id, 0.0) + tax_paid)
        day_rev = rev_by_day.setdefault(
            self.day, {"country": 0.0, "state": 0.0, "county": 0.0,
                       "town": 0.0})
        day_rev["country"] += (self.governments[entry.government_id]
                               .revenue_total
                               - _rev_before[entry.government_id])
        day_rev["state"] += (self.governments[entry.state_id].revenue_total
                             - _rev_before[entry.state_id])
        for cid in entry.county_towns:
            day_rev["county"] += (self.governments[cid].revenue_total
                                  - _rev_before[cid])
        for town in entry.towns:
            gid = entry.town_government_id(town)
            day_rev["town"] += (self.governments[gid].revenue_total
                                - _rev_before[gid])
        # Spending (austerity halves spending if treasury negative).
        country = self.governments[entry.government_id]
        # Grid spend: $100 if this country has any power line
        # (lines are single-country by route_permit refusal).
        grid_spend = 100.0 if any(
            getattr(ln, "source_town", None) in towns
            for ln in cw.lines.values()) else 0.0
        country_spend = 200.0 + grid_spend + (400.0 if subsidy else 0.0)
        _nominal = country_spend
        _aust = country.treasury < 0
        _tb = float(country.treasury)
        if _aust:
            country_spend *= 0.5
        country.add_spending(country_spend)
        _f = 0.5 if _aust else 1.0
        self._lane_e_record({
            "link": "fixed", "day": self.day, "gov": country.entity_id,
            "level": "country", "amount": float(country_spend),
            "nominal": float(_nominal), "austerity": bool(_aust),
            "treasury_before": _tb, "army_paid": 200.0 * _f,
            "grid_paid": grid_spend * _f,
            "subsidy_nominal": 400.0 if subsidy else 0.0,
            "subsidy_paid": (400.0 if subsidy else 0.0) * _f,
            "credited_shadow": 0.0, "uncredited_named": float(country_spend),
            "payee": "absent_uncredited"})
        if subsidy:
            self.gov_events.append(GovEvent(
                self.day, "country_subsidy", country.name,
                f"country grievance above {threshold}: subsidy $400 paid, "
                f"town grievance effect -0.10 today"))
        state = self.governments[entry.state_id]
        state_spend = 250.0
        _aust = state.treasury < 0
        _tb = float(state.treasury)
        if _aust:
            state_spend *= 0.5
            self.state_service_factor_by_country[entry.country_id] = 0.5
        else:
            self.state_service_factor_by_country[entry.country_id] = 1.0
        state.add_spending(state_spend)
        self._lane_e_record({
            "link": "fixed", "day": self.day, "gov": state.entity_id,
            "level": "state", "amount": float(state_spend),
            "nominal": 250.0, "austerity": bool(_aust),
            "treasury_before": _tb, "credited_shadow": 0.0,
            "uncredited_named": float(state_spend),
            "payee": "absent_uncredited"})
        for cid in entry.county_towns:
            gov = self.governments[cid]
            spend = 120.0
            _aust = gov.treasury < 0
            _tb = float(gov.treasury)
            if _aust:
                spend *= 0.5
                # Austerity halves the BASES (the old code wrote the
                # effective factors directly, which a policy refresh
                # would have overwritten; bases survive refresh).
                self.road_base[cid] = 0.5
                self.sheriff_base[cid] = 0.5
            else:
                # Road/sheriff bases stay at their approved-road
                # level (1.0 base, +0.05 per approved road, cap 1.2).
                self.sheriff_base[cid] = 1.0
            gov.add_spending(spend)
            self._lane_e_record({
                "link": "fixed", "day": self.day, "gov": gov.entity_id,
                "level": "county", "amount": float(spend),
                "nominal": 120.0, "austerity": bool(_aust),
                "treasury_before": _tb, "credited_shadow": 0.0,
                "uncredited_named": float(spend),
                "payee": "absent_uncredited"})
        # Effective factors = base x policy, refreshed every day so
        # a bargained policy change lands in the live factor.
        self._refresh_factors()
        for town in entry.towns:
            _tg = self.governments[entry.town_government_id(town)]
            _tb = float(_tg.treasury)
            _tg.add_spending(30.0)
            self._lane_e_record({
                "link": "fixed", "day": self.day, "gov": _tg.entity_id,
                "level": "town", "amount": 30.0, "nominal": 30.0,
                "austerity": False, "treasury_before": _tb,
                "credited_shadow": 0.0, "uncredited_named": 30.0,
                "payee": "absent_uncredited"})


    # -- one day --------------------------------------------------------
    def step(self) -> None:
        self.day += 1
        # Leaders decay (6106 Q4): before unified.step(), so every
        # contact landing today is post-decay (contact-day
        # exemption automatic, replay arithmetic exact).
        self._decay_leader_pairs()
        self.unified.step()
        self._update_factions_from_cw_permits()
        self._maybe_policy_change()
        self._generate_routed()
        self._decide_routed()
        # GP-A: daily posture rows + treaty writer, after the routed
        # decisions (which may read the rows), before bargaining.
        self._step_posture_and_treaties()
        # Bargaining AFTER queue processing, BEFORE fiscal: agreed
        # packages wait from the next day's processing, and any
        # staff-target change lands in the fiscal step only after
        # its package is enacted, never at agreement time.
        self._bargaining_rounds()
        self._fiscal_step()
        # Unilateral grievance penalties decay after the day's
        # grievance reads (20 days to clear a 0.02 penalty).
        for town in list(self.unilateral_penalty):
            v = round(self.unilateral_penalty[town]
                      - BUR_UNILATERAL_GRIEVANCE_DECAY, 4)
            if v <= 0:
                del self.unilateral_penalty[town]
            else:
                self.unilateral_penalty[town] = v

    def run(self, days: int) -> "GovernmentsWorld":
        for _ in range(days):
            self.step()
        return self

    # -- reporting helpers ----------------------------------------------
    def budgets(self) -> Dict[str, Dict[str, float]]:
        out = {}
        for gid, gov in self.governments.items():
            out[gid] = {"name": gov.name, "level": gov.level,
                        "holder": gov.holder.name,
                        "holder_influence": gov.holder.influence,
                        "holder_approval": round(gov.holder.approval, 3),
                        "start": gov.start_treasury,
                        "revenue": round(gov.revenue_total, 2),
                        "spending": round(gov.spending_total, 2),
                        "end": round(gov.treasury, 2),
                        "trust": round(gov.trust, 3)}
        return out

    def tax_payment_totals(self, day=None):
        """Day's tax-payment aggregates, single-sourced from the record.

        day defaults to the current day. tax_payers counts distinct
        enterprises that paid > 0 that day.
        """
        rows = getattr(self, "tax_payments", None) or []
        day = self.day if day is None else day
        day_rows = [r for r in rows if r.day == day]
        payers = {r.enterprise for r in day_rows
                  if r.tax_paid > 0 and r.enterprise}
        return {
            "tax_due_total": sum(r.tax_due for r in day_rows),
            "tax_paid_total": sum(r.tax_paid for r in day_rows),
            "tax_uncollected_total": sum(r.tax_uncollected for r in day_rows),
            "paid_country_total": sum(r.paid_country for r in day_rows),
            "paid_state_total": sum(r.paid_state for r in day_rows),
            "paid_county_total": sum(r.paid_county for r in day_rows),
            "paid_town_total": sum(r.paid_town for r in day_rows),
            "tax_payers": float(len(payers)),
        }

    def validate(self):
        checks: List[str] = []
        gaps: List[str] = []
        # Budgets reconcile.
        for gid, gov in self.governments.items():
            if not gov.reconciles():
                gaps.append(f"{gid}: budget does not reconcile")
            checks.append(f"{gov.name}: ${gov.start_treasury:,.0f} + "
                          f"${gov.revenue_total:,.0f} - ${gov.spending_total:,.0f} "
                          f"= ${gov.treasury:,.0f}")
        if getattr(self, "lane_e_rows", None) and not self.lane_e_trace()["proved"]:
            gaps.append("lane_e fiscal trace identity broken")
        # Every town exactly one county / state / country, per
        # registry entry (first-entry checks read exactly as before).
        for entry in self._registry().entries.values():
            for town, cid in entry.town_county.items():
                if town not in entry.county_towns[cid]:
                    gaps.append(f"{town}: county mapping inconsistent")
                if town not in self.governments[entry.state_id].towns:
                    gaps.append(f"{town}: not in {entry.state_name}")
                if town not in self.governments[entry.government_id].towns:
                    gaps.append(f"{town}: not in {entry.name}")
        # No duplicated names across geography + characters + new holders.
        names = [g[2] for g in GEOGRAPHY] + [c[1] for c in CHARACTERS] + \
                [gov.holder.name for gov in self.governments.values()
                 if gov.holder.entity_id not in {c[0] for c in CHARACTERS}]
        if len(names) != len(set(names)):
            gaps.append("duplicated geography/character/holder name")
        # Routed permits all have a routing level and authority.
        for app in self.routed_permits:
            if app.routing_level not in ("town", "county", "state", "country"):
                gaps.append(f"{app.entity_id}: bad routing level")
            if app.authority_id not in self.governments:
                gaps.append(f"{app.entity_id}: unknown authority")
            if app.status not in ("pending", "delayed", "approved",
                                  "approved_with_conditions", "denied"):
                gaps.append(f"{app.entity_id}: unknown status")
        # Grievance aggregation reconciles (weighted average, by construction).
        for cid in COUNTY_TOWNS:
            wg = self.county_grievance(cid)
            towns = COUNTY_TOWNS[cid]
            # Validator recomputes with the same live weights
            # county_grievance used (pinned-reader lane, same
            # commit); zero-people county expects 0.0.
            weights = self._grievance_weights(towns, TOWN_POPULATION)
            wtotal = sum(weights[t] for t in towns)
            expect = (sum(self.town_grievance(t) * weights[t]
                          for t in towns) / wtotal
                      if wtotal else 0.0)
            # Town and county grievances are both rounded to 4
            # decimals, so allow rounding-level tolerance, not 1e-6.
            if abs(wg - expect) > 1e-3:
                gaps.append(f"{cid}: county grievance does not aggregate")
            checks.append(f"{COUNTY_NAME[cid]} grievance {wg:.3f} "
                          f"(towns {', '.join(towns)})")
        checks.append(f"country grievance {self.country_grievance():.3f}")
        # Policy change, if any, has trigger and effect.
        for ch in self.policy_changes:
            if "trigger" not in ch or "old" not in ch or "new" not in ch:
                gaps.append("policy change missing trigger/effect")
            checks.append(f"policy change day {ch['day']}: {ch['policy']} "
                          f"{ch['old']} -> {ch['new']} ({ch['trigger']})")
        # Bureaucracy: queue identity per authority — every item
        # enqueued is either executed or still queued, none lost,
        # none duplicated (delayed re-reviews count as both an
        # execution of the old item and an enqueue of the new one).
        # Package identity: an enacted package's entries are all
        # applied (whole or not at all), and every package_id in a
        # policy change names a recorded package.
        pkg_ids = {p.package_id for p in self.packages}
        for gid, gov in self.governments.items():
            if gov.queue_enqueued != gov.queue_executed + len(gov.queue):
                gaps.append(f"{gid}: queue identity broken "
                            f"(enqueued {gov.queue_enqueued} != "
                            f"executed {gov.queue_executed} + queued "
                            f"{len(gov.queue)})")
            if gov.staff < 0 or gov.staff_target < 0:
                gaps.append(f"{gid}: negative staff")
            checks.append(f"{gov.name}: staff {gov.staff:.0f}/{gov.staff_target:.0f}, "
                          f"queue {len(gov.queue)} items "
                          f"({gov.queue_cost():.0f} staff-days), "
                          f"enqueued {gov.queue_enqueued}, "
                          f"executed {gov.queue_executed}, "
                          f"wages ${gov.wages_total:,.0f}")
        for pkg in self.packages:
            if pkg.status == "enacted" and pkg.day_enacted is None:
                gaps.append(f"{pkg.package_id}: enacted without a day")
        for ch in self.policy_changes:
            pid = ch.get("package_id")
            if pid is not None and pid not in pkg_ids:
                gaps.append(f"policy change day {ch['day']}: unknown "
                            f"package_id {pid}")
        # TC13 tax-payment identity: for each stepped day, the sum of
        # per-enterprise tax_paid equals the fiscal-step tax revenue
        # credited to treasuries that day, and every row satisfies
        # tax_due == tax_paid + tax_uncollected.
        _tax_rows = getattr(self, "tax_payments", None) or []
        _rev_by_day = getattr(self, "fiscal_tax_revenue_by_day", None) or {}
        for _day in sorted({r.day for r in _tax_rows}):
            _day_rows = [r for r in _tax_rows if r.day == _day]
            _paid = sum(r.tax_paid for r in _day_rows)
            _credited = sum((_rev_by_day.get(_day) or {}).values())
            if abs(_paid - _credited) > 1e-6:
                gaps.append(f"day {_day}: tax paid {_paid:.6f} != "
                            f"treasury fiscal credit {_credited:.6f}")
            for _r in _day_rows:
                if abs(_r.tax_due - (_r.tax_paid + _r.tax_uncollected)) > 1e-6:
                    gaps.append(f"day {_day}: {_r.operation} tax_due "
                                f"{_r.tax_due:.6f} != paid {_r.tax_paid:.6f} "
                                f"+ uncollected {_r.tax_uncollected:.6f}")
                    break
            # :23639 per-level paid split: for each level, the sum of
            # the rows' paid_<level> must equal that level's treasury
            # fiscal credit for the day. The credit side is measured
            # from treasury revenue_total deltas, not copied from the
            # rows, so a row-field forgery cannot pass by construction.
            # Row-internal identity: the four paid_* fields must sum
            # to tax_paid. TOL 1e-6, same predicate in the tax
            # recomputation. Days with rows only -- a credit-only day
            # is the coverage reader's orphaned credit, not a
            # per-level gap, so the two checks never double-count.
            _rev_day = _rev_by_day.get(_day) or {}
            for _lv, _fld in (("country", "paid_country"),
                              ("state", "paid_state"),
                              ("county", "paid_county"),
                              ("town", "paid_town")):
                _lvl_paid = sum(getattr(_r, _fld) for _r in _day_rows)
                _lvl_cred = _rev_day.get(_lv) or 0.0
                if abs(_lvl_paid - _lvl_cred) > 1e-6:
                    gaps.append(f"day {_day}: tax {_fld} {_lvl_paid:.6f} "
                                f"!= treasury fiscal credit {_lv} "
                                f"{_lvl_cred:.6f}")
            for _r in _day_rows:
                _split = (_r.paid_country + _r.paid_state
                          + _r.paid_county + _r.paid_town)
                if abs(_split - _r.tax_paid) > 1e-6:
                    gaps.append(f"day {_day}: {_r.operation} paid_country + "
                                f"paid_state + paid_county + paid_town "
                                f"{_split:.6f} != tax_paid {_r.tax_paid:.6f}")
            checks.append(f"day {_day}: tax due "
                          f"{sum(r.tax_due for r in _day_rows):,.2f}, paid "
                          f"{_paid:,.2f}, uncollected "
                          f"{sum(r.tax_uncollected for r in _day_rows):,.2f}")
        # :23632 tax-coverage reader: every (day, operation) the fiscal
        # step taxed (the per-day census) must have a row, and a day
        # with a nonzero treasury fiscal credit but no rows is an
        # orphaned credit. The census is written by the fiscal step
        # itself, never derived from the rows (deriving the expected
        # set from the rows would self-verify). TOL 1e-6, same
        # predicate in the tax recomputation.
        _census = getattr(self, "tax_census_by_day", None) or {}
        _row_keys = {(r.day, r.operation) for r in _tax_rows}
        _row_days = {r.day for r in _tax_rows}
        _row_due = {}
        for _r in _tax_rows:
            _k = (_r.day, _r.operation)
            _row_due[_k] = _row_due.get(_k, 0.0) + _r.tax_due
        for _day in sorted(_census):
            for _op, _due in sorted(_census[_day].items()):
                if (_day, _op) not in _row_keys:
                    gaps.append(f"tax coverage day {_day}: operation "
                                f"{_op} in taxable census but no tax "
                                f"row (expected due {_due:.6f})")
                elif abs(_due - _row_due[(_day, _op)]) > 1e-6:
                    # :23632 fix (a): census due must equal the row
                    # due. A consistent forgery that moves due and
                    # uncollected together passes the row identity
                    # (due == paid + uncollected) but not this.
                    gaps.append(f"tax coverage day {_day}: operation "
                                f"{_op} census due {_due:.6f} != tax "
                                f"row due {_row_due[(_day, _op)]:.6f}")
        for _day in sorted(_rev_by_day):
            if _day in _row_days:
                continue
            _credited = sum((_rev_by_day.get(_day) or {}).values())
            if abs(_credited) > 1e-6:
                gaps.append(f"tax coverage day {_day}: treasury fiscal "
                            f"credit {_credited:.6f} with no tax rows "
                            f"(orphaned credit)")
        # :23632 fix (a2): uncollected is due - paid and paid =
        # min(due, cash) <= due, so a genuine row never has
        # uncollected < 0. A negative uncollected is a forgery
        # (the both-consistent NEG direction).
        for _r in _tax_rows:
            if _r.tax_uncollected < -1e-6:
                gaps.append(f"tax coverage day {_r.day}: operation "
                            f"{_r.operation} tax_uncollected "
                            f"{_r.tax_uncollected:.6f} < 0")
        # :23632 fix (b): per-(company, day) fiscal-paid ledger
        # anchor. The ledger is written by the same fiscal step as
        # the rows, but it sums paid per company, so deleting a
        # row + its census + its credit (triple-delete) leaves the
        # ledger above the rows. The forward check fires ONLY where
        # the census cannot already see the deletion: a (company,
        # day) the census vouches for (its op is in the census
        # that day) is already caught by the absent-op rule, so
        # the anchor never double-counts a census-visible deletion
        # -- unless rows exist for the pair (:23639 fix, panel
        # 3835-3881 Q2): the census records due only, never paid,
        # so a paid-amount forgery on a vouched pair with rows
        # present must still be compared, keyed on (day, op).
        # — R-COVERAGE (a)/(b)/(c) keep their 16/1/16 counts and
        # the 31 existing tests keep passing. A company owns
        # exactly one source op (CompanyRegistry.by_source), so
        # vouching is exact. A missing ledger record (pre-fix
        # checkpoint resume) skips the anchor entirely, like the
        # census check. The reverse direction (rows with no ledger
        # entry) fires unscoped: the rows themselves prove the
        # payment, and no ruled shape deletes a ledger entry.
        _ledger = getattr(self, "tax_fiscal_paid_by_company_day", None)
        if _ledger is not None:
            _paid_by_company_day = {}
            for _r in _tax_rows:
                if not _r.enterprise:
                    continue
                _k = (_r.enterprise, _r.day)
                _paid_by_company_day[_k] = (
                    _paid_by_company_day.get(_k, 0.0) + _r.tax_paid)
            _vouched = set()
            _comp_op = {}
            _cw = getattr(getattr(self, "unified", None), "cw", None)
            _comp_reg = getattr(_cw, "company_registry", None)
            if _comp_reg is not None:
                for _day, _ops in _census.items():
                    for _op in _ops:
                        _c = _comp_reg.company_for_source(_op)
                        if _c is not None:
                            _vouched.add((_c.entity_id, _day))
                            _comp_op[_c.entity_id] = _op
            for _day in sorted(_ledger):
                for _comp, _led in sorted(_ledger[_day].items()):
                    if (_comp, _day) in _vouched:
                        # :23639 fix (panel 3835-3881 Q2): the
                        # anchor is scoped off for a vouched pair
                        # ONLY when no row exists for the pair.
                        # A paid-amount forgery on a vouched pair
                        # with rows present is invisible to the
                        # census (due only, never paid), so the
                        # anchor must compare. Rows-present is
                        # keyed on (day, op), NOT on enterprise:
                        # a blanked enterprise still leaves the
                        # row present. Rows-absent stays silent
                        # here -- (a) absent-op already fires.
                        _op = _comp_op.get(_comp)
                        if _op is None or (_day, _op) not in _row_keys:
                            continue
                    _rows_paid = _paid_by_company_day.get((_comp, _day), 0.0)
                    if abs(_led - _rows_paid) > 1e-6:
                        gaps.append(f"tax coverage day {_day}: company "
                                    f"{_comp} fiscal paid ledger "
                                    f"{_led:.6f} != tax rows paid "
                                    f"{_rows_paid:.6f}")
            for (_comp, _day), _rows_paid in sorted(
                    _paid_by_company_day.items()):
                if _day not in _ledger or _comp not in _ledger[_day]:
                    if abs(_rows_paid) > 1e-6:
                        gaps.append(f"tax coverage day {_day}: company "
                                    f"{_comp} tax rows paid "
                                    f"{_rows_paid:.6f} with no fiscal "
                                    f"paid ledger entry")
        # :23646 fix 2 (second fix-first panel, register 3963-3986
        # Q1): due-vs-spot recomputation against the RECORDED
        # charge-time rate sum. The flat due for (day, op) must equal
        # rate_sum_recorded(day, country, town) x the op's prior-day
        # netted margin, recomputed from spot_margin_rows (booking
        # rows only, day == row day - 1, missing -> 0.0). The rate
        # moves live (0.11 -> 0.09 day 39 -> 0.085 day 40); a
        # hardcoded 0.11 misprices every post-change day. A missing
        # record skips that (day, op) (RATE-HISTORY-UNAVAILABLE,
        # ruled ceiling). A post-hoc due forgery that moves due +
        # uncollected + census together passes every other reader;
        # the spot rows disagree by exactly the forged amount. TOL
        # 1e-6, same predicate in the tax recomputation.
        _fm_cw = getattr(getattr(self, "unified", None), "cw", None)
        _fm_spot = getattr(_fm_cw, "spot_margin_rows", None) or []
        _fm_netted = {}
        for _s in _fm_spot:
            if str(_s.get("true_up", "")) != "":
                continue
            _sk = (int(_s.get("day", -1)), str(_s.get("operation_id", "")))
            _fm_netted[_sk] = (_fm_netted.get(_sk, 0.0)
                               + float(_s.get("margin_paid_to_company", 0.0)))
        _fm_rates = getattr(self, "tax_rate_sum_by_day", None) or {}
        # :23646 fix 3 (third fix-first panel, register 3987-3994
        # Q1): the rate-record key comes from the OP, never from
        # the tax row. Fix 2 took (country, town) from the attacked
        # row itself, so a relabelled town + a due forged to that
        # town's recorded rate passed every reader (TOWN-RELABEL,
        # ledger 440). Registry trusted, rows not: town from
        # cw.operations[op].town (direct dict lookup, never a scan
        # of tax/spot rows — a zero-due duplicate row with a forged
        # town flips a scanned key while invisible to the summed
        # census compare), country from the town->country map
        # (country_registry.country_of_town via self._registry()).
        # Spot rows never govern the key. Op absent from
        # cw.operations (closed op, historical rows persist) ->
        # SKIP, counted in _fm_skipped_closed. Unattributed town ->
        # fail loud (gap), never a silent PRIMARY_COUNTRY_ID
        # fallback. Missing record -> skip (RATE-HISTORY-
        # UNAVAILABLE, ruled ceiling). TOL 1e-6, same predicate in
        # the tax recomputation.
        _fm_ops = getattr(_fm_cw, "operations", None) or {}
        _fm_reg = self._registry()
        _fm_skipped_closed = 0
        for (_day, _op), _due in sorted(_row_due.items()):
            _op_obj = _fm_ops.get(_op)
            if _op_obj is None:
                _fm_skipped_closed += 1
                continue
            _town = _op_obj.town
            _country = _fm_reg.country_of_town(_town)
            if _country is None:
                gaps.append(f"tax coverage day {_day}: operation {_op} "
                            f"town {_town} has no country record")
                continue
            _rate = (_fm_rates.get(_day) or {}).get(_country, {}).get(_town)
            if _rate is None:
                continue
            _expected = _rate * _fm_netted.get((_day - 1, _op), 0.0)
            if abs(_due - _expected) > 1e-6:
                # Panel #4 Q2(7) pin: the second number is _expected
                # (rate x prior-day netted), labelled "prior-day
                # netted" for historical reasons. Pinned as-is:
                # correcting it would churn every asserted string
                # in the tests + live probes + forge scripts for
                # zero detection value; V==R holds and the compared
                # value is _expected.
                gaps.append(f"tax coverage day {_day}: operation {_op} "
                            f"flat due {_due:.6f} != {_rate:g} x prior-day "
                            f"netted {_expected:.6f}")
        if _fm_skipped_closed:
            checks.append(f"tax coverage skipped {_fm_skipped_closed} "
                          f"closed-op (day, operation) rows (operation "
                          f"absent from the registry)")
        # R1 follow-up lane 3-1-1 (panel 4281-4299 Q1): rate-history
        # replay. The §3.1 flat-due check above recomputes the
        # expected due from the RECORDED charge-time rate sum, so a
        # pre-fiscal lowering of the rate SOURCE moves record and
        # charge together and escapes (R1 probe: halved source rate
        # 0.11 -> 0.055 escapes with zero gaps; escaped day-360 tax
        # 757.3008403238555). This reader replays the enacted rate
        # history instead: construction-time defaults from the
        # registry entry.tax_rates, advanced forward through the
        # append-only policy_changes log (sole writer
        # _apply_policy_change), and compares the replayed rate sum
        # per (day, country, town) against the recorded sum. A
        # source patch bypassing enactment leaves policy_changes
        # silent, so replay vs record diverges and the gap fires.
        # A change enacted on day D lands before the day-D fiscal
        # step (step(): _maybe_policy_change + _bargaining_rounds
        # run before _fiscal_step), so it applies from day D onward.
        # State/county legs have no enactment log (fixed
        # entry.tax_rates): registry tax_rates are fixed
        # construction data; a forge there is construction-data
        # forgery, outside §3.1's remit. policy_changes keys
        # "{level} {policy}" carry no government id: the government
        # is resolved from the paired policy_change GovEvent
        # (government name + day + "{policy} {old} -> {new}" in the
        # reason text). Events are consumed in order; policy_changes
        # and gov_events are appended together in
        # _apply_policy_change, so order matches even when two
        # governments change the same policy on the same day. A
        # change with no matching event is skipped for its scope
        # from its day onward, never silently passed. A forge
        # rewriting policy state + policy_changes consistently is
        # indistinguishable from legitimate bargaining; enacted cuts
        # are logged and pass §3.1 by design. Gaps only — no check
        # string, so a clean run is byte-identical to the pre-lane
        # output. TOL 1e-6, same predicate in the tax recomputation.
        _r1_rates = getattr(self, "tax_rate_sum_by_day", None) or {}
        _r1_reg = self._registry()
        _r1_changes = sorted(
            (c for c in (self.policy_changes or [])
             if str(c.get("policy", "")) in (
                 "country base_tax_rate", "town local_fee")),
            key=lambda c: int(c.get("day", 0)))
        _r1_events = []
        for _ev in (getattr(self, "gov_events", None) or []):
            if getattr(_ev, "kind", None) != "policy_change":
                continue
            _r1_events.append([int(getattr(_ev, "day", 0)),
                               str(getattr(_ev, "name", "")),
                               str(getattr(_ev, "reason", "") or "")])
        _r1_gov_by_name = {}
        for _gid, _gov in self.governments.items():
            _r1_gov_by_name[_gov.name] = (_gid, _gov.level)
        _r1_cleg = {}
        _r1_tleg = {}
        for _cid, _entry in _r1_reg.entries.items():
            _r1_cleg[_cid] = float(_entry.tax_rates["country"])
            for _town in _entry.towns:
                _r1_tleg[(_cid, _town)] = float(_entry.tax_rates["town"])
        _r1_skip_country = {}
        _r1_skip_town = {}
        _r1_ci = 0
        for _day in sorted(_r1_rates):
            while (_r1_ci < len(_r1_changes)
                   and int(_r1_changes[_r1_ci].get("day", 0)) <= _day):
                _ch = _r1_changes[_r1_ci]
                _r1_ci += 1
                _pol = str(_ch.get("policy", ""))
                _bare = _pol.split(" ", 1)[1]
                _cday = int(_ch.get("day", 0))
                _new = float(_ch.get("new", 0.0))
                _old = _ch.get("old")
                _resolved = None
                for _ei, (_eday, _ename, _ersn) in enumerate(_r1_events):
                    if _eday != _cday or not _ename.endswith(" " + _bare):
                        continue
                    if f"{_bare} {_old} -> {_new}" not in _ersn:
                        continue
                    _resolved = _ename[: -len(" " + _bare)]
                    del _r1_events[_ei]
                    break
                if _resolved is None or _resolved not in _r1_gov_by_name:
                    if _pol == "country base_tax_rate":
                        for _cid in _r1_reg.entries:
                            _r1_skip_country[_cid] = min(
                                _r1_skip_country.get(_cid, _cday), _cday)
                    else:
                        for _cid, _entry in _r1_reg.entries.items():
                            for _town in _entry.towns:
                                _r1_skip_town[(_cid, _town)] = min(
                                    _r1_skip_town.get((_cid, _town), _cday),
                                    _cday)
                    continue
                _gid, _level = _r1_gov_by_name[_resolved]
                if _pol == "country base_tax_rate" and _level == "country":
                    for _cid, _entry in _r1_reg.entries.items():
                        if _entry.government_id == _gid:
                            _r1_cleg[_cid] = _new
                elif _pol == "town local_fee" and _level == "town":
                    for _cid, _entry in _r1_reg.entries.items():
                        for _town in _entry.towns:
                            if _entry.town_government_id(_town) == _gid:
                                _r1_tleg[(_cid, _town)] = _new
                else:
                    if _pol == "country base_tax_rate":
                        for _cid in _r1_reg.entries:
                            _r1_skip_country[_cid] = min(
                                _r1_skip_country.get(_cid, _cday), _cday)
                    else:
                        for _cid, _entry in _r1_reg.entries.items():
                            for _town in _entry.towns:
                                _r1_skip_town[(_cid, _town)] = min(
                                    _r1_skip_town.get((_cid, _town), _cday),
                                    _cday)
            for _country in sorted(_r1_rates[_day]):
                _entry = _r1_reg.entries.get(_country)
                if _entry is None:
                    continue
                _state = float(_entry.tax_rates["state"])
                _county = float(_entry.tax_rates["county"])
                for _town in sorted(_r1_rates[_day][_country]):
                    if (_country, _town) not in _r1_tleg:
                        continue
                    if (_day >= _r1_skip_country.get(_country, 1 << 30)
                            or _day >= _r1_skip_town.get(
                                (_country, _town), 1 << 30)):
                        continue
                    _exp = (_r1_cleg[_country] + _state + _county
                            + _r1_tleg[(_country, _town)])
                    _rec = _r1_rates[_day][_country][_town]
                    if abs(_exp - _rec) > 1e-6:
                        gaps.append(
                            f"tax coverage day {_day}: rate history "
                            f"{_country} {_town} expected {_exp:g} != "
                            f"recorded {_rec:g}")
        # New-data lane (panel 4064-4078 Q1-Q5): independent
        # actual-output record cross-check. The record is written by
        # _merge_day at booking time from food_actual_prev / capacity
        # -- never from spot_margin_rows -- so a post-booking forgery
        # of the spot row cannot move the record. Iterate the
        # RECORD's keys (town/country at write time, no op lookup):
        # op-deletion cannot swallow the gap (Q4 condition). At most
        # one gap per record entry. A missing rate record never gates
        # this check (Q5): it reads no rate record. TOL 1e-6, same
        # predicate in the tax recomputation.
        _aod = getattr(_fm_cw, "actual_output_by_day", None) or {}
        _aod_spot_due = {}
        for _s in _fm_spot:
            if str(_s.get("true_up", "")) != "":
                continue
            _ak = (int(_s.get("day", -1)), str(_s.get("operation_id", "")))
            _aod_spot_due[_ak] = (_aod_spot_due.get(_ak, 0.0)
                                  + float(_s.get("margin_due", 0.0)))
        _aod_spot_sold = {}
        for _s in _fm_spot:
            if str(_s.get("true_up", "")) != "":
                continue
            _ak = (int(_s.get("day", -1)), str(_s.get("operation_id", "")))
            _sq, _mos, _mpfc = _aod_spot_sold.get(_ak, (0.0, 0.0, 0.0))
            _aod_spot_sold[_ak] = (
                _sq + float(_s.get("sold_qty", 0.0)),
                _mos + float(_s.get("margin_on_sold", 0.0)),
                _mpfc + float(_s.get("margin_paid_to_company", 0.0)))
        _aod_max_tax_day = max((_d for (_d, _o) in _row_due), default=0)
        # New-data tombstone fix (re-rule panel 4265-4280 Q1(a)):
        # {op: (closure_day, reason)} from the timeline (record data,
        # never cw.operations). A closed op gets no TaxPayment row for
        # the fiscal day after its last booking, so branch 3 must not
        # fire on the closure boundary. Bound is reason-dependent
        # (market.py _closure_reasons): input-starved closes BEFORE
        # _merge_day -> skip iff _fday >= closure_day; grain-starved /
        # bankruptcy close AFTER _merge_day -> skip iff _fday >
        # closure_day. Unrecognized reasons default to the pre-
        # _merge_day bound (>=). Branches 1+2 are never skipped.
        _aod_closed = {}
        for _e in list(getattr(_fm_cw, "timeline", None) or []):
            if getattr(_e, "kind", None) != "closure":
                continue
            _eid = str(getattr(_e, "entity_id", "") or "")
            if _eid and _eid not in _aod_closed:
                _aod_closed[_eid] = (int(getattr(_e, "day", 0)),
                                     str(getattr(_e, "reason", "") or ""))
        for _rday in sorted(_aod):
            for _rop in sorted(_aod[_rday]):
                _rent = _aod[_rday][_rop]
                _actual = float(_rent.get("actual", 0.0))
                if _actual <= 0.0:
                    continue
                _mrate = float(_rent.get("margin_rate", 0.0))
                _fday = int(_rday) + 1
                _claimed = float(_row_due.get((_fday, _rop), 0.0))
                _aod_cb = _aod_closed.get(_rop)
                _aod_skip_b3 = False
                if _aod_cb is not None:
                    _cday, _creason = _aod_cb
                    if (_creason.startswith("grain-starved")
                            or _creason.startswith("bankruptcy")):
                        _aod_skip_b3 = _fday > _cday
                    else:
                        _aod_skip_b3 = _fday >= _cday
                if (_rday, _rop) not in _aod_spot_due:
                    gaps.append(f"tax coverage day {_fday}: operation "
                                f"{_rop} actual-output booking row "
                                f"missing, actual {_actual:.6f} x "
                                f"margin_rate {_mrate:g}, claimed due "
                                f"{_claimed:.6f}")
                elif abs(_aod_spot_due[(_rday, _rop)]
                         - _actual * _mrate) > 1e-6:
                    gaps.append(f"tax coverage day {_fday}: operation "
                                f"{_rop} actual-output margin_due "
                                f"{_aod_spot_due[(_rday, _rop)]:.6f} != "
                                f"actual {_actual:.6f} x margin_rate "
                                f"{_mrate:g}")
                elif (_mrate > 0.0 and _fday <= _aod_max_tax_day
                      and (_fday, _rop) not in _row_due
                      and not _aod_skip_b3):
                    gaps.append(f"tax coverage day {_fday}: operation "
                                f"{_rop} actual-output tax row missing, "
                                f"actual {_actual:.6f} x margin_rate "
                                f"{_mrate:g}, claimed due 0.000000")
        # R2 follow-up lane (panel 4281-4299 Q2): sold-legs
        # cross-check, separate `if` after branch 2 -- never an
        # elif. The record's sold legs are written at booking time
        # from the same computed values as the spot row, so a
        # post-booking forgery of the spot row (lower paid, inflate
        # on_sold, margin_due unchanged -- the R2 escape shape)
        # cannot move the record. The check fires only where the
        # margin_due check (branch 2) passes: a margin_due mismatch
        # is already branch 2's gap, and a moved/deleted row is
        # already branch 1/2's gap, so gating on branch 2 passing
        # keeps the tombstone grid's gap counts unchanged. The
        # record is the anchor: spot legs vs record legs, TOL 1e-6,
        # same predicate in the tax recomputation. At most one gap
        # per record entry, naming all three sold legs.
        for _rday in sorted(_aod):
            for _rop in sorted(_aod[_rday]):
                _rent = _aod[_rday][_rop]
                if (_rday, _rop) not in _aod_spot_sold:
                    continue
                if ("sold_qty" not in _rent
                        or "margin_on_sold" not in _rent
                        or "margin_paid_to_company" not in _rent):
                    continue
                _actual = float(_rent.get("actual", 0.0))
                _mrate = float(_rent.get("margin_rate", 0.0))
                if (abs(_aod_spot_due.get((_rday, _rop), 0.0)
                        - _actual * _mrate) > 1e-6):
                    continue
                _sq, _mos, _mpfc = _aod_spot_sold[(_rday, _rop)]
                _rsq = float(_rent.get("sold_qty", 0.0))
                _rmos = float(_rent.get("margin_on_sold", 0.0))
                _rmpfc = float(_rent.get("margin_paid_to_company", 0.0))
                if (abs(_sq - _rsq) > 1e-6 or abs(_mos - _rmos) > 1e-6
                        or abs(_mpfc - _rmpfc) > 1e-6):
                    _fday = int(_rday) + 1
                    gaps.append(
                        f"tax coverage day {_fday}: operation {_rop} "
                        f"{_rent.get('country', '')} "
                        f"{_rent.get('town', '')} sold legs mismatch: "
                        f"sold_qty spot {_sq:.6f} != record {_rsq:.6f}; "
                        f"margin_on_sold spot {_mos:.6f} != record "
                        f"{_rmos:.6f}; margin_paid_to_company spot "
                        f"{_mpfc:.6f} != record {_rmpfc:.6f}")
        # Unified backbone validation (permits, grid, graduates, workforce).
        passed, uchecks, ugaps = self.unified.validate()
        checks.extend(uchecks)
        gaps.extend(ugaps)
        checks.append(f"routed permits: {len(self.routed_permits)}, "
                      f"governments: {len(self.governments)}")
        return len(gaps) == 0, checks, gaps
