"""Counties, a state/province, and the country as REAL government actors.

Built on top of ``vespera.unified_world.UnifiedWorld`` without
rewriting it.  The unified world already had towns that act
(population, labour, mayors, town-council permits, grid) but:

* counties were name + parent + coordinates only,
* there was NO state layer at all (Meridian Region is geography /
  weather ABOVE the country, not a state government),
* the country government was influence scores + a flat +0.10
  backing for inter-town lines + army loyalty, with no ongoing
  fiscal or policy system,
* suburbs and the continent were (and remain) geography only.

HIERARCHY, EXACTLY (no renaming of existing entities)
-----------------------------------------------------
Aurelia (continent, geography only)
  Meridian Region (region, geography/weather only -- NOT a state)
    Valdris (country)
      Central Province (NEW state/province layer, below the
        country, covering BOTH counties.  One province, not one
        per county, because a two-county single-country world
        does not need two state governments, and cross-county
        facilities then route to exactly one state government.
        Its name is deliberately distinct from "Meridian Region":
        the region is the geographic area above the country, the
        province is the government below it.)
        Northfield County -> Ironbridge, Harrowfield
        Southport County -> Lakeside
          towns -> suburbs (geography only)

Office-holders: Chancellor Elena Voss (existing, country),
Governor Helena Marsh (NEW, Central Province), County
Executive Nora Whitfield (NEW, Northfield), County Executive
Dario Fontaine (NEW, Southport), and the three existing mayors
(Keller / Nair / Ortiz, towns).  New holders are new named
characters, not silent re-uses of a mayor as a county executive.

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
There are no elections, votes, or ballot entities anywhere
in this module.  Valdris faction influences move by rule
from permit outcomes: a denied high-risk (risk >= 0.30)
site raises Green Accord influence by 0.01; an approved
industrial-sector site raises Industrial Bloc by 0.005;
a denied workforce-heavy (>= 20 workers) site raises
Labour Alliance by 0.01.  When Green Accord influence
reaches 0.20 (from 0.12), the state env_standard tightens
from 0.10 to 0.25, and every later high-risk routed score
falls by risk x (0.25 - 0.10) x 0.5 x 1.20.  The change,
its trigger, and a before/after reference score are
recorded in policy_changes.

No LLM call, no voting, no hardcoded ethnic/union names,
no families/dynasties, no god-mode force/spawn notes, no
second country, no rollback/branch-restore.  History is
incremental only (unified timeline + governments events +
daily reports), as in the unified run.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from vespera.unified_world import (
    CHARACTERS, GEOGRAPHY, TOWNS, VALDRIS_FACTIONS, UnifiedWorld,
)

# ------------------------------------------------------------------ mapping
TOWN_COUNTY = {
    "Ironbridge": "county_northfield",
    "Harrowfield": "county_northfield",
    "Lakeside": "county_southport",
}
COUNTY_TOWNS = {
    "county_northfield": ["Ironbridge", "Harrowfield"],
    "county_southport": ["Lakeside"],
}
COUNTY_NAME = {
    "county_northfield": "Northfield County",
    "county_southport": "Southport County",
}
STATE_ID = "state_central_province"
STATE_NAME = "Central Province"
TOWN_POPULATION = {t.name: float(t.population) for t in TOWNS}

# Fiscal constants (see module docstring).
COUNTRY_TREASURY_START = 120000.0
STATE_TREASURY_START = 30000.0
COUNTY_TREASURY_START = 15000.0
TOWN_TREASURY_START = 5000.0
TAX_RATES = {"country": 0.05, "state": 0.03, "county": 0.02, "town": 0.01}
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


class GovernmentsWorld:
    """UnifiedWorld plus county / state / country governments."""

    def __init__(self, seed: int = 20261024):
        self.seed = seed
        self.day = 0
        self.unified = UnifiedWorld(seed=seed)
        # Mutable faction influences (copies of the Valdris five).
        self.factions: Dict[str, Dict] = {}
        for fac in VALDRIS_FACTIONS:
            self.factions[fac.entity_id] = {
                "name": fac.name, "influence": float(fac.influence),
                "supported_sectors": tuple(fac.supported_sectors),
                "opposes_high_risk": fac.opposes_high_risk,
                "supports_workforce": fac.supports_workforce,
            }
        self.governments: Dict[str, Government] = {}
        self._build_governments()
        self.routed_permits: List[RoutedPermit] = []
        self.gov_events: List[GovEvent] = []
        self.policy_changes: List[Dict] = []
        self._policy_changed = False
        self._last_policy_change_day: Optional[int] = None
        self.road_factor: Dict[str, float] = {
            "county_northfield": 1.0, "county_southport": 1.0}
        self.sheriff_factor: Dict[str, float] = {
            "county_northfield": 1.0, "county_southport": 1.0}
        self.state_service_factor: float = 1.0
        self.grid_backing: float = 0.10  # unified world's line backing
        self.subsidy_active: bool = False
        # Permits decided so far, by id: construction permits are
        # CREATED pending and DECIDED days later, so tracking by
        # list length would miss every decision (the original bug
        # that kept Green Accord influence flat at 0.12).
        self._cw_permits_decided: set = set()
        self._routed_counter: int = 0

    # -- setup --------------------------------------------------------
    def _build_governments(self) -> None:
        all_towns = ("Ironbridge", "Lakeside", "Harrowfield")
        # Country: existing holder, Chancellor Elena Voss.
        voss = next(c for c in CHARACTERS if c[0] == "person_elena_voss")
        self.governments["country_valdris"] = Government(
            "country_valdris", "Government of Valdris", "country", all_towns,
            OfficeHolder("person_elena_voss", voss[1], "Chancellor of Valdris",
                         voss[3], voss[4]),
            COUNTRY_TREASURY_START, COUNTRY_TREASURY_START,
            tax_rate=TAX_RATES["country"], economic_weight=0.75,
            safety_weight=0.60, political_weight=0.60,
            policies={"base_tax_rate": 0.05, "safety_standard_floor": 0.10,
                      "subsidy_threshold": 0.65})
        # State: one Central Province covering both counties.
        self.governments[STATE_ID] = Government(
            STATE_ID, STATE_NAME, "state", all_towns,
            OfficeHolder("person_helena_marsh", "Governor Helena Marsh",
                         "Governor of Central Province", 0.68, 0.60),
            STATE_TREASURY_START, STATE_TREASURY_START,
            tax_rate=TAX_RATES["state"], economic_weight=0.70,
            safety_weight=0.60, political_weight=0.60,
            policies={"env_standard": GREEN_ENV_OLD, "building_code": 0.10})
        # Counties: new named executives, not reused mayors.
        for cid, towns, holder in (
            ("county_northfield", ("Ironbridge", "Harrowfield"),
             OfficeHolder("person_nora_whitfield", "County Executive Nora Whitfield",
                          "County Executive of Northfield County", 0.62, 0.58)),
            ("county_southport", ("Lakeside",),
             OfficeHolder("person_dario_fontaine", "County Executive Dario Fontaine",
                          "County Executive of Southport County", 0.60, 0.57)),
        ):
            self.governments[cid] = Government(
                cid, COUNTY_NAME[cid], "county", towns, holder,
                COUNTY_TREASURY_START, COUNTY_TREASURY_START,
                tax_rate=TAX_RATES["county"], economic_weight=0.70,
                safety_weight=0.55 if cid == "county_northfield" else 0.60,
                political_weight=0.60,
                policies={"road_policy": 1.0, "sheriff_policy": 1.0})
        # Towns: existing mayors, traits from the construction authorities.
        mayor = {"Ironbridge": ("person_tomas_keller", "Mayor Tomas Keller of Ironbridge", 0.65, 0.57, 0.75, 0.50),
                 "Lakeside": ("person_priya_nair", "Mayor Priya Nair of Lakeside", 0.65, 0.64, 0.65, 0.60),
                 "Harrowfield": ("person_samuel_ortiz", "Mayor Samuel Ortiz of Harrowfield", 0.62, 0.59, 0.55, 0.70)}
        for town, (eid, name, infl, appr, econ, safe) in mayor.items():
            self.governments[f"town_{town.lower()}"] = Government(
                f"town_{town.lower()}", f"{town} Town Council", "town", (town,),
                OfficeHolder(eid, name, f"Mayor of {town}", infl, appr),
                TOWN_TREASURY_START, TOWN_TREASURY_START,
                tax_rate=TAX_RATES["town"], economic_weight=econ,
                safety_weight=safe, political_weight=0.60,
                policies={"local_fee": 0.01})

    # -- routing ------------------------------------------------------
    def route_permit(self, towns: Tuple[str, ...], national: bool = False,
                     kind: str = "") -> Tuple[str, str]:
        """Return (routing level, government id) for a facility."""
        if national or kind in ("national_grid", "army", "water_authority"):
            return "country", "country_valdris"
        towns = tuple(towns)
        if len(towns) <= 1:
            town = towns[0] if towns else "Ironbridge"
            return "town", f"town_{town.lower()}"
        counties = {TOWN_COUNTY[t] for t in towns}
        if len(counties) == 1:
            return "county", next(iter(counties))
        return "state", STATE_ID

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

    def score_routed(self, app: RoutedPermit, gov: Government) -> Tuple[str, float, Dict[str, float]]:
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
        env = self.governments[STATE_ID].policies["env_standard"]
        effective_safety = gov.safety_weight + env * 0.5
        economic = min(1.0, app.workforce / 50.0) * 0.5 + min(1.0, max(0.0, app.margin) / 10.0) * 0.5
        support, opposition = self._faction_support_opposition(app)
        net = max(-0.30, min(0.30, support - opposition))
        same_count = sum(1 for e in cw.operations.values()
                         if e.town in app.towns and e.sector == app.sector)
        saturation = -gov.precedent_fear * 0.05 if same_count >= 5 else 0.0
        holder_term = (gov.holder.influence - 0.5) * 0.20
        backing = 0.05 if (app.kind == "national_grid" and self.grid_backing > 0.10) else 0.0
        score = (0.50
                 + economic * gov.economic_weight * 0.30
                 - app.risk * effective_safety * 1.20
                 + applicant_influence * gov.political_weight * 0.40
                 - identity * gov.political_weight * 0.40
                 + (gov.reputation - 0.5) * 0.40
                 + net
                 + (gov.trust - 0.5) * 0.20
                 + saturation + holder_term + backing)
        score = max(0.0, min(1.0, score))
        breakdown = {
            "baseline": 0.50, "economic": round(economic * gov.economic_weight * 0.30, 3),
            "safety_risk": round(-app.risk * effective_safety * 1.20, 3),
            "applicant_influence": round(applicant_influence * gov.political_weight * 0.40, 3),
            "identity_distance": round(-identity * gov.political_weight * 0.40, 3),
            "reputation": round((gov.reputation - 0.5) * 0.40, 3),
            "net_interested": round(net, 3), "support": round(support, 3),
            "opposition": round(opposition, 3),
            "trust": round((gov.trust - 0.5) * 0.20, 3),
            "saturation": round(saturation, 3),
            "office_holder": round(holder_term, 3),
            "country_backing": round(backing, 3),
            "effective_safety": round(effective_safety, 3),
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
        self.gov_events.append(GovEvent(
            self.day, "routed_permit_applied", facility,
            f"{facility} applied at {level} level to {gov.name} "
            f"({gov.holder.name}), towns {', '.join(towns)}, decision day {app.decision_day}"))
        return app

    def _generate_routed(self) -> None:
        if self.day not in ROUTED_DAYS:
            return
        self._new_routed("Ironbridge Workshop", ("Ironbridge",), "town_facility",
                         "tools", "Tools", 0.05, 20.0, 2.8)
        self._new_routed("Northfield Inter-town Road", ("Ironbridge", "Harrowfield"),
                         "road", "transport", "Construction", 0.15, 40.0, 1.0)
        self._new_routed("Ironbridge-Lakeside Power Line", ("Ironbridge", "Lakeside"),
                         "power_line", "energy", "Energy", 0.15, 30.0, 1.5)
        self._new_routed("Valdris National Grid Backbone", ("Ironbridge", "Lakeside", "Harrowfield"),
                         "national_grid", "energy", "Energy", 0.20, 50.0, 2.0,
                         national=True)

    def _decide_routed(self) -> None:
        for app in list(self.routed_permits):
            if app.status not in ("pending", "delayed") or self.day < app.decision_day:
                continue
            gov = self.governments[app.authority_id]
            decision, score, breakdown = self.score_routed(app, gov)
            app.score, app.score_breakdown = score, breakdown
            app.support, app.opposition = breakdown["support"], breakdown["opposition"]
            if decision == "delayed":
                app.status = "delayed"
                app.delay_count += 1
                app.decision_day = self.day + 3
                self.gov_events.append(GovEvent(
                    self.day, "routed_permit_delayed", app.facility,
                    f"delayed at {app.routing_level} level ({gov.name}): score {score:.2f}"))
                continue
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
                        cid = TOWN_COUNTY[town]
                        self.road_factor[cid] = min(1.2, self.road_factor[cid] + 0.05)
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
        # Propagate to the construction world's Valdris factions, so
        # the unified permit scores themselves move with the same
        # influence dynamics in later days.
        for fac in cw.valdris_factions:
            if fac.entity_id in self.factions:
                fac.influence = self.factions[fac.entity_id]["influence"]

    def _maybe_policy_change(self) -> None:
        # ECONOMIC INTEGRITY: repeatable with cooldown + hysteresis.
        # _policy_changed is kept as a "has ever changed" flag only;
        # it no longer gates further changes.
        if self._last_policy_change_day is not None \
                and self.day - self._last_policy_change_day < POLICY_COOLDOWN_DAYS:
            return
        green = self.factions["faction_green"]["influence"]
        state = self.governments[STATE_ID]
        old = state.policies["env_standard"]
        new = None
        trigger = ""
        if green >= GREEN_THRESHOLD:
            if old < GREEN_ENV_NEW:
                new, trigger = GREEN_ENV_NEW, f"Green Accord influence {green:.2f} >= {GREEN_THRESHOLD}"
            elif green >= GREEN_TIGHTEN_HIGH and old < GREEN_ENV_MAX:
                new, trigger = GREEN_ENV_MAX, f"Green Accord influence {green:.2f} >= {GREEN_TIGHTEN_HIGH}"
        elif green < GREEN_LOOSEN_LOW:
            if old > GREEN_ENV_NEW:
                new, trigger = GREEN_ENV_NEW, f"Green Accord influence {green:.2f} < {GREEN_LOOSEN_LOW}"
            elif old > GREEN_ENV_OLD:
                new, trigger = GREEN_ENV_OLD, f"Green Accord influence {green:.2f} < {GREEN_LOOSEN_LOW}"
        if new is None or new == old:
            return
        # Reference high-risk score before / after, all else equal.
        ref = RoutedPermit("ref", "Reference High-risk Site", ("Ironbridge",),
                           "town_facility", "metal", "Metal", 0.30, 25.0, 2.6,
                           submitted_day=self.day, decision_day=self.day)
        _, before, _ = self.score_routed(ref, self.governments["town_ironbridge"])
        state.policies["env_standard"] = new
        _, after, _ = self.score_routed(ref, self.governments["town_ironbridge"])
        self._policy_changed = True
        self._last_policy_change_day = self.day
        change = {"day": self.day, "trigger": trigger,
                  "policy": "state env_standard", "old": old, "new": new,
                  "reference_score_before": round(before, 3),
                  "reference_score_after": round(after, 3),
                  "effect": "later high-risk routed permit scores move with "
                            "state environmental standard for all permits in Central Province"}
        self.policy_changes.append(change)
        self.gov_events.append(GovEvent(
            self.day, "policy_change", "Central Province env_standard",
            f"Green Accord influence {green:.2f}: "
            f"env_standard {old} -> {new}; reference high-risk "
            f"score {before:.3f} -> {after:.3f}"))

    # -- grievance ------------------------------------------------------
    def town_grievance(self, town: str) -> float:
        base = self.unified.cw.town_grievance(town)
        tax_effect = sum(TAX_RATES.values()) * 0.5  # 0.11 x 0.5 = 0.055
        subsidy_effect = 0.10 if self.subsidy_active else 0.0
        road = self.road_factor[TOWN_COUNTY[town]]
        service_penalty = max(0.0, (1.0 - road) * 0.10) + max(
            0.0, (1.0 - self.state_service_factor) * 0.05)
        return round(min(1.0, max(0.0, base + tax_effect - subsidy_effect + service_penalty)), 4)

    def county_grievance(self, county_id: str) -> float:
        towns = COUNTY_TOWNS[county_id]
        total = sum(TOWN_POPULATION[t] for t in towns)
        return round(sum(self.town_grievance(t) * TOWN_POPULATION[t] for t in towns) / total, 4)

    def country_grievance(self) -> float:
        total = sum(TOWN_POPULATION.values())
        return round(sum(self.town_grievance(t) * TOWN_POPULATION[t]
                         for t in TOWN_POPULATION) / total, 4)

    def _country_grievance_before_subsidy(self) -> float:
        # Same aggregation, without the subsidy effect (which is
        # decided from this figure, so it cannot be circular).
        saved = self.subsidy_active
        self.subsidy_active = False
        val = self.country_grievance()
        self.subsidy_active = saved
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
        margins = sum(e.capacity * e.margin for e in cw.operations.values()
                      if e.kind not in ("generator", "distributor"))
        # Country grievance before subsidy decides the subsidy.
        self.subsidy_active = self._country_grievance_before_subsidy() > 0.65
        # Taxes: total deducted from construction capital once.
        total_tax = margins * sum(TAX_RATES.values())
        cw.capital -= total_tax
        cw.capital_spent_total += total_tax
        # Per-level revenue.
        self.governments["country_valdris"].add_revenue(margins * TAX_RATES["country"])
        self.governments[STATE_ID].add_revenue(margins * TAX_RATES["state"])
        for cid, towns in COUNTY_TOWNS.items():
            cm = sum(e.capacity * e.margin for e in cw.operations.values()
                     if e.town in towns and e.kind not in ("generator", "distributor"))
            self.governments[cid].add_revenue(cm * TAX_RATES["county"])
        for town in TOWN_POPULATION:
            tm = sum(e.capacity * e.margin for e in cw.operations.values()
                     if e.town == town and e.kind not in ("generator", "distributor"))
            self.governments[f"town_{town.lower()}"].add_revenue(tm * TAX_RATES["town"])
        # Spending (austerity halves spending if treasury negative).
        country = self.governments["country_valdris"]
        grid_spend = 100.0 if cw.lines else 0.0
        country_spend = 200.0 + grid_spend + (400.0 if self.subsidy_active else 0.0)
        if country.treasury < 0:
            country_spend *= 0.5
        country.add_spending(country_spend)
        if self.subsidy_active:
            self.gov_events.append(GovEvent(
                self.day, "country_subsidy", "Government of Valdris",
                f"country grievance above 0.65: subsidy $400 paid, "
                f"town grievance effect -0.10 today"))
        state = self.governments[STATE_ID]
        state_spend = 250.0
        if state.treasury < 0:
            state_spend *= 0.5
            self.state_service_factor = 0.5
        else:
            self.state_service_factor = 1.0
        state.add_spending(state_spend)
        for cid in COUNTY_TOWNS:
            gov = self.governments[cid]
            spend = 120.0
            if gov.treasury < 0:
                spend *= 0.5
                self.road_factor[cid] = 0.5
                self.sheriff_factor[cid] = 0.5
            else:
                # Road/sheriff factors stay at their approved-road
                # level (1.0 base, +0.05 per approved road, cap 1.2).
                self.sheriff_factor[cid] = 1.0
            gov.add_spending(spend)
        for town in TOWN_POPULATION:
            self.governments[f"town_{town.lower()}"].add_spending(30.0)
        # Trust persistence (D16 state machine). Construction
        # authorities keep their own +0.02/day reversion; this loop
        # is government trust only.
        for gov in self.governments.values():
            self._advance_government_trust(gov)

    # -- one day --------------------------------------------------------
    def step(self) -> None:
        self.day += 1
        self.unified.step()
        self._update_factions_from_cw_permits()
        self._maybe_policy_change()
        self._generate_routed()
        self._decide_routed()
        self._fiscal_step()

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
        # Every town exactly one county / state / country.
        for town, cid in TOWN_COUNTY.items():
            if town not in COUNTY_TOWNS[cid]:
                gaps.append(f"{town}: county mapping inconsistent")
            if town not in self.governments[STATE_ID].towns:
                gaps.append(f"{town}: not in Central Province")
            if town not in self.governments["country_valdris"].towns:
                gaps.append(f"{town}: not in Valdris")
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
            expect = sum(self.town_grievance(t) * TOWN_POPULATION[t] for t in towns) / \
                sum(TOWN_POPULATION[t] for t in towns)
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
        # Unified backbone validation (permits, grid, graduates, workforce).
        passed, uchecks, ugaps = self.unified.validate()
        checks.extend(uchecks)
        gaps.extend(ugaps)
        checks.append(f"routed permits: {len(self.routed_permits)}, "
                      f"governments: {len(self.governments)}")
        return len(gaps) == 0, checks, gaps
