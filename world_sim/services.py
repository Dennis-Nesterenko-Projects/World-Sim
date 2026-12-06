"""Emergent service businesses for World-Sim.

Services are NOT stocked goods, and they are NOT a predetermined
list of business types imported from a census.  The census/NAICS
data used here is only a reference checklist (see
CENSUS_AUDIT in this module and the vault's Census_Audit.md):
20 two-digit NAICS sectors, and service-relevant three-digit
subsectors, used to audit which human/enterprise needs are
missing.  The six-digit NAICS list (~1,012 industries) is
deliberately NOT imported, and no business forms because it
is on a list.

What is added are SERVICE NEEDS (primitives): a demand that
a population, an enterprise, or a government has, that can
only be met by a service delivered the same day it is
produced.  A service business forms only when unmet service
demand in its town exceeds a documented threshold, plus
labour, premises (permit + construction, via the existing
construction/permit system), and capital/funding are
available.  Names are generated from service + town + cause,
never from a preset list of restaurant / library / accountant
names.  A service business can shrink or close when demand
falls, with staff released to the town labour pool.

SERVICE vs GOODS (the rules that differ, documented):
* No inventory.  A service produced today cannot be sold
  tomorrow as stock.  Unmet demand today is lost sales
  (and a satisfaction/grievance effect), it does not
  accumulate as a stock or a backlog.
* Capacity = staff x service rate per worker per day,
  scaled by quality and by the town grid power factor
  (0.5 + 0.5 x power_factor, so a power shortfall slows
  services, as it slows goods enterprises, but does not
  stop them outright).
* Price (market services) moves with demand vs capacity:
  price = base x clamp(0.8 + 0.4 x demand / capacity,
  0.7, 1.6), times a quality factor (0.9 + 0.2 x quality).
  Public services charge the user $0; their cost is paid
  by the funding government (town government for a library).
* Reputation/quality: a business starts with quality from
  how well its hired skill mix matches its need's target
  skill mix, then drifts up (+0.01/day) when it delivers
  at least 80% of its capacity, down (-0.01/day) when it
  delivers under 50%, clamped to [0.50, 1.00].  Demand in a
  town is allocated among businesses of the same need in
  proportion to capacity x quality, so quality moves
  demand, and price moves with quality too.
* Goods inputs, only where a service genuinely consumes a
  good: a restaurant meal consumes food (0.5 food-units
  per meal, limited by food-enterprise capacity in town),
  a clinic visit consumes medicine (0.3 per visit, limited
  by medicine-enterprise capacity in town), a repair job
  consumes metal (0.1 per job, drawn from the country
  materials stock).  Other services consume no good; their
  inputs are labour + premises + power, exactly as the
  task requires.  If the good is short, delivered service
  falls by that factor, it is not invented.
* Funding: market service revenue goes to the business
  itself (its own cash account: revenue minus wages
  ($2/worker/day) minus governments tax, 11% total split
  country 5% / state 3% / county 2% / town 1%, via
  Government.add_revenue, so budgets still reconcile).
  It does NOT go into construction capital: adding
  service revenue (tens of thousands of dollars of
  population spending) to the construction capital pool
  would inflate that pool several-fold and break the
  backbone, as an early version of this layer did
  (construction capital $320,951 vs $60,508 in the
  institutions run, with only 1 construction operation).
  Premises cost is the exception: a new business's
  premises are funded from construction capital (market)
  or from the funding town government (public), as an
  investment, exactly as institution premises are.
  Public service cost (wages + $25/day overhead) is paid
  by the funding town government via add_spending, so
  the budget effect is real and the user price is $0.
  This is a documented simplification: service
  businesses have a single cash account each, not
  individual owners or shareholders, and household
  savings are still not modelled separately.
* Formation gate (learned from that same early version):
  a service business may only apply for a permit when
  its town already has at least 5 operating construction
  enterprises.  Without that gate, 18 service businesses
  applied on day 1, consumed the finite seed materials
  stock for shopfront premises before any lumber/metal/
  housing producer had opened, and the construction
  backbone stalled with 1 operation.  The gate is the
  same idea as the bank's >=5 operations threshold: a
  service economy presupposes a goods economy.  Only
  one new service permit per town per day is allowed,
  for the same reason: premises must not shock the
  materials stock.
* Labour competition: service staff are hired from the
  town labour pool (ledgers, 70/30 split adjusted to the
  need's target skill mix, hired only up to the free pool),
  so service hiring reduces the free pool available to
  goods enterprises and construction in the same town,
  and staff are released back to the pool on closure.

BLOCKED CENSUS CATEGORIES (audited, not built):
bail bonds and other legal/financial services that need
courts, bail, and prisons (NAICS 52, 92 subsectors) are
blocked as a distinct service; courts and bail now exist
(courts.py, bail_prison.py; bondsmen form), so the
original "courts/bail do not exist yet" reason is stale
and the category needs re-audit. Insurance (524) is
blocked as a distinct service; a loss-history model now
exists (insurance.py records loss events), so the
original "no loss-history model" reason is stale and
the category needs re-audit. Hospitals as inpatient
services (622) are blocked as a distinct service because
health is modelled here only as clinic visits + medicine
goods, not as inpatient care. Real-estate brokerage
(531) is blocked as a distinct service; a housing market
now exists (housing.py own/rent/mortgage market; F5
shared town housing stock), so the original "no housing
market" reason is stale and the category needs re-audit.
Those categories are logged in CENSUS_AUDIT, not created
as businesses with no customers or no underlying system.

NO ROLLBACK, no LLM call, no voting, no hardcoded ethnic /
union names, no families/dynasties, no god-mode notes, no
second country.  History is incremental only, via the
backbone's daily reports and timeline.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from world_sim.country_registry import FIRST_ENTRY
from world_sim.governments import TAX_RATES, TOWN_COUNTY
from world_sim.institutions import InstitutionsWorld
from world_sim.wage_service import published_blended_wage as _wage_for

# REGISTRY (D8 step 10): views onto the first entry entry, not literals.
TOWNS = FIRST_ENTRY.towns
TOWN_POPULATION = FIRST_ENTRY.town_population

TAX_TOTAL = sum(TAX_RATES.values())  # 0.11

# ------------------------------------------------------------------
# Census / NAICS reference (checklist only, 2- and 3-digit level).
# Source: U.S. Census Bureau, 2022 NAICS Manual, 20 sectors and
# 96 three-digit subsectors, 1,012 six-digit industries in total
# (structure table).  The two-digit titles below were verified
# against the Census 2022 sector list in a web search on
# 2026-10-24; the three-digit titles are the standard NAICS
# three-digit structure for the service-relevant sectors.
# Six-digit codes are NOT listed and NOT imported.
# ------------------------------------------------------------------
NAICS_2DIGIT = [
    ("11", "Agriculture, Forestry, Fishing and Hunting"),
    ("21", "Mining, Quarrying, and Oil and Gas Extraction"),
    ("22", "Utilities"),
    ("23", "Construction"),
    ("31-33", "Manufacturing"),
    ("42", "Wholesale Trade"),
    ("44-45", "Retail Trade"),
    ("48-49", "Transportation and Warehousing"),
    ("51", "Information"),
    ("52", "Finance and Insurance"),
    ("53", "Real Estate and Rental and Leasing"),
    ("54", "Professional, Scientific, and Technical Services"),
    ("55", "Management of Companies and Enterprises"),
    ("56", "Administrative and Support and Waste Management and Remediation Services"),
    ("61", "Educational Services"),
    ("62", "Health Care and Social Assistance"),
    ("71", "Arts, Entertainment, and Recreation"),
    ("72", "Accommodation and Food Services"),
    ("81", "Other Services (except Public Administration)"),
    ("92", "Public Administration"),
]

NAICS_3DIGIT_SERVICE = [
    ("441", "Motor Vehicle and Parts Dealers"),
    ("444", "Building Material and Garden Equipment and Supplies Dealers"),
    ("445", "Food and Beverage Retailers"),
    ("446", "Health and Personal Care Retailers"),
    ("448", "Clothing, Clothing Accessories, Shoe, and Jewelry Retailers"),
    ("451", "Sporting Goods, Hobby, Musical Instrument, Book, and Miscellaneous Retailers"),
    ("452", "General Merchandise Retailers"),
    ("453", "Miscellaneous Store Retailers"),
    ("454", "Nonstore Retailers"),
    ("481", "Air Transportation"),
    ("482", "Rail Transportation"),
    ("483", "Water Transportation"),
    ("484", "Truck Transportation"),
    ("485", "Transit and Ground Passenger Transportation"),
    ("488", "Support Activities for Transportation"),
    ("492", "Couriers and Messengers"),
    ("493", "Warehousing and Storage"),
    ("511", "Publishing Industries"),
    ("512", "Motion Picture and Sound Recording Industries"),
    ("515", "Broadcasting"),
    ("517", "Telecommunications"),
    ("518", "Computing Infrastructure Providers, Data Processing, Web Hosting"),
    ("519", "Other Information Services"),
    ("522", "Credit Intermediation and Related Activities"),
    ("523", "Securities, Commodity Contracts, and Other Financial Investments"),
    ("524", "Insurance Carriers and Related Activities"),
    ("531", "Real Estate"),
    ("532", "Rental and Leasing Services"),
    ("541", "Professional, Scientific, and Technical Services"),
    ("561", "Administrative and Support Services"),
    ("562", "Waste Management and Remediation Services"),
    ("611", "Educational Services"),
    ("621", "Ambulatory Health Care Services"),
    ("622", "Hospitals"),
    ("623", "Nursing and Residential Care Facilities"),
    ("624", "Social Assistance"),
    ("711", "Performing Arts, Spectator Sports, and Related Industries"),
    ("712", "Museums, Historical Sites, and Similar Institutions"),
    ("713", "Amusement, Gambling, and Recreation Industries"),
    ("721", "Accommodation"),
    ("722", "Food Services and Drinking Places"),
    ("811", "Repair and Maintenance"),
    ("812", "Personal and Laundry Services"),
    ("813", "Religious, Grantmaking, Civic, Professional, and Similar Organizations"),
    ("814", "Private Households"),
    ("921", "Executive, Legislative, and Other General Government Support"),
    ("922", "Justice, Public Order, and Safety Activities"),
    ("923", "Administration of Human Resource Programs"),
    ("924", "Administration of Environmental Quality Programs"),
    ("925", "Administration of Housing Programs, Urban Planning, and Community Development"),
    ("926", "Administration of Economic Programs"),
    ("928", "National Security and International Affairs"),
]

# Audit: NAICS sector -> what this milestone does with it.
# "added_need" means a service need below was added because
# this sector's need exists in the backbone; "blocked" means
# it was checked and deliberately NOT added, with the reason.
CENSUS_AUDIT = [
    ("44-45 Retail Trade", "partially covered by goods store + retail-adjacent services; differentiated store kinds are not separate service businesses yet, because the goods store already sells stocked goods and a retail service need would duplicate it"),
    ("48-49 Transportation and Warehousing", "blocked: no transport company system yet (transport is an abstract cost/capacity in the supply chain and a road factor in governments); a transport service business would have no vehicle/driver system to attach to"),
    ("51 Information", "blocked: no media/telecom system yet; information demand is not modelled as a per-capita service need in this milestone"),
    ("52 Finance and Insurance", "banks/credit already built as emergent institutions in the previous milestone; insurance (524) blocked as a distinct service: a loss-history model now exists (insurance.py records loss events), so the old no-loss-history reason is stale, re-audit owed; bail bonds blocked as a distinct service: courts and bail now exist (courts.py, bail_prison.py), so the old no-courts/bail reason is stale, re-audit owed"),
    ("53 Real Estate and Rental and Leasing", "blocked as a distinct service: a housing market now exists (housing.py own/rent/mortgage market; F5 shared town housing stock), so the old no-housing-market reason is stale, re-audit owed"),
    ("54 Professional, Scientific, and Technical Services", "added_need: professional_services (accounting/bookkeeping for enterprises)"),
    ("56 Administrative and Support Services", "added_need: repair_services (811 is in 81, but repair is grouped here in practice) and personal_care via 812"),
    ("61 Educational Services", "academia already built (schools/university); added_need: library (public, 519/712-adjacent, funded by town government)"),
    ("62 Health Care and Social Assistance", "added_need: health_services (clinic visits, 621 ambulatory care); hospitals (622) blocked as a distinct service: inpatient care is not modelled, only clinic visits + medicine goods"),
    ("71 Arts, Entertainment, and Recreation", "added_need: entertainment_leisure (711/713)"),
    ("72 Accommodation and Food Services", "added_need: meals_out (722 food services); accommodation (721) blocked as a distinct service: no traveller/visitor population modelled yet"),
    ("81 Other Services", "added_need: personal_care (812) and repair_services (811)"),
    ("92 Public Administration", "governments already built at town/county/state/country; library is the new public service in this milestone, funded by town government"),
    ("11/21/22/23/31-33/42/55", "goods sectors, already covered by the emergent goods/construction/grid systems; not service needs, so not added here"),
]




def generated_service_name(service_label: str, town: str, cause: str) -> str:
    """Generated service-business name: service -- town -- cause."""
    return f"{service_label} — {town} — {cause}"


def service_price(base_price: float, demand: float, capacity: float,
                  quality: float) -> float:
    """Market price moves with demand vs capacity, and with quality.

    price = base x clamp(0.8 + 0.4 x demand/capacity, 0.7, 1.6)
            x (0.9 + 0.2 x quality).  With no capacity yet the
    price is at the top of the range, so the first entrant
    faces a high price and a clear unmet-demand signal.
    """
    if capacity <= 0:
        ratio_price = 1.6
    else:
        ratio_price = min(1.6, max(0.7, 0.8 + 0.4 * demand / capacity))
    return round(base_price * ratio_price * (0.9 + 0.2 * quality), 2)


@dataclass
class ServiceNeed:
    key: str
    label: str
    customer: str  # "population" | "enterprises" | "population+enterprises" | "government"
    per_capita: float = 0.0      # units per person per day (population needs)
    per_enterprise: float = 0.0  # units per operating enterprise per day
    base_price: float = 0.0
    rate_per_worker: float = 10.0  # service units per worker per day
    skilled_share: float = 0.5
    funding: str = "market"  # "market" | "public"
    threshold: float = 20.0  # unmet units/day that triggers formation
    goods_input: Optional[str] = None  # goods output it consumes, or None
    goods_per_unit: float = 0.0
    cause: str = "Unmet Demand"
    premises_days: int = 3
    premises_materials: Dict[str, float] = field(
        default_factory=lambda: {"lumber": 6.0, "metal": 3.0,
                                 "housing_material": 6.0})
    # A service premises is a shopfront / clinic / hall, not a
    # factory: small materials, so a service is not blocked
    # for weeks by the same housing stock that factories need.
    premises_cost: float = 200.0  # shopfront fit-out, not a factory build


SERVICE_NEEDS: Dict[str, ServiceNeed] = {
    "meals_out": ServiceNeed(
        "meals_out", "Meals", "population", per_capita=0.02, base_price=8.0,
        rate_per_worker=20.0, skilled_share=0.30, funding="market",
        threshold=25.0, goods_input="food", goods_per_unit=0.5,
        cause="Meal Shortage", premises_days=3, premises_cost=200.0),
    "personal_care": ServiceNeed(
        "personal_care", "Personal Care", "population", per_capita=0.008,
        base_price=12.0, rate_per_worker=8.0, skilled_share=0.40,
        funding="market", threshold=15.0, cause="Care Shortage",
        premises_days=3, premises_cost=200.0),
    "professional_services": ServiceNeed(
        "professional_services", "Professional Services", "enterprises",
        per_enterprise=0.25, base_price=25.0, rate_per_worker=4.0,
        skilled_share=0.85, funding="market", threshold=5.0,
        cause="Bookkeeping Shortage", premises_days=3, premises_cost=200.0),
    "health_services": ServiceNeed(
        "health_services", "Health Services", "population", per_capita=0.005,
        base_price=20.0, rate_per_worker=6.0, skilled_share=0.70,
        funding="market", threshold=10.0, goods_input="medicine",
        goods_per_unit=0.3, cause="Clinic Shortage", premises_days=4,
        premises_cost=200.0),
    "entertainment_leisure": ServiceNeed(
        "entertainment_leisure", "Entertainment", "population",
        per_capita=0.01, base_price=6.0, rate_per_worker=15.0,
        skilled_share=0.30, funding="market", threshold=20.0,
        cause="Leisure Shortage", premises_days=3, premises_cost=200.0),
    "repair_services": ServiceNeed(
        "repair_services", "Repair Services", "population+enterprises",
        per_capita=0.004, per_enterprise=0.15, base_price=18.0,
        rate_per_worker=5.0, skilled_share=0.60, funding="market",
        threshold=10.0, goods_input="metal", goods_per_unit=0.1,
        cause="Repair Shortage", premises_days=3, premises_cost=200.0),
    "library": ServiceNeed(
        "library", "Library", "population", per_capita=0.02, base_price=0.0,
        rate_per_worker=30.0, skilled_share=0.70, funding="public",
        threshold=25.0, cause="Reading Shortage", premises_days=4,
        premises_cost=300.0),
}


@dataclass
class ServiceBusiness:
    entity_id: str
    need: str
    name: str
    town: str
    status: str = "building"  # building | operating | closed
    permit_day: int = 0
    permit_app_id: Optional[str] = None
    formed_day: Optional[int] = None
    staff: float = 0.0
    staff_lab: float = 0.0
    staff_skilled: float = 0.0
    planned_staff: float = 0.0
    quality: float = 0.85
    price_last: float = 0.0
    delivered_total: float = 0.0
    delivered_today: float = 0.0
    revenue_total: float = 0.0
    cost_total: float = 0.0
    cash: float = 0.0  # business cash: revenue - wages - tax
    low_days: int = 0
    premises_days_remaining: int = 0
    premises_total_days: int = 0
    premises_materials_total: Dict[str, float] = field(default_factory=dict)
    premises_materials_done: Dict[str, float] = field(default_factory=dict)
    premises_cost: float = 0.0
    premises_stalled_days: int = 0
    funding: str = "market"
    # No inventory field, deliberately: a service produced today
    # cannot be sold tomorrow as stock.  See module docstring.


@dataclass
class ServiceEvent:
    day: int
    kind: str
    name: str
    reason: str


class ServicesWorld:
    """InstitutionsWorld plus emergent service businesses."""

    def __init__(self, seed: int = 20261024, countries=None):
        self.seed = seed
        self.day = 0
        self.inst = InstitutionsWorld(seed=seed, countries=countries)
        self.businesses: List[ServiceBusiness] = []
        self.events: List[ServiceEvent] = []
        self.blocked: List[str] = []
        self.first_unmet_day: Dict[Tuple[str, str], int] = {}
        self.last_stats: Dict[Tuple[str, str], Dict] = {}
        self.cumulative: Dict[Tuple[str, str], Dict] = {}
        self.service_grievance: Dict[str, float] = {t: 0.0 for t in TOWNS}
        self._counter = 0
        self._pending: Dict[str, ServiceBusiness] = {}  # app_id -> business
        self._denied_until: Dict[Tuple[str, str], int] = {}

    # -- helpers ------------------------------------------------------
    @property
    def gov(self):
        return self.inst.gov

    @property
    def uw(self):
        return self.inst.uw

    @property
    def cw(self):
        return self.inst.cw

    def _next_id(self) -> str:
        self._counter += 1
        return f"svc_{self._counter:03d}"

    def _hire_staff(self, town: str, staff: float, skilled_share: float) -> Tuple[float, float]:
        led = self.cw.ledgers[town]
        want_sk = staff * skilled_share
        want_lab = staff * (1.0 - skilled_share)
        sk = min(want_sk, led.free_skilled)
        lab = min(want_lab, led.free_lab)
        led.employed_skilled += sk
        led.employed_lab += lab
        return lab, sk

    def _release_staff(self, town: str, lab: float, sk: float) -> None:
        led = self.cw.ledgers[town]
        led.employed_lab = max(0.0, led.employed_lab - lab)
        led.employed_skilled = max(0.0, led.employed_skilled - sk)

    def _demand(self, town: str, need: ServiceNeed) -> float:
        pop = TOWN_POPULATION[town]
        ops = sum(1 for e in self.cw.operations.values() if e.town == town)
        d = 0.0
        if "population" in need.customer:
            d += pop * need.per_capita
        if "enterprises" in need.customer:
            d += ops * need.per_enterprise
        # HOOK (companies/utilities layer): yesterday's sewage
        # shortfall raises health-service demand today (untreated
        # sewage -> more clinic visits).  Absent the hook the
        # multiplier is 1.0 and demand is exactly the original.
        # HOOK (food layer, P2 wiring): yesterday's hunger share
        # raises health-service demand today, multiplicatively
        # with the sewage multiplier. The food layer publishes
        # cw.food_hunger_share_prev; absent the hook the factor
        # is 1.0 and demand is exactly the original. Factor 0.20
        # is food_chain.py HUNGER_HEALTH_FACTOR, kept as a
        # literal here to avoid a services/food import cycle.
        if need.key == "health_services":
            mult = getattr(self, "health_demand_multiplier", {}).get(town, 1.0)
            d *= mult
            hunger_share = getattr(
                self.cw, "food_hunger_share_prev", {}).get(town, 0.0)
            d *= 1.0 + 0.20 * hunger_share
        # HOOK (families/budgets layer): household income constrains
        # service demand.  The budgets layer sets
        # income_factor_by_town each day from spendable wealth per
        # capita (family cash + deposits + pop-pool cash, against
        # the day-1 baseline); absent the hook the factor is 1.0
        # and demand is exactly the original, so all earlier runs
        # and tests are unchanged.
        d *= getattr(self, "income_factor_by_town", {}).get(town, 1.0)
        # HOOK (transport layer): visitors raise service demand
        # in the destination town.  The transport layer sets
        # visitor_factor_by_town each day from yesterday's
        # arrivals (1 + min(0.20, arrivals * 0.005)); absent the
        # hook the factor is 1.0 and demand is exactly the
        # original, so all earlier runs and tests are unchanged.
        d *= getattr(self, "visitor_factor_by_town", {}).get(town, 1.0)
        # HOOK (demographics layer): the elderly share moves
        # health-service demand.  The demographics layer sets
        # demographic_health_factor_by_town each day from the
        # previous day's cohorts (1 + 2.0 * (elderly share -
        # 0.14), clamped [0.80, 1.50]); absent the hook the
        # factor is 1.0 and demand is exactly the original,
        # so all earlier runs and tests are unchanged.
        if need.key == "health_services":
            d *= getattr(self, "demographic_health_factor_by_town",
                         {}).get(town, 1.0)
        return d

    def _power_factor(self, town: str) -> float:
        pf = self.cw.grid_state.get(town, {}).get("power_factor", 1.0)
        return 0.5 + 0.5 * max(0.0, min(1.0, pf))

    def _effective_capacity(self, biz: ServiceBusiness) -> float:
        need = SERVICE_NEEDS[biz.need]
        return biz.staff * need.rate_per_worker * biz.quality * self._power_factor(biz.town)

    def _businesses(self, town: str, need_key: str, status: str = "operating") -> List[ServiceBusiness]:
        return [b for b in self.businesses
                if b.town == town and b.need == need_key and b.status == status]

    # -- formation ------------------------------------------------------
    def _maybe_form(self, town: str, need_key: str, unmet: float) -> Optional[ServiceBusiness]:
        """Create a permit application only if unmet demand
        exceeds the need's threshold.  Returns the pending
        business, or None.  Testable in isolation: unmet=0
        never forms, unmet above threshold (with no pending
        or building business for that town/need) does."""
        need = SERVICE_NEEDS[need_key]
        if unmet <= need.threshold:
            return None
        if self.day < self._denied_until.get((town, need_key), 0):
            return None
        # Formation gate: a service economy presupposes a
        # goods economy in the same town (see module docstring).
        ops_in_town = sum(1 for e in self.cw.operations.values() if e.town == town)
        if ops_in_town < 5:
            self.blocked.append(
                f"day {self.day} service {need_key} {town}: not formed: "
                f"operating enterprises {ops_in_town} < 5")
            return None
        if any(b.town == town and b.need == need_key and b.status in ("building",)
               for b in self.businesses):
            return None
        if any(b.town == town and b.need == need_key and b.permit_app_id in self._pending
               for b in self.businesses):
            return None
        # A second business for the same town/need only when
        # unmet is very large and fewer than 2 already operate.
        operating = self._businesses(town, need_key)
        if operating and not (unmet > 2 * need.threshold and len(operating) < 2):
            return None
        planned_capacity = min(unmet, 200.0)
        planned_staff = max(3.0, math.ceil(planned_capacity / need.rate_per_worker))
        planned_staff = min(planned_staff, 20.0)
        name = generated_service_name(need.label, town, need.cause)
        biz = ServiceBusiness(
            entity_id=self._next_id(), need=need_key, name=name, town=town,
            status="building", permit_day=self.day, planned_staff=planned_staff,
            premises_total_days=need.premises_days,
            premises_days_remaining=need.premises_days,
            premises_materials_total=dict(need.premises_materials),
            premises_materials_done={k: 0.0 for k in need.premises_materials},
            premises_cost=need.premises_cost, funding=need.funding)
        # Permit via the governments routed-permit machinery,
        # town level, exactly as institutions charters do.
        app = self.gov._new_routed(
            name, (town,), "town_facility", need_key, "Services", 0.05,
            planned_staff, max(0.5, need.base_price * 0.2))
        biz.permit_app_id = app.entity_id
        self.businesses.append(biz)
        self._pending[app.entity_id] = biz
        self.events.append(ServiceEvent(
            self.day, "service_permit_applied", name,
            f"service permit applied at town level to {app.authority_name}: "
            f"unmet {need_key} demand {unmet:.0f}/day in {town} exceeds "
            f"threshold {need.threshold:.0f}; planned staff {planned_staff:.0f}; "
            f"decision day {app.decision_day}; demand was first unmet "
            f"day {self.first_unmet_day.get((town, need_key), self.day)}"))
        return biz

    def _process_permits(self) -> None:
        for app_id, biz in list(self._pending.items()):
            app = next((a for a in self.gov.routed_permits
                        if a.entity_id == app_id), None)
            if app is None or app.status in ("pending", "delayed"):
                continue
            del self._pending[app_id]
            if app.status in ("approved", "approved_with_conditions"):
                self.events.append(ServiceEvent(
                    self.day, "service_permit_approved", biz.name,
                    f"permit approved (score {app.score:.2f} by "
                    f"{app.authority_name}); premises building starts: "
                    f"{biz.premises_days_remaining} days, materials "
                    f"{biz.premises_materials_total}, cost ${biz.premises_cost:,.0f}"))
            else:
                biz.status = "closed"
                self._denied_until[(biz.town, biz.need)] = self.day + 5
                reason = (f"day {self.day} service permit denied for "
                          f"{biz.name} in {biz.town} (score {app.score:.2f}); "
                          f"no premises, no business; 5-day cooldown before "
                          f"reapplying for {biz.need} in {biz.town}")
                self.blocked.append(reason)
                self.events.append(ServiceEvent(
                    self.day, "service_permit_denied", biz.name, reason))
                # Keep the closed record for audit, but remove it
                # from the building list by status; it never operates.

    def _advance_one_premises(self, biz, allow_defer: bool = True) -> str:
        """Advance one building service business a day; returns
        "advanced" | "stalled" | "deferred". Lumber+metal
        warehouse lane (Q1 rule 9): lumber + metal are bought
        from the town's warehouses (a real sale at clearing +
        delivery fee), not drawn from the country pool. A
        lumber/metal-only shortage defers (no stall recorded)
        when allow_defer, for a same-day retry after the
        afternoon warehouse buy; payer: the funding town
        government for public premises, country construction
        capital for market premises. A construction-capital
        shortage stays a stall, never a deferral. Body is the
        former _advance_premises loop body, unchanged for
        non-deferred paths."""
        # A building business whose permit was denied is
        # already closed by _process_permits; skip it.
        total_days = biz.premises_total_days or biz.premises_days_remaining
        daily_mats = {k: v / total_days for k, v in biz.premises_materials_total.items()} \
            if total_days else {}
        # Lumber+metal warehouse lane: lumber/metal are bought
        # from the town's warehouses, not drawn from the country
        # pool (which holds none of them) -- same rule-9
        # re-route as courts/utilities.
        short = []
        for k, need_amt in daily_mats.items():
            if k in ("lumber", "metal", "housing_material"):
                avail = self.cw.warehouse_stock_in_town(biz.town, k)
            else:
                avail = self.cw.materials_of(biz.town).get(k, 0.0)
            if avail + 1e-9 < need_amt:
                short.append(k)
        daily_cost = biz.premises_cost / total_days if total_days else biz.premises_cost
        if short:
            # A lumber/metal/housing_material-only shortage defers to the
            # post-buy retry instead of stalling. No stall is
            # recorded on deferral.
            if allow_defer and all(k in ("lumber", "metal", "housing_material")
                                   for k in short):
                self.cw._defer_warehouse_draw("ServicesWorld",
                                            biz.entity_id)
                return "deferred"
            biz.premises_stalled_days += 1
            self.events.append(ServiceEvent(
                self.day, "service_premises_stalled", biz.name,
                f"premises stalled: materials short {short}"))
            return "stalled"
        # Cash: market premises are NOT paid from a pool
        # (deleted); the cost still accrues (cost_total) and the
        # service business's own Company bears it via the
        # _merge_day wage residual once operating. No stall on
        # cash: the company has no money during premises (its
        # company forms only when operating), so a cash gate here
        # would freeze formation forever. Public premises are
        # paid by the funding town government (uncapped),
        # recorded as a "premises" row.
        if biz.funding == "public":
            _pgov = f"town_{biz.town.lower()}"
            _pb, _pa = self.cw._debit_sponsor(
                "government", _pgov, biz.town, daily_cost)
            self.cw.record_sponsor_decision(
                day=self.day, site_id=biz.entity_id,
                site_kind="service", town=biz.town,
                country_id=self.cw._country_of_town(biz.town),
                permit_id="", sponsor_id=_pgov,
                sponsor_kind="government",
                rule_fired="government-primary",
                decision_kind="premises", amount=daily_cost,
                sponsor_cash_before=_pb, sponsor_cash_after=_pa,
                formed_reason="")
            biz.cost_total += daily_cost
        else:
            biz.cost_total += daily_cost
        for k, need_amt in daily_mats.items():
            if k in ("lumber", "metal", "housing_material"):
                # Public premises: the funding town government
                # pays. Market premises: the service business
                # itself pays (its own cash, via the "service"
                # buyer; settles once operating).
                if biz.funding == "public":
                    _pk, _pid = ("government",
                                 f"town_{biz.town.lower()}")
                else:
                    _pk, _pid = ("service", biz.entity_id)
                self.cw.draw_from_warehouses(
                    biz.town, k, need_amt, _pk, _pid)
            else:
                self.cw.materials_of(biz.town)[k] = max(
                    0.0, self.cw.materials_of(biz.town)[k] - need_amt)
            biz.premises_materials_done[k] = biz.premises_materials_done.get(k, 0.0) + need_amt
        biz.premises_days_remaining -= 1
        if biz.premises_days_remaining <= 0:
            need = SERVICE_NEEDS[biz.need]
            lab, sk = self._hire_staff(biz.town, biz.planned_staff, need.skilled_share)
            biz.staff_lab, biz.staff_skilled = lab, sk
            biz.staff = lab + sk
            if biz.planned_staff > 0:
                skilled_target = need.skilled_share
                achieved = (sk / biz.staff) if biz.staff else 0.0
                ratio = (achieved / skilled_target) if skilled_target else 1.0
                biz.quality = round(min(1.0, max(0.50, 0.70 + 0.30 * ratio)), 4)
            biz.status = "operating" if biz.staff > 0 else "closed"
            biz.formed_day = self.day
            free_before = self.cw.ledgers[biz.town].free_lab + self.cw.ledgers[biz.town].free_skilled
            self.events.append(ServiceEvent(
                self.day, "service_opened", biz.name,
                f"service business opened in {biz.town}: staff "
                f"{biz.staff:.0f} hired from {biz.town} labour pool "
                f"(free pool now {free_before:.0f}), quality "
                f"{biz.quality:.2f}, funding {biz.funding}; "
                f"premises stalled {biz.premises_stalled_days} days; "
                f"demand first unmet day "
                f"{self.first_unmet_day.get((biz.town, biz.need), self.day)}"))
            if any(s.town == biz.town for s in self.cw.sites.values()):
                self.events.append(ServiceEvent(
                    self.day, "labour_competition", biz.name,
                    f"labour competition in {biz.town}: service hiring "
                    f"{biz.staff:.0f} workers while construction sites "
                    f"are active in the same town; free pool now "
                    f"{free_before:.0f}"))
        return "advanced"

    def _retry_deferred_warehouse_draw(self, record) -> str:
        """Retry one deferred premises draw with allow_defer=False
        (a lumber/metal short now is a real stall). Returns the
        _advance_one_premises outcome."""
        ent = next((e for e in self.businesses
                    if e.entity_id == record.get("entity_id", "")), None)
        if ent is None or ent.status != "building":
            return "stalled"
        return self._advance_one_premises(ent, allow_defer=False)

    def _advance_premises(self) -> None:
        for biz in list(self.businesses):
            if biz.status != "building" or biz.permit_app_id in self._pending:
                continue
            self._advance_one_premises(biz)

    # -- daily operation --------------------------------------------------
    def _operate_services(self) -> None:
        for town in TOWNS:
            # One new service permit per town per day, so
            # shopfront premises cannot shock the materials
            # stock the way a same-day flood of permits did.
            formed_today = False
            for need_key, need in SERVICE_NEEDS.items():
                demand = self._demand(town, need)
                operating = self._businesses(town, need_key)
                if demand > 0 and (town, need_key) not in self.first_unmet_day:
                    # Demand exists before any business: record it
                    # the first day it is seen unmet (no business).
                    if not operating:
                        self.first_unmet_day[(town, need_key)] = self.day
                total_cap = sum(self._effective_capacity(b) for b in operating)
                # Allocation weights: capacity x quality.
                weights = [self._effective_capacity(b) * b.quality for b in operating]
                wsum = sum(weights)
                town_price = service_price(
                    need.base_price, demand, total_cap,
                    sum(b.quality for b in operating) / len(operating) if operating else 0.85) \
                    if need.funding == "market" else 0.0
                delivered_town = 0.0
                revenue_town = 0.0
                cost_town = 0.0
                for biz, w in zip(operating, weights):
                    if wsum <= 0:
                        share = 0.0
                    else:
                        share = demand * w / wsum
                    cap = self._effective_capacity(biz)
                    delivered = min(cap, share)
                    # Goods-input constraint, only where genuine.
                    if need.goods_input == "metal":
                        need_metal = delivered * need.goods_per_unit
                        # Lumber+metal warehouse lane: the metal
                        # input is bought from the town's
                        # warehouses (a real sale at clearing +
                        # delivery fee), paid from the business's
                        # own cash; a short scales delivery down,
                        # as the pool version did (no stall, no
                        # deferral -- this is an operating input
                        # constraint, not a premises build).
                        drawn_metal = self.cw.draw_from_warehouses(
                            town, "metal", need_metal, "service",
                            biz.entity_id)
                        if (drawn_metal + 1e-9 < need_metal
                                and need_metal > 0):
                            delivered *= drawn_metal / need_metal
                    elif need.goods_input in ("food", "medicine"):
                        supply = self.cw.local_supply(town, need.goods_input)
                        need_goods = delivered * need.goods_per_unit
                        if supply < need_goods and need_goods > 0:
                            delivered *= supply / need_goods
                    biz.delivered_today = delivered
                    biz.delivered_total += delivered
                    delivered_town += delivered
                    biz.price_last = town_price * (0.9 + 0.2 * biz.quality) \
                        if need.funding == "market" else 0.0
                    if need.funding == "market":
                        revenue = delivered * biz.price_last
                        # Wage backbone: town's operative blended
                        # wage (cash deduction, clearing wage).
                        wages = biz.staff * _wage_for(self.cw, town)
                        tax = revenue * TAX_TOTAL
                        # Business cash, NOT construction capital:
                        # service revenue must not inflate the
                        # construction pool (see module docstring).
                        # Tax is split to governments so their
                        # budgets reconcile.
                        biz.cash += revenue - wages - tax
                        self.gov.governments[FIRST_ENTRY.government_id].add_revenue(
                            revenue * TAX_RATES["country"])
                        from world_sim.governments import STATE_ID
                        self.gov.governments[STATE_ID].add_revenue(
                            revenue * TAX_RATES["state"])
                        cid = TOWN_COUNTY[town]
                        self.gov.governments[cid].add_revenue(
                            revenue * TAX_RATES["county"])
                        self.gov.governments[f"town_{town.lower()}"].add_revenue(
                            revenue * TAX_RATES["town"])
                        biz.revenue_total += revenue
                        biz.cost_total += wages + tax
                        revenue_town += revenue
                        cost_town += wages + tax
                    else:
                        # Wage backbone: town's operative blended
                        # wage, + $25/day public-service overhead.
                        cost = biz.staff * _wage_for(self.cw, town) + 25.0
                        self.gov.governments[f"town_{town.lower()}"].add_spending(cost)
                        biz.cost_total += cost
                        cost_town += cost
                    # Quality drift.
                    if cap > 0:
                        ratio = delivered / cap
                        if ratio >= 0.80:
                            biz.quality = min(1.0, biz.quality + 0.01)
                        elif ratio < 0.50:
                            biz.quality = max(0.50, biz.quality - 0.01)
                    # Closure counter: only count a low day when
                    # demand itself is not binding.  A business
                    # whose delivery is low because its goods
                    # input (food/medicine/metal) or power is
                    # short, while demand exceeds capacity, is
                    # supply-constrained, not demand-starved:
                    # closing it for "low demand" would be
                    # wrong, and re-forming it later would pay
                    # premises costs twice for the same shopfront.
                    if cap > 0 and delivered < 0.30 * cap and demand <= cap:
                        biz.low_days += 1
                    elif delivered >= 0.30 * cap:
                        biz.low_days = 0
                unmet = max(0.0, demand - delivered_town)
                if unmet > 0 and (town, need_key) not in self.first_unmet_day:
                    self.first_unmet_day[(town, need_key)] = self.day
                stat = {"demand": demand, "delivered": delivered_town,
                        "unmet": unmet, "price": town_price,
                        "revenue": revenue_town, "cost": cost_town,
                        "businesses": len(operating)}
                self.last_stats[(town, need_key)] = stat
                cum = self.cumulative.setdefault(
                    (town, need_key), {"demand": 0.0, "delivered": 0.0,
                                       "unmet": 0.0, "revenue": 0.0, "cost": 0.0})
                cum["demand"] += demand
                cum["delivered"] += delivered_town
                cum["unmet"] += unmet
                cum["revenue"] += revenue_town
                cum["cost"] += cost_town
                # Satisfaction/grievance overlay: unmet service
                # demand raises the town's applicant grievance
                # (which construction town_grievance takes as a
                # max), so it is visible in the backbone, not
                # just in service reports.  It decays with the
                # construction world's own decay in its step.
                if demand > 0:
                    share = unmet / demand
                    self.service_grievance[town] = share * 0.30
                    self.cw.applicant_grievance[(town, f"service_{need_key}")] = (
                        share * 0.30, share * 0.15)
                # Formation check, after delivery, from today's unmet.
                if not formed_today:
                    if self._maybe_form(town, need_key, unmet) is not None:
                        formed_today = True
        self._check_closures()

    def _check_closures(self) -> None:
        for biz in list(self.businesses):
            if biz.status == "operating" and biz.low_days >= 5:
                self._close_business(biz, "demand fell: delivered under 30% of capacity for 5 days")

    def _close_business(self, biz: ServiceBusiness, reason: str) -> None:
        biz.status = "closed"
        self._release_staff(biz.town, biz.staff_lab, biz.staff_skilled)
        self.events.append(ServiceEvent(
            self.day, "service_closed", biz.name,
            f"service business closed in {biz.town}: {reason}; "
            f"staff {biz.staff:.0f} released to {biz.town} labour pool"))
        biz.staff = 0.0
        biz.staff_lab = 0.0
        biz.staff_skilled = 0.0

    # -- one day ----------------------------------------------------------
    def step(self) -> None:
        self.inst.step()
        self.day = self.inst.day
        self._process_permits()
        self._advance_premises()
        self._operate_services()

    def run(self, days: int) -> "ServicesWorld":
        for _ in range(days):
            self.step()
        return self

    def operating(self) -> List[ServiceBusiness]:
        return [b for b in self.businesses if b.status == "operating"]

    # -- validation ---------------------------------------------------------
    def validate(self):
        checks: List[str] = []
        gaps: List[str] = []
        for biz in self.businesses:
            if biz.status == "operating":
                if biz.staff <= 0:
                    gaps.append(f"{biz.name}: operating with no staff")
                if biz.town not in TOWNS:
                    gaps.append(f"{biz.name}: staff town not in towns")
                if biz.formed_day is None:
                    gaps.append(f"{biz.name}: operating with no formed day")
                first = self.first_unmet_day.get((biz.town, biz.need))
                if first is not None and biz.formed_day is not None and not (first < biz.formed_day):
                    gaps.append(f"{biz.name}: formed before demand was unmet")
                if biz.funding == "market" and biz.revenue_total <= 0 and biz.delivered_total > 0:
                    gaps.append(f"{biz.name}: market business delivered but earned no revenue")
                if biz.funding == "public" and biz.cost_total <= 0:
                    gaps.append(f"{biz.name}: public business with no government cost")
                # No inventory, by construction: ServiceBusiness
                # has no stock field, and delivered_today is
                # overwritten daily, never accumulated as stock.
                if hasattr(biz, "inventory") or hasattr(biz, "stock"):
                    gaps.append(f"{biz.name}: service business has an inventory field")
                checks.append(f"{biz.name} ({biz.need}, {biz.town}, operating): "
                              f"formed day {biz.formed_day}, staff {biz.staff:.0f}, "
                              f"quality {biz.quality:.2f}, delivered "
                              f"{biz.delivered_total:.0f}, revenue "
                              f"${biz.revenue_total:,.0f}, cost ${biz.cost_total:,.0f}")
        for (town, need_key), stat in self.last_stats.items():
            checks.append(f"{town} {need_key}: demand {stat['demand']:.0f}, "
                          f"delivered {stat['delivered']:.0f}, unmet {stat['unmet']:.0f}, "
                          f"price ${stat['price']:.2f}")
        passed, gchecks, ggaps = self.inst.validate()
        checks.extend(gchecks)
        gaps.extend(ggaps)
        return len(gaps) == 0, checks, gaps
