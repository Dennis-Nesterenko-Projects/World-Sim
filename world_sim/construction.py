"""Construction loop for World-Sim's emergent generator.

This closes a documented gap in ``world_sim/emergent_generation.py``:
there, enterprises appeared instantly at full capacity when demand /
margin / labour / energy / water / resource checks passed, wealth
was only a threshold, tools were only a population final good, and
energy/water were town supply numbers with no producer behind them.

Here, nothing operating appears instantly.  The rules, all documented
so they can be tuned rather than hidden:

* CONSTRUCTION PHASE.  A candidate that passes the old formation
  checks becomes a construction SITE, not an operating enterprise.
  Required materials per unit of planned capacity:
  lumber 0.40, metal 0.30, housing_material 0.50.
  Required tools: 0.50 per planned worker.
  Required construction labour: the planned workforce itself, split
  70% labourers / 30% skilled, recruited from the town pool
  (displaced workers first, then free labour). When free skilled
  labour is short, the hire takes the skilled available and covers
  the shortfall with labourers, headcount unchanged (TC14 redesign
  Q9, register 4184-4200).
  Build duration by planned capacity: <=10 -> 2 days, <=20 -> 4 days,
  >20 -> 6 days.  Each day a site may advance one day only if it
  can take that day's share of materials and tools from the country
  materials stock and can pay that day's material + wage cost from
  capital.  Otherwise it STALLS: progress pauses, the site remains,
  and the stall reason is logged.  On completion the construction
  workers transfer to operating workers.
* CAPITAL, ACTUALLY SPENT.  Capital starts at $10,000 (community
  savings, a primitive, not a free lunch).  It is increased each day
  by operating margins (capacity x margin, exactly as in the old
  generator, where margin already nets the $2/day wage) and
  decreased by construction material costs (at transform prices:
  lumber $7, metal $8, housing_material $16, tools $25), construction
  wages ($2/worker/day while building), and operating tool
  replenishment ($25/tool).  Wealth is therefore no longer only a
  threshold: the same pool is spent and replenished, and the run
  summary reports both totals.
* TOOLS AS A REAL INPUT.  An operating enterprise needs a tool
  stock of 0.50 tools per worker.  Tools wear at 0.02 tools per unit
  of capacity per day.  Tool factor: 1.0 if stock >= 25% of required,
  0.75 if stock is positive but below that, 0.50 if stock is zero.
  Tool stock is replenished daily from the country tools stock,
  which is itself replenished by operating tool-making enterprises
  (capacity = tools produced per day), limited by capital.
  BOOTSTRAP: the first tool-making enterprise in a country needs
  no construction tools (primitive hand tools) and opens with 5
  primitive tools, operating at 0.75 until its own production
  replenishes its stock.  Without this, no toolmaker could ever
  form, because no toolmaker would yet exist.
* WORKERS, STUDENTS, FACULTY FROM POPULATION.  A town's labour pool
  is 45% of its population, split 70% labourers / 30% skilled at
  the start.  Construction and operating workers are recruited
  from that pool, displaced workers first.  Newly opened
  enterprises train: training factor 0.50 on opening day, +0.15/day
  to 1.0 (about 4 days to full productivity).  Students are drawn
  from the non-labour population (population minus labour pool)
  and are NOT counted as workforce while studying.  Faculty are
  hired from the skilled pool (displaced skilled first, then free
  skilled, then graduates).  Graduates expand the skilled pool.
* MINES AND ENERGY AS ENTERPRISES.  Iron ore, coal and timber
  supply is no longer just a town dict: it is the sum of operating
  mine / timber-camp capacities, capped by total geological
  potential.  If a mine closes, its supply goes with it.  Energy
  usable supply in a town is 50 primitive units plus 20 units per
  unit of operating energy-enterprise capacity in that town.
  Energy enterprises burn coal (supplier: mine or coal potential).
  Mines and energy sites are exempt from the energy-cap check
  themselves (primitive extraction / generation), otherwise the
  first mine could never form.  Water remains a town potential cap
  -- honestly not yet produced by a water enterprise; see the run
  summary caveats.  Grain, herbs and fibre likewise remain
  potential-capped (farms / foraging), not mine-produced.
* ACADEMIA CONSTRUCTION.  Tutoring (stage 1) is informal and needs
  no site.  School, college and university stages each require a
  construction site: materials per student (lumber 0.05, metal
  0.02, housing_material 0.08), tools (faculty x 0.50 + students x
  0.01), construction workers (20 / 30 / 50), durations 4 / 6 /
  8 days.  On opening, students are drawn from the non-labour
  population and faculty are hired from the skilled pool, as above.
  Graduates and research then work as in the old generator, with
  Engineering research boosting tools productivity x1.10 after a
  3-day lag once output >= 10; other research loses 10% funding
  after 8 days unused.
* MATERIALS STOCK, FACILITY-ONLY.  The country materials pool is DELETED (materials-pool replacement, register 6087-6089); materials live in facility records only (warehouse lane: lumber/metal/tools/housing_material).  Sites, premises, maintenance and the lantern draw from warehouse stock, never from a country pool or any successor aggregate.

No voting system, no LLM call, no hardcoded ethnic / union /
faction names.  Names are generated from place + input/output or
sector + town + cause, as before.
"""

from __future__ import annotations
from world_sim.households import shadow_wage
from world_sim.neutral_gen import (
    PRIMARY_COUNTRY_ID,
)

import math
import os
import random
import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set, Tuple

from world_sim.emergent_generation import (
    ENERGY_PER_UNIT, FINAL_GOODS, LABOUR_SHARE, NEEDS, PROBLEM_FIELDS,
    RESEARCH_APPLY_AT, RESEARCH_FUNDING_FALL_AGE, RESEARCH_LAG,
    RESEARCH_RATE, RESOURCE_PRICES, STARVED_DAYS_TO_CLOSE, STARVED_RATIO,
    TOOLS_PRODUCTIVITY_BOOST, TRANSFORMS, UNMET_THRESHOLD,
    Department, LogEntry, ResearchGroup, Town, ValidationReport,
    _slug, _title,
)
from world_sim.planet_stocks import PHASE_FRACTIONS, PHASE_NAMES
from world_sim.population_groups import PopulationGroup
from world_sim.wage_service import published_blended_wage as _wage_for
from world_sim.wage_service import published_mean_wage as _wage_mean
from world_sim.world_state import town_water_supply

# ---------------------------------------------------------------- constants
# Materials-pool replacement (register 6087-6089): the country
# materials pool and its seed stock are DELETED, not emptied.
# Lumber/metal/tools/housing_material stock lives in facility
# records only (warehouse lane); no aggregate stock dict exists
# anywhere. The sole named exemption is the legacy-migration
# pending dict (_legacy_materials_pending), which has no draw
# reader and drains into same-country facilities at step top.
# Lumber+metal warehouse lane: delivery fee is 25% of the clearing
# price per unit (housing precedent, register 4355-4363).
# Break-even against the _transfer tax: fee >= clearing * t /
# (1 - t); at the canonical total tax rate 0.11 the break-even is
# 12.4% of clearing, so 25% leaves the warehouse a small margin
# on every sale and its cash grows instead of bleeding to zero.
# Flat per-facility capacity (units of one good) bounds total
# warehouse stock by construction.
DELIVERY_FEE_RATE = 0.25
WAREHOUSE_CAPACITY_UNITS = 100.0
# Refuse lane (pool-programme item #4): per-(facility, stream)
# disposal capacity, mirroring WAREHOUSE_CAPACITY_UNITS.
DISPOSAL_CAPACITY_UNITS = 100.0
WAREHOUSE_SEED_CASH = 1000.0
# Materials per unit of planned capacity.
MAT_PER_CAP = {"lumber": 0.40, "metal": 0.30, "housing_material": 0.50}
MAT_PRICES = {"lumber": 7.0, "metal": 8.0, "housing_material": 16.0, "tools": 25.0}
TOOLS_PER_WORKER = 0.50
TOOL_WEAR_PER_CAP = 0.02
SKILLED_SHARE = 0.30
# TC14 eighth fix-first Q4: the pool shed leaves this much
# headroom below the labour pool, absorbing same-day hiring
# by subsystems that step after construction (services,
# governments, courts, transport, market), which _recruit
# cannot gate. Shed workers are re-recruitable (displaced
# first), so the headroom also feeds the Q9 build queue.
_POOL_SHED_HEADROOM = 30.0
TRAINING_START = 0.50
TRAINING_STEP = 0.15
# Step 3 ruling 9: timber leaves MINED_RESOURCES (mines no longer
# produce timber; EC-3 forest stock is the ONE timber source).
# Timber CAMPS are still mine-kind operations, so every loop that
# enumerates mine-kind operations uses MINE_OPERATION_RESOURCES
# (the old MINED_RESOURCES membership) — only the geological
# seam set above loses timber. No-planet-stocks runs keep the
# legacy min(caps, town potentials) timber rule (Q2 fallback).
MINE_OPERATION_RESOURCES = {"iron_ore", "coal", "timber"}
# Transform-16020 (panel Q2(a)): the six transform inputs with
# producers. Herbs/fibre stay unpaid (no producer kind exists).
_T16_IN_SCOPE_INPUTS = ("grain", "coal", "iron_ore", "timber", "metal", "lumber")
MINE_OUTPUTS = {"iron_ore": "Mine", "coal": "Mine", "timber": "Timber Camp"}
# --- energy grid constants (documented in run summary) ---
WHOLESALE_PRICE = 4.0  # $/energy unit, generator -> distributor
RETAIL_PRICE = 6.0  # $/energy unit, distributor -> consumers
POP_POWER_PER_CAPITA = 0.001  # town consumer power demand per person/day
GRID_MAINTENANCE_THRESHOLD = 0.35  # condition at/below which maintenance is attempted
GRID_CONDITION_DECAY_GEN = 0.04  # condition/day for generators
GRID_CONDITION_DECAY_LINE = 0.02  # condition/day for lines
# Generator types: fuel, fuel_per_output, average capacity factor, construction metal per capacity.
# solar/wind/hydro are renewable (no fuel); coal is non-renewable.
# gas is listed but has no gas potential in these towns, so it never scores.
GENERATOR_TYPES = {
    "coal": {"fuel": "coal", "fuel_per_output": 0.5, "cf_avg": 1.0, "metal_per_cap": 0.30, "renewable": False},
    "solar": {"fuel": None, "fuel_per_output": 0.0, "cf_avg": 0.55, "metal_per_cap": 0.30, "renewable": True},
    "wind": {"fuel": None, "fuel_per_output": 0.0, "cf_avg": 0.50, "metal_per_cap": 0.30, "renewable": True},
    "hydro": {"fuel": None, "fuel_per_output": 0.0, "cf_avg": 0.75, "metal_per_cap": 0.50, "renewable": True},
    "gas": {"fuel": "gas", "fuel_per_output": 0.5, "cf_avg": 1.0, "metal_per_cap": 0.30, "renewable": False},
}
WATER_PER_UNIT = 0.3
# Capital-pool replacement: distributor sponsor cash gate, carried
# from market.DISTRIBUTOR_SEED (market.py:213) -- the
# _form_distributor rule verbatim. Never re-valued (O7).
DISTRIBUTOR_SPONSOR_MIN_CASH = 500.0
# Grid F1 reserve dial (register 6275): 1/median(delivered/healthy_cap)
# over post-D F0 surplus town-snapshots (healthy/demand incl wf0 > 1,
# F5 both seeds 360+720 pooled, n=10, median 0.805883786363518).
# One dial, one run, never iterated to closure/fleet (O7).
GRID_F1_DIAL = 1.2408737052676229
# --- production-scaling calibration constants (SETT item 14, A6) ---
# PROBE values only: final values come from calibration runs filed
# with spoilage-adjusted justification BEFORE the acceptance run.
# They are signal-definition constants, not thresholds: the gap bar
# UNMET_THRESHOLD = 10.0 (emergent_generation.py) never moves.
COVER_DAYS = 30  # calibrated: grid showed 15/30/60 nearly identical at 0.10
STEP_FRACTION = 0.10  # CALIBRATED (see calibration filing): 0.175/0.25 collapse
# Grain spoilage mirror of food_chain.GRAIN_SPOILAGE_PER_DAY (0.5%/day,
# food_chain.py:97). No runtime import (food_chain imports this module);
# tests/test_production_diagnostics.py asserts the two stay equal.
GRAIN_SPOILAGE_PER_DAY = 0.005
# Starvation-clock grace floor (SETT item 14, A5): grace = construction
# duration, floored at 30 days. Recorded on the operation at opening;
# the clock itself lives in food_chain.py (see grace_until_day).
STARVATION_GRACE_FLOOR_DAYS = 30
# --- water-capacity writer probe parameters (SETT item 14, A2, step 2) ---
# Sized in evidence/production/trio-production-evidence/calibration-filing.md from
# re-derived the first entry arithmetic (shortfall ~2542 units). Probe
# values: expansion is demand-proven only (a water block that day),
# costed from pool capital, capped per town per day.
WATER_EXPANSION_PER_DAY = 6.0  # supply units per town per blocked day
WATER_EXPANSION_COST_PER_UNIT = 5.0  # $ per supply unit, pool capital
ACADEMIA_SITE = {
    # stage: (students, faculty, construction workers, duration days)
    2: (100.0, 10.0, 20.0, 4),
    3: (300.0, 30.0, 30.0, 6),
    4: (600.0, 60.0, 50.0, 8),
}
# Construction-world academia thresholds: lower than the old
# generator's (15 enterprises / 300 workforce), because enterprises
# here take permit + build days instead of appearing instantly.
# Documented here and in the run summary, not hidden.
ACADEMIA_THRESHOLDS = {
    1: {"enterprises": 8, "workforce": 150, "wealth": 5000.0},
    2: {"wealth": 10000.0, "stage_age": 3},
    3: {"wealth": 20000.0, "stage_age": 3, "skilled_demand": 50.0},
    4: {"wealth": 30000.0, "stage_age": 3, "problems": 2},
}


def _duration_for(capacity: float) -> int:
    if capacity <= 10:
        return 2
    if capacity <= 20:
        return 4
    return 6


def _capacity_for(unmet: float, rng: random.Random) -> float:
    if unmet > 150:
        base = 25.0
    elif unmet > 50:
        base = 15.0
    else:
        base = 8.0
    return float(max(6.0, base + rng.choice([-2, 0, 2])))


def _scaled_capacity_for(gap: float, rng: random.Random,
                         labour_headroom: float, water_headroom: float,
                         land_ceiling: Optional[float] = None) -> float:
    """Proportional capacity step (production scaling §2.3).

    capacity = min(gap x STEP_FRACTION + noise, labour headroom,
    water headroom, land ceiling), floored at 6.0. The brakes are
    the existing ones (land ceiling, labour-pool gate, water gate,
    2-site cap at the call site); the step itself becomes a
    feedback: large-gap towns build large capacity, near-satisfied
    towns build small. The 6.0 floor matches _capacity_for; the
    call site's labour/water gates block formation when even the
    floor does not fit, exactly as before. Mines keep the banded
    _capacity_for (SETT Q5: mines already read end demand).
    """
    stepped = gap * STEP_FRACTION + rng.choice([-2, 0, 2])
    cap = min(stepped, labour_headroom, water_headroom)
    if land_ceiling is not None:
        cap = min(cap, land_ceiling)
    return float(max(6.0, cap))


# ---------------------------------------------------------------- entities
@dataclass
class COperation:
    """An operating enterprise in the construction world."""
    entity_id: str
    name: str
    town: str
    output: str
    inputs: Dict[str, float]
    capacity: float
    workforce: float
    labourers: float
    skilled: float
    price: float
    margin: float
    sector: str
    suppliers: Dict[str, str] = field(default_factory=dict)
    transport: str = ""
    age: int = 0
    starved_days: int = 0
    productivity_factor: float = 1.0
    training_factor: float = 1.0
    opened_day: int = 0
    # Production scaling (SETT item 14, A5): last day of starvation-clock
    # grace for a food processor, opened_day + max(site duration, 30).
    # 0 = no grace (non-food operations). Read by the closure clock
    # in food_chain.py: a site with day < grace_until_day never
    # closes for starvation; every read uses a getattr default of 0
    # so pre-trio checkpoints, which lack the field, close as before.
    grace_until_day: int = 0
    tool_stock: float = 0.0
    tool_required: float = 0.0
    kind: str = "enterprise"  # enterprise | mine | energy | generator | distributor
    resource: str = ""  # for mines: the resource produced
    formed_reason: str = ""
    generator_type: str = ""  # coal | solar | wind | hydro | gas, for generators
    power_factor: float = 1.0  # grid-delivered power factor, set daily by grid allocation
    condition: float = 1.0  # generator condition, 1.0 = new, falls with use
    cash: float = 0.0  # company cash for generator/distributor operations
    # Capital-pool replacement: the sponsor that funded this op's
    # site, carried from the site at _open_site ("" when the op was
    # created directly, e.g. in tests, or predates the replacement).
    sponsor_id: str = ""
    sponsor_kind: str = ""
    sponsor_rule: str = ""
    # TC14 seventh fix-first Q1(a)(ii) (register 4145-4160): input-ratio
    # throttle, set daily by _allocation_and_closures (1.0 = unthrottled).
    throttle_factor: float = 1.0
    # H1 E capture shadow: formation margin without wage term
    # + wage term per unit. Diagnostic only, never income.
    margin_without_wage: float = 0.0
    formation_wage_term: float = 0.0
    # BA2 producer finished-stock: link to the op's one
    # CFacility kind="producer" record (stock authority).
    # "" = not yet formed/migrated; no scalar stock mirror.
    producer_facility_id: str = ""

    @property
    def tool_factor(self) -> float:
        if self.tool_required <= 0:
            return 1.0
        if self.tool_stock <= 0:
            return 0.50
        if self.tool_stock < 0.25 * self.tool_required:
            return 0.75
        return 1.0

    @property
    def base_effective_capacity(self) -> float:
        # Unthrottled capacity: the closure/pacing metric. Yesterday's
        # throttle must not feed tomorrow's ratio (seventh fix-first
        # Q1(a)(ii)).
        pf = self.power_factor if self.kind not in ("mine", "generator", "distributor", "energy") else 1.0
        return self.capacity * self.productivity_factor * self.training_factor * self.tool_factor * pf

    @property
    def effective_capacity(self) -> float:
        # Throttled capacity: what the op actually produces and sells.
        # getattr default: pre-fix checkpoints lack the field (same
        # pattern as grace_until_day).
        return self.base_effective_capacity * getattr(self, "throttle_factor", 1.0)


@dataclass
class SponsorDecision:
    """One recorded sponsor decision (capital-pool replacement).

    One row per event, no aggregation. `amount` is committed for
    "found", paid otherwise. For a payment row the sponsor debit is
    sponsor_cash_before - sponsor_cash_after == amount (to 1e-6);
    for a "found" row before == after (commitment, no debit); for a
    "residual" row after - before == amount (the treasury is
    credited with the migrated pool balance). `site_id` is the
    funded entity: a CSite id for site rows, the funded company /
    facility / line id for formation and infrastructure rows, ""
    for a per-country residual row. `site_kind` is the funded
    entity's kind (the 7 CSite kinds for site rows; the formation
    kind for the rest). Rows are written by the sponsor-payment
    sites only; operating, legal and loan flows keep their own
    records (spot_margin_rows, refuse_fee_rows, loan records).
    """
    day: int
    site_id: str
    site_kind: str
    town: str
    country_id: str
    permit_id: str
    sponsor_id: str
    sponsor_kind: str  # "company" | "government"
    rule_fired: str  # "company-pick" | "government-primary" | "government-backstop" | "distributor-wait" | "pool-residual"
    decision_kind: str  # "found" | "daily" | "seed" | "premises" | "subsidy" | "topup" | "washout" | "trueup" | "residual"
    amount: float
    sponsor_cash_before: float
    sponsor_cash_after: float
    formed_reason: str = ""


@dataclass
class CSite:
    """A construction site: not yet operating."""
    entity_id: str
    name: str
    town: str
    output: str
    planned_capacity: float
    planned_workforce: float
    labourers: float
    skilled: float
    price: float
    margin: float
    sector: str
    suppliers: Dict[str, str]
    transport: str
    materials_required: Dict[str, float]
    materials_delivered: Dict[str, float] = field(default_factory=dict)
    tools_required: float = 0.0
    tools_delivered: float = 0.0
    duration: int = 4
    progress: int = 0
    stalled_days: int = 0
    stall_reasons: List[str] = field(default_factory=list)
    capital_cost: float = 0.0
    capital_spent: float = 0.0
    kind: str = "enterprise"  # enterprise | mine | farm | academia | generator | distributor | power_line
    resource: str = ""
    generator_type: str = ""
    source_town: str = ""
    dest_town: str = ""
    line_capacity: float = 0.0
    line_length: float = 0.0
    academia_stage: int = 0
    students: float = 0.0
    faculty: float = 0.0
    generator_type: str = ""
    source_town: str = ""
    dest_town: str = ""
    line_capacity: float = 0.0
    line_length: float = 0.0
    started_day: int = 0
    formed_reason: str = ""
    # Capital-pool replacement: the site sponsor, picked by rule at
    # site creation (_pick_site_sponsor) and never read from a
    # permit. sponsor_rule is the rule_fired value that picked it.
    sponsor_id: str = ""
    sponsor_kind: str = ""
    sponsor_rule: str = ""
    margin_without_wage: float = 0.0
    formation_wage_term: float = 0.0

    def materials_total(self) -> float:
        return sum(self.materials_required.values())


@dataclass
class CLine:
    """A built power line: generator town -> consuming town."""
    entity_id: str
    name: str
    source_town: str
    dest_town: str
    capacity: float  # MW it can carry per day
    length: float  # distance units, from town distances
    loss: float = 0.0  # fraction lost in transmission, by distance
    condition: float = 1.0
    opened_day: int = 0
    flow: float = 0.0  # power carried today (before losses)

    @property
    def effective_capacity(self) -> float:
        return self.capacity * (0.5 + 0.5 * self.condition)


@dataclass
class Authority:
    """Approving authority for a town (council / government).

    Motivation traits are weights, not outcomes: economic (jobs,
    tax, growth), safety/environmental (risk, pollution, water),
    political (faction alignment, constituency support), trust
    (public trust in the authority, moves with approvals/denials),
    precedent_fear (reluctance to approve many similar sites)."""
    town: str
    economic_weight: float = 0.65
    safety_weight: float = 0.55
    political_weight: float = 0.60
    trust: float = 0.60
    precedent_fear: float = 0.40


@dataclass
class PermitApplication:
    """A permit application.  No construction starts until status
    is approved / approved_with_conditions."""
    entity_id: str
    town: str
    output: str
    kind: str  # enterprise | mine | energy | academia
    resource: str
    sector: str
    capacity: float
    workforce: float
    inputs: Dict[str, float]
    price: float
    margin: float
    suppliers: Dict[str, Tuple[str, float]]
    reason: str
    applicant_sector: str
    applicant_origin: str
    submitted_day: int
    review_days: int
    decision_day: int
    status: str = "pending"  # pending | delayed | approved | approved_with_conditions | denied
    score: float = 0.0
    score_breakdown: Dict[str, float] = field(default_factory=dict)
    delay_count: int = 0
    denied_day: Optional[int] = None
    appeal_bonus: float = 0.0
    conditions: Dict[str, float] = field(default_factory=dict)
    support: float = 0.0
    opposition: float = 0.0
    academia_stage: int = 0
    students: float = 0.0
    faculty: float = 0.0
    generator_type: str = ""
    source_town: str = ""
    dest_town: str = ""
    line_capacity: float = 0.0
    line_length: float = 0.0
    margin_without_wage: float = 0.0
    formation_wage_term: float = 0.0


@dataclass
class CFaction:
    entity_id: str
    name: str
    sector: str
    town: str
    cause: str
    constituency_size: float
    share: float
    influence: float
    demands: List[str]
    formed_day: int


@dataclass
class TownLedger:
    """Population accounting for one town. All counts are people."""
    population: float
    employed_lab: float = 0.0
    employed_skilled: float = 0.0
    construction_lab: float = 0.0
    construction_skilled: float = 0.0
    faculty: float = 0.0
    students: float = 0.0
    displaced_lab: float = 0.0
    displaced_skilled: float = 0.0
    graduates_skilled_pool: float = 0.0

    @property
    def labour_pool(self) -> float:
        return self.population * LABOUR_SHARE

    @property
    def free_lab(self) -> float:
        return max(0.0, self.labour_pool * (1 - SKILLED_SHARE)
                   - self.employed_lab - self.construction_lab)

    @property
    def free_skilled(self) -> float:
        return max(0.0, self.labour_pool * SKILLED_SHARE
                   + self.graduates_skilled_pool
                   - self.employed_skilled - self.construction_skilled
                   - self.faculty)

    @property
    def non_labour_population(self) -> float:
        return max(0.0, self.population - self.labour_pool - self.students)


# ------------------------------------------------------- fuel records
# FUEL RECORDS PHASE ONLY (lane-6, 2026-10-29; fuel design §§3, 6, 9,
# tribunal constants §14). Pure data, no step() behaviour: nothing here
# moves a stock, draws fuel, changes a price, or grounds anything. The
# closed-loop replenishment at vehicles.py:1270-1281 is untouched, and
# no consumer reads these records yet. Later phases wire draw(),
# fuel_day(), and migration; this phase only proves the records exist
# with decided values. Matrix rows are data, never formation
# permission: a row bound to an unservable fuel never authorizes
# formation (formation refusal is a later phase).
# Deviation note: §9 specifies a separate pure-records module; lane-6
# contract allows construction.py edits only, so the records live here
# until a later move, with no behaviour change on relocation.
#
# Decided identifiers (§14): LIQUID-v1 public name "Liquid fuel v1",
# identifier "liquid_v1", distinct from the emergent "fuel" good (§8d).
# V1 stocked types are coal + LIQUID-v1 only; every other column is
# unservable in v1, so no engine bound to one may form (§3, §4e).

FUEL_LIQUID_V1_ID = "liquid_v1"
FUEL_LIQUID_V1_PUBLIC_NAME = "Liquid fuel v1"

# Legacy price stamps (§6, §14): opening $0.50 (legacy vehicle price)
# and $1.00 (legacy station/force price). Town is None in v1.
FUEL_LEGACY_PRICE = 0.50
FUEL_SERVICE_PRICE = 1.00

# REF margin anchor (§14): conversion cost added to feedstock cost.
# REF values are formulas, never numeric totals: feedstock prices do
# not exist in code, so no total is stored or asserted anywhere here.
FUEL_REF_MARGIN_ANCHOR = 4.00


@dataclass
class FuelTypeRow:
    """One matrix column (§9): fuel_id, feedstocks, stocked_bool, unit."""
    fuel_id: str
    feedstocks: Tuple[str, ...] = ()
    stocked_bool: bool = False
    unit: str = "fuel units"


@dataclass
class EngineRow:
    """One engine binding (§9): engine_id, fuel_id, rate_field.
    rate_field names the consumption field; rate carries its value
    from the cited spec line, or None where the rate lives in a source
    table not yet transcribed (station incident table, force tables)."""
    engine_id: str
    fuel_id: str
    rate_field: str
    rate: Optional[float] = None


@dataclass
class EquipmentClassRow:
    """One equipment class (§9): class_id, engine_ids, pattern, unit.
    unbound_engine is the §8c hospital flag: fuel converts flagged,
    with no engine binding, until a health-cluster ambulance binding
    exists. It is an extension of the §9 shape, documented here."""
    class_id: str
    engine_ids: Tuple[str, ...] = ()
    consumption_pattern: str = ""
    consumption_unit: str = ""
    unbound_engine: bool = False


@dataclass
class FuelMatrix:
    """Engine x fuel matrix (§3, §9): data record, not behaviour."""
    equipment: Dict[str, EquipmentClassRow] = field(default_factory=dict)
    engines: Dict[str, EngineRow] = field(default_factory=dict)
    fuels: Dict[str, FuelTypeRow] = field(default_factory=dict)


@dataclass
class PriceRecord:
    """Single price reader (§6, §9): fuel_id, day, price, source, town.
    town is None in v1 (§14); source in legacy, market, service, admin."""
    fuel_id: str
    day: int
    price: float
    source: str
    town: Optional[str] = None


@dataclass
class RefFormula:
    """One REF formula (§14): feedstock cost x multiplier + anchor.
    Never a numeric total: feedstock prices do not exist in code.
    Multiplier unit is per-feedstock-unit, except hydrogen, whose
    multiplier is kWh per kg and whose extra names capital + storage.
    Hydrogen storage fee 0.10/kg/day and boil-off 0.005/day are
    tribunal-set design values only, never measured constants."""
    fuel_id: str
    feedstock: str
    multiplier: float
    margin_anchor: float = FUEL_REF_MARGIN_ANCHOR
    extra: str = ""


@dataclass
class FleetSegment:
    """One stored fleet segment (§4d, §9): holder, engine, fuel,
    need_share, count. Stored only where counts exist (stations,
    forces); derived mixes are recomputed, never stored."""
    holder_id: str
    engine_id: str
    fuel_id: str
    need_share: float
    count: float


@dataclass
class ConversionRecord:
    """One §8a conversion stamp (shape only; migration phase sets it):
    day, town, qty, converted_from_generic flag, opening price."""
    day: int
    town: str
    qty: float
    converted_from_generic: bool
    opening_price: float


@dataclass
class FuelLedger:
    """Fuel state on ConstructionWorld (§9), as cw.fuel_ledger.
    Records only: every stock, fund, availability, throughput, and
    mix entry starts empty; migration and draw phases fill them."""
    typed_stocks: Dict[Tuple[str, str], float] = field(default_factory=dict)
    funds: Dict[str, Tuple[float, float, float]] = field(default_factory=dict)
    prices: Dict[str, PriceRecord] = field(default_factory=dict)
    service_prices: Dict[str, PriceRecord] = field(default_factory=dict)
    availability: Dict[Tuple[str, str], float] = field(default_factory=dict)
    throughput: Dict[Tuple[str, str], float] = field(default_factory=dict)
    fleet_mix: Dict[str, List[FleetSegment]] = field(default_factory=dict)
    transform_outputs: Dict[str, Tuple[str, float]] = field(default_factory=dict)
    conversion_stamp: Optional[ConversionRecord] = None
    migration_done: bool = False
    matrix: FuelMatrix = field(default_factory=FuelMatrix)
    ref_formulas: Dict[str, RefFormula] = field(default_factory=dict)


def default_fuel_matrix() -> FuelMatrix:
    """Decided v1 matrix content (§3): rates restated exactly from
    the cited spec lines; bindings with no transcribed rate keep
    rate None and name their source table instead of inventing one."""
    fuels = {
        "coal": FuelTypeRow("coal", ("coal seam",), True),
        "liquid_v1": FuelTypeRow("liquid_v1", (), True),
        "gas": FuelTypeRow("gas", (), False),
        "diesel": FuelTypeRow("diesel", (), False),
        "petrol": FuelTypeRow("petrol", (), False),
        "lpg": FuelTypeRow("lpg", (), False),
        "electric": FuelTypeRow("electric", (), False, "grid power_factor"),
        "hydrogen": FuelTypeRow("hydrogen", (), False),
    }
    engines = {
        # Road vehicles, per-km, LIQUID-v1 (vehicles.py:126-139).
        "car": EngineRow("car", "liquid_v1", "fuel_per_km", 0.04),
        "van": EngineRow("van", "liquid_v1", "fuel_per_km", 0.05),
        "truck": EngineRow("truck", "liquid_v1", "fuel_per_km", 0.07),
        "bus": EngineRow("bus", "liquid_v1", "fuel_per_km", 0.08),
        # Machines, delivery legs ONLY, LIQUID-v1 (machinery.py:299-312).
        # Operating burn is absent in code and stays absent here.
        "earthmoving": EngineRow("earthmoving", "liquid_v1", "fuel_per_km", 0.15),
        "extraction": EngineRow("extraction", "liquid_v1", "fuel_per_km", 0.20),
        "agricultural": EngineRow("agricultural", "liquid_v1", "fuel_per_km", 0.08),
        "plant": EngineRow("plant", "liquid_v1", "fuel_per_km", 0.12),
        # Generators, per-output (construction.py:147-155). Coal is
        # capped by _mine_supply already; gas is unservable in v1.
        "generator_coal": EngineRow("generator_coal", "coal", "fuel_per_output", 0.5),
        "generator_gas": EngineRow("generator_gas", "gas", "fuel_per_output", 0.5),
        # Station fleets, per-incident, LIQUID-v1; rate lives in the
        # incident use table (emergency.py:687-690), not restated.
        "station_fleet": EngineRow("station_fleet", "liquid_v1", "use_table"),
        # Force fleets, per-day + combat extra, LIQUID-v1; rates live
        # in security_forces.py:598, 637, 664 and war.py:1115+.
        "force_fleet": EngineRow("force_fleet", "liquid_v1", "per_day_plus_combat"),
    }
    equipment = {
        "road_vehicle": EquipmentClassRow(
            "road_vehicle", ("car", "van", "truck", "bus"), "per-km", "fuel units"),
        "machine": EquipmentClassRow(
            "machine", ("earthmoving", "extraction", "agricultural", "plant"),
            "per-km delivery legs only", "fuel units"),
        "generator": EquipmentClassRow(
            "generator", ("generator_coal", "generator_gas"),
            "per-output", "fuel units"),
        "station_fleet": EquipmentClassRow(
            "station_fleet", ("station_fleet",), "per-incident", "fuel units"),
        "force_fleet": EquipmentClassRow(
            "force_fleet", ("force_fleet",), "per-day plus combat", "fuel units"),
        # Hospital fuel: no engine field in code (health.py:371);
        # converts flagged unbound_engine until an ambulance binding
        # exists (§8c). No engine row is claimed for it.
        "hospital": EquipmentClassRow(
            "hospital", (), "", "fuel units", unbound_engine=True),
        # Backbone fleets: specs carry no fuel field (transport.py:140);
        # frozen until engine-mapped (§8b). No engine row is claimed.
        "backbone_fleet": EquipmentClassRow(
            "backbone_fleet", (), "unmapped, frozen", "fuel units"),
    }
    return FuelMatrix(equipment=equipment, engines=engines, fuels=fuels)


def default_fuel_ledger() -> FuelLedger:
    """Decided v1 ledger content: legacy price stamps (§6, §14),
    REF formulas (§14, coefficients only, no totals), empty stocks."""
    prices = {
        "liquid_v1": PriceRecord("liquid_v1", 0, FUEL_LEGACY_PRICE, "legacy", None),
    }
    service_prices = {
        "liquid_v1": PriceRecord("liquid_v1", 0, FUEL_SERVICE_PRICE, "service", None),
    }
    ref_formulas = {
        # Petrol REF = 4 x crude price + $4.00, from yield 25/100 (§14).
        "petrol": RefFormula("petrol", "crude price", 4.0),
        # Diesel + heating REF = 100/22 x crude price + $4.00 (§14).
        "diesel_heating": RefFormula("diesel_heating", "crude price", 100.0 / 22.0),
        # LPG REF = 25 x crude price + $4.00, from yield 4/100 (§14).
        "lpg": RefFormula("lpg", "crude price", 25.0),
        # Gas REF = feedstock gas price + $4.00; no gas price in code.
        "gas": RefFormula("gas", "gas price", 1.0),
        # Hydrogen REF = electricity price x 50 kWh/kg + capital +
        # storage; 1 kg = 3.3 fuel units, 1 fuel unit = 10 kWh (§14).
        "hydrogen": RefFormula(
            "hydrogen", "electricity price", 50.0,
            extra="+ capital + storage (fee 0.10/kg/day, boil-off 0.005/day)"),
    }
    return FuelLedger(
        prices=prices,
        service_prices=service_prices,
        matrix=default_fuel_matrix(),
        ref_formulas=ref_formulas,
    )


# ---------------------------------------------------------------- world
# ---------------------------------------------------------------- facilities
# Lumber+metal warehouse lane (register 4441-4451, P2 rules 2/4): a
# facility is the ONLY stock-holding entity for a pooled good. No
# record -> no stock, ever. Capacity is finite per facility per
# good and binds every buy. The table is created WHOLE (housing +
# lumber + metal rows); the housing row is design-only on this
# tree (no housing warehouse code exists here).
_PARENT_STORAGE_REQUIREMENTS = {
    # good -> kind -> provisions a facility of that kind must record
    # to hold the good. A yard records only {"fenced"} at formation,
    # so it meets no row and holds zero of every good.
    "housing_material": {
        "warehouse": {"covered", "dry"},
        "depot": {"covered"},
        "silo": {"dry"},
        "store": {"covered", "dry"},
        "distributor": {"covered", "dry"},
        "yard": {"covered", "fenced", "dry"},
    },
    "lumber": {
        "warehouse": {"covered", "dry"},
        "depot": {"covered"},
        "silo": {"dry"},
        "store": {"covered", "dry"},
        "yard": {"covered", "fenced", "dry"},
    },
    "metal": {
        "warehouse": {"covered", "dry"},
        "depot": {"covered"},
        "silo": {"dry"},
        "store": {"covered", "dry"},
        "yard": {"covered", "fenced", "dry"},
    },
    # Tools warehouse lane (re-parenting panel #2, register 4489-4496,
    # Q1): tools row, same provisions as lumber/metal. Without it
    # facilities_in_town(town, "tools") returns [] and every tools
    # warehouse draw + salvage credit destroys.
    "tools": {
        "warehouse": {"covered", "dry"},
        "depot": {"covered"},
        "silo": {"dry"},
        "store": {"covered", "dry"},
        "distributor": {"covered", "dry"},
        "yard": {"covered", "fenced", "dry"},
    },
    # Food chain-build lane: food row, same provisions as
    # lumber/metal/tools. Without it facilities_in_town(town,
    # "food") returns [] and every food warehouse draw destroys.
    "food": {
        "warehouse": {"covered", "dry"},
        "depot": {"covered"},
        "silo": {"dry"},
        "store": {"covered", "dry"},
        "yard": {"covered", "fenced", "dry"},
    },
    # Machinery depot lane (pool-programme item #5): machinery
    # row, depot kind only. A depot holds machines as counted
    # rows (machine_stock / machine_ids), never as a stock float:
    # stock["machinery"] must never exist on any depot. Without
    # this row facility_can_hold(depot, "machinery") is False.
    "machinery": {
        "depot": {"covered"},
    },
    # Refuse lane (pool-programme item #4): the four refuse
    # streams. Only the yard kind holds them, and a yard records
    # only {"fenced"} at formation, so the yard row requires
    # exactly {"fenced"} -- any stricter row is dead on arrival.
    "construction": {
        "yard": {"fenced"},
    },
    "demolition": {
        "yard": {"fenced"},
    },
    "industrial": {
        "yard": {"fenced"},
    },
    "household_overflow": {
        "yard": {"fenced"},
    },
}


# BA1 (bundle A lane 1): storage rows for all 15 core goods
# (6 raw RESOURCE_PRICES + 9 transform TRANSFORMS). Provisions
# per good/kind, every row meetable by that kind's formation
# provisions (warehouse/store/distributor {covered,dry}, depot
# {covered}; silo has no formation code, {dry} dry-bulk row for
# grain/herbs/fibre/food only; yard rows stay parent-only, a
# formed yard {fenced} meets none and holds zero). No cold or
# fenced requirement is added: no formation path provisions
# either, so such a row would be dead on arrival.
CORE_GOODS = tuple(RESOURCE_PRICES) + tuple(TRANSFORMS)
_SILO_GOODS = ("grain", "herbs", "fibre", "food")


def _ba1_storage_requirements():
    table = {g: {k: set(v) for k, v in rows.items()}
             for g, rows in _PARENT_STORAGE_REQUIREMENTS.items()}
    for good in CORE_GOODS:
        rows = table.setdefault(good, {})
        rows.setdefault("warehouse", {"covered", "dry"})
        rows.setdefault("store", {"covered", "dry"})
        rows.setdefault("distributor", {"covered", "dry"})
        rows.setdefault("depot", {"covered"})
        if good in _SILO_GOODS:
            rows.setdefault("silo", {"dry"})
    # BA2 (bundle A lane 2): producer finished-stock rows for
    # the 9 transform (market) goods only. Kind "producer" is
    # distinct from warehouse/store/distributor/yard/depot/
    # silo so kind-filtered mirrors/draws never sweep it.
    # Provisions {covered, dry}: the op premises form.
    for good in TRANSFORMS:
        table.setdefault(good, {}).setdefault(
            "producer", {"covered", "dry"})
    return table


STORAGE_REQUIREMENTS = _ba1_storage_requirements()


def _ba1_off(cw) -> bool:
    """BA1 both-off attribution control: flag on the
    ConstructionWorld (market/companies/holders read the same
    flag). Off restores parent behaviour exact per path:
    parent storage rows at cw-mediated readers, parent
    warehouse/store capacity dicts, no non-successor
    distributor facility or premises, parent mirrors."""
    return bool(getattr(cw, "_ba1_off_flag", False))


def _ba3_off(cw) -> bool:
    """BA3 entity-class purse control: flag on the
    ConstructionWorld (market/household_cash/housing/
    property/vehicles/families read the same flag). Off
    restores BA2-parent exact: fund equal-split, ops
    members-split, shadow income credit, provisional
    rent + clawback, entity-order buyer/survivor, vehicle
    own-cost sink. Set pre-step, never mid-run."""
    return bool(getattr(cw, "_ba3_off_flag", False))


def _ba4_off(cw) -> bool:
    """BA4 margin-payer control: flag on ConstructionWorld.
    Off restores parent exact: capacity/actual booking mint,
    washout, true-up clawback, unsold kept, draw unpaired.
    Set pre-step, never mid-run (register 6447)."""
    return bool(getattr(cw, "_ba4_off_flag", False))


def _ba2_off(cw) -> bool:
    """BA2 attribution control: flag on the ConstructionWorld
    (market/transport/border read the same flag). Off restores
    BA1-parent behaviour exact: supply = effective_capacity
    flow, no producer facility formed/credited/debited, unsold
    flow vanishes at day end. Set pre-step, never mid-run."""
    return bool(getattr(cw, "_ba2_off_flag", False))


# BA2 producer facility capacity rule, stated pre-build:
# COVER_DAYS (30) x op nameplate capacity of the output good,
# recorded at formation, never recomputed down, never below
# held stock at migration. Capacity binds production credit;
# overflow is a named loss row, never silent.
PRODUCER_COVER_DAYS = COVER_DAYS


def producer_facility_for(cw, op, owner_id=""):
    """The op's one producer CFacility, formed/migrated once.

    Born empty (no invented opening stock) at site opening or
    first market touch for legacy/checkpoint ops. Returns None
    under ba2_off or for non-market-good outputs (raw mine/
    farm output is BA7/BA9/BA10 boundary, not BA2 stock)."""
    if _ba2_off(cw) or op.output not in TRANSFORMS:
        return None
    fid = getattr(op, "producer_facility_id", "") or ""
    fac = cw.facilities.get(fid) if fid else None
    if fac is not None and getattr(fac, "kind", "") == "producer":
        if owner_id and fac.owner_id == op.entity_id:
            fac.owner_id = owner_id
        return fac
    entity_id = f"{op.entity_id}:producer:{op.output}"
    existing = cw.facilities.get(entity_id)
    if existing is not None and getattr(
            existing, "kind", "") == "producer":
        op.producer_facility_id = entity_id
        if owner_id and existing.owner_id == op.entity_id:
            existing.owner_id = owner_id
        return existing
    fac = CFacility(
        entity_id=entity_id, town=op.town, kind="producer",
        owner_id=owner_id or op.entity_id, owner_kind="company",
        capacity={op.output: max(
            PRODUCER_COVER_DAYS * float(op.capacity), 0.0)},
        stock={}, provisions={"covered", "dry"},
        formed_day=int(getattr(op, "opened_day", 0) or 0),
        status="operating")
    cw.facilities[fac.entity_id] = fac
    op.producer_facility_id = fac.entity_id
    return fac


@dataclass
class CFacility:
    """A located stock-holding facility (lumber+metal warehouse lane).

    The facility record is the stock authority for its goods;
    holders.py mirrors it and never originates stock. bought/sold/
    loss/recycled are cumulative ledgers per good: bought +
    recycled - sold - loss == stock - stock0 exactly (stock0 is
    0.0: a facility is born empty). delivery_revenue is per good
    (the fee on settled warehouse sales). trade_bought/
    trade_sold_amount are the facility totals for the cash-floor
    funding cap.
    """
    entity_id: str
    town: str
    kind: str  # warehouse | depot | silo | store | yard | distributor | producer
    owner_id: str  # Company entity_id, or a government id
    owner_kind: str  # "company" | "government"
    capacity: Dict[str, float] = field(default_factory=dict)
    stock: Dict[str, float] = field(default_factory=dict)
    provisions: Set[str] = field(default_factory=set)
    formed_day: int = 0
    status: str = "building"  # building | operating | closed
    # Machinery depot lane (pool-programme item #5): per-machine-
    # class counts and machine ids for a depot facility. Machines
    # are counted rows, never a stock float: stock["machinery"]
    # must never exist on any depot. Empty on every non-depot
    # facility; existing constructions are unaffected (defaults).
    machine_stock: Dict[str, int] = field(default_factory=dict)
    machine_ids: List[str] = field(default_factory=list)
    bought: Dict[str, float] = field(default_factory=dict)
    sold: Dict[str, float] = field(default_factory=dict)
    loss: Dict[str, float] = field(default_factory=dict)
    recycled: Dict[str, float] = field(default_factory=dict)
    delivery_revenue: Dict[str, float] = field(default_factory=dict)
    trade_bought_amount: float = 0.0
    trade_sold_amount: float = 0.0
    # Successor S1 (register 6129-6130): weighted-average
    # acquisition cost basis per good, recorded on every buy
    # into this facility (distributor and store shelves).
    # Default empty: legacy facilities load with no basis and
    # basis-less stock is never sold onward at an invented
    # price. Read via getattr at every use site.
    cost_basis: Dict[str, float] = field(default_factory=dict)


def _successor_off(cw) -> bool:
    """Successor S1 both-links-off control (register 6130/6132).

    Single predicate, single source of truth: the flag lives on
    the ConstructionWorld, MarketWorld._successor_off is a
    property delegating to it, and every S1 behaviour site --
    market scan/links, the kind-filter below, companies store
    shelf capacity, the transport guard -- reads that one flag.
    Both-links-off only: the single-link controls
    (_successor_wh_off / _successor_store_off) disable a link,
    never the structure, so kind-filter and store capacity stay
    live under them. Off restores parent behaviour exact; the
    flag is set before stepping, never toggled mid-run."""
    return bool(getattr(cw, "_successor_off_flag", False))


def facility_can_hold(facility: CFacility, good: str,
                      ba1_off: bool = False) -> bool:
    """True when the facility's recorded provisions meet the good's
    row in STORAGE_REQUIREMENTS for its kind. A good not listed for
    the kind, or a kind with no row for the good, holds zero.
    ba1_off reads the parent 5-core table (attribution control)."""
    rows = (_PARENT_STORAGE_REQUIREMENTS if ba1_off
            else STORAGE_REQUIREMENTS).get(good)
    if rows is None:
        return False
    required = rows.get(facility.kind)
    if required is None:
        return False
    return required <= set(facility.provisions)


SPONSOR_PAYMENT_KINDS = ("daily", "seed", "premises", "subsidy", "topup")


def sponsor_total_check(rows):
    """Total debits vs total payments over sponsor payment rows,
    with the tolerance derived from the rows themselves
    (register 6202-6204, Seat B's form).

    Returns (debits, payments, gap, tolerance), where gap is
    debits - payments. Each row is after = fl(before - amount),
    so its rounding error is bounded by half an ulp of after,
    and reading before - after back costs another half an ulp
    of that difference. The tolerance is the sum of those two
    terms over every payment row; every term comes from the row
    itself, and there's no dial anywhere in it. Both sums use
    math.fsum, which removes the summation-error term from the
    derivation entirely rather than merely shrinking it.

    The flat 1e-6 this replaces was already false at 720 days
    (measured gap -1.528e-6 over 150,266 rows against a derived
    bound of 2.326e-5, with zero per-row violations in either
    measured cell), and a flat widening would only have
    scheduled the same argument again at 1080 days, because
    rows grow a few hundred a day and balances cross binades.
    A sqrt(n) form is refuted by the same data: observed gaps
    run 4.4-8.5x sqrt(n) x worst-per-row, because the row
    errors are biased, not independent. The derived bound still
    has teeth -- it sits over 400x below a cent, a single
    $0.001 forgery is 43x it, and 26 rows shaved by 0.9e-6 each
    already exceed it, which is exactly the systematic shaving
    the per-row 1e-6 checks can't see. Those per-row checks stay
    unmoved; the worst measured row is 4.6e-10.
    """
    payment_rows = [r for r in rows
                     if r.decision_kind in SPONSOR_PAYMENT_KINDS]
    debits = math.fsum(r.sponsor_cash_before - r.sponsor_cash_after
                       for r in payment_rows)
    payments = math.fsum(float(r.amount) for r in payment_rows)
    tolerance = math.fsum(
        0.5 * math.ulp(float(r.sponsor_cash_after))
        + 0.5 * math.ulp(r.sponsor_cash_before - r.sponsor_cash_after)
        for r in payment_rows)
    return debits, payments, debits - payments, tolerance


class ConstructionWorld:
    """Emergent world with a real construction loop."""

    def __init__(self, towns: List[Town], seed: int = 20261024,
                 distances: Optional[Dict[Tuple[str, str], float]] = None,
                 import_enabled: bool = False,
                 academia_start_stage: int = 0,
                 town_country: Optional[Dict[str, str]] = None):
        self.towns: Dict[str, Town] = {t.name: t for t in towns}
        self.ledgers: Dict[str, TownLedger] = {
            t.name: TownLedger(population=t.population) for t in towns}
        # FUEL LEDGER (records phase only, lane-6): pure data, no
        # step() behaviour. Later phases fill stocks, funds, and
        # availability, and wire draw() and fuel_day() to it.
        self.fuel_ledger: FuelLedger = default_fuel_ledger()
        self.seed = seed
        self.rng = random.Random(seed)
        self.distances = distances or {}
        self.import_enabled = import_enabled
        self.operations: Dict[str, COperation] = {}
        # SUPPLY CACHE (2026-10-25 refactor, no rule change):
        # local_supply/country_supply previously re-scanned all
        # operations (and recomputed effective_capacity per op)
        # on every call, ~3,200 calls/day in the 360-day run.
        # The cache is rebuilt in step() after grid allocation,
        # closures, and site advancement (i.e. after every
        # within-step change to existing operations' effective
        # capacity), then updated incrementally by _open_site /
        # _close_operation, and rebuilt on demand whenever the
        # operation count changed (e.g. a caller that added an
        # operation directly).  Direct field mutation of an
        # existing operation's capacity inputs bypasses the
        # cache until the next step() rebuild -- no production
        # code does that between rebuild and use; step() always
        # rebuilds before formation decisions.
        self._supply_local = None
        self._supply_country = None
        self._supply_ops_len = -1
        self.lines: Dict[str, CLine] = {}
        self.grid_state: Dict[str, Dict[str, float]] = {}
        self.grid_last_day: int = -1
        self.sites: Dict[str, CSite] = {}
        self.permits: List[PermitApplication] = []
        # TC14 re-scoped tenth fix (eleventh panel 4215-4230): count
        # of partial-skilled construction hires (mechanism (ii)
        # firing: skilled shortfall covered by labourers). Diagnostic
        # only -- the settling script reports it, never bars on it.
        self._partial_skilled_hires: Dict[str, object] = {
            "total": 0, "by_town": {}}
        # POPULATION TRAITS HOOK (2026-10-25): running per-town
        # counts of final permit decisions (approved /
        # approved_with_conditions / denied), incremented exactly
        # once per application at its final decision.  Delayed
        # decisions are NOT counted (they are re-decided later).
        # This exists so a downstream layer can read today's
        # permit stimulus as a delta of a running counter
        # (O(towns)) instead of re-scanning the ever-growing
        # permits list.  It changes no decision, price, or total.
        self.permit_decisions_by_town: Dict[str, Dict[str, int]] = {}
        # PERMITS INDEX (optimisation Tier A, pure engineering, no
        # rule change): `permits` is append-only and was fully
        # scanned ~50 times/day by the formation guards and by
        # _apply_for_permit (pending counts per town / per
        # town+output+kind / per town+kind / per town+resource+kind /
        # per power-line leg).  The counts below are integers
        # maintained at the only production mutation kinds:
        # append in _apply_for_permit, and status change via
        # _set_permit_status (used by _process_permits and by the
        # one external transition, court reversal in courts.py).
        # "Pending" everywhere means status in ("pending",
        # "delayed"), exactly as the old scans counted it, so a
        # pending<->delayed change moves no count.  _process_permits
        # still iterates list(self.permits) in original order --
        # its decisions interact within a day (trust, reputation,
        # grievance), so its order is never re-derived from a bucket.
        # Courts/corruption denied and by-id scans are left as full
        # scans: they run a few times/day and their order matters
        # (courts takes denied[0] in list order), so they keep
        # reading the live list.  The sync guard catches direct
        # appends (tests do this) by length, and worlds unpickled
        # from pre-index checkpoints by missing attributes; a
        # direct status mutation of an existing application outside
        # _set_permit_status is NOT detected (same limitation as
        # the innovation index) -- no production code does it, and
        # validate() full-scans and reports any divergence.
        self._permit_by_id: Dict[str, PermitApplication] = {}
        self._permit_pending_town: Dict[str, int] = {}
        self._permit_pending_town_output_kind: Dict[Tuple[str, str, str], int] = {}
        self._permit_pending_town_kind: Dict[Tuple[str, str], int] = {}
        self._permit_pending_kind: Dict[str, int] = {}
        self._permit_pending_town_resource_kind: Dict[Tuple[str, str, str], int] = {}
        self._permit_pending_line: Dict[Tuple[str, str], int] = {}
        self._permit_index_len: int = 0
        self.authorities: Dict[str, Authority] = {}
        # Border-trade fix F1b (per-country authority ramp): the
        # economic/safety weight ramp restarts at each country's
        # first town when the caller supplies town_country.  The
        # old code enumerated the GLOBAL town list, so a second
        # country's towns inherited the tail of the first
        # country's ramp (the second entry City 0.45/0.80, the second entry's border town
        # 0.35/0.90) and every high-risk permit there — mines,
        # metal, fuel — scored 0.07-0.29 and denied 244 times in
        # 75 days, while low-risk permits approved: a second
        # country could never mine its own ore.  Without the map
        # the loop below is exactly the old global enumeration
        # (len(self.authorities) == the enumerate index), so
        # standalone first-entry-only construction is bit-identical.
        _country_idx: Dict[str, int] = {}
        for _tname in towns:
            if town_country is not None:
                _cid = town_country.get(_tname.name, PRIMARY_COUNTRY_ID)
                _i = _country_idx.get(_cid, 0)
                _country_idx[_cid] = _i + 1
            else:
                _i = len(self.authorities)
            self.authorities[_tname.name] = Authority(
                town=_tname.name,
                economic_weight=0.75 - 0.10 * _i,
                safety_weight=0.50 + 0.10 * _i,
                political_weight=0.60, trust=0.60, precedent_fear=0.40)
        self.applicant_reputation: Dict[Tuple[str, str], float] = {}
        self._trust_dropped_day: Dict[str, int] = {}
        self.applicant_grievance: Dict[Tuple[str, str], Tuple[float, float]] = {}
        self.rival_grievance: Dict[Tuple[str, str], float] = {}
        self.factions: List[CFaction] = []
        self.displaced: List[PopulationGroup] = []
        self.timeline: List[LogEntry] = []
        self.day: int = 0
        # Materials-pool replacement: no materials pool exists.
        # materials_consumed_by_country SURVIVES as accounting
        # only (fed by warehouse draws; never drawable stock).
        # _legacy_materials_pending is the sole named exemption:
        # legacy checkpoint stock awaiting drain into same-country
        # operating can-hold facilities (step-top migration); it
        # has no draw reader and is never a drawable aggregate.
        # Construction CAPITAL is gone (capital-pool replacement):
        # sites are funded by a named sponsor (a registry Company
        # or a government treasury), recorded in
        # self.sponsor_decisions below.
        self.materials_consumed_by_country: Dict[str, Dict[str, float]] = {}
        self._legacy_materials_pending: Dict[str, Dict[str, float]] = {}
        self._legacy_materials_recorded_loss: Dict[
            str, Dict[str, float]] = {}
        self._pending_legacy_migration: bool = False
        # Capital-pool replacement: the recorded-decision record
        # (one SponsorDecision row per sponsor event, no
        # aggregation), checkpointed with the world. Readers: gate
        # settling checks, validate() (record<->cash
        # reconciliation), production_diagnostics.py.
        self.sponsor_decisions: List[SponsorDecision] = []
        # Capital-pool replacement: fallback government treasuries,
        # keyed by government id, used ONLY when no
        # GovernmentsWorld is attached (a bare ConstructionWorld:
        # unit tests, standalone runs). A government sponsor's
        # debit lands here, deficit by design, recorded per
        # decision row. A full world never touches this dict: its
        # government debits land on the live treasuries.
        self._fallback_treasuries: Dict[str, float] = {}
        # Capital-pool replacement: final capital_spent per site
        # that opened (site_id -> capital_spent at open). The site
        # record is deleted at _open_site, so validate()'s
        # per-site identity reads live sites from cw.sites and
        # opened sites from here.
        self._site_spent_closed: Dict[str, float] = {}
        # Capital-pool replacement: capital_spent already accrued
        # when a sponsorless site is assigned its sponsor at first
        # advance (a pre-replacement checkpoint site, or a
        # test-constructed site). That history is not sponsor
        # payments, so validate()'s per-site identity subtracts
        # it: sum(daily rows) == capital_spent - baseline.
        # Sites created under the replacement have no entry (0.0).
        self._site_spent_baseline: Dict[str, float] = {}
        # Lumber+metal warehouse lane: located facility stocks (the ONLY
        # stock-holding entities for pooled goods) + pending
        # warehouse sales awaiting market settlement.
        self.facilities: Dict[str, CFacility] = {}
        self._warehouse_sales_pending: List[Dict[str, object]] = []
        # Lumber+metal warehouse lane: site/premises draws deferred
        # this morning for lumber/metal shortage, retried by the
        # market after the afternoon warehouse buy. Each record:
        # {"world": <world class name>, "entity_id", "day"}. Rebuilt
        # daily; consumed by the market retry.
        self._deferred_warehouse_draws: List[Dict[str, object]] = []
        self._warehouse_retry_stats: Dict[str, object] = {
            "deferred": 0, "retried_ok": 0, "retried_stall": 0,
            "deferred_by_world": {}}
        # Recycling-credit remainder that found no warehouse to
        # land in (communication.py re-route): recorded, never silent.
        self._recycling_credit_gaps: List[Dict[str, object]] = []
        # FOOD CHAIN (D8 step 11a): output-based earnings booked for
        # grain/food operations once the food layer publishes
        # actuals (see step() earned loop).  Zero without a food
        # layer; the food layer validates it against its own
        # published actuals (one-day lag + opening-day capacity).
        self.food_earned_booked_total: float = 0.0
        # TC8 fix evidence (panel #4 Q4 (xi)): retry-open bookings
        # made by _retry_deferred_warehouse_draw -- count + total.
        self.retry_open_booked_count: int = 0
        self.retry_open_booked_total: float = 0.0
        self.tools_consumed_total: float = 0.0
        self.tools_replenished_total: float = 0.0
        # TC1 tool-chain record (single-sourced with the §2.1 vault
        # figures): cumulative worn / pool-drawn / produced tools,
        # plus the per-day record the §2.2 alarm reads. The
        # pre-fix control flag restores the old pool-draw
        # behaviour; default False is the shipped fix. The flag is
        # set by the runners after construction, never by a default.
        self.tools_worn_total: float = 0.0
        self.tools_produced_total: float = 0.0
        # Tools warehouse lane (re-parenting panel #2, register
        # 4489-4496, Q3): salvage routing world totals -- tools
        # warehoused into the named facility's recycled ledger vs
        # destroyed (no facility / overflow). The analyze cross-checks
        # these against its instrument-measured salvage events.
        self.tools_salvaged_warehoused_total: float = 0.0
        self.tools_salvaged_destroyed_total: float = 0.0
        self.tools_day: Dict[int, Dict[str, float]] = {}
        self._tc1_pre_fix_control: bool = False
        # TC1 defect fix (re-rule register 4888-4901, A1-A3):
        # market-absent residual-transfer warehouse seeding.
        # _tc1_market_present is True only when a MarketWorld is
        # attached (set by MarketWorld.__init__ at construction);
        # the seeding runs only while it is False. Set once at
        # world construction, never flipped within a run (N5).
        # The seeded / capacity-unseeded counters are diagnostics
        # only (N1/N3) and never feed any rule or total; keyed
        # (day, town, good). Created lazily where used, so old
        # checkpoints lack them safely.
        self._tc1_market_present: bool = False
        self._tc1_seeded_day: Dict[Tuple[int, str, str], float] = {}
        self._tc1_unseeded_capacity_day: Dict[
            Tuple[int, str, str], float] = {}
        # Mine-formation lane (re-rule Q1/Q2, C1): waived quantities
        # per (day, town, good); the waived qty IS the debit. Created
        # lazily where used, so old checkpoints lack it safely.
        self._mine_waived_day: Dict[Tuple[int, str, str], float] = {}
        self.sites_started: int = 0
        self.sites_opened: int = 0
        self.sites_stalled_days: int = 0
        # Academia state, mirroring the old generator's stages.
        self.academia_stage: int = 0
        self.academia_stage_age: int = 0
        self.academia_town: str = ""
        self.academia_students: float = 0.0
        self.academia_faculty: float = 0.0
        self.academia_departments: List[Department] = []
        self.academia_research: List[ResearchGroup] = []
        self.academia_university_id: str = ""
        # GROUND-TRUTH ACADEMIA-START HOOK (main-agent approved):
        # academia_start_stage > 0 starts the world at that academia
        # stage on the first step (see _apply_academia_start, which
        # mirrors _open_academia_site). Default 0 = every
        # pre-existing run unchanged: the branch never runs.
        # A bare setattr to academia_stage is UNSAFE and must never
        # be used instead: it leaves students, faculty, town, and
        # university id at defaults — crashing the graduate ledger
        # lookup on the empty town, or yielding 5.0 graduates from
        # nothing if the town were patched in (both pinned in
        # tests/test_gt_academia_hook.py).
        if academia_start_stage not in (0, 1, 2, 3, 4):
            raise ValueError(
                f"academia_start_stage must be 0-4, got {academia_start_stage}")
        self.academia_start_stage: int = academia_start_stage
        self._academia_start_applied: bool = False
        self.graduates_total: float = 0.0
        self.graduate_destinations: Dict[str, float] = {}
        self.graduates_skilled_placed: float = 0.0
        self._counters: Dict[Tuple[str, str], int] = {}
        self._blocked_log: List[str] = []
        # PRODUCTION SCALING, step 0 (SETT item 14, A3): read-only
        # diagnostic state. No existing rule reads these; they change
        # no decision, price, or total. Old-checkpoint worlds lack
        # them: every reader below uses getattr defaults.
        # Grain-stock estimate, re-derived each step from the food
        # layer's published actuals (food_actual_prev). See
        # _update_grain_stock_estimate for the recurrence and lag.
        self._grain_stock_by_town: Dict[str, float] = {}
        self._grain_stock_source: object = None
        # Structured water-gate block counts (the _blocked_log
        # strings stay the human record; these are the counters).
        self._water_blocks_today: Dict[str, int] = {}
        self._water_blocks_total: Dict[str, int] = {}
        # Structured energy-gate block counts (TC14 Q0/Q1/Q6; the
        # _blocked_log strings stay the human record; these are the
        # counters, mirroring the water-gate pair above).
        self._energy_blocks_today: Dict[str, int] = {}
        self._energy_blocks_total: Dict[str, int] = {}
        # Water-supply creation values + expansion ledger (EN-P2
        # water leg, step 2 writer; step 0 only records the base).
        self.water_supply_base: Dict[str, float] = {
            t.name: float(t.water_supply) for t in towns}
        self.water_expansion_by_town: Dict[str, float] = {}
        self.water_expansion_log: List[Dict[str, object]] = []
        # FORMATION-PHASE INDEX (optimisation Tier A item 4, pure
        # engineering, no rule change): built by
        # _build_formation_ctx() immediately before the formation
        # loops in step() and discarded (set back to None) the
        # moment those loops end, so it is never read outside the
        # formation phase.  During formation the operations set
        # is stable -- try_form_* only append permits, sites open
        # later in _process_permits -- and effective_capacity is
        # stable (training, tool wear and grid power factors are
        # all set earlier in step()), so one fused pass over
        # operations can answer find_supplier / _resource_demand /
        # _resource_supply / _mine_supply / energy_used /
        # water_used / grid_demand exactly as the live scans did.
        # Helpers use getattr(..., None) so worlds unpickled from
        # pre-index checkpoints (which lack the attribute) fall
        # back to the live scans.  Deliberately NOT moved: the
        # unmet check in try_form_site stays after the supplier
        # search, because moving it would change _blocked_log
        # contents for no-supplier + low-unmet candidates.
        self._formation_ctx = None
        # Bootstrap flags, PER COUNTRY (border-trade fix F1): the
        # documented rule is "the first tool-making enterprise IN A
        # COUNTRY needs no construction tools", but these were
        # single world-global bools, so in two-country mode
        # the first entry opening its first toolmaker/mine consumed the
        # exemption for the second entry too, and the second entry could never
        # bootstrap tools production (its pool tools sit at 0.0
        # with no replenishment path). Dicts keyed by country id;
        # the helpers below also honour the legacy bool (a
        # pre-fix checkpoint's single-country state) and live
        # operations, so resumed worlds cannot regress.
        self._first_toolmaker_by_country: Dict[str, bool] = {}
        self._first_mine_by_country: Dict[str, bool] = {}
        self._first_toolmaker_opened: bool = False
        self._first_mine_opened: bool = False

    # -- legacy migration (materials-pool replacement) ------------
    def __setstate__(self, state) -> None:
        """Unpickle: restore state, flag legacy migration only.

        Migration itself runs at the top of step() (post-load, outer
        world attached, registry published), never here: a world read
        before its first step sees unmigrated legacy keys, and no
        reader of them survives, so that is harmless."""
        self.__dict__.update(state)
        self._pending_legacy_migration = True

    def _migrate_legacy_state(self) -> None:
        """Step-top legacy migration, idempotent.

        Capital-pool residual balances relocate via
        _migrate_capital_pool (never silently dropped). Legacy
        materials stock (pre-border and post-border legacy
        dicts) moves into
        _legacy_materials_pending[country][good] and drains into
        same-country operating can-hold facilities in entity_id
        order, capacity-capped, booked stock += q / recycled += q
        with no cash (bought would imply a sale that never
        happened); the remainder stays pending for a later step.
        An unknown good is recorded loss, the sole exception. No
        invented facility, no cross-country teleport, no
        recorded-loss drop of a known good. Legacy
        materials_consumed folds into the consumed accounting
        dict. Fresh worlds carry no legacy keys: no-op."""
        d = self.__dict__
        # Capital residual migrates first (register 6099-6101):
        # it no-ops on a fresh world, so the materials guard below
        # needs no capital terms; capital-only / materials-only /
        # both / fresh semantics preserved.
        self._migrate_capital_pool()
        pending = d.get("_legacy_materials_pending")
        if (not d.get("_pending_legacy_migration")
                and not pending
                and "materials_stock_by_country" not in d
                and "materials_stock" not in d
                and "materials_consumed" not in d):
            return
        if pending is None:
            pending = d["_legacy_materials_pending"] = {}
        consumed = d.get("materials_consumed_by_country")
        if consumed is None:
            consumed = d["materials_consumed_by_country"] = {}
        legacy_by_country = d.pop("materials_stock_by_country", None)
        if isinstance(legacy_by_country, dict):
            for cid, goods in legacy_by_country.items():
                if not isinstance(goods, dict):
                    continue
                for good, qty in goods.items():
                    qty = float(qty or 0.0)
                    if qty > 0.0:
                        slot = pending.setdefault(str(cid), {})
                        slot[str(good)] = slot.get(str(good), 0.0) + qty
        legacy_stock = d.pop("materials_stock", None)
        if isinstance(legacy_stock, dict):
            for good, qty in legacy_stock.items():
                qty = float(qty or 0.0)
                if qty > 0.0:
                    slot = pending.setdefault(PRIMARY_COUNTRY_ID, {})
                    slot[str(good)] = slot.get(str(good), 0.0) + qty
        legacy_consumed = d.pop("materials_consumed", None)
        if isinstance(legacy_consumed, dict):
            slot = consumed.setdefault(PRIMARY_COUNTRY_ID, {})
            for good, qty in legacy_consumed.items():
                slot[str(good)] = (slot.get(str(good), 0.0)
                                   + float(qty or 0.0))
        d.pop("tools_pool_draw_total", None)
        loss = d.get("_legacy_materials_recorded_loss")
        if loss is None:
            loss = d["_legacy_materials_recorded_loss"] = {}
        for cid in sorted(list(pending)):
            goods = pending[cid]
            for good in sorted(list(goods)):
                qty = float(goods[good] or 0.0)
                if qty <= 0.0:
                    del goods[good]
                    continue
                if good not in MAT_PRICES:
                    slot = loss.setdefault(cid, {})
                    slot[good] = slot.get(good, 0.0) + qty
                    del goods[good]
                    continue
                for fac in sorted(
                        (f for f in self.facilities.values()
                         if f.status == "operating"
                         and f.kind != "producer"
                         and facility_can_hold(
                             f, good, ba1_off=_ba1_off(self))
                         and self._country_of_town(f.town) == cid),
                        key=lambda f: f.entity_id):
                    if qty <= 0.0:
                        break
                    room = (float(fac.capacity.get(good, 0.0))
                            - float(fac.stock.get(good, 0.0)))
                    take = min(qty, max(0.0, room))
                    if take <= 0.0:
                        continue
                    fac.stock[good] = (
                        float(fac.stock.get(good, 0.0)) + take)
                    fac.recycled[good] = (
                        fac.recycled.get(good, 0.0) + take)
                    qty -= take
                if qty <= 0.0:
                    del goods[good]
                else:
                    goods[good] = qty
            if not goods:
                del pending[cid]
        d["_pending_legacy_migration"] = bool(pending)

    # -- capital-pool replacement: sponsor record + sponsors ------
    def _migrate_capital_pool(self) -> None:
        """Migrate a pre-deletion checkpoint's capital pool, once.

        A world unpickled from a pre-deletion checkpoint carries
        the legacy pool dict (and spent/earned history)
        in its __dict__. Each country's residual balance transfers
        once to that country's government treasury (the only live
        country-scoped account), one SponsorDecision "residual"
        row per country, amount = the pool balance at migration;
        then the dict is deleted. The spent/earned totals are
        history, not balances: they carry in
        self.capital_migration_history (country -> spent/earned)
        and a timeline entry, never as spendable money and never
        as rows (a row amount is a treasury credit and would
        corrupt L7's residual sum). A fresh world has no legacy
        dict and migrates nothing. Idempotent: the dict keys are
        deleted, so a second call finds nothing to move.
        """
        d = self.__dict__
        by_cap = d.get("capital_by_country")
        legacy_capital = d.get("capital")
        if by_cap is None and legacy_capital is None:
            return
        if by_cap is None:
            by_cap = {PRIMARY_COUNTRY_ID: float(legacy_capital)}
        spent = d.get("capital_spent_by_country") or {}
        earned = d.get("capital_earned_by_country") or {}
        from world_sim.country_registry import get_registry
        reg = get_registry(self)
        history = {}
        for cid in sorted(by_cap):
            balance = float(by_cap[cid])
            history[cid] = {
                "spent": float(spent.get(cid, 0.0)),
                "earned": float(earned.get(cid, 0.0))}
            entry = reg.entries.get(cid) if reg is not None else None
            gov_id = (entry.government_id if entry is not None
                      else f"country_{cid}")
            before, after = self._credit_government(gov_id, balance)
            rows = getattr(self, "sponsor_decisions", None)
            if rows is None:
                rows = self.sponsor_decisions = []
            rows.append(SponsorDecision(
                day=int(self.day), site_id="", site_kind="",
                town="", country_id=cid, permit_id="",
                sponsor_id=gov_id, sponsor_kind="government",
                rule_fired="pool-residual", decision_kind="residual",
                amount=balance, sponsor_cash_before=before,
                sponsor_cash_after=after, formed_reason=""))
        d.pop("capital_by_country", None)
        d.pop("capital_spent_by_country", None)
        d.pop("capital_earned_by_country", None)
        d.pop("capital", None)
        d.pop("capital_spent_total", None)
        d.pop("capital_earned_total", None)
        self.capital_migration_history = history
        self.timeline.append(LogEntry(
            self.day, "capital_migration",
            "construction capital pool migrated",
            f"residual balances moved to country treasuries: "
            f"{ {c: round(v['spent'], 2) for c, v in history.items()} } "
            f"spent, "
            f"{ {c: round(v['earned'], 2) for c, v in history.items()} } "
            f"earned (history only, not spendable)",
            "", ""))

    def _governments_world(self):
        """Find the GovernmentsWorld wrapping this cw, if any.

        Mirrors UnifiedWorld._find_outer_world exactly: the shared
        ConstructionWorld is the one object every layer aliases,
        so the wrapping world is found by scanning for a
        GovernmentsWorld whose .unified.cw is this world.
        Positive hits are cached and re-verified on every use; a
        miss is never cached, so a world wrapped after the first
        call is found on the next. Returns None for a bare
        ConstructionWorld (no governments: the fallback treasury
        ledger on this world carries government sponsor debits).
        """
        cache = getattr(self, "_gov_world_cache", None)
        if cache is not None:
            try:
                if cache.unified.cw is self:
                    return cache
            except Exception:
                pass
            self._gov_world_cache = None
        import gc
        for obj in gc.get_objects():
            if type(obj).__name__ != "GovernmentsWorld":
                continue
            try:
                if obj.unified.cw is self:
                    self._gov_world_cache = obj
                    return obj
            except Exception:
                continue
        return None

    def _credit_government(self, gov_id: str, amount: float):
        """Credit a government treasury; returns (before, after).

        The live treasury when a GovernmentsWorld is attached and
        holds the government, else the fallback treasury ledger
        on this world (bare ConstructionWorld)."""
        govw = self._governments_world()
        gov = None
        if govw is not None:
            gov = govw.governments.get(gov_id)
        if gov is not None:
            before = float(gov.treasury)
            gov.add_revenue(amount)
            return before, float(gov.treasury)
        fb = getattr(self, "_fallback_treasuries", None)
        if fb is None:
            fb = self._fallback_treasuries = {}
        before = float(fb.get(gov_id, 0.0))
        fb[gov_id] = before + float(amount)
        return before, float(fb[gov_id])

    def _government_treasury(self, gov_id: str) -> float:
        """Read a government treasury balance (live or fallback).

        The live treasury when a GovernmentsWorld is attached and
        holds the government, else the fallback treasury ledger
        on this world (bare ConstructionWorld). Read-only; the
        store headroom gate and the haul-fee balance quote use
        it."""
        govw = self._governments_world()
        gov = None
        if govw is not None:
            gov = govw.governments.get(gov_id)
        if gov is not None:
            return float(gov.treasury)
        fb = getattr(self, "_fallback_treasuries", None) or {}
        return float(fb.get(gov_id, 0.0))

    def _debit_sponsor(self, sponsor_kind: str, sponsor_id: str,
                       town: str, amount: float):
        """Debit a sponsor; returns (cash_before, cash_after).

        Company: the registry Company cash (the sponsor must
        exist; a missing sponsor is a loud ValueError, never a
        silent pool). Government: the live treasury when a
        GovernmentsWorld is attached, else the fallback treasury
        ledger (bare ConstructionWorld). Government sponsors run
        deficits by design (treasury may go negative); company
        sponsors are cash-gated at the call site (the stall check
        for sites, the formation gate for seeds) and this debit
        never floors -- a negative company balance is a loud
        validate() failure, not a silent truncation.
        """
        amount = float(amount)
        if sponsor_kind == "company":
            reg = getattr(self, "company_registry", None)
            comp = (reg.companies.get(sponsor_id)
                    if reg is not None else None)
            if comp is None:
                raise ValueError(
                    f"sponsor company {sponsor_id!r} not in registry")
            before = float(comp.cash)
            comp.cash -= amount
            return before, float(comp.cash)
        if sponsor_kind != "government":
            raise ValueError(
                f"unknown sponsor_kind {sponsor_kind!r}")
        govw = self._governments_world()
        gov = None
        if govw is not None:
            gov = govw.governments.get(sponsor_id)
        if gov is not None:
            before = float(gov.treasury)
            gov.add_spending(amount)
            return before, float(gov.treasury)
        fb = getattr(self, "_fallback_treasuries", None)
        if fb is None:
            fb = self._fallback_treasuries = {}
        before = float(fb.get(sponsor_id, 0.0))
        fb[sponsor_id] = before - amount
        return before, float(fb[sponsor_id])

    def record_sponsor_decision(self, day, site_id, site_kind, town,
                                country_id, permit_id, sponsor_id,
                                sponsor_kind, rule_fired, decision_kind,
                                amount, sponsor_cash_before,
                                sponsor_cash_after, formed_reason=""):
        """Append one SponsorDecision row (no aggregation).

        Public: CompaniesWorld / institutions / services / housing /
        food_chain / communication / market record their sponsor
        payments here after debiting the sponsor themselves.
        """
        rows = getattr(self, "sponsor_decisions", None)
        if rows is None:
            rows = self.sponsor_decisions = []
        rows.append(SponsorDecision(
            day=int(day), site_id=str(site_id), site_kind=str(site_kind),
            town=str(town), country_id=str(country_id),
            permit_id=str(permit_id), sponsor_id=str(sponsor_id),
            sponsor_kind=str(sponsor_kind), rule_fired=str(rule_fired),
            decision_kind=str(decision_kind), amount=float(amount),
            sponsor_cash_before=float(sponsor_cash_before),
            sponsor_cash_after=float(sponsor_cash_after),
            formed_reason=str(formed_reason)))
        return rows[-1]

    def _sponsor_paid_total(self) -> float:
        """Cumulative sponsor-paid construction funding: the sum of
        SponsorDecision amounts over every paid kind (everything
        except a "found" commitment). The replacement's analogue of
        the old pool balance; read by canonical figures and
        diagnostics."""
        rows = getattr(self, "sponsor_decisions", None) or []
        return round(sum(float(r.amount) for r in rows
                         if r.decision_kind != "found"), 2)

    def _pick_site_sponsor(self, kind, town, output, capital_cost, app):
        """Pick the site sponsor by the ruled per-kind rule.

        Returns (sponsor_id, sponsor_kind, rule_fired); no kind
        returns None (distributor: company pick else government
        backstop). Enterprise tries the
        max-effective-capacity operating op in the site town with
        the same output, its registry Company, iff that company
        holds the FULL capital_cost; otherwise the town government
        backstop. Mine / farm / academia / generator take the
        town government treasury PRIMARY. Power_line takes the
        dest-town government PRIMARY (site.town is the dest
        town). Distributor (panel #9 Q1, register 5960-5966):
        the max-effective-capacity power producer (a generator
        op) in the town among generator companies with cash >=
        DISTRIBUTOR_SPONSOR_MIN_CASH (500.0, == market
        DISTRIBUTOR_SEED), else the town government sponsor
        ("government-backstop"). Lantern companies are never
        sponsors.
        """
        town_gid = f"town_{town.lower()}"
        if kind in ("mine", "farm", "academia", "generator"):
            return (town_gid, "government", "government-primary")
        if kind == "power_line":
            return (town_gid, "government", "government-primary")
        reg = getattr(self, "company_registry", None)
        if kind == "distributor":
            producers = [o for o in self.operations.values()
                         if o.town == town and o.kind == "generator"]
            if not producers:
                return (town_gid, "government", "government-backstop")
            # Panel #9 Q1 (register 5960-5966), unified (c)+(a):
            # among the town's generator companies with cash >=
            # DISTRIBUTOR_SPONSOR_MIN_CASH pick max-effective-capacity;
            # else the town government sponsor.
            qualifying = []
            for op in producers:
                comp = (reg.company_for_source(op.entity_id)
                        if reg is not None else None)
                if (comp is not None and comp.kind != "lantern"
                        and float(comp.cash)
                        >= DISTRIBUTOR_SPONSOR_MIN_CASH):
                    qualifying.append((op, comp))
            if qualifying:
                sponsor_op, comp = max(
                    qualifying, key=lambda oc: oc[0].effective_capacity)
                return (comp.entity_id, "company", "company-pick")
            return (town_gid, "government", "government-backstop")
        # Enterprise (and any other kind): the max-capacity op's
        # Company, cash-gated at the full capital_cost, else the
        # town government backstop.
        candidates = [o for o in self.operations.values()
                      if o.town == town and o.output == output]
        if candidates:
            sponsor_op = max(candidates,
                             key=lambda o: o.effective_capacity)
            comp = (reg.company_for_source(sponsor_op.entity_id)
                    if reg is not None else None)
            if (comp is not None and comp.kind != "lantern"
                    and float(comp.cash) >= float(capital_cost)):
                return (comp.entity_id, "company", "company-pick")
        return (town_gid, "government", "government-backstop")

    def _assign_site_sponsor(self, site, permit_id=""):
        """Pick a site's sponsor by rule, record it on the site,
        and write its "found" row (amount = capital_cost committed;
        before == after: a commitment debits nothing yet). Returns
        the sponsor tuple, or None when formation must wait
        (distributor only -- the caller returns None without
        registering the site)."""
        picked = self._pick_site_sponsor(
            site.kind, site.town, site.output, site.capital_cost,
            None)
        if picked is None:
            return None
        sponsor_id, sponsor_kind, rule = picked
        site.sponsor_id = sponsor_id
        site.sponsor_kind = sponsor_kind
        site.sponsor_rule = rule
        # The founding balance: the sponsor's cash/treasury now
        # (company registry, live treasury, or fallback ledger).
        if sponsor_kind == "company":
            reg = getattr(self, "company_registry", None)
            comp = (reg.companies.get(sponsor_id)
                    if reg is not None else None)
            balance = float(comp.cash) if comp is not None else 0.0
        else:
            govw = self._governments_world()
            gov = (govw.governments.get(sponsor_id)
                   if govw is not None else None)
            if gov is not None:
                balance = float(gov.treasury)
            else:
                fb = getattr(self, "_fallback_treasuries", None) or {}
                balance = float(fb.get(sponsor_id, 0.0))
        self.record_sponsor_decision(
            day=self.day, site_id=site.entity_id, site_kind=site.kind,
            town=site.town, country_id=self._country_of_town(site.town),
            permit_id=(permit_id or ""), sponsor_id=sponsor_id,
            sponsor_kind=sponsor_kind, rule_fired=rule,
            decision_kind="found", amount=float(site.capital_cost),
            sponsor_cash_before=balance, sponsor_cash_after=balance,
            formed_reason=site.formed_reason)
        return picked

    def _country_of_town(self, town: str) -> str:
        """A town's construction-pool country: registry town, then
        the settlement map published on cw, then the first entry (the
        legacy single-country answer for unattributed towns)."""
        from world_sim.country_registry import get_registry
        cid = get_registry(self).country_of_town(town)
        if cid:
            return cid
        smap = getattr(self, "settlement_country", None) or {}
        if town in smap:
            return smap[town]
        return PRIMARY_COUNTRY_ID

    # -- per-country bootstrap flags (border-trade fix F1) ---------
    def _bootstrap_dict(self, kind: str) -> Dict[str, bool]:
        """The per-country opened dict for "tools" or "mine",
        migrated in place from a pre-fix checkpoint if needed:
        a legacy bool names the single (the first entry) country's state,
        and any live operation of the kind proves its country
        opened one even if the flag itself was never recorded."""
        attr = ("_first_toolmaker_by_country" if kind == "tools"
                else "_first_mine_by_country")
        d = getattr(self, attr, None)
        if not isinstance(d, dict):
            d = {}
            setattr(self, attr, d)
            legacy = getattr(self, "_first_toolmaker_opened"
                             if kind == "tools" else "_first_mine_opened",
                             False)
            if legacy:
                d[PRIMARY_COUNTRY_ID] = True
        for e in self.operations.values():
            if (e.output == "tools" if kind == "tools"
                    else e.kind == "mine"):
                d.setdefault(self._country_of_town(e.town), True)
        return d

    def _bootstrap_opened(self, kind: str, country: str) -> bool:
        return bool(self._bootstrap_dict(kind).get(country, False))

    def _bootstrap_mark(self, kind: str, country: str) -> None:
        self._bootstrap_dict(kind)[country] = True
        if country == PRIMARY_COUNTRY_ID:
            if kind == "tools":
                self._first_toolmaker_opened = True
            else:
                self._first_mine_opened = True

    def _town_has_tool_production(self, town: str) -> bool:
        """True when an operating tools producer exists in `town`.
        TC7 double-count lane (register 4502-4506): the first-
        toolmaker / first-mine bootstrap is per-TOWN, not per-
        country. The market is per-town, so a town with no tool
        production cannot obtain construction tools from another
        town's toolmaker; its first toolmaker / first mine needs
        no construction tools it cannot yet obtain. A live
        predicate like _first_material_for (not a one-shot flag):
        the country's first toolmaker opening elsewhere must not
        deny a second town its own first one (seed-B Corshire
        froze permanently on the one-shot country flag)."""
        return any(
            e.output == "tools" and e.town == town
            for e in self.operations.values())

    def _supply_for_country(self, country: str, good: str) -> float:
        """Operating production of `good` inside one country only.
        Unlike country_supply (a world-global sum, kept for its
        other callers), this is what the per-country bootstrap
        exemption must test: the first entry tools output must not mask
        the second entry having no tools production at all."""
        total = 0.0
        for e in self.operations.values():
            if (e.output == good
                    and self._country_of_town(e.town) == country):
                total += e.effective_capacity
        return total

    def _first_material_for(self, country: str, output: str) -> bool:
        """True when no operation in `country` yet produces
        `output` — the primitive-bootstrap predicate for lumber /
        metal, scoped per country like the toolmaker flag."""
        return not any(
            e.output == output
            and self._country_of_town(e.town) == country
            for e in self.operations.values())

    # -- warehouse facilities (lumber+metal lane, P2 rules 2/4/5/7) --
    def facilities_in_town(self, town: str, good: str) -> List["CFacility"]:
        """Facilities in `town` whose recorded provisions meet the
        good's storage row, in entity_id order (deterministic)."""
        # Successor S1 kind-filter (register 6125/6130):
        # distributor and store shelves are never warehouse
        # stock -- site draws, warehouse apportionment and
        # salvage credits exclude them in the same commit
        # that gives stores building-goods capacity. Both-off
        # (register 6132) reverts to the parent kind-blind
        # inclusion exact; single-link controls keep it live.
        _kind_off = _successor_off(self)
        _off = _ba1_off(self)
        return sorted(
            (f for f in self.facilities.values()
             if f.town == town and f.status == "operating"
             and f.kind != "producer"
             and (_kind_off or f.kind not in ("distributor", "store"))
             and facility_can_hold(f, good, ba1_off=_off)),
            key=lambda f: f.entity_id)

    def warehouse_stock_in_town(self, town: str, good: str) -> float:
        """Total stock of `good` held by facilities in `town` that
        can hold it. No facility, or none that can hold it, is 0.0."""
        _kind_off = _successor_off(self)
        _off = _ba1_off(self)
        return sum(
            float(f.stock.get(good, 0.0))
            for f in self.facilities.values()
            if f.town == town and f.status == "operating"
            and f.kind != "producer"
            and (_kind_off or f.kind not in ("distributor", "store"))
            and facility_can_hold(f, good, ba1_off=_off))

    def warehouse_capacity_remaining(self, facility: CFacility,
                                     good: str) -> float:
        """Remaining capacity for `good` in one facility (<= 0 when
        full or when the facility cannot hold the good)."""
        if facility.kind == "producer":
            return 0.0  # BA2: producer stock never warehouse room
        if not facility_can_hold(facility, good,
                                 ba1_off=_ba1_off(self)):
            return 0.0
        return max(0.0, float(facility.capacity.get(good, 0.0))
                   - float(facility.stock.get(good, 0.0)))

    def draw_from_warehouses(self, town: str, good: str, qty: float,
                             payer_kind: str, payer_id: str,
                             purpose: str = "", asset_id: str = "",
                             maintenance: bool = False) -> float:
        """Draw up to `qty` of `good` from the town's facilities that
        can hold it, in entity_id order (deterministic). Each
        facility's stock drops, its sold ledger rises, and the money
        settlement is queued for the market step. Returns the qty
        actually drawn (0.0 when the town holds none)."""
        want = float(qty)
        if want <= 0.0:
            return 0.0
        # Grid A (register 6258/6233): non-maintenance callers are
        # bounded by stock - reserved for tools/metal, so the
        # day-start maintenance reservation cannot be skimmed by
        # op replenishment, site retries or premises draws.
        _reserved = 0.0
        if not getattr(self, "_grid_maint_off", False):
            _reserved = float((getattr(
                self, "_grid_maint_reserved", None) or {}).get(
                (town, good), 0.0))
        if _reserved > 0.0 and not maintenance:
            want = min(want, max(
                0.0, self.warehouse_stock_in_town(town, good)
                - _reserved))
            if want <= 0.0:
                return 0.0
        drawn = 0.0
        _kind_off = _successor_off(self)
        _off = _ba1_off(self)
        for fac in sorted(
                (f for f in self.facilities.values()
                 if f.town == town and f.status == "operating"
                 and f.kind != "producer"
                and (_kind_off
                      or f.kind not in ("distributor", "store"))
                 and facility_can_hold(f, good, ba1_off=_off)),
                key=lambda f: f.entity_id):
            if drawn >= want:
                break
            take = min(want - drawn, float(fac.stock.get(good, 0.0)))
            if take <= 0.0:
                continue
            _new_stock = float(fac.stock.get(good, 0.0)) - take
            if not _ba3_off(self):
                assert _new_stock >= -1e-9, _new_stock
                _new_stock = 0.0 if _new_stock < 0.0 else _new_stock
            fac.stock[good] = _new_stock
            fac.sold[good] = fac.sold.get(good, 0.0) + take
            _row = {
                "day": self.day, "facility_id": fac.entity_id,
                "town": town,
                "country": self._country_of_town(town), "good": good,
                "qty": take, "payer_kind": payer_kind,
                "payer_id": payer_id}
            if purpose:
                _row["purpose"] = purpose
                _row["asset_id"] = asset_id
            self._warehouse_sales_pending.append(_row)
            drawn += take
        if maintenance and _reserved > 0.0 and drawn > 0.0:
            _rmap = self._grid_maint_reserved
            _rmap[(town, good)] = max(
                0.0, float(_rmap.get((town, good), 0.0)) - drawn)
        return drawn

    def _defer_warehouse_draw(self, world: str, entity_id: str) -> None:
        """Record a site/premises draw deferred for lumber/metal
        shortage, for the market's post-buy retry. No stall is
        recorded here."""
        self._deferred_warehouse_draws.append(
            {"world": world, "entity_id": entity_id, "day": self.day})
        self._warehouse_retry_stats["deferred"] = (
            self._warehouse_retry_stats.get("deferred", 0) + 1)
        # C1 (re-rule #3): per-world defer count, keyed by the
        # `world` arg. setdefault covers worlds restored without
        # __init__ (checkpoint unpickle predating the key).
        _by_world = self._warehouse_retry_stats.setdefault(
            "deferred_by_world", {})
        _by_world[world] = _by_world.get(world, 0) + 1

    # -- basic helpers --------------------------------------------------
    def distance(self, a: str, b: str) -> float:
        if a == b:
            return 0.0
        return self.distances.get((a, b), self.distances.get((b, a), 1.0))

    def town_workforce(self, town: str) -> float:
        led = self.ledgers[town]
        return led.employed_lab + led.employed_skilled

    def total_workforce(self) -> float:
        return sum(self.town_workforce(t) for t in self.towns)

    def _rebuild_supply(self) -> None:
        # One pass over operations, computing effective_capacity
        # once per operation; per-key accumulation order is the
        # operations dict order, exactly as the original per-key
        # sums, so floats match to the last bit.
        local = {}
        country = {}
        for e in self.operations.values():
            cap = e.effective_capacity
            key = (e.town, e.output)
            local[key] = local.get(key, 0.0) + cap
            country[e.output] = country.get(e.output, 0.0) + cap
        self._supply_local = local
        self._supply_country = country
        self._supply_ops_len = len(self.operations)

    def _supply_add(self, op) -> None:
        if self._supply_local is not None:
            cap = op.effective_capacity
            key = (op.town, op.output)
            self._supply_local[key] = self._supply_local.get(key, 0.0) + cap
            self._supply_country[op.output] = self._supply_country.get(op.output, 0.0) + cap
            self._supply_ops_len = len(self.operations)

    def _supply_remove(self, op) -> None:
        if self._supply_local is not None:
            cap = op.effective_capacity
            key = (op.town, op.output)
            self._supply_local[key] = self._supply_local.get(key, 0.0) - cap
            self._supply_country[op.output] = self._supply_country.get(op.output, 0.0) - cap
            self._supply_ops_len = len(self.operations) - 1

    def local_supply(self, town: str, good: str) -> float:
        if self._supply_local is None or self._supply_ops_len != len(self.operations):
            self._rebuild_supply()
        return self._supply_local.get((town, good), 0.0)

    def country_supply(self, good: str) -> float:
        if self._supply_country is None or self._supply_ops_len != len(self.operations):
            self._rebuild_supply()
        return self._supply_country.get(good, 0.0)

    def final_demand(self, town: str, good: str) -> float:
        per_capita, _, _ = NEEDS[good]
        return self.towns[town].population * per_capita

    def _planet_mine_potential(self, resource: str,
                               mine_towns: List[str]) -> Optional[float]:
        """Cell-stock potential for mine towns attached to planet
        stocks, or None when planet stocks / grid are not attached
        (legacy path). Distinct mine towns only, one cell each:
        known seam stock for iron_ore/coal, EC-3 forest stock for
        timber; unattached mine towns fall back to town potentials
        (stated pre-Step-6 fallback, not a parallel stock)."""
        from world_sim.checkpoint import grid_of
        from world_sim.planet_stocks import planet_stocks_of
        from world_sim.world_state import town_resource
        ps = planet_stocks_of(self)
        if ps is None or grid_of(self) is None:
            return None
        total = 0.0
        for town in dict.fromkeys(mine_towns):
            cell = ps.town_cells.get(town)
            if cell is None:
                # Accessor-routed read (studio Phase 1 pattern),
                # never a new direct town-resource read site.
                total += town_resource(self.towns.get(town), resource) \
                    if town in self.towns else 0.0
            elif resource == "timber":
                total += ps.forest_stock[cell]
            else:
                total += ps.seam_stock[resource][cell] \
                    if ps.known[resource][cell] else 0.0
        return total

    def _decrement_planet_stocks(self) -> None:
        """GE-1 daily mine decrement hook (see step()). No-op
        unless planet stocks + grid are attached."""
        from world_sim.checkpoint import grid_of
        from world_sim.planet_stocks import K_BASE, planet_stocks_of
        ps = planet_stocks_of(self)
        if ps is None or grid_of(self) is None:
            return
        for op in list(self.operations.values()):
            if op.kind != "mine":
                continue
            # Mine-formation lane (re-rule Q1(c)): a mine opening
            # today is credited 0 by the feed (feed runs before
            # _advance_sites), so skip its decrement the same day
            # and credit == decrement holds per op-day.
            if getattr(op, "opened_day", 0) == self.day:
                continue
            cell = ps.town_cells.get(op.town)
            if cell is None:
                continue
            res = op.resource or op.output
            if res in ("iron_ore", "coal"):
                if not ps.known[res][cell]:
                    continue
                out = ps.mine_output(cell, res, op.effective_capacity)
                if out <= 0.0:
                    ps.starve_records.append(
                        (cell, res, "seam exhausted", op.entity_id))
                else:
                    ps.extract_cell_stock(cell, res, out,
                                          reason="mine output",
                                          actor=op.entity_id)
            elif res == "timber":
                frac = ps.forest_stock[cell] / K_BASE["forest"] \
                    if K_BASE["forest"] > 0 else 0.0
                harvest = op.effective_capacity * max(0.0, min(1.0, frac))
                if harvest <= 0.0:
                    ps.starve_records.append(
                        (cell, "timber", "forest exhausted", op.entity_id))
                else:
                    ps.harvest_forest(cell, harvest,
                                      reason="timber camp harvest",
                                      actor=op.entity_id)

    def _mine_supply(self, resource: str) -> float:
        """Usable supply of a mined resource: mine capacities, capped
        by total geological potential. A closed mine contributes 0.
        Step 3: attached grid towns read known cell stocks (iron/
        coal seams, EC-3 forest for timber); unattached towns read
        town potentials (pre-Step-6 fallback)."""
        _ctx = getattr(self, "_formation_ctx", None)
        if _ctx is not None and resource in _ctx["mine_supply"]:
            return _ctx["mine_supply"][resource]
        caps = sum(e.capacity for e in self.operations.values()
                   if e.kind == "mine" and e.resource == resource)
        mine_towns = [e.town for e in self.operations.values()
                      if e.kind == "mine" and e.resource == resource]
        potential = self._planet_mine_potential(resource, mine_towns)
        if potential is None:
            potential = sum(t.resources.get(resource, 0.0)
                            for t in self.towns.values())
        return min(caps, potential)

    def _resource_supply(self, resource: str) -> float:
        _ctx = getattr(self, "_formation_ctx", None)
        if _ctx is not None and resource in _ctx["supply"]:
            return _ctx["supply"][resource]
        if resource in MINE_OPERATION_RESOURCES:
            return self._mine_supply(resource)
        # FOOD CHAIN (D8 step 11a): once the food layer is active,
        # grain supply for formation is farm capacity (delivered
        # supply infrastructure), not town potential.  Potential
        # becomes a land ceiling (farm capacity cap), not supply:
        # without this, food-processor formation would stay capped
        # at the 630 potential even with abundant grain stocks.
        if resource == "grain" and getattr(self, "food_layer_active", False):
            return sum(e.capacity for e in self.operations.values()
                       if e.kind == "farm")
        return sum(t.resources.get(resource, 0.0) for t in self.towns.values())

    def _resource_demand(self, resource: str) -> float:
        _ctx = getattr(self, "_formation_ctx", None)
        if _ctx is not None:
            return _ctx["demand"].get(resource, 0.0)
        total = 0.0
        for e in self.operations.values():
            if resource in e.inputs:
                total += e.effective_capacity * e.inputs[resource]
        return total

    def energy_used(self, town: str) -> float:
        _ctx = getattr(self, "_formation_ctx", None)
        if _ctx is not None:
            return _ctx["energy"].get(town, 0.0) * ENERGY_PER_UNIT
        return sum(e.capacity for e in self.operations.values()
                   if e.town == town and e.kind not in ("mine", "energy", "generator", "distributor")) * ENERGY_PER_UNIT

    def water_used(self, town: str) -> float:
        _ctx = getattr(self, "_formation_ctx", None)
        if _ctx is not None:
            return _ctx["water"].get(town, 0.0) * WATER_PER_UNIT
        return sum(e.capacity for e in self.operations.values()
                   if e.town == town) * WATER_PER_UNIT

    def _update_grain_stock_estimate(self) -> None:
        """Re-derive town grain stocks from published food actuals.

        Production scaling, step 0. The food layer owns the true
        grain stock (FoodChainWorld.town_state) and cannot be read
        from here (no back-reference; food_chain.py is outside this
        lane's contract). It publishes one-day-lagged actuals onto
        this world as ``food_actual_prev`` (food_chain.py:663, a
        fresh dict each food day). This tracker folds those actuals
        into a stock estimate with the food layer's own recurrence,
        mirroring its filters exactly: farms (kind == "farm") add
        harvest; food operations (output == "food") consume 1:1;
        the remainder spoils at GRAIN_SPOILAGE_PER_DAY. The estimate
        therefore equals the true end-of-day stock for the last
        published day, to float error, whenever the food layer ran,
        except for an operation closed by this world's own step
        between publication and application: its last published day
        is skipped (the operation is gone from ``operations``), so
        the estimate understates that day's flow for that operation
        only, once. It is 0.0 without a food layer (no grain stocks
        exist there). Identity-guarded on the published dict object: applying the
        same day's actuals twice would double-count, so a repeat
        call with the same dict is a no-op. Old-checkpoint worlds
        (no attributes yet) initialise via getattr defaults.
        """
        published = getattr(self, "food_actual_prev", None)
        if published is None or published is getattr(
                self, "_grain_stock_source", None):
            return
        stock = dict(getattr(self, "_grain_stock_by_town", {}) or {})
        for eid, actual in published.items():
            op = self.operations.get(eid)
            if op is None:
                continue
            if op.kind == "farm":
                stock[op.town] = stock.get(op.town, 0.0) + float(actual)
            elif op.output == "food":
                stock[op.town] = stock.get(op.town, 0.0) - float(actual)
        decay = 1.0 - GRAIN_SPOILAGE_PER_DAY
        self._grain_stock_by_town = {
            t: max(0.0, s * decay) for t, s in stock.items()}
        self._grain_stock_source = published

    def grain_stock_estimate(self, town: str) -> float:
        """Last published day's grain stock estimate for one town."""
        self._update_grain_stock_estimate()
        return float(getattr(
            self, "_grain_stock_by_town", {}).get(town, 0.0))

    def stock_cover_term(self, town: str,
                         cover_days: Optional[float] = None) -> float:
        """Grain stock as a daily flow: stock / COVER_DAYS.

        cover_days resolves at call time (never a bound default),
        so calibration runs that set the module constant take
        effect without reimporting.
        """
        if cover_days is None:
            cover_days = COVER_DAYS
        return self.grain_stock_estimate(town) / cover_days

    # Transform-16020 (gaps-log:16020): per-(town, input) stock
    # record + operating draw + supplier credit, panel Q1(b)/Q2(a).
    # In-scope inputs only (six with producers); herbs/fibre stay
    # unpaid (no producer kind exists). The draw is capped at the
    # available stock (a stock never goes negative; the grain
    # tracker floors at 0.0 the same way) and the credit follows
    # the recorded draw exactly, so draw == credit by construction.

    def _t16_draw_day(self) -> Dict[int, Dict[str, dict]]:
        """Per-day transform draw record for the current run.

        {day: {entity_id: {"town": str, "draws": {input:
        {"qty": float, "cost": float, "supplier_town": str,
        "supplier_eid": str}}, "cost_total": float,
        "shortfall": {input: float}, "stock_eod": {(town, input):
        float}, "production": {(town, input): float}}}}. Created
        lazily; old checkpoints lack it, so every reader uses
        getattr defaults. Written by step(), read by the earned
        loop (gross-up) and by CompaniesWorld._merge_day (split).
        """
        rec = getattr(self, "_t16_draw_day_rec", None)
        if rec is None:
            rec = {}
            setattr(self, "_t16_draw_day_rec", rec)
        return rec

    def _tc2_fuel_day(self) -> Dict[int, Dict[str, dict]]:
        """Per-day generator-fuel draw record for the current run.

        {day: {"draws": {gen_eid: {"town": str, "draws": {"coal":
        {"qty": float, "cost": float, "supplier_town": str,
        "supplier_eid": str}}, "cost_total": float}},
        "tc2_fuel_paid": float, "tc2_coal_burned": float,
        "shortfall": {town: float}, "stock_before": {"town|coal":
        float}, "stock_after": {"town|coal": float}}}. Created
        lazily; old checkpoints lack it, so every reader uses
        getattr defaults. Written by _grid_allocate (via
        _tc2_draw_fuel), read by CompaniesWorld._merge_day
        (supplier credit) and by the TC2 settling check.
        """
        rec = getattr(self, "_tc2_fuel_day_rec", None)
        if rec is None:
            rec = {}
            setattr(self, "_tc2_fuel_day_rec", rec)
        return rec

    def _tc2_draw_fuel(self, op, fuel_burned, cache):
        """Draw one generator's burned coal from
        _input_stock_by_town and record it in the TC2 day record.
        Returns (fuel_cost, drawn). The draw is capped at the
        supplier town's stock; the payment is exactly drawn x
        RESOURCE_PRICES["coal"], so the fuel payment == the
        recorded draw cost by construction. A missing stock (the
        feed never ran, e.g. a direct _grid_allocate call in a
        unit fixture) or no coal-mine supplier records a shortfall
        and pays nothing -- the generator keeps its output (the
        rate cap already allowed it) but buys no fuel.
        """
        day_rec = self._tc2_fuel_day().setdefault(self.day, {
            "draws": {}, "tc2_fuel_paid": 0.0, "tc2_coal_burned": 0.0,
            "shortfall": {}, "stock_before": {}, "stock_after": {}})
        if fuel_burned <= 0:
            return 0.0, 0.0
        stock = getattr(self, "_input_stock_by_town", None)
        resolved = None
        if stock is not None:
            resolved = self._t16_resolve_supplier("coal", str(op.town), cache)
        if resolved is None:
            day_rec["shortfall"][str(op.town)] = (
                day_rec["shortfall"].get(str(op.town), 0.0) + fuel_burned)
            return 0.0, 0.0
        supplier_town, supplier_eid = resolved
        key = (str(supplier_town), "coal")
        skey = "%s|%s" % key
        if skey not in day_rec["stock_before"]:
            day_rec["stock_before"][skey] = float(stock.get(key, 0.0))
        available = float(stock.get(key, 0.0))
        draw = min(fuel_burned, available)
        if draw <= 0:
            day_rec["shortfall"][str(op.town)] = (
                day_rec["shortfall"].get(str(op.town), 0.0) + fuel_burned)
            return 0.0, 0.0
        if draw < fuel_burned:
            day_rec["shortfall"][str(op.town)] = (
                day_rec["shortfall"].get(str(op.town), 0.0) + (fuel_burned - draw))
        stock[key] = available - draw
        cost = draw * float(RESOURCE_PRICES["coal"])
        ent = day_rec["draws"].setdefault(op.entity_id, {
            "town": str(op.town), "draws": {}, "cost_total": 0.0})
        ent["draws"]["coal"] = {"qty": draw, "cost": cost,
                                "supplier_town": str(supplier_town),
                                "supplier_eid": str(supplier_eid)}
        ent["cost_total"] += cost
        day_rec["tc2_fuel_paid"] += cost
        day_rec["tc2_coal_burned"] += draw
        day_rec["stock_after"][skey] = float(stock.get(key, 0.0))
        return cost, draw

    def _t16_input_unit_cost(self, item: str) -> float:
        """$ per unit of one in-scope input (same pricing as
        _margin: RESOURCE_PRICES for raw inputs, TRANSFORMS price
        for intermediates)."""
        if item in RESOURCE_PRICES:
            return float(RESOURCE_PRICES[item])
        return float(TRANSFORMS[item][1])

    def _t16_input_cost_per_unit(self, output: str) -> float:
        """$ of in-scope inputs per unit of one transform output
        (herbs/fibre excluded: out of scope, cost 0.0)."""
        total = 0.0
        for item, qty in TRANSFORMS[output][0].items():
            if item in _T16_IN_SCOPE_INPUTS:
                total += float(qty) * self._t16_input_unit_cost(item)
        return total

    def _t16_resolve_supplier(self, item: str, town: str,
                              cache: Dict[tuple, object]):
        """(supplier_town, producer entity_id) for one input in one
        town, or None when no producer exists. Resolution by
        (kind, resource/output, town): mine: -> nearest mine op for
        the resource in the named town; enterprise: -> the named
        op; resource: grain -> a farm op in the named town (nearest
        farm town when that town has none); herbs/fibre and
        external_market -> None (out of scope / no producer).
        Cached per (item, town) for the day: the producer set is
        fixed inside the production loop (formation runs later)."""
        key = (item, town)
        if key in cache:
            return cache[key]
        result = None
        found = self.find_supplier(item, town)
        if found is not None:
            supplier, _transport = found
            parts = supplier.split(":")
            if parts[0] == "enterprise" and len(parts) == 2:
                eid = parts[1]
                if eid in self.operations:
                    result = (self.operations[eid].town, eid)
            elif parts[0] == "mine" and len(parts) == 3:
                src = parts[1]
                for e in self.operations.values():
                    if (e.kind == "mine" and e.resource == item
                            and e.town == src):
                        result = (src, e.entity_id)
                        break
            elif parts[0] == "resource" and len(parts) == 3 and item == "grain":
                src = parts[1]
                farm = None
                for e in self.operations.values():
                    if e.kind == "farm" and e.town == src:
                        farm = e
                        break
                if farm is None:
                    best = None
                    for e in self.operations.values():
                        if e.kind != "farm":
                            continue
                        cand = (self.distance(town, e.town), e.town)
                        if best is None or cand < best[0]:
                            best = (cand, e)
                    farm = best[1] if best is not None else None
                if farm is not None:
                    result = (farm.town, farm.entity_id)
        cache[key] = result
        return result

    def _t16_record_grain_draw(self) -> None:
        """Grain draw for the newly published food actuals (step 0,
        one-day lag, the grain pattern). The food layer's tracker
        already decremented _grain_stock_by_town 1:1 for this
        consumption, so this records the draw only (never
        decrements the grain stock twice). Identity-guarded on the
        published dict object, like the tracker: a repeat call
        with the same dict is a no-op. Only when the grain stock
        covers the draw is the full actual recorded; the grain
        stock is over-supplied 4.7-14.7x on the canonical run, so
        the cap below never binds there (measured, not assumed)."""
        published = getattr(self, "food_actual_prev", None)
        if published is None or published is getattr(
                self, "_t16_grain_draw_source", None):
            return
        self._t16_grain_draw_source = published
        day_rec = self._t16_draw_day().setdefault(self.day, {
            "draws": {}, "cost_total": 0.0, "shortfall": {},
            "stock_eod": {}, "production": {}})
        for eid, actual in published.items():
            op = self.operations.get(eid)
            if op is None:
                continue
            # Farm harvest feeds the grain stock (the tracker's
            # production side); record it so the recomputation
            # module can check draws <= production per input.
            if getattr(op, "kind", None) == "farm":
                _pk = (str(op.town), "grain")
                day_rec["production"][_pk] = (
                    day_rec["production"].get(_pk, 0.0) + float(actual))
                continue
            if getattr(op, "output", None) != "food":
                continue
            actual = float(actual)
            if actual <= 0:
                continue
            town = str(op.town)
            # Full actual: the tracker already consumed 1:1 from
            # _grain_stock_by_town (floored at 0.0); this records
            # the draw, never decrements the grain stock twice.
            # Grain is over-supplied 4.7-14.7x on the canonical
            # run, so the stock covers the draw in practice.
            qty = actual
            cache = day_rec.setdefault("_supplier_cache", {})
            resolved = self._t16_resolve_supplier("grain", town, cache)
            if resolved is None:
                day_rec["shortfall"]["grain"] = (
                    day_rec["shortfall"].get("grain", 0.0) + actual)
                continue
            supplier_town, producer_eid = resolved
            cost = qty * self._t16_input_unit_cost("grain")
            ent = day_rec["draws"].setdefault(eid, {
                "town": town, "draws": {}, "cost_total": 0.0})
            ent["draws"]["grain"] = {
                "qty": qty, "cost": cost,
                "supplier_town": supplier_town,
                "supplier_eid": producer_eid}
            ent["cost_total"] += cost
            day_rec["cost_total"] += cost
        day_rec.pop("_supplier_cache", None)

    def _t16_feed_and_draw_inputs(self) -> None:
        """Feed the per-(town, input) stock from today's
        production, then draw transform inputs from it (step(),
        right after the pool-stock production loop, before grid
        allocation). Feed first, draw second, two passes, so the
        draw never depends on operation dict order and today's
        production is available the same day. Mine output and
        metal/lumber output feed the stock at effective_capacity
        (the same basis as the pool add); the draw is the same
        basis, capped at the available stock in the SUPPLIER
        town. Grain is not fed or drawn here: the food layer owns
        its stock and its draw is recorded at step 0
        (_t16_record_grain_draw). TC14-blocked sites never formed,
        so they are not operations and draw 0; zero-output days
        have effective_capacity 0 and draw 0, by construction."""
        stock = getattr(self, "_input_stock_by_town", None)
        if stock is None:
            stock = self._input_stock_by_town = {}
        day_rec = self._t16_draw_day().setdefault(self.day, {
            "draws": {}, "cost_total": 0.0, "shortfall": {},
            "stock_eod": {}, "production": {}})
        production = day_rec["production"]
        # Mine-formation lane (re-rule Q1(c)): the feed credits the
        # exact decrement expressions on attached worlds so N6
        # balances; fallback eff when planet stocks are unattached
        # or the town cell is unknown (pilot unchanged).
        from world_sim.planet_stocks import K_BASE, planet_stocks_of
        _ps = planet_stocks_of(self)
        for op in self.operations.values():
            eff = float(getattr(op, "effective_capacity", 0.0) or 0.0)
            if eff <= 0:
                continue
            if (getattr(op, "kind", None) == "mine"
                    and getattr(op, "resource", None)
                    in ("coal", "iron_ore", "timber")):
                key = (str(op.town), str(op.resource))
                credit = eff
                if _ps is not None:
                    cell = _ps.town_cells.get(op.town)
                    if cell is not None:
                        res = str(op.resource)
                        if res in ("iron_ore", "coal"):
                            credit = (_ps.mine_output(cell, res, eff)
                                      if _ps.known[res][cell] else 0.0)
                        elif res == "timber":
                            frac = (_ps.forest_stock[cell] / K_BASE["forest"]
                                    if K_BASE["forest"] > 0 else 0.0)
                            credit = eff * max(0.0, min(1.0, frac))
                stock[key] = stock.get(key, 0.0) + credit
                production[key] = production.get(key, 0.0) + credit
            elif getattr(op, "output", None) in ("metal", "lumber"):
                key = (str(op.town), str(op.output))
                stock[key] = stock.get(key, 0.0) + eff
                production[key] = production.get(key, 0.0) + eff
        cache: Dict[tuple, object] = {}
        for op in self.operations.values():
            out = getattr(op, "output", None)
            if out not in TRANSFORMS:
                continue
            eff = float(getattr(op, "effective_capacity", 0.0) or 0.0)
            if eff <= 0:
                continue
            town = str(op.town)
            for item, qty in TRANSFORMS[out][0].items():
                if item not in _T16_IN_SCOPE_INPUTS or item == "grain":
                    continue
                demand = eff * float(qty)
                if demand <= 0:
                    continue
                resolved = self._t16_resolve_supplier(item, town, cache)
                if resolved is None:
                    day_rec["shortfall"][item] = (
                        day_rec["shortfall"].get(item, 0.0) + demand)
                    continue
                supplier_town, producer_eid = resolved
                key = (supplier_town, item)
                available = float(stock.get(key, 0.0))
                draw = min(demand, available)
                if draw <= 0:
                    day_rec["shortfall"][item] = (
                        day_rec["shortfall"].get(item, 0.0) + demand)
                    continue
                if draw < demand:
                    day_rec["shortfall"][item] = (
                        day_rec["shortfall"].get(item, 0.0)
                        + (demand - draw))
                stock[key] = available - draw
                cost = draw * self._t16_input_unit_cost(item)
                ent = day_rec["draws"].setdefault(op.entity_id, {
                    "town": town, "draws": {}, "cost_total": 0.0})
                ent["draws"][item] = {
                    "qty": draw, "cost": cost,
                    "supplier_town": supplier_town,
                    "supplier_eid": producer_eid}
                ent["cost_total"] += cost
                day_rec["cost_total"] += cost
        day_rec["stock_eod"] = {
            "%s|%s" % (t, i): v for (t, i), v in stock.items()}
        # Transform-16020 fix (re-rule 4332-4339 Q4(a)): derate the
        # pool add by the recorded input shortfall. Output was booked
        # into pool_stock at full effective_capacity before the draw
        # (step(), pool add loop); an op that did not get its inputs
        # must not keep the full output -- a shortfall with no
        # consequence is not acceptable. Fulfillment is the binding
        # input (min over the op's in-scope non-grain inputs of
        # drawn / demanded); grain is the food layer's domain and
        # herbs/fibre are out of scope, so neither enters it. The
        # derate mirrors the pool add's conditions exactly
        # (lumber/metal/housing_material, tools pre-fix only).
        # Fulfillment is recorded per op (with eff + output) so the
        # recomputation module can re-derive it from the draws.
        day_rec["fulfillment"] = {}
        day_rec["derated"] = {}
        for op in self.operations.values():
            out = getattr(op, "output", None)
            if out not in TRANSFORMS:
                continue
            eff = float(getattr(op, "effective_capacity", 0.0) or 0.0)
            if eff <= 0:
                continue
            fulfillment = 1.0
            for item, qty in TRANSFORMS[out][0].items():
                if item not in _T16_IN_SCOPE_INPUTS or item == "grain":
                    continue
                demand = eff * float(qty)
                if demand <= 0:
                    continue
                drawn = 0.0
                ent = (day_rec["draws"].get(op.entity_id) or {})
                if ent:
                    drawn = float(
                        (ent.get("draws", {}).get(item) or {}).get("qty", 0.0))
                fulfillment = min(fulfillment, drawn / demand)
            day_rec["fulfillment"][op.entity_id] = {
                "fulfillment": fulfillment, "eff": eff, "output": out}
            if fulfillment >= 1.0:
                continue
            if out in ("lumber", "metal", "housing_material") or (
                    out == "tools" and self._tc1_pre_fix_control):
                derate = (1.0 - fulfillment) * eff
                # Lumber+metal warehouse lane (E13, correcting
                # E6): NO stock subtraction for lumber/metal.
                # The subtraction corrects the S0 production add
                # (the op's full effective_capacity was added to
                # pool_stock, so a derated op over-added by
                # `derate`). Lumber/metal are EXCLUDED from the
                # S0 add (this lane), so there is no over-add to
                # correct -- and the panel bar forbids a stock
                # subtraction for a good without an S0 add. E6
                # subtracted the production-scaled derate from
                # warehouse stock (100 cap) and destroyed 69-78%
                # of bought stock by day 40, killing every
                # warehouse's cash cycle. The derate stays
                # RECORDED below (derated_qty/eff) so the
                # recomputation module can re-derive it.
                # TC7 double-count lane: housing_material joins
                # lumber/metal -- no pool subtraction for a good
                # without an S0 add (the panel bar forbids it).
                # Materials-pool replacement: no pool subtraction
                # for any good (the pool is deleted); the derate
                # is recorded unabsorbed, tools pre-fix included.
                _derate_unabsorbed = derate
                day_rec["derated"][op.entity_id] = {
                    "output": out, "fulfillment": fulfillment,
                    "derated_qty": derate, "eff": eff,
                    "warehouse_derate_unabsorbed": _derate_unabsorbed}

    def _resource_stock_cover(self, resource: str,
                              cover_days: Optional[float] = None) -> float:
        """Stock term for the raw-availability gate (SETT item 14, A1).

        The gate compares daily flows, so a stock level enters as
        stock / COVER_DAYS, the same conversion as the farm anchor.
        Grain has a stock record (the food layer's grain stock, via
        the tracker, summed across towns to match the gate's global
        supply scope). Transform-16020 adds a per-(town, input)
        stock record for the five non-grain in-scope inputs (coal,
        iron_ore, timber, metal, lumber), fed by mine/transform
        production and decremented by the operating draw
        (_t16_feed_and_draw_inputs). Gate supply accounting is flow
        OR stock, not both (re-rule 4332-4339 Q2 REDEFINE). Mined
        inputs (coal/iron_ore/timber): flow only -- the stock IS
        accumulated flow, and adding it double-counts production:
        the full five-input term collapses formation (bisect
        2026-11-16: ops 813 -> 374, farms 80 -> 1,
        pass_farm_level FAIL). Produced inputs (metal/lumber):
        explicitly UNGATED in this lane. The shipped
        metal/lumber-only term was a proven no-op twice over
        (unreachable: the gate loop `if item in RESOURCE_PRICES`
        skips metal/lumber and this function is its sole caller
        inside that loop; ~0 in practice: the draw drains metal
        100%, lumber 95.7%/97.0%) and the "only supply signal"
        docstring was FALSE -- no signal exists for produced
        goods in the gate. The dead term is removed here; the
        gate loop is NOT extended. Herbs/fibre still have no
        stock record anywhere in live code, so their term is 0.0;
        the gate for those goods is unchanged, not silently
        redefined.
        """
        if resource != "grain":
            return 0.0
        if cover_days is None:
            cover_days = COVER_DAYS
        total = sum(self.grain_stock_estimate(t) for t in self.towns)
        return total / cover_days if cover_days else 0.0

    def _expand_water_supply(self) -> None:
        """EN-P2 water leg (SETT item 14, A2, step 2): the first live
        writer of Town.water_supply (gaps-log line 472: fixed at
        creation, never raised). Demand-proven only: a town expands
        only on a day its formation phase logged a water-capacity
        Expansion is capped per town per day
        (WATER_EXPANSION_PER_DAY), paid by the town government
        (WATER_EXPANSION_COST_PER_UNIT; uncapped, deficit by
        design -- the pool's affordability cap is gone, so every
        blocked town expands by the full per-day cap). No ceiling:
        supply chases proven blocked demand, and every expansion
        is logged and published (water_supply_base +
        water_expansion_by_town + water_expansion_log) and
        recorded as a SponsorDecision row. Runs after the
        formation phase, so it never pre-empts the same day's
        gate. the first entry-sized in the calibration filing;
        Earth arithmetic is filed separately and the first entry
        numbers never transfer by assumption.
        """
        for town in sorted(self.towns):
            blocks = getattr(self, "_water_blocks_today", {}).get(town, 0)
            if not blocks:
                continue
            country = self._country_of_town(town)
            expansion = WATER_EXPANSION_PER_DAY
            if expansion <= 0:
                continue
            cost = expansion * WATER_EXPANSION_COST_PER_UNIT
            town_obj = self.towns[town]
            before = float(town_obj.water_supply)
            town_obj.water_supply = before + expansion
            _gov_id = f"town_{town.lower()}"
            _b, _a = self._debit_sponsor(
                "government", _gov_id, town, cost)
            self.record_sponsor_decision(
                day=self.day, site_id="", site_kind="water",
                town=town, country_id=country, permit_id="",
                sponsor_id=_gov_id, sponsor_kind="government",
                rule_fired="government-primary", decision_kind="daily",
                amount=cost, sponsor_cash_before=_b,
                sponsor_cash_after=_a, formed_reason="")
            self.water_expansion_by_town[town] = \
                self.water_expansion_by_town.get(town, 0.0) + expansion
            self.water_expansion_log.append({
                "day": self.day, "town": town, "blocks": blocks,
                "expansion": expansion, "cost": cost,
                "supply_before": before,
                "supply_after": float(town_obj.water_supply)})

    def town_grievance(self, town: str) -> float:
        food_demand = self.final_demand(town, "food")
        food_unmet = max(0.0, food_demand - self.local_supply(town, "food"))
        # FOOD CHAIN (D8 step 11a): once the food layer publishes
        # yesterday's DELIVERED supply (physical household
        # consumption, not capacity flow), grievance reads that
        # instead of local_supply.  Formula and thresholds are
        # FROZEN; only the supply input switches, with a one-day
        # lag (publish pattern).  Without a food layer this branch
        # never runs and the formula is exactly the old one.
        delivered = getattr(self, "food_delivered_prev", None)
        if delivered is not None and town in delivered:
            food_unmet = max(0.0, food_demand - float(delivered[town]))
        food_share = (food_unmet / food_demand) if food_demand else 0.0
        displaced = sum(g.size for g in self.displaced if g.location == town)
        disp_share = displaced / max(1.0, self.towns[town].population)
        # Denied applicants add to town grievance, long-lived via
        # applicant_grievance (decayed in step()).
        app_griev = max([v[0] for k, v in self.applicant_grievance.items()
                         if k[0] == town] or [0.0])
        grid = self.grid_state.get(town, {})
        short_share = 0.0
        if grid.get("demand", 0.0) > 0:
            short_share = grid["shortfall"] / grid["demand"]
        return round(min(1.0, food_share * 0.5 + disp_share * 0.3 + 0.1
                         + app_griev * 0.2 + short_share * 0.3), 4)

    def research_problems(self) -> List[str]:
        problems = []
        for good in NEEDS:
            demand = sum(self.final_demand(t, good) for t in self.towns)
            supply = self.country_supply(good)
            if demand - supply > (100.0 if good in ("food", "fuel") else 50.0):
                problems.append(good)
        return problems

    def _skilled_demand(self) -> float:
        return max(0.0, self.total_workforce() * 0.3 - self.graduates_skilled_placed)

    # -- recruitment ------------------------------------------------------
    def _recruit(self, town: str, total: float, skilled_share: float,
                 bucket: str) -> Optional[Tuple[float, float]]:
        """Recruit (labourers, skilled) for `bucket` ('construction' or
        'operating' or 'faculty'). Displaced workers first. Returns
        None if the free + displaced pool is insufficient; on success
        the counters are updated and displaced counts fall.
        TC14 redesign Q9 (register 4184-4200): the construction
        bucket hires PARTIAL-skilled -- the skilled available plus
        labourers covering the shortfall, headcount unchanged -- so
        a site starts when free skilled labour is 0 but free
        labourers suffice. Other buckets keep the strict gate (a
        faculty hire cannot be a labourer). The returned mix is the
        ACTUAL hire (labourers, skilled), not the requested split."""
        led = self.ledgers[town]
        need_lab = total * (1 - skilled_share)
        need_sk = total * skilled_share
        # Displaced first.
        from_disp_lab = min(need_lab, led.displaced_lab)
        from_disp_sk = min(need_sk, led.displaced_skilled)
        rem_lab = need_lab - from_disp_lab
        rem_sk = need_sk - from_disp_sk
        # TC14 redesign Q9 (register 4184-4200), mechanism (ii):
        # partial-skilled recruitment for construction only. Hire
        # the skilled available (free + displaced) and cover the
        # shortfall with labourers; the site still gets `total`
        # workers. Fails only when even the labourer cover does not
        # fit the free labour pool. The graduates-pool decrement
        # below uses the ACTUAL non-displaced skilled hire.
        if bucket == "construction":
            sk_from_free = min(rem_sk, led.free_skilled)
            sk_shortfall = rem_sk - sk_from_free
            if rem_lab + sk_shortfall > led.free_lab + 1e-9:
                return None
            # TC14 re-scoped tenth fix (eleventh panel 4215-4230):
            # count partial-skilled hires (mechanism (ii) firing:
            # skilled shortfall covered by labourers).
            if sk_from_free < rem_sk:
                self._partial_skilled_hires["total"] += 1
                _bt = self._partial_skilled_hires["by_town"]
                _bt[town] = _bt.get(town, 0) + 1
            lab_hired = need_lab + sk_shortfall
            sk_hired = from_disp_sk + sk_from_free
        else:
            if (rem_lab > led.free_lab + 1e-9
                    or rem_sk > led.free_skilled + 1e-9):
                return None
            lab_hired = need_lab
            sk_hired = need_sk
            sk_from_free = rem_sk
        led.displaced_lab -= from_disp_lab
        led.displaced_skilled -= from_disp_sk
        # TC14 eighth fix-first Q4(i): the graduates pool is a
        # consumable stock. Skilled hiring beyond the base share
        # (labour_pool x SKILLED_SHARE) draws it down by the excess
        # of the NEW (non-displaced) skilled hire; displaced re-hires
        # do not consume it (they already did on first hire). The
        # decrement floors at 0 -- once the pool is empty, beyond-base
        # hiring stops on its own via the free_skilled gate above
        # (strict buckets); the construction bucket instead covers
        # a skilled shortfall with labourers (redesign Q9), so its
        # skilled hire is the available amount only.
        # Faculty hires draw the same way (skilled_share 1.0).
        _usage_sk = (led.employed_skilled + led.construction_skilled
                     + led.faculty)
        _base_sk = led.labour_pool * SKILLED_SHARE
        _dec = (max(0.0, _usage_sk + sk_from_free - _base_sk)
                - max(0.0, _usage_sk - _base_sk))
        if _dec > 0.0:
            led.graduates_skilled_pool = max(
                0.0, led.graduates_skilled_pool - _dec)
        # GP10 sink (Step 2 L2): displaced-first rehire debits
        # the displaced PopulationGroup stock in this town,
        # proportional to group size, total group debit ==
        # min(displaced ledger debit, group stock in town).
        # Ledger debit amounts above are unchanged; excess
        # above group stock (shed-only ledger stock) debits
        # the ledger only -- no group is invented and no
        # stock goes negative. Groups at size <= 1e-9 drop.
        # Displaced is a sub-stock label: this debit creates
        # and deletes no canonical people.
        _disp_hired = from_disp_lab + from_disp_sk
        if _disp_hired > 0:
            _groups = [g for g in self.displaced
                       if g.location == town and g.size > 0]
            _group_stock = sum(g.size for g in _groups)
            if _group_stock > 0:
                _debit = min(_disp_hired, _group_stock)
                for _g in _groups:
                    _g.size -= _debit * _g.size / _group_stock
                self.displaced = [
                    g for g in self.displaced
                    if not (g.location == town and g.size <= 1e-9)]
        if bucket == "construction":
            led.construction_lab += lab_hired
            led.construction_skilled += sk_hired
        elif bucket == "operating":
            led.employed_lab += lab_hired
            led.employed_skilled += sk_hired
        elif bucket == "faculty":
            led.faculty += sk_hired + lab_hired  # faculty counted as skilled pool use
            # faculty counter is a headcount; skilled pool accounting
            # in free_skilled subtracts led.faculty as a whole.
        return (lab_hired, sk_hired)

    def _release_construction_to_operating(self, town: str, lab: float, sk: float) -> None:
        led = self.ledgers[town]
        led.construction_lab = max(0.0, led.construction_lab - lab)
        led.construction_skilled = max(0.0, led.construction_skilled - sk)
        led.employed_lab += lab
        led.employed_skilled += sk

    # -- suppliers / margin ----------------------------------------------
    def _build_formation_ctx(self) -> None:
        """Build the phase-scoped formation index (one fused pass).

        Every value is accumulated in exactly the order the live
        scans accumulated it, so floats are bit-identical:
        per-resource demand additions in operations dict order
        (the live _resource_demand loop is a plain += loop, so
        the fused loop is too), and every value the live code
        computed with sum() is accumulated as a per-key list in
        operations order and then summed with sum() itself --
        which matters, because CPython 3.12's sum() uses
        compensated (Neumaier) summation and a naive += loop
        over the same values can differ in the last bits (seen
        in the gate pilot: 119.20000000000002 vs 119.2 for one
        town's energy sum).  Town resource potentials use sum()
        directly, and supplier minima use the same (distance,
        town) / (distance, entity_id) tuples with first-wins on
        ties (strict <).  The supply cache is consulted for the
        enterprise-supplier country-supply gate, exactly as
        find_supplier does."""
        resource_supplier: Dict[Tuple[str, str], Optional[Tuple[str, float]]] = {}
        enterprise_supplier: Dict[Tuple[str, str], Tuple[str, float]] = {}
        demand: Dict[str, float] = {}
        # Per-key value lists, summed with sum() below: the live
        # _mine_supply / energy_used / water_used all use sum(),
        # so a naive += loop here would differ in the last bits.
        mine_cap_lists: Dict[str, List[float]] = {r: [] for r in MINE_OPERATION_RESOURCES}
        energy_lists: Dict[str, List[float]] = {t: [] for t in self.towns}
        water_lists: Dict[str, List[float]] = {t: [] for t in self.towns}
        mine_towns: Dict[str, List[str]] = {r: [] for r in MINE_OPERATION_RESOURCES}
        supply_ok: Dict[str, bool] = {}
        for e in self.operations.values():
            cap = e.effective_capacity
            for item, qty in e.inputs.items():
                demand[item] = demand.get(item, 0.0) + cap * qty
            if e.kind == "mine" and e.resource in mine_cap_lists:
                mine_cap_lists[e.resource].append(e.capacity)
                if e.town not in mine_towns[e.resource]:
                    mine_towns[e.resource].append(e.town)
            if e.town in energy_lists:
                water_lists[e.town].append(e.capacity)
                if e.kind not in ("mine", "energy", "generator", "distributor"):
                    energy_lists[e.town].append(e.capacity)
            if e.output not in RESOURCE_PRICES:
                if e.output not in supply_ok:
                    supply_ok[e.output] = self.country_supply(e.output) > 0
                if supply_ok[e.output]:
                    for tname in self.towns:
                        dist = self.distance(tname, e.town)
                        cand = (dist, e.entity_id)
                        key = (e.output, tname)
                        cur = enterprise_supplier.get(key)
                        if cur is None or cand < cur[0]:
                            enterprise_supplier[key] = (
                                cand, (f"enterprise:{e.entity_id}",
                                       round(0.2 + dist * 0.4, 2)))
        # Strip the comparison tuple out of the stored value.
        enterprise_supplier = {k: v[1] for k, v in enterprise_supplier.items()}
        potentials: Dict[str, float] = {}
        for r in RESOURCE_PRICES:
            potentials[r] = sum(t.resources.get(r, 0.0) for t in self.towns.values())
        mine_supply: Dict[str, float] = {}
        supply: Dict[str, float] = {}
        for r in RESOURCE_PRICES:
            if r in MINE_OPERATION_RESOURCES:
                # Step 3: attached grid towns read cell stocks;
                # _planet_mine_potential returns None (legacy town
                # potentials) when planet stocks/grid are absent,
                # so unattached runs are bit-identical to before.
                cell_pot = self._planet_mine_potential(r, mine_towns[r])
                mine_supply[r] = min(sum(mine_cap_lists[r]),
                                     potentials[r] if cell_pot is None else cell_pot)
                supply[r] = mine_supply[r]
            else:
                supply[r] = potentials[r]
        # FOOD CHAIN (D8 step 11a): formation-phase supply for grain
        # is farm capacity when the food layer is active (same rule
        # as _resource_supply; the ctx overrides that method during
        # the formation phase, so both touch points are needed).
        if getattr(self, "food_layer_active", False):
            supply["grain"] = sum(e.capacity for e in self.operations.values()
                                  if e.kind == "farm")
        for r in RESOURCE_PRICES:
            for tname in self.towns:
                if r in MINE_OPERATION_RESOURCES and mine_supply[r] > 0 and mine_towns[r]:
                    cands = [(self.distance(tname, mt), mt) for mt in mine_towns[r]]
                    src = min(cands)[1]
                    dist = self.distance(tname, src)
                    resource_supplier[(r, tname)] = (
                        f"mine:{src}:{r}", round(0.2 + dist * 0.4, 2))
                    continue
                cands = [(self.distance(tname, tn), tn)
                         for tn, t in self.towns.items()
                         if t.resources.get(r, 0.0) > 0]
                if cands:
                    dist, src = min(cands)
                    resource_supplier[(r, tname)] = (
                        f"resource:{src}:{r}", round(0.2 + dist * 0.4, 2))
                elif self.import_enabled:
                    resource_supplier[(r, tname)] = ("external_market:" + r, 2.0)
                else:
                    resource_supplier[(r, tname)] = None
        self._formation_ctx = {
            "resource_supplier": resource_supplier,
            "enterprise_supplier": enterprise_supplier,
            "demand": demand,
            "supply": supply,
            "mine_supply": mine_supply,
            "energy": {t: sum(v) for t, v in energy_lists.items()},
            "water": {t: sum(v) for t, v in water_lists.items()},
        }

    def find_supplier(self, input_item: str, town: str) -> Optional[Tuple[str, float]]:
        _ctx = getattr(self, "_formation_ctx", None)
        if _ctx is not None:
            if input_item in RESOURCE_PRICES:
                return _ctx["resource_supplier"].get((input_item, town))
            return _ctx["enterprise_supplier"].get((input_item, town))
        if input_item in RESOURCE_PRICES:
            if input_item in MINE_OPERATION_RESOURCES:
                if self._mine_supply(input_item) > 0:
                    # Nearest town with a mine for this resource.
                    cands = []
                    for e in self.operations.values():
                        if e.kind == "mine" and e.resource == input_item:
                            cands.append((self.distance(town, e.town), e.town))
                    src = min(cands)[1] if cands else town
                    dist = self.distance(town, src)
                    return (f"mine:{src}:{input_item}", round(0.2 + dist * 0.4, 2))
                # No mine yet: geological potential is the supplier
                # for the purpose of forming the FIRST mine, and for
                # energy works burning coal potential. Ordinary
                # enterprises must wait for a mine; see try_form.
                cands = [(self.distance(town, tname), tname)
                         for tname, t in self.towns.items()
                         if t.resources.get(input_item, 0.0) > 0]
                if cands:
                    dist, src = min(cands)
                    return (f"resource:{src}:{input_item}", round(0.2 + dist * 0.4, 2))
                if self.import_enabled:
                    return ("external_market:" + input_item, 2.0)
                return None
            cands = [(self.distance(town, tname), tname)
                     for tname, t in self.towns.items()
                     if t.resources.get(input_item, 0.0) > 0]
            if cands:
                dist, src = min(cands)
                return (f"resource:{src}:{input_item}", round(0.2 + dist * 0.4, 2))
            if self.import_enabled:
                return ("external_market:" + input_item, 2.0)
            return None
        best = None
        for e in self.operations.values():
            if e.output != input_item:
                continue
            if self.country_supply(input_item) > 0:
                dist = self.distance(town, e.town)
                cand = (dist, e.entity_id)
                if best is None or cand < best[0]:
                    best = (cand, f"enterprise:{e.entity_id}", round(0.2 + dist * 0.4, 2))
        return best[1:] if best else None

    def _margin(self, output: str, suppliers: Dict[str, Tuple[str, float]],
                inputs: Dict[str, float], price: float,
                town: Optional[str] = None) -> float:
        cost = 0.0
        transport = 0.0
        for item, qty in inputs.items():
            if item in RESOURCE_PRICES:
                cost += qty * RESOURCE_PRICES[item]
            elif item in TRANSFORMS:
                cost += qty * TRANSFORMS[item][1]
            transport += qty * suppliers[item][1]
        # Wage backbone: the margin embeds one day of labour at the
        # operative blended wage.  The formation caller knows the
        # town, so pass it; with no town, the published mean (the
        # same fallback the town-less readers use).
        wage = _wage_for(self, town) if town else _wage_mean(self)
        return round(price - cost - wage - transport, 2)

    # -- energy grid ------------------------------------------------------
    def _solar_base_factor(self) -> float:
        """Base solar factor before the daylight fraction.

        The 0.30 floor is gone for solar ONLY (tribunal R1); the
        0.80 cap stays. The raw sine term ranges over [0.30, 0.80].
        """
        return min(0.80, 0.55 + 0.25 * math.sin(self.day * 0.9))

    def solar_phase_factors(self) -> Dict[str, float]:
        """Per-phase solar capacity factors, keyed by PHASE_NAMES.

        Night is identically 0.0; morning, noon, and evening each
        carry the base factor. The fraction-weighted sum is the
        daily factor: daylight fraction times base factor.
        """
        base = self._solar_base_factor()
        return {"night": 0.0, "morning": base, "noon": base,
                "evening": base}

    def generator_cf(self, op: COperation) -> float:
        """Daily capacity factor for a generator.  Renewables vary,
        never flat 100%; coal is flat 1.0 before fuel limiting.
        Solar is the analytic-phase decomposition (tribunal R1):
        the fraction-weighted sum of the per-phase factors."""
        t = op.generator_type
        if t == "solar":
            phases = self.solar_phase_factors()
            return sum(PHASE_FRACTIONS[i] * phases[name]
                       for i, name in enumerate(PHASE_NAMES))
        if t == "wind":
            return max(0.20, min(0.80, 0.50 + 0.30 * math.cos(self.day * 0.6)))
        if t == "hydro":
            base = min(0.90, 0.50 + self.towns[op.town].water_supply / 1000.0)
            return max(0.50, min(0.95, base + 0.10 * math.sin(self.day * 0.4)))
        return 1.0

    def grid_demand(self, town: str) -> float:
        """Power demand: enterprise demand + town consumer demand."""
        return self.energy_used(town) + self.towns[town].population * POP_POWER_PER_CAPITA

    # -- grid A: maintenance reservation + cash-gate deletion -----
    # Register 6258/6233. Reservation point stated: cw.step
    # day-start, before op tool replenishment (first warehouse
    # draw of the cw day). Whole repairs only, atomic tools+metal,
    # existing priority (generators operations order, then lines
    # lines order). Unspent releases at end of _grid_maintenance,
    # zero day-end, lazy state only (checkpoint HELD, 6201).
    # _grid_maint_off restores the parent whole: cash gate back,
    # no reservation, no demand term, no rows/tags.

    def _grid_maint_is_off(self) -> bool:
        return bool(getattr(self, "_grid_maint_off", False))

    # -- grid C: permit need term; grid D: site freeze ----------
    # Register 6234 (C) + 6271 (D design panel 2026-12-23).
    # C: bounded need term, energy applications only, dial
    # 0.25 one run. D: complete-but-deferred site freezes at
    # duration, daily open re-check, no accrual; frozen sites
    # count 2-site caps parent-form (cap-exclusion dropped to
    # F panel, causal in cells twice); pacing fall-through
    # dropped automatic bar 3 (pacing-only s25 store 0 on
    # parent134 cells, freeze-only store >0). _grid_c_off /
    # _grid_d_off lazy flags restore parent exact per lane
    # (anchor controls); no checkpoint surface (HELD).

    def _grid_c_is_off(self) -> bool:
        return bool(getattr(self, "_grid_c_off", False))

    def _grid_d_is_off(self) -> bool:
        return bool(getattr(self, "_grid_d_off", False))

    # -- grid F1: delivered-arm formation gate ---------------
    # Register 6275 (2-1, A dissent preserved): pauses new
    # generator formation only when healthy/demand incl wf0
    # > GRID_F1_DIAL AND delivered/demand >= 1-0.25 AND
    # shortfall/demand <= 0.25 (parent need dial 0.25 named,
    # no new constant; shortfall<=10 arm would duplicate
    # the parent formation trigger exactly, biting 0
    # town-days in post-D cells). Ratios incl/excl wf0 +
    # wf0 share filed every claim. Protection: wf0 output
    # vanishes -> delivered falls -> short -> gate opens.
    # Cap-exclusion NOT in F1 (6275(3)); F2 not queued.
    # _grid_f1_off lazy flag restores parent exact; no
    # checkpoint surface (HELD).

    def _grid_f1_is_off(self) -> bool:
        return bool(getattr(self, "_grid_f1_off", False))

    def _grid_f1_ratios(self, town: str):
        """(healthy/demand incl wf0, staffed excl wf0,
        delivered/demand, wf0 output share) or None."""
        demand = self.grid_demand(town)
        if demand <= 0.0:
            return None
        st = self.grid_state.get(town) or {}
        delivered = float(st.get("delivered", 0.0))
        healthy = 0.0
        staffed = 0.0
        gout = 0.0
        wf0out = 0.0
        for e in self.operations.values():
            if e.town != town or e.kind != "generator":
                continue
            cap_h = float(e.capacity) * (0.5 + 0.5 * float(e.condition))
            healthy += cap_h
            out = float(getattr(e, "_grid_output", 0.0))
            gout += out
            if e.workforce > 0:
                staffed += cap_h
            else:
                wf0out += out
        return (healthy / demand, staffed / demand,
                delivered / demand,
                wf0out / gout if gout > 0 else None)

    def _grid_f1_gate_closed(self, town: str) -> bool:
        if self._grid_f1_is_off():
            return False
        r = self._grid_f1_ratios(town)
        if r is None:
            return False
        healthy_ratio, _staffed, delivered_ratio, _wf0 = r
        return (healthy_ratio > GRID_F1_DIAL
                and delivered_ratio >= 1.0 - 0.25
                and (1.0 - delivered_ratio) <= 0.25)

    def _site_frozen(self, site) -> bool:
        """Complete-but-deferred: built, pacing-deferred at
        open. Frozen sites freeze at duration; caps still
        count them parent-form (6271, cap-exclusion to F)."""
        return (not self._grid_d_is_off()
                and site.progress >= site.duration)

    def _grid_need_term(self, app: PermitApplication) -> float:
        """0.25 x clamp(shortfall/demand, 0, 1); exactly 0 at
        zero shortfall and for non-energy applications."""
        if app.kind not in ("generator", "distributor", "power_line"):
            return 0.0
        demand = self.grid_demand(app.town)
        if demand <= 0.0:
            return 0.0
        st = self.grid_state.get(app.town) or {}
        shortfall = max(0.0, demand - float(st.get("delivered", 0.0)))
        return 0.25 * max(0.0, min(1.0, shortfall / demand))

    def _pacing_block(self, inputs, effcap):
        """First mined input whose allocation ratio would fall
        below STARVED_RATIO, as (resource, ratio, supply,
        demand, added), else None. Same supply/demand sums as
        the parent inline open gate; no side effects."""
        mine_inputs = {r: q for r, q in inputs.items()
                       if r in MINE_OPERATION_RESOURCES}
        for resource, qty in mine_inputs.items():
            demand = sum(o.base_effective_capacity * o.inputs.get(resource, 0.0)
                         for o in self.operations.values())
            supply = self._mine_supply(resource)
            total = demand + effcap * qty
            ratio = 1.0 if total <= 0 else min(1.0, supply / total)
            if ratio < STARVED_RATIO:
                return (resource, ratio, supply, demand, effcap * qty)
        return None

    def _grid_maint_sponsor(self, obj, town):
        """(kind, id) payer, or None for a malformed stamp.

        Stamped sponsor if present; else the town government
        (municipal default, register 6231 -- the existing payer).
        A kind stamped with an empty id, or an unknown town, is a
        missing sponsor: loud row, no repair."""
        kind = getattr(obj, "sponsor_kind", "") or ""
        sid = getattr(obj, "sponsor_id", "") or ""
        if sid:
            return (kind or "government", sid)
        if kind:
            return None
        if town not in self.towns:
            return None
        return ("government", f"town_{town.lower()}")

    def _grid_maintenance_need(self, town: str, good: str) -> float:
        """Warehouse demand term: maintenance pipeline need.

        Generators in town at/below threshold+decay and lines into
        town at/below threshold+decay -- assets that will attempt
        repair tomorrow plus today's failures -- whole-repair need
        at predicted post-decay deficit. The market buy formula
        nets stock and outstanding backlog, so the backlog pile is
        a stock target, never re-asked cumulatively."""
        if self._grid_maint_is_off() or good not in ("tools", "metal"):
            return 0.0
        rate = 0.05 if good == "tools" else 0.02
        total = 0.0
        for op in self.operations.values():
            if op.kind != "generator" or op.town != town:
                continue
            after = max(0.0, op.condition - GRID_CONDITION_DECAY_GEN)
            if after <= GRID_MAINTENANCE_THRESHOLD:
                total += (1.0 - after) * op.capacity * rate
        for line in self.lines.values():
            if line.dest_town != town:
                continue
            after = max(0.0, line.condition - GRID_CONDITION_DECAY_LINE)
            if after <= GRID_MAINTENANCE_THRESHOLD:
                total += (1.0 - after) * line.capacity * rate
        return total

    def _grid_maint_reserve_day(self) -> None:
        """Day-start reservation plan for today's attempts."""
        if self._grid_maint_is_off():
            return
        plan = {}
        reserved = {}
        avail = {}
        def _avail(town, good):
            if (town, good) not in avail:
                avail[(town, good)] = self.warehouse_stock_in_town(
                    town, good)
            return avail[(town, good)]
        assets = []
        for op in self.operations.values():
            if op.kind != "generator":
                continue
            after = max(0.0, op.condition - GRID_CONDITION_DECAY_GEN)
            if after <= GRID_MAINTENANCE_THRESHOLD:
                assets.append(("generator", op, op.town, after))
        for line in self.lines.values():
            after = max(0.0, line.condition - GRID_CONDITION_DECAY_LINE)
            if after <= GRID_MAINTENANCE_THRESHOLD:
                assets.append(("line", line, line.dest_town, after))
        for kind, obj, town, after in assets:
            deficit = 1.0 - after
            tools_need = deficit * obj.capacity * 0.05
            metal_need = deficit * obj.capacity * 0.02
            entry = {"kind": kind, "town": town,
                     "tools_need": tools_need,
                     "metal_need": metal_need,
                     "reserved": False, "cause": ""}
            if kind == "generator":
                sponsor = self._grid_maint_sponsor(obj, town)
            else:
                sponsor = self._grid_line_sponsor(obj)
            if sponsor is None:
                entry["cause"] = "sponsor"
            elif _avail(town, "tools") + 1e-9 < tools_need:
                entry["cause"] = "tools"
            elif _avail(town, "metal") + 1e-9 < metal_need:
                entry["cause"] = "metal"
            else:
                entry["reserved"] = True
                entry["cause"] = "ok"
                avail[(town, "tools")] -= tools_need
                avail[(town, "metal")] -= metal_need
                reserved[(town, "tools")] = (
                    reserved.get((town, "tools"), 0.0) + tools_need)
                reserved[(town, "metal")] = (
                    reserved.get((town, "metal"), 0.0) + metal_need)
            plan[obj.entity_id] = entry
        self._grid_maint_plan = {"day": self.day, "entries": plan}
        self._grid_maint_reserved = dict(reserved)
        self._grid_maint_reserved_day = dict(reserved)

    def _grid_line_sponsor(self, line):
        dist = None
        for op in self.operations.values():
            if op.kind == "distributor" and op.town == line.dest_town:
                dist = op
                break
        if dist is not None and (getattr(dist, "sponsor_id", "")
                                 or getattr(dist, "sponsor_kind", "")):
            return self._grid_maint_sponsor(dist, line.dest_town)
        if line.dest_town not in self.towns:
            return None
        return ("government", f"town_{line.dest_town.lower()}")

    def _grid_maint_record(self, kind, obj, town, tools_need,
                           metal_need, ok, cause, sponsor,
                           reserved_flag):
        rows = getattr(self, "grid_maint_rows", None)
        if rows is None:
            rows = self.grid_maint_rows = []
        rows.append({
            "day": int(self.day), "asset_id": obj.entity_id,
            "kind": kind, "town": town,
            "tools_need": float(tools_need),
            "metal_need": float(metal_need),
            "ok": bool(ok), "cause": cause,
            "reserved": bool(reserved_flag),
            "sponsor_kind": sponsor[0] if sponsor else "",
            "sponsor_id": sponsor[1] if sponsor else "",
            "workforce": float(getattr(obj, "workforce", -1.0)),
            "cash": (float(obj.cash)
                     if hasattr(obj, "cash") else None)})
        if ok:
            dec = getattr(self, "grid_maint_decisions", None)
            if dec is None:
                dec = self.grid_maint_decisions = []
            dec.append({
                "day": int(self.day), "asset_id": obj.entity_id,
                "kind": kind, "town": town,
                "tools": float(tools_need),
                "metal": float(metal_need),
                "sponsor_kind": sponsor[0], "sponsor_id": sponsor[1],
                "list_cost": float(
                    tools_need * MAT_PRICES["tools"]
                    + metal_need * MAT_PRICES["metal"])})

    def _grid_maint_execute(self, kind, obj, town, sponsor):
        """Draw the whole repair from reserved/free stock, reset
        condition, record rows. Caller checked stock/sponsor."""
        plan = getattr(self, "_grid_maint_plan", None) or {}
        entry = None
        if plan.get("day") == self.day:
            entry = (plan.get("entries") or {}).get(obj.entity_id)
        if entry is not None and entry["reserved"]:
            tools_need = entry["tools_need"]
            metal_need = entry["metal_need"]
        else:
            deficit = 1.0 - obj.condition
            tools_need = deficit * obj.capacity * 0.05
            metal_need = deficit * obj.capacity * 0.02
        drawn_t = self.draw_from_warehouses(
            town, "tools", tools_need, sponsor[0], sponsor[1],
            purpose="grid_maintenance", asset_id=obj.entity_id,
            maintenance=bool(entry and entry["reserved"]))
        drawn_m = self.draw_from_warehouses(
            town, "metal", metal_need, sponsor[0], sponsor[1],
            purpose="grid_maintenance", asset_id=obj.entity_id,
            maintenance=bool(entry and entry["reserved"]))
        assert drawn_t + 1e-9 >= tools_need, (drawn_t, tools_need)
        assert drawn_m + 1e-9 >= metal_need, (drawn_m, metal_need)
        obj.condition = 1.0
        self._grid_maint_record(
            kind, obj, town, tools_need, metal_need, True, "ok",
            sponsor, bool(entry and entry["reserved"]))
        return True

    def _maintain(self, kind: str, obj) -> bool:
        """Maintenance: restores condition to 1.0 if tools and
        metal are available. Grid A: the obj.cash affordability
        gate is DELETED (register 6233) -- the sponsor pays the
        warehouse sale at settlement, deficits rowed there.
        _grid_maint_off restores the parent gate exact."""
        if self._grid_maint_is_off():
            return self._maintain_parent(kind, obj)
        deficit = 1.0 - obj.condition
        if deficit <= 0.01:
            return False
        cap = obj.capacity if hasattr(obj, "capacity") else 0.0
        tools_need = deficit * cap * 0.05
        metal_need = deficit * cap * 0.02
        sponsor = self._grid_maint_sponsor(obj, obj.town)
        plan = getattr(self, "_grid_maint_plan", None) or {}
        entry = None
        if plan.get("day") == self.day:
            entry = (plan.get("entries") or {}).get(obj.entity_id)
        if sponsor is None:
            self.timeline.append(LogEntry(
                self.day, "grid_maintenance_no_sponsor", obj.name,
                "generator maintenance: MISSING SPONSOR, no repair",
                obj.entity_id, obj.town))
            self._grid_maint_record(
                kind, obj, obj.town, tools_need, metal_need,
                False, "sponsor", None, False)
            return False
        if entry is not None and not entry["reserved"]:
            self._grid_maint_record(
                kind, obj, obj.town, entry["tools_need"],
                entry["metal_need"], False, entry["cause"],
                sponsor, False)
            return False
        if entry is None:
            _res = getattr(self, "_grid_maint_reserved", {}) or {}
            if (self.warehouse_stock_in_town(obj.town, "tools")
                    - _res.get((obj.town, "tools"), 0.0)
                    + 1e-9 < tools_need):
                self._grid_maint_record(
                    kind, obj, obj.town, tools_need, metal_need,
                    False, "tools", sponsor, False)
                return False
            if (self.warehouse_stock_in_town(obj.town, "metal")
                    - _res.get((obj.town, "metal"), 0.0)
                    + 1e-9 < metal_need):
                self._grid_maint_record(
                    kind, obj, obj.town, tools_need, metal_need,
                    False, "metal", sponsor, False)
                return False
        return self._grid_maint_execute(kind, obj, obj.town, sponsor)

    def _maintain_parent(self, kind: str, obj) -> bool:
        """Parent _maintain verbatim (_grid_maint_off control)."""
        deficit = 1.0 - obj.condition
        if deficit <= 0.01:
            return False
        cap = obj.capacity if hasattr(obj, "capacity") else 0.0
        tools_need = deficit * cap * 0.05
        metal_need = deficit * cap * 0.02
        cost = tools_need * MAT_PRICES["tools"] + metal_need * MAT_PRICES["metal"]
        cash = obj.cash if hasattr(obj, "cash") else None
        if self.warehouse_stock_in_town(obj.town, "tools") + 1e-9 < tools_need:
            return False
        if self.warehouse_stock_in_town(obj.town, "metal") + 1e-9 < metal_need:
            return False
        if cash is not None and cash + 1e-9 < cost:
            return False
        _payer_kind = getattr(obj, "sponsor_kind", "") or "government"
        _payer_id = (getattr(obj, "sponsor_id", "")
                     or f"town_{obj.town.lower()}")
        self.draw_from_warehouses(
            obj.town, "tools", tools_need, _payer_kind, _payer_id)
        self.draw_from_warehouses(
            obj.town, "metal", metal_need, _payer_kind, _payer_id)
        obj.condition = 1.0
        return True

    def _grid_maintenance(self) -> None:
        """Condition falls with use; at/below threshold, maintenance
        is attempted. Grid A: reservation plan (day-start) decides
        whole repairs, cash gate deleted, unspent reservation
        releases here, zero day-end. Off: parent form exact."""
        if self._grid_maint_is_off():
            self._grid_maintenance_parent()
            return
        # Direct calls (tests) without a day-start plan: build it
        # now from pre-decay condition, same form.
        plan = getattr(self, "_grid_maint_plan", None) or {}
        if plan.get("day") != self.day:
            self._grid_maint_reserve_day()
        try:
            for op in self.operations.values():
                if op.kind == "generator":
                    op.condition = max(
                        0.0, op.condition - GRID_CONDITION_DECAY_GEN)
                    if op.condition <= GRID_MAINTENANCE_THRESHOLD:
                        if self._maintain("generator", op):
                            self.timeline.append(LogEntry(
                                self.day, "grid_maintenance", op.name,
                                f"generator maintenance: condition restored to 1.00, "
                                f"output recovers (cash ${op.cash:,.0f})",
                                op.entity_id, op.town))
                        else:
                            self.timeline.append(LogEntry(
                                self.day, "grid_maintenance_failed", op.name,
                                f"generator maintenance FAILED (tools stock "
                                f"{self.warehouse_stock_in_town(op.town, 'tools'):.1f}, cash "
                                f"${op.cash:,.0f}): condition stays {op.condition:.2f}, "
                                f"output stays degraded",
                                op.entity_id, op.town))
            for line in self.lines.values():
                line.condition = max(
                    0.0, line.condition - GRID_CONDITION_DECAY_LINE)
                if line.condition > GRID_MAINTENANCE_THRESHOLD:
                    continue
                deficit = 1.0 - line.condition
                tools_need = deficit * line.capacity * 0.05
                metal_need = deficit * line.capacity * 0.02
                sponsor = self._grid_line_sponsor(line)
                plan = getattr(self, "_grid_maint_plan", None) or {}
                entry = (plan.get("entries") or {}).get(
                    line.entity_id)
                if sponsor is None:
                    self.timeline.append(LogEntry(
                        self.day, "grid_maintenance_no_sponsor",
                        line.name,
                        "line maintenance: MISSING SPONSOR, no repair",
                        line.entity_id, line.dest_town))
                    self._grid_maint_record(
                        "line", line, line.dest_town, tools_need,
                        metal_need, False, "sponsor", None, False)
                    continue
                if entry is not None and not entry["reserved"]:
                    self._grid_maint_record(
                        "line", line, line.dest_town,
                        entry["tools_need"], entry["metal_need"],
                        False, entry["cause"], sponsor, False)
                    continue
                if entry is None:
                    _res = getattr(
                        self, "_grid_maint_reserved", {}) or {}
                    if (self.warehouse_stock_in_town(
                            line.dest_town, "tools")
                            - _res.get((line.dest_town, "tools"), 0.0)
                            + 1e-9 < tools_need):
                        self._grid_maint_record(
                            "line", line, line.dest_town, tools_need,
                            metal_need, False, "tools", sponsor,
                            False)
                        continue
                    if (self.warehouse_stock_in_town(
                            line.dest_town, "metal")
                            - _res.get((line.dest_town, "metal"), 0.0)
                            + 1e-9 < metal_need):
                        self._grid_maint_record(
                            "line", line, line.dest_town, tools_need,
                            metal_need, False, "metal", sponsor,
                            False)
                        continue
                self._grid_maint_execute(
                    "line", line, line.dest_town, sponsor)
                self.timeline.append(LogEntry(
                    self.day, "grid_maintenance", line.name,
                    f"line maintenance: condition restored to 1.00",
                    line.entity_id, line.dest_town))
        finally:
            # Release unspent reservation same day, zero day-end.
            _day_rows = getattr(self, "grid_maint_day_rows", None)
            if _day_rows is None:
                _day_rows = self.grid_maint_day_rows = []
            _reserved_day = getattr(
                self, "_grid_maint_reserved_day", {}) or {}
            _left = getattr(self, "_grid_maint_reserved", {}) or {}
            for (_town, _good), _qty in sorted(_reserved_day.items()):
                _day_rows.append({
                    "day": int(self.day), "town": _town,
                    "good": _good, "reserved": float(_qty),
                    "released": float(_left.get((_town, _good), 0.0)),
                    "stock_end": float(self.warehouse_stock_in_town(
                        _town, _good))})
            self._grid_maint_reserved = {}
            self._grid_maint_reserved_day = {}

    def _grid_maintenance_parent(self) -> None:
        """Condition falls with use; at/below threshold, maintenance
        is attempted (tools/metal/cash).  If tools are absent,
        maintenance fails and the generator/line stays degraded --
        the neglected case, logged, not hidden."""
        for op in self.operations.values():
            if op.kind == "generator":
                op.condition = max(0.0, op.condition - GRID_CONDITION_DECAY_GEN)
                if op.condition <= GRID_MAINTENANCE_THRESHOLD:
                    if self._maintain("generator", op):
                        self.timeline.append(LogEntry(
                            self.day, "grid_maintenance", op.name,
                            f"generator maintenance: condition restored to 1.00, "
                            f"output recovers (cash ${op.cash:,.0f})",
                            op.entity_id, op.town))
                    else:
                        self.timeline.append(LogEntry(
                            self.day, "grid_maintenance_failed", op.name,
                            f"generator maintenance FAILED (tools stock "
                            f"{self.warehouse_stock_in_town(op.town, 'tools'):.1f}, cash "
                            f"${op.cash:,.0f}): condition stays {op.condition:.2f}, "
                            f"output stays degraded",
                            op.entity_id, op.town))
        # GRID FUSION (Tier A item 4, local to this method): the
        # first distributor per destination town, in operations
        # order -- exactly what the per-line next() scan returned.
        _dist_by_town: Dict[str, object] = {}
        for _o in self.operations.values():
            if _o.kind == "distributor" and _o.town not in _dist_by_town:
                _dist_by_town[_o.town] = _o
        for line in self.lines.values():
            line.condition = max(0.0, line.condition - GRID_CONDITION_DECAY_LINE)
            if line.condition <= GRID_MAINTENANCE_THRESHOLD:
                # Lines are owned by the destination town's distributor
                # if one exists, else by the destination town's
                # government. Materials-pool replacement: tools/metal
                # are bought from the destination town's warehouses
                # (a real sale at clearing + delivery fee, settled in
                # the market step); the distributor's sponsor pays,
                # else the dest-town government. The distributor-cash
                # affordability gate is preserved; the old list-price
                # debit is deleted so the material is paid for once,
                # through the warehouse sale.
                dist = _dist_by_town.get(line.dest_town)
                deficit = 1.0 - line.condition
                tools_need = deficit * line.capacity * 0.05
                metal_need = deficit * line.capacity * 0.02
                cost = tools_need * MAT_PRICES["tools"] + metal_need * MAT_PRICES["metal"]
                ok = (self.warehouse_stock_in_town(
                          line.dest_town, "tools") >= tools_need - 1e-9
                      and self.warehouse_stock_in_town(
                          line.dest_town, "metal") >= metal_need - 1e-9)
                if ok and dist is not None and dist.cash < cost - 1e-9:
                    ok = False
                if ok:
                    if dist is not None and getattr(
                            dist, "sponsor_id", ""):
                        _payer_kind = dist.sponsor_kind or "government"
                        _payer_id = dist.sponsor_id
                    else:
                        _payer_kind = "government"
                        _payer_id = f"town_{line.dest_town.lower()}"
                    self.draw_from_warehouses(
                        line.dest_town, "tools", tools_need,
                        _payer_kind, _payer_id)
                    self.draw_from_warehouses(
                        line.dest_town, "metal", metal_need,
                        _payer_kind, _payer_id)
                    line.condition = 1.0
                    self.timeline.append(LogEntry(
                        self.day, "grid_maintenance", line.name,
                        f"line maintenance: condition restored to 1.00",
                        line.entity_id, line.dest_town))

    def _grid_allocate(self) -> None:
        """Generate, allocate via lines, sell via distributors.
        Ownership (documented): generator companies own generators
        and are paid wholesale for power actually allocated;
        distributors (one per town, when formed) own lines to their
        town, buy wholesale, sell retail.  Construction sites are
        paid from world capital; company cash is operating cash
        only.  Within-town distribution is simplified: local
        generation supplies its own town without a line."""
        if self.grid_last_day == self.day:
            # TC14 third fix-first Q1(iii): a same-day re-call (sites
            # completed after the grid phase change live demand) --
            # refresh the stamped demand from live operations before
            # returning, so the stamped demand matches grid_demand().
            # The allocation itself is NOT re-run: delivered,
            # shortfall and power_factor stay as stamped.
            for town in self.towns:
                self.grid_state[town]["demand"] = self.grid_demand(town)
            return
        self.grid_last_day = self.day
        # Generator outputs.
        gen_output: Dict[str, float] = {}
        fuel_avail = self._mine_supply("coal")
        fuel_used_total = 0.0
        for op in self.operations.values():
            if op.kind != "generator":
                continue
            spec = GENERATOR_TYPES.get(op.generator_type, GENERATOR_TYPES["coal"])
            cf = self.generator_cf(op)
            cond_factor = 0.5 + 0.5 * op.condition
            desired = op.capacity * cf * cond_factor * op.training_factor * op.tool_factor
            if spec["fuel"] == "coal":
                fuel_need = desired * spec["fuel_per_output"]
                fuel_left = max(0.0, fuel_avail - fuel_used_total)
                if fuel_need > fuel_left + 1e-9 and fuel_need > 0:
                    desired = fuel_left / spec["fuel_per_output"] if fuel_left > 0 else 0.0
                    fuel_need = fuel_left
                fuel_used_total += fuel_need
                op.power_factor = 1.0
            gen_output[op.entity_id] = desired
            op._grid_output = desired  # type: ignore[attr-defined]
        # Per-town allocation, pro-rata: a town's generation is
        # shared between local demand and export commitments in
        # proportion to demand vs line capacity, so a line never
        # starves its home town to zero (the old first-town-first
        # loop did exactly that: after a the grain town->the iron town line
        # opened, the grain town delivered fell from ~17 to 0 because
        # the iron town, processed first, took all of the grain town's
        # generation), and never gets zero when source generation
        # and destination demand both exist.  Local pool is
        # reserved first for every town, then lines draw only
        # from the export pool.
        # GRID FUSION (Tier A item 4, local to this method, no
        # persistent state): one pass over operations for
        # per-town generation and enterprise energy use, and one
        # pass over lines for export capacity.  Each per-key
        # value is collected as a list in operations/lines order
        # and summed with sum() itself, because the live code
        # computed these with sum() (compensated summation in
        # CPython 3.12) and a naive += loop differs in the last
        # bits.  grid_demand's energy component is the same
        # fused energy sum.
        _gen_lists: Dict[str, List[float]] = {}
        _energy_lists: Dict[str, List[float]] = {}
        for op in self.operations.values():
            if op.kind == "generator":
                _gen_lists.setdefault(op.town, []).append(gen_output[op.entity_id])
            if op.kind not in ("mine", "energy", "generator", "distributor"):
                _energy_lists.setdefault(op.town, []).append(op.capacity)
        gen_total: Dict[str, float] = {t: sum(v) for t, v in _gen_lists.items()}
        for t in self.towns:
            gen_total.setdefault(t, 0)
        energy_by_town: Dict[str, float] = {t: sum(_energy_lists.get(t, [])) for t in self.towns}
        demand_by_town: Dict[str, float] = {}
        _export_lists: Dict[str, List[float]] = {}
        for line in self.lines.values():
            _export_lists.setdefault(line.source_town, []).append(line.effective_capacity)
        export_cap: Dict[str, float] = {t: sum(_export_lists.get(t, [])) for t in self.towns}
        for town in self.towns:
            demand_by_town[town] = (energy_by_town.get(town, 0.0) * ENERGY_PER_UNIT
                                    + self.towns[town].population * POP_POWER_PER_CAPITA)
        surplus: Dict[str, float] = {}
        delivered_by_town: Dict[str, float] = {}
        allocated_cost: Dict[str, float] = {}
        for town in self.towns:
            demand = demand_by_town[town]
            total_claim = demand + export_cap[town]
            if total_claim > 0:
                local = min(demand, gen_total[town] * demand / total_claim)
            else:
                local = 0.0
            surplus[town] = gen_total[town] - local
            delivered_by_town[town] = local
            allocated_cost[town] = local
        for line in self.lines.values():
            dest = line.dest_town
            src = line.source_town
            if dest not in self.towns or src not in surplus:
                continue
            need = demand_by_town[dest] - delivered_by_town[dest]
            if need <= 0 or surplus[src] <= 0:
                line.flow = 0.0
                continue
            flow_cap = line.effective_capacity
            max_delivered = min(flow_cap, need, surplus[src] * (1.0 - line.loss))
            src_needed = max_delivered / (1.0 - line.loss) if line.loss < 1 else max_delivered
            line.flow = max_delivered
            delivered_by_town[dest] += max_delivered
            allocated_cost[dest] += src_needed
            surplus[src] -= src_needed
        # GRID FUSION (continued): one pass for the per-town
        # enterprise lists and their energy demand, in operations
        # order -- exactly the lists the two per-town scans built.
        # Demand products are collected as lists and summed with
        # sum(), as the live code did.
        ops_by_town: Dict[str, List] = {t: [] for t in self.towns}
        _ent_lists: Dict[str, List[float]] = {}
        for op in self.operations.values():
            if op.kind not in ("mine", "generator", "distributor", "energy"):
                ops_by_town.setdefault(op.town, []).append(op)
                _ent_lists.setdefault(op.town, []).append(op.capacity * ENERGY_PER_UNIT)
        town_ent_demand_by_town: Dict[str, float] = {
            t: sum(_ent_lists.get(t, [])) for t in self.towns}
        for town in self.towns:
            demand = demand_by_town[town]
            delivered = delivered_by_town[town]
            shortfall = max(0.0, demand - delivered)
            power_factor = 0.5 + 0.5 * (delivered / demand) if demand > 0 else 1.0
            # HOOK (companies/utilities layer, world_sim/companies.py):
            # yesterday's water-delivery factor multiplies the grid
            # power factor, so a water shortfall slows production
            # the same 0.5-floor way power does.  Absent the hook
            # (water_factor_by_town unset) the factor is 1.0 and
            # behaviour is exactly the original grid-only factor.
            water_factor = getattr(self, "water_factor_by_town", {}).get(town, 1.0)
            combined_factor = power_factor * water_factor
            self.grid_state[town] = {
                "demand": demand, "delivered": delivered, "shortfall": shortfall,
                "power_factor": power_factor, "allocated": allocated_cost[town],
                "water_factor": water_factor, "combined_factor": combined_factor,
            }
            for op in ops_by_town.get(town, []):
                op.power_factor = combined_factor
            # Enterprise power cost: demand share * retail price.
            town_ops = ops_by_town.get(town, [])
            town_ent_demand = town_ent_demand_by_town.get(town, 0.0)
            for op in town_ops:
                share = (op.capacity * ENERGY_PER_UNIT / town_ent_demand) if town_ent_demand > 0 else 0.0
                # Power actually delivered to enterprises (pro-rata).
                ent_delivered = delivered * (town_ent_demand / demand) if demand > 0 else 0.0
                op.power_cost = share * ent_delivered * RETAIL_PRICE  # type: ignore[attr-defined]
        # Cash flows: generators paid wholesale on allocated output,
        # distributors sell retail on delivered power in their town.
        # Allocate generator output to towns in the order towns were
        # processed: local first, then exports already consumed
        # surplus, so wholesale revenue = allocated output per
        # generator.  Recompute per-generator allocated amount by
        # tracking surplus consumption is complex; use a simple
        # pro-rata: each generator in a town is paid for the share
        # of that town's total generation that was used (local +
        # exports).  Exports are tracked via line flows: total
        # exported from a town = sum of line flows / (1-loss).
        exported: Dict[str, float] = {t: 0.0 for t in self.towns}
        for line in self.lines.values():
            if line.flow > 0:
                exported[line.source_town] += line.flow / (1.0 - line.loss) if line.loss < 1 else line.flow
        # TC2 fuel draw: one supplier-resolution cache for the
        # day (producer set fixed inside the production loop).
        _tc2_cache: Dict[tuple, object] = {}
        for op in self.operations.values():
            if op.kind != "generator":
                continue
            # GRID FUSION: the fused per-town generation total from
            # above, accumulated in the same operations order as
            # this per-generator sum was.
            town_gen_total = gen_total.get(op.town, 0.0)
            # Town used = generation actually used (local pool
            # + exports), i.e. total generation minus the curtailed
            # surplus left after pro-rata allocation.
            town_used_total = town_gen_total - surplus.get(op.town, 0.0)
            share = (gen_output[op.entity_id] / town_gen_total) if town_gen_total > 0 else 0.0
            wholesale_rev = share * town_used_total * WHOLESALE_PRICE
            spec = GENERATOR_TYPES.get(op.generator_type, GENERATOR_TYPES["coal"])
            fuel_cost = 0.0
            if spec["fuel"] == "coal":
                # TC2: the fuel payment buys coal from a mine.
                # Draw the burned coal from _input_stock_by_town
                # (fed with mine output by
                # _t16_feed_and_draw_inputs, drawn by transforms
                # first -- this loop runs after it in step()),
                # capped at the supplier town's stock; the payment
                # is exactly the drawn qty x the coal price, so
                # the mine-cash delta == fuel payment AND the
                # stock delta == amount burned, 1e-6. No pool
                # draw, no seam re-decrement (the seam is already
                # decremented by mine output in
                # _decrement_planet_stocks).
                _burned = share * town_used_total * spec["fuel_per_output"]
                fuel_cost, _drawn = self._tc2_draw_fuel(op, _burned, _tc2_cache)
            wage = op.workforce * _wage_for(self, op.town)
            op.cash += wholesale_rev - fuel_cost - wage
        for op in self.operations.values():
            if op.kind != "distributor":
                continue
            st = self.grid_state.get(op.town, {})
            delivered = st.get("delivered", 0.0)
            allocated = st.get("allocated", 0.0)
            retail_rev = delivered * RETAIL_PRICE
            wholesale_cost = allocated * WHOLESALE_PRICE
            wage = op.workforce * _wage_for(self, op.town)
            op.cash += retail_rev - wholesale_cost - wage
            # Power paid leg (6279 Q4): household share of
            # delivered = live pop-demand ratio (mirrors the
            # enterprise pro-rata form, never fixed-mix).
            # Lazy counters (checkpoint HELD): retail_cum is
            # provisional mint, clawed to paid cumulative by
            # household settle; units_cum is gross due units;
            # enterprise remainder filed, payer out of scope.
            _demand = st.get("demand", 0.0)
            # pop demand = demand - enterprise demand (same
            # live ratio, no new direct town read: inventory
            # pin test_world_state_access).
            _pop_demand = max(0.0, _demand
                              - town_ent_demand_by_town.get(
                                  op.town, 0.0))
            _hh_units = (delivered * _pop_demand / _demand
                         if _demand > 0 else 0.0)
            op.household_units_cum = float(getattr(
                op, "household_units_cum", 0.0)) + _hh_units
            op.household_retail_cum = float(getattr(
                op, "household_retail_cum", 0.0)) \
                + _hh_units * RETAIL_PRICE
            op.enterprise_retail_cum = float(getattr(
                op, "enterprise_retail_cum", 0.0)) \
                + (delivered - _hh_units) * RETAIL_PRICE

    def _generator_score(self, town: str, gtype: str) -> float:
        """Score a generator type for a town: (wholesale - fuel -
        wage) * average capacity factor - construction cost / 50
        (amortised over 50 days).  Fuel transport: coal from the
        nearest coal-mine town adds distance * $0.40 per fuel unit."""
        spec = GENERATOR_TYPES[gtype]
        if gtype == "gas":
            return -1.0  # no gas potential in these towns
        if gtype == "hydro" and self.towns[town].water_supply < 400:
            return -1.0
        if gtype == "coal":
            # Coal must be supplied by a mine somewhere in the country.
            if self._mine_supply("coal") <= 0:
                return -1.0
            mine_towns = [o.town for o in self.operations.values()
                          if o.kind == "mine" and o.resource == "coal"]
            dist = min([self.distance(town, mt) for mt in mine_towns] or [0.0])
            fuel_cost = (RESOURCE_PRICES["coal"] + dist * 0.40) * spec["fuel_per_output"]
        else:
            fuel_cost = 0.0
        margin = (WHOLESALE_PRICE - fuel_cost - _wage_for(self, town)) * spec["cf_avg"]
        cost_per_cap = (MAT_PER_CAP["lumber"] * MAT_PRICES["lumber"]
                        + spec["metal_per_cap"] * MAT_PRICES["metal"]
                        + MAT_PER_CAP["housing_material"] * MAT_PRICES["housing_material"]
                        + TOOLS_PER_WORKER * MAT_PRICES["tools"])
        return margin - cost_per_cap / 50.0

    def try_form_generator(self, town: str) -> Optional[PermitApplication]:
        """Form a generator via permit when grid shortfall > 10.
        Type is chosen by score (resource, fuel cost, construction
        cost, demand), not hardcoded to one type."""
        if self._grid_f1_gate_closed(town):
            return None
        st = self.grid_state.get(town)
        demand = self.grid_demand(town)
        delivered = st["delivered"] if st else 0.0
        if demand - delivered <= 10.0:
            return None
        if self._pending_town_kind(town, "generator") >= 2:
            return None
        if sum(1 for stt in self.sites.values() if stt.town == town and stt.kind == "generator") >= 2:
            return None
        best = None
        best_score = 0.0
        for gtype in GENERATOR_TYPES:
            sc = self._generator_score(town, gtype)
            if sc > best_score:
                best_score = sc
                best = gtype
        if best is None:
            return None
        # Generators are sized at least 15 MW: a 6 MW generator is
        # too small to be viable and scores too low on jobs/power
        # to ever be permitted, which would deadlock the grid.
        capacity = max(15.0, _capacity_for(demand - delivered, self.rng))
        workforce = capacity
        led = self.ledgers[town]
        if (led.employed_lab + led.employed_skilled + led.construction_lab
                + led.construction_skilled + workforce > led.labour_pool + 1e-9):
            return None
        spec = GENERATOR_TYPES[best]
        inputs = {"coal": spec["fuel_per_output"]} if spec["fuel"] == "coal" else {}
        suppliers = {}
        if spec["fuel"] == "coal":
            sup = self.find_supplier("coal", town)
            if sup is None:
                return None
            suppliers = {"coal": sup}
        app = self._apply_for_permit(town, "energy", inputs, WHOLESALE_PRICE,
                                     round(best_score, 2), "Energy", suppliers,
                                     capacity, workforce, "generator", "coal" if best == "coal" else "",
                                     f"grid shortfall {demand - delivered:.0f} in {town}; "
                                     f"generator type {best} scored {best_score:.2f}")
        if app is not None:
            app.generator_type = best
        return app

    def try_form_line(self, source: str, dest: str) -> Optional[PermitApplication]:
        """Form a power line via permit when the destination is
        short and the source has a generator.  No line = no power
        from that source to that destination."""
        if source == dest:
            return None
        if not any(o.kind == "generator" and o.town == source for o in self.operations.values()):
            return None
        st = self.grid_state.get(dest)
        demand = self.grid_demand(dest)
        delivered = st["delivered"] if st else 0.0
        if demand - delivered <= 10.0:
            return None
        if any(ln.source_town == source and ln.dest_town == dest for ln in self.lines.values()):
            return None
        if self._pending_line(source, dest) >= 1:
            return None
        if any(stt.kind == "power_line" and stt.source_town == source and stt.dest_town == dest
               for stt in self.sites.values()):
            return None
        length = self.distance(source, dest)
        capacity = min(25.0, max(8.0, demand - delivered))
        workforce = max(5.0, capacity / 2.0)
        # source/dest are passed through _apply_for_permit (not set
        # afterwards) so the permits index records the power-line
        # leg under its real key at append time.
        app = self._apply_for_permit(dest, "power_line", {}, RETAIL_PRICE, 2.0, "Energy", {},
                                     capacity, workforce, "power_line", "",
                                     f"line {source} -> {dest}, length {length:.0f}, "
                                     f"capacity {capacity:.0f}, dest shortfall {demand - delivered:.0f}",
                                     source_town=source, dest_town=dest)
        if app is not None:
            app.line_capacity = capacity
            app.line_length = length
        return app

    def try_form_distributor(self, town: str) -> Optional[PermitApplication]:
        """Form a distributor via permit when town power shortfall
        > 10 and no distributor yet in that town."""
        if any(o.kind == "distributor" and o.town == town for o in self.operations.values()):
            return None
        if self._pending_town_kind(town, "distributor") >= 1:
            return None
        if any(stt.kind == "distributor" and stt.town == town for stt in self.sites.values()):
            return None
        demand = self.grid_demand(town)
        st = self.grid_state.get(town)
        delivered = st["delivered"] if st else 0.0
        if demand - delivered <= 10.0:
            return None
        capacity = demand
        workforce = max(5.0, demand / 10.0)
        led = self.ledgers[town]
        if (led.employed_lab + led.employed_skilled + led.construction_lab
                + led.construction_skilled + workforce > led.labour_pool + 1e-9):
            return None
        return self._apply_for_permit(town, "power_distribution", {}, RETAIL_PRICE, 2.0,
                                      "Energy", {}, capacity, workforce, "distributor", "",
                                      f"distributor for {town}: demand {demand:.0f}, delivered {delivered:.0f}")

    # -- permits index (Tier A, pure engineering) -----------------------
    @staticmethod
    def _permit_is_pending(app: PermitApplication) -> bool:
        return app.status in ("pending", "delayed")

    def _permit_index_add(self, app: PermitApplication) -> None:
        """Record a newly appended application in the index."""
        self._permit_by_id[app.entity_id] = app
        if self._permit_is_pending(app):
            self._permit_pending_town[app.town] = self._permit_pending_town.get(app.town, 0) + 1
            key = (app.town, app.output, app.kind)
            self._permit_pending_town_output_kind[key] = self._permit_pending_town_output_kind.get(key, 0) + 1
            tkey = (app.town, app.kind)
            self._permit_pending_town_kind[tkey] = self._permit_pending_town_kind.get(tkey, 0) + 1
            self._permit_pending_kind[app.kind] = self._permit_pending_kind.get(app.kind, 0) + 1
            rkey = (app.town, app.resource, app.kind)
            self._permit_pending_town_resource_kind[rkey] = self._permit_pending_town_resource_kind.get(rkey, 0) + 1
            if app.kind == "power_line":
                lkey = (app.source_town, app.dest_town)
                self._permit_pending_line[lkey] = self._permit_pending_line.get(lkey, 0) + 1

    def _permit_index_remove_pending(self, app: PermitApplication) -> None:
        """Remove a leaving-pending application from the counts."""
        self._permit_pending_town[app.town] = self._permit_pending_town.get(app.town, 0) - 1
        key = (app.town, app.output, app.kind)
        self._permit_pending_town_output_kind[key] = self._permit_pending_town_output_kind.get(key, 0) - 1
        tkey = (app.town, app.kind)
        self._permit_pending_town_kind[tkey] = self._permit_pending_town_kind.get(tkey, 0) - 1
        self._permit_pending_kind[app.kind] = self._permit_pending_kind.get(app.kind, 0) - 1
        rkey = (app.town, app.resource, app.kind)
        self._permit_pending_town_resource_kind[rkey] = self._permit_pending_town_resource_kind.get(rkey, 0) - 1
        if app.kind == "power_line":
            lkey = (app.source_town, app.dest_town)
            self._permit_pending_line[lkey] = self._permit_pending_line.get(lkey, 0) - 1

    def _rebuild_permit_index(self) -> None:
        """Full-scan rebuild of every permit count and the by-id map."""
        self._permit_by_id = {}
        self._permit_pending_town = {}
        self._permit_pending_town_output_kind = {}
        self._permit_pending_town_kind = {}
        self._permit_pending_kind = {}
        self._permit_pending_town_resource_kind = {}
        self._permit_pending_line = {}
        for app in self.permits:
            self._permit_index_add(app)
        self._permit_index_len = len(self.permits)

    def _permits_sync(self) -> None:
        """Rebuild the index only if it diverged (length change or
        pre-index checkpoint).  Otherwise O(1): the normal step
        path never rescans here."""
        if (getattr(self, "_permit_index_len", None) is None
                or getattr(self, "_permit_by_id", None) is None
                or self._permit_index_len != len(self.permits)):
            self._rebuild_permit_index()

    def _set_permit_status(self, app: PermitApplication, new_status: str) -> None:
        """The only production path that changes a permit's status.
        Updates the pending counts when the application enters or
        leaves the pending bucket, then sets the status.  A
        pending<->delayed change moves no count, by design."""
        self._permits_sync()
        was_pending = self._permit_is_pending(app)
        app.status = new_status
        now_pending = self._permit_is_pending(app)
        if was_pending and not now_pending:
            self._permit_index_remove_pending(app)
        elif now_pending and not was_pending:
            # By-id already holds a reinstated app; only the
            # pending counts need restoring.
            self._permit_pending_town[app.town] = self._permit_pending_town.get(app.town, 0) + 1
            key = (app.town, app.output, app.kind)
            self._permit_pending_town_output_kind[key] = self._permit_pending_town_output_kind.get(key, 0) + 1
            tkey = (app.town, app.kind)
            self._permit_pending_town_kind[tkey] = self._permit_pending_town_kind.get(tkey, 0) + 1
            self._permit_pending_kind[app.kind] = self._permit_pending_kind.get(app.kind, 0) + 1
            rkey = (app.town, app.resource, app.kind)
            self._permit_pending_town_resource_kind[rkey] = self._permit_pending_town_resource_kind.get(rkey, 0) + 1
            if app.kind == "power_line":
                lkey = (app.source_town, app.dest_town)
                self._permit_pending_line[lkey] = self._permit_pending_line.get(lkey, 0) + 1

    def _pending_town(self, town: str) -> int:
        self._permits_sync()
        return self._permit_pending_town.get(town, 0)

    def _pending_town_output_kind(self, town: str, output: str, kind: str) -> int:
        self._permits_sync()
        return self._permit_pending_town_output_kind.get((town, output, kind), 0)

    def _pending_town_kind(self, town: str, kind: str) -> int:
        self._permits_sync()
        return self._permit_pending_town_kind.get((town, kind), 0)

    def _pending_kind(self, kind: str) -> int:
        self._permits_sync()
        return self._permit_pending_kind.get(kind, 0)

    def _pending_town_resource_kind(self, town: str, resource: str, kind: str) -> int:
        self._permits_sync()
        return self._permit_pending_town_resource_kind.get((town, resource, kind), 0)

    def _pending_line(self, source: str, dest: str) -> int:
        self._permits_sync()
        return self._permit_pending_line.get((source, dest), 0)

    def _permit_by_id_lookup(self, app_id: str) -> Optional[PermitApplication]:
        self._permits_sync()
        return self._permit_by_id.get(app_id)

    # -- permits ------------------------------------------------------------
    def _apply_for_permit(self, town: str, output: str, inputs: Dict[str, float],
                          price: float, margin: float, sector: str,
                          suppliers: Dict[str, Tuple[str, float]],
                          capacity: float, workforce: float,
                          kind: str, resource: str, reason: str,
                          academia_stage: int = 0, students: float = 0.0,
                          faculty: float = 0.0,
                          source_town: str = "", dest_town: str = "") -> Optional[PermitApplication]:
        """Create a permit application.  No site, no materials, no
        building until approval.  Review time grows with backlog:
        2 days + 1 day per 3 pending applications in the town."""
        pending_town = self._pending_town(town)
        if self._pending_town_output_kind(town, output, kind) >= 2:
            return None
        review = 1 + pending_town // 4
        eid = f"permit_{_slug(town)}_{_slug(output)}_{self.day}_{len(self.permits)}"
        # H1 E capture shadow: difference of the two rounded
        # margins, formation inputs captured here. Diagnostic
        # only; margin itself is byte-unchanged.
        if kind in ("mine", "farm"):
            _margin_wo = round(price - 0.2, 2)
        elif inputs:
            _cost = 0.0
            _transport = 0.0
            for _item, _qty in inputs.items():
                if _item in RESOURCE_PRICES:
                    _cost += _qty * RESOURCE_PRICES[_item]
                elif _item in TRANSFORMS:
                    _cost += _qty * TRANSFORMS[_item][1]
                # Mirror-booked: an absent supplier booked no
                # transport on that path, so the capture carries
                # the same 0 (transport cancels in the margin
                # difference; see E rounding pin in settling).
                _sup = suppliers.get(_item)
                _transport += _qty * (_sup[1] if _sup else 0.0)
            _margin_wo = round(price - _cost - _transport, 2)
        else:
            _margin_wo = margin
        app = PermitApplication(
            entity_id=eid, town=town, output=output, kind=kind,
            resource=resource, sector=sector, capacity=capacity,
            workforce=workforce, inputs=dict(inputs), price=price,
            margin=margin, suppliers=dict(suppliers), reason=reason,
            applicant_sector=sector, applicant_origin=town,
            submitted_day=self.day, review_days=review,
            decision_day=self.day + review,
            academia_stage=academia_stage, students=students, faculty=faculty,
            source_town=source_town, dest_town=dest_town,
            margin_without_wage=_margin_wo,
            formation_wage_term=_margin_wo - margin)
        self.permits.append(app)
        self._permit_index_add(app)
        self._permit_index_len = len(self.permits)
        self.timeline.append(LogEntry(
            self.day, "permit_applied", f"Permit for {town} {output}",
            f"permit applied: {output} in {town}, capacity {capacity:.0f}, "
            f"review {review} days (backlog {pending_town} pending in town), "
            f"decision day {app.decision_day}; {reason}",
            eid, town))
        return app

    def _interested_parties(self, app: PermitApplication) -> Tuple[float, float]:
        """Support / opposition influence points, general channels:
        same-sector incumbents oppose, downstream buyers support,
        same-sector factions support, other-sector factions oppose
        slightly, high-risk sites draw resident opposition.  Competitor
        lobbying is only the first channel, not the system."""
        town = app.town
        # Sector scale 500 workers: influence is meaningful for a
        # sector of tens/hundreds of workers, not diluted by the
        # whole town labour pool of thousands.
        same = sum(e.workforce for e in self.operations.values()
                   if e.town == town and e.sector == app.sector)
        opposition = min(0.30, same / 500.0 * 0.20)
        downstream = sum(e.workforce for e in self.operations.values()
                         if app.output in e.inputs)
        support = min(0.30, downstream / 500.0 * 0.20)
        for fac in self.factions:
            if fac.town != town:
                continue
            if fac.sector == app.sector:
                support = min(0.30, support + fac.influence * 0.10)
            else:
                opposition = min(0.30, opposition + fac.influence * 0.05)
        if app.kind == "generator":
            risk = {"coal": 0.30, "hydro": 0.15, "solar": 0.05, "wind": 0.10, "gas": 0.20}.get(app.generator_type, 0.15)
        else:
            risk = 0.30 if app.output in ("metal", "fuel", "energy") or app.kind in ("mine", "energy") else 0.15 if app.output in ("tools", "housing_material", "furniture") else 0.05
        if risk >= 0.30:
            opposition = min(0.30, opposition + 0.05 * self.authorities[town].safety_weight)
        return support, opposition

    def _identity_distance(self, app: PermitApplication) -> float:
        """Sector-constituency tension, NOT an ethnic list: the largest
        faction influence in the town for a DIFFERENT sector, plus
        0.40 if the applicant comes from another town."""
        dist = 0.0
        for fac in self.factions:
            if fac.town == app.town and fac.sector != app.sector:
                dist = max(dist, fac.influence * 0.5)
        if app.applicant_origin != app.town:
            dist = max(dist, 0.40)
        return min(0.50, dist)

    def evaluate_application(self, app: PermitApplication) -> Tuple[str, float, Dict[str, float]]:
        """Deterministic approval score.  Returns (decision, score,
        breakdown).  Thresholds: >=0.70 approve, >=0.55 conditions,
        >=0.40 delay (first time), else deny; after 2 delays,
        >=0.40 becomes conditions, else deny."""
        auth = self.authorities[app.town]
        sector_wf = sum(e.workforce for e in self.operations.values()
                        if e.town == app.town and e.sector == app.sector)
        applicant_influence = min(1.0, sector_wf / 500.0)
        identity = self._identity_distance(app)
        if app.kind == "generator":
            risk = {"coal": 0.30, "hydro": 0.15, "solar": 0.05, "wind": 0.10, "gas": 0.20}.get(app.generator_type, 0.15)
        else:
            risk = 0.30 if app.output in ("metal", "fuel", "energy") or app.kind in ("mine", "energy") else 0.15 if app.output in ("tools", "housing_material", "furniture") else 0.05
        economic = min(1.0, app.workforce / 50.0) * 0.5 + min(1.0, max(0.0, app.margin) / 10.0) * 0.5
        support, opposition = self._interested_parties(app)
        net = max(-0.30, min(0.30, support - opposition))
        reputation = self.applicant_reputation.get((app.town, app.sector), 0.60)
        same_count = sum(1 for e in self.operations.values()
                         if e.town == app.town and e.sector == app.sector)
        saturation = -auth.precedent_fear * 0.05 if same_count >= 5 else 0.0
        need = 0.0 if self._grid_c_is_off() else self._grid_need_term(app)
        score = (0.50
                 + need
                 + economic * auth.economic_weight * 0.30
                 - risk * auth.safety_weight * 1.20
                 + applicant_influence * auth.political_weight * 0.40
                 - identity * auth.political_weight * 0.40
                 + (reputation - 0.5) * 0.40
                 + net
                 + (auth.trust - 0.5) * 0.20
                 + saturation
                 + app.appeal_bonus)
        score = max(0.0, min(1.0, score))
        # TC14 fifth fix-first Q1(a) (register 4113-4128): first-entrant
        # exempt permits delay but never deny -- floor the score at the
        # delay threshold when no same-sector operation exists yet.
        if same_count == 0 and app.output in ("tools", "metal", "lumber", "housing_material", "grain"):
            score = max(score, 0.40)
        breakdown = {
            "baseline": 0.50, "economic": round(economic * auth.economic_weight * 0.30, 3),
            "safety_risk": round(-risk * auth.safety_weight * 1.20, 3),
            "applicant_influence": round(applicant_influence * auth.political_weight * 0.40, 3),
            "identity_distance": round(-identity * auth.political_weight * 0.40, 3),
            "reputation": round((reputation - 0.5) * 0.40, 3),
            "net_interested": round(net, 3),
            "support": round(support, 3), "opposition": round(opposition, 3),
            "trust": round((auth.trust - 0.5) * 0.20, 3),
            "saturation": round(saturation, 3),
        }
        if not self._grid_c_is_off():
            breakdown["need"] = round(need, 3)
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

    def _deny_reason(self, app: PermitApplication, breakdown: Dict[str, float]) -> str:
        """Main negative contributor, for the denial log."""
        negatives = {k: v for k, v in breakdown.items() if v < 0}
        if not negatives:
            return "low overall score"
        worst = min(negatives, key=lambda k: negatives[k])
        mapping = {
            "safety_risk": "safety/environmental risk",
            "identity_distance": "identity/constituency tension with the authority",
            "net_interested": "net opposition from interested parties",
            "applicant_influence": "low applicant influence",
            "economic": "low economic benefit",
        }
        return mapping.get(worst, worst)

    def _deny_ripple(self, app: PermitApplication) -> None:
        key = (app.town, app.sector)
        gr, res = self.applicant_grievance.get(key, (0.0, 0.0))
        self.applicant_grievance[key] = (min(1.0, gr + 0.25), min(1.0, res + 0.15))
        for fac in self.factions:
            if fac.town == app.town and fac.sector == app.sector:
                fac.influence = min(1.0, fac.influence + 0.10)
        # Market scarcity: the denied good stays scarce.
        if app.output in NEEDS:
            unmet = self.final_demand(app.town, app.output) - self.local_supply(app.town, app.output)
            price = NEEDS[app.output][1]
        else:
            unmet = 0.0
            price = app.price
        auth = self.authorities[app.town]
        # Trust drops at most once per town per day, however many
        # denials that day: otherwise a safety-conscious council
        # collapses to zero trust in a single day and never recovers.
        if self._trust_dropped_day.get(app.town) != self.day:
            auth.trust = max(0.0, auth.trust - (0.05 if app.opposition > app.support else 0.02))
            self._trust_dropped_day[app.town] = self.day
        # Reputation floor: repeated denials alone cannot drive
        # reputation to zero and lock a town out permanently.
        self.applicant_reputation[key] = max(0.30, self.applicant_reputation.get(key, 0.60) - 0.02)
        self.timeline.append(LogEntry(
            self.day, "permit_denied_ripple", f"Ripple from denial of {app.output} in {app.town}",
            f"applicant grievance {self.applicant_grievance[key][0]:.2f}, resentment "
            f"{self.applicant_grievance[key][1]:.2f}; market scarcity for {app.output}: "
            f"unmet demand {unmet:.0f}, price ${price:.0f}; authority trust now {auth.trust:.2f}; "
            f"other suppliers of {app.output} gain market power while supply stays low",
            app.entity_id, app.town))

    def _log_permit_delay(self, app: PermitApplication, cause: str,
                          score: float) -> None:
        """TC14 eighth fix-first Q9 (register 4161-4183): per-permit
        delay-cause split (score vs labour) for the settling script.
        Lazily created; appended once per delay event."""
        log = getattr(self, "_permit_delay_log", None)
        if log is None:
            log = self._permit_delay_log = []
        same_count = sum(1 for e in self.operations.values()
                         if e.town == app.town and e.sector == app.sector)
        log.append({"day": self.day, "town": app.town,
                    "output": app.output, "kind": app.kind,
                    "cause": cause, "delay_count": app.delay_count,
                    "score": round(score, 4), "same_count": same_count})

    def _retry_pending_builds(self) -> None:
        """TC14 eighth fix-first Q9 (register 4161-4183): retry queued
        approved builds when construction labour frees. A queued permit
        stays approved -- no status flip, no delay_count increment, no
        re-decision. The old code cycled delay_count unboundedly (326
        grain delays on fix-7, >=91% post-approval labour-delay). The
        queue drains only when the Q4 pool fix frees labour (or other
        hiring releases it)."""
        pending = getattr(self, "_pending_builds", None) or []
        if not pending:
            return
        still = []
        for item in pending:
            app = item["app"]
            site = self._make_site(
                app.town, app.output, app.inputs, app.price, app.margin,
                app.sector, app.suppliers, item["cap"], item["wf"],
                app.kind, app.resource, app.reason, fee=item["fee"],
                generator_type=app.generator_type, app=app)
            if site is None:
                still.append(item)
                continue
            self._set_permit_status(app, item["decision"])
            self.timeline.append(LogEntry(
                self.day, "permit_approved" if item["decision"] == "approved" else "permit_conditions",
                f"Permit for {app.town} {app.output}",
                f"{item['decision']}: queued build started after labour freed, "
                f"capacity {item['cap']:.0f}; approved day {item['approved_day']}",
                app.entity_id, app.town))
        self._pending_builds = still

    def _shed_over_pool(self) -> None:
        """TC14 eighth fix-first Q4(ii): pool-tracking release.
        The labour pool shrinks as population falls (hunger) while
        employment S is flat after hiring stops -- diag8: first
        overshoot day 248 post-Q1/Q9, S ~3950 flat, pool 4035 ->
        3772, overshoot +428.3 at day 360. When S exceeds the pool
        (minus headroom), shed the excess -- construction sites
        first, then operating ops, largest first -- into displaced,
        so validate()'s S <= pool invariant holds every day. Shed
        workers keep their op/site capacity (production is
        training-based, not headcount-based); op/site workforce falls
        with the headcount so wage bills and company workforce stay
        consistent. Displaced workers are re-recruitable (displaced
        first), so shedding also frees labour for the Q9 build
        queue. Recorded in self._pool_shed_log for the settling
        script.

        TC14 pool-mechanics lane (twelfth panel 4231-4246, Q5):
        ledger-backed shed. Each site/op take is capped at its
        ledger counter, so the log can no longer count headcount
        the ledger never held (the phantom: site labourers with
        construction_lab already 0.0). When headcount is exhausted
        but excess survives -- the residual is ledger-only
        employed_skilled -- the remainder is released directly
        from the ledger counters (employed_skilled first) into
        displaced. Every logged unit now reduces S by exactly
        that amount, so logged shed == true dS on every entry."""
        for town in sorted(self.towns):
            led = self.ledgers[town]
            s = (led.employed_lab + led.employed_skilled
                 + led.construction_lab + led.construction_skilled)
            excess = s - (led.labour_pool - _POOL_SHED_HEADROOM)
            if excess <= 1e-9:
                continue
            shed_lab = shed_sk = 0.0
            # Construction first: reduce the sites' own headcounts
            # (and planned workforce) so the later transfer to
            # operating stays consistent.
            for site in sorted(self.sites.values(),
                               key=lambda st: st.entity_id):
                if excess <= 1e-9:
                    break
                if site.town != town:
                    continue
                take_lab = min(excess, site.labourers,
                               led.construction_lab)
                site.labourers = max(0.0, site.labourers - take_lab)
                site.planned_workforce = max(
                    0.0, site.planned_workforce - take_lab)
                led.construction_lab = max(
                    0.0, led.construction_lab - take_lab)
                shed_lab += take_lab
                excess -= take_lab
                take_sk = min(excess, site.skilled,
                              led.construction_skilled)
                site.skilled = max(0.0, site.skilled - take_sk)
                site.planned_workforce = max(
                    0.0, site.planned_workforce - take_sk)
                led.construction_skilled = max(
                    0.0, led.construction_skilled - take_sk)
                shed_sk += take_sk
                excess -= take_sk
            # Then operating ops, largest first.
            for op in sorted(self.operations.values(),
                             key=lambda o: -(o.labourers + o.skilled)):
                if excess <= 1e-9:
                    break
                if op.town != town:
                    continue
                take_lab = min(excess, op.labourers,
                               led.employed_lab)
                op.labourers = max(0.0, op.labourers - take_lab)
                op.workforce = max(0.0, op.workforce - take_lab)
                led.employed_lab = max(0.0, led.employed_lab - take_lab)
                shed_lab += take_lab
                excess -= take_lab
                take_sk = min(excess, op.skilled,
                              led.employed_skilled)
                op.skilled = max(0.0, op.skilled - take_sk)
                op.workforce = max(0.0, op.workforce - take_sk)
                led.employed_skilled = max(
                    0.0, led.employed_skilled - take_sk)
                shed_sk += take_sk
                excess -= take_sk
            # TC14 pool-mechanics lane (twelfth panel 4231-4246, Q5):
            # ledger-residual release. The caps above kill the
            # phantom log (a take can no longer exceed its ledger
            # counter), but when the ledger-only residual is all
            # that remains -- employed_skilled with zero op/site
            # headcount behind it, the observed breach state -- the
            # headcount loops shed nothing and excess survives.
            # Release the remainder directly from the ledger
            # counters (employed_skilled first), into displaced,
            # logging only ledger-real amounts. The cascade covers
            # the excess whenever S allows it (S is the sum of the
            # four counters, excess < S while the pool is positive),
            # so day-end S lands on pool - 30.
            for _attr, _is_sk in (("employed_skilled", True),
                                  ("employed_lab", False),
                                  ("construction_skilled", True),
                                  ("construction_lab", False)):
                if excess <= 1e-9:
                    break
                _avail = getattr(led, _attr)
                _rel = min(excess, _avail)
                if _rel <= 1e-9:
                    continue
                setattr(led, _attr, _avail - _rel)
                if _is_sk:
                    shed_sk += _rel
                else:
                    shed_lab += _rel
                excess -= _rel
            if shed_lab + shed_sk > 1e-9:
                led.displaced_lab += shed_lab
                led.displaced_skilled += shed_sk
                log = getattr(self, "_pool_shed_log", None)
                if log is None:
                    log = self._pool_shed_log = []
                log.append({"day": self.day, "town": town,
                            "shed_lab": round(shed_lab, 2),
                            "shed_sk": round(shed_sk, 2),
                            "s_before": round(s, 2),
                            "pool": round(led.labour_pool, 2)})
                self.timeline.append(LogEntry(
                    self.day, "pool_shed", f"Pool shed in {town}",
                    f"labour pool shrank below employment: shed "
                    f"{shed_lab:.1f} labourers + {shed_sk:.1f} skilled "
                    f"to displaced (S {s:.1f} vs pool "
                    f"{led.labour_pool:.1f})",
                    "", town))

    def _process_permits(self) -> None:
        self._permits_sync()
        self._retry_pending_builds()
        for app in list(self.permits):
            if app.status not in ("pending", "delayed") or self.day < app.decision_day:
                continue
            decision, score, breakdown = self.evaluate_application(app)
            app.score = score
            app.score_breakdown = breakdown
            support, opposition = self._interested_parties(app)
            app.support, app.opposition = support, opposition
            if decision == "delayed":
                app.delay_count += 1
                self._log_permit_delay(app, "score", score)
                self._set_permit_status(app, "delayed")
                app.decision_day = self.day + 3
                self.timeline.append(LogEntry(
                    self.day, "permit_delayed", f"Permit for {app.town} {app.output}",
                    f"delayed for further review (+3 days): score {score:.2f}, "
                    f"breakdown {breakdown}",
                    app.entity_id, app.town))
                continue
            if decision == "denied":
                self._set_permit_status(app, "denied")
                app.denied_day = self.day
                # POPULATION TRAITS HOOK: count the final decision.
                _pc = self.permit_decisions_by_town.setdefault(
                    app.town, {"approved": 0, "denied": 0})
                _pc["denied"] += 1
                reason = self._deny_reason(app, breakdown)
                self.timeline.append(LogEntry(
                    self.day, "permit_denied", f"Permit for {app.town} {app.output}",
                    f"DENIED: {reason}; score {score:.2f}, breakdown {breakdown}; "
                    f"support {support:.2f}, opposition {opposition:.2f}",
                    app.entity_id, app.town))
                self._deny_ripple(app)
                continue
            # Approved / approved with conditions: build the site.
            factor = 1.0
            fee = 0.0
            if decision == "approved_with_conditions":
                factor = 0.8
                fee = 500.0
            if app.kind == "academia":
                students, faculty, cworkers, duration = ACADEMIA_SITE[app.academia_stage]
                recruited = self._recruit(app.town, cworkers, SKILLED_SHARE, "construction")
                if recruited is None:
                    self._set_permit_status(app, "delayed")
                    app.delay_count += 1
                    self._log_permit_delay(app, "labour", score)
                    app.decision_day = self.day + 3
                    self.timeline.append(LogEntry(
                        self.day, "permit_delayed", f"Permit for {app.town} academia",
                        "delayed: construction labour unavailable at approval",
                        app.entity_id, app.town))
                    continue
                lab, sk = recruited
                materials = {
                    "lumber": round(students * 0.05, 2),
                    "metal": round(students * 0.02, 2),
                    "housing_material": round(students * 0.08, 2),
                }
                tools_required = round(faculty * 0.50 + students * 0.01, 2)
                capital_cost = (sum(materials[k] * MAT_PRICES[k] for k in materials)
                                + tools_required * MAT_PRICES["tools"]
                                + cworkers * _wage_for(self, app.town) * duration + fee)
                site = CSite(
                    entity_id=f"site_{_slug(app.town)}_academia_{app.academia_stage}",
                    name=f"{app.town} Academia Stage {app.academia_stage} Construction Site",
                    town=app.town, output="academia", planned_capacity=students,
                    planned_workforce=cworkers, labourers=lab, skilled=sk,
                    price=0.0, margin=0.0, sector="Academia", suppliers={},
                    transport="", materials_required=materials,
                    materials_delivered={k: 0.0 for k in materials},
                    tools_required=tools_required, duration=duration,
                    capital_cost=round(capital_cost, 2), kind="academia",
                    academia_stage=app.academia_stage, students=students,
                    faculty=faculty, started_day=self.day,
                    formed_reason=f"permit {decision}, score {score:.2f}")
                self.sites[site.entity_id] = site
                self.sites_started += 1
                # Capital-pool replacement: sponsor by rule +
                # "found" row (academia is built inline, not via
                # _make_site).
                self._assign_site_sponsor(site, app.entity_id)
                self._set_permit_status(app, decision)
                # POPULATION TRAITS HOOK: count the final approval.
                _pc = self.permit_decisions_by_town.setdefault(
                    app.town, {"approved": 0, "denied": 0})
                _pc["approved"] += 1
                self.timeline.append(LogEntry(
                    self.day, "permit_approved" if decision == "approved" else "permit_conditions",
                    f"Permit for {app.town} academia stage {app.academia_stage}",
                    f"{decision}: score {score:.2f}, breakdown {breakdown}, "
                    f"site started, capacity factor {factor}, fee ${fee:,.0f}",
                    app.entity_id, app.town))
            else:
                cap = app.capacity * factor
                wf = app.workforce * factor
                if app.kind == "power_line":
                    # Line site: built by the distributor model, materials
                    # metal (conductors) + lumber (poles), tools, labour,
                    # duration by length.
                    recruited = self._recruit(app.town, wf, SKILLED_SHARE, "construction")
                    if recruited is None:
                        self._set_permit_status(app, "delayed")
                        app.delay_count += 1
                        self._log_permit_delay(app, "labour", score)
                        app.decision_day = self.day + 3
                        self.timeline.append(LogEntry(
                            self.day, "permit_delayed", f"Permit for {app.town} power_line",
                            "delayed: construction labour unavailable at approval",
                            app.entity_id, app.town))
                        continue
                    lab, sk = recruited
                    materials = {
                        "lumber": round(app.line_capacity * 0.20, 2),
                        "metal": round(app.line_capacity * 1.0, 2),
                        "housing_material": 0.0,
                    }
                    tools_required = round(wf * TOOLS_PER_WORKER, 2)
                    duration = max(2, int(2 + app.line_length))
                    capital_cost = (sum(materials[k] * MAT_PRICES[k] for k in materials)
                                    + tools_required * MAT_PRICES["tools"]
                                    + wf * _wage_for(self, app.dest_town) * duration + fee)
                    site = CSite(
                        entity_id=f"site_line_{_slug(app.source_town)}_{_slug(app.dest_town)}",
                        name=f"{app.source_town} -> {app.dest_town} Power Line Construction Site",
                        town=app.dest_town, output="power_line", planned_capacity=app.line_capacity,
                        planned_workforce=wf, labourers=lab, skilled=sk,
                        price=app.price, margin=app.margin, sector="Energy", suppliers={},
                        transport="", materials_required=materials,
                        materials_delivered={k: 0.0 for k in materials},
                        tools_required=tools_required, duration=duration,
                        capital_cost=round(capital_cost, 2), kind="power_line",
                        source_town=app.source_town, dest_town=app.dest_town,
                        line_capacity=app.line_capacity, line_length=app.line_length,
                        started_day=self.day,
                        formed_reason=f"permit {decision}, score {score:.2f}")
                    self.sites[site.entity_id] = site
                    self.sites_started += 1
                    # Capital-pool replacement: sponsor by rule +
                    # "found" row (power lines are built inline,
                    # not via _make_site; site.town is the dest
                    # town, whose government sponsors).
                    self._assign_site_sponsor(site, app.entity_id)
                    self._set_permit_status(app, decision)
                    # POPULATION TRAITS HOOK: count the final approval.
                    _pc = self.permit_decisions_by_town.setdefault(
                        app.town, {"approved": 0, "denied": 0})
                    _pc["approved"] += 1
                    self.timeline.append(LogEntry(
                        self.day, "permit_approved" if decision == "approved" else "permit_conditions",
                        f"Permit for {app.town} power_line",
                        f"{decision}: score {score:.2f}, breakdown {breakdown}, "
                        f"line site started, capacity {app.line_capacity:.0f}, fee ${fee:,.0f}",
                        app.entity_id, app.town))
                    continue
                site = self._make_site(
                    app.town, app.output, app.inputs, app.price, app.margin,
                    app.sector, app.suppliers, cap, wf, app.kind, app.resource,
                    app.reason, fee=fee, generator_type=app.generator_type,
                    app=app)
                if site is None:
                    # TC14 eighth fix-first Q9: the permit stays
                    # approved; the site enters the build queue and is
                    # retried when labour frees -- no status flip, no
                    # delay_count increment, no re-decision.
                    self._log_permit_delay(app, "labour", score)
                    self._set_permit_status(app, decision)
                    _pc = self.permit_decisions_by_town.setdefault(
                        app.town, {"approved": 0, "denied": 0})
                    _pc["approved"] += 1
                    ident = self._identity_distance(app)
                    if ident > 0.2:
                        for sec in {e.sector for e in self.operations.values() if e.town == app.town}:
                            if sec != app.sector:
                                self.rival_grievance[(app.town, sec)] = (
                                    self.rival_grievance.get((app.town, sec), 0.0) + 0.05)
                    key = (app.town, app.sector)
                    self.applicant_reputation[key] = min(1.0, self.applicant_reputation.get(key, 0.60) + 0.02)
                    auth = self.authorities[app.town]
                    auth.trust = min(1.0, auth.trust + (0.02 if decision == "approved" else 0.01))
                    pending = getattr(self, "_pending_builds", None)
                    if pending is None:
                        pending = self._pending_builds = []
                    pending.append({"app": app, "cap": cap, "wf": wf,
                                    "fee": fee, "decision": decision,
                                    "approved_day": self.day})
                    self.timeline.append(LogEntry(
                        self.day, "permit_approved" if decision == "approved" else "permit_conditions",
                        f"Permit for {app.town} {app.output}",
                        f"{decision}: score {score:.2f}, build queued -- construction labour unavailable, retries when labour frees (no re-decision)",
                        app.entity_id, app.town))
                    continue
                self._set_permit_status(app, decision)
                # POPULATION TRAITS HOOK: count the final approval.
                _pc = self.permit_decisions_by_town.setdefault(
                    app.town, {"approved": 0, "denied": 0})
                _pc["approved"] += 1
                # Approval can anger rival groups in proportion to
                # identity distance: recorded, not just the applicant.
                ident = self._identity_distance(app)
                if ident > 0.2:
                    for sec in {e.sector for e in self.operations.values() if e.town == app.town}:
                        if sec != app.sector:
                            self.rival_grievance[(app.town, sec)] = (
                                self.rival_grievance.get((app.town, sec), 0.0) + 0.05)
                key = (app.town, app.sector)
                self.applicant_reputation[key] = min(1.0, self.applicant_reputation.get(key, 0.60) + 0.02)
                auth = self.authorities[app.town]
                auth.trust = min(1.0, auth.trust + (0.02 if decision == "approved" else 0.01))
                self.timeline.append(LogEntry(
                    self.day, "permit_approved" if decision == "approved" else "permit_conditions",
                    f"Permit for {app.town} {app.output}",
                    f"{decision}: score {score:.2f}, breakdown {breakdown}, "
                    f"site started at capacity {cap:.0f} (factor {factor}), fee ${fee:,.0f}",
                    app.entity_id, app.town))

    def reapply_permit(self, app_id: str) -> Optional[PermitApplication]:
        """Appeal / reapply after a 5-day cooldown. Returns the new
        application, or None if not denied yet or cooldown unmet."""
        old = self._permit_by_id_lookup(app_id)
        if old is None or old.status != "denied":
            return None
        if old.denied_day is None or self.day < old.denied_day + 5:
            return None
        # TC14 fifth fix-first Q1(c) (register 4113-4128): the energy
        # gate is a hard formation gate -- an appeal re-files through
        # the same gate, so a denied non-exempt permit cannot re-enter
        # on a shortfall day. Exempt outputs pass unchanged
        # (_energy_shortfall_block returns False for them).
        # TC14 sixth fix-first Q1(d) (register 4129-4144): mine
        # reapplies are carved out -- fresh mine formation is
        # by-design exempt (mines never call the gate), so gating the
        # reapply channel for the same mine is incoherent churn
        # (1179/1825 blocked reapplies, all mine outputs, seed A/B).
        if old.kind != "mine" and self._energy_shortfall_block(old.town, old.output):
            return None
        new = self._apply_for_permit(
            old.town, old.output, old.inputs, old.price, old.margin,
            old.sector, old.suppliers, old.capacity, old.workforce,
            old.kind, old.resource, old.reason + " (appeal/reapplication)",
            academia_stage=old.academia_stage, students=old.students,
            faculty=old.faculty)
        if new is not None:
            new.appeal_bonus = 0.05
        return new

    # -- formation -> site --------------------------------------------------
    def _site_materials(self, capacity: float) -> Dict[str, float]:
        return {k: round(v * capacity, 2) for k, v in MAT_PER_CAP.items()}

    def _site_materials_for(self, output: str, capacity: float, kind: str = "enterprise") -> Dict[str, float]:
        mats = self._site_materials(capacity)
        if kind in ("mine", "farm"):
            # Mine / timber camp / farm: a camp / fields, not a
            # building; built from lumber + metal, not housing
            # material.  This avoids mines and farms consuming the
            # housing stock that housing enterprises themselves
            # need to replenish.
            mats["housing_material"] = 0.0
        if output == "housing_material":
            # Bootstrap exception: a housing-material works cannot
            # require housing material to build itself, otherwise
            # housing production could never start once the seed
            # stockpile is spent.  It is built from lumber + metal.
            mats["housing_material"] = 0.0
        if output == "lumber":
            # Bootstrap exception (TC14 fourth fix-first ruling
            # Q1(a)(2), register 4097-4112): a lumber works cannot
            # require lumber to build itself, otherwise lumber
            # production could never start once the seed stockpile
            # is spent.  It is built from metal + housing material.
            mats["lumber"] = 0.0
        if output == "metal":
            # Bootstrap exception (lumber+metal lane, same
            # rationale): a metal works cannot require lumber or
            # metal to build itself, otherwise NEITHER production
            # could ever start -- metal sites need lumber (the
            # warehouse has no stock, no producer exists) and
            # lumber sites need metal the same way. A metal works
            # is a furnace building, built from housing material
            # (the pooled good) alone.
            mats["lumber"] = 0.0
            mats["metal"] = 0.0
        if output == "tools":
            # Bootstrap exception (TC7 double-count lane, register
            # 4502-4506, same rationale): a tools works cannot
            # require housing_material to build itself. On the TC7
            # tree the pool holds no housing_material and no
            # warehouse stocks it yet (no housing works exists),
            # so the first toolmaker stalls forever, no tools flow,
            # and every op's tool_stock decays to zero. A tools
            # works is built from lumber + metal.
            mats["housing_material"] = 0.0
        return mats

    def _make_site(self, town: str, output: str, inputs: Dict[str, float],
                   price: float, margin: float, sector: str,
                   suppliers: Dict[str, Tuple[str, float]],
                   capacity: float, workforce: float,
                   kind: str, resource: str, reason: str,
                   academia_stage: int = 0, students: float = 0.0,
                   faculty: float = 0.0, fee: float = 0.0,
                   generator_type: str = "",
                   app: Optional[PermitApplication] = None) -> Optional[CSite]:
        # Construction labour is recruited AFTER the sponsor
        # pick below (capital_cost must be computed first): a
        # distributor whose formation must wait consumes no labour.
        # Mine-formation lane (re-rule Q2, C1): waived quantities for
        # a latched waived mine; {} when no waiver applies.
        waived: Dict[str, float] = {}
        materials = self._site_materials_for(output, capacity, kind) if kind != "academia" else {}
        if kind == "academia":
            materials = {
                "lumber": round(students * 0.05, 2),
                "metal": round(students * 0.02, 2),
                "housing_material": round(students * 0.08, 2),
            }
            tools_required = round(faculty * 0.50 + students * 0.01, 2)
            duration = {2: 4, 3: 6, 4: 8}[academia_stage]
            workforce_for_site = workforce  # construction workers, passed in
        else:
            # Per-country bootstrap (fix F1): the exemption tests
            # THIS town's country's production and opened state,
            # not the world-global flag/supply the first entry already set.
            _site_country = self._country_of_town(town)
            # TC7 double-count lane: per-town bootstrap (see
            # _town_has_tool_production). A town with no tool
            # production yet cannot obtain construction tools, so
            # its first toolmaker needs none.
            is_first_toolmaker = (output == "tools"
                                  and not self._town_has_tool_production(
                                      town))
            # Mine-formation lane (re-rule Q2, form A): one waived
            # mine per (town, resource), resource in {coal,
            # iron_ore}. The latch replaces the old per-town /
            # per-country mine predicates -- those are NOT the latch
            # and waive nothing on their own. pending_excl excludes
            # the permit being approved (still pending at _make_site
            # time: _process_permits calls _make_site before
            # _set_permit_status).
            is_waived_mine = False
            if kind == "mine" and resource in ("coal", "iron_ore"):
                _live_mine_op = any(
                    getattr(o, "kind", None) == "mine"
                    and getattr(o, "resource", None) == resource
                    and o.town == town
                    for o in self.operations.values())
                _mine_site_inflight = any(
                    s.town == town and s.resource == resource
                    and s.kind == "mine"
                    for s in self.sites.values())
                _pending_raw = self._pending_town_resource_kind(
                    town, resource, "mine")
                _pending_excl = _pending_raw - (
                    1 if (app is not None
                          and self._permit_is_pending(app)) else 0)
                is_waived_mine = (not _live_mine_op
                                   and not _mine_site_inflight
                                   and _pending_excl == 0)
            # Primitive hand tools: the first toolmaker needs no
            # construction tools it cannot yet obtain; a latched
            # waived mine needs none either. Timber mines keep the
            # parent bootstrap (first mine in a town with no tool
            # production needs no tools): the re-rule latch waives
            # coal/iron_ore only and the panel never ruled the timber
            # bootstrap away -- without it the timber chain cannot
            # start and d60 collapses (build measured 9 vs parent 73).
            is_first_timber_mine = (kind == "mine"
                                    and resource == "timber"
                                    and not self._town_has_tool_production(
                                        town))
            tools_required = 0.0 if (is_first_toolmaker
                                     or is_waived_mine
                                     or is_first_timber_mine) else round(workforce * TOOLS_PER_WORKER, 2)
            # Primitive construction bootstrap: the first lumber and
            # first metal works in a country are built from raw
            # timber/iron directly, not from stockpiled lumber/metal
            # that does not exist yet.  Without this, lumber/metal
            # sites stall for lumber/metal stock that only lumber/
            # metal enterprises can replenish. Per-country, as
            # above: the first entry having a metal works must not deny
            # the second entry its own first one.
            is_first_material = output in ("lumber", "metal") \
                and self._first_material_for(_site_country, output)
            if is_first_material:
                materials = {k: 0.0 for k in materials}
                tools_required = 0.0
            # Mine-formation lane (re-rule Q2): a latched waived mine
            # is built from raw labour alone -- lumber/metal site
            # inputs zeroed. The old per-country first-resource-mine
            # predicate is NOT the latch and waives nothing on its
            # own. C1: the waived qty is recorded (timeline +
            # _mine_waived_day, keyed waived_<good>) so the debit is
            # auditable; the waived qty IS the debit.
            if is_waived_mine:
                waived = {
                    "lumber": float(materials.get("lumber", 0.0)),
                    "metal": float(materials.get("metal", 0.0)),
                    "tools": round(workforce * TOOLS_PER_WORKER, 2),
                }
                materials["lumber"] = 0.0
                materials["metal"] = 0.0
                tools_required = 0.0
            # Parent bootstrap for timber mines (see tools note
            # above): the first timber mine in a country is built
            # from raw labour alone. Scoped to timber only -- coal /
            # iron_ore materials are governed solely by the latch,
            # and timber takes no C1 waiver record (parent behavior,
            # not the ruled waiver).
            is_first_resource_mine = (kind == "mine"
                and resource == "timber"
                and self._supply_for_country(_site_country,
                                             resource) <= 0)
            if is_first_resource_mine:
                materials["lumber"] = 0.0
                materials["metal"] = 0.0
            duration = _duration_for(capacity)
        key = (town, output if kind != "academia" else f"academia_{academia_stage}")
        n = self._counters.get(key, 0) + 1
        self._counters[key] = n
        if kind == "academia":
            name = f"{town} Academia Stage {academia_stage} Construction Site"
            eid = f"site_{_slug(town)}_academia_{academia_stage}"
        elif kind == "farm":
            name = f"{town} Farm Construction Site #{n}"
            eid = f"site_{_slug(town)}_farm_{n}"
        else:
            input_phrase = "+".join(_title(i) for i in inputs) if inputs else _title(resource)
            name = f"{town} {input_phrase}-to-{_title(output)} Construction Site #{n}"
            eid = f"site_{_slug(town)}_{_slug(output)}_{n}"
        transport = "; ".join(f"{k} via {v[0]} (${v[1]}/unit)"
                              for k, v in suppliers.items())
        capital_cost = (sum(materials[k] * MAT_PRICES[k] for k in materials)
                        + tools_required * MAT_PRICES["tools"]
                        + workforce * _wage_for(self, town) * duration + fee)
        # Capital-pool replacement: the sponsor is picked by rule
        # from the computed capital_cost BEFORE labour is
        # recruited. A distributor whose formation must wait (no
        # producer company holds the seed) consumes no labour --
        # the permit stays approved and the build is retried when
        # a producer company qualifies. Every other kind always
        # picks a sponsor (the government backstop is uncapped).
        picked = self._pick_site_sponsor(
            kind, town, output, capital_cost, app)
        if picked is None:
            self._blocked_log.append(
                f"day {self.day}: {output} site in {town} blocked: "
                f"distributor formation waits for a producer sponsor "
                f"(cash >= ${DISTRIBUTOR_SPONSOR_MIN_CASH:,.0f})")
            self.timeline.append(LogEntry(
                self.day, "distributor_wait", f"{town} {output} site",
                f"distributor formation waits: no max-capacity "
                f"producer company in {town} holds the "
                f"${DISTRIBUTOR_SPONSOR_MIN_CASH:,.0f} seed; permit "
                f"{app.entity_id if app is not None else 'retry'} "
                f"stays approved, retried when a sponsor qualifies",
                "", town))
            return None
        # Recruit construction labour; if it fails, no site.
        recruited = self._recruit(town, workforce, SKILLED_SHARE, "construction")
        if recruited is None:
            self._blocked_log.append(
                f"day {self.day}: {output} site in {town} blocked: labour pool exhausted")
            return None
        lab, sk = recruited
        site = CSite(
            entity_id=eid, name=name, town=town, output=output,
            planned_capacity=capacity, planned_workforce=workforce,
            labourers=lab, skilled=sk, price=price, margin=margin,
            sector=sector, suppliers={k: v[0] for k, v in suppliers.items()},
            transport=transport, materials_required=materials,
            materials_delivered={k: 0.0 for k in materials},
            tools_required=tools_required, duration=duration,
            capital_cost=round(capital_cost, 2), kind=kind, resource=resource,
            generator_type=generator_type,
            academia_stage=academia_stage, students=students, faculty=faculty,
            started_day=self.day, formed_reason=reason,
            margin_without_wage=float(getattr(
                app, "margin_without_wage", 0.0) or 0.0),
            formation_wage_term=float(getattr(
                app, "formation_wage_term", 0.0) or 0.0))
        self.sites[eid] = site
        self.sites_started += 1
        # Capital-pool replacement: sponsor by rule + "found" row
        # (amount = capital_cost committed; a commitment debits
        # nothing yet).
        self._assign_site_sponsor(
            site, app.entity_id if app is not None else "")
        if waived:
            # Mine-formation lane (re-rule Q2, C1): explicit waiver
            # record -- per-(day, town, good) counter + timeline
            # entry naming the waived qty at list prices.
            _wd = getattr(self, "_mine_waived_day", None)
            if _wd is None:
                _wd = self._mine_waived_day = {}
            for _g, _q in waived.items():
                if _q > 0.0:
                    _wd[(self.day, town, _g)] = (
                        _wd.get((self.day, town, _g), 0.0) + _q)
            self.timeline.append(LogEntry(
                self.day, "mine_waiver", name,
                f"waived mine ({town}, {resource}): lumber "
                f"{waived.get('lumber', 0.0):.2f}, metal "
                f"{waived.get('metal', 0.0):.2f}, tools "
                f"{waived.get('tools', 0.0):.2f} at list prices "
                f"(lumber ${MAT_PRICES['lumber']:.2f}, metal "
                f"${MAT_PRICES['metal']:.2f}, tools "
                f"${MAT_PRICES['tools']:.2f}); permit "
                f"{app.entity_id if app is not None else 'retry'}",
                eid, town))
        self.timeline.append(LogEntry(
            self.day, "construction_started", name,
            f"site started: capacity {capacity:.0f}, workforce {workforce:.0f} "
            f"(labourers {lab:.0f}, skilled {sk:.0f}), materials {materials}, "
            f"tools {tools_required:.1f}, duration {duration} days, "
            f"capital cost ${capital_cost:,.0f}; {reason}",
            eid, town))
        return site

    def _gate_refusal(self, kinds, town: str, resource=None) -> Optional[str]:
        """Step 6 formation-gate refusal for this town, else None.

        Reads ``self.formation_gates`` when attached (duck-typed;
        no import: the gates object is set by Earth wiring and
        by tests). Unattached worlds pass every gate, so every
        legacy chain is behaviour-identical. Gate order is the
        caller's kinds order; first blocking gate wins.
        """
        gates = getattr(self, "formation_gates", None)
        if gates is None:
            return None
        return gates.check_many(kinds, town, resource)

    def _gate_block(self, kinds, town: str, label: str, resource=None) -> bool:
        """Log a Step 6 gate refusal and report blocked or not."""
        refusal = self._gate_refusal(kinds, town, resource)
        if refusal is None:
            return False
        self._blocked_log.append(
            f"day {self.day}: {label} in {town} blocked: gate {refusal}")
        return True

    def _energy_shortfall_block(self, town: str, output: str) -> bool:
        """TC14 Q0(a)/Q1/Q6: hard formation gate on same-day grid shortfall.

        Block iff grid_state[town].shortfall > 0 AND output NOT IN
        {"tools", "metal", "lumber", "housing_material"} (third
        fix-first ruling register 4079-4096 Q1(a): the whole material
        chain feeding the toolmaker is exempt -- lumber exhaustion
        stalled all construction under the two-output exemption).
        Unstamped worlds (no _grid_allocate yet) read shortfall 0.0 and
        pass, like the Step 6 gates on unattached towns. Mines,
        generators, lines and distributors never call this gate
        (separate, ungated formation paths -- the escape from a
        shortfall town); farms call it from try_form_farm with
        output "farm" (still gated). Returns True when blocked.
        """
        if output in ("tools", "metal", "lumber", "housing_material"):
            return False
        st = self.grid_state.get(town, {})
        if st.get("shortfall", 0.0) > 0:
            self._blocked_log.append(
                f"day {self.day}: {output} in {town} blocked: energy shortfall")
            self._energy_blocks_today[town] = self._energy_blocks_today.get(town, 0) + 1
            self._energy_blocks_total[town] = self._energy_blocks_total.get(town, 0) + 1
            return True
        return False

    def try_form_site(self, town: str, output: str, reason_kind: str) -> Optional[PermitApplication]:
        """Candidate formation, old checks, but the result is a PERMIT
        application.  No site starts until approval (see _process_permits)."""
        if output in TRANSFORMS:
            inputs, price, sector = TRANSFORMS[output]
        else:
            return None
        # Do not flood: at most 2 pending permits AND at most 2
        # sites under construction per town/output.
        pending = self._pending_town_output_kind(town, output, "enterprise")
        if pending >= 2:
            return None
        if sum(1 for st in self.sites.values()
               if st.town == town and st.output == output and st.kind == "enterprise") >= 2:
            return None
        # Step 6 formation gates (R6-10 BLOCK default; hazards,
        # climate, water, then industry). Unattached towns pass.
        if self._gate_block(
                ("fault", "surge", "flood", "climate", "water", "industry"),
                town, output):
            return None
        suppliers: Dict[str, Tuple[str, float]] = {}
        for item in inputs:
            found = self.find_supplier(item, town)
            if found is None:
                self._blocked_log.append(
                    f"day {self.day}: {output} in {town} blocked: no supplier for {item}")
                return None
            # Mined resources: an ordinary enterprise may not form on
            # geological potential alone once the country has demand
            # for a mine; it must wait for a mine, unless it IS a mine
            # (handled separately) or an energy work.  The first
            # enterprises in a fresh country are allowed potential
            # supply, because otherwise nothing could ever start --
            # this is the same bootstrap as tools, and it is logged
            # by the supplier string (resource: vs mine:).
            suppliers[item] = found
        if output in NEEDS:
            unmet = self.final_demand(town, output) - self.local_supply(town, output)
        else:
            # Projected intermediate demand, as in the old generator.
            total = 0.0
            for downstream, (dinputs, _p, _s) in TRANSFORMS.items():
                if output not in dinputs or downstream not in NEEDS:
                    continue
                total += self.final_demand(town, downstream) * dinputs[output]
            unmet = total - self.local_supply(town, output)
        if unmet <= UNMET_THRESHOLD:
            return None
        # Production scaling §2.3: proportional capacity step within
        # the existing brakes. SCOPE, EVIDENCED 2026-11-01: the step
        # applies ONLY to food-processor formation in food-layer
        # worlds. General application broke 14 settled tests, and
        # food-only application in non-food chains still broke 6
        # (distributor formation 0 vs 1, no formed niche scans,
        # archival +11, grievance remeasurement drift) by letting
        # food sites take the labour-pool headroom that settled
        # chains rely on; with site scaling off, all 29 tests in
        # those files pass. Food-layer worlds keep the scaled step
        # (calibration + 360-day evidence measured there). Mines
        # keep banded steps (SETT Q5); other goods keep banded
        # steps until a ruling re-baselines them. The gate fix
        # (A1) still generalises to all direct-resource goods.
        # Headrooms are computed here and the labour/water gates
        # below stay as backstops (they log the block when the 6.0
        # floor itself does not fit).
        led = self.ledgers[town]
        _used = (led.employed_lab + led.employed_skilled
                 + led.construction_lab + led.construction_skilled)
        if output == "food" and getattr(self, "food_layer_active", False):
            _water_headroom = (town_water_supply(self.towns[town])
                               - self.water_used(town)) / WATER_PER_UNIT
            capacity = _scaled_capacity_for(
                unmet, self.rng, led.labour_pool - _used, _water_headroom)
        else:
            capacity = _capacity_for(unmet, self.rng)
        workforce = capacity
        if (_used + workforce > led.labour_pool + 1e-9):
            self._blocked_log.append(
                f"day {self.day}: {output} in {town} blocked: labour pool exhausted")
            return None
        # Energy: HARD GATE (TC14 Q0(a)/Q1, panel ruling register
        # 4020-4036). A site cannot form while its town is in grid
        # shortfall (same-day grid_state, computed by _grid_allocate
        # before the formation phase). Once formed, a site operates
        # at a reduced power factor (0.5 + 0.5 * delivered/demand)
        # until generators and lines catch up. Mines/generators/
        # distributors/lines never call this gate (separate, ungated
        # formation paths -- the escape from a shortfall town);
        # farms call the same helper from try_form_farm.
        # Third fix-first ruling register 4079-4096 Q1(a): outputs
        # "tools", "metal", "lumber", "housing_material" are exempt
        # (the material chain feeding the toolmaker must form).
        if self._energy_shortfall_block(town, output):
            return None
        if self.water_used(town) + capacity * WATER_PER_UNIT > self.towns[town].water_supply + 1e-9:
            self._blocked_log.append(
                f"day {self.day}: {output} in {town} blocked: water capacity")
            self._water_blocks_today[town] = self._water_blocks_today.get(town, 0) + 1
            self._water_blocks_total[town] = self._water_blocks_total.get(town, 0) + 1
            return None
        # Raw-resource availability: mined resources use mine supply
        # once mines exist; if no mine exists yet, potential caps it.
        # Production scaling, A1 (stock-aware gate): supply is the
        # capacity flow PLUS the stock-cover term (stocks, not just
        # capacity). The unmet signal above is NOT switched: it
        # already reads end demand (audit U6). Only the gate gains
        # the stock term, for every direct-resource transform good;
        # goods without a stock record contribute 0.0 (see
        # _resource_stock_cover). Implementing §2.2 as written
        # (switching the signal) is forbidden and is not done here.
        for item, qty in inputs.items():
            if item in RESOURCE_PRICES:
                supply = self._resource_supply(item)
                # TC14 fourth fix-first ruling Q1(a)(1) (register
                # 4097-4112): raw-gate bootstrap. A mined resource
                # with no operating mine yet reads geological
                # potential instead of mine supply, so the first
                # enterprise using that resource can form (mirrors
                # find_supplier :1734-1743). Never touch
                # _resource_supply globally -- try_form_mine reads
                # live mine supply to decide whether a mine is needed.
                if (item in MINE_OPERATION_RESOURCES
                        and self._mine_supply(item) <= 0):
                    supply = sum(t.resources.get(item, 0.0)
                                 for t in self.towns.values())
                demand = self._resource_demand(item)
                stock_cover = self._resource_stock_cover(item)
                if demand + capacity * qty > supply + stock_cover + 1e-9:
                    self._blocked_log.append(
                        f"day {self.day}: {output} in {town} blocked: {item} supply exhausted")
                    return None
        margin = self._margin(output, suppliers, inputs, price, town)
        if margin <= 0:
            self._blocked_log.append(
                f"day {self.day}: {output} in {town} blocked: margin {margin} <= 0")
            return None
        # (Optimisation Tier A item 10: a dead computation used to live
        # here — for each metal/lumber input it computed `remaining`
        # supply and then did `pass` on the comparison, so the result
        # was never used and no block ever followed. It scanned all
        # operations per site formation for literally no effect, so
        # it was deleted, not replaced. No arithmetic, RNG, or state
        # is removed by this deletion: `remaining` was a local.)
        return self._apply_for_permit(town, output, inputs, price, margin, sector,
                                      suppliers, capacity, workforce, "enterprise",
                                      "", f"{reason_kind}; unmet {unmet:.0f}, margin ${margin:.2f}/unit")

    def _projected_mined_demand(self, resource: str) -> float:
        """Projected demand for a mined resource from population needs
        through the transform chain (e.g. tools -> metal -> iron_ore).
        This is what lets the FIRST mine form: operating demand is
        zero before any metal/tool enterprise exists, but population
        need for tools and housing already implies iron/coal/timber
        demand.  Recursive, depth-limited, over TRANSFORMS."""
        def indirect(good: str, res: str, depth: int) -> float:
            if depth <= 0 or good not in TRANSFORMS:
                return 0.0
            total = 0.0
            for inp, qty in TRANSFORMS[good][0].items():
                if inp == res:
                    total += qty
                elif inp in TRANSFORMS:
                    total += qty * indirect(inp, res, depth - 1)
            return total

        total = 0.0
        for good in NEEDS:
            demand = sum(self.final_demand(t, good) for t in self.towns)
            total += demand * indirect(good, resource, 3)
        return total

    def try_form_mine(self, town: str, resource: str) -> Optional[PermitApplication]:
        """Form a mine / timber camp site if demand for that resource
        exceeds current mine supply and geological potential exists.
        Demand is operating demand, or projected population-need
        demand if that is larger (the first-mine bootstrap)."""
        if self.towns[town].resources.get(resource, 0.0) <= 0:
            return None
        pending = self._pending_town_resource_kind(town, resource, "mine")
        if pending >= 1:
            return None
        if sum(1 for st in self.sites.values()
               if st.town == town and st.resource == resource and st.kind == "mine") >= 2:
            return None
        # Step 6 formation gates (R6-10 BLOCK default; hazards,
        # climate, water, then mine). Unattached towns pass.
        if self._gate_block(
                ("fault", "surge", "flood", "climate", "water", "mine"),
                town, f"mine {resource}", resource):
            return None
        demand = max(self._resource_demand(resource),
                     self._projected_mined_demand(resource))
        supply = self._mine_supply(resource)
        if demand <= supply:
            return None
        gap = demand - supply
        if gap <= UNMET_THRESHOLD:
            return None
        capacity = _capacity_for(gap, self.rng)
        # Cap mine capacity by that town's potential (a mine cannot
        # extract more per day than the seam / stand allows).
        capacity = min(capacity, max(6.0, self.towns[town].resources.get(resource, 0.0)))
        workforce = capacity
        led = self.ledgers[town]
        if (led.employed_lab + led.employed_skilled + led.construction_lab
                + led.construction_skilled + workforce > led.labour_pool + 1e-9):
            return None
        price = RESOURCE_PRICES[resource]
        # Mines are community extraction in this primitive economy:
        # their gate price is the raw price, which does not cover the
        # $2 wage alone (iron $2, coal/timber $1).  They are allowed
        # with a negative margin, because their value is in enabling
        # downstream production; the shared capital pool absorbs the
        # deficit, and downstream margins (metal $2.80/unit, etc.)
        # replenish it.  Blocking on margin > 0 would make mines
        # impossible and deadlock the whole chain.
        margin = round(price - _wage_for(self, town) - 0.2, 2)
        kind_label = MINE_OUTPUTS.get(resource, "Mine")
        suppliers = {resource: (f"resource:{town}:{resource}", 0.2)}
        return self._apply_for_permit(town, resource, {}, price, margin, kind_label,
                                      suppliers, capacity, workforce, "mine", resource,
                                      f"resource demand {demand:.0f} exceeds mine supply {supply:.0f}")

    def try_form_farm(self, town: str) -> Optional[PermitApplication]:
        """Form a farm site if projected unmet grain demand exceeds
        current farm supply and the town has grain potential.
        Mine pattern, not the enterprise pattern: farms are
        allowed with a negative margin (grain $1.00 does not cover
        the wage alone), because their value is in enabling
        downstream food production; the shared capital pool
        absorbs the deficit, and food margins replenish it.
        Demand is operating food-processor grain need (effective
        capacity x 1.0) plus food sites under construction;
        supply is farm capacity in the town (delivered supply
        infrastructure, not potential).  Bootstrap: a town with
        no food operation and no food site uses population food
        need as projected demand (first-mine pattern), so a town
        is never deadlocked with no processor and no farm.
        Capacity is capped by the town grain potential (a land
        CEILING, not supply -- food-chain design s2).
        PRODUCTION SCALING §2.1 (SETT item 14): demand is now
        max(processor grain need, population food need via
        final_demand) ALWAYS, not only at bootstrap; supply is
        effective supply = farm capacity + grain_stock /
        COVER_DAYS. The gap bar UNMET_THRESHOLD = 10.0 is
        unchanged. final_demand has no supply term (audit U7),
        so the anchor does not reintroduce the circle. The
        Town.population read path was verified before this
        landed (calibration filing, step-3 first gate): the
        denominator is the daily refreshed population, never a
        frozen seed value."""
        if self.towns[town].resources.get("grain", 0.0) <= 0:
            return None
        pending = self._pending_town_resource_kind(town, "grain", "farm")
        if pending >= 2:
            return None
        if sum(1 for st in self.sites.values()
               if st.town == town and st.resource == "grain" and st.kind == "farm") >= 2:
            return None
        # Step 6 formation gates (R6-10 BLOCK default; hazards,
        # climate, water, then farm). Unattached towns pass.
        if self._gate_block(
                ("fault", "surge", "flood", "climate", "water", "farm"),
                town, "farm"):
            return None
        processor_need = 0.0
        for e in self.operations.values():
            if e.town == town and e.output == "food":
                processor_need += e.effective_capacity * 1.0
        for st in self.sites.values():
            if st.town == town and st.output == "food":
                processor_need += st.planned_capacity * 1.0
        # §2.1 anchor: end demand always, not bootstrap-only.
        demand = max(processor_need, self.final_demand(town, "food") * 1.0)
        farm_capacity = sum(e.capacity for e in self.operations.values()
                            if e.town == town and e.kind == "farm")
        supply = farm_capacity + self.stock_cover_term(town)
        gap = demand - supply
        if gap <= UNMET_THRESHOLD:
            return None
        led = self.ledgers[town]
        _used = (led.employed_lab + led.employed_skilled
                 + led.construction_lab + led.construction_skilled)
        _water_headroom = (town_water_supply(self.towns[town])
                           - self.water_used(town)) / WATER_PER_UNIT
        # §2.3 proportional step; land ceiling is the mine-pattern
        # cap: a farm cannot work more land per day than the town's
        # grain potential allows.
        capacity = _scaled_capacity_for(
            gap, self.rng, led.labour_pool - _used, _water_headroom,
            land_ceiling=max(6.0, self.towns[town].resources.get("grain", 0.0)))
        workforce = capacity
        if (_used + workforce > led.labour_pool + 1e-9):
            return None
        # Energy: same hard gate as try_form_site (TC14 Q6) -- farms
        # draw via energy_used, so a farm cannot form in a shortfall
        # town. Shared helper, called from both formation paths.
        if self._energy_shortfall_block(town, "farm"):
            return None
        if self.water_used(town) + capacity * WATER_PER_UNIT > self.towns[town].water_supply + 1e-9:
            self._blocked_log.append(
                f"day {self.day}: farm in {town} blocked: water capacity")
            self._water_blocks_today[town] = self._water_blocks_today.get(town, 0) + 1
            self._water_blocks_total[town] = self._water_blocks_total.get(town, 0) + 1
            return None
        price = RESOURCE_PRICES["grain"]
        margin = round(price - _wage_for(self, town) - 0.2, 2)
        suppliers = {"grain": (f"resource:{town}:grain", 0.2)}
        return self._apply_for_permit(town, "grain", {}, price, margin, "Food",
                                      suppliers, capacity, workforce, "farm", "grain",
                                      f"grain demand {demand:.0f} exceeds farm supply {supply:.0f}")



    # -- construction progress ----------------------------------------------
    def _retry_deferred_warehouse_draw(self, record) -> str:
        """Retry one deferred SITE draw with allow_defer=False (a
        lumber/metal short now is a real stall). Returns the
        _advance_one_site outcome."""
        site = self.sites.get(record.get("entity_id", ""))
        if site is None:
            return "stalled"
        eid = site.entity_id.replace("site_", "ent_", 1)
        was_open = eid in self.operations
        outcome = self._advance_one_site(site, allow_defer=False)
        # TC8 fix (panel #4, register 4602-4606): a site opened by the
        # post-earnings retry never had its opening-day capacity x
        # margin booked -- the earnings loop (:5239-5255) already ran
        # before the market retry -- while the food layer counts it in
        # expected (food_chain.py:995-1005 sums every opened_day ==
        # day grain/food op). Book it here, once, on its opening day.
        # The opened check is mandatory: _open_site (:4505) can refuse
        # via pacing while _advance_one_site still returns "advanced".
        if (not was_open and site.entity_id not in self.sites
                and eid in self.operations):
            op = self.operations[eid]
            if op.opened_day == self.day and op.output in ("grain", "food"):
                self.food_earned_booked_total += op.capacity * op.margin
                self.retry_open_booked_count += 1
                self.retry_open_booked_total += op.capacity * op.margin
        return outcome

    def _advance_one_site(self, site, allow_defer: bool = True) -> str:
        """Advance one site a day; returns "advanced" | "stalled" |
        "deferred". Lumber+metal warehouse lane: a site whose ONLY
        stall reasons are lumber/metal shortage defers (no stall
        recorded, no consumption) when allow_defer, for a same-day
        retry after the afternoon warehouse buy; on retry
        (allow_defer=False) the same shortage is a real stall.
        Tools warehouse lane: tools shortage defers the same way.
        TC7 double-count lane: housing_material shortage defers the same way.
        TC7: defer only when a buy could land -- an operating facility
        in the town with remaining capacity for a short good; with no
        such facility the shortage stalls (no possible supply).
        Body is the former _advance_sites loop body, unchanged for
        non-deferred paths except lumber/metal/tools/housing_material
        now buy from the
        town's warehouses (a real sale: clearing + delivery fee,
        settled in the market step) instead of drawing free from
        the country pool."""
        # Grid D freeze (register 6271): complete-but-deferred
        # site clamps at duration, daily open re-check only --
        # no materials, tools, wage, capital or stall accrual
        # while frozen.
        if self._site_frozen(site):
            site.progress = site.duration
            self._open_site(site)
            return "frozen" if site.entity_id in self.sites else "advanced"
        site_country = self._country_of_town(site.town)
        # Capital-pool replacement: a site that reaches advance
        # with no sponsor assigned (constructed directly, e.g.
        # in a test, or from a pre-replacement checkpoint) is
        # assigned one here by the founding rule, with a "found"
        # row, so every advancing site is attributed (E1/E3 hold
        # for every site, not only permit-built ones). A
        # distributor with no qualifying producer sponsor waits
        # (no sponsor, no charge) and stalls, retried when a
        # sponsor qualifies.
        if not site.sponsor_id:
            if self._assign_site_sponsor(site, "") is not None:
                _base = getattr(self, "_site_spent_baseline", None)
                if _base is None:
                    _base = self._site_spent_baseline = {}
                _base[site.entity_id] = float(site.capital_spent)
            if site.sponsor_id == "":
                site.stalled_days += 1
                self.sites_stalled_days += 1
                site.stall_reasons.append(
                    "distributor formation waits for a producer sponsor")
                self.timeline.append(LogEntry(
                    self.day, "construction_stalled", site.name,
                    "stalled: distributor formation waits for a "
                    "producer sponsor; progress "
                    f"{site.progress}/{site.duration}",
                    site.entity_id, site.town))
                return "stalled"
        # Daily shares.
        mat_daily = {k: v / site.duration for k, v in site.materials_required.items()}
        tools_daily = site.tools_required / site.duration if site.duration else 0.0
        wage_daily = site.planned_workforce * _wage_for(self, site.town)
        # Lumber+metal+housing_material: the site
        # lumber/metal/housing_material charge is ZEROED
        # (mirror of the tools_cost zeroing below). The country
        # pays the market price once, through the warehouse
        # purchase (the warehouse buys lumber/metal/housing_material
        # on the market
        # and the site buys it from the warehouse, at clearing +
        # delivery fee, settled in the market step); the list-price
        # site charge on top would pay twice for the same material.
        # Tools warehouse lane: same for tools -- the site buys
        # tools from its town's warehouses (clearing + fee,
        # settled in the market step); the free pool draw below is
        # deleted and the tools stall check reads warehouse stock.
        mat_cost = sum(mat_daily[k] * MAT_PRICES[k] for k in mat_daily
                       if k not in ("lumber", "metal", "housing_material"))
        # TC1: post-fix the site tools charge is ZEROED. The
        # sponsor pays the market price once, through the
        # warehouse purchase (the site buys tools from the town's
        # warehouses, at clearing + delivery fee, settled in the
        # market step); the list-price site charge on top would
        # pay twice for the same tools. The pre-fix control's
        # tools charge died with the capital pool (the control
        # cannot reproduce pool behaviour after deletion). The
        # PHYSICAL draw below is unchanged: sites still draw
        # tools from the town's warehouses, and the new
        # operation's tool stock still comes from
        # site.tools_delivered.
        tools_cost = 0.0
        daily_cost = mat_cost + tools_cost + wage_daily
        reasons = []
        # HOOK (companies/junk-hauling layer): a site whose
        # refuse stock is at/above threshold, or whose town's
        # demolition-refuse stock is at/above threshold, stalls
        # until the refuse is hauled.  Absent the hook the sets
        # are empty and behaviour is exactly the original.
        if site.entity_id in getattr(self, "refuse_blocked_sites", set()):
            reasons.append("refuse unhauled at site (above haul threshold)")
        if site.town in getattr(self, "refuse_blocked_towns", set()):
            reasons.append("demolition refuse unhauled in town (above threshold)")
        # Lumber+metal: bought from the town's warehouses, not
        # drawn from the country pool. The stall check reads
        # warehouse stock; the capital check adds the estimated
        # purchase (list price + fee) so a site never draws
        # material the country cannot pay for at settlement.
        # Tools warehouse lane: tools join the same treatment --
        # wh_need/wh_stock cover tools (tools_daily), the tools
        # stall check reads warehouse stock, and wh_cost_est adds
        # the tools purchase (tools_cost is zeroed post-fix; the
        # country pays once, through the warehouse purchase).
        wh_need = {k: float(mat_daily.get(k, 0.0))
                   for k in ("lumber", "metal", "housing_material")}
        wh_need["tools"] = tools_daily
        wh_stock = {k: (self.warehouse_stock_in_town(site.town, k)
                        if wh_need[k] > 0 else 0.0)
                    for k in ("lumber", "metal", "tools", "housing_material")}
        for k, need in mat_daily.items():
            if k in ("lumber", "metal", "housing_material"):
                if wh_stock[k] + 1e-9 < need:
                    reasons.append(
                        f"{k} short (need {need:.1f}, stock {wh_stock[k]:.1f})")
                continue
            # Materials-pool replacement: the pool short check is
            # deleted; any other material stalls on warehouse
            # stock, the only stock source.
            _avail = self.warehouse_stock_in_town(site.town, k)
            if _avail + 1e-9 < need:
                reasons.append(
                    f"{k} short (need {need:.1f}, stock {_avail:.1f})")
        if tools_daily > 0 and wh_stock["tools"] + 1e-9 < tools_daily:
            reasons.append(f"tools short (need {tools_daily:.1f}, stock {wh_stock['tools']:.1f})")
        wh_cost_est = sum(
            wh_need[k] * MAT_PRICES[k] * (1.0 + DELIVERY_FEE_RATE)
            for k in ("lumber", "metal", "tools", "housing_material"))
        # Step 7 ECOLOGY (register 6297): timber scarcity
        # binds construction. The environment layer publishes
        # env_construction_multiplier_by_town daily (1.0 when
        # timber is comfortable or unpublished); the premium
        # on the warehouse material leg the sponsor funds is
        # added to daily_cost, so sponsor debit == site
        # capital_spent delta == daily row amount. _eco_off
        # restores the parent daily_cost exact.
        _eco_cm = 1.0
        if not getattr(self, "_eco_off", False):
            _eco_cm = float(getattr(
                self, "env_construction_multiplier_by_town",
                {}).get(site.town, 1.0) or 1.0)
        eco_premium = max(0.0, _eco_cm - 1.0) * wh_cost_est
        daily_cost += eco_premium
        # Capital-pool replacement: the stall check reads
        # the site's SPONSOR balance, not a pool. A company
        # sponsor must hold the full day's cost (daily + the
        # warehouse purchase estimate); a government sponsor is
        # uncapped and never stalls on balance. A short sponsor
        # stalls exactly as the pool did ("sponsor short"),
        # counts unchanged (a "sponsor short" reason is not a
        # lumber/metal/tools/housing_material short, so it
        # stalls rather than deferring, as "capital short" did).
        # Capital fix (re-rule register 5867-5873, Q1): a
        # distributor-kind site whose company sponsor fails the
        # stall check ADVANCES; the town government treasury pays
        # the daily cost below (government-backstop, uncapped,
        # deficit by design). The formation wait (cash >= 500.0)
        # and the $1000 opening gate are unchanged.
        _backstop = False
        if site.sponsor_kind == "company":
            _sreg = getattr(self, "company_registry", None)
            _scomp = (_sreg.companies.get(site.sponsor_id)
                      if _sreg is not None else None)
            _sbal = float(_scomp.cash) if _scomp is not None else 0.0
            if _sbal + 1e-9 < daily_cost + wh_cost_est:
                if site.kind == "distributor":
                    _backstop = True
                else:
                    reasons.append(
                        f"sponsor short (need ${daily_cost + wh_cost_est:,.0f}, "
                        f"sponsor ${site.sponsor_id} cash ${_sbal:,.0f})")
        if reasons:
            # A lumber/metal/tools-only shortage defers to the
            # post-buy retry instead of stalling -- the warehouse
            # buy lands this afternoon, so the same draw may succeed
            # hours later. Any other reason (other material,
            # capital, refuse) stalls now: the afternoon buy cannot
            # fix those. TC7: defer only when a buy could land --
            # an operating facility in this town with remaining
            # capacity for at least one short good. With no such
            # facility no afternoon buy can arrive, so the shortage
            # is a real stall: otherwise a site with no possible
            # supply defers forever and is never counted stalled
            # (pre-TC7 the tree always stalled here because a
            # housing short was never deferrable).
            _short_wh = [k for k in ("lumber", "metal", "tools",
                                     "housing_material")
                         if any(r.startswith(k + " short")
                                for r in reasons)]
            _buy_possible = any(
                self.warehouse_capacity_remaining(f, k) > 1e-9
                for f in self.facilities.values()
                if f.town == site.town and f.status == "operating"
                for k in _short_wh)
            if (allow_defer
                    and any(wh_need[k] > 0
                            for k in ("lumber", "metal", "tools",
                                    "housing_material"))
                    and _buy_possible
                    and all(r.startswith("lumber short")
                            or r.startswith("metal short")
                            or r.startswith("tools short")
                            or r.startswith("housing_material short")
                            for r in reasons)):
                self._defer_warehouse_draw("ConstructionWorld",
                                           site.entity_id)
                return "deferred"
            site.stalled_days += 1
            self.sites_stalled_days += 1
            site.stall_reasons.append("; ".join(reasons))
            self.timeline.append(LogEntry(
                self.day, "construction_stalled", site.name,
                f"stalled: {'; '.join(reasons)}; progress {site.progress}/{site.duration}",
                site.entity_id, site.town))
            return "stalled"
        # Capital fix #2 (re-rule register 5874-5881, Q1): when the
        # backstop fires, the warehouse draws are charged to the town
        # government too, not the short company sponsor -- otherwise
        # the sales pend buyer-short (S3). The daily-cost debit
        # below uses the same government id.
        _gov_id = f"town_{site.town.lower()}"
        _draw_kind, _draw_id = (("government", _gov_id) if _backstop
                                else (site.sponsor_kind, site.sponsor_id))
        # Consume materials/tools, pay wages/materials --
        # the site sponsor pays (see below) -- except
        # lumber/metal/tools/housing_material, which the site BUYS
        # from its town's
        # warehouses (a real sale: clearing + delivery fee,
        # settled in the market step; free draw deleted).
        _consumed = self.materials_consumed_by_country.setdefault(
            site_country, {})
        for k, need in mat_daily.items():
            # Over-delivery guard: never deliver past the
            # site's remaining need. Materials-pool replacement:
            # every material is bought from the town's warehouses;
            # the free pool draw is deleted.
            remaining = max(0.0, site.materials_required.get(
                k, 0.0) - site.materials_delivered.get(k, 0.0))
            take = min(need, remaining)
            drawn = self.draw_from_warehouses(
                site.town, k, take, _draw_kind, _draw_id)
            _consumed[k] = _consumed.get(k, 0.0) + drawn
            site.materials_delivered[k] = site.materials_delivered.get(k, 0.0) + drawn
        if tools_daily > 0:
            # Tools warehouse lane: bought from the town's
            # warehouses (a real sale: clearing + delivery fee,
            # settled in the market step; free pool draw deleted).
            # Over-delivery guard, same as lumber/metal above:
            # never deliver past the site's remaining need.
            _t_remaining = max(0.0, site.tools_required
                               - getattr(site, "tools_delivered", 0.0))
            _t_take = min(tools_daily, _t_remaining)
            _t_drawn = self.draw_from_warehouses(
                site.town, "tools", _t_take, _draw_kind, _draw_id)
            _consumed["tools"] = _consumed.get("tools", 0.0) + _t_drawn
            site.tools_delivered += _t_drawn
            self.tools_consumed_total += _t_drawn
        # Capital-pool replacement: the site sponsor pays
        # the daily cost (materials at list price + wages; the
        # warehouse goods are bought as a real sale above, the
        # tools charge is zeroed post-fix). The sponsor pays as a
        # recorded spend (Company.cash -= amount, or the town
        # government treasury via add_spending) and the site IS
        # the payee (site.capital_spent increases) -- a traced
        # sponsor->site transfer with a named payee, not a
        # market _transfer (no seller exists; inventing one
        # would violate no-invented-holder). A government
        # sponsor runs a deficit by design; a company sponsor
        # was gated at the stall check above, so this debit
        # cannot go negative.
        if site.sponsor_id:
            if _backstop:
                _gov_id = f"town_{site.town.lower()}"
                _before, _after = self._debit_sponsor(
                    "government", _gov_id, site.town, daily_cost)
                self.record_sponsor_decision(
                    day=self.day, site_id=site.entity_id,
                    site_kind=site.kind, town=site.town,
                    country_id=site_country, permit_id="",
                    sponsor_id=_gov_id,
                    sponsor_kind="government",
                    rule_fired="government-backstop",
                    decision_kind="daily", amount=daily_cost,
                    sponsor_cash_before=_before, sponsor_cash_after=_after,
                    formed_reason=site.formed_reason)
            else:
                _before, _after = self._debit_sponsor(
                    site.sponsor_kind, site.sponsor_id, site.town, daily_cost)
                self.record_sponsor_decision(
                    day=self.day, site_id=site.entity_id,
                    site_kind=site.kind, town=site.town,
                    country_id=site_country, permit_id="",
                    sponsor_id=site.sponsor_id,
                    sponsor_kind=site.sponsor_kind,
                    rule_fired=site.sponsor_rule or "government-backstop",
                    decision_kind="daily", amount=daily_cost,
                    sponsor_cash_before=_before, sponsor_cash_after=_after,
                    formed_reason=site.formed_reason)
        site.capital_spent += daily_cost
        if eco_premium > 0.0:
            self.eco_construction_premium_total = float(getattr(
                self, "eco_construction_premium_total", 0.0)) + eco_premium
            self.eco_construction_premium_sites = int(getattr(
                self, "eco_construction_premium_sites", 0)) + 1
        shadow_wage(self, site.town, "construction_sites", getattr(site, "entity_id", ""), wage_daily, site.planned_workforce, "published_blended")
        site.progress += 1
        if site.progress >= site.duration:
            self._open_site(site)
        return "advanced"

    def _advance_sites(self) -> None:
        # Priority: academia first (public works), then grid
        # infrastructure (generators, power lines) -- a generator
        # unlocks power for every enterprise, so it must not wait
        # behind an endless queue of material/mine sites consuming
        # the daily tool output before it -- then material producers,
        # then mines, then distributors, then final-goods sites, so
        # a stalled final-goods site cannot consume the last
        # housing/tools stock that a material site needs to open
        # and replenish.
        def _prio(site):
            if site.kind == "academia":
                return 0  # public works priority: school sites get tools/materials first
            if site.kind in ("energy", "generator", "power_line"):
                return 1
            if site.output in ("lumber", "metal", "housing_material", "tools"):
                return 2
            if site.kind in ("mine", "farm"):
                # FOOD CHAIN: farms are supply infrastructure, like
                # mines -- the formation phase already orders them
                # with mines ("supply must exist before
                # dependents"), and the site queue matches, so a
                # farm site is not starved behind every final-goods
                # site during tool scarcity.
                return 3
            if site.kind == "distributor":
                return 4
            return 5
        # Lumber+metal lane: the deferred registry is rebuilt each
        # day -- cleared here, at the first warehouse draw of the
        # day, before any site/premises defers into it.
        self._deferred_warehouse_draws = []
        for site in sorted(self.sites.values(), key=_prio):
            self._advance_one_site(site,
                                   allow_defer=self._tc1_market_present)
    def _pacing_open_allowed(self, site: CSite) -> bool:
        """TC14 seventh fix-first Q1(a)(i) (register 4145-4160): formation
        and closure must agree on live supply. Re-check raw
        availability before opening a site whose output consumes a
        mined resource: if opening it would push the global
        allocation ratio for that resource below STARVED_RATIO, the
        cohort would starve and close in 3 days
        (_allocation_and_closures), so defer the opening -- the site
        stays pending and is retried daily as timber/ore/coal caps
        grow. Mirrors the closure metric exactly (same supply and
        demand sums as _allocation_and_closures); the prospective
        demand uses the op's MAXIMUM ATTAINABLE effective capacity --
        planned_capacity x productivity_max (TOOLS_PRODUCTIVITY_BOOST
        for tools, 1.0 else) x 1.0 training x 1.0 tool_factor x 1.0 pf
        -- not its opening-day capacity: the sixth fix paced on
        opening-day effcap (TRAINING_START 0.50) while closures kill
        on live trained effcap, so demand doubled after opening and
        the ratio halved below 0.5. The op itself still opens at
        TRAINING_START (see _open_site); only the pacing estimate
        uses the maximum. Demand sums use base (unthrottled)
        effective capacity so yesterday's throttle never feeds
        tomorrow's ratio. Mine/farm/distributor/power_line/academia
        sites have no direct mined-resource inputs and always pass."""
        if site.kind in ("power_line", "academia"):
            return True
        if site.kind in ("mine", "farm"):
            inputs: Dict[str, float] = {}
        elif site.kind in ("energy", "generator"):
            spec = GENERATOR_TYPES.get(site.generator_type,
                                       GENERATOR_TYPES["coal"])
            inputs = ({"coal": spec["fuel_per_output"]}
                      if spec["fuel"] == "coal" else {})
        elif site.kind == "distributor":
            inputs = {}
        else:
            inputs, _, _ = TRANSFORMS[site.output]
        mine_inputs = {r: q for r, q in inputs.items()
                       if r in MINE_OPERATION_RESOURCES}
        if not mine_inputs:
            return True
        productivity_max = (TOOLS_PRODUCTIVITY_BOOST
                            if site.output == "tools" else 1.0)
        effcap = site.planned_capacity * productivity_max
        block = self._pacing_block(inputs, effcap)
        if block is not None:
            resource, ratio, supply, demand, added = block
            deferred = getattr(self, "_pacing_deferred", None)
            if deferred is None:
                deferred = self._pacing_deferred = {}
            deferred[site.output] = deferred.get(site.output, 0) + 1
            self._pacing_deferred_total = (
                getattr(self, "_pacing_deferred_total", 0) + 1)
            self.timeline.append(LogEntry(
                self.day, "construction_pacing_deferred", site.name,
                f"pacing: {site.output} open deferred in {site.town} -- "
                f"{resource} ratio would be {ratio:.2f} < {STARVED_RATIO} "
                f"(supply {supply:.1f}, demand {demand:.1f} + "
                f"{added:.1f})",
                site.entity_id, site.town))
            return False
        return True

    def _open_site(self, site: CSite) -> None:
        # TC14 sixth fix-first Q1(b): pacing gate -- a deferred site
        # stays pending and is retried daily by _advance_sites.
        if not self._pacing_open_allowed(site):
            return
        # Capital-pool replacement: a distributor op opens with
        # $1000 cash funded by its founding sponsor Company (a
        # "seed" row, debited at op creation below). Capital fix
        # #3 (re-rule register 5882-5889, Q2): if the company
        # sponsor's cash has fallen below $1000 since formation,
        # the site opens anyway -- the town government pays the
        # $1000 seed below (government-backstop seed row). A
        # government sponsor is uncapped and always passes; a
        # site with no sponsor assigned (test-constructed /
        # pre-replacement checkpoint) opens with the legacy $1000
        # and no row. A missing company record still blocks
        # opening (no sponsor to attribute the site to).
        _seed_gov = False
        if site.kind == "distributor" and site.sponsor_id:
            if site.sponsor_kind == "company":
                _reg = getattr(self, "company_registry", None)
                _comp = (_reg.companies.get(site.sponsor_id)
                         if _reg is not None else None)
                if _comp is None:
                    return
                _seed_gov = float(_comp.cash) < 1000.0
        del self.sites[site.entity_id]
        self.sites_opened += 1
        # Capital-pool replacement: the site's final capital_spent
        # is kept for validate()'s per-site identity (the site
        # record itself is deleted above).
        _closed = getattr(self, "_site_spent_closed", None)
        if _closed is None:
            _closed = self._site_spent_closed = {}
        _closed[site.entity_id] = float(site.capital_spent)
        if site.kind == "power_line":
            # Construction workers released back to the free pool.
            led = self.ledgers[site.dest_town]
            led.construction_lab = max(0.0, led.construction_lab - site.labourers)
            led.construction_skilled = max(0.0, led.construction_skilled - site.skilled)
            loss = min(0.25, site.line_length * 0.05)
            line = CLine(
                entity_id=site.entity_id.replace("site_", "line_", 1),
                name=site.name.replace(" Construction Site", ""),
                source_town=site.source_town, dest_town=site.dest_town,
                capacity=site.line_capacity, length=site.line_length,
                loss=loss, condition=1.0, opened_day=self.day)
            self.lines[line.entity_id] = line
            self.timeline.append(LogEntry(
                self.day, "power_line_opened", line.name,
                f"line opened: {line.source_town} -> {line.dest_town}, "
                f"capacity {line.capacity:.0f}, loss {line.loss:.0%}, "
                f"capital spent on site ${site.capital_spent:,.0f}",
                line.entity_id, site.dest_town))
            return
        if site.kind == "academia":
            self._open_academia_site(site)
            return
        # Transfer construction workers to operating workers.
        self._release_construction_to_operating(site.town, site.labourers, site.skilled)
        _open_country = self._country_of_town(site.town)
        # TC7 double-count lane: per-town bootstrap (see
        # _town_has_tool_production). The site itself is not an
        # operation yet, so the predicate is True for the town's
        # first toolmaker / first mine.
        is_first_toolmaker = (site.output == "tools"
                              and not self._town_has_tool_production(
                                  site.town))
        is_first_mine = (site.kind == "mine"
                         and not self._town_has_tool_production(
                             site.town))
        if site.output == "tools":
            self._bootstrap_mark("tools", _open_country)
        if site.kind == "mine":
            self._bootstrap_mark("mine", _open_country)
        if is_first_toolmaker or is_first_mine:
            tool_stock = 5.0  # primitive hand tools
            training = 0.75 if is_first_toolmaker else TRAINING_START
        else:
            tool_stock = site.tools_delivered
            training = TRAINING_START
        inputs = {}
        if site.kind in ("mine", "farm"):
            # Farms consume no transform inputs: labour + soil +
            # water + season (food_chain.py yield).  Grain is not
            # in TRANSFORMS, so the enterprise branch would KeyError.
            inputs = {}
        elif site.kind in ("energy", "generator"):
            spec = GENERATOR_TYPES.get(site.generator_type, GENERATOR_TYPES["coal"])
            inputs = {"coal": spec["fuel_per_output"]} if spec["fuel"] == "coal" else {}
        elif site.kind == "distributor":
            inputs = {}
        else:
            inputs, _, _ = TRANSFORMS[site.output]
        # Capital-pool replacement: the distributor op's $1000
        # opening cash is funded by its founding sponsor (a "seed"
        # row) -- or, when the company sponsor is short (fix #3
        # Q2), by the town government (a government-backstop seed
        # row, same town id as the daily-cost backstop debit). A
        # government sponsor is uncapped. A site with no sponsor
        # assigned opens with the legacy $1000 and no row (see the
        # gate above).
        dist_seed = 0.0
        if site.kind == "distributor" and site.sponsor_id:
            if _seed_gov:
                _gov_id = f"town_{site.town.lower()}"
                _before, _after = self._debit_sponsor(
                    "government", _gov_id, site.town, 1000.0)
                self.record_sponsor_decision(
                    day=self.day, site_id=site.entity_id,
                    site_kind="distributor", town=site.town,
                    country_id=self._country_of_town(site.town),
                    permit_id="", sponsor_id=_gov_id,
                    sponsor_kind="government",
                    rule_fired="government-backstop",
                    decision_kind="seed", amount=1000.0,
                    sponsor_cash_before=_before, sponsor_cash_after=_after,
                    formed_reason=site.formed_reason)
            else:
                _before, _after = self._debit_sponsor(
                    site.sponsor_kind, site.sponsor_id, site.town, 1000.0)
                self.record_sponsor_decision(
                    day=self.day, site_id=site.entity_id,
                    site_kind="distributor", town=site.town,
                    country_id=self._country_of_town(site.town),
                    permit_id="", sponsor_id=site.sponsor_id,
                    sponsor_kind=site.sponsor_kind,
                    rule_fired=site.sponsor_rule or "company-pick",
                    decision_kind="seed", amount=1000.0,
                    sponsor_cash_before=_before, sponsor_cash_after=_after,
                    formed_reason=site.formed_reason)
            dist_seed = 1000.0
        elif site.kind == "distributor":
            dist_seed = 1000.0
        # Entity id: site-derived, unique per site.  The old code
        # reused a creation counter here, so a later opening could
        # overwrite an earlier operation with the same id (11 openings
        # counted as 7 operations in one run).  Site ids are unique
        # by construction, so this cannot collide.
        eid = site.entity_id.replace("site_", "ent_", 1)
        op = COperation(
            entity_id=eid, name=site.name.replace(" Construction Site", " Works"),
            town=site.town, output=site.output, inputs=dict(inputs),
            capacity=site.planned_capacity, workforce=site.planned_workforce,
            labourers=site.labourers, skilled=site.skilled,
            price=site.price, margin=site.margin, sector=site.sector,
            suppliers=dict(site.suppliers), transport=site.transport,
            training_factor=training, opened_day=self.day,
            # Production scaling grace record (SETT item 14, A5):
            # food processors only; grace = site duration floored
            # at STARVATION_GRACE_FLOOR_DAYS, from opening day.
            grace_until_day=(self.day + max(site.duration, STARVATION_GRACE_FLOOR_DAYS)
                             if site.output == "food" and site.kind == "enterprise" else 0),
            tool_stock=tool_stock,
            tool_required=round(site.planned_workforce * TOOLS_PER_WORKER, 2),
            kind=site.kind, resource=site.resource, formed_reason=site.formed_reason,
            generator_type=site.generator_type,
            sponsor_id=site.sponsor_id, sponsor_kind=site.sponsor_kind,
            sponsor_rule=site.sponsor_rule,
            margin_without_wage=float(getattr(
                site, "margin_without_wage", 0.0) or 0.0),
            formation_wage_term=float(getattr(
                site, "formation_wage_term", 0.0) or 0.0),
            cash=dist_seed)
        self.operations[eid] = op
        self._supply_add(op)
        # BA2: producer finished-stock facility formed with
        # the op at site opening (op premises; no second
        # premises charge, no sponsor gift), born empty.
        producer_facility_for(self, op)
        self.timeline.append(LogEntry(
            self.day, "construction_opened", op.name,
            f"opened after {site.duration} days: capacity {op.capacity:.0f}, "
            f"workforce {op.workforce:.0f}, tool stock {op.tool_stock:.1f}, "
            f"capital spent on site ${site.capital_spent:,.0f}",
            eid, site.town))

    def _open_academia_site(self, site: CSite) -> None:
        led = self.ledgers[site.town]
        # Construction workers are released back to the free pool:
        # they were builders, not permanent faculty/staff.
        led.construction_lab = max(0.0, led.construction_lab - site.labourers)
        led.construction_skilled = max(0.0, led.construction_skilled - site.skilled)
        # Students from the non-labour population; faculty from skilled pool.
        students = site.students
        faculty = site.faculty
        if led.non_labour_population < students:
            students = led.non_labour_population
        led.students += students
        recruited = self._recruit(site.town, faculty, 1.0, "faculty")
        if recruited is None:
            # Faculty shortfall: open with fewer faculty, logged.
            faculty = max(0.0, led.free_skilled)
            if faculty > 0:
                self._recruit(site.town, faculty, 1.0, "faculty")
        self.academia_stage = site.academia_stage
        self.academia_stage_age = 0
        self.academia_town = site.town
        self.academia_students = students
        self.academia_faculty = faculty
        if site.academia_stage == 4:
            # Departments from current research problems.
            problems = self.research_problems()
            fields: Dict[str, str] = {}
            for prob in problems:
                fields[PROBLEM_FIELDS.get(prob, _title(prob))] = prob
            if not fields:
                fields["General Studies"] = "knowledge"
            self.academia_university_id = f"uni_{_slug(site.town)}"
            per_student = students / max(1, len(fields))
            per_faculty = faculty / max(1, len(fields))
            self.academia_departments = []
            self.academia_research = []
            for field_name, prob in sorted(fields.items()):
                dep = Department(
                    entity_id=f"dept_{_slug(site.town)}_{_slug(field_name)}",
                    name=f"{field_name} Department", field=field_name, problem=prob,
                    university_id=self.academia_university_id,
                    students=per_student, faculty=per_faculty)
                self.academia_departments.append(dep)
                self.academia_research.append(ResearchGroup(
                    entity_id=f"research_{_slug(site.town)}_{_slug(field_name)}",
                    name=f"{field_name} Research Group", department_id=dep.entity_id,
                    field=field_name, problem=prob, funding=5000.0))
        self.timeline.append(LogEntry(
            self.day, "academia_opened",
            f"{site.town} Academia Stage {site.academia_stage}",
            f"opened after {site.duration} days: students {students:.0f} drawn from "
            f"non-labour population, faculty {faculty:.0f} hired from skilled pool, "
            f"capital spent on site ${site.capital_spent:,.0f}",
            site.entity_id, site.town))

    # -- closures / factions / academia --------------------------------------
    def _close_operation(self, op: COperation, reason: str) -> None:
        # BA2 closure exit: remaining finished stock exits
        # named before op deletion -- loss ledger with reason,
        # facility closed, stock zero, identity holds. No free
        # salvage transfer to a warehouse (draw = real sale).
        if not _ba2_off(self):
            _pfid = getattr(op, "producer_facility_id", "") or ""
            _pfac = self.facilities.get(_pfid) if _pfid else None
            if _pfac is None:
                _pfac = self.facilities.get(
                    f"{op.entity_id}:producer:{op.output}")
            if _pfac is not None and _pfac.kind == "producer":
                _pstock = float(_pfac.stock.get(op.output, 0.0))
                if _pstock > 0:
                    _pfac.loss[op.output] = (
                        float(_pfac.loss.get(op.output, 0.0))
                        + _pstock)
                    _pfac.stock[op.output] = 0.0
                _pfac.status = "closed"
                _rows = getattr(
                    self, "producer_closure_rows", None)
                if _rows is None:
                    _rows = self.producer_closure_rows = []
                _rows.append({
                    "day": int(getattr(self, "day", 0)),
                    "town": op.town, "good": op.output,
                    "link": "closure_exit", "qty": _pstock,
                    "price": 0.0, "amount": 0.0,
                    "buyer_id": "", "seller_id": _pfac.owner_id,
                    "seller_op_id": op.entity_id,
                    "facility_id": _pfac.entity_id,
                    "reason": f"closure:{reason}"})
        self._supply_remove(op)
        del self.operations[op.entity_id]
        led = self.ledgers[op.town]
        led.employed_lab = max(0.0, led.employed_lab - op.labourers)
        led.employed_skilled = max(0.0, led.employed_skilled - op.skilled)
        led.displaced_lab += op.labourers
        led.displaced_skilled += op.skilled
        # Salvage half the tool stock to the operation town's
        # NAMED warehouse facility's recycled ledger (tools
        # warehouse lane, re-parenting panel #2 Q3): the facility
        # in entity_id order (same order as draw_from_warehouses),
        # credited up to remaining capacity; the remainder is
        # destroyed (no facility + overflow), timeline-logged.
        # The country pool receives nothing (S0 salvage credit
        # deleted with the pool path).
        salvaged = op.tool_stock * 0.5
        _salv_facs = self.facilities_in_town(op.town, "tools")
        _salv_credited = 0.0
        _salv_fac_id = None
        if _salv_facs:
            _salv_fac = _salv_facs[0]
            _salv_fac_id = _salv_fac.entity_id
            _salv_room = self.warehouse_capacity_remaining(
                _salv_fac, "tools")
            _salv_credited = min(salvaged, _salv_room)
            if _salv_credited > 0:
                _salv_fac.stock["tools"] = (
                    _salv_fac.stock.get("tools", 0.0) + _salv_credited)
                _salv_fac.recycled["tools"] = (
                    _salv_fac.recycled.get("tools", 0.0) + _salv_credited)
        _salv_destroyed = salvaged - _salv_credited
        self.tools_salvaged_warehoused_total += _salv_credited
        self.tools_salvaged_destroyed_total += _salv_destroyed
        displaced = PopulationGroup(
            entity_id=f"pop_displaced_{op.entity_id}",
            name=f"Displaced {op.name}", size=float(op.workforce),
            grievance=0.85, cohesion=0.6,
            tags={"displaced", _slug(op.sector), _slug(op.output)},
            location=op.town, employer_node_id=None,
            parent_ids=[op.entity_id],
            affiliations=[f"resides_in:{op.town}", f"former_employer:{op.entity_id}"],
            resentment=0.5, status="displaced")
        self.displaced.append(displaced)
        self.timeline.append(LogEntry(
            self.day, "closure", op.name,
            reason + f"; {op.workforce:.0f} workers displaced in {op.town}, not deleted; "
            f"{salvaged:.1f} tools salvaged -> warehouse {_salv_fac_id or 'none'}: "
            f"warehoused {_salv_credited:.1f}, destroyed {_salv_destroyed:.1f}",
            op.entity_id, op.town))

    def _allocation_and_closures(self) -> None:
        # ALLOCATION FUSION (Tier A item 4, local to this method):
        # one pass over operations for per-resource demand (in
        # operations order, exactly as _resource_demand summed it)
        # and mine capacities, plus one pass over towns for
        # potentials -- instead of a full operations scan per
        # RESOURCE_PRICES key.  No persistent state.
        # Demand uses a plain += loop, exactly as _resource_demand
        # does; mine capacities are collected as lists and summed
        # with sum(), exactly as _mine_supply does.
        _demand: Dict[str, float] = {}
        _mine_cap_lists: Dict[str, List[float]] = {r: [] for r in MINE_OPERATION_RESOURCES}
        for _op in self.operations.values():
            # Seventh fix-first Q1(a)(ii): demand from BASE (unthrottled)
            # effective capacity -- yesterday's throttle must not feed
            # tomorrow's ratio.
            _cap = _op.base_effective_capacity
            for _item, _qty in _op.inputs.items():
                _demand[_item] = _demand.get(_item, 0.0) + _cap * _qty
            if _op.kind == "mine" and _op.resource in _mine_cap_lists:
                _mine_cap_lists[_op.resource].append(_op.capacity)
        _potentials: Dict[str, float] = {
            r: sum(t.resources.get(r, 0.0) for t in self.towns.values())
            for r in RESOURCE_PRICES}
        ratios: Dict[str, float] = {}
        for resource in RESOURCE_PRICES:
            demand = _demand.get(resource, 0.0)
            if resource in MINE_OPERATION_RESOURCES:
                # Step 3: attached grid towns read cell stocks.
                _mt = [o.town for o in self.operations.values()
                       if o.kind == "mine" and o.resource == resource]
                _cp = self._planet_mine_potential(resource, _mt)
                supply = min(sum(_mine_cap_lists[resource]),
                             _potentials[resource] if _cp is None else _cp)
            else:
                supply = _potentials[resource]
            ratios[resource] = 1.0 if demand <= 0 else min(1.0, supply / demand)
        # FOOD CHAIN (D8 step 11a): once the food layer is active,
        # grain starvation is owned by the food layer (real stocks,
        # 3-day zero-output closure) and the potential-based grain
        # ratio must not close processors that hold grain stocks.
        # The ratio is forced to 1.0 so the allocator never fires
        # on grain; other resources are untouched.
        if getattr(self, "food_layer_active", False):
            ratios["grain"] = 1.0
        for op in list(self.operations.values()):
            direct = [r for r in op.inputs if r in RESOURCE_PRICES]
            if not direct:
                continue
            ratio = min(ratios[r] for r in direct)
            # TC14 seventh fix-first Q1(a)(ii) (register 4145-4160):
            # throttle production by the input ratio (scale by ratio
            # when < 1.0); close only when the ratio is exactly 0
            # sustained STARVED_DAYS_TO_CLOSE days. The throttle set
            # here applies to the market phase today and to
            # tomorrow's pool add (the pool add runs before this
            # method in step(), so today's add uses yesterday's
            # throttle -- a one-day lag, by construction).
            op.throttle_factor = ratio if ratio < 1.0 else 1.0
            if ratio < 1.0:
                _tlog = getattr(self, "_throttle_log", None)
                if _tlog is None:
                    _tlog = self._throttle_log = []
                _binding = min(direct, key=lambda r: ratios[r])
                _tlog.append({
                    "day": self.day, "op_id": op.entity_id,
                    "output": op.output, "town": op.town,
                    "resource": _binding, "ratio": ratio,
                    "throttle_factor": op.throttle_factor,
                    "base_effcap": op.base_effective_capacity,
                    "throttled_effcap": op.effective_capacity,
                })
            if ratio == 0.0:
                op.starved_days += 1
                if op.starved_days >= STARVED_DAYS_TO_CLOSE:
                    self._close_operation(
                        op, f"input-starved: allocation {ratio:.2f} == 0 "
                            f"for {STARVED_DAYS_TO_CLOSE} days")
            else:
                op.starved_days = 0

    def _check_factions(self) -> None:
        groups: Dict[Tuple[str, str], float] = {}
        for e in self.operations.values():
            groups[(e.sector, e.town)] = groups.get((e.sector, e.town), 0.0) + e.workforce
        existing = {(f.sector, f.town, f.cause) for f in self.factions}
        for (sector, town), workforce in sorted(groups.items()):
            if workforce < 150.0:
                continue
            grievance = self.town_grievance(town)
            sector_goods = [o for o, (_, _, s) in TRANSFORMS.items() if s == sector]
            unmet_share = 0.0
            for g in sector_goods:
                if g in NEEDS:
                    d = self.final_demand(town, g)
                    if d:
                        unmet_share = max(unmet_share, max(0.0, d - self.local_supply(town, g)) / d)
            cause = "Shortage" if unmet_share > 0.4 else "Wage Pressure"
            influence = round(grievance * min(1.0, workforce / 400.0), 4)
            if influence < 0.15:
                continue
            key = (sector, town, cause)
            if key in existing:
                continue
            share = round(workforce / max(1.0, self.ledgers[town].labour_pool), 4)
            name = f"{sector} — {town} — {cause}"
            eid = f"faction_{_slug(sector)}_{_slug(town)}_{_slug(cause)}"
            demands = (["Secure supply of scarce goods"] if cause == "Shortage"
                      else ["Raise wages", "Improve working conditions"])
            self.factions.append(CFaction(
                entity_id=eid, name=name, sector=sector, town=town, cause=cause,
                constituency_size=workforce, share=share, influence=influence,
                demands=demands, formed_day=self.day))
            self.timeline.append(LogEntry(
                self.day, "faction", name,
                f"constituency {workforce:.0f} {sector} workers in {town} "
                f"(share {share:.2f} of labour pool), grievance {grievance:.2f}, "
                f"influence {influence:.2f}; demands: {', '.join(demands)}",
                eid, town))

    def _apply_academia_start(self) -> None:
        """Apply the academia-start hook once, on the first step.

        Only runs when academia_start_stage > 0, the hook has not
        applied yet, and no academia stage is already live (a fresh
        world always starts at stage 0). With the default stage 0
        this method returns immediately and changes nothing.

        The initialisation mirrors _open_academia_site, minus the
        site itself: no site is built, no construction labour is
        released, no capital is spent, and no site duration elapses.
        Students are drawn from the town's non-labour population
        (capped by it) and faculty are recruited from the skilled
        pool, exactly as site completion does; for stage 4 the
        university id and departments come from the current
        research problems (General Studies if none). Stage 1 is
        informal tutoring, so it sets town only, with 0 students
        and 0 faculty, as _advance_academia does for stage 1.
        EmergentGenerationWorld AcademiaState is untouched.
        The timeline entry says "start overlay" so the vault never
        mistakes this for a completed site.
        """
        stage = getattr(self, "academia_start_stage", 0)
        if stage == 0 or getattr(self, "_academia_start_applied", False):
            return
        if self.academia_stage != 0:
            return
        largest = max(self.towns.values(), key=lambda t: t.population)
        town = largest.name
        if stage == 1:
            students, faculty = 0.0, 0.0
        else:
            students, faculty, _cworkers, _duration = ACADEMIA_SITE[stage]
            led = self.ledgers[town]
            if led.non_labour_population < students:
                students = led.non_labour_population
            led.students += students
            recruited = self._recruit(town, faculty, 1.0, "faculty")
            if recruited is None:
                # Faculty shortfall: open with fewer faculty, logged
                # in _open_academia_site's terms (same fallback).
                faculty = max(0.0, led.free_skilled)
                if faculty > 0:
                    self._recruit(town, faculty, 1.0, "faculty")
        self.academia_stage = stage
        self.academia_stage_age = 0
        self.academia_town = town
        self.academia_students = students
        self.academia_faculty = faculty
        if stage == 4:
            # Departments from current research problems.
            problems = self.research_problems()
            fields: Dict[str, str] = {}
            for prob in problems:
                fields[PROBLEM_FIELDS.get(prob, _title(prob))] = prob
            if not fields:
                fields["General Studies"] = "knowledge"
            self.academia_university_id = f"uni_{_slug(town)}"
            per_student = students / max(1, len(fields))
            per_faculty = faculty / max(1, len(fields))
            self.academia_departments = []
            self.academia_research = []
            for field_name, prob in sorted(fields.items()):
                dep = Department(
                    entity_id=f"dept_{_slug(town)}_{_slug(field_name)}",
                    name=f"{field_name} Department", field=field_name, problem=prob,
                    university_id=self.academia_university_id,
                    students=per_student, faculty=per_faculty)
                self.academia_departments.append(dep)
                self.academia_research.append(ResearchGroup(
                    entity_id=f"research_{_slug(town)}_{_slug(field_name)}",
                    name=f"{field_name} Research Group", department_id=dep.entity_id,
                    field=field_name, problem=prob, funding=5000.0))
        self.timeline.append(LogEntry(
            self.day, "academia", f"{town} Academia Stage {stage} (start overlay)",
            f"academia start overlay: stage {stage} initialised on day 1 "
            f"without a site (students {students:.0f}, faculty {faculty:.0f}); "
            f"no site built, no capital spent, earlier stages skipped as an "
            f"overlay consequence, not an emergent completion",
            f"academia_start_{stage}", town))
        self._academia_start_applied = True

    def _advance_academia(self) -> None:
        """Stage 1 tutoring is informal; stages 2-4 require a site."""
        self.academia_stage_age += 1
        largest = max(self.towns.values(), key=lambda t: t.population)
        if self.academia_stage == 0:
            th = ACADEMIA_THRESHOLDS[1]
            if (len(self.operations) >= th["enterprises"]
                    and self.total_workforce() >= th["workforce"]
                    and self._sponsor_paid_total() >= th["wealth"]):
                self.academia_stage, self.academia_stage_age = 1, 0
                self.academia_town = largest.name
                self.timeline.append(LogEntry(
                    self.day, "academia", f"{largest.name} Tutoring Groups",
                    f"stage 1 tutoring (informal, no site): enterprises "
                    f"{len(self.operations)} >= {th['enterprises']}, workforce "
                    f"{self.total_workforce():.0f} >= {th['workforce']}, sponsor funding ${self._sponsor_paid_total():,.0f} >= ${th['wealth']:,.0f}",
                    "academia_stage1", largest.name))
        elif self.academia_stage in (1, 2, 3):
            nxt = self.academia_stage + 1
            th = ACADEMIA_THRESHOLDS[nxt]
            # Construction-world: do NOT gate on capital level here.
            # Capital is spent on construction, so a capital-level
            # gate would block schools precisely when building is
            # under way.  Gate on stage age (plus skilled demand /
            # research problems for college / university).
            ready = self.academia_stage_age >= th["stage_age"]
            if nxt == 3:
                ready = ready and self._skilled_demand() >= th["skilled_demand"]
            if nxt == 4:
                ready = ready and len(self.research_problems()) >= th["problems"]
            if not ready:
                return
            # No duplicate academia permit/site pending.
            if any(s.kind == "academia" for s in self.sites.values()):
                return
            if self._pending_kind("academia") >= 1:
                return
            students, faculty, cworkers, _duration = ACADEMIA_SITE[nxt]
            # Permit first: construction workers are recruited only
            # on approval, in _process_permits, not at application.
            self._apply_for_permit(
                largest.name, "academia", {}, 0.0, 0.0, "Academia", {},
                students, cworkers, "academia", "",
                f"academia stage {nxt} threshold met",
                academia_stage=nxt, students=students, faculty=faculty)

    def _graduates_and_research(self) -> None:
        if self.academia_stage != 4:
            return
        students = self.academia_students
        grads = max(5.0, students / 30.0)
        skilled = self._skilled_demand()
        to_skilled = min(grads, skilled) if skilled > 0 else 0.0
        remaining = grads - to_skilled
        to_study = remaining * 0.5
        to_unemployed = remaining - to_study
        self.graduates_total += grads
        self.graduates_skilled_placed += to_skilled
        # Skilled graduates expand the skilled pool of the university town.
        self.ledgers[self.academia_town].graduates_skilled_pool += to_skilled
        for dest, n in (("skilled_workforce", to_skilled),
                        ("further_study", to_study),
                        ("unemployed", to_unemployed)):
            self.graduate_destinations[dest] = self.graduate_destinations.get(dest, 0.0) + n
        for rg in self.academia_research:
            rg.age += 1
            rg.output += rg.funding / 1000.0 * RESEARCH_RATE
            if (not rg.applied and rg.age >= RESEARCH_LAG
                    and rg.output >= RESEARCH_APPLY_AT):
                if rg.field == "Engineering":
                    rg.applied = True
                    for e in self.operations.values():
                        if e.output == "tools":
                            e.productivity_factor *= TOOLS_PRODUCTIVITY_BOOST
                    self.timeline.append(LogEntry(
                        self.day, "research", rg.name,
                        f"funded research applied after {RESEARCH_LAG}-day lag: "
                        f"tools productivity x{TOOLS_PRODUCTIVITY_BOOST} (output {rg.output:.1f})",
                        rg.entity_id, self.academia_town))
                elif rg.age >= RESEARCH_FUNDING_FALL_AGE and rg.funding_consequence is None:
                    rg.funding *= 0.9
                    rg.funding_consequence = (
                        f"funding fell 10% to ${rg.funding:,.0f} after {rg.age} days "
                        f"without an applied effect")
                    self.timeline.append(LogEntry(
                        self.day, "research", rg.name, rg.funding_consequence,
                        rg.entity_id, self.academia_town))

    # -- one day ---------------------------------------------------------------
    def _tc1_day_record(self) -> Dict[str, float]:
        """Per-day TC1 tool-chain record for the current day.

        Keys: worn (tools worn by operations), pool_drawn (tools
        drawn from the pool for replenishment), produced (tools
        added to the pool by the production loop), warehouse_drawn
        (tools drawn from the town's warehouses for replenishment,
        tools warehouse lane panel #2 Q1 -- the post-fix op
        replenishment path; pool_drawn stays the pre-fix-control
        path only). Created lazily; old checkpoints lack tools_day,
        so every reader uses getattr defaults.
        """
        rec = self.tools_day.get(self.day)
        if rec is None:
            rec = self.tools_day[self.day] = {
                "worn": 0.0, "pool_drawn": 0.0, "produced": 0.0,
                "warehouse_drawn": 0.0,
                # Per-town splits for the §2.1 ToolsChain.csv
                # (one row per town per day): the wear loop and
                # the production loop both know the operation's
                # town; a pool draw is attributed to the drawing
                # operation's town.
                "worn_by_town": {}, "pool_drawn_by_town": {},
                "produced_by_town": {},
                "warehouse_drawn_by_town": {}}
        return rec

    _TC1_SEED_GOODS = ("lumber", "metal", "tools", "housing_material")

    def tc1_seeding_totals(self) -> Dict[str, float]:
        """TC1 defect-fix diagnostics (N1/N3): cumulative seeded and
        capacity-unseeded quantities per good, plus shadow value at
        MAT_PRICES. Keys: seeded_<good>, unseeded_capacity_<good>,
        seeded_value, unseeded_value. Diagnostics only; never feeds
        any rule or total. Created lazily; old checkpoints lack the
        counters."""
        totals: Dict[str, float] = {}
        seeded = getattr(self, "_tc1_seeded_day", {}) or {}
        uncap = getattr(self, "_tc1_unseeded_capacity_day", {}) or {}
        for good in self._TC1_SEED_GOODS:
            totals["seeded_" + good] = sum(
                float(v) for (_d, _t, g), v in seeded.items()
                if g == good)
            totals["unseeded_capacity_" + good] = sum(
                float(v) for (_d, _t, g), v in uncap.items()
                if g == good)
        totals["seeded_value"] = sum(
            totals["seeded_" + g] * MAT_PRICES[g]
            for g in self._TC1_SEED_GOODS)
        totals["unseeded_value"] = sum(
            totals["unseeded_capacity_" + g] * MAT_PRICES[g]
            for g in self._TC1_SEED_GOODS)
        return totals

    def mine_waiver_totals(self) -> Dict[str, float]:
        """Mine-formation lane diagnostics (N1, re-rule Q1/Q2):
        cumulative waived quantities per good, keyed waived_<good>.
        The waived qty IS the debit (C1); never folded into
        seeded_<good>. Diagnostics only; never feeds any rule or
        total. Created lazily; old checkpoints lack the counter."""
        waived = getattr(self, "_mine_waived_day", {}) or {}
        totals: Dict[str, float] = {}
        for good in ("lumber", "metal", "tools"):
            totals["waived_" + good] = sum(
                float(v) for (_d, _t, g), v in waived.items()
                if g == good)
        return totals

    def step(self) -> None:
        # Materials-pool replacement: legacy migration hook, pre
        # day increment (post-load, outer world attached).
        self._migrate_legacy_state()
        self.day += 1
        # Grid A reservation point: day-start, before op tool
        # replenishment (first warehouse draw of the cw day).
        self._grid_maint_reserve_day()
        # Production scaling, step 0: fold yesterday's published food
        # actuals into the grain-stock estimate (one-day lag, same lag
        # as the population refresh) and reset today's water-block
        # counters before the formation phase. Read-only state only.
        self._update_grain_stock_estimate()
        self._t16_record_grain_draw()
        self._water_blocks_today = {}
        self._energy_blocks_today = {}
        # Academia-start hook runs before _advance_academia so day 1
        # already uses real start state (and so _advance_academia
        # cannot spuriously fire stage 1 tutoring on day 1 first).
        # With the default stage 0 this is a no-op. Stage age is 0
        # at hook time and becomes 1 after _advance_academia below.
        self._apply_academia_start()
        for op in self.operations.values():
            op.age += 1
            # Training ramp for newly opened operations.
            if op.training_factor < 1.0:
                op.training_factor = min(1.0, op.training_factor + TRAINING_STEP)
            # Tool wear and replenishment, from the operation
            # town's country's pool (S0).
            if op.tool_required > 0:
                wear = op.capacity * TOOL_WEAR_PER_CAP
                op.tool_stock = max(0.0, op.tool_stock - wear)
                self.tools_worn_total += wear
                _trec = self._tc1_day_record()
                _trec["worn"] += wear
                _trec["worn_by_town"][op.town] = (
                    _trec["worn_by_town"].get(op.town, 0.0) + wear)
                if op.tool_stock < op.tool_required:
                    deficit = op.tool_required - op.tool_stock
                    # TC1: post-fix the pool draw is DELETED.
                    # Tools warehouse lane (re-parenting panel #2,
                    # register 4489-4496, Q1(b)): replenishment
                    # routes through the town's warehouses -- the
                    # op draws its deficit from warehouse stock.
                    # The op's SPONSOR pays the warehouse owner
                    # clearing + 0.25 fee at settlement (market.py
                    # _settle_warehouse_sales); the op pays
                    # nothing, its company cash untouched. The
                    # market op-deficit demand item is DELETED with
                    # the pool path (market.py:1903-1922); the
                    # warehouse buys to cover the town's op
                    # deficits (market.py warehouse branch).
                    # Unfilled deficit persists and is retried
                    # daily; no new defer machinery. The pre-fix
                    # control's pool draw died with the capital
                    # pool (the control cannot reproduce pool
                    # behaviour after deletion). An op with no
                    # sponsor assigned (test-constructed) draws on
                    # its town government.
                    _op_country = self._country_of_town(op.town)
                    _drawn = self.draw_from_warehouses(
                        op.town, "tools", deficit,
                        op.sponsor_kind or "government",
                        op.sponsor_id or f"town_{op.town.lower()}")
                    if _drawn > 0:
                        op.tool_stock += _drawn
                        self.tools_replenished_total += _drawn
                        _trec = self._tc1_day_record()
                        _trec["warehouse_drawn"] += _drawn
                        _trec["warehouse_drawn_by_town"][op.town] = (
                            _trec["warehouse_drawn_by_town"].get(
                                op.town, 0.0) + _drawn)
        # Material / tool production: NO S0 pool add survives
        # on this tree. Lumber / metal / housing_material sell on
        # the market (the warehouses buy them there; the sites
        # buy them from the warehouses). Tools are excluded the
        # same way -- the S0 add died with the capital pool (the
        # pre-fix control cannot reproduce pool behaviour after
        # deletion), so tools_produced_total stays 0.0 and the
        # day record's "produced" stays 0.0.
        # Transform-16020: feed the input stock from today's
        # production, then draw transform inputs from it (same
        # day, before grid allocation).
        self._t16_feed_and_draw_inputs()
        # Materials-pool replacement: market-absent warehouse
        # seeding is DELETED. No clearing/price/recipient/capital
        # debit exists without a market, so market-absent
        # warehouses stay empty and sites stall honestly; stock
        # creation without a sale is refused.
        # Grid: maintenance first (existing infrastructure before new
        # construction), then generation/allocation for today.
        self._grid_maintenance()
        self._grid_allocate()
        self._allocation_and_closures()
        self._advance_sites()
        # Supply cache is fresh from here: tool wear, training,
        # and grid power factors for existing operations are
        # all set above, and formation below updates it
        # incrementally via _open_site.
        self._rebuild_supply()
        # STEP 3 GE-1 MINE DECREMENT (Phase 1b pilot writer — the
        # ONE live decrement site for seam/forest stocks). Fires
        # only when planet stocks AND the grid are attached to
        # this world; every unattached run is behavior-identical
        # (no-op). Each mine operation decrements its town's
        # cell stock by its capped, grade-scaled output for the
        # day (Q-PR-8 throttle-primary); below the grade floor
        # output is 0 and the starvation is starve-recorded,
        # never silent. Unknown deposits extract nothing.
        self._decrement_planet_stocks()
        # FORMATION PHASE (Tier A item 4): build the phase-scoped
        # index, run the formation loops, discard it -- in a
        # finally so it can never leak into _process_permits or
        # the next day, whatever happens inside the loops.
        # Mines first (supply must exist before dependents), then energy,
        # then intermediates, then finals.
        # Step 6 (R6-11): shift the formation-gate snapshot so
        # the loops below read prior-day state only. Unattached
        # worlds skip this; their gates pass regardless.
        _gates = getattr(self, "formation_gates", None)
        if _gates is not None:
            # S6-X1 blocker 4: sync towns created after gate
            # construction before the D-1 shift, so later cw
            # towns are gated from their second day. Sync
            # adds only, never deletes or rewrites attachments.
            # Duck-typed: a gates object without sync_towns
            # (test stubs) simply skips the sync.
            _sync = getattr(_gates, "sync_towns", None)
            if _sync is not None:
                _sync(self.towns)
            _gates.begin_day(self.day)
        self._build_formation_ctx()
        try:
            for town in sorted(self.towns):
                for resource in ("iron_ore", "coal", "timber"):
                    self.try_form_mine(town, resource)
            # FOOD CHAIN: farm formation ONLY when the food layer is
            # active (FoodChainWorld sets food_layer_active at init).
            # Ungated, farms would form in every plain chain -- towns
            # have food operations and grain potential there too --
            # shifting ops, capital, and RNG in worlds that never
            # asked for a food chain (regression caught by the full
            # suite: market tax/road, safety-net, and wiring bank
            # tests all failed until this gate was added).
            if getattr(self, "food_layer_active", False):
                for town in sorted(self.towns):
                    self.try_form_farm(town)
            for town in sorted(self.towns):
                self.try_form_generator(town)
            for src in sorted(self.towns):
                for dst in sorted(self.towns):
                    self.try_form_line(src, dst)
            for town in sorted(self.towns):
                self.try_form_distributor(town)
            for town in sorted(self.towns):
                for output in ("metal", "lumber"):
                    self.try_form_site(town, output, "intermediate demand from downstream enterprises")
            for town in sorted(self.towns):
                for good in FINAL_GOODS:
                    self.try_form_site(town, good, "population need minus local supply")
        finally:
            self._formation_ctx = None
        # Production scaling, step 2: water-capacity writer, after
        # the formation phase it responds to (never same-day).
        self._expand_water_supply()
        self._check_factions()
        # Operating margins accrue to each operation's
        # registry Company cash (margin already nets wage; amount
        # unchanged: booked + the day's recorded draw cost).
        # Generator/distributor operations are excluded: they have
        # their own company cash (wholesale/retail), counted in
        # _grid_allocate, not here. The capital pool's
        # the pool credit is gone; a bare ConstructionWorld with
        # no registry skips the credit (no company to credit;
        # the food_earned_booked_total counter below still counts
        # the booking). The margin the pool used to retain
        # (margin_on_sold) now accrues to the producing company
        # -- it was created by this booking, same amount,
        # destination changed; money is conserved, none created
        # and none destroyed (the washout in _merge_day pays the
        # margin out again through the margin leg).
        # FOOD CHAIN (D8 step 11a): grain/food operations earn on
        # yesterday's ACTUAL output once the food layer publishes
        # it (food_actual_prev), not on capacity -- a processor
        # that produced nothing earns nothing.  Without a food
        # layer (no published actuals) the booking is exactly the
        # old capacity x margin, including day 1 of a food run
        # (before the first publish).
        actual_prev = getattr(self, "food_actual_prev", None) or {}
        _reg = getattr(self, "company_registry", None)
        for e in self.operations.values():
            if e.kind in ("generator", "distributor"):
                continue
            if e.output in ("grain", "food") and e.entity_id in actual_prev:
                booked = float(actual_prev[e.entity_id]) * e.margin
            else:
                booked = e.capacity * e.margin
            # The counter covers grain/food bookings only (the
            # food layer validates it); other operations'
            # capacity bookings are not food earnings.
            if e.output in ("grain", "food"):
                self.food_earned_booked_total += booked
            # Transform-16020 Q1(b) earn gross-up: the margin
            # booking above is untouched (and the food counter
            # with it); the day's recorded draw cost is added so
            # the input-cost money the split will pay to suppliers
            # exists in capital. The draw cost is the recorded
            # draw (effective_capacity basis, stock-capped), which
            # is what _merge_day pays out, so the input cost flows
            # through capital exactly and capital retains only
            # margin_on_sold, as today. (Panel formula
            # capacity x (margin + input cost) is the uncapped
            # no-derating case; capacity != effective_capacity
            # measured 642214 vs 444274 seed A, and metal/lumber
            # draws are stock-capped, so the recorded draw is the
            # funded amount.)
            _t16_day = self._t16_draw_day().get(self.day, {})
            _t16_ent = _t16_day.get("draws", {}).get(e.entity_id, {})
            _t16_draw_cost = float(_t16_ent.get("cost_total", 0.0))
            # Capital-pool replacement: the booking lands on the
            # op's registry Company cash (amount unchanged).
            if _ba4_off(self):
                if _reg is not None:
                    _comp = _reg.company_for_source(e.entity_id)
                    if _comp is not None:
                        _comp.cash += booked + _t16_draw_cost
            # BA4 (6447 P1/P2/P4): booking mint abolished.
            # Buyer already pays sold margin inside sale price;
            # unsold/capacity/yesterday margin zero cash.
            # booked/food counter diagnostic only, no credit.
            # Draw cost paid operator->supplier in companies.
        self._advance_academia()
        self._graduates_and_research()
        self._process_permits()
        # Authority trust mean-reverts toward 0.60 (+0.02/day):
        # denials lower trust temporarily, they do not permanently
        # lock a town out of all future permits.
        for auth in self.authorities.values():
            if auth.trust < 0.60:
                auth.trust = min(0.60, auth.trust + 0.02)
        # Displaced-group lifecycle (parent-supply build): a group
        # standing in cw.displaced HARDENS (grievance held, resentment
        # and cohesion grow -- see harden_day in population_groups.py)
        # instead of decaying, because its cause -- joblessness
        # without rehire -- persists. After 10 standing days a
        # closure group (0.85 / 0.50 / 0.60) reaches the UNCHANGED
        # try_form_insurgent minima and can form; a fresh closure
        # group cannot. Anything else in this list (dissolved, or
        # size 0 -- neither occurs from _close_operation) decays.
        # Sizes and ledger counters are untouched here: rehire is
        # tracked in the counters, town grievance reads sizes only,
        # so this change moves no existing vault figure except
        # war-layer outcomes.
        for g in self.displaced:
            if (g.status == "displaced" and not g.dissolved
                    and g.size > 0):
                g.harden_day()
            else:
                g.decay_day()
        # Applicant resentment is long-lived: decays x0.98/day, grievance x0.90.
        for key in list(self.applicant_grievance):
            gr, res = self.applicant_grievance[key]
            self.applicant_grievance[key] = (gr * 0.90, res * 0.98)
        # TC14 eighth fix-first Q4(ii): pool-tracking release, last
        # in the day so it sees every construction hire (permits
        # above). Other subsystems hire after this step; the headroom
        # in _POOL_SHED_HEADROOM absorbs them.
        self._shed_over_pool()

    def run(self, days: int) -> "ConstructionWorld":
        for _ in range(days):
            self.step()
        return self

    # -- validation --------------------------------------------------------------
    def validate(self) -> ValidationReport:
        checks: List[str] = []
        gaps: List[str] = []
        for op in self.operations.values():
            for item in op.inputs:
                sup = op.suppliers.get(item)
                if not sup:
                    gaps.append(f"{op.entity_id}: no supplier for {item}")
            if op.output in NEEDS:
                if self.final_demand(op.town, op.output) <= 0:
                    gaps.append(f"{op.entity_id}: final good {op.output} has no town market")
            elif op.kind not in ("mine", "energy", "generator", "distributor") and op.output not in ("academia",):
                buyers = [e for e in self.operations.values() if op.output in e.inputs]
                # Sites under construction also count: a lumber works
                # whose furniture/housing site is being built is not
                # an orphan, it is awaiting its buyer.
                site_buyers = [st for st in self.sites.values()
                               if st.output in TRANSFORMS and op.output in TRANSFORMS[st.output][0]]
                if not buyers and not site_buyers and op.output not in NEEDS:
                    gaps.append(f"{op.entity_id}: intermediate {op.output} has no downstream buyer")
            if op.tool_required < 0:
                gaps.append(f"{op.entity_id}: negative tool requirement")
        for town, led in self.ledgers.items():
            employed = led.employed_lab + led.employed_skilled
            construction = led.construction_lab + led.construction_skilled
            if employed + construction > led.labour_pool + 1e-9:
                gaps.append(f"{town}: employed+construction {employed + construction:.0f} exceeds labour pool {led.labour_pool:.0f}")
            if led.students > max(0.0, led.population - led.labour_pool) + 1e-9:
                gaps.append(f"{town}: students exceed non-labour population")
            # Grid shortfall is a recorded sim outcome (grievance,
            # power factor), not a validation failure: a town can be
            # short of grid power while generators/lines are built.
            grid = self.grid_state.get(town, {})
            if grid:
                checks.append(f"{town}: grid demand {grid.get('demand', 0.0):.0f}, "
                              f"delivered {grid.get('delivered', 0.0):.0f}, "
                              f"shortfall {grid.get('shortfall', 0.0):.0f}")
        dest_sum = sum(self.graduate_destinations.values())
        if abs(dest_sum - self.graduates_total) > 1e-6 and self.graduates_total > 0:
            gaps.append(f"graduates: destinations sum {dest_sum:.0f} != total {self.graduates_total:.0f}")
        for fac in self.factions:
            if fac.constituency_size <= 0 or fac.share <= 0:
                gaps.append(f"faction {fac.entity_id}: empty constituency")
        for site in self.sites.values():
            if site.capital_cost < 0:
                gaps.append(f"site {site.entity_id}: negative capital cost")
        checks.append(f"operations: {len(self.operations)}")
        checks.append(f"sites pending: {len(self.sites)}")
        checks.append(f"factions: {len(self.factions)}")
        checks.append(f"academia stage: {self.academia_stage}")
        checks.append(f"graduates: {self.graduates_total:.0f} with destinations {self.graduate_destinations}")
        # Capital-pool replacement: the decision record is
        # the capital ledger. Summary line (replaces the old
        # pool-balance print) + the E3 reconciliation: every
        # payment row's sponsor debit equals its amount, every
        # live site carries a sponsor + a "found" row, and the
        # per-site payment sum equals the site's capital_spent
        # (minus any pre-replacement baseline) to 1e-6.
        _rows = getattr(self, "sponsor_decisions", None) or []
        checks.append(
            f"sponsor funding: ${self._sponsor_paid_total():,.0f} paid "
            f"({len(_rows)} decisions)")
        _pay_kinds = SPONSOR_PAYMENT_KINDS
        for _r in _rows:
            if _r.decision_kind == "found":
                if abs(_r.sponsor_cash_before - _r.sponsor_cash_after) > 1e-6:
                    gaps.append(
                        f"sponsor decision day {_r.day} site {_r.site_id}: "
                        f"found row debited "
                        f"${_r.sponsor_cash_before - _r.sponsor_cash_after:,.2f}")
            elif _r.decision_kind == "residual":
                if abs((_r.sponsor_cash_after - _r.sponsor_cash_before)
                       - _r.amount) > 1e-6:
                    gaps.append(
                        f"sponsor decision day {_r.day} country {_r.country_id}: "
                        f"residual row credited "
                        f"${_r.sponsor_cash_after - _r.sponsor_cash_before:,.2f} "
                        f"!= ${_r.amount:,.2f}")
            elif _r.decision_kind in _pay_kinds:
                if abs((_r.sponsor_cash_before - _r.sponsor_cash_after)
                       - _r.amount) > 1e-6:
                    gaps.append(
                        f"sponsor decision day {_r.day} site {_r.site_id}: "
                        f"sponsor debit "
                        f"${_r.sponsor_cash_before - _r.sponsor_cash_after:,.2f} "
                        f"!= payment ${_r.amount:,.2f}")
        # Sponsor lane (6202-6204): the total derives its
        # tolerance from its rows (sponsor_total_check). This
        # correction is unconditional, not under the market's
        # _sponsor_off flag -- it's a validator form fix, and
        # keeping a known-false flat tolerance alive behind a
        # switch would make the off control fail for a reason
        # that has nothing to do with the mechanism. The parent
        # gap is reproduced in a fixture instead. Bound and
        # actual gap are published so a proof can file both
        # without recomputing them differently.
        _debits, _payments, _gap, _tol = sponsor_total_check(_rows)
        self._sponsor_total_validation = {
            "rows": sum(1 for _r in _rows
                        if _r.decision_kind in _pay_kinds),
            "debits": _debits, "payments": _payments,
            "gap": _gap, "tolerance": _tol}
        if abs(_gap) > _tol:
            gaps.append(
                f"sponsor decisions: total debits ${_debits:,.2f} "
                f"!= total payments ${_payments:,.2f} "
                f"(gap {_gap:.3e} > derived tolerance {_tol:.3e})")
        _paid_by_site: Dict[str, float] = {}
        for _r in _rows:
            if _r.decision_kind == "daily" and _r.site_id:
                _paid_by_site[_r.site_id] = (
                    _paid_by_site.get(_r.site_id, 0.0) + _r.amount)
        _found_sites = {_r.site_id for _r in _rows
                        if _r.decision_kind == "found" and _r.site_id}
        _baseline = getattr(self, "_site_spent_baseline", None) or {}
        for _s in self.sites.values():
            if (not _s.sponsor_id
                    or _s.sponsor_kind not in ("company", "government")):
                gaps.append(f"site {_s.entity_id}: unattributed (no sponsor)")
            if _s.entity_id not in _found_sites:
                gaps.append(f"site {_s.entity_id}: no sponsor 'found' row")
            _paid = _paid_by_site.get(_s.entity_id, 0.0)
            _expect = _s.capital_spent - _baseline.get(_s.entity_id, 0.0)
            if abs(_paid - _expect) > 1e-6:
                gaps.append(
                    f"site {_s.entity_id}: sponsor payments ${_paid:,.2f} "
                    f"!= capital spent ${_expect:,.2f}")
        _closed = getattr(self, "_site_spent_closed", None) or {}
        for _sid, _spent in _closed.items():
            _paid = _paid_by_site.get(_sid, 0.0)
            _expect = _spent - _baseline.get(_sid, 0.0)
            if abs(_paid - _expect) > 1e-6:
                gaps.append(
                    f"site {_sid} (opened): sponsor payments ${_paid:,.2f} "
                    f"!= capital spent ${_expect:,.2f}")
        # PERMITS INDEX SELF-CHECK (validate only, never step):
        # recompute every indexed count from the full list and
        # report, never silently repair, any divergence.
        _idx_town: Dict[str, int] = {}
        _idx_tok: Dict[Tuple[str, str, str], int] = {}
        _idx_tk: Dict[Tuple[str, str], int] = {}
        _idx_kind: Dict[str, int] = {}
        _idx_trk: Dict[Tuple[str, str, str], int] = {}
        _idx_line: Dict[Tuple[str, str], int] = {}
        for _a in self.permits:
            if _a.status in ("pending", "delayed"):
                _idx_town[_a.town] = _idx_town.get(_a.town, 0) + 1
                _idx_tok[(_a.town, _a.output, _a.kind)] = _idx_tok.get((_a.town, _a.output, _a.kind), 0) + 1
                _idx_tk[(_a.town, _a.kind)] = _idx_tk.get((_a.town, _a.kind), 0) + 1
                _idx_kind[_a.kind] = _idx_kind.get(_a.kind, 0) + 1
                _idx_trk[(_a.town, _a.resource, _a.kind)] = _idx_trk.get((_a.town, _a.resource, _a.kind), 0) + 1
                if _a.kind == "power_line":
                    _idx_line[(_a.source_town, _a.dest_town)] = _idx_line.get((_a.source_town, _a.dest_town), 0) + 1
        _strip = lambda d: {k: v for k, v in d.items() if v != 0}
        _indexed = (
            _strip(getattr(self, "_permit_pending_town", {})),
            _strip(getattr(self, "_permit_pending_town_output_kind", {})),
            _strip(getattr(self, "_permit_pending_town_kind", {})),
            _strip(getattr(self, "_permit_pending_kind", {})),
            _strip(getattr(self, "_permit_pending_town_resource_kind", {})),
            _strip(getattr(self, "_permit_pending_line", {})),
        )
        _recomputed = (_idx_town, _idx_tok, _idx_tk, _idx_kind, _idx_trk, _idx_line)
        if _indexed != _recomputed:
            gaps.append("permits index diverged from full-scan recomputation")
        if set(getattr(self, "_permit_by_id", {}).keys()) != {a.entity_id for a in self.permits}:
            gaps.append("permits by-id index diverged from permits list")
        checks.append(f"permits index: {len(self.permits)} permits, pending {sum(_idx_town.values())}")
        # FORMATION INDEX SELF-CHECK (validate only, never step):
        # the phase-scoped index must not survive the formation
        # phase; a non-None value here means it leaked.
        if getattr(self, "_formation_ctx", None) is not None:
            gaps.append("formation index leaked outside formation phase")
        # TC1 §2.2: post-fix, no tool replenishment may draw on the
        # pool (replenishment routes through the market). The
        # per-day pool-draw record is single-sourced with the §2.1
        # vault figures. Under the pre-fix control the old pool
        # draw is expected, so the alarm is off there.
        if not getattr(self, "_tc1_pre_fix_control", False):
            _bad_days = [d for d, r in
                         getattr(self, "tools_day", {}).items()
                         if float(r.get("pool_drawn", 0.0)) > 1e-9]
            if _bad_days:
                gaps.append(
                    f"TC1: pool tool draw on days "
                    f"{sorted(_bad_days)[:5]}"
                    f"{'...' if len(_bad_days) > 5 else ''} "
                    f"(post-fix replenishment must route via market)")
        return ValidationReport(passed=len(gaps) == 0, checks=checks, gaps=gaps)
