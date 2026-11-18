"""Innovation / patents / R&D for World-Sim, on top of the religion backbone.

WRAP, PLUS A DOCUMENTED ACCOUNTING BOUNDARY
---------------------------------------------
This layer WRAPS ``world_sim/religion.py`` (and, through it,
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
Before this layer, the first entry had academia research feeding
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
are mutated ONLY by the TC6 labour debit: staff are debited
to the town labour ledger at intake (capped by free_lab /
free_skilled) and released on closure; town population, skill
index, and grievance are READ, never written; and
researchers/inventors are aggregate counts by town,
never named individuals.

No real LLM call, no voting, no god-mode interventions
in this run, no rollback, no second country (the first entry
only).  Determinism: hashlib.md5, never Python hash(),
for every threshold and timing.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from typing import Dict, List, Optional

from world_sim.religion import ReligionCultureWorld
from world_sim.services import TOWNS, TOWN_POPULATION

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
    # TC6 mirrors (design panel 4420-4429): amounts this lab has
    # debited from the town ledger (researchers skilled-only).
    # Debit at trainee intake, release on closure.
    hired_lab: float = 0.0
    hired_sk: float = 0.0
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
    """ReligionCultureWorld + R&D labs, research projects, patents."""

    def __init__(self, seed: int = 20261024, countries=None):
        self.seed = seed
        self.day = 0
        self.base = ReligionCultureWorld(seed=seed, countries=countries)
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
        # -- performance indexes (optimisation Tier A item 3, pure
        # engineering, no rule change) ---------------------------
        # patents_by_lab: per-lab patent lists in global insertion
        # order, so iterating one lab's list visits exactly the
        # patents the old all-patents loop visited for that lab,
        # in the same order. active_project_by_lab holds the one
        # active project per lab (code states one at a time).
        # granted_plus_expired_by_town only increments (a patent
        # is counted when granted; expiring keeps it counted),
        # which is exactly what _update_productivity counted.
        # The remaining counters are the totals() patent/project
        # figures, maintained at the mutation that changes them.
        # All containers are dicts/lists in insertion order,
        # never a set of strings, so determinism does not depend
        # on hash seed. Patents/projects are never deleted, so
        # these indexes only grow; pruning is Tier B, not here.
        self._patents_by_lab: Dict[str, List[Patent]] = {}
        self._active_project_by_lab: Dict[str, Project] = {}
        self._granted_plus_expired_by_town: Dict[str, int] = {}
        self._projects_completed = 0
        self._projects_active = 0
        self._projects_outcome: Dict[str, int] = {
            "breakthrough": 0, "incremental": 0, "failure": 0}
        self._patents_status: Dict[str, int] = {
            "pending": 0, "granted": 0, "rejected": 0, "expired": 0}
        self._licensing_total = 0.0
        self._breakthroughs_branch: Dict[str, int] = {
            b: 0 for b in BRANCHES}
        self._idx_counts = (0, 0)


    def _find_obj(self, type_name: str):
        obj = self.base
        seen = set()
        while obj is not None and id(obj) not in seen:
            seen.add(id(obj))
            if type(obj).__name__ == type_name:
                return obj
            obj = getattr(obj, "base", None)
        return None

    # -- performance indexes (Tier A item 3) ----------------------
    def _refresh_counts(self) -> None:
        """Mark indexes in sync after a tracked mutation.

        All tracked mutation paths (project start/complete, patent
        creation) call this, so a normal step never triggers a
        rebuild in _sync_indexes."""
        self._idx_counts = (len(self.patents), len(self.projects))

    def _rebuild_indexes(self) -> None:
        """Rebuild every index/counter from a full scan.

        Used only when _sync_indexes detects a divergence, or
        when a world unpickled from a pre-index checkpoint has
        no index attributes at all. Insertion order is preserved
        throughout, so a rebuilt index is identical to one
        maintained incrementally."""
        patents_by_lab: Dict[str, List[Patent]] = {}
        for patent in self.patents.values():
            patents_by_lab.setdefault(patent.lab_id, []).append(patent)
        active: Dict[str, Project] = {}
        for proj in self.projects.values():
            if proj.status == "active" and proj.lab_id not in active:
                active[proj.lab_id] = proj
        granted_town: Dict[str, int] = {}
        for patent in self.patents.values():
            if patent.status in ("granted", "expired"):
                granted_town[patent.town] = (
                    granted_town.get(patent.town, 0) + 1)
        status: Dict[str, int] = {
            "pending": 0, "granted": 0, "rejected": 0, "expired": 0}
        for patent in self.patents.values():
            if patent.status in status:
                status[patent.status] += 1
        outcome: Dict[str, int] = {
            "breakthrough": 0, "incremental": 0, "failure": 0}
        breakthroughs: Dict[str, int] = {b: 0 for b in BRANCHES}
        completed = 0
        active_count = 0
        for proj in self.projects.values():
            if proj.status == "completed":
                completed += 1
                if proj.outcome in outcome:
                    outcome[proj.outcome] += 1
                if (proj.outcome == "breakthrough"
                        and proj.branch in breakthroughs):
                    breakthroughs[proj.branch] += 1
            elif proj.status == "active":
                active_count += 1
        self._patents_by_lab = patents_by_lab
        self._active_project_by_lab = active
        self._granted_plus_expired_by_town = granted_town
        self._patents_status = status
        self._projects_completed = completed
        self._projects_active = active_count
        self._projects_outcome = outcome
        self._breakthroughs_branch = breakthroughs
        self._licensing_total = float(sum(
            p.royalties_total for p in self.patents.values()))
        self._refresh_counts()

    def _sync_indexes(self) -> None:
        """Rebuild indexes/counters only if they diverge.

        In a normal step the counts already match, so this is a
        few len() calls plus O(towns) and O(1) counter-sum
        checks. A direct append to patents/projects (unit tests
        do this, including tests that then call _advance_lab or
        _update_productivity directly) changes a length and
        triggers a rebuild, which is why those two methods sync
        first as well as step() and totals(). A direct field
        mutation of an existing patent or project outside a
        tracked path is NOT detected here (same limitation as
        religion's _sync_indexes); validate() still full-scans,
        so such a mutation is picked up there.
        Worlds unpickled from pre-index checkpoints have no
        index attributes and rebuild on first use."""
        try:
            patents_by_lab = self._patents_by_lab
            active = self._active_project_by_lab
            status = self._patents_status
            outcome = self._projects_outcome
            breakthroughs = self._breakthroughs_branch
            idx_counts = self._idx_counts
            projects_completed = self._projects_completed
            projects_active = self._projects_active
        except AttributeError:
            self._rebuild_indexes()
            return
        if ((len(self.patents), len(self.projects)) != idx_counts
                or sum(status.values()) != len(self.patents)
                or sum(
                    getattr(self, "_granted_plus_expired_by_town",
                            {}).values())
                != status.get("granted", 0) + status.get("expired", 0)
                or (projects_completed + projects_active)
                != len(self.projects)
                or sum(outcome.values()) != projects_completed
                or sum(breakthroughs.values())
                != outcome.get("breakthrough", 0)
                or len(active) != projects_active):
            self._rebuild_indexes()

    def _patents_for_lab(self, lab_id: str) -> List[Patent]:
        """Per-lab patent list, rebuilding indexes if absent.

        Used on the step path after step() has synced; this
        fallback only covers direct _advance_lab calls on a
        pre-index (unpickled) world."""
        patents_by_lab = getattr(self, "_patents_by_lab", None)
        if patents_by_lab is None:
            self._rebuild_indexes()
            patents_by_lab = self._patents_by_lab
        return patents_by_lab.get(lab_id, [])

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
        self._sync_indexes()
        self._active_project_by_lab[lab.lab_id] = proj
        self._projects_active += 1
        self._refresh_counts()
        return proj

    def _active_project(self, lab: Lab) -> Optional[Project]:
        active = getattr(self, "_active_project_by_lab", None)
        if active is None:
            self._rebuild_indexes()
            active = self._active_project_by_lab
        proj = active.get(lab.lab_id)
        if proj is not None and proj.status == "active":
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
        self._sync_indexes()
        self._active_project_by_lab.pop(lab.lab_id, None)
        self._projects_active -= 1
        self._projects_completed += 1
        if outcome in self._projects_outcome:
            self._projects_outcome[outcome] += 1
        if outcome == "breakthrough" and proj.branch in (
                self._breakthroughs_branch):
            self._breakthroughs_branch[proj.branch] += 1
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
            self._patents_by_lab.setdefault(lab.lab_id, []).append(patent)
            self._patents_status["pending"] += 1
        self._refresh_counts()

    # -- premises / training / budget / research / patents ------------
    def _advance_lab(self, lab: Lab) -> None:
        # Sync first: direct appends to patents (existing tests do
        # this, then call _advance_lab directly) must be indexed
        # before the per-lab loop runs. Normally a no-op check.
        self._sync_indexes()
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
            # TC6 E7: researchers are skilled-only; the debit reads
            # the ledger's free_skilled fresh (never the supply cap,
            # whose //100 is dead). Free near 0 -> 0, never 1.
            led = self.cw.ledgers.get(lab.town)
            if led is None:
                led = self.cw.ensure_settlement_ledger(
                    lab.town, self._labour_cap(lab.town) / 0.45)
            recruits = min(int(need), 2, int(led.free_skilled))
            if recruits > 0:
                # TC6: debit at intake, before the trainee
                # is appended.
                self.cw.debit_labour(lab.town, 0.0, float(recruits))
                lab.hired_sk += float(recruits)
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
        # Tier A item 3: per-lab list, in the same order the old
        # all-patents loop visited this lab's patents. Status
        # counters and the granted-plus-expired town counter are
        # maintained at each transition below.
        for patent in list(self._patents_for_lab(lab.lab_id)):
            if patent.status == "pending":
                patent.examination_days_remaining -= 1
                if patent.examination_days_remaining <= 0:
                    if patent.novelty >= NOVELTY_GRANT_THRESHOLD:
                        patent.status = "granted"
                        patent.granted_day = self.day
                        self._patents_status["pending"] -= 1
                        self._patents_status["granted"] += 1
                        self._granted_plus_expired_by_town[
                            patent.town] = (
                            self._granted_plus_expired_by_town.get(
                                patent.town, 0) + 1)
                        self._event_once(
                            f"first_granted",
                            f"Day {self.day}: first patent granted "
                            f"in {lab.town} ({patent.branch})")
                    else:
                        patent.status = "rejected"
                        self._patents_status["pending"] -= 1
                        self._patents_status["rejected"] += 1
            elif patent.status == "granted":
                if patent.term_remaining > 0:
                    licensing += ROYALTY_PER_DAY
                    patent.royalties_total += ROYALTY_PER_DAY
                    self._licensing_total += ROYALTY_PER_DAY
                    patent.term_remaining -= 1
                    if patent.term_remaining <= 0:
                        patent.status = "expired"
                        self._patents_status["granted"] -= 1
                        self._patents_status["expired"] += 1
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
            # TC6: release the whole mirror before closing.
            self.cw.release_labour(lab.town, lab.hired_lab, lab.hired_sk)
            lab.hired_lab = 0.0
            lab.hired_sk = 0.0
            lab.status = "closed"
            self.events.append(
                f"Day {self.day}: lab closed in {lab.town} "
                f"(distress: cash negative 10 consecutive days)")

    def _update_productivity(self) -> None:
        # Tier A item 3: the granted-plus-expired counter per town
        # is exactly the count the old scan computed (counted at
        # grant, kept through expiry), so this is O(towns).
        # Sync first for the same direct-append reason as
        # _advance_lab (existing tests append granted patents,
        # then call this directly).
        self._sync_indexes()
        granted_town = self._granted_plus_expired_by_town
        for town in self.places():
            granted = granted_town.get(town, 0)
            self.productivity_by_town[town] = round(
                1.0 + min(0.20, 0.02 * granted), 4)

    # -- step / run ------------------------------------------------------
    def step(self) -> None:
        self.base.step()
        self.day = self.base.day
        self._sync_indexes()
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
        # Tier A item 3: sync first (a few len/counter checks in
        # the normal case), then read the patent/project counters
        # O(1) instead of ~14 full scans. Lab figures still scan
        # labs (few, one per town), which is out of this item's
        # scope. validate() still full-scans as an independent
        # cross-check on these counters.
        self._sync_indexes()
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
        out["projects_completed"] = float(self._projects_completed)
        out["projects_active"] = float(self._projects_active)
        for outcome in ("breakthrough", "incremental", "failure"):
            out[f"projects_{outcome}"] = float(
                self._projects_outcome[outcome])
        out["patents_filed"] = float(len(self.patents))
        for status in ("pending", "granted", "rejected", "expired"):
            out[f"patents_{status}"] = float(
                self._patents_status[status])
        out["licensing_total"] = float(self._licensing_total)
        out["grants_total"] = float(sum(
            l.grants_total for l in self.labs.values()))
        out["cash_total"] = float(sum(l.cash for l in ops))
        for branch in BRANCHES:
            out[f"breakthroughs_{branch}"] = float(
                self._breakthroughs_branch[branch])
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
