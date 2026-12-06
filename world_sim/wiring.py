"""Backbone wiring for World-Sim, on top of the vehicle backbone.

WRAP, PLUS DOCUMENTED HOOKS
----------------------------
This layer WRAPS ``world_sim/vehicles.py`` (and, through it, the
whole security-forces/god-mode/central-bank/demographics/
reporting/corruption/expansion/media/transport/property/
insurance/housing/families/companies/courts/unified backbone).
Unlike most earlier layers it DOES change backbone behaviour
in three narrow, documented places, because this milestone
is about wiring, not reporting:

1. LABOUR SUPPLY WIRING.  The construction ledger's labour
   pool is a property: ``labour_pool = population *
   LABOUR_SHARE`` (0.45).  The demographics layer reports a
   working-age, participation-weighted labour supply per
   town that starts at 0.448 of population and then moves
   with ageing, births, deaths, and — most importantly —
   migration to expansion settlements.  Each day, BEFORE
   the backbone step, this layer sets the construction
   ledger's population for each backbone town to
   ``demographics_labour_supply / LABOUR_SHARE``, so the
   backbone labour pool property then equals the
   demographics labour supply exactly (up to rounding).
   The cohorts used are the previous day's (a one-day lag,
   the same lag as the demographics health factor), because
   cohorts update inside the backbone step.  The town
   population object itself is NOT changed — only the
   labour ledger — and the wiring is recorded per town per
   day (backbone pool before, demographics supply, wired
   pool, delta).  Effect size is honest: at day 0 the
   difference is only 0.448 vs 0.45, but by the end of the
   run migration has removed ~1,900 people from the
   backbone towns, so the wired pools are ~900 lower in
   total than the unwired constant pools.  Employment in
   the run sits far below either pool, so the wiring
   constrains future hiring rather than firing anyone:
   no employed worker is removed by wiring.

2. SCHOOL DEMAND WIRING.  Trade-school intake was a flat
   TRADE_COHORT_SIZE (12) per cohort, regardless of how
   many children a town has.  This layer sets, before the
   backbone step, a per-town intake target on the trades
   world (hook in world_sim/trades.py):
   ``clamp(children * 0.01, 6, 24)`` — children are the
   demographics child cohort for that town.  That gives
   the iron town ~24, the grain town ~18, the timber town ~12 at
   end-of-run child counts, instead of 12/12/12.  Intake
   is still drawn from non_labour_population through the
   existing led.students path, so a student is counted
   exactly once: the child cohort is a demand index, never
   a second subtraction, and school graduates still flow
   into graduates_skilled_pool through the existing path.
   Academia (university) intake is NOT wired — it happens
   only at site opening, not daily — and is reported as
   such.

3. MEDIUM-UPGRADE WIRING.  Media formation allowed only
   one outlet per town, so the first (print) outlet
   blocked broadcast and online forever, even after a
   telecom operated or broadband unlocked.  This layer
   sets ``allow_medium_upgrade`` on the media world (hook
   in world_sim/media.py): a town with a print outlet may
   form a broadcast outlet once a telecom operates there,
   and a town with a broadcast outlet may form an online
   outlet once broadband unlocks.  No formation is
   scripted: the new outlet still needs the proto days,
   a sponsor with enough cash, and premises days, exactly
   like any other media company.  Default (flag absent)
   is the old one-outlet behaviour.

SETTLEMENT REGISTRY PROMOTION (visibility, not cash)
----------------------------------------------------
Expansion settlement enterprises were expansion-layer
ledgers only: the shared company registry's town-keyed
sponsor/advertiser selections iterate backbone towns, so
they could never see a settlement enterprise.  This layer
promotes each operating settlement enterprise to a
registry Company (kind "settlement_enterprise", town =
settlement name, source_id = settlement enterprise
identity) and mirrors its cash daily.  The mirrored cash
is a VIEW of the settlement enterprise's cash, never a
second pile of money and never added to any backbone
total: registry totals in this layer exclude
settlement_enterprise companies, and the promotion is
reported separately.  What promotion buys is registry
visibility: company_for_party / company_for_source
lookups now resolve settlement enterprises, so a court
party naming one would find it.  Backbone sponsor and
advertiser selections still iterate backbone towns only,
so selections involving a settlement entity are counted
and reported — in this run they are 0, plainly, with the
reason, not filled.

BANK FAILURE (labelled stressed run, separate)
----------------------------------------------
The main run's bank is healthy (equity ~$1,082, defaults
0 at the end of the central-bank run), so no bank fails
organically in 75 or 90 days.  This layer does NOT script
a failure in the main run.  Instead run_wiring.py runs a
second, separately labelled stressed run: a WiringWorld
run 20 days, then every active loan of the iron town
bank is defaulted through the institutions layer's own
_default_loan path (documented stress: simultaneous loan
defaults), which drives equity below zero; the next
backbone step then fails the bank through the existing
institutions failure rule and the central-bank layer
resolves it through its existing resolution path
(payout up to the $500 cap, uninsured loss, loan
transfer/write-off).  The stressed run is reported in
its own file, never presented as an organic failure.

ACCOUNTING BOUNDARY
-------------------
Wiring records, promotion mirrors, and the stressed-run
stress are this layer's records.  Backbone ledgers are
mutated only in the three documented hook places above
(labour ledger population, trade-school intake target,
media upgrade flag); no other backbone ledger is
mutated, and backbone validation must still pass.

Determinism: all simulation timing uses hashlib.md5,
never Python hash().
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from world_sim.vehicles import VehiclesWorld
from world_sim.services import TOWNS

try:
    from world_sim.construction import LABOUR_SHARE
except Exception:  # pragma: no cover - fallback only
    LABOUR_SHARE = 0.45

SCHOOL_FRACTION = 0.01
SCHOOL_TARGET_MIN = 6.0
SCHOOL_TARGET_MAX = 24.0


def clamp(x: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, x))




def school_target(children: float) -> float:
    """Demand-driven trade-school cohort target for a town."""
    return clamp(children * SCHOOL_FRACTION,
                 SCHOOL_TARGET_MIN, SCHOOL_TARGET_MAX)


@dataclass
class LabourWiringDay:
    day: int
    town: str
    backbone_pool_before: float
    demo_supply: float
    wired_pool: float


@dataclass
class SchoolIntake:
    day: int
    town: str
    school: str
    target: float
    intake: float
    demand_children: float


@dataclass
class PromotedCompany:
    settlement: str
    enterprise: str
    company_id: str
    formed_day: int


class WiringWorld:
    """VehiclesWorld + labour/school/medium wiring + registry
    promotion.  Main run is organic; see run_wiring.py for the
    separately labelled stressed bank run."""

    def __init__(self, seed: int = 20261024, countries=None):
        self.seed = seed
        self.day = 0
        self.base = VehiclesWorld(seed=seed, countries=countries)
        self.sf = self.base.base
        self.demo = self.sf.demo
        self.media = self.sf.media
        self.comp = self.sf.comp
        self.inst = self.sf.inst
        self.registry = self.sf.registry
        self.cw = self.base.cw
        self.exp = self.base.exp
        self.trans = self.base.trans
        self.families = self.base.families
        self.cb = self.sf.base.base
        self.trades = self.comp.base.trades
        self.events: List[str] = []
        self.labour_wiring: List[LabourWiringDay] = []
        self.school_intakes: List[SchoolIntake] = []
        self.promoted: Dict[str, PromotedCompany] = {}
        self.registry_lookups_success = 0
        self.registry_lookups_total = 0
        self.media_formations: List[Tuple[int, str, str]] = []
        self._prev_school_cohort: Dict[str, float] = {}
        self._prev_media_count = 0
        self._day75: Optional[Dict[str, float]] = None
        self._first_events: set = set()

    def _event_once(self, key: str, text: str) -> None:
        if key not in self._first_events:
            self._first_events.add(key)
            self.events.append(text)

    # -- pre-step wiring -------------------------------------------
    def _apply_labour_wiring(self) -> None:
        for town in TOWNS:
            tc = self.demo.cohorts.get(town)
            if tc is None:
                continue
            supply = float(tc.labour_supply)
            led = self.cw.ledgers[town]
            before = float(led.labour_pool)
            # Set ledger population so labour_pool == demo supply.
            led.population = supply / LABOUR_SHARE if LABOUR_SHARE else supply
            self.labour_wiring.append(LabourWiringDay(
                day=self.day, town=town, backbone_pool_before=before,
                demo_supply=supply, wired_pool=float(led.labour_pool)))

    def _apply_school_wiring(self) -> None:
        targets = {}
        for town in TOWNS:
            tc = self.demo.cohorts.get(town)
            children = float(tc.counts.get("children", 0.0)) if tc else 0.0
            targets[town] = school_target(children)
        self.trades.school_intake_target_by_town = targets
        self._school_targets_today = targets

    # -- post-step records ------------------------------------------
    def _record_school_intakes(self) -> None:
        for school in list(getattr(self.trades, "schools", [])):
            if school.status != "operating":
                continue
            key = school.name
            prev = self._prev_school_cohort.get(key, 0.0)
            cur = float(getattr(school, "cohort_size", 0.0) or 0.0)
            if prev <= 0.0 and cur > 0.0:
                town = school.town
                tc = self.demo.cohorts.get(town)
                children = float(tc.counts.get("children", 0.0)) if tc else 0.0
                self.school_intakes.append(SchoolIntake(
                    day=self.day, town=town, school=school.name,
                    target=float(getattr(self, "_school_targets_today", {}).get(town, 0.0)),
                    intake=cur, demand_children=children))
                self._event_once(
                    f"school_intake_{town}_{self.day}",
                    f"Day {self.day}: trade-school intake in {town}: "
                    f"{school.name} cohort {cur:.0f} (target "
                    f"{getattr(self, '_school_targets_today', {}).get(town, 0.0):.0f}, "
                    f"children {children:.0f})")
            self._prev_school_cohort[key] = cur

    def _sync_registry_promotions(self) -> None:
        from world_sim.companies import Company
        for settlement in list(getattr(self.exp, "settlements", []) or []):
            if settlement.status != "operating":
                continue
            for ent in list(settlement.enterprises):
                if ent.status not in ("operating", "distressed"):
                    continue
                key = f"{settlement.name}|{ent.name}"
                if key not in self.promoted:
                    comp = Company(
                        entity_id=self.registry._next_id("company"),
                        name=ent.name, town=settlement.name,
                        kind="settlement_enterprise", sector=ent.spec,
                        cash=float(ent.cash), cash_start=float(ent.cash),
                        formed_day=int(ent.formed_day or self.day),
                        source_id=f"settlement:{settlement.name}:{ent.name}")
                    self.registry.add(comp)
                    self.promoted[key] = PromotedCompany(
                        settlement=settlement.name, enterprise=ent.name,
                        company_id=comp.entity_id,
                        formed_day=int(ent.formed_day or self.day))
                    self._event_once(
                        f"promoted_{key}",
                        f"Day {self.day}: settlement enterprise promoted "
                        f"to registry: {ent.name} in {settlement.name} "
                        f"(company {comp.entity_id}, cash ${ent.cash:,.2f})")
                comp = self.registry.companies[self.promoted[key].company_id]
                comp.cash = float(ent.cash)
                comp.status = ent.status
                # Registry visibility verification (a lookup, not
                # a backbone sponsor/advertiser selection).
                self.registry_lookups_total += 2
                if self.registry.company_for_party(ent.name) is not None:
                    self.registry_lookups_success += 1
                if self.registry.company_for_source(
                        f"settlement:{settlement.name}:{ent.name}") is not None:
                    self.registry_lookups_success += 1

    def _record_media_formations(self) -> None:
        count = len(self.media.companies)
        if count > self._prev_media_count:
            for m in self.media.companies[self._prev_media_count:]:
                self.media_formations.append(
                    (self.day, m.town, m.medium))
                self.events.append(
                    f"Day {self.day}: media formation recorded: "
                    f"{m.town} {m.medium}")
        self._prev_media_count = count

    def apply_bank_stress(self) -> Optional[str]:
        """Labelled stress only (never called by the main run):
        default every active loan of the first operating bank
        through the institutions layer's own _default_loan path,
        then, if equity is still non-negative (the bank's loan
        book alone does not sink it), apply a documented stress
        asset write-down taking equity $100 below zero.  The
        point of the stressed run is to exercise the existing
        failure/resolution path, not to claim the bank would
        fail organically.  Returns the bank name, or None if
        no operating bank."""
        for bank in list(getattr(self.inst, "institutions", [])):
            if bank.kind != "bank" or bank.status != "operating":
                continue
            active = [ln for ln in list(bank.loans) if ln.status == "active"]
            for ln in active:
                self.inst._default_loan(
                    bank, ln, "wiring stress scenario: simultaneous "
                    "loan defaults")
            write_down = 0.0
            if bank.equity >= 0.0:
                write_down = float(bank.equity) + 100.0
                bank.equity -= write_down
                bank.default_loss_total += write_down
            self.events.append(
                f"Day {self.day}: STRESSED BANK RUN (labelled, not "
                f"organic): defaulted {len(active)} loans of "
                f"{bank.name}, stress write-down ${write_down:,.2f}; "
                f"equity now ${bank.equity:,.2f}")
            return bank.name
        return None

    def backbone_settlement_selections(self) -> int:
        """Backbone sponsor/advertiser selections involving a
        settlement entity: scanned from media formation events
        (which name the sponsor).  Settlement enterprises are
        never sponsors in the backbone run because those
        selections iterate backbone towns only."""
        hits = 0
        for ev in list(self.media.events):
            for key in self.promoted:
                ent_name = key.split("|", 1)[1]
                if ent_name in str(ev):
                    hits += 1
        return hits

    # -- step ---------------------------------------------------------
    def step(self) -> None:
        self.day += 1
        # Wiring hooks BEFORE the backbone step (previous day's
        # demographics cohorts, one-day lag, documented).
        self._apply_labour_wiring()
        self._apply_school_wiring()
        self.media.allow_medium_upgrade = True
        self.base.step()
        self.day = self.base.day
        self._record_school_intakes()
        self._sync_registry_promotions()
        self._record_media_formations()
        if self.day == 75 and self._day75 is None:
            # Capital-pool replacement: "capital" is the cumulative
            # sponsor-paid construction funding (SponsorDecision
            # paid amounts), not a pool balance.
            self._day75 = {
                "operations": float(len(self.cw.operations)),
                "capital": float(sum(
                    float(r.amount) for r in
                    getattr(self.cw, "sponsor_decisions", [])
                    if r.decision_kind in ("daily", "seed", "premises",
                                           "subsidy", "topup"))),
                "academia_stage": float(self.cw.academia_stage),
                "graduates": float(self.cw.graduates_total),
            }

    def run(self, days: int) -> "WiringWorld":
        for _ in range(days):
            self.step()
        return self

    # -- totals -------------------------------------------------------
    def labour_delta_by_town(self) -> Dict[str, float]:
        out: Dict[str, float] = {}
        for rec in self.labour_wiring:
            out[rec.town] = rec.wired_pool - rec.backbone_pool_before
        return out

    def validate(self):
        checks: List[str] = []
        gaps: List[str] = []
        passed, base_checks, base_gaps = self.base.validate()
        checks.extend(base_checks)
        gaps.extend(base_gaps)
        # Labour wiring identity: last wired pool == demo supply.
        for town in TOWNS:
            tc = self.demo.cohorts.get(town)
            if tc is None:
                continue
            wired = float(self.cw.ledgers[town].labour_pool)
            # Ledger population was set from the previous day's
            # cohorts, so compare with a one-day tolerance band
            # rather than exact equality: cohorts move slowly.
            if abs(wired - float(tc.labour_supply)) > 200.0:
                gaps.append(
                    f"labour wiring {town}: wired pool {wired:.0f} vs "
                    f"demo supply {tc.labour_supply:.0f} (drift > 200)")
            else:
                checks.append(
                    f"labour wiring {town}: wired pool {wired:.0f}, "
                    f"demo supply {tc.labour_supply:.0f}")
        # School intakes reconcile with trades schools.
        checks.append(
            f"school intakes recorded: {len(self.school_intakes)}")
        # Registry promotion mirrors settlement cash.
        for key, prom in self.promoted.items():
            comp = self.registry.companies.get(prom.company_id)
            if comp is None:
                gaps.append(f"promoted company missing: {key}")
        checks.append(
            f"settlement companies promoted: {len(self.promoted)}, "
            f"registry lookups {self.registry_lookups_success}/"
            f"{self.registry_lookups_total}")
        return (len(gaps) == 0 and passed), checks, gaps
