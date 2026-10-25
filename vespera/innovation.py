"""Innovation / patents / R&D for Vespera, on top of the religion backbone.

WRAP, PLUS A DOCUMENTED ACCOUNTING BOUNDARY
---------------------------------------------
This layer WRAPS ``vespera/religion.py`` (and, through it,
economy / infrastructure / environment / safety-net /
education / health / emergency / wiring / vehicles /
security-forces / god-mode / central-bank / demographics /
reporting / corruption / expansion / media / transport /
property / insurance / housing / families / companies /
courts / unified backbone).  It follows the health /
education / religion pattern: facilities around a social
service, with premises, a training pipeline, a reconciled
budget, and measured outcomes — but it does NOT rewrite
backbone ledgers.

WHAT WAS MISSING, AND WHAT THIS ADDS
---------------------------------------
Before this layer, Valdris had academia research feeding
a tech tree (communication + recycling tiers proved, other
branches framework-only), but no R&D lab, no researcher
profession, no patent, no research project distinct from
that tech tree, and no licensing royalty.  A granted
patent could not change a company's productivity, and a
research breakthrough could not be measured except as a
tech-tree unlock.

This layer adds, per town (backbone towns plus operating
expansion settlements):
* An R&D lab as a general spec row, NOT a preset list of
  labs and NOT using any real lab, company, or patent
  name/number as if it were simulated.  A lab's identity
  is its town and its generated id.  Labs form from
  documented conditions (population and the education
  skill index where it reaches), with premises,
  researchers, equipment, and a reconciled budget.
  Funding is a government grant only, so no dollar is
  counted both as government and as company funding.
* Researchers as a trained profession: a 10-day
  pipeline, with quality from trained researchers
  (instructors) and a deterministic md5 offset.
  Researchers are aggregate counts by town, never named
  individuals (families are not named here, because the
  families layer does not name lab researchers).
* Research projects, distinct from the academia tech
  tree: one active project per operating lab at a time,
  cycling through generic branches — communication,
  materials_energy, health, transport — with a progress
  threshold, funding from the lab budget, and an outcome
  from a documented rule, not a scripted breakthrough:
    researcher effectiveness >= 0.60 -> breakthrough
    researcher effectiveness >= 0.35 -> incremental
    otherwise -> failure
  A breakthrough files a patent; an incremental result
  files none (it is still counted as a completed
  project); a failure files none.  Project progress is
  this layer's own counter and is NEVER added to the
  academia tech-tree research output, so a breakthrough
  is never double-counted as a tech-tree unlock.
* Patents as general spec rows, NOT a preset patent list
  and NOT using any real patent name or number as if it
  were simulated.  A patent is filed on a breakthrough,
  examined for 5 days, and granted or rejected by a
  documented novelty rule: novelty is a deterministic
  md5 offset in [0, 1) for the patent id, granted iff
  novelty >= 0.20.  A granted patent has a 360-day term
  (one sim year, as in reporting); while its term runs
  it earns a licensing royalty of $1.50/day to its lab;
  when the term ends it expires and stops earning.
  Holders are labs (holder_kind "lab", holder town =
  lab town) — companies and families are not named as
  holders here, because this layer does not transfer
  patent ownership into the companies registry or the
  families books.

BINDING EFFECTS — LAYER INDICES, NEVER BACKBONE WRITES
--------------------------------------------------------
Innovation changes a layer productivity index per town,
computed from this layer's own granted patents:
  productivity = 1.0 + min(0.20, 0.02 * granted_patents)
so a town with granted patents sits above the 1.0
baseline, capped at 1.20.  The backbone companies
registry, tech tree, and government treasuries are read
only where this layer reads them (never, in this layer's
case, beyond places/population/labour/skill) and are
never written; the "with patents" figure is this layer's
index, and the "without" figure is the 1.0 baseline, so
the effect is measured, not claimed as a backbone change.
Licensing royalties are this layer's cash, never added
to a backbone company total.

ACCOUNTING BOUNDARY (read this before claiming more)
------------------------------------------------------
Lab cash, grants, licensing, researchers, equipment,
projects, patents, and the productivity index are THIS
layer's ledgers, seeded as documented primitives (like
the hospital, school, and organisation seeds).  They are
never added to a backbone total, and backbone ledgers
are never mutated: staff are capped by the demographics
labour supply but are NOT subtracted from backbone
construction labour ledgers; town population, skill
index, and grievance are READ, never written; and
researchers/inventors are aggregate counts by town,
never named individuals.

No real LLM call, no voting, no god-mode interventions
in this run, no rollback, no second country (Valdris
only).  Determinism: hashlib.md5, never Python hash(),
for every threshold and timing.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from typing import Dict, List, Optional

from vespera.religion import ReligionWorld
from vespera.services import TOWNS, TOWN_POPULATION

PREMISES_DAYS = 3
RESEARCHER_TRAINING_DAYS = 10
RESEARCHER_WAGE = 3.0
GRANT_BASE = 30.0
GRANT_PER_RESEARCHER = 8.0
EQUIPMENT_BASE = 10
EQUIPMENT_PER_RESEARCHER = 5
MAINT_PER_EQUIPMENT = 0.20
PROJECT_THRESHOLD = 30.0
EXAMINATION_DAYS = 5
NOVELTY_GRANT_THRESHOLD = 0.20
PATENT_TERM_DAYS = 360
ROYALTY_PER_DAY = 1.50
DISTRESS_GRACE_DAYS = 10
FORMATION_DEMAND_THRESHOLD = 15.0
BRANCHES = ("communication", "materials_energy", "health", "transport")


def clamp(x: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, x))


def md5_offset(key: str) -> float:
    digest = hashlib.md5(key.encode("utf-8")).hexdigest()
    return int(digest[:8], 16) / 0xFFFFFFFF


@dataclass
class ResearcherCohort:
    count: int
    entered_day: int
    quality: float = 0.85


@dataclass
class Lab:
    lab_id: str
    town: str
    status: str = "building"  # building | operating | closed
    formed_day: Optional[int] = None
    operating_day: Optional[int] = None
    premises_days_remaining: int = PREMISES_DAYS
    researchers_trained: float = 0.0
    researchers_target: float = 0.0
    trainees: List[ResearcherCohort] = field(default_factory=list)
    researchers_quality_total: float = 0.0
    researchers_graduates: int = 0
    equipment: int = EQUIPMENT_BASE
    cash: float = 0.0
    seed: float = 0.0
    grants_total: float = 0.0
    licensing_total: float = 0.0
    wages_total: float = 0.0
    maint_total: float = 0.0
    distress_days: int = 0
    next_branch_index: int = 0

    def researcher_ratio(self) -> float:
        if self.researchers_target <= 0:
            return 0.0
        return clamp(self.researchers_trained / self.researchers_target, 0.0, 1.0)

    def researcher_quality(self) -> float:
        if self.researchers_graduates <= 0:
            return 0.85
        return self.researchers_quality_total / self.researchers_graduates

    def researcher_effectiveness(self) -> float:
        eff = self.researcher_ratio() * self.researcher_quality()
        if self.status == "closed":
            eff = 0.0
        return round(clamp(eff, 0.0, 1.0), 4)

    def cash_identity_ok(self, tol: float = 1.0) -> bool:
        expected = (self.seed + self.grants_total + self.licensing_total
                    - self.wages_total - self.maint_total)
        return abs(self.cash - expected) <= tol


@dataclass
class Project:
    project_id: str
    lab_id: str
    town: str
    branch: str
    progress: float = 0.0
    threshold: float = PROJECT_THRESHOLD
    status: str = "active"  # active | completed
    outcome: Optional[str] = None  # breakthrough | incremental | failure
    started_day: Optional[int] = None
    completed_day: Optional[int] = None


@dataclass
class Patent:
    patent_id: str
    lab_id: str
    town: str
    branch: str
    holder_kind: str = "lab"
    filed_day: Optional[int] = None
    status: str = "pending"  # pending | granted | rejected | expired
    novelty: float = 0.0
    examination_days_remaining: int = EXAMINATION_DAYS
    granted_day: Optional[int] = None
    term_remaining: int = PATENT_TERM_DAYS
    royalties_total: float = 0.0


class InnovationWorld:
    """ReligionWorld + R&D labs, research projects, patents."""

    def __init__(self, seed: int = 20261024):
        self.seed = seed
        self.day = 0
        self.base = ReligionWorld(seed=seed)
        self.cw = self.base.cw
        self.events: List[str] = []
        self.labs: Dict[str, Lab] = {}
        self.projects: Dict[str, Project] = {}
        self.patents: Dict[str, Patent] = {}
        self._counter = 0
        self._project_counter = 0
        self._patent_counter = 0
        self._first_events: set = set()
        self._formed_towns: set = set()
        self.productivity_by_town: Dict[str, float] = {}

    def _find_attr(self, attr: str):
        obj = self.base
        seen = set()
        while obj is not None and id(obj) not in seen:
            seen.add(id(obj))
            if hasattr(obj, attr):
                return getattr(obj, attr)
            obj = getattr(obj, "base", None)
        return None

    def _find_obj(self, type_name: str):
        obj = self.base
        seen = set()
        while obj is not None and id(obj) not in seen:
            seen.add(id(obj))
            if type(obj).__name__ == type_name:
                return obj
            obj = getattr(obj, "base", None)
        return None

    def _next_id(self, prefix: str) -> str:
        self._counter += 1
        return f"{prefix}_{self._counter:04d}"

    def _event_once(self, key: str, text: str) -> None:
        if key not in self._first_events:
            self._first_events.add(key)
            self.events.append(text)

    # -- places / read-only backbone reads ---------------------------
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

    def _labour_cap(self, town: str) -> float:
        try:
            return float(self.base._labour_cap(town))
        except Exception:
            return float(self._place_population(town) * 0.45)

    def _skill_index(self, town: str) -> float:
        edu = self._find_obj("EducationWorld")
        if edu is not None:
            try:
                return float(edu.skill_index_by_town().get(town, 0.0))
            except Exception:
                pass
        return 0.0

    def _formation_demand(self, town: str) -> float:
        pop = self._place_population(town)
        return pop * 0.02 + self._skill_index(town) * 10.0

    # -- formation -----------------------------------------------------
    def _ensure_labs(self) -> None:
        for town in self.places():
            if town in self._formed_towns:
                continue
            demand = self._formation_demand(town)
            if demand < FORMATION_DEMAND_THRESHOLD:
                continue
            pop = self._place_population(town)
            is_settlement = town not in TOWN_POPULATION
            seed = 1500.0 if is_settlement else 3000.0
            lab = Lab(
                lab_id=self._next_id("lab"), town=town,
                researchers_target=max(2.0, float(int(pop // 3000))),
                cash=float(seed), seed=float(seed))
            self.labs[lab.lab_id] = lab
            self._formed_towns.add(town)
            self.events.append(
                f"Day {self.day}: lab formed in {town} "
                f"(demand {demand:.1f}, researchers target "
                f"{lab.researchers_target:.0f})")

    def _start_project(self, lab: Lab) -> Project:
        branch = BRANCHES[lab.next_branch_index % len(BRANCHES)]
        lab.next_branch_index += 1
        self._project_counter += 1
        proj = Project(
            project_id=f"proj_{self._project_counter:04d}",
            lab_id=lab.lab_id, town=lab.town, branch=branch,
            started_day=self.day)
        self.projects[proj.project_id] = proj
        return proj

    def _active_project(self, lab: Lab) -> Optional[Project]:
        for proj in self.projects.values():
            if proj.lab_id == lab.lab_id and proj.status == "active":
                return proj
        return None

    def _complete_project(self, lab: Lab, proj: Project) -> None:
        eff = lab.researcher_effectiveness()
        if eff >= 0.60:
            outcome = "breakthrough"
        elif eff >= 0.35:
            outcome = "incremental"
        else:
            outcome = "failure"
        proj.status = "completed"
        proj.outcome = outcome
        proj.completed_day = self.day
        self._event_once(
            f"first_{outcome}",
            f"Day {self.day}: first {outcome} research outcome "
            f"in {lab.town} ({proj.branch})")
        if outcome == "breakthrough":
            self._patent_counter += 1
            patent = Patent(
                patent_id=f"pat_{self._patent_counter:04d}",
                lab_id=lab.lab_id, town=lab.town, branch=proj.branch,
                filed_day=self.day,
                novelty=md5_offset(f"patent:{self._patent_counter}"))
            self.patents[patent.patent_id] = patent

    # -- premises / training / budget / research / patents ------------
    def _advance_lab(self, lab: Lab) -> None:
        if lab.status == "building":
            lab.premises_days_remaining -= 1
            if lab.premises_days_remaining <= 0:
                lab.status = "operating"
                lab.operating_day = self.day
                self._event_once(
                    f"operating_{lab.town}",
                    f"Day {self.day}: R&D lab operating in {lab.town} "
                    f"(researchers target {lab.researchers_target:.0f})")
            return
        if lab.status != "operating":
            return
        # Researcher training: graduates after 10 days.
        for cohort in list(lab.trainees):
            if self.day - cohort.entered_day >= RESEARCHER_TRAINING_DAYS:
                lab.researchers_trained += cohort.count
                lab.researchers_quality_total += cohort.count * cohort.quality
                lab.researchers_graduates += cohort.count
                lab.trainees.remove(cohort)
        in_training = sum(c.count for c in lab.trainees)
        need = lab.researchers_target - lab.researchers_trained - in_training
        if need > 0:
            cap = self._labour_cap(lab.town)
            recruits = min(int(need), 2, max(0, int(cap // 100)))
            if recruits > 0:
                quality = clamp(0.70 + 0.20 * lab.researcher_ratio()
                                + 0.10 * md5_offset(
                                    f"{lab.town}:lab:{self.day}"),
                                0.0, 1.0)
                lab.trainees.append(ResearcherCohort(
                    count=recruits, entered_day=self.day, quality=quality))
        lab.equipment = EQUIPMENT_BASE + EQUIPMENT_PER_RESEARCHER * int(
            lab.researchers_trained)
        # Budget: government grant in, wages and maintenance out,
        # plus licensing royalties from granted patents in term.
        grant = GRANT_BASE + GRANT_PER_RESEARCHER * lab.researchers_trained
        wages = lab.researchers_trained * RESEARCHER_WAGE
        maint = lab.equipment * MAINT_PER_EQUIPMENT
        licensing = 0.0
        for patent in list(self.patents.values()):
            if patent.lab_id != lab.lab_id:
                continue
            if patent.status == "pending":
                patent.examination_days_remaining -= 1
                if patent.examination_days_remaining <= 0:
                    if patent.novelty >= NOVELTY_GRANT_THRESHOLD:
                        patent.status = "granted"
                        patent.granted_day = self.day
                        self._event_once(
                            f"first_granted",
                            f"Day {self.day}: first patent granted "
                            f"in {lab.town} ({patent.branch})")
                    else:
                        patent.status = "rejected"
            elif patent.status == "granted":
                if patent.term_remaining > 0:
                    licensing += ROYALTY_PER_DAY
                    patent.royalties_total += ROYALTY_PER_DAY
                    patent.term_remaining -= 1
                    if patent.term_remaining <= 0:
                        patent.status = "expired"
        lab.grants_total += grant
        lab.licensing_total += licensing
        lab.wages_total += wages
        lab.maint_total += maint
        lab.cash += grant + licensing - wages - maint
        # Research: one active project at a time, cycling branches.
        proj = self._active_project(lab)
        if proj is None:
            proj = self._start_project(lab)
        rate = 1.0 + 3.0 * lab.researcher_effectiveness()
        proj.progress += rate
        if proj.progress >= proj.threshold:
            self._complete_project(lab, proj)
        # Distress: 10 consecutive days of negative cash closes it.
        if lab.cash < 0:
            lab.distress_days += 1
        else:
            lab.distress_days = 0
        if lab.distress_days >= DISTRESS_GRACE_DAYS:
            lab.status = "closed"
            self.events.append(
                f"Day {self.day}: lab closed in {lab.town} "
                f"(distress: cash negative 10 consecutive days)")

    def _update_productivity(self) -> None:
        for town in self.places():
            granted = sum(
                1 for p in self.patents.values()
                if p.town == town and p.status in ("granted", "expired"))
            self.productivity_by_town[town] = round(
                1.0 + min(0.20, 0.02 * granted), 4)

    # -- step / run ------------------------------------------------------
    def step(self) -> None:
        self.base.step()
        self.day = self.base.day
        self._ensure_labs()
        for lab in list(self.labs.values()):
            self._advance_lab(lab)
        self._update_productivity()

    def run(self, days: int) -> "InnovationWorld":
        for _ in range(days):
            self.step()
        return self

    # -- totals / validation ----------------------------------------------
    def operating(self) -> List[Lab]:
        return [l for l in self.labs.values() if l.status == "operating"]

    def totals(self) -> Dict[str, float]:
        out: Dict[str, float] = {}
        ops = self.operating()
        out["labs_formed"] = float(len(self.labs))
        out["labs_operating"] = float(len(ops))
        out["labs_closed"] = float(sum(
            1 for l in self.labs.values() if l.status == "closed"))
        out["researchers_total"] = float(sum(
            l.researchers_trained for l in ops))
        out["researchers_graduates"] = float(sum(
            l.researchers_graduates for l in self.labs.values()))
        out["projects_started"] = float(len(self.projects))
        out["projects_completed"] = float(sum(
            1 for p in self.projects.values() if p.status == "completed"))
        out["projects_active"] = float(sum(
            1 for p in self.projects.values() if p.status == "active"))
        for outcome in ("breakthrough", "incremental", "failure"):
            out[f"projects_{outcome}"] = float(sum(
                1 for p in self.projects.values()
                if p.outcome == outcome))
        out["patents_filed"] = float(len(self.patents))
        for status in ("pending", "granted", "rejected", "expired"):
            out[f"patents_{status}"] = float(sum(
                1 for p in self.patents.values() if p.status == status))
        out["licensing_total"] = float(sum(
            p.royalties_total for p in self.patents.values()))
        out["grants_total"] = float(sum(
            l.grants_total for l in self.labs.values()))
        out["cash_total"] = float(sum(l.cash for l in ops))
        for branch in BRANCHES:
            out[f"breakthroughs_{branch}"] = float(sum(
                1 for p in self.projects.values()
                if p.branch == branch and p.outcome == "breakthrough"))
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
        for lab in self.labs.values():
            if not lab.cash_identity_ok():
                gaps.append(f"lab {lab.lab_id} ({lab.town}): "
                            f"cash ${lab.cash:,.2f} breaks identity")
        filed = len(self.patents)
        accounted = sum(
            1 for p in self.patents.values()
            if p.status in ("pending", "granted", "rejected", "expired"))
        if filed != accounted:
            gaps.append(f"patents filed {filed} != accounted {accounted}")
        started = len(self.projects)
        accounted_p = sum(
            1 for p in self.projects.values()
            if p.status in ("active", "completed"))
        if started != accounted_p:
            gaps.append(f"projects started {started} != accounted {accounted_p}")
        lic = sum(p.royalties_total for p in self.patents.values())
        lic_labs = sum(l.licensing_total for l in self.labs.values())
        if abs(lic - lic_labs) > 1.0:
            gaps.append(f"licensing patents ${lic:,.2f} != labs "
                        f"${lic_labs:,.2f}")
        for town, prod in self.productivity_by_town.items():
            if not (1.0 <= prod <= 1.20):
                gaps.append(f"productivity {town} {prod} outside [1.0, 1.20]")
        checks.append(
            f"innovation: {len(self.operating())} operating labs, "
            f"{sum(l.researchers_trained for l in self.operating()):,.0f} "
            f"researchers, {sum(1 for p in self.projects.values() if p.status == 'completed')} "
            f"projects completed, "
            f"{sum(1 for p in self.patents.values() if p.status in ('granted', 'expired'))} "
            f"patents granted, ${lic:,.2f} licensing")
        return (passed and not gaps), checks, gaps
