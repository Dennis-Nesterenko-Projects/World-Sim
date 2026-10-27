"""War Stage A: sub-war violence (shootouts, skirmishes) + gap-7 wiring.

Fictional-world simulation only. All fighting is modelled at an
abstract simulation level only -- a capability score versus a
capacity score and a simulation effect (losses, output multiplier
for the day). No weapon kinds, no tactics beyond posture/position,
no civilian-targeting mechanic. Civilian harm at this stage is
displacement pressure (recorded, not routed -- routing is a
Stage B concern, gap W5) and the day's output multiplier (recorded
on the engagement; the output layer owns application).

Scope is Stage A ONLY: shootout + skirmish + engagement record +
gap-7 wiring (insurgent/lone-actor formation inside the live
chain). Battle, the war state machine, the tension index, war
aims, and peace terms are NOT built here.

Audit corrections applied (design
``vespera-think-tank-war-combat.md`` §14 governs where it
contradicts the design):

* C1 -- one capability number, consistently: the radical side
  uses ``effective_capability()`` for BOTH the shootout band
  check and the combat-power ratio. Lone actors are unaffected
  (the two functions are equal for them). The existing
  ``decide_response`` ladder still uses raw ``capability()`` --
  that is the ladder's own rule, not the band/ratio, and is
  left as is.
* C2 -- cohort debit order restated in real cohort names
  (``demographics.py:169``: working cohorts are young_working,
  prime_working, older_working). Stage A waterfall:
  prime_working -> older_working -> young_working -> children
  -> elderly, each capped by its current count when counts are
  readable. This is a builder choice; the tribunal may change
  it to a proportional split without touching the structure.
* C3 -- count-preservation, not identity-preservation: force
  staff are counts (``Force.trained`` is a float, trainees are
  counts). Broken staff "rejoining as trainees" means the
  trainee COUNT carries them, not an identity record.
* C4 -- shootout losses REPLACE the ``apply_response`` size
  reduction for that day; backlash deltas only. This module
  never calls ``apply_response`` (it would also charge the
  standalone model's budget -- see C6).
* C5 -- floors are ENTRY thresholds only: a skirmish below 10
  stays a skirmish until suppressed below 5.0; a force of
  exactly 10 IS a skirmish (floor is >= 10). No demotion rule.
* C6 -- two force models must not mix: ``RESPONSE_LEVELS``
  costs ($200-$20,000) belong to the standalone
  ``security.SecurityForce`` budget and NEVER transfer to
  live-chain ``Force.cash``. Skirmish commitment charges the
  deployment-pattern cost ($2.00/staff-day) to ``Force.cash``
  via ``deployment_total`` (cash-identity safe). Shootouts
  charge nothing to ``Force.cash``; the response cost is
  recorded on the engagement only. Related naming trap (also
  C6): ``Authority.decide``'s "concede" means giving in to a
  demand -- it is NOT used here, and must not be read as a
  war-declaration action. Skirmish commitment uses the
  security ladder's ``decide_response`` instead (see below).
* C9 -- conflict-state source (minimal, defined here because
  no live source exists): ``ConflictState`` exists only in
  the demo assembly world (``unified_world.py:429,743``).
  Stage A derives ``conflict_reached_replacement`` from group
  provenance: a parent with ``status == "displaced"`` counts
  as replacement-stage (displacement IS that stage, by
  construction -- ``make_displaced_group`` is created by
  replacement, and closure displacement is the same stage),
  OR the parent's id is in the hook set
  ``war_replacement_group_ids`` set by an outer layer.
  No other parent counts. This is stated, not smuggled.
* C11 -- the shootout band-check runs BEFORE act/arrest
  resolution: within the band at 0.5-1.0x patrol the old rule
  would arrest without engagement, so the band-check must
  come first or it never sees a low-band contact.

Morale slot (design §15, behaviour-neutral): CP carries a
morale factor outside effectiveness (``combat_power``'s
fourth argument, default 1.0) and engagements record
``morale_a_start``/``morale_b_start`` (default 1.0) plus
``morale_a_end``/``morale_b_end`` (audit §16 item M-C6,
Stage A completion item -- also 1.0 throughout Stage A).
NO morale mechanics are built here -- no drivers, no
recovery, no per-force morale value -- per Dennis's
correction that loyalty is not morale. The morale build
fills the slot and queues as its own build AFTER Stage A
merges; until then every CP value equals the §2 three-factor
value. Band stays effectiveness-based in Stage A (audit
§16 item M-C4: the band-to-CP move is a later restructure,
not a Stage A change).

Gap-7 wiring (corrected by the parent-supply build, 2026-10-27
-- the earlier claim that ``cw.displaced`` is permanently
empty was WRONG, proven by probe): the daily formation check
runs inside ``SecurityForcesWorld.step`` over (a)
``cw.displaced`` and (b) groups registered via the hook
attribute ``war_parent_groups`` (same hook pattern as
``settlement_grievance_by_town``). In the SecurityForcesWorld
chain ``cw`` IS stepped daily and construction closures DO
feed ``cw.displaced`` -- in the standard 75-day run, 11 lumber
works close on day 56 (input-starved: allocation 0.44 < 0.5
for 3 days) and all 11 groups are visible to parent_groups.
The BorderCore chain does not run this layer at all, so its
``cw.displaced`` state is moot here. The real Stage A hole
was never the pipe: it was QUALIFICATION -- closure groups
seed at grievance 0.85 / resentment 0.50 / cohesion 0.60 and
only decayed, so they could never reach the try_form
minima. The parent-supply build closes it with displacement
hardening (construction.py step loop, harden_day in
population_groups.py): standing displaced groups hold
grievance and grow resentment/cohesion 0.01/day, reaching
the UNCHANGED minima after 10 days. Stage A must not fake
supply by lowering thresholds or fabricating groups -- and
this build does neither.

Casualty flow (People-team interface):
``war_deaths`` records ``{town, cohort, count, day,
engagement_id}`` are appended to
``DemographicsWorld.pending_war_deaths`` when that attribute
exists (duck-typed access), else to this layer's local
``pending_war_deaths_local`` list so no record is lost in a
worktree without the People build. This module NEVER debits
demographics itself, never edits ``Town.population``, and
never deducts at recruitment (a soldier stays counted in
town population while serving; killed debits demographics
once, via the People builder's flow).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set

from vespera.population_groups import PopulationGroup
from vespera.security import (
    RESPONSE_LEVELS,
    SUPPRESSED_SIZE,
    decide_response,
    replenish_radical,
    try_form_insurgent,
    try_form_lone_actor,
)

# ---------------------------------------------------------------- constants
# All tribunal-settable, single place (design Q1).

# Shootout band around contact effectiveness (design §3).
SHOOTOUT_BAND_LOW = 0.5
SHOOTOUT_BAND_HIGH = 2.0
# Shootout ratio outcomes (ratio = CP_a / CP_b).
SHOOTOUT_RATIO_ESCAPE = 1.5
SHOOTOUT_RATIO_PREVAIL = 0.67
# Contested shootout: flat losses per side per day, split 50/50.
SHOOTOUT_MAX_LOSSES_PER_SIDE = 2.0
SHOOTOUT_KILLED_SHARE = 0.5
SHOOTOUT_SECRECY_GAIN = 0.05
# Shootout -> skirmish escalation: 3 shootout days within 7 days.
SHOOTOUT_ESCALATION_COUNT = 3
SHOOTOUT_ESCALATION_WINDOW = 7

# Skirmish floors are ENTRY thresholds only (audit C5).
SKIRMISH_FLOOR = 10.0
BATTLE_FLOOR = 50.0  # entry threshold for the battle_eligible flag only
SKIRMISH_INTENSITY = 0.05
SKIRMISH_KILLED_SHARE = 0.40
SKIRMISH_DAILY_LOSS_CAP_SHARE = 0.10
SKIRMISH_ROUND_CAP = 14
SKIRMISH_ROUT_CP_SHARE = 0.25
SKIRMISH_ROUT_DAYS = 2
# Displacement pressure (recorded only, never routed in Stage A).
SKIRMISH_DISPLACEMENT_START_ROUND = 7
SKIRMISH_DISPLACEMENT_RATE = 0.005
# Combat draw on engagement days: +50% of the _consume request
# for food/fuel/equipment (design §4).
SKIRMISH_COMBAT_DRAW_EXTRA = 0.50
# Military committed staff for a shootout/skirmish response
# (mirrors the crackdown deployment staff rule).
COMMITTED_MILITARY_STAFF = 30.0

# Shared combat-power vocabulary (design §2).
DEFENDER_POSTURE = 1.25
ATTACKER_POSTURE = 1.0
LINE_HOME = 1.0
LINE_TRAVELLED = 0.75

# Broken-stock recovery (design §2): after this delay, broken
# staff split into rejoining trainees and deserters.
BROKEN_RECOVERY_DAYS = 7
BROKEN_REJOIN_SHARE = 0.5

# Casualty cohort waterfall, real cohort names (audit C2).
# Working cohorts first (prime, older, young), then children,
# elderly last and only as overflow (never expected at Stage A
# scales, where killed are working-age by construction).
DEBIT_ORDER = ("prime_working", "older_working", "young_working",
               "children", "elderly")


# ---------------------------------------------------------------- helpers
def combat_power(effectiveness: float, posture: float,
                 line_state: float, morale: float = 1.0) -> float:
    """The single combat-power formula (design §2, extended by
    §15 with the morale slot). Morale multiplies OUTSIDE
    effectiveness (loyalty stays inside effectiveness; the two
    multiply independently). Stage A is behaviour-neutral:
    no force carries morale yet, so every call passes the
    1.0 default and every number equals the §2 three-factor
    value. The morale build supplies per-force morale later
    (design §15 range [0.40, 1.10], start 1.00) without
    touching this function's shape; this function does NOT
    clamp morale -- the morale system owns its range."""
    return round(float(effectiveness) * float(posture)
                 * float(line_state) * float(morale), 4)


def line_state_for(home: str, place: str) -> float:
    """Stand-in line state (design §2): home 1.0, travelled 0.75.

    Until S-P1 lands, a force fighting where it is based is
    supplied; a force that travelled to the engagement is
    degraded. Military forces carry the country label, not a
    town, so they are always travelled in Stage A (gap W3).
    """
    return LINE_HOME if home == place else LINE_TRAVELLED


def split_killed_broken(losses: float, killed_share: float):
    """Split a loss figure into (killed, broken)."""
    killed = round(float(losses) * float(killed_share), 4)
    return killed, round(float(losses) - killed, 4)


def split_cohorts(killed: float,
                  counts: Optional[Dict[str, float]] = None
                  ) -> Dict[str, float]:
    """Split killed persons across cohorts by the DEBIT_ORDER
    waterfall, each cohort capped by its current count when
    counts are readable. Falls back to an uncapped waterfall
    (everything lands on prime_working) when counts are not
    available -- cohort counts in live runs are in the
    thousands, so the cap never binds at Stage A scales.
    Returns only cohorts with a positive share.
    """
    remaining = float(killed)
    out: Dict[str, float] = {}
    for cohort in DEBIT_ORDER:
        if remaining <= 0:
            break
        cap = None
        if counts is not None:
            cap = max(0.0, float(counts.get(cohort, 0.0)))
        take = remaining if cap is None else min(remaining, cap)
        if take > 0:
            out[cohort] = round(take, 4)
            remaining = round(remaining - take, 4)
    return out


def backlash_deltas(level: str, sympathy: float):
    """Backlash deltas exactly as ``security.py`` computes them
    (``RESPONSE_LEVELS`` scaled by sympathy), WITHOUT the size
    reduction (audit C4) and WITHOUT the standalone budget
    charge (audit C6). Returns (resentment_delta, town_delta,
    loyalty_drop, is_military_halved) -- the caller applies
    the loyalty rule (sympathy > 0.30, military halved).
    """
    cfg = RESPONSE_LEVELS[level]
    sympathy_factor = 0.5 + max(0.0, min(1.0, sympathy))
    resentment_delta = round(cfg["resentment"] * sympathy_factor, 4)
    town_delta = round(cfg["town"] * sympathy_factor, 4)
    return resentment_delta, town_delta, cfg["loyalty_drop"]


# ---------------------------------------------------------------- records
@dataclass
class Engagement:
    """One engagement record (design §2 fields, plus Stage A
    extensions marked EXT). ``war_id`` is always None in
    Stage A (sub-war violence only)."""

    engagement_id: str
    scale: str  # shootout | skirmish
    day_started: int
    place: str
    side_a: str  # radical entity id
    side_b: str  # force id
    cp_a_start: float
    cp_b_start: float
    day_ended: Optional[int] = None
    rounds_fought: int = 0
    killed_a: float = 0.0
    killed_b: float = 0.0
    broken_a: float = 0.0
    broken_b: float = 0.0
    output_lost: float = 0.0  # lost-share-days (0.25 per day at x0.75)
    displaced: float = 0.0  # displacement PRESSURE only, never routed
    status: str = "active"  # active | ended
    end_kind: str = ""  # escaped | contested | detained | suppressed |
    # rout | withdrawn | exhausted (skirmish)
    war_id: Optional[str] = None
    # EXT: shootout trigger band (C11: recorded, never asserted).
    band_low: float = 0.0
    band_high: float = 0.0
    capability: float = 0.0
    contact_effectiveness: float = 0.0
    # EXT: detained (arrest outcome) is not killed/broken.
    detained_a: float = 0.0
    detained_b: float = 0.0
    # EXT: battle-escalation hook (gap W2: no merge rule exists,
    # so this is a flag, never a merger).
    battle_eligible: bool = False
    # EXT: town-grievance delta recorded for the governments
    # layer to consume later (war layer cannot write it).
    town_grievance_delta: float = 0.0
    # EXT: disruption applied (output x0.75/x0.90 for the day;
    # the output layer owns application).
    disruption: bool = False
    # EXT (§15 slot, behaviour-neutral): morale at engagement
    # start, per side. Always 1.0 in Stage A (no force carries
    # morale yet); recorded so the morale build has a reader.
    morale_a_start: float = 1.0
    morale_b_start: float = 1.0
    # EXT (§16 audit item M-C6, Stage A completion item):
    # morale at engagement END, per side. Also always 1.0 in
    # Stage A -- morale never moves here, so start == end by
    # construction; the morale build assigns these when it
    # moves morale during an engagement.
    morale_a_end: float = 1.0
    morale_b_end: float = 1.0


@dataclass
class SkirmishState:
    """Live state for one active skirmish."""

    engagement: Engagement
    radical_id: str
    force_id: str
    committed_staff: float
    cp_a_start: float
    cp_b_start: float
    rounds: int = 0
    low_cp_days_a: int = 0
    low_cp_days_b: int = 0
    backlash_applied: bool = False
    start_day: int = 0


# ---------------------------------------------------------------- layer
class WarLayer:
    """Stage A war state, driven from ``SecurityForcesWorld``.

    The security-forces world owns forces, towns, and the day;
    this layer owns radicals, engagements, shootout history,
    broken-stock recovery, displaced-pressure records, and
    the casualty queue. It never touches demographics counts,
    ``Town.population``, or any integrator-owned file.
    """

    def __init__(self) -> None:
        self.radicals: Dict[str, object] = {}
        self.engagements: List[Engagement] = []
        self.active_skirmishes: Dict[str, SkirmishState] = {}
        self.shootout_days: Dict[str, List[int]] = {}
        self.suppressed_parent_ids: Set[str] = set()
        self.last_lone_day: int = -100
        self.displaced_stock: List[dict] = []
        # Casualty records waiting for the People builder's
        # DemographicsWorld.pending_war_deaths queue.
        self.pending_war_deaths_local: List[dict] = []
        self._counter = 0

    # -- ids ------------------------------------------------------
    def _next_id(self, prefix: str) -> str:
        self._counter += 1
        return f"{prefix}_{self._counter:04d}"

    # -- parent sources (gap 7) ------------------------------------
    def parent_groups(self, sec) -> List[PopulationGroup]:
        """Candidate parents: ``cw.displaced`` plus the hook
        attribute ``war_parent_groups`` (outer layers feed
        groups the same way they publish
        ``settlement_grievance_by_town``). Deduped by id.
        In the SecurityForcesWorld chain ``cw.displaced`` is
        the PRIMARY live supply (construction closures feed it
        daily; see the module docstring) and the hook is the
        secondary supply for outer-layer sources.
        """
        out: List[PopulationGroup] = []
        seen: Set[str] = set()
        cw = getattr(sec, "cw", None)
        for g in list(getattr(cw, "displaced", []) or []):
            if g.entity_id not in seen:
                seen.add(g.entity_id)
                out.append(g)
        for g in list(getattr(sec, "war_parent_groups", []) or []):
            if g.entity_id not in seen:
                seen.add(g.entity_id)
                out.append(g)
        return out

    def conflict_reached_replacement(self, sec,
                                     parent: PopulationGroup) -> bool:
        """Minimal conflict-state source (audit C9, defined
        here because no live source exists). True when the
        parent's status is displaced (displacement IS the
        replacement/displacement stage, by construction) or
        its id is in the hook set ``war_replacement_group_ids``.
        """
        if getattr(parent, "status", "") == "displaced":
            return True
        return parent.entity_id in set(
            getattr(sec, "war_replacement_group_ids", set()) or set())

    def _find_parent(self, sec, parent_id: str):
        for g in self.parent_groups(sec):
            if g.entity_id == parent_id:
                return g
        return None

    # -- force lookup ----------------------------------------------
    def _police_in_town(self, sec, town: str):
        """Operating/distressed town police force, or None."""
        cands = [f for f in sec.forces.values()
                 if f.kind == "police" and f.town == town
                 and f.status in ("operating", "distressed")]
        if not cands:
            return None
        cands.sort(key=lambda f: f.force_id)
        return cands[0]

    def _military(self, sec):
        cands = [f for f in sec.forces.values()
                 if f.kind == "military"
                 and f.status in ("operating", "distressed")]
        if not cands:
            return None
        cands.sort(key=lambda f: f.force_id)
        return cands[0]

    # -- casualty queue ---------------------------------------------
    def _cohort_counts(self, sec, town: str):
        """Current cohort counts for a town, or None when
        unreadable (stub worlds). Never raises."""
        try:
            cohorts = getattr(sec, "cohorts", None) or {}
            tc = cohorts.get(town)
            if tc is None:
                demo = getattr(sec, "demo", None)
                sc = getattr(demo, "settlement_cohorts", {}) or {}
                tc = sc.get(town)
            if tc is None:
                return None
            counts = getattr(tc, "counts", None)
            return dict(counts) if counts else None
        except Exception:
            return None

    def emit_casualties(self, sec, town: str, killed: float,
                        engagement_id: str, day: int) -> None:
        """Append war_deaths records {town, cohort, count, day,
        engagement_id} to the People builder's queue when it
        exists, else to the local fallback list. NEVER debits
        demographics here -- the People builder's flow owns
        the debit, once, from these records.
        """
        if killed <= 0:
            return
        counts = self._cohort_counts(sec, town)
        demo = getattr(sec, "demo", None)
        target = getattr(demo, "pending_war_deaths", None) \
            if demo is not None else None
        if target is None:
            target = self.pending_war_deaths_local
        for cohort, count in split_cohorts(killed, counts).items():
            if count > 0:
                target.append({"town": town, "cohort": cohort,
                               "count": count, "day": day,
                               "engagement_id": engagement_id})

    # -- backlash (deltas only, audit C4/C6) -------------------------
    def _apply_backlash(self, sec, force, level: str, radical,
                        engagement: Engagement) -> None:
        """Resentment to the parent group, town delta recorded,
        loyalty drop per the security.py rule. No size
        reduction, no budget charge."""
        sympathy = radical.support
        resentment_delta, town_delta, loyalty_drop = backlash_deltas(
            level, sympathy)
        engagement.town_grievance_delta = round(
            engagement.town_grievance_delta + town_delta, 4)
        for pid in list(radical.parent_ids or []):
            parent = self._find_parent(sec, pid)
            if parent is not None:
                parent.resentment = round(
                    min(1.0, parent.resentment + resentment_delta), 4)
                break
        if sympathy > 0.30 and force is not None:
            drop = loyalty_drop * sympathy
            if force.kind == "military":
                drop *= 0.5
            force.loyalty = round(max(0.20, force.loyalty - drop), 4)

    # -- formation pass (gap 7) --------------------------------------
    def formation_pass(self, sec, day: int) -> None:
        """Daily formation check over parent groups. Insurgent
        route needs the derived replacement flag; lone-actor
        routes need no flag (isolated) or a suppressed parent.
        """
        for parent in self.parent_groups(sec):
            if getattr(parent, "dissolved", False):
                continue
            flag = self.conflict_reached_replacement(sec, parent)
            formed = try_form_insurgent(parent, day, flag)
            if formed is not None and formed.entity_id not in self.radicals:
                self.radicals[formed.entity_id] = formed
                sec.events.append(
                    f"Day {day}: insurgent group formed: {formed.name} "
                    f"in {formed.location} (size {formed.size:.0f})")
            suppressed = parent.entity_id in self.suppressed_parent_ids
            lone = try_form_lone_actor(parent, day, self.last_lone_day,
                                       suppressed_parent=suppressed)
            if lone is not None and lone.entity_id not in self.radicals:
                self.radicals[lone.entity_id] = lone
                self.last_lone_day = day
                sec.events.append(
                    f"Day {day}: lone actor formed in {lone.location}")

    # -- shootout -------------------------------------------------------
    def _shootout(self, sec, radical, force, level: str, day: int,
                  contact_effectiveness: float) -> None:
        """One-day shootout. Band-check FIRST (audit C11)."""
        eff_cap = radical.effective_capability()
        band_low = round(SHOOTOUT_BAND_LOW * contact_effectiveness, 4)
        band_high = round(SHOOTOUT_BAND_HIGH * contact_effectiveness, 4)
        if contact_effectiveness <= 0 or not (band_low <= eff_cap <= band_high):
            # Outside the band the existing act/arrest rules
            # already decide: no engagement. Act bookkeeping
            # happens once in step(), not here.
            return
        # Combat power (design §2; posture: state force defends
        # its home town, the radical always attacks in Stage A).
        if force.kind == "police" and force.town == radical.location:
            cp_b = combat_power(force.patrol_effectiveness(),
                                DEFENDER_POSTURE, LINE_HOME)
        elif force.kind == "police":
            cp_b = combat_power(force.patrol_effectiveness(),
                                ATTACKER_POSTURE,
                                line_state_for(force.town, radical.location))
        else:  # military committed staff: travelled, attacker
            cp_b = combat_power(force.effectiveness(),
                                ATTACKER_POSTURE, LINE_TRAVELLED)
        cp_a = combat_power(eff_cap, ATTACKER_POSTURE,
                            line_state_for(radical.location, radical.location))
        if cp_b <= 0:
            return
        ratio = cp_a / cp_b
        eng = Engagement(
            engagement_id=self._next_id("eng"), scale="shootout",
            day_started=day, place=radical.location,
            side_a=radical.entity_id, side_b=force.force_id,
            cp_a_start=cp_a, cp_b_start=cp_b, rounds_fought=1,
            band_low=band_low, band_high=band_high,
            capability=eff_cap, contact_effectiveness=contact_effectiveness)
        self.engagements.append(eng)
        self.shootout_days.setdefault(radical.entity_id, []).append(day)
        if ratio > SHOOTOUT_RATIO_ESCAPE:
            # Patrol breaks contact: radical escapes, disruption
            # applies for the day, secrecy rises. No casualties
            # (token 0 -- a shootout must never move demography
            # by itself), no backlash (contact failed).
            radical.secrecy = round(
                min(0.95, radical.secrecy + SHOOTOUT_SECRECY_GAIN), 4)
            eng.disruption = True
            eng.output_lost = 0.25
            eng.status = "ended"
            eng.day_ended = day
            eng.end_kind = "escaped"
            sec.events.append(
                f"Day {day}: shootout in {radical.location}: radical "
                f"escaped (ratio {ratio:.2f})")
            return
        if ratio < SHOOTOUT_RATIO_PREVAIL:
            # Patrol prevails: the response reduction applies
            # ONCE as the shootout outcome (audit C4: no
            # stacking). Detained, not killed/broken.
            reduction = RESPONSE_LEVELS[level]["reduction"]
            detained = round(radical.size * reduction, 4)
            radical.size = round(radical.size * (1.0 - reduction), 4)
            eng.detained_a = detained
            self._apply_backlash(sec, force, level, radical, eng)
            if radical.kind == "lone_actor" and radical.size < 1.0:
                radical.suppressed = True
                eng.end_kind = "suppressed"
            elif radical.kind == "insurgent" \
                    and radical.size < SUPPRESSED_SIZE:
                radical.suppressed = True
                eng.end_kind = "suppressed"
            else:
                eng.end_kind = "detained"
            if radical.suppressed:
                self.suppressed_parent_ids.update(radical.parent_ids or [])
            eng.status = "ended"
            eng.day_ended = day
            sec.events.append(
                f"Day {day}: shootout in {radical.location}: radical "
                f"{eng.end_kind} (ratio {ratio:.2f})")
            return
        # Contested round: flat losses per side, split 50/50.
        # Losses REPLACE the response reduction (audit C4);
        # backlash deltas only.
        losses = SHOOTOUT_MAX_LOSSES_PER_SIDE
        killed_a, broken_a = split_killed_broken(
            losses, SHOOTOUT_KILLED_SHARE)
        killed_b, broken_b = split_killed_broken(
            losses, SHOOTOUT_KILLED_SHARE)
        # Radical side: size falls by full losses; killed go to
        # the casualty queue; broken leave the group (radical
        # cells have no recovery pipeline -- the broken share
        # is flight/desertion, not a force stock).
        radical.size = round(max(0.0, radical.size - losses), 4)
        eng.killed_a, eng.broken_a = killed_a, broken_a
        self.emit_casualties(sec, radical.location, killed_a,
                             eng.engagement_id, day)
        # Force side: trained falls by losses; killed go to the
        # queue; broken enter the force broken stock.
        force.trained = round(max(0.0, force.trained - losses), 4)
        eng.killed_b, eng.broken_b = killed_b, broken_b
        self.emit_casualties(sec, radical.location, killed_b,
                             eng.engagement_id, day)
        self._add_broken(force, broken_b, day)
        eng.disruption = True
        eng.output_lost = 0.25
        self._apply_backlash(sec, force, level, radical, eng)
        if radical.kind == "lone_actor" and radical.size < 1.0:
            radical.suppressed = True
            eng.end_kind = "suppressed"
        elif radical.kind == "insurgent" \
                and radical.size < SUPPRESSED_SIZE:
            radical.suppressed = True
            eng.end_kind = "suppressed"
        else:
            eng.end_kind = "contested"
        if radical.suppressed:
            self.suppressed_parent_ids.update(radical.parent_ids or [])
        eng.status = "ended"
        eng.day_ended = day
        sec.events.append(
            f"Day {day}: shootout in {radical.location}: {eng.end_kind} "
            f"(ratio {ratio:.2f}, killed {killed_a:.0f}/{killed_b:.0f})")

    def _add_broken(self, force, count: float, day: int) -> None:
        """Broken staff enter the force broken stock (audit
        §14.3: Force carries trained + trainees only today --
        this is the new field)."""
        if count <= 0:
            return
        force.broken = round(force.broken + count, 4)
        force.broken_entries.append({"count": count, "day": day})

    # -- skirmish ---------------------------------------------------------
    def _escalation_fired(self, radical_id: str, day: int) -> bool:
        """3 shootout days within the last 7 days (design §3).
        Past shootout days only: strictly before today, within
        the window (a shootout fought today counts tomorrow)."""
        days = self.shootout_days.get(radical_id, [])
        recent = [d for d in days if 0 < day - d <= SHOOTOUT_ESCALATION_WINDOW]
        return len(recent) >= SHOOTOUT_ESCALATION_COUNT

    def _start_skirmish(self, sec, radical, force, level: str,
                        day: int) -> None:
        """Commit a formed unit (design §4). Commitment rule
        (stated substitution): the security ladder's
        ``decide_response`` in {arrest, military} -- NOT
        ``Authority.decide`` (audit C6: its "concede" means
        giving in to a demand, and reading it as a war
        decision inverts the mapping). Police fight at full
        effectiveness; military committed staff at force
        effectiveness."""
        if force.kind == "police":
            cp_b = combat_power(force.effectiveness(),
                                DEFENDER_POSTURE if force.town == radical.location
                                else ATTACKER_POSTURE,
                                line_state_for(force.town, radical.location))
            committed = float(force.trained)
        else:
            cp_b = combat_power(force.effectiveness(),
                                ATTACKER_POSTURE, LINE_TRAVELLED)
            committed = min(COMMITTED_MILITARY_STAFF, float(force.trained))
        cp_a = combat_power(radical.effective_capability(),
                            ATTACKER_POSTURE,
                            line_state_for(radical.location, radical.location))
        eng = Engagement(
            engagement_id=self._next_id("eng"), scale="skirmish",
            day_started=day, place=radical.location,
            side_a=radical.entity_id, side_b=force.force_id,
            cp_a_start=cp_a, cp_b_start=cp_b, rounds_fought=0,
            capability=radical.effective_capability(),
            contact_effectiveness=force.effectiveness())
        self.engagements.append(eng)
        state = SkirmishState(
            engagement=eng, radical_id=radical.entity_id,
            force_id=force.force_id, committed_staff=committed,
            cp_a_start=cp_a, cp_b_start=cp_b, start_day=day)
        self.active_skirmishes[radical.entity_id] = state
        sec.events.append(
            f"Day {day}: skirmish started in {radical.location} "
            f"({force.kind} committed, staff {committed:.0f})")

    def _skirmish_round(self, sec, radical, force, state: SkirmishState,
                        level: str, day: int) -> None:
        """One daily round (design §4)."""
        eng = state.engagement
        # Current combat power (posture/line as at start; the
        # stand-in does not move within Stage A).
        cp_a = combat_power(radical.effective_capability(),
                            ATTACKER_POSTURE,
                            line_state_for(radical.location, radical.location))
        if force.kind == "police":
            cp_b = combat_power(
                force.effectiveness(),
                DEFENDER_POSTURE if force.town == radical.location
                else ATTACKER_POSTURE,
                line_state_for(force.town, radical.location))
        else:
            cp_b = combat_power(force.effectiveness(),
                                ATTACKER_POSTURE, LINE_TRAVELLED)
        total = cp_a + cp_b
        if total <= 0:
            return
        # Backlash once per engagement (not per round -- a long
        # skirmish must not manufacture infinite grievance).
        if not state.backlash_applied:
            self._apply_backlash(sec, force, level, radical, eng)
            state.backlash_applied = True
        # Losses, capped per day.
        stock_a = float(radical.size)
        stock_b = float(force.trained)
        loss_a = min(SKIRMISH_INTENSITY * cp_b / total * stock_a,
                     SKIRMISH_DAILY_LOSS_CAP_SHARE * stock_a)
        loss_b = min(SKIRMISH_INTENSITY * cp_a / total * stock_b,
                     SKIRMISH_DAILY_LOSS_CAP_SHARE * stock_b)
        killed_a, broken_a = split_killed_broken(loss_a, SKIRMISH_KILLED_SHARE)
        killed_b, broken_b = split_killed_broken(loss_b, SKIRMISH_KILLED_SHARE)
        radical.size = round(max(0.0, stock_a - loss_a), 4)
        force.trained = round(max(0.0, stock_b - loss_b), 4)
        eng.killed_a = round(eng.killed_a + killed_a, 4)
        eng.broken_a = round(eng.broken_a + broken_a, 4)
        eng.killed_b = round(eng.killed_b + killed_b, 4)
        eng.broken_b = round(eng.broken_b + broken_b, 4)
        eng.rounds_fought += 1
        state.rounds += 1
        eng.output_lost = round(eng.output_lost + 0.25, 4)
        eng.disruption = True
        self.emit_casualties(sec, radical.location, killed_a,
                             eng.engagement_id, day)
        self.emit_casualties(sec, radical.location, killed_b,
                             eng.engagement_id, day)
        self._add_broken(force, broken_b, day)
        # Deployment-pattern cost to force cash (audit C6:
        # identity-safe via deployment_total).
        cost = state.committed_staff * 2.0
        force.cash = round(force.cash - cost, 4)
        force.deployment_total = round(force.deployment_total + cost, 4)
        # Combat draw: +50% of the _consume request for
        # food/fuel/equipment, bounded by stock, added to
        # consumed (supply identity holds).
        staff = force.staff_total
        vehicles = force.stocks.get("vehicles", 0.0)
        requested = {"food": staff * 1.0,
                     "fuel": vehicles * 0.5 + state.committed_staff * 0.5,
                     "equipment": staff * 0.05}
        for supply, want in requested.items():
            extra = SKIRMISH_COMBAT_DRAW_EXTRA * want
            have = force.stocks.get(supply, 0.0)
            used = min(have, extra)
            force.stocks[supply] = have - used
            force.consumed[supply] = force.consumed.get(supply, 0.0) + used
        # Displacement pressure from round 7 (recorded only).
        if state.rounds >= SKIRMISH_DISPLACEMENT_START_ROUND:
            try:
                pop = float(sec._place_population(radical.location))
            except Exception:
                pop = 0.0
            pressure = SKIRMISH_DISPLACEMENT_RATE * pop
            eng.displaced = round(eng.displaced + pressure, 4)
        # Battle-eligibility hook (gap W2: flag only, no merger).
        if radical.size >= BATTLE_FLOOR:
            eng.battle_eligible = True
        # Rout check: CP below 25% of start for 2 consecutive days.
        if cp_a < SKIRMISH_ROUT_CP_SHARE * state.cp_a_start:
            state.low_cp_days_a += 1
        else:
            state.low_cp_days_a = 0
        if cp_b < SKIRMISH_ROUT_CP_SHARE * state.cp_b_start:
            state.low_cp_days_b += 1
        else:
            state.low_cp_days_b = 0
        # End conditions (first satisfied wins).
        end = None
        if radical.size < SUPPRESSED_SIZE:
            radical.suppressed = True
            self.suppressed_parent_ids.update(radical.parent_ids or [])
            end = "suppressed"
        elif state.low_cp_days_a >= SKIRMISH_ROUT_DAYS \
                or state.low_cp_days_b >= SKIRMISH_ROUT_DAYS:
            end = "rout"
        elif state.rounds >= SKIRMISH_ROUND_CAP:
            end = "exhausted"
        else:
            # Withdrawal: commitment re-run; if the ladder no
            # longer commits a formed unit, the unit withdraws.
            lvl = decide_response(radical, True, state.rounds)
            if lvl not in ("arrest", "military"):
                end = "withdrawn"
        if end is not None:
            eng.status = "ended"
            eng.day_ended = day
            eng.end_kind = end
            del self.active_skirmishes[radical.entity_id]
            sec.events.append(
                f"Day {day}: skirmish in {radical.location} ended "
                f"({end}, {state.rounds} rounds)")

    # -- broken recovery ------------------------------------------------
    def broken_recovery(self, sec, day: int) -> None:
        """Broken entries older than the recovery delay split
        into rejoining trainees (count-preservation, audit C3)
        and deserters (displaced stock, flagged). Militia
        deserters are the §8.4 exception -- but S-P2 militias
        are not built, so Stage A has no militia path here.
        """
        for force in list(sec.forces.values()):
            kept = []
            for entry in list(getattr(force, "broken_entries", []) or []):
                if day - entry["day"] < BROKEN_RECOVERY_DAYS:
                    kept.append(entry)
                    continue
                count = float(entry["count"])
                rejoin = int(round(count * BROKEN_REJOIN_SHARE))
                desert = round(count - rejoin, 4)
                force.broken = round(max(0.0, force.broken - count), 4)
                if rejoin > 0:
                    # TraineeCohort.count is int; the trainee
                    # count carries them (audit C3).
                    from vespera.security_forces import TraineeCohort
                    force.trainees.append(TraineeCohort(
                        count=rejoin, entered_day=day))
                if desert > 0:
                    self.displaced_stock.append({
                        "town": force.town, "count": desert,
                        "day": day, "deserter": True,
                        "force_id": force.force_id})
            force.broken_entries = kept

    # -- daily step -----------------------------------------------------
    def step(self, sec) -> None:
        """One war day inside ``SecurityForcesWorld.step``.
        Fast path: with no radicals and no parents, nothing
        happens (existing worlds step unchanged)."""
        day = sec.day
        parents = self.parent_groups(sec)
        if not self.radicals and not parents \
                and not self.active_skirmishes:
            return
        self.formation_pass(sec, day)
        # Replenishment + contacts, per live radical.
        for radical in list(self.radicals.values()):
            if radical.suppressed:
                continue
            parent = None
            for pid in list(radical.parent_ids or []):
                parent = self._find_parent(sec, pid)
                if parent is not None:
                    break
            if parent is not None and radical.kind == "insurgent":
                replenish_radical(radical, parent.resentment,
                                  parent.effective_grievance())
            # Continuing skirmish takes the day.
            state = self.active_skirmishes.get(radical.entity_id)
            if state is not None:
                force = sec.forces.get(state.force_id)
                if force is None or force.status == "closed":
                    state.engagement.status = "ended"
                    state.engagement.day_ended = day
                    state.engagement.end_kind = "withdrawn"
                    del self.active_skirmishes[radical.entity_id]
                    continue
                level = decide_response(radical, True, state.rounds)
                self._skirmish_round(sec, radical, force, state,
                                     level, day)
                continue
            # Response level for today (existing ladder).
            acts_count = radical.acts
            act_yesterday = getattr(radical, "_war_act_yesterday", False)
            level = decide_response(radical, act_yesterday, acts_count)
            police = self._police_in_town(sec, radical.location)
            military = self._military(sec)
            # Act bookkeeping for tomorrow's ladder: the radical
            # acts when its effective capability beats patrol
            # (or unopposed when no patrol exists).
            patrol_eff = police.patrol_effectiveness() \
                if police is not None else 0.0
            if police is not None:
                act_today = radical.effective_capability() > patrol_eff
            else:
                act_today = True
            radical._war_act_yesterday = act_today
            if act_today:
                radical.acts += 1
            if level not in ("arrest", "military"):
                continue
            # Skirmish start? (insurgent at/above floor +
            # escalation fired, or act + formed unit present).
            formed = police if police is not None else (
                military if level == "military" else None)
            if radical.kind == "insurgent" \
                    and radical.size >= SKIRMISH_FLOOR and formed is not None \
                    and (self._escalation_fired(radical.entity_id, day)
                         or (act_today and police is not None)):
                self._start_skirmish(sec, radical, formed, level, day)
                # The start day fights round 1 (a skirmish's daily
                # rounds include its start day; otherwise the
                # 14-round cap would span 15 days).
                state = self.active_skirmishes.get(radical.entity_id)
                if state is not None:
                    self._skirmish_round(sec, radical, formed, state,
                                         level, day)
                continue
            # Shootout path: responder + band-check FIRST (C11).
            if police is not None:
                self._shootout(sec, radical, police, level, day, patrol_eff)
            elif level == "military" and military is not None:
                self._shootout(sec, radical, military, level, day,
                               military.effectiveness())
            # Else: no responder -- act bookkeeping only.
        self.broken_recovery(sec, day)
