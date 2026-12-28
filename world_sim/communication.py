"""Communication infrastructure and technology trees for World-Sim.

STARTING POINT — 1995, NOT MORSE
---------------------------------
The default world starts at mid-1990s technology.  Morse -> radio
-> cell -> internet -> satellite is the HISTORICAL ladder for the
communication branch, not the starting point.  At 1995 the world
already has landlines, early cell phones, early internet, and
satellites (broadcast, GPS, weather).  The tiers below are the
1995 baseline (already present, modelled as the starting
infrastructure level) plus FORWARD tiers that can be unlocked
from 1995 onward.  Other starting ages are a later option, not
built here.

COMMUNICATION AS INFRASTRUCTURE (not a label)
---------------------------------------------
Each town gets telecom infrastructure, built like a utility:
proto days when the town has >= 5 operating enterprises, then a
3-day premises build (lumber 6 / metal 3 / housing 6, $200 from
the town government, as with utilities), staff from the town
labour pool via the services hiring helper, then operating.
A telecom operator is a Company with its own cash (kind
"telecom"), billing delivered units at $0.50, paying wages
$2/worker/day and $5 maintenance, and bracket-taxed like a
utility company.  Capacity = staff x 50 units/day; demand =
population x 0.01 + enterprises x 2.  Within-town wiring detail
is NOT modelled, as with within-town grid distribution — a
stated simplification.  A telecom whose cash is negative for
5 days closes (staff released, delivered 0), like a utility.

INFORMATION DELAY — A REAL EFFECT
----------------------------------
Communication level changes how fast inter-town signals travel.
This layer queues signals: every day, each town emits a faction
signal (average government faction influence) and a price signal
(average listed price) addressed to the other towns, with a
delivery day = today + delay_days[town].  Signals are only
delivered on their delivery day; the families layer uses
delivered signals (not current values) for relationship drift,
so a worse-connected town genuinely reacts later.  Delay:
  delay_days = clamp(1 - tier_bonus + shortfall_penalty, 0, 3)
where tier_bonus = 1 once broadband_internet is unlocked, and
shortfall_penalty = 1 if the town's telecom delivered/demand
< 0.80 (0 otherwise).  At the 1995 baseline delay is 1 day;
after broadband it falls to 0 days for a well-served town.
Delay is for formal inter-town flows (orders, directives,
price signals), not for voice calls — a 1995 phone call is
instant, but a directive that must be acted on through the
network is not.  This is documented so the delay is not
misread as "no phones in 1995".

TECH TREES — A GENERAL FRAMEWORK, NOT A HARDCODED LIST
------------------------------------------------------
A Technology is a research problem with documented
prerequisites (prior tier, materials/energy condition, skilled
researchers via academia stage, funding via a research group).
A ResearchProject accumulates output at 0.50/day once its
prerequisites are met (mirroring the backbone research rate
shape: output grows, then a 3-day lag, then it applies or the
funding consequence fires).  When output crosses the threshold
and the lag elapses, the tier unlocks and its infrastructure
can be built, with a documented applied effect:
  broadband_internet ..... prereq: early internet (1995
      baseline) + academia stage >= 3 + a telecom operating
      in >= 1 town.  Effect: delay bonus (above), telecom
      capacity x1.20 for all operating telecoms.
  mobile_internet ........ prereq: broadband unlocked +
      early cell (1995 baseline).  Effect: telecom demand
      per enterprise +0.5 (more mobile data demand), delay
      bonus already counted via broadband (no double bonus).
  smartphone_mobile ...... prereq: mobile_internet unlocked.
      Effect: service demand for entertainment/personal_care
      is NOT changed here (that would need a services hook
      change beyond this milestone); instead the applied
      effect is a further telecom capacity x1.10 and a
      recorded demand signal for future media work.
  recycling_efficiency ... NON-communication branch, proved
      through the same framework: prereq: waste haulers
      operating >= 1 + academia stage >= 3.  Effect: 5% of
      each town's disposal stock is converted back into
      lumber/metal (documented recycling, conserved: disposal
      falls by the same amount materials rise).
If a tier does not unlock in a run, the run summary says so
and unlocking is proved in tests — research is NOT accelerated
to meaninglessness to force an unlock.

No real LLM call, no voting, no second country, no god-mode,
no rollback, no hardcoded family/company names.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from world_sim.households import shadow_wage
from world_sim.companies import (
    Company, RECYCLING_RECOVERY_RATE, REFUSE_STREAMS)
from world_sim.services import TOWN_POPULATION, TOWNS
from world_sim.wage_service import published_blended_wage as _wage_for
from world_sim.world_state import live_town_population

# 1995 baseline tiers: already present at world start.
BASELINE_1995 = ("landline_1995", "early_cell_1995",
                 "early_internet_1995", "satellite_1995")
RESEARCH_RATE = 0.50
RESEARCH_LAG_DAYS = 3
TELECOM_PRICE = 0.50
TELECOM_STAFF = 5
TELECOM_RATE = 50.0


@dataclass
class Technology:
    key: str
    branch: str  # communication | materials_energy (general framework)
    name: str
    prerequisites: Tuple[str, ...] = ()
    threshold: float = 10.0
    unlocked_day: Optional[int] = None
    effect: str = ""


@dataclass
class ResearchProject:
    tech_key: str
    output: float = 0.0
    lag_remaining: int = 0
    lag_started: bool = False
    funding_consequence: Optional[str] = None


@dataclass
class TelecomNode:
    town: str
    company_id: str
    status: str = "building"  # building | operating | closed
    proto_day: Optional[int] = None
    formed_day: Optional[int] = None
    premises_days_remaining: int = 3
    # Lumber+metal warehouse lane: days the premises build stalled
    # for want of warehouse lumber/metal (no warehouse / no stock
    # in town).
    premises_stalled_days: int = 0
    # Lumber+metal warehouse lane: the $500 seed is held in
    # country construction capital until the first successful draw
    # day (paid in _advance_one_telecom), not at formation.
    seed_paid: bool = False
    delivered_today: float = 0.0
    demand_today: float = 0.0
    billed_total: float = 0.0


@dataclass
class DelayedSignal:
    day_sent: int
    day_delivered: int
    from_town: str
    to_town: str
    kind: str  # faction | price
    value: float
    # GP-A (GP18): sender actor (country of from_town), content
    # identifier (unique per signal), provenance (layer + origin +
    # day + delay). Defaults keep old positional construction valid.
    sender_actor: str = ""
    content_id: str = ""
    provenance: str = ""


def delay_for(unlocked: Dict[str, Optional[int]], shortfall_share: float) -> int:
    """Inter-town delay in days, from the documented formula."""
    bonus = 1 if unlocked.get("broadband_internet") is not None else 0
    penalty = 1 if shortfall_share > 0.20 else 0
    return max(0, min(3, 1 - bonus + penalty))


class CommunicationLayer:
    """Communication infrastructure + tech trees, layered on an
    ExchangeWorld (duck-typed: .comp, .cw, .svc, .gov, .registry,
    .listings, .holdings, .day)."""

    def __init__(self, base):
        self.base = base
        self.comp = base.comp
        self.cw = base.cw
        self.svc = base.svc
        self.gov = base.gov
        self.registry = base.registry
        self.day = 0
        # GP-A (GP18): emission counter for unique content ids.
        self._sig_seq: int = 0
        self.nodes: List[TelecomNode] = []
        self.proto_days: Dict[str, int] = {}
        self.technologies: Dict[str, Technology] = {
            "broadband_internet": Technology(
                "broadband_internet", "communication", "Broadband Internet",
                prerequisites=("early_internet_1995",), threshold=10.0,
                effect="delay bonus 1 day; telecom capacity x1.20"),
            "mobile_internet": Technology(
                "mobile_internet", "communication", "Mobile Internet",
                prerequisites=("broadband_internet",), threshold=10.0,
                effect="telecom demand per enterprise +0.5"),
            "smartphone_mobile": Technology(
                "smartphone_mobile", "communication", "Smartphone Mobile",
                prerequisites=("mobile_internet",), threshold=10.0,
                effect="telecom capacity x1.10 (further)"),
            "recycling_efficiency": Technology(
                "recycling_efficiency", "materials_energy",
                "Recycling Efficiency",
                prerequisites=(), threshold=8.0,
                effect="5% of town disposal stock -> lumber/metal"),
        }
        self.projects: Dict[str, ResearchProject] = {
            k: ResearchProject(k) for k in self.technologies}
        self.baseline: Dict[str, int] = {k: 0 for k in BASELINE_1995}
        self.delay_days: Dict[str, int] = {t: 1 for t in TOWNS}
        self.signals_queued: List[DelayedSignal] = []
        self.signals_delivered: List[DelayedSignal] = []
        self.events: List[str] = []
        self.capacity_multiplier: float = 1.0
        self.per_enterprise_demand: float = 2.0
        self._unlocked_before: Dict[str, Optional[int]] = {}

    # -- helpers ------------------------------------------------------
    def unlocked(self) -> Dict[str, Optional[int]]:
        return {k: t.unlocked_day for k, t in self.technologies.items()}

    def operating_nodes(self) -> List[TelecomNode]:
        return [n for n in self.nodes if n.status == "operating"]

    def _telecom_demand(self, town: str) -> float:
        ops = sum(1 for e in self.cw.operations.values() if e.town == town)
        # Lane1 (Stage A panel 2026-12-28): pinned fallback from the
        # town's own registry entry; TOWN_POPULATION is first-entry
        # only and KeyErrors for second-entry towns. 1-entry value
        # identical (same entry dict).
        pinned = TOWN_POPULATION.get(town)
        if pinned is None:
            gov = getattr(self, "gov", None)
            reg = gov._registry() if gov is not None \
                and hasattr(gov, "_registry") else None
            entry = reg.entry_for_town(town) if reg is not None \
                and hasattr(reg, "entry_for_town") else None
            pinned = entry.town_population[town] if entry is not None \
                else 0.0
        return (live_town_population(self.cw, town, "telecom",
                                     pinned) * 0.01
                + ops * self.per_enterprise_demand)

    def _prereqs_met(self, tech: Technology) -> bool:
        for pre in tech.prerequisites:
            if pre in BASELINE_1995:
                continue
            if self.technologies[pre].unlocked_day is None:
                return False
        if tech.key == "broadband_internet":
            return (self.cw.academia_stage >= 3
                    and len(self.operating_nodes()) >= 1)
        if tech.key == "recycling_efficiency":
            return (self.cw.academia_stage >= 3
                    and len([h for h in self.comp.waste_haulers
                             if h.status == "operating"]) >= 1)
        # mobile_internet / smartphone_mobile: prior tier only.
        return True

    def _apply_effect(self, tech: Technology) -> None:
        if tech.key == "broadband_internet":
            self.capacity_multiplier *= 1.20
            for node in self.operating_nodes():
                comp = self.registry.companies[node.company_id]
                comp.capacity *= 1.20
        elif tech.key == "mobile_internet":
            self.per_enterprise_demand += 0.5
        elif tech.key == "smartphone_mobile":
            self.capacity_multiplier *= 1.10
            for node in self.operating_nodes():
                comp = self.registry.companies[node.company_id]
                comp.capacity *= 1.10
        elif tech.key == "recycling_efficiency":
            for town in self._emission_towns():
                disposal = self.comp.town_disposal.get(town, 0.0)
                recovered = RECYCLING_RECOVERY_RATE * disposal
                if recovered > 0:
                    # Refuse lane: draw the recovery rate of EACH
                    # stream's yard stock (sums to the rate of
                    # disposal exactly); the stored disposal dict
                    # is gone, so the draw reduces the yard
                    # facilities directly and books the yard sold
                    # ledger (outflow). The recorded recovery is
                    # the amount actually taken.
                    _taken = 0.0
                    for _stream in REFUSE_STREAMS:
                        for _fac in self.comp._yard_facilities(town):
                            _stock = float(_fac.stock.get(_stream, 0.0))
                            _draw = RECYCLING_RECOVERY_RATE * _stock
                            if _draw > 0:
                                _fac.stock[_stream] = _stock - _draw
                                _fac.sold[_stream] = _fac.sold.get(
                                    _stream, 0.0) + _draw
                                _taken += _draw
                    recovered = _taken
                    # TC9: count the recovery per town, for the
                    # disposal identity in companies.py validate().
                    _rec = getattr(
                        self.comp, "recycled_recovered_by_town", None)
                    if _rec is None:
                        _rec = self.comp.recycled_recovered_by_town = {}
                    _rec[town] = _rec.get(town, 0.0) + recovered
                    # Lumber+metal warehouse lane: the recovered
                    # lumber+metal lands in the town's FIRST
                    # operating warehouse that can hold the good,
                    # capped by remaining capacity -- never back
                    # in the country pool (P2 rule 1). The
                    # placed qty is recorded on the facility as
                    # recycled inflow (B5 identity term); the
                    # unplaced remainder is recorded, never
                    # silently dropped.
                    for _g in ("lumber", "metal"):
                        _qty = recovered * 0.5
                        for _fac in self.cw.facilities_in_town(
                                town, _g):
                            _room = (
                                self.cw.warehouse_capacity_remaining(
                                    _fac, _g))
                            _place = min(_qty, _room)
                            if _place > 0:
                                _fac.stock[_g] = float(
                                    _fac.stock.get(_g, 0.0)) + _place
                                _fac.recycled[_g] = _fac.recycled.get(
                                    _g, 0.0) + _place
                                _qty -= _place
                            if _qty <= 0:
                                break
                        if _qty > 0:
                            self.cw._recycling_credit_gaps.append({
                                "day": self.day, "town": town,
                                "good": _g, "unplaced": _qty})
        self.events.append(
            f"day {self.day}: TECH UNLOCKED {tech.name} ({tech.branch}): "
            f"{tech.effect}")

    def _advance_one_telecom(self, town, node, day,
                             allow_defer: bool = True) -> str:
        """Advance one building telecom node a day; returns
        "advanced" | "stalled" | "deferred". Lumber+metal
        warehouse lane (Q1 rule 9): lumber + metal are bought
        from the town's warehouses (a real sale at clearing +
        delivery fee), not drawn from the country pool. No
        warehouse stock -> the premises defers (no stall
        recorded) when allow_defer; the $500 seed is paid on the
        first successful draw day (Q2b "hold seed"). Body is the
        former step() building branch, unchanged for non-deferred
        paths. (The telecom steps after the market buy, so its
        retry is the next day's own step; the deferral only
        keeps the stock-out day out of the stall count.)"""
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
            # post-buy retry instead of stalling (the telecom
            # steps after the market buy, so a same-day retry is
            # normally stale-skipped by the market; its next own
            # step retries). No stall is recorded on deferral.
            if allow_defer:
                self.cw._defer_warehouse_draw("CommunicationLayer",
                                            node.company_id)
                return "deferred"
            node.premises_stalled_days += 1
            return "stalled"
        # Capital-pool replacement: the town government pays
        # the $200/3-per-day premises (uncapped), recorded as a
        # "premises" row.
        _pgov = f"town_{town.lower()}"
        _pb, _pa = self.cw._debit_sponsor(
            "government", _pgov, town, 200.0 / 3.0)
        self.cw.record_sponsor_decision(
            day=self.day, site_id=node.company_id,
            site_kind="telecom", town=town,
            country_id=self.cw._country_of_town(town), permit_id="",
            sponsor_id=_pgov, sponsor_kind="government",
            rule_fired="government-primary",
            decision_kind="premises", amount=200.0 / 3.0,
            sponsor_cash_before=_pb, sponsor_cash_after=_pa,
            formed_reason="")
        if not node.seed_paid:
            # Capital-pool replacement: the town government pays
            # the $500 seed in full (uncapped), recorded as a
            # "seed" row. The node's company receives it.
            _tb, _ta = self.cw._debit_sponsor(
                "government", _pgov, town, 500.0)
            self.registry.companies[node.company_id].cash += 500.0
            self.cw.record_sponsor_decision(
                day=self.day, site_id=node.company_id,
                site_kind="telecom", town=town,
                country_id=self.cw._country_of_town(town), permit_id="",
                sponsor_id=_pgov, sponsor_kind="government",
                rule_fired="government-primary",
                decision_kind="seed", amount=500.0,
                sponsor_cash_before=_tb, sponsor_cash_after=_ta,
                formed_reason="")
            node.seed_paid = True
        self.cw.draw_from_warehouses(
            town, "lumber", 2.0, "company", node.company_id)
        self.cw.draw_from_warehouses(
            town, "metal", 1.0, "company", node.company_id)
        self.cw.draw_from_warehouses(
            town, "housing_material", 2.0, "company", node.company_id)
        node.premises_days_remaining -= 1
        if node.premises_days_remaining <= 0:
            comp = self.registry.companies[node.company_id]
            lab, sk = self.svc._hire_staff(
                town, TELECOM_STAFF, 0.30)
            comp.staff_lab, comp.staff_skilled = lab, sk
            comp.staff = lab + sk
            comp.workforce = comp.staff
            comp.capacity = (comp.staff * TELECOM_RATE
                             * self.capacity_multiplier)
            node.status = "operating" if comp.staff > 0 else "closed"
            node.formed_day = day
            self.events.append(
                f"day {day}: telecom operating in {town}: "
                f"staff {comp.staff:.0f}, capacity "
                f"{comp.capacity:.0f} units/day")
        return "advanced"

    def _retry_deferred_warehouse_draw(self, record) -> str:
        """Retry one deferred TELECOM draw with allow_defer=False
        (a lumber/metal short now is a real stall). The telecom
        steps after the market buy, so a same-day retry is
        normally stale-skipped by the market (its next own step
        retries); this method exists so the market retry resolves
        the world uniformly."""
        node = next((n for n in self.nodes
                     if n.company_id == record.get("entity_id", "")), None)
        if node is None:
            return "stalled"
        return self._advance_one_telecom(node.town, node,
                                         record.get("day", self.day),
                                         allow_defer=False)

    # -- one day ------------------------------------------------------
    def _country_of_town(self, town: str) -> str:
        """GP-A (GP18): country id of a town, "" when unresolvable.
        The CountryRegistry lives behind gov (self.registry is the
        CompanyRegistry — it has no country_of_town)."""
        gov = getattr(self, "gov", None)
        reg = gov._registry() if gov is not None \
            and hasattr(gov, "_registry") else None
        if reg is None:
            return ""
        fn = getattr(reg, "country_of_town", None)
        if fn is None:
            return ""
        return fn(town) or ""

    def _emission_towns(self) -> List[str]:
        """GP5-r0: emission town universe = registry towns_in_order()
        (entry order; a 1-entry registry gives TOWNS exact order),
        fallback TOWNS when the registry is unresolvable. Lane1
        (Stage A panel 2026-12-28): telecom, delay and recycling
        loops use the same registry universe."""
        gov = getattr(self, "gov", None)
        reg = gov._registry() if gov is not None \
            and hasattr(gov, "_registry") else None
        if reg is None:
            return list(TOWNS)
        fn = getattr(reg, "towns_in_order", None)
        if fn is None:
            return list(TOWNS)
        towns = fn()
        return list(towns) if towns else list(TOWNS)

    def step(self, day: int) -> None:
        self.day = day
        towns = self._emission_towns()
        # Lane1: every registry town carries a live delay from its
        # first stepped day (init seeds first-entry TOWNS only;
        # the registry may not resolve at construction).
        for town in towns:
            self.delay_days.setdefault(town, 1)
        # Telecom formation / operation (mirrors utilities).
        for town in towns:
            ops_here = sum(1 for e in self.cw.operations.values()
                           if e.town == town)
            node = next((n for n in self.nodes if n.town == town), None)
            if node is not None and node.status == "closed":
                self.nodes.remove(node)
                self.proto_days[town] = 0
                node = None
            if node is None:
                if ops_here >= 5:
                    self.proto_days[town] = self.proto_days.get(town, 0) + 1
                    if self.proto_days[town] >= 3:
                        gov = self.gov.governments.get(
                            f"town_{town.lower()}")
                        comp = Company(
                            entity_id=self.registry._next_id("company"),
                            name=f"{town} Telecom",
                            town=town, kind="telecom",
                            sector="telecom", formed_day=day)
                        self.registry.add(comp)
                        node = TelecomNode(town=town,
                                           company_id=comp.entity_id,
                                           proto_day=day)
                        self.nodes.append(node)
                        self.events.append(
                            f"day {day}: telecom premises building in "
                            f"{town} (town government funded)")
                continue
            if node.status == "building":
                self._advance_one_telecom(town, node, day)
                continue
            if node.status != "operating":
                continue
            comp = self.registry.companies[node.company_id]
            demand = self._telecom_demand(town)
            delivered = min(comp.capacity, demand)
            revenue = delivered * TELECOM_PRICE
            # Wage backbone: town's operative blended wage
            # (was a literal $2.00 a constant grep misses).
            wages = comp.staff * _wage_for(self.cw, town)
            maintenance = 5.0
            comp.cash += revenue - wages - maintenance
            comp.revenue_total += revenue
            comp.wages_total += wages
            shadow_wage(self, town, "telecom", getattr(comp, "entity_id", ""), wages, comp.staff, "published_blended")
            self.comp._levy_taxes(comp, revenue - wages - maintenance,
                                  wages, 0.0)
            comp.delivered_total += delivered
            comp.demand_total += demand
            node.delivered_today = delivered
            node.demand_today = demand
            node.billed_total += revenue
            if comp.cash < 0:
                comp.negative_days += 1
                if comp.negative_days >= 5:
                    node.status = "closed"
                    comp.status = "closed"
                    led = self.cw.ledgers.get(town)
                    if led is not None:
                        led.employed_lab = max(
                            0.0, led.employed_lab - comp.staff_lab)
                        led.employed_skilled = max(
                            0.0, led.employed_skilled - comp.staff_skilled)
                    self.events.append(
                        f"day {day}: telecom in {town} closed insolvent")
            else:
                comp.negative_days = 0
        # Research projects.
        for key, tech in self.technologies.items():
            if tech.unlocked_day is not None:
                continue
            proj = self.projects[key]
            if not self._prereqs_met(tech):
                continue
            if proj.lag_started:
                proj.lag_remaining -= 1
                if proj.lag_remaining <= 0:
                    tech.unlocked_day = day
                    self._apply_effect(tech)
                continue
            proj.output += RESEARCH_RATE
            if proj.output >= tech.threshold:
                proj.lag_started = True
                proj.lag_remaining = RESEARCH_LAG_DAYS
        # Delay + signals (after research, so a broadband unlock
        # today lowers today's delay, measurably).
        for town in towns:
            node = next((n for n in self.nodes if n.town == town), None)
            share = 0.0
            if node is not None and node.status == "operating" \
                    and node.demand_today > 0:
                share = max(0.0, (node.demand_today - node.delivered_today)
                            / node.demand_today)
            self.delay_days[town] = delay_for(self.unlocked(), share)
        # Emit signals to other towns; deliver due signals.
        faction_vals = list(self.gov.factions.values()) if hasattr(
            self.gov, "factions") else []
        faction_signal = (sum(f["influence"] for f in faction_vals)
                          / len(faction_vals)) if faction_vals else 0.0
        price_signal = 0.0
        operating = [l for l in self.base.listings
                     if l.status == "listed"] if hasattr(
                         self.base, "listings") else []
        if operating:
            price_signal = sum(l.price for l in operating) / len(operating)
        emission_towns = self._emission_towns()
        for town in emission_towns:
            for other in emission_towns:
                if other == town:
                    continue
                d = self.delay_days.get(town, 1)
                # GP-A (GP18): attribution on every emitted signal.
                sender = self._country_of_town(town)
                self.signals_queued.append(DelayedSignal(
                    day, day + d, town, other, "faction", faction_signal,
                    sender_actor=sender,
                    content_id=f"sig:faction:{day}:{town}:{other}:{self._sig_seq}",
                    provenance=f"CommunicationLayer:{town}:{day}:delay={d}"))
                self._sig_seq += 1
                self.signals_queued.append(DelayedSignal(
                    day, day + d, town, other, "price", price_signal,
                    sender_actor=sender,
                    content_id=f"sig:price:{day}:{town}:{other}:{self._sig_seq}",
                    provenance=f"CommunicationLayer:{town}:{day}:delay={d}"))
                self._sig_seq += 1
        due = [s for s in self.signals_queued if s.day_delivered <= day]
        self.signals_delivered.extend(due)
        self.signals_queued = [s for s in self.signals_queued
                               if s.day_delivered > day]

    def validate(self):
        checks: List[str] = []
        gaps: List[str] = []
        for node in self.nodes:
            if node.status == "operating":
                comp = self.registry.companies[node.company_id]
                checks.append(
                    f"telecom ({node.town}, operating): delivered "
                    f"{node.delivered_today:.1f} vs demand "
                    f"{node.demand_today:.1f} today, billed "
                    f"${node.billed_total:,.2f} total")
        for key, tech in self.technologies.items():
            if tech.unlocked_day is not None:
                checks.append(f"tech {tech.name} unlocked day "
                              f"{tech.unlocked_day}")
            else:
                proj = self.projects[key]
                checks.append(f"tech {tech.name} not unlocked: research "
                              f"output {proj.output:.1f}/{tech.threshold}")
        # Register-style check: no signal delivered before sent.
        for sig in self.signals_delivered:
            if sig.day_delivered < sig.day_sent:
                gaps.append("signal delivered before it was sent")
                break
        else:
            checks.append(f"delayed signals delivered: "
                         f"{len(self.signals_delivered)}, queued: "
                         f"{len(self.signals_queued)}")
        return checks, gaps
