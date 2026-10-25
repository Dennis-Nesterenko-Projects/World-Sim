"""Integration for Vespera, on top of the individualisation backbone.

WRAP, PLUS A RECONCILED INTEGRATED LEDGER
--------------------------------------------
This layer WRAPS ``vespera/individualisation.py`` (and, through
it, innovation / religion / economy / infrastructure /
environment / safety-net / education / health / emergency /
wiring / vehicles / security-forces / god-mode / central-bank
/ demographics / reporting / corruption / expansion / media
/ transport / property / insurance / housing / families /
companies / courts / unified backbone).  It is the pass
Dennis chose on 2026-10-25, to run BEFORE the 30-day
situation-report run, for the second-order gap found
during gaps 1-10: the layers did not touch the backbone
(140 operations unchanged across all ten runs), the same
worker was counted several times (every layer capped its
staff only by the town labour supply, never against the
other layers), and parallel counts had to never be summed
(emergency medical deaths vs health disease deaths vs
demographics deaths; clinic demand vs inpatient
admissions; layer wage bills vs the flat wage bill).

WHAT THIS LAYER DOES, AND WHAT IT DELIBERATELY DOES NOT
----------------------------------------------------------
It does NOT rewrite the underlying layers' ledgers, and it
does NOT mutate a backbone identity that is exact.  Where
a connection can be made safely it is made as a real
write, bounded and reconciled; where it cannot, the
connection is an integrated ledger that proves its totals
and the reason it stays ledger-only is stated plainly:

* Unified labour — REAL allocation, ledger-level.  After
  each backbone step, staff claims from every layer are
  collected per town and allocated, in a documented
  priority order, from ONE labour pool per town (the
  demographics labour supply, the same cap the layers
  already used).  A worker allocated to one layer is NOT
  available to another layer or to backbone construction
  that day.  The underlying layers have already run that
  day with their own staff, so the allocation does not
  retroactively change their step; it is the integrated
  record of who works where, and it is what binds when
  claims exceed supply (shortage days, measured).  In the
  run, claims sit well below supply, so allocated equals
  claimed everywhere and shortage is 0 — the value of the
  pass in-run is that distinctness is now PROVED by
  sequential allocation, where before it was unproven.
  Shortage allocation itself is proved in tests with
  injected claims above supply.
* Unified money — RECONCILED LEDGER, not a backbone
  write, for a stated reason.  Benefit income, layer
  wages, debt, royalties, and landlord rent are recorded
  ONCE in an integrated money ledger, with a per-fund
  identity (in - out = balance change) checked every day
  against the underlying layer's own totals.  The flows
  are NOT credited to backbone family books and NOT
  deducted from backbone treasuries: the families layer
  reconciles exactly (start + income - spending = cash)
  and the governments layer reconciles exactly
  (start + revenue - spending = treasury), and crediting
  a layer flow into either would break that identity
  unless the whole backbone were re-run with the new
  income — a backbone rewrite, not a wrap.  The
  integrated ledger therefore carries the transfer rule
  ready for such a rewrite (benefit income per town is
  the amount family cash WOULD rise by, and government
  treasuries WOULD fall by), and reports it separately.
  What the ledger DOES do in-run: it counts each flow
  once.  Tenant rent is the same flow as landlord rent
  (one flow, both sides recorded in individualisation);
  the integrated total counts it once, and the duplicate
  record is reported as dollars eliminated, not added.
* Unified deaths — REAL REGISTER, with an all-cause
  envelope.  Demographics deaths are the all-cause
  total for a town (cohort mortality rates).  Health
  disease deaths and emergency medical deaths are
  attributed WITHIN that total, never added on top:
  disease attributed = min(disease deaths, all-cause),
  emergency attributed = min(emergency deaths,
  all-cause - disease attributed), other = all-cause -
  disease - emergency, and any layer deaths above the
  envelope are reported as attribution excess, not
  added.  This is the only non-double-counting way to
  combine three processes that were never the same
  physical persons: before integration, summing the
  three totals double-counted every disease and
  emergency death (they are already inside all-cause
  mortality); after integration the register total IS
  the all-cause total, with a cause breakdown.  The
  register does NOT change population: population
  accounting still uses demographics deaths only.
  Demographics deaths are fractional aggregate rates,
  emergency deaths are integer incident counts — both
  are reported as aggregate counts, documented as such.
* Unified graduates — REAL PIPELINE REGISTER.  School
  graduates (education layer, cumulative) are now
  recorded in an integrated workforce register, with
  their skill weight (skill points).  Before this pass
  the trade feed (6,545.4 skill points in the education
  run) was measured only, never injected anywhere.  The
  register's skilled workforce per town is backbone
  trade-skilled stock PLUS injected school graduates,
  and its skill index is the skill-weighted average of
  the two, on the documented assumption that backbone
  trade graduates are fully skilled (skill 1.0 — they
  are, by definition, trade graduates).  The register
  does NOT write into the trades ledger students path:
  trade-school intake is still drawn from the
  non-labour population through the existing path, and
  writing school graduates into it as well would count
  the same graduate twice (once as a school graduate,
  once as a trade student).
* Fire damage -> housing condition — REAL BACKBONE
  WRITE, bounded and reconciled.  Each day's new fire
  damage per backbone town is written into that town's
  housing stock condition at 0.00001 condition per
  damage unit, capped at 0.05 cumulative per town and
  floored at condition 0.10 (the housing layer's own
  floor).  This is safe to write because housing
  condition is a state the housing step itself moves
  every day (decay), not an identity: no housing cash
  or stock identity depends on condition being
  untouched.  Fire damage in settlements is NOT applied
  (no housing stock exists for settlements — reported
  as unapplied, ledger only).
* Pollution -> disease risk — LEDGER INDEX, not a case
  write, for a stated reason: writing pollution-adjusted
  cases into health outbreaks would double-count cases
  (the outbreaks already happened) and would feed
  disease deaths twice.  The integrated disease risk
  index per town is cases per 1,000 people times the
  environment health factor; the pollution-attributable
  part is the difference from the unadjusted rate.
* Government debt -> treasuries — INTEGRATED TREASURY
  LEDGER, not a backbone write, for the same reason as
  money: the backbone treasury identity is exact, and
  deducting interest from it without also crediting the
  loan cash would break it.  The integrated treasury
  per government is backbone treasury + loan principal
  (loan cash received, in the integrated ledger), and
  the integrated net position is integrated treasury -
  total owed = backbone treasury - interest due.  Both
  identities are reported and checked.
* Settlement grievance — PROXY INDEX, not a read, for
  a stated reason: no backbone settlement grievance
  exists to read (the governments layer tracks backbone
  towns only, hence the religion layer's documented
  0.50 fallback).  The integrated index starts at 0.50
  and adds welfare-recipient share and unplaced-child
  share, clamped to [0, 1].  It replaces the fallback
  with a signal-based index; it is NOT claimed to be a
  backbone grievance read.

PRIORITY ORDER FOR LABOUR ALLOCATION (documented)
---------------------------------------------------
Backbone employed first (existing jobs), then security,
emergency, health, education, infrastructure, religion,
innovation, and individual landlords last
(self-employed).  The national military is allocated
separately from the country pool (sum of town supplies
minus town allocations), because it has no town.

No real LLM call, no voting, no god-mode interventions
in this run, no rollback, no second country (Valdris
only).  Determinism: hashlib.md5, never Python hash(),
for every threshold and timing.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from vespera.individualisation import IndividualisationWorld
from vespera.services import TOWNS, TOWN_POPULATION

FIRE_CONDITION_PER_DAMAGE = 0.00001
FIRE_CONDITION_CAP = 0.05
FIRE_CONDITION_FLOOR = 0.10
LABOUR_ORDER = ("backbone_employed", "security", "emergency", "health",
                "education", "infrastructure", "religion", "innovation",
                "individual_landlord")
# Trade graduates are, by definition, skilled: skill 1.0 in the
# integrated workforce skill average (documented assumption).
TRADE_SKILL = 1.0


def clamp(x: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, x))


def md5_offset(key: str) -> float:
    digest = hashlib.md5(key.encode("utf-8")).hexdigest()
    return int(digest[:8], 16) / 0xFFFFFFFF


def _staff_total(obj) -> float:
    """Staff total whether the layer exposes it as a property or a method."""
    val = getattr(obj, "staff_total", 0.0)
    return float(val() if callable(val) else val)


@dataclass
class FundLedger:
    """One integrated fund: in - out = balance change, checked daily."""
    name: str
    in_total: float = 0.0
    out_total: float = 0.0
    balance: float = 0.0  # layer balance at last check (read, not invented)
    seed_net: float = 0.0  # formation seeds net of down payments (landlords)
    max_discrepancy: float = 0.0

    def check(self, in_now: float, out_now: float, balance_now: float,
              seed_net_now: float = 0.0, derive_seed: bool = False) -> None:
        # Safety-net funds start from a seeded primitive (pension
        # $20,000, unemployment $10,000, welfare funds seeded in
        # total) that is not a flow: on the first observation the
        # seed is derived as balance - in + out, so the first
        # day's discrepancy is the seed itself, not an error.
        # Thereafter the seed is constant and the identity is
        # checked on daily changes only.
        if derive_seed and not getattr(self, "_seed_known", False):
            seed_net_now = balance_now - in_now + out_now
            self._seed_known = True
            self.seed_net = seed_net_now
            self.in_total, self.out_total = in_now, out_now
            self.balance = balance_now
            return
        if derive_seed and getattr(self, "_seed_known", False):
            # Seed is constant after derivation; do not let the
            # default seed_net_now=0.0 masquerade as a -$20,000
            # seed change on every later day.
            seed_net_now = self.seed_net
        d_in = in_now - self.in_total
        d_out = out_now - self.out_total
        d_seed = seed_net_now - self.seed_net
        d_bal = balance_now - self.balance
        discrepancy = abs(d_bal - (d_in - d_out + d_seed))
        self.max_discrepancy = max(self.max_discrepancy, discrepancy)
        self.in_total, self.out_total = in_now, out_now
        self.balance, self.seed_net = balance_now, seed_net_now


class IntegrationWorld:
    """IndividualisationWorld + unified labour, money, deaths, graduates."""

    def __init__(self, seed: int = 20261024):
        self.seed = seed
        self.day = 0
        self.base = IndividualisationWorld(seed=seed)
        self.cw = self.base.cw
        self.events: List[str] = []
        self._first_events: set = set()
        # --- unified labour ---
        self.labour_supply_by_town: Dict[str, float] = {}
        self.labour_claims_by_town: Dict[str, Dict[str, float]] = {}
        self.labour_allocated_by_town: Dict[str, Dict[str, float]] = {}
        self.labour_shortage_by_town: Dict[str, float] = {}
        self.labour_shortage_days_by_town: Dict[str, int] = {}
        self.labour_remaining_by_town: Dict[str, float] = {}
        self.military_claim: float = 0.0
        self.military_allocated: float = 0.0
        self.military_shortage: float = 0.0
        # --- unified money ---
        self.funds: Dict[str, FundLedger] = {
            name: FundLedger(name=name) for name in
            ("pension", "unemployment", "welfare", "debt", "landlord")}
        self.royalties_total: float = 0.0
        self.duplicate_records_eliminated: float = 0.0  # tenant rent side
        # --- unified deaths ---
        self.deaths_all_cause_by_town: Dict[str, float] = {}
        self.deaths_disease_by_town: Dict[str, float] = {}
        self.deaths_emergency_by_town: Dict[str, float] = {}
        self.deaths_other_by_town: Dict[str, float] = {}
        self.deaths_excess_by_town: Dict[str, float] = {}
        self._counted_incidents: set = set()
        # Running emergency-death total per town, added once when
        # an incident is first counted.  This is REQUIRED by the
        # emergency archival in vespera/emergency.py: the old code
        # recomputed the cumulative from live incidents each day,
        # which would silently lose deaths for archived
        # incidents.  The running total preserves them exactly.
        self._emerg_cum_by_town: Dict[str, float] = {}
        self._prev_demo_deaths: Dict[str, float] = {}
        self._prev_health_deaths: Dict[str, float] = {}
        # --- unified graduates ---
        self.graduates_injected_by_town: Dict[str, float] = {}
        self.skill_weighted_by_town: Dict[str, float] = {}
        self.trade_stock_by_town: Dict[str, float] = {}
        # --- additional connections ---
        self.fire_damage_by_town: Dict[str, float] = {}
        self.fire_applied_by_town: Dict[str, float] = {}
        self.fire_unapplied_by_town: Dict[str, float] = {}
        self.disease_risk_by_town: Dict[str, float] = {}
        self.disease_risk_base_by_town: Dict[str, float] = {}
        self.debt_treasury_by_gov: Dict[str, Dict[str, float]] = {}
        self.settlement_grievance_by_town: Dict[str, float] = {}
        self._prev_fire_records: int = 0

    # -- chain walking ------------------------------------------------
    # The wrap chain is not a single .base spine: HousingWorld
    # lives under InsuranceWorld.housing and TradesWorld under
    # CourtsWorld.trades, so the walk follows every documented
    # sub-world attribute, breadth-first, with a seen set.
    _WALK_ATTRS = ("base", "housing", "trades", "demo", "gov", "svc",
                   "uw", "cw", "inst", "exp", "trans", "vehicles",
                   "fam", "media", "housing_world")

    def _walk(self):
        stack = [self.base]
        seen = set()
        while stack:
            obj = stack.pop()
            if obj is None or id(obj) in seen:
                continue
            seen.add(id(obj))
            yield obj
            for attr in self._WALK_ATTRS:
                try:
                    child = getattr(obj, attr, None)
                except Exception:
                    continue
                if child is not None and not isinstance(
                        child, (str, int, float, bool)):
                    stack.append(child)

    def _find_obj(self, type_name: str):
        # PERFORMANCE (2026-10-25 refactor, no rule change):
        # the wrap chain is built once at construction and its
        # objects are never replaced, so cache the walk result
        # by type name instead of re-traversing ~40 objects x
        # 15 attributes on every lookup (called many times per
        # day by step() helpers).  The cache is keyed also on
        # the base object's identity, so if a caller ever
        # replaced the chain root (tests do this on fresh
        # worlds), it rebuilds instead of returning a stale
        # object.  A miss is cached as None only for this base.
        cache = getattr(self, "_find_cache", None)
        if cache is None:
            cache = {}
            self._find_cache = cache
        key = (id(getattr(self, "base", None)), type_name)
        if key in cache:
            return cache[key]
        found = None
        for obj in self._walk():
            if type(obj).__name__ == type_name:
                found = obj
                break
        cache[key] = found
        return found

    def _find_attr(self, attr: str):
        for obj in self._walk():
            if hasattr(obj, attr):
                return getattr(obj, attr)
        return None

    def _event_once(self, key: str, text: str) -> None:
        if key not in self._first_events:
            self._first_events.add(key)
            self.events.append(text)

    def places(self) -> List[str]:
        try:
            return list(self.base.places())
        except Exception:
            return list(TOWNS)

    def _place_population(self, town: str) -> float:
        try:
            return float(self.base._place_population(town))
        except Exception:
            return float(TOWN_POPULATION.get(town, 0.0))

    def _labour_supply(self, town: str) -> float:
        demo = self._find_obj("DemographicsWorld")
        if demo is not None:
            try:
                if town in getattr(demo, "cohorts", {}):
                    return float(demo.cohorts[town].labour_supply)
                sc = getattr(demo, "settlement_cohorts", {}) or {}
                if town in sc:
                    return float(sc[town].labour_supply)
            except Exception:
                pass
        # Fallback: the education/health cap formula.
        try:
            return float(self.base._labour_cap(town))
        except Exception:
            return float(self._place_population(town) * 0.45)

    # -- unified labour ------------------------------------------------
    def _labour_claims(self) -> Tuple[Dict[str, Dict[str, float]], float]:
        claims: Dict[str, Dict[str, float]] = {}
        for town in self.places():
            claims[town] = {layer: 0.0 for layer in LABOUR_ORDER}
        # Backbone employed (economy layer).
        econ = self._find_obj("EconomyWorld")
        if econ is not None:
            for town, emp in (getattr(econ, "employed_by_town", {}) or {}).items():
                if town in claims:
                    claims[town]["backbone_employed"] = float(emp)
        # Security forces: town forces per town, military national.
        sec = self._find_obj("SecurityForcesWorld")
        military = 0.0
        if sec is not None:
            for force in (getattr(sec, "forces", {}) or {}).values():
                staff = float(force.staff_total)
                if getattr(force, "town", "") == "Valdris":
                    military += staff
                elif force.town in claims:
                    claims[force.town]["security"] += staff
        # Emergency stations.
        emerg = self._find_obj("EmergencyWorld")
        if emerg is not None:
            for st in (getattr(emerg, "stations", {}) or {}).values():
                if st.town in claims and getattr(st, "status", "") == "operating":
                    claims[st.town]["emergency"] += _staff_total(st)
        # Health hospitals.
        health = self._find_obj("HealthWorld")
        if health is not None:
            for hosp in (getattr(health, "hospitals", {}) or {}).values():
                if hosp.town in claims and getattr(hosp, "status", "") == "operating":
                    claims[hosp.town]["health"] += _staff_total(hosp)
        # Education schools.
        edu = self._find_obj("EducationWorld")
        if edu is not None:
            for school in (getattr(edu, "schools", {}) or {}).values():
                if school.town in claims and getattr(school, "status", "") == "operating":
                    trained = sum((getattr(school, "trained", {}) or {}).values())
                    trainees = sum(c.count for c in getattr(school, "trainees", []))
                    claims[school.town]["education"] += float(trained + trainees)
        # Infrastructure facilities: pair facilities split 50/50.
        infra = self._find_obj("InfrastructureWorld")
        if infra is not None:
            for fac in (getattr(infra, "facilities", {}) or {}).values():
                if getattr(fac, "status", "") != "operating":
                    continue
                staff = _staff_total(fac)
                other = getattr(fac, "other", "")
                if other and other in claims and fac.town in claims:
                    claims[fac.town]["infrastructure"] += staff / 2.0
                    claims[other]["infrastructure"] += staff / 2.0
                elif fac.town in claims:
                    claims[fac.town]["infrastructure"] += staff
        # Religion leaders.
        rel = self._find_obj("ReligionWorld")
        if rel is not None:
            for org in (getattr(rel, "orgs", {}) or {}).values():
                if org.town in claims and getattr(org, "status", "") == "operating":
                    claims[org.town]["religion"] += float(org.leaders_trained)
        # Innovation researchers.
        innov = self._find_obj("InnovationWorld")
        if innov is not None:
            for lab in (getattr(innov, "labs", {}) or {}).values():
                if lab.town in claims and getattr(lab, "status", "") == "operating":
                    claims[lab.town]["innovation"] += float(lab.researchers_trained)
        # Individual landlords: self-employed, one per operating landlord.
        for landlord in self.base.operating_landlords():
            if landlord.town in claims:
                claims[landlord.town]["individual_landlord"] += 1.0
        return claims, military

    @staticmethod
    def _allocate(claims_for_town: Dict[str, float], supply: float):
        """Sequential allocation in LABOUR_ORDER: a worker allocated
        to one layer is not available to another.  Returns
        (allocated dict, shortage).  Unit-testable on its own."""
        remaining = supply
        allocated: Dict[str, float] = {}
        for layer in LABOUR_ORDER:
            take = min(claims_for_town.get(layer, 0.0), max(0.0, remaining))
            allocated[layer] = take
            remaining -= take
        shortage = sum(claims_for_town.values()) - sum(allocated.values())
        return allocated, shortage

    def _update_labour(self) -> None:
        claims, military = self._labour_claims()
        self.military_claim = military
        country_supply = 0.0
        country_allocated = 0.0
        for town in self.places():
            supply = self._labour_supply(town)
            country_supply += supply
            self.labour_supply_by_town[town] = supply
            self.labour_claims_by_town[town] = dict(claims[town])
            allocated, _shortage = self._allocate(claims[town], supply)
            remaining = supply - sum(allocated.values())
            self.labour_allocated_by_town[town] = allocated
            shortage = sum(claims[town].values()) - sum(allocated.values())
            self.labour_shortage_by_town[town] = shortage
            if shortage > 0:
                self.labour_shortage_days_by_town[town] = \
                    self.labour_shortage_days_by_town.get(town, 0) + 1
            self.labour_remaining_by_town[town] = remaining
            country_allocated += sum(allocated.values())
        # National military from the country remainder.
        country_remaining = max(0.0, country_supply - country_allocated)
        self.military_allocated = min(military, country_remaining)
        self.military_shortage = military - self.military_allocated

    # -- unified money ---------------------------------------------------
    def _update_money(self) -> None:
        safety = self._find_obj("SafetyNetWorld")
        if safety is not None:
            pf = getattr(safety, "pension_fund", None)
            if pf is not None:
                self.funds["pension"].check(
                    float(pf.contributions_total), float(pf.payments_total),
                    float(pf.balance), seed_net_now=float(pf.seed))
            uf = getattr(safety, "unemployment_fund", None)
            if uf is not None:
                self.funds["unemployment"].check(
                    float(uf.contributions_total), float(uf.payments_total),
                    float(uf.balance), seed_net_now=float(uf.seed))
            wfunds = getattr(safety, "welfare_funds", {}) or {}
            self.funds["welfare"].check(
                sum(float(f.allocations_total) for f in wfunds.values()),
                sum(float(f.payments_total) for f in wfunds.values()),
                sum(float(f.balance) for f in wfunds.values()),
                seed_net_now=sum(float(f.seed) for f in wfunds.values()))
        econ = self._find_obj("EconomyWorld")
        if econ is not None:
            debts = getattr(econ, "debts", {}) or {}
            self.funds["debt"].check(
                sum(float(d.issued_total) for d in debts.values()),
                sum(float(d.repaid_total) + float(d.written_off_total)
                    for d in debts.values()),
                sum(float(d.principal) for d in debts.values()))
        # Landlord fund: cash identity per landlord, summed.
        landlords = list(self.base.landlords.values())
        rent = sum(l.rent_total for l in landlords)
        tax = sum(l.tax_total for l in landlords)
        mort = sum(l.mortgage_paid_total for l in landlords)
        maint = sum(l.maintenance_total for l in landlords)
        cash = sum(l.cash for l in landlords)
        seed_net = sum(l.seed - l.down_payment for l in landlords)
        self.funds["landlord"].check(rent, tax + mort + maint, cash, seed_net)
        # Royalties flow (income to labs, counted once).
        innov = self._find_obj("InnovationWorld")
        if innov is not None:
            self.royalties_total = float(sum(
                p.royalties_total for p in getattr(innov, "patents", {}).values()))
        # Duplicate record eliminated: tenant rent is the same flow
        # as landlord rent, recorded on both sides in
        # individualisation.  The integrated total counts it once.
        self.duplicate_records_eliminated = float(
            sum(t.rent_paid_total for t in self.base.tenants.values()))

    # -- unified deaths ----------------------------------------------------
    def _update_deaths(self) -> None:
        demo = self._find_obj("DemographicsWorld")
        demo_now: Dict[str, float] = {}
        if demo is not None:
            for town, tc in (getattr(demo, "cohorts", {}) or {}).items():
                demo_now[town] = float(tc.deaths_total)
            for town, tc in (getattr(demo, "settlement_cohorts", {}) or {}).items():
                demo_now[town] = demo_now.get(town, 0.0) + float(tc.deaths_total)
        health = self._find_obj("HealthWorld")
        health_now: Dict[str, float] = {}
        if health is not None:
            for (town, _strain), ob in (getattr(health, "outbreaks", {}) or {}).items():
                health_now[town] = health_now.get(town, 0.0) + float(ob.deaths_cum)
        emerg = self._find_obj("EmergencyWorld")
        emerg_now: Dict[str, float] = {}
        if emerg is not None:
            for inc in (getattr(emerg, "incidents", {}) or {}).values():
                if inc.incident_id in self._counted_incidents:
                    continue
                if getattr(inc, "kind", "") == "medical" and \
                        str(getattr(inc, "outcome", "")).startswith("failed"):
                    self._counted_incidents.add(inc.incident_id)
                    persons = float(getattr(inc, "persons", 0) or 0)
                    emerg_now[inc.town] = emerg_now.get(inc.town, 0.0) + persons
                    # Running total (see __init__ comment): an
                    # incident counted once stays counted even
                    # after emergency archival removes its record.
                    self._emerg_cum_by_town[inc.town] = \
                        self._emerg_cum_by_town.get(inc.town, 0.0) + persons
        # Cumulative emergency deaths per town = the running
        # total above (exact: an incident is counted once, by
        # id, and never removed by archival).
        emerg_cum: Dict[str, float] = dict(self._emerg_cum_by_town)
        for town in self.places():
            all_cause = demo_now.get(town, 0.0)
            disease_raw = health_now.get(town, 0.0)
            emerg_raw = emerg_cum.get(town, 0.0)
            disease = min(disease_raw, all_cause)
            emergency = min(emerg_raw, max(0.0, all_cause - disease))
            other = max(0.0, all_cause - disease - emergency)
            excess = (disease_raw - disease) + (emerg_raw - emergency)
            self.deaths_all_cause_by_town[town] = all_cause
            self.deaths_disease_by_town[town] = disease
            self.deaths_emergency_by_town[town] = emergency
            self.deaths_other_by_town[town] = other
            self.deaths_excess_by_town[town] = excess
        self._prev_demo_deaths = demo_now
        self._prev_health_deaths = health_now

    # -- unified graduates ---------------------------------------------------
    def _update_graduates(self) -> None:
        edu = self._find_obj("EducationWorld")
        trades = self._find_obj("TradesWorld")
        trade_stock: Dict[str, float] = {}
        if trades is not None:
            for (town, _trade), val in (getattr(trades, "trade_stock", {}) or {}).items():
                trade_stock[town] = trade_stock.get(town, 0.0) + float(val)
        if edu is not None:
            # Sum per town (schools are keyed by (town, band)).
            grads: Dict[str, float] = {}
            skill: Dict[str, float] = {}
            for (town, _band), school in (getattr(edu, "schools", {}) or {}).items():
                grads[town] = grads.get(town, 0.0) + float(school.graduates_cum)
                skill[town] = skill.get(town, 0.0) + float(school.skill_points_cum)
            for town in self.places():
                self.graduates_injected_by_town[town] = grads.get(town, 0.0)
                self.skill_weighted_by_town[town] = skill.get(town, 0.0)
                self.trade_stock_by_town[town] = trade_stock.get(town, 0.0)

    # -- additional connections ----------------------------------------------
    def _update_fire_housing(self) -> None:
        emerg = self._find_obj("EmergencyWorld")
        housing = self._find_obj("HousingWorld")
        if emerg is None:
            return
        records = getattr(emerg, "fire_history", []) or []
        new_records = records[self._prev_fire_records:]
        self._prev_fire_records = len(records)
        for rec in new_records:
            town = getattr(rec, "town", "")
            damage = float(getattr(rec, "damage", 0.0))
            self.fire_damage_by_town[town] = self.fire_damage_by_town.get(town, 0.0) + damage
            applied = 0.0
            if housing is not None:
                stock = (getattr(housing, "stocks", {}) or {}).get(town)
                if stock is not None:
                    room = max(0.0, FIRE_CONDITION_CAP - self.fire_applied_by_town.get(town, 0.0))
                    applied = min(room, damage * FIRE_CONDITION_PER_DAMAGE)
                    stock.condition = max(FIRE_CONDITION_FLOOR, stock.condition - applied)
                    self.fire_applied_by_town[town] = self.fire_applied_by_town.get(town, 0.0) + applied
            if applied <= 0.0:
                self.fire_unapplied_by_town[town] = self.fire_unapplied_by_town.get(town, 0.0) + damage

    def _update_pollution_risk(self) -> None:
        env = self._find_obj("EnvironmentWorld")
        health = self._find_obj("HealthWorld")
        cases: Dict[str, float] = {}
        if health is not None:
            for (town, _strain), ob in (getattr(health, "outbreaks", {}) or {}).items():
                cases[town] = cases.get(town, 0.0) + float(ob.cases_cum)
        for town in self.places():
            pop = self._place_population(town)
            base_rate = (cases.get(town, 0.0) / pop * 1000.0) if pop > 0 else 0.0
            factor = 1.0
            if env is not None:
                te = (getattr(env, "env", {}) or {}).get(town)
                if te is not None:
                    factor = float(te.health_factor)
            self.disease_risk_base_by_town[town] = base_rate
            self.disease_risk_by_town[town] = base_rate * factor

    def _update_debt_treasury(self) -> None:
        econ = self._find_obj("EconomyWorld")
        gov = self._find_obj("GovernmentsWorld")
        governments = {}
        if gov is not None:
            governments = getattr(gov, "governments", {}) or {}
        debts = {}
        if econ is not None:
            debts = getattr(econ, "debts", {}) or {}
        for gov_id, g in governments.items():
            treasury = float(getattr(g, "treasury", 0.0))
            debt = debts.get(gov_id)
            principal = float(debt.principal) if debt is not None else 0.0
            interest = float(debt.interest_due) if debt is not None else 0.0
            owed = float(debt.total_owed) if debt is not None else 0.0
            self.debt_treasury_by_gov[gov_id] = {
                "name": str(getattr(g, "name", gov_id)),
                "level": str(getattr(g, "level", "")),
                "backbone_treasury": treasury,
                "principal": principal,
                "interest_due": interest,
                "owed": owed,
                "integrated_cash": treasury + principal,
                "integrated_net": treasury + principal - owed,
            }

    def _update_settlement_grievance(self) -> None:
        # Backbone towns: grievance read from the governments layer.
        # Settlements: no backbone grievance exists, so a proxy
        # index from welfare recipients and unplaced children.
        gov = self._find_obj("GovernmentsWorld")
        safety = self._find_obj("SafetyNetWorld")
        edu = self._find_obj("EducationWorld")
        welfare_by_town: Dict[str, float] = {}
        if safety is not None:
            welfare_by_town = dict(getattr(safety, "_welfare_today", {}) or {})
        unplaced_by_town: Dict[str, float] = {}
        if edu is not None:
            for (town, _band), school in (getattr(edu, "schools", {}) or {}).items():
                unplaced_by_town[town] = unplaced_by_town.get(town, 0.0) + float(
                    getattr(school, "unplaced_today", 0.0))
        for town in self.places():
            if town in TOWN_POPULATION and gov is not None:
                try:
                    self.settlement_grievance_by_town[town] = float(
                        gov.town_grievance(town))
                    continue
                except Exception:
                    pass
            pop = self._place_population(town)
            welfare_share = (welfare_by_town.get(town, 0.0) / pop) if pop > 0 else 0.0
            unplaced_share = (unplaced_by_town.get(town, 0.0) / pop) if pop > 0 else 0.0
            self.settlement_grievance_by_town[town] = clamp(
                0.50 + welfare_share + unplaced_share, 0.0, 1.0)

    # -- step / run ----------------------------------------------------------
    def step(self) -> None:
        self.base.step()
        self.day = self.base.day
        self._update_labour()
        self._update_money()
        self._update_deaths()
        self._update_graduates()
        self._update_fire_housing()
        self._update_pollution_risk()
        self._update_debt_treasury()
        self._update_settlement_grievance()

    def run(self, days: int) -> "IntegrationWorld":
        for _ in range(days):
            self.step()
        return self

    # -- totals ----------------------------------------------------------------
    def totals(self) -> Dict[str, float]:
        out: Dict[str, float] = {}
        out["labour_supply_total"] = float(sum(self.labour_supply_by_town.values()))
        out["labour_claims_total"] = float(sum(
            sum(c.values()) for c in self.labour_claims_by_town.values()))
        out["labour_allocated_total"] = float(sum(
            sum(a.values()) for a in self.labour_allocated_by_town.values()))
        out["labour_shortage_total"] = float(sum(self.labour_shortage_by_town.values()))
        out["labour_shortage_days_total"] = float(sum(
            self.labour_shortage_days_by_town.values()))
        out["labour_remaining_total"] = float(sum(self.labour_remaining_by_town.values()))
        out["military_claim"] = float(self.military_claim)
        out["military_allocated"] = float(self.military_allocated)
        out["military_shortage"] = float(self.military_shortage)
        for layer in LABOUR_ORDER:
            out[f"labour_{layer}"] = float(sum(
                c.get(layer, 0.0) for c in self.labour_claims_by_town.values()))
            out[f"labour_alloc_{layer}"] = float(sum(
                a.get(layer, 0.0) for a in self.labour_allocated_by_town.values()))
        for name, fund in self.funds.items():
            out[f"money_{name}_in"] = float(fund.in_total)
            out[f"money_{name}_out"] = float(fund.out_total)
            out[f"money_{name}_balance"] = float(fund.balance)
            out[f"money_{name}_max_discrepancy"] = float(fund.max_discrepancy)
        out["money_royalties_total"] = float(self.royalties_total)
        out["money_duplicate_records_eliminated"] = float(
            self.duplicate_records_eliminated)
        benefit_payments = (self.funds["pension"].out_total
                            + self.funds["unemployment"].out_total
                            + self.funds["welfare"].out_total)
        out["money_benefit_payments"] = float(benefit_payments)
        out["money_distinct_transfers"] = float(
            benefit_payments + self.funds["landlord"].in_total
            + self.royalties_total + self.funds["debt"].in_total)
        out["deaths_all_cause_total"] = float(sum(self.deaths_all_cause_by_town.values()))
        out["deaths_disease_total"] = float(sum(self.deaths_disease_by_town.values()))
        out["deaths_emergency_total"] = float(sum(self.deaths_emergency_by_town.values()))
        out["deaths_other_total"] = float(sum(self.deaths_other_by_town.values()))
        out["deaths_excess_total"] = float(sum(self.deaths_excess_by_town.values()))
        # Naive sum before integration (all three totals added).
        health_raw = 0.0
        health = self._find_obj("HealthWorld")
        if health is not None:
            health_raw = float(sum(o.deaths_cum for o in health.outbreaks.values()))
        emerg_raw = 0.0
        emerg = self._find_obj("EmergencyWorld")
        if emerg is not None:
            emerg_raw = float(getattr(emerg, "medical_layer_deaths", 0) or 0)
        out["deaths_naive_total"] = float(
            out["deaths_all_cause_total"] + health_raw + emerg_raw)
        out["deaths_double_counted_eliminated"] = float(
            out["deaths_naive_total"] - out["deaths_all_cause_total"])
        out["graduates_injected_total"] = float(sum(self.graduates_injected_by_town.values()))
        out["graduates_skill_weighted_total"] = float(sum(self.skill_weighted_by_town.values()))
        out["graduates_skill_index"] = float(
            out["graduates_skill_weighted_total"] / out["graduates_injected_total"]
            if out["graduates_injected_total"] > 0 else 0.0)
        out["trade_stock_total"] = float(sum(self.trade_stock_by_town.values()))
        out["skilled_workforce_with_feed"] = float(
            out["trade_stock_total"] + out["graduates_injected_total"])
        out["skilled_workforce_without_feed"] = float(out["trade_stock_total"])
        denom = out["skilled_workforce_with_feed"]
        out["workforce_skill_with_feed"] = float(
            (out["trade_stock_total"] * TRADE_SKILL + out["graduates_skill_weighted_total"]) / denom
            if denom > 0 else 1.0)
        out["workforce_skill_without_feed"] = 1.0
        out["fire_damage_total"] = float(sum(self.fire_damage_by_town.values()))
        out["fire_applied_total"] = float(sum(self.fire_applied_by_town.values()))
        out["fire_unapplied_total"] = float(sum(self.fire_unapplied_by_town.values()))
        out["disease_risk_total"] = float(sum(self.disease_risk_by_town.values()))
        out["disease_risk_base_total"] = float(sum(self.disease_risk_base_by_town.values()))
        out["disease_risk_pollution_attributable"] = float(
            out["disease_risk_total"] - out["disease_risk_base_total"])
        out["debt_integrated_cash_total"] = float(sum(
            v["integrated_cash"] for v in self.debt_treasury_by_gov.values()))
        out["debt_integrated_net_total"] = float(sum(
            v["integrated_net"] for v in self.debt_treasury_by_gov.values()))
        out["debt_backbone_treasury_total"] = float(sum(
            v["backbone_treasury"] for v in self.debt_treasury_by_gov.values()))
        return out

    def validate(self):
        checks: List[str] = []
        gaps: List[str] = []
        try:
            passed, base_checks, base_gaps = self.base.validate()
        except Exception as exc:
            passed, base_checks, base_gaps = False, [], [f"base validate: {exc}"]
        checks.extend(base_checks)
        gaps.extend(base_gaps)
        tot = self.totals()
        # Labour: allocated never exceeds supply, per town and country.
        for town, supply in self.labour_supply_by_town.items():
            alloc = sum(self.labour_allocated_by_town.get(town, {}).values())
            if alloc > supply + 1e-6:
                gaps.append(f"labour {town}: allocated {alloc:.1f} > supply {supply:.1f}")
            if self.labour_shortage_by_town.get(town, 0.0) > 0 and \
                    abs(sum(self.labour_claims_by_town[town].values()) - alloc
                        - self.labour_shortage_by_town[town]) > 1e-6:
                gaps.append(f"labour {town}: claims - allocated != shortage")
        if self.military_allocated > self.military_claim + 1e-6:
            gaps.append("military allocated exceeds claim")
        # Money: per-fund identity held (max discrepancy small).
        for name, fund in self.funds.items():
            if fund.max_discrepancy > 1.01:
                gaps.append(f"money fund {name}: max discrepancy "
                            f"${fund.max_discrepancy:,.2f} > $1.01")
        # Deaths: register total equals all-cause total, by town.
        for town in self.places():
            reg = (self.deaths_disease_by_town.get(town, 0.0)
                   + self.deaths_emergency_by_town.get(town, 0.0)
                   + self.deaths_other_by_town.get(town, 0.0))
            if abs(reg - self.deaths_all_cause_by_town.get(town, 0.0)) > 1e-6:
                gaps.append(f"deaths {town}: register {reg:.2f} != "
                            f"all-cause {self.deaths_all_cause_by_town.get(town, 0.0):.2f}")
        # Graduates: injected equals education graduates (read back).
        edu = self._find_obj("EducationWorld")
        if edu is not None:
            edu_grads = sum(s.graduates_cum for s in edu.schools.values())
            if abs(edu_grads - tot["graduates_injected_total"]) > 1e-6:
                gaps.append(f"graduates injected {tot['graduates_injected_total']:.1f} "
                            f"!= education graduates {edu_grads:.1f}")
        # Fire: applied never exceeds cap per town.
        for town, applied in self.fire_applied_by_town.items():
            if applied > FIRE_CONDITION_CAP + 1e-9:
                gaps.append(f"fire {town}: applied {applied:.4f} > cap {FIRE_CONDITION_CAP}")
        housing = self._find_obj("HousingWorld")
        if housing is not None:
            for town, stock in (getattr(housing, "stocks", {}) or {}).items():
                if stock.condition < FIRE_CONDITION_FLOOR - 1e-9:
                    gaps.append(f"housing {town}: condition {stock.condition:.3f} "
                                f"below floor {FIRE_CONDITION_FLOOR}")
        checks.append(
            f"integration: labour allocated {tot['labour_allocated_total']:.1f} "
            f"of supply {tot['labour_supply_total']:.1f} "
            f"(claims {tot['labour_claims_total']:.1f}, shortage "
            f"{tot['labour_shortage_total']:.1f}); deaths register "
            f"{tot['deaths_all_cause_total']:.1f} (naive "
            f"{tot['deaths_naive_total']:.1f}, eliminated "
            f"{tot['deaths_double_counted_eliminated']:.1f}); graduates "
            f"injected {tot['graduates_injected_total']:.1f} "
            f"(skill index {tot['graduates_skill_index']:.3f}); fire "
            f"applied {tot['fire_applied_total']:.4f} condition")
        return passed and not gaps, checks, gaps
