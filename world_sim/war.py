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
chain). Battle and the tension index are NOT built here; war-state, war-aim, and peace-term records are defined here.

Audit corrections applied (design
``world_sim-think-tank-war-combat.md`` §14 governs where it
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

import hashlib

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set, Tuple

from world_sim.population_groups import PopulationGroup
from world_sim.security import (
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
# GP-E (Q5, register 5328-5337): first-strike bonus. Filed
# constant, never tuned (O7). Multiplies the attacker's
# effective combat power on the first round only.
GP_E_FIRST_STRIKE_BONUS = 1.10
LINE_HOME = 1.0
LINE_TRAVELLED = 0.75

# Broken-stock recovery (design §2): after this delay, broken
# staff split into rejoining trainees and deserters.
BROKEN_RECOVERY_DAYS = 7
BROKEN_REJOIN_SHARE = 0.5

# Morale (design §15, audit §16). Per-force, war-module state
# keyed by force_id (Q-M10 recommended reading, tribunal
# confirmation pending). Morale multiplies OUTSIDE
# effectiveness in combat_power; loyalty stays inside
# effectiveness; no interaction term. Floor 0.40 is
# load-bearing: morale alone can never rout (worst-case CP
# ratio 0.40/1.10 = 0.364 > 0.25 rout share).
MORALE_MIN = 0.40
MORALE_MAX = 1.10
MORALE_START = 1.00
MORALE_CASUALTY_RATE = 0.30
MORALE_CASUALTY_CAP = 0.20
MORALE_ROUT_DELTA = -0.15
MORALE_CONTAGION_DELTA = -0.05
MORALE_CONTAGION_WINDOW_DAYS = 7
MORALE_SHORTAGE_THRESHOLD = 0.9
MORALE_SHORTAGE_GATE_DAYS = 3
MORALE_SHORTAGE_DAILY = -0.01
MORALE_SHORTAGE_CAP = 0.10
MORALE_FIELD_GRACE_DAYS = 7
MORALE_FIELD_DAILY = -0.01
MORALE_FIELD_CAP = 0.10
MORALE_VICTORY_ROUTED = 0.10
MORALE_VICTORY_SUPPRESSED = 0.08
MORALE_VICTORY_PREVAIL = 0.05
MORALE_RECOVERY_DAILY = 0.02
MORALE_ELATION_DECAY_DAILY = 0.02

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
class MoraleState:
    """Per-force morale state (design §15, audit §16).

    Lives in the war module keyed by force_id (Q-M10
    recommended reading). Plain dataclass fields only, so the
    state pickles with the world graph through
    checkpoint/resume (M-C3). ``value`` is the morale factor
    itself; the streak/counter fields are the driver's own
    state, never borrowed from another system (the morale
    shortage counter is distinct from Force.shortage_days,
    which is cumulative per supply, not consecutive).
    """

    value: float = MORALE_START
    # Consecutive field days with shortage_factor_today < 0.9.
    shortage_streak: int = 0
    # Cumulative shortage-driver delta this episode (cap).
    shortage_applied: float = 0.0
    # Continuous days in the field (skirmish or deployment).
    field_days: int = 0
    # Cumulative field-time-driver delta this episode (cap).
    field_applied: float = 0.0
    # Rout event ids already charged as contagion to this force.
    applied_rout_ids: Set[str] = field(default_factory=set)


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
    # rout | withdrawn | exhausted | settled (skirmish)
    # GP-E (Q5): first-strike bonus applied on the first round
    # (1.10 on a shootout / round-1 skirmish, 0.0 = none).
    first_strike_bonus: float = 0.0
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
    # EXT (morale build, audit M-C5): engaged stock per side
    # at engagement start -- the casualty-delta denominator.
    # For detachments this is committed staff, not the force's
    # full trained count; without it the delta is
    # unreproducible from the record.
    engaged_stock_a: float = 0.0
    engaged_stock_b: float = 0.0
    # EXT (morale build): which side routed, when end_kind is
    # "rout" -- "a" (radical routed, force victory) or "b"
    # (force routed, rout delta + contagion). Empty otherwise.
    routed_side: str = ""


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
def _gp_f_dyad_value(gov, a, b, default: float) -> float:
    """GP-F (GP19): the current per-dyad reputation for ordered
    dyad (a, b), or the target country's live single-authority
    reputation when no dyad record exists yet (a treaty appended
    by hand skips the formation write), or the default."""
    rec = gov.dyad_reputation_for(a, b)
    if rec is not None:
        return float(rec.value)
    entry = gov._registry().entries.get(b)
    target = (gov.governments.get(entry.government_id)
              if entry is not None else None)
    if target is not None:
        return float(target.reputation)
    return float(default)


class WarLayer:
    """Stage A war state, driven from ``SecurityForcesWorld``.

    The security-forces world owns forces, towns, and the day;
    this layer owns radicals, engagements, shootout history,
    broken-stock recovery, displaced-pressure records, and
    the casualty queue. It never touches demographics counts,
    ``Town.population``, or any integrator-owned file.

    Morale (design §15) also lives here, keyed by force_id
    (Q-M10 recommended reading, tribunal confirmation
    pending): the layer owns the factor, its drivers, and
    its persistence (plain containers that pickle with the
    world, M-C3). It never writes loyalty -- loyalty has
    no recovery path and morale must not give it one.
    """

    def __init__(self) -> None:
        self.radicals: Dict[str, object] = {}
        self.engagements: List[Engagement] = []
        self.active_skirmishes: Dict[str, SkirmishState] = {}
        self.shootout_days: Dict[str, List[int]] = {}
        self.suppressed_parent_ids: Set[str] = set()
        self.last_lone_day: int = -100
        # Casualty records waiting for the People builder's
        # DemographicsWorld.pending_war_deaths queue.
        self.pending_war_deaths_local: List[dict] = []
        # Morale (design §15): per-force state keyed by
        # force_id, plus the recent-routs window for rout
        # contagion (driver 3) and the forces that fought
        # today (recovery needs a real rest day, not a
        # lull between rounds). Plain containers so they
        # pickle with the world (M-C3).
        self.morale: Dict[str, MoraleState] = {}
        self.recent_routs: List[dict] = []
        self._fought_today: Set[str] = set()
        # GP-D (Q4): forces whose honour/abandon outcome already
        # fired today (reliability step, transfer, reputation cut
        # happen once per force per day, not once per round).
        self._gp_d_honoured_today: Set[str] = set()
        # GP-E (Q7): per-war breach days (ceasefire) and the
        # radical act count at ceasefire (the breach baseline).
        self._gp_e_breach_days: Dict[str, List[int]] = {}
        self._gp_e_ceasefire_acts: Dict[str, int] = {}
        # GP-F (GP20): the leak collection graph + the filed leak
        # signals. information_graph is None unless whoever
        # constructs the layer attaches one (the settling harness
        # does; the canonical runner does not, so the leak is
        # inert on the canonical by construction). leak_signals
        # holds one DelayedSignal per collected act (day +
        # location + act-kind only, no group identity).
        self.information_graph = None
        self.leak_signals = []
        # Lane J (register 6329): GP13 filed-held beside measured
        # absence. _lane_j_off = parent form exact (no trace).
        self._lane_j_off = False
        self._counter = 0
        # War rounds (Programme 28): all record registries in
        # one plain container so they pickle with the world.
        self.war_rounds = WarRounds()

    def lane_j_trace(self) -> Dict:
        return _lane_j_trace(self)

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
        unreadable (stub worlds). Never raises.

        Q3: the demo's backbone cohorts are consulted too.
        Before this fix only sec.cohorts and the demo's
        settlement_cohorts were read, so a backbone town's
        people were invisible here: split_cohorts fell back
        to its uncapped waterfall and queued deaths against
        a town whose live population was zero (LongRun day
        1554, engagement eng_2785). Only stores the consume
        side can resolve are read -- fixture_cohorts is
        deliberately NOT read, because consume_pending_war_deaths
        cannot resolve a fixture town and a queued record
        for one would raise unknown-place at consumption.
        """
        try:
            cohorts = getattr(sec, "cohorts", None) or {}
            tc = cohorts.get(town)
            if tc is None:
                demo = getattr(sec, "demo", None)
                if demo is not None:
                    tc = (getattr(demo, "cohorts", {}) or {}).get(town)
                if tc is None and demo is not None:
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

    # -- morale (design §15, audit §16) ----------------------------
    def _morale_state(self, force_id: str) -> MoraleState:
        """Lazy per-force state: every force starts at 1.00
        (neutral slot value, so the build lands with CP
        unchanged on day 0)."""
        st = self.morale.get(force_id)
        if st is None:
            st = MoraleState()
            self.morale[force_id] = st
        return st

    def morale_of(self, force_id: str) -> float:
        """Current morale factor for a force (1.00 if the
        force has never fought, starved, or rested)."""
        st = self.morale.get(force_id)
        return st.value if st is not None else MORALE_START

    def _apply_morale(self, force_id: str, delta: float) -> float:
        """Apply one delta, clamped to [0.40, 1.10] (the
        morale system owns its range; combat_power does
        NOT clamp). Returns the new value. Loyalty is never
        touched here -- the two factors move independently."""
        st = self._morale_state(force_id)
        st.value = round(min(MORALE_MAX, max(
            MORALE_MIN, st.value + float(delta))), 4)
        return st.value

    def _casualty_delta(self, losses: float,
                        engaged_stock: float) -> float:
        """Driver 1: -0.30 x (losses / engaged stock),
        capped at -0.20 per engagement. Computed from the
        engagement record's killed + broken and the
        recorded engaged stock (M-C5) -- never by
        re-applying a morale-adjusted loss to trained, so
        the stock effect (fewer fighters, inside
        effectiveness) and the rate effect (survivors fight
        worse, via morale) stay two mechanisms, not one
        blended number."""
        if engaged_stock <= 0 or losses <= 0:
            return 0.0
        return round(-min(MORALE_CASUALTY_CAP,
                          MORALE_CASUALTY_RATE * losses
                          / engaged_stock), 4)

    def _apply_pending_contagion(self, force, town: str,
                                 day: int) -> None:
        """Driver 3, joiner leg: a force starting an
        engagement in a town where another Force-side actor
        routed within the last 7 days takes -0.05 per such
        rout event, once per event (tracked in
        applied_rout_ids; contagion never chains). The
        routed force itself is excluded."""
        for rout in list(self.recent_routs):
            if rout["town"] != town:
                continue
            if rout["force_id"] == force.force_id:
                continue
            if not 0 <= day - rout["day"] <= MORALE_CONTAGION_WINDOW_DAYS:
                continue
            st = self._morale_state(force.force_id)
            if rout["rout_id"] in st.applied_rout_ids:
                continue
            st.applied_rout_ids.add(rout["rout_id"])
            self._apply_morale(force.force_id, MORALE_CONTAGION_DELTA)

    def _record_rout(self, sec, force, town: str, day: int) -> None:
        """Driver 3, immediate leg: record the rout and
        charge -0.05 to every OTHER Force-side actor
        currently engaged in the same town (active
        skirmish in that town). Joiners within 7 days are
        charged by _apply_pending_contagion instead."""
        self._counter += 1
        rout_id = f"rout_{self._counter:04d}"
        self.recent_routs.append({"rout_id": rout_id, "town": town,
                                  "day": day, "force_id": force.force_id})
        for state in list(self.active_skirmishes.values()):
            if state.engagement.place != town:
                continue
            if state.force_id == force.force_id:
                continue
            other = sec.forces.get(state.force_id)
            if other is None:
                continue
            st = self._morale_state(state.force_id)
            if rout_id in st.applied_rout_ids:
                continue
            st.applied_rout_ids.add(rout_id)
            self._apply_morale(state.force_id, MORALE_CONTAGION_DELTA)

    def _force_deployed(self, sec, force) -> bool:
        """Active deployment in the force's town. Deployment
        records are town-scoped (no force_id); the military
        carries the country label, so it never matches a
        deployment town -- its field status comes from
        skirmishes alone (audit U-M5: the deployment leg is
        nearly inert anyway, 2-3 day deployments never
        reaching the 7-day grace)."""
        for dep in list(getattr(sec, "deployments", []) or []):
            if dep.status == "active" and dep.town == force.town:
                return True
        return False

    def _force_in_skirmish(self, force_id: str) -> bool:
        return any(state.force_id == force_id
                   for state in self.active_skirmishes.values())

    def _morale_daily(self, sec) -> None:
        """Daily drivers (drivers 4, 5, 7) + recovery, run
        once per day at the end of WarLayer.step -- after
        force steps (shortage factors current) and after
        the day's engagements (fought-today known). Forces
        with no morale state and no field/fought activity
        are skipped, so no-war worlds stay exactly as they
        were (no state created, no numbers moved).

        Shortage driver: field/fought days with
        shortage_factor_today < 0.9 increment the morale
        module's OWN consecutive counter; after 3 such
        days, -0.01/day, episode-capped at -0.10. The
        counter and the episode cap reset on any good
        day or any non-field day. Garrison shortage never
        moves morale (readiness owns it -- M-C7).
        Field-time driver: -0.01/day beyond 7 continuous
        field days (skirmish or deployment; patrol duty
        and one-day shootouts are not field time),
        episode-capped at -0.10.
        Recovery (M-C1 operational, no town-name check):
        no active skirmish, no deployment, did not fight
        today, has_base, not distressed, shortage >= 0.9
        -> +0.02/day toward 1.00, never above it.
        Elation decay (M-C2 recommended reading): morale
        above 1.00 decays -0.02/day regardless of
        engagement/deployment status -- fading needs only
        time, recovery needs rest. Blocks pause recovery;
        they never reverse it (a hungry day is not -0.01).
        Ordering note: event deltas apply at event time and
        the engagement record's morale_b_end is the
        pre-decay engagement-end value; the end-of-day
        decay then applies, including on the victory day
        itself (a +0.10 victory nets +0.08 by end of day).
        """
        for force in list(getattr(sec, "forces", {}).values()):
            if force.status not in ("operating", "distressed"):
                continue
            fid = force.force_id
            in_skirmish = self._force_in_skirmish(fid)
            deployed = self._force_deployed(sec, force)
            fought = fid in self._fought_today
            field_active = in_skirmish or deployed
            st = self.morale.get(fid)
            if st is None and not (field_active or fought):
                continue
            if st is None:
                st = self._morale_state(fid)
            hungry = float(getattr(force, "shortage_factor_today", 1.0)) \
                < MORALE_SHORTAGE_THRESHOLD
            if field_active or fought:
                # Shortage duration gate (driver 4).
                if hungry:
                    st.shortage_streak += 1
                    if st.shortage_streak > MORALE_SHORTAGE_GATE_DAYS \
                            and st.shortage_applied < MORALE_SHORTAGE_CAP:
                        d = -min(0.01, MORALE_SHORTAGE_CAP
                                 - st.shortage_applied)
                        self._apply_morale(fid, d)
                        st.shortage_applied = round(
                            st.shortage_applied - d, 4)
                else:
                    st.shortage_streak = 0
                    st.shortage_applied = 0.0
                # Field-time clock (driver 5).
                if field_active:
                    st.field_days += 1
                    if st.field_days > MORALE_FIELD_GRACE_DAYS \
                            and st.field_applied < MORALE_FIELD_CAP:
                        d = -min(0.01, MORALE_FIELD_CAP
                                 - st.field_applied)
                        self._apply_morale(fid, d)
                        st.field_applied = round(st.field_applied - d, 4)
                else:
                    st.field_days = 0
                    st.field_applied = 0.0
            else:
                st.shortage_streak = 0
                st.shortage_applied = 0.0
                st.field_days = 0
                st.field_applied = 0.0
                # Rest recovery (driver 7): real rest only.
                if force.has_base and force.status != "distressed" \
                        and not hungry and st.value < MORALE_START:
                    self._apply_morale(
                        fid, min(MORALE_RECOVERY_DAILY,
                                 MORALE_START - st.value))
            # Elation decay: always, regardless of status.
            if st.value > MORALE_START:
                self._apply_morale(
                    fid, -min(MORALE_ELATION_DECAY_DAILY,
                              st.value - MORALE_START))
        # Prune the rout window (older than 7 days).
        day = getattr(sec, "day", 0)
        self.recent_routs = [
            r for r in self.recent_routs
            if 0 <= day - r["day"] <= MORALE_CONTAGION_WINDOW_DAYS]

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
    def _finish_shootout_morale(self, eng, force) -> None:
        """Engagement-end morale for the force side (driver 1
        casualty delta + driver 6 victory). Suppressed by
        this force: +0.08; patrol prevails (detained, not
        suppressed): +0.05; escaped/contested: no victory
        delta (contested still pays its casualty delta).
        Radical side carries no morale (design §15.1), so
        morale_a_end stays 1.0."""
        if eng.end_kind == "suppressed":
            victory = MORALE_VICTORY_SUPPRESSED
        elif eng.end_kind == "detained":
            victory = MORALE_VICTORY_PREVAIL
        else:
            victory = 0.0
        delta = self._casualty_delta(
            eng.killed_b + eng.broken_b, eng.engaged_stock_b) + victory
        if delta != 0.0:
            self._apply_morale(force.force_id, delta)
        eng.morale_a_end = 1.0
        eng.morale_b_end = self.morale_of(force.force_id)
        # GP-E (GP11): a fought engagement records combat
        # experience for the force (R6). The force survives a
        # shootout (it is never routed here); the skirmish end
        # passes survived=False when the force is routed.
        record_combat_experience(self, force.force_id, True)

    def _gp_d_materialise_alliances(self, sec) -> None:
        """GP-D (Q3): one Alliance record per live kind="alliance"
        treaty, materialised from WarLayer.step reading the live
        treaty via sec.gov. Deduped by alliance_id (the treaty key:
        parties + formed_day). Terms render the live treaty dict;
        reliability starts at the filed initial."""
        gov = getattr(sec, "gov", None)
        if gov is None:
            return
        from world_sim.governments import (
            GP_D_ALLIANCE_RELIABILITY_INITIAL)
        for treaty in list(getattr(gov, "treaties", []) or []):
            if treaty.kind != "alliance":
                continue
            aid = (f"alliance:{treaty.parties[0]}:{treaty.parties[1]}"
                   f":{treaty.formed_day}")
            if any(a.alliance_id == aid
                   for a in self.war_rounds.alliances):
                continue
            terms = ", ".join(
                f"{k}={v}" for k, v in sorted(treaty.terms.items()))
            form_alliance(self, aid, list(treaty.parties), terms, [],
                          reliability=GP_D_ALLIANCE_RELIABILITY_INITIAL)

    def _gp_d_alliance_factor(self, sec, force, day: int,
                              ledger=None) -> float:
        """GP-D (Q4): honour-or-abandon for the engaged force's
        alliance, inside the live engagement paths. Returns the
        combat-power multiplier for the allied (force) side: the
        alliance_coordination factor on honour, 1.0 otherwise.
        Honour iff a live Alliance exists AND reliability >= the
        filed floor; honour raises reliability by the filed step
        and executes the side_payment transfer (if any); abandon
        lowers reliability by the filed step and cuts the force
        country's government reputation by 0.02 (floor 0.30, the
        :1308 pattern). Reliability step, transfer and reputation
        cut fire once per force per day, not once per round; the
        multiplier itself is stateless."""
        gov = getattr(sec, "gov", None)
        if gov is None:
            return 1.0
        country = gov._registry().country_of_town(force.town)
        if not country:
            return 1.0
        alliance = None
        for rec in self.war_rounds.alliances:
            if country in rec.members:
                alliance = rec
                break
        if alliance is None:
            return 1.0
        from world_sim.governments import (
            GP_D_ALLIANCE_RELIABILITY_ABANDON_STEP,
            GP_D_ALLIANCE_RELIABILITY_FLOOR,
            GP_D_ALLIANCE_RELIABILITY_HONOUR_STEP,
            GP_D_ALLIANCE_RELIABILITY_INITIAL)
        if getattr(alliance, "reliability", None) is None:
            alliance.reliability = GP_D_ALLIANCE_RELIABILITY_INITIAL
        key = getattr(force, "force_id", None)
        first = (key is not None
                 and key not in self._gp_d_honoured_today)
        if first:
            self._gp_d_honoured_today.add(key)
        if alliance.reliability >= GP_D_ALLIANCE_RELIABILITY_FLOOR:
            if first:
                alliance.reliability = min(
                    1.0, alliance.reliability
                    + GP_D_ALLIANCE_RELIABILITY_HONOUR_STEP)
                self._gp_d_alliance_transfer(sec, gov, alliance,
                                             country, day, ledger)
                # GP-F (GP19/Q4): honour writes the per-dyad
                # reputation too — the honoured country's standing
                # with each ally rises by the filed honour step.
                # (gov is the GovernmentsWorld; the dyad key is
                # (ally, country): country's standing as seen by
                # the ally.) Fires once per force per day (first).
                for _other in [m for m in alliance.members
                               if m != country]:
                    gov.write_dyad_reputation(
                        _other, country, min(
                            1.0, _gp_f_dyad_value(gov, _other, country,
                                                  0.60)
                            + GP_D_ALLIANCE_RELIABILITY_HONOUR_STEP),
                        day, "honour")
            return alliance_coordination(len(alliance.members))
        if first:
            alliance.reliability = max(
                0.0, alliance.reliability
                - GP_D_ALLIANCE_RELIABILITY_ABANDON_STEP)
            # GP-F (GP19/Q4): abandon writes the per-dyad
            # reputation too — the abandoner's standing with each
            # ally falls by the same 0.02 as the single-authority
            # cut below (kept: the GP-D settling tests assert it).
            # The dyad write reads the pre-cut reputation as its
            # base, so it runs before the cut. Fires once per
            # force per day (first).
            for _other in [m for m in alliance.members
                           if m != country]:
                gov.write_dyad_reputation(
                    _other, country, max(
                        0.30, _gp_f_dyad_value(gov, _other, country, 0.60)
                        - 0.02),
                    day, "abandon")
            entry = gov._registry().entries.get(country)
            if entry is not None:
                abandoner = gov.governments.get(entry.government_id)
                if abandoner is not None:
                    abandoner.reputation = max(
                        0.30, float(abandoner.reputation) - 0.02)
        return 1.0

    def _gp_d_alliance_transfer(self, sec, gov, alliance, country: str,
                                day: int, ledger=None) -> None:
        """GP-D (Q4): the side_payment term, executed only at honour
        time. The engaged country pays its ally for the honour: a
        paired treasury debit (with an F3 row) + revenue credit. No
        transfer at formation; no transfer when side_payment is 0.0
        or no ledger is reachable (the debit is atomic: no F3 row,
        no spending, no credit)."""
        treaty = None
        for t in gov.treaties:
            if t.kind == "alliance" and set(t.parties) == set(
                    alliance.members):
                treaty = t
                break
        if treaty is None:
            return
        amount = float(treaty.terms.get("side_payment", 0.0))
        if amount <= 0.0:
            return
        others = [m for m in alliance.members if m != country]
        if not others:
            return
        registry = gov._registry()
        sender_entry = registry.entries.get(country)
        receiver_entry = registry.entries.get(others[0])
        if sender_entry is None or receiver_entry is None:
            return
        sender = gov.governments.get(sender_entry.government_id)
        receiver = gov.governments.get(receiver_entry.government_id)
        if sender is None or receiver is None:
            return
        row = gov._gp_d_debit(sender, country, amount, day,
                              ledger=ledger)
        if row is not None:
            receiver.add_revenue(amount)

    def _gp_e_experience_of(self, force_id: str) -> float:
        """GP-E (GP11): the force's latest recorded combat
        experience (0.0 when it has never fought)."""
        exp = 0.0
        for entry in reversed(self.war_rounds.experience):
            if entry.force_id == force_id:
                exp = entry.experience
                break
        return exp

    def _gp_e_maybe_declare_civil_war(self, sec, force, radical,
                                      day: int) -> None:
        """GP-E (Q3): find-or-create the CivilWar for the force's
        country and the routing radical, and put it at stage
        \"war\". Aims come from the radical's parent group tags
        (sorted), falling back to the radical's own tags; empty
        when neither exists (no invented aims)."""
        gov = getattr(sec, "gov", None)
        country = None
        if gov is not None:
            country = gov._registry().country_of_town(force.town)
        if not country:
            return
        for cw in self.war_rounds.civil_wars:
            if cw.country == country and cw.insurgent_id == radical.entity_id:
                cw.stage = "war"
                return
        aims = []
        parent = None
        for pid in list(radical.parent_ids or []):
            parent = self._find_parent(sec, pid)
            if parent is not None:
                break
        tags = getattr(parent, "tags", None) if parent is not None else None
        if tags:
            aims = sorted(str(t) for t in tags)
        else:
            rtags = getattr(radical, "tags", None)
            if rtags:
                aims = sorted(str(t) for t in rtags)
        declare_civil_war(self, country, radical.entity_id, aims).stage = "war"

    def settle_engagement(self, eng, day: int) -> None:
        """GP-E (GP4): end an active engagement by settlement
        (the accepted bargain ends the fighting). The engagement
        closes with end_kind \"settled\"; a skirmish state for it
        is removed so WarLayer.step stops advancing it."""
        eng.status = "ended"
        eng.day_ended = day
        eng.end_kind = "settled"
        eng.morale_a_end = 1.0
        eng.morale_b_end = self.morale_of(eng.side_b)
        for key, state in list(self.active_skirmishes.items()):
            if state.engagement is eng:
                del self.active_skirmishes[key]

    def _gp_e_terminate_civil_wars(self, day: int) -> None:
        """GP-E (Q7): the live termination path in WarLayer.step.
        A war in stage \"war\" whose insurgent is suppressed or
        gone ends in a ceasefire; a war in stage \"ceasefire\"
        whose insurgent acts again accrues breach days, and
        freezes at the filed threshold (PEACE_VIOLATION_DAYS)."""
        for cw in list(self.war_rounds.civil_wars):
            war_id = f"{cw.country}:{cw.insurgent_id}"
            radical = self.radicals.get(cw.insurgent_id)
            if cw.stage == "war":
                if radical is None or radical.suppressed:
                    terminate_civil_war(self, cw, war_id=war_id)
                    self._gp_e_ceasefire_acts[war_id] = (
                        radical.acts if radical is not None else 0)
            elif cw.stage == "ceasefire":
                if radical is None:
                    continue
                baseline = self._gp_e_ceasefire_acts.get(war_id)
                if baseline is None:
                    self._gp_e_ceasefire_acts[war_id] = radical.acts
                    continue
                if radical.acts > baseline:
                    days = self._gp_e_breach_days.setdefault(war_id, [])
                    if day not in days:
                        days.append(day)
                    if len(days) >= PEACE_VIOLATION_DAYS:
                        terminate_civil_war(
                            self, cw, war_id=war_id, breach=True,
                            broken_days=len(days))

    def _shootout(self, sec, radical, force, level: str, day: int,
                  contact_effectiveness: float) -> None:
        """One-day shootout. Band-check FIRST (audit C11),
        now against morale-inclusive patrol CP: Q-M9
        recommended reading (same combat_power for band and
        ratio), tribunal confirmation pending. M-C4 flag:
        this moves the band from effectiveness to CP, so its
        width shifts by posture x line_state (defender 1.25x,
        travelled 0.75x) even before morale moves; the band
        constants 0.5/2.0 are unchanged. The band uses
        pre-contagion CP, since contagion is an
        engagement-start effect, not a contact effect."""
        eff_cap = radical.effective_capability()
        # Posture/line (design §2; posture: state force defends
        # its home town, the radical always attacks in Stage A).
        if force.kind == "police" and force.town == radical.location:
            posture, line, base_eff = (DEFENDER_POSTURE, LINE_HOME,
                                       force.patrol_effectiveness())
        elif force.kind == "police":
            posture, line, base_eff = (
                ATTACKER_POSTURE,
                line_state_for(force.town, radical.location),
                force.patrol_effectiveness())
        else:  # military committed staff: travelled, attacker
            posture, line, base_eff = (ATTACKER_POSTURE, LINE_TRAVELLED,
                                       force.effectiveness())
        cp_band = combat_power(base_eff, posture, line,
                               self.morale_of(force.force_id))
        band_low = round(SHOOTOUT_BAND_LOW * cp_band, 4)
        band_high = round(SHOOTOUT_BAND_HIGH * cp_band, 4)
        if cp_band <= 0 or contact_effectiveness <= 0 \
                or not (band_low <= eff_cap <= band_high):
            # Outside the band the existing act/arrest rules
            # already decide: no engagement. Act bookkeeping
            # happens once in step(), not here.
            return
        # Engagement starts: rout contagion from the last 7
        # days in this town lands now (joiner leg).
        self._apply_pending_contagion(force, radical.location, day)
        morale_b_start = self.morale_of(force.force_id)
        cp_b = combat_power(base_eff, posture, line, morale_b_start)
        # GP-D (Q4): the allied side's combat power carries the
        # honour factor when the force's country holds a live
        # alliance (1.0 otherwise). The band above is unaffected.
        cp_b = cp_b * self._gp_d_alliance_factor(sec, force, day)
        cp_a = combat_power(eff_cap, ATTACKER_POSTURE,
                            line_state_for(radical.location, radical.location),
                            1.0)
        # GP-E (Q5): first-strike bonus multiplies the attacker's
        # effective combat power for the round outcome (the
        # escape/prevail ratio) only. cp_a_start keeps the base
        # power (pinned by test_shootout_c1); the bonus is
        # recorded on the engagement.
        ratio = cp_a * GP_E_FIRST_STRIKE_BONUS / cp_b
        # Engaged stock (M-C5): police fight at full trained;
        # military at committed staff (same rule as skirmish).
        engaged_b = float(force.trained) if force.kind == "police" \
            else min(COMMITTED_MILITARY_STAFF, float(force.trained))
        eng = Engagement(
            engagement_id=self._next_id("eng"), scale="shootout",
            day_started=day, place=radical.location,
            side_a=radical.entity_id, side_b=force.force_id,
            cp_a_start=cp_a, cp_b_start=cp_b, rounds_fought=1,
            first_strike_bonus=GP_E_FIRST_STRIKE_BONUS,
            band_low=band_low, band_high=band_high,
            capability=eff_cap, contact_effectiveness=contact_effectiveness,
            morale_a_start=1.0, morale_b_start=morale_b_start,
            engaged_stock_a=float(radical.size),
            engaged_stock_b=engaged_b)
        self.engagements.append(eng)
        self._fought_today.add(force.force_id)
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
            self._finish_shootout_morale(eng, force)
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
            self._finish_shootout_morale(eng, force)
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
        self._finish_shootout_morale(eng, force)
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
        # Rout contagion from the last 7 days in this town
        # lands at engagement start (joiner leg).
        self._apply_pending_contagion(force, radical.location, day)
        morale_b_start = self.morale_of(force.force_id)
        if force.kind == "police":
            cp_b = combat_power(force.effectiveness(),
                                DEFENDER_POSTURE if force.town == radical.location
                                else ATTACKER_POSTURE,
                                line_state_for(force.town, radical.location),
                                morale_b_start)
            committed = float(force.trained)
        else:
            cp_b = combat_power(force.effectiveness(),
                                ATTACKER_POSTURE, LINE_TRAVELLED,
                                morale_b_start)
            committed = min(COMMITTED_MILITARY_STAFF, float(force.trained))
        cp_a = combat_power(radical.effective_capability(),
                            ATTACKER_POSTURE,
                            line_state_for(radical.location, radical.location),
                            1.0)
        eng = Engagement(
            engagement_id=self._next_id("eng"), scale="skirmish",
            day_started=day, place=radical.location,
            side_a=radical.entity_id, side_b=force.force_id,
            cp_a_start=cp_a, cp_b_start=cp_b, rounds_fought=0,
            capability=radical.effective_capability(),
            contact_effectiveness=force.effectiveness(),
            morale_a_start=1.0, morale_b_start=morale_b_start,
            engaged_stock_a=float(radical.size),
            engaged_stock_b=committed)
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
        self._fought_today.add(force.force_id)
        # Current combat power (posture/line as at start; the
        # stand-in does not move within Stage A). Morale is
        # the live per-force value: event deltas from other
        # engagements today already apply, daily drivers
        # apply at end of day (WarLayer.step).
        cp_a = combat_power(radical.effective_capability(),
                            ATTACKER_POSTURE,
                            line_state_for(radical.location, radical.location),
                            1.0)
        if force.kind == "police":
            cp_b = combat_power(
                force.effectiveness(),
                DEFENDER_POSTURE if force.town == radical.location
                else ATTACKER_POSTURE,
                line_state_for(force.town, radical.location),
                self.morale_of(force.force_id))
        else:
            cp_b = combat_power(force.effectiveness(),
                                ATTACKER_POSTURE, LINE_TRAVELLED,
                                self.morale_of(force.force_id))
        # GP-D (Q4): the allied side's combat power carries the
        # honour factor when the force's country holds a live
        # alliance (1.0 otherwise).
        cp_b = cp_b * self._gp_d_alliance_factor(sec, force, day)
        # GP-E (Q5): first-strike bonus multiplies the attacker's
        # effective combat power on the first round only
        # (state.rounds == 0). The loss split and rout check use
        # the effective power; cp_a_start keeps the base power.
        if state.rounds == 0:
            cp_a = cp_a * GP_E_FIRST_STRIKE_BONUS
            eng.first_strike_bonus = GP_E_FIRST_STRIKE_BONUS
        # GP-E (GP11): the force's accumulated combat experience
        # mitigates its losses (the R6 reader). No record yet
        # means no mitigation (existing engagements unaffected).
        mitigation = experience_mitigation(
            self._gp_e_experience_of(force.force_id))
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
                     SKIRMISH_DAILY_LOSS_CAP_SHARE * stock_b) * (1.0 - mitigation)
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
            # Engagement-end morale (drivers 1, 2, 6). Rout:
            # force routed takes precedence when both sides
            # are below the rout share (no victory bonus
            # while routed); radical routed is a force
            # victory (+0.10); suppressed is a force victory
            # (+0.08); exhausted/withdrawn pay only their
            # casualty delta. Casualty delta is computed on
            # engagement totals, capped -0.20 (driver 1).
            if end == "rout":
                if state.low_cp_days_b >= SKIRMISH_ROUT_DAYS:
                    eng.routed_side = "b"
                elif state.low_cp_days_a >= SKIRMISH_ROUT_DAYS:
                    eng.routed_side = "a"
            casualty = self._casualty_delta(
                eng.killed_b + eng.broken_b, eng.engaged_stock_b)
            if end == "rout" and eng.routed_side == "b":
                delta = casualty + MORALE_ROUT_DELTA
            elif end == "rout":
                delta = casualty + MORALE_VICTORY_ROUTED
            elif end == "suppressed":
                delta = casualty + MORALE_VICTORY_SUPPRESSED
            else:  # exhausted | withdrawn: 0 beyond casualties
                delta = casualty
            if delta != 0.0:
                self._apply_morale(force.force_id, delta)
            eng.morale_a_end = 1.0
            eng.morale_b_end = self.morale_of(force.force_id)
            if end == "rout" and eng.routed_side == "b":
                self._record_rout(sec, force, radical.location, day)
            # GP-E (GP11): record combat experience for the force
            # at engagement end. The force survived unless it was
            # routed.
            record_combat_experience(
                self, force.force_id,
                not (end == "rout" and eng.routed_side == "b"))
            # GP-E (Q3): a force routed by the insurgent escalates
            # the fight to a civil war (first live
            # declare_civil_war call).
            if end == "rout" and eng.routed_side == "b":
                self._gp_e_maybe_declare_civil_war(sec, force, radical, day)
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
                    from world_sim.security_forces import TraineeCohort
                    force.trainees.append(TraineeCohort(
                        count=rejoin, entered_day=day))
            force.broken_entries = kept

    # -- daily step -----------------------------------------------------
    def step(self, sec) -> None:
        """One war day inside ``SecurityForcesWorld.step``.
        Fast path: with no radicals and no parents, nothing
        happens except the morale daily drivers (rest
        recovery, elation decay, counter resets -- forces
        with no morale state and no field activity are
        skipped, so existing worlds step unchanged).
        Morale daily drivers run at the END of the day in
        all paths, after force steps and engagements, so
        fought-today and shortage factors are current."""
        day = sec.day
        self._fought_today = set()
        self._gp_d_honoured_today = set()
        # GP-D (Q3): materialise one Alliance record per live
        # kind="alliance" treaty before the fast path, so alliances
        # exist even in quiet worlds (no radicals, no engagements).
        self._gp_d_materialise_alliances(sec)
        # GP-E (Q7): civil-war termination (ceasefire on a
        # suppressed/gone insurgent; frozen on a breached
        # ceasefire). Runs before the fast path so a war ends
        # even in a quiet world.
        self._gp_e_terminate_civil_wars(day)
        parents = self.parent_groups(sec)
        if not self.radicals and not parents \
                and not self.active_skirmishes:
            self._morale_daily(sec)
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
                    # No engagement-end delta on a forced
                    # withdrawal, but the record still closes
                    # with the force's current morale.
                    state.engagement.morale_a_end = 1.0
                    if force is not None:
                        state.engagement.morale_b_end = \
                            self.morale_of(force.force_id)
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
                # GP-F (GP20): the live act outcome reaches the
                # leak collection step when a graph is attached;
                # no graph attached -> no leak written.
                graph = getattr(self, "information_graph", None)
                if graph is not None:
                    from world_sim.security import (
                        collect_radical_act_leak)
                    collect_radical_act_leak(self, radical, day, graph)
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
        self._morale_daily(sec)


# ---------------------------------------------------------------- war rounds
# Programme 28: war rounds and combat records + pure functions.
# Design rule for this section: records first, application second.
# Every record here is readable by a later layer, exactly like
# Stage A's disruption flag (output layer owns application),
# town_grievance_delta (governments layer consumes later), and
# pending_war_deaths_local (People builder's queue). Where a
# consumer lives in another module, the record says so and the
# application stays deferred -- never smuggled in by editing
# another file. No existing constant or threshold changes:
# every constant below is new. No existing method changes:
# step(), shootouts, and skirmishes run exactly as before;
# these records are written by the new functions below, and
# live-chain wiring of each flow is a separate, later build.

# Spoils: fraction of the loser's remaining stocks awarded
# to the victor at battle end, plus the salvage window.
SPOILS_FRACTION = 0.25
SALVAGE_WINDOW_DAYS = 30

# Stand-down: days over which a force moves from its wartime
# target staff toward its peacetime level after peace.
STAND_DOWN_DAYS = 90

# Entrenchment: daily decay without maintenance, and the cap
# on the defender-posture bonus an entrenchment level buys.
ENTRENCHMENT_DECAY_DAILY = 0.01
ENTRENCHMENT_POSTURE_CAP = 0.50

# Desertion: a small ongoing daily rate, charged only when
# morale sits below its floor or trust below its floor.
DESERTION_MORALE_FLOOR = 0.60
DESERTION_TRUST_FLOOR = 0.40
DESERTION_BASE_DAILY = 0.005

# Weariness: slow decay of the war-weariness stock after peace.
WEARINESS_DECAY_DAILY = 0.01

# Peace terms: consecutive broken-compliance days that count
# as a violation (audit proposal; tribunal-settable).
PEACE_VIOLATION_DAYS = 7

# Siege: inbound-flow factor while a cut-line battle runs at
# the town. The factor is computed here; food_chain.py owns
# applying it to town inbound flows (deferred).
SIEGE_INBOUND_FACTOR = 0.50

# Combat experience: gain per survived battle, daily decay,
# and the cap on commander-error mitigation.
EXPERIENCE_PER_BATTLE = 0.05
EXPERIENCE_DECAY_DAILY = 0.001
EXPERIENCE_MITIGATION_CAP = 0.20

# Veteran pension: tribunal-settable rate per veteran stock
# per day. Payment itself lives with the treasury layer.
VETERAN_PENSION_RATE = 0.02

# Alliance: coordination bonus per additional member, capped.
ALLIANCE_COORDINATION_BONUS = 0.10
ALLIANCE_COORDINATION_CAP = 1.30

# Surrender: combat-power ratio below this, with the line cut
# and stocks below floor, surrenders instead of routing.
SURRENDER_CP_RATIO = 0.50

# Fog of war: perception error band around true strength.
# Perception is deterministic: perceived = true * (1 + band
# * judgment), judgment in [-1, 1] from the leader record.
FOG_NOISE_BAND = 0.25

# Mobilisation scope levels, chosen at declaration.
MOBILISATION_LEVELS = ("limited", "full")

# Facility repair: cost units repaired per day at full payment.
REPAIR_RATE_PER_DAY = 10.0

# War declaration finance: cost per staff per day for the
# first-month assessment. The treasury charge itself lives
# with the treasury layer (deferred).
DECLARATION_COST_PER_STAFF_DAY = 2.00
DECLARATION_FIRST_MONTH_DAYS = 30.0


@dataclass
class SpoilsRecord:
    """Spoils awarded at battle end (R11)."""

    battle_id: str
    place: str
    victor: str
    loser_stocks: Dict[str, float] = field(default_factory=dict)
    fraction: float = SPOILS_FRACTION
    awarded: Dict[str, float] = field(default_factory=dict)
    window_end_day: int = 0


@dataclass
class HouseholdWarContribution:
    """Household war-finance leg (GP9-household, register
    6066-6068): a per-family bond record. household_id carries
    the paying family's entity_id; fork_pending is False: the
    person-cash fork has landed, and every record filed by
    declare_war follows a real Family.cash debit plus a ledger
    DebitRow (edge family_to_treasury_bond)."""

    household_id: str
    war_id: str
    bonds: float = 0.0
    day: int = 0
    fork_pending: bool = False


@dataclass
class StandDownPlan:
    """Post-peace stand-down decision rule only (R7, narrowed).
    The exit mechanism itself is N3's discharge record, not
    this plan. Target staff falls linearly toward the
    peacetime level over STAND_DOWN_DAYS."""

    force_id: str
    wartime_level: float = 0.0
    peacetime_level: float = 0.0
    start_day: int = 0
    days: int = STAND_DOWN_DAYS


@dataclass
class Entrenchment:
    """Entrenchment stock per place (R8). Built by engineering
    deployments, decaying without maintenance, buying a capped
    addition to defender posture."""

    place: str
    level: float = 0.0
    last_maintained_day: int = 0


@dataclass
class Alliance:
    """Alliance record (R10): members, terms, shared aims.

    GP-D (Q4): reliability starts at the filed initial
    (GP_D_ALLIANCE_RELIABILITY_INITIAL) and moves ONLY on
    honour/abandon outcomes, never tuned (O7)."""

    alliance_id: str
    members: List[str] = field(default_factory=list)
    terms: str = ""
    shared_aims: List[str] = field(default_factory=list)
    # 0.0 is a placeholder only; form_alliance always sets the filed
    # initial (GP_D_ALLIANCE_RELIABILITY_INITIAL).
    reliability: float = 0.0


@dataclass
class SiegeState:
    """Siege state per town (R13). A cut-line battle running
    at the town sets inbound_factor to SIEGE_INBOUND_FACTOR;
    food_chain.py owns applying it (deferred)."""

    town: str
    battle_id: str
    cut_line: bool = False
    start_day: int = 0
    inbound_factor: float = 1.0


@dataclass
class LeaderLedgerEntry:
    """One per-leader ledger row (G2-3). Sanction flag is
    distinct from decision quality: the two must never blur
    into one approval number."""

    leader_id: str
    decision: str = ""
    estimate: float = 0.0
    outcome: float = 0.0
    day: int = 0
    sanction: bool = False


@dataclass
class EvacuationDecision:
    """Ordered evacuation (G2-5). Ordered, costed, and
    reversible by decision -- distinct from §7.3 flight,
    which is panic flow. Return keys to peace/ceasefire."""

    town: str
    destination: str = ""
    duration_days: int = 0
    grievance_price: float = 0.0
    return_key: str = "peace"  # peace | ceasefire
    day: int = 0


@dataclass
class Mobilisation:
    """War-scope level (G2-6). Limited and total war must not mobilise identically."""

    country: str
    war_id: str
    level: str = "limited"  # limited | full
    day: int = 0


@dataclass
class CombatExperience:
    """Force-level combat experience (R6). Surviving battles
    raises it; it decays daily; it mitigates commander error
    up to EXPERIENCE_MITIGATION_CAP."""

    force_id: str
    battles_survived: int = 0
    experience: float = 0.0


@dataclass
class DesertionEvent:
    """One desertion flow record (R9). Ongoing, small, per day
    when trust is low or morale below floor. Deserters flow
    into the §7.3 displaced stock."""

    force_id: str
    day: int = 0
    count: float = 0.0
    trust: float = 0.0
    morale: float = 0.0
    destination: str = "displaced"


@dataclass
class WarWeariness:
    """War-weariness stock (R12). Deaths per capita plus
    displacement plus duration, decaying slowly after peace.
    A peace-decision input, not a defeat memory."""

    country: str
    war_id: str
    weariness: float = 0.0
    deaths_per_capita: float = 0.0
    displacement: float = 0.0
    duration_days: int = 0
    at_peace: bool = False


@dataclass
class FollowerTrust:
    """Follower-trust stock (G2-2). One stock per leader and
    follower group, outside war and families. Trust moves on
    decision quality, never on outcome approval alone."""

    leader_id: str
    group: str = ""
    trust: float = 0.0


@dataclass
class DefeatMemory:
    """Defeat stock (G2-4). Reparations paid, territory-use
    lost, deaths per capita in the last war, slow decay.
    Feeds the NEXT war as a sixth tension component; the
    tension index itself lives elsewhere (application
    deferred)."""

    country: str
    deaths_per_capita: float = 0.0
    reparations: float = 0.0
    territory_use_lost: float = 0.0
    day: int = 0
    decay_daily: float = 0.01


@dataclass
class PeaceTermViolation:
    """Peace-term violation consequence (G3-1). Compliance
    false for PEACE_VIOLATION_DAYS returns the dyad to crisis
    by a re-taken decision, never automatic war, plus a
    tension feed. Mediated terms additionally lose the
    mediator's leverage."""

    war_id: str
    term: str = ""
    broken_days: int = 0
    violated: bool = False
    mediated: bool = False
    mediator_leverage_lost: bool = False


@dataclass
class Occupation:
    """Occupation administration for a gained-use place
    (G3-2). Tax recipient and grievance target default to the
    occupier (builder choice; tribunal question Q-R3-7 open).
    Policing force and resistance pressure are recorded."""

    place: str
    occupier: str = ""
    tax_recipient: str = ""
    grievance_target: str = ""
    policing_force: str = ""
    resistance: float = 0.0


@dataclass
class FacilityRepair:
    """Battle-damage repair rule (G3-3). Repairer defaults to
    the committing forces (builder choice; tribunal question
    Q-R3-9 open). Unpaid recovery is zero: paid share scales
    the recovery rate, so paid versus unpaid recovery differ."""

    facility: str
    damage: float = 0.0
    cost: float = 0.0
    paid: float = 0.0
    repairer: str = "committing_forces"
    priority: int = 0


@dataclass
class VeteranRecord:
    """Veteran stock and pension rule (G3-4). Stock persists
    until W3; pension accrues at stock times rate; arrears
    feed grievance and association pressure via the G5 ledger.
    Payment itself lives with the treasury layer."""

    country: str
    count: float = 0.0
    pension_rate: float = VETERAN_PENSION_RATE
    arrears: float = 0.0
    grievance: float = 0.0


@dataclass
class GroupMerge:
    """Population-group merge record (W2). Merged size is the
    sum; support is the size-weighted mean; secrecy is the
    minimum (a merged group is as secret as its most secret
    part). No merge path resets support. Merged size feeds
    capability via size * (0.4 + support)."""

    group_a: str
    group_b: str
    merged_size: float = 0.0
    merged_support: float = 0.0
    merged_secrecy: float = 0.0


@dataclass
class PrisonerRecord:
    """Held-prisoner record (W4). Capturing side, captured
    count, holding place, and return flow back to trainees.
    This is what makes the prisoner_return aim satisfiable."""

    engagement_id: str
    capturing_side: str = ""
    count: float = 0.0
    holding_place: str = ""
    returned_to_trainees: float = 0.0


@dataclass
class SurrenderRecord:
    """Battlefield surrender outcome (R3). A force whose
    combat-power ratio falls below SURRENDER_CP_RATIO with
    its line cut and stocks below floor surrenders instead
    of routing: remaining trained become held staff."""

    engagement_id: str
    force_id: str
    remaining_trained: float = 0.0
    held: float = 0.0


@dataclass
class PowerTrajectory:
    """GP-E (Q4): one projected-power trajectory row per
    ordered dyad per stepped day. Projected combat power is
    the posture-implied power (combat_power over the dyad's
    p/c rows); share_a is a's projected share. Recorded, not
    local-only: the Q6 initiation payoff reads it back."""

    dyad: Tuple[str, str]
    day: int
    projected_a: float
    projected_b: float
    share_a: float
    p: float
    c: float


@dataclass
class CommanderRecord:
    """Commander record (R1), keyed by force_id. Judgment,
    perception, and trust are the commander's traits; the
    perception step and estimate fields live here. One
    commander record serves both the war use and the §9
    security-commander use -- unified, never duplicated."""

    force_id: str
    judgment: float = 0.0  # [-1, 1]: perception bias
    trust: float = 0.0
    perception_bias: float = 0.0


@dataclass
class Leader:
    """General leader layer (G2-1). The shared pattern --
    trait plus perception plus ledger plus follower stock
    plus relief -- specified once, instantiated per leader
    kind: commander, holder, head, faction, company."""

    leader_id: str
    kind: str = "commander"  # commander | holder | head |
    # faction | company
    trait: float = 0.0
    perception: float = 0.0
    follower_stock: float = 0.0
    relief: bool = False  # mid-term replacement available


@dataclass
class WarDeathAttribution:
    """Home-town attribution for military war deaths (W3).
    Attacker deaths debit the force home town when known;
    defender deaths in their own town debit the engagement
    town; otherwise deaths debit the home-country pool with
    a stated town split (pool_split). Never debit attacker
    casualties to defender civilians."""

    engagement_id: str
    killed: float = 0.0
    home_town: str = ""
    debit_town: str = ""
    pool: bool = False
    pool_split: str = ""


@dataclass
class Perception:
    """Fog-of-war perception record (R2). Perceived strength
    is the true strength through the leader's judgment bias;
    decisions read perceived, never true, strength."""

    engagement_id: str
    true_a: float = 0.0
    true_b: float = 0.0
    perceived_a: float = 0.0
    perceived_b: float = 0.0
    judgment: float = 0.0


@dataclass
class CivilWar:
    """Civil-war / intra-country war state (R4). Country plus
    insurgent force or group, stages adapted from §6.1, aims
    drawn from the conflict ladder's demand set."""

    country: str
    insurgent_id: str = ""
    stage: str = "tension"  # peace | tension | crisis | war |
    # ceasefire | frozen
    aims: List[str] = field(default_factory=list)


@dataclass
class WarDeclarationCost:
    """War finance assessment (R5). Declaring war is assessed
    a cost; the treasury charge itself lives with the
    treasury layer (deferred). First-month total is staff
    times rate times days."""

    country: str
    war_id: str
    staff: float = 0.0
    scope: str = "limited"
    rate_per_staff_day: float = DECLARATION_COST_PER_STAFF_DAY
    total_first_month: float = 0.0


@dataclass
class CountryFormation:
    """Per-country military/police formation (W1). Military
    and police per country entry, town label equals country,
    labour aggregated per country. Actual force creation
    lives in the security layer (deferred); this registry is
    what B2 reads to know which formations exist."""

    country: str
    military_staff: float = 0.0
    police_staff: float = 0.0
    towns: List[str] = field(default_factory=list)
    readiness: float = 0.0


# ---------------------------------------------------------------- war-round math
# Pure functions: no layer state, no I/O, deterministic.


# GP22-R TEST-ONLY spoils_for: no live world_sim caller (fixpoint census, register 6081-6083); revival deletes this label in the same commit.
def spoils_for(loser_stocks: Dict[str, float],
              fraction: float = SPOILS_FRACTION) -> Dict[str, float]:
    """Victor's share of each loser stock at battle end."""
    return {good: stock * fraction for good, stock in loser_stocks.items()}


# GP22-R TEST-ONLY stand_down_target: no live world_sim caller (fixpoint census, register 6081-6083); revival deletes this label in the same commit.
def stand_down_target(wartime: float, peacetime: float, day: int,
                      start_day: int = 0,
                      days: int = STAND_DOWN_DAYS) -> float:
    """Linear stand-down target: wartime level at start_day,
    peacetime level at start_day + days, clamped both ends."""
    if days <= 0:
        return peacetime
    progress = (day - start_day) / days
    progress = max(0.0, min(1.0, progress))
    return wartime + (peacetime - wartime) * progress


# GP22-R TEST-ONLY entrenchment_bonus: no live world_sim caller (fixpoint census, register 6081-6083); revival deletes this label in the same commit.
def entrenchment_bonus(level: float) -> float:
    """Defender-posture bonus from an entrenchment level,
    capped at ENTRENCHMENT_POSTURE_CAP."""
    return max(0.0, min(ENTRENCHMENT_POSTURE_CAP, level * 0.01))


# GP22-R TEST-ONLY entrenchment_decay: no live world_sim caller (fixpoint census, register 6081-6083); revival deletes this label in the same commit.
def entrenchment_decay(level: float, days_without_maintenance: int) -> float:
    """Entrenchment level after decay without maintenance."""
    level = level * ((1.0 - ENTRENCHMENT_DECAY_DAILY)
                     ** max(0, days_without_maintenance))
    return max(0.0, level)


def alliance_coordination(member_count: int) -> float:
    """Coordination factor for combined engagements: 1.0 plus
    ALLIANCE_COORDINATION_BONUS per additional member, capped."""
    if member_count <= 1:
        return 1.0
    return min(ALLIANCE_COORDINATION_CAP,
               1.0 + ALLIANCE_COORDINATION_BONUS * (member_count - 1))


# GP22-R TEST-ONLY siege_inbound_factor: no live world_sim caller (fixpoint census, register 6081-6083); revival deletes this label in the same commit.
def siege_inbound_factor(cut_line: bool) -> float:
    """Town inbound-flow factor under siege: the siege factor
    while a cut-line battle runs at the town, else 1.0."""
    return SIEGE_INBOUND_FACTOR if cut_line else 1.0


# GP22-R TEST-ONLY desertion_rate: no live world_sim caller (fixpoint census, register 6081-6083); revival deletes this label in the same commit.
def desertion_rate(morale: float, trust: float) -> float:
    """Ongoing daily desertion rate: zero while morale and
    trust hold their floors, else DESERTION_BASE_DAILY."""
    if morale >= DESERTION_MORALE_FLOOR and trust >= DESERTION_TRUST_FLOOR:
        return 0.0
    return DESERTION_BASE_DAILY


def experience_after(current: float, survived: bool,
                     days: int = 0) -> float:
    """Experience after a battle and daily decay. Surviving a
    battle adds EXPERIENCE_PER_BATTLE; decay never goes below
    zero and mitigation never exceeds its cap at read time."""
    value = current + (EXPERIENCE_PER_BATTLE if survived else 0.0)
    value = value * ((1.0 - EXPERIENCE_DECAY_DAILY) ** max(0, days))
    return max(0.0, value)


def experience_mitigation(experience: float) -> float:
    """Commander-error mitigation from experience, capped."""
    return max(0.0, min(EXPERIENCE_MITIGATION_CAP, experience))


# GP22-R TEST-ONLY weariness_after: no live world_sim caller (fixpoint census, register 6081-6083); revival deletes this label in the same commit.
def weariness_after(current: float, deaths_per_capita: float,
                    displacement: float, duration_days: int,
                    at_peace: bool) -> float:
    """Weariness stock: deaths per capita plus displacement
    plus duration accrue; after peace it decays slowly."""
    value = current + deaths_per_capita + displacement + duration_days * 0.001
    if at_peace:
        value = value * (1.0 - WEARINESS_DECAY_DAILY)
    return max(0.0, value)


# GP22-R TEST-ONLY revanchism_input: no live world_sim caller (fixpoint census, register 6081-6083); revival deletes this label in the same commit.
def revanchism_input(memory: "DefeatMemory", days_since: int) -> float:
    """Sixth tension component from a defeat memory: deaths
    per capita plus reparations plus territory-use lost,
    decayed by days since the defeat."""
    raw = (memory.deaths_per_capita + memory.reparations
           + memory.territory_use_lost)
    return max(0.0, raw * ((1.0 - memory.decay_daily)
                           ** max(0, days_since)))


def peace_violated(broken_days: int) -> bool:
    """A peace term is violated after PEACE_VIOLATION_DAYS of
    broken compliance."""
    return broken_days >= PEACE_VIOLATION_DAYS


# GP22-R TEST-ONLY surrender_check: no live world_sim caller (fixpoint census, register 6081-6083); revival deletes this label in the same commit.
def surrender_check(cp_ratio: float, line_cut: bool,
                    stocks_below_floor: bool) -> bool:
    """Surrender condition: combat-power ratio below
    SURRENDER_CP_RATIO, line cut, stocks below floor."""
    return (cp_ratio < SURRENDER_CP_RATIO and line_cut
            and stocks_below_floor)


# GP22-R TEST-ONLY perceived_strength: no live world_sim caller (fixpoint census, register 6081-6083); revival deletes this label in the same commit.
def perceived_strength(true_strength: float, judgment: float) -> float:
    """Fog-of-war perception: true strength through the
    leader's judgment bias, judgment in [-1, 1]."""
    judgment = max(-1.0, min(1.0, judgment))
    return max(0.0, true_strength * (1.0 + FOG_NOISE_BAND * judgment))


# GP22-R TEST-ONLY nearest_town: no live world_sim caller (fixpoint census, register 6081-6083); revival deletes this label in the same commit.
def nearest_town(origin: tuple, candidates: Dict[str, tuple]) -> tuple:
    """Nearest town to origin from candidate places with
    (lat, lon) coordinates. Returns (place, distance_km)
    by equirectangular approximation, or ("", 0.0) when no
    candidate carries coordinates."""
    if not candidates:
        return ("", 0.0)
    best_place = ""
    best_dist = 0.0
    for place, (lat, lon) in candidates.items():
        dlat = (lat - origin[0]) * 111.0
        dlon = (lon - origin[1]) * 111.0
        dist = (dlat * dlat + dlon * dlon) ** 0.5
        if best_place == "" or dist < best_dist:
            best_place = place
            best_dist = dist
    return (best_place, best_dist)


# GP22-R TEST-ONLY merge_groups: no live world_sim caller (fixpoint census, register 6081-6083); revival deletes this label in the same commit.
def merge_groups(size_a: float, support_a: float, secrecy_a: float,
                 size_b: float, support_b: float,
                 secrecy_b: float) -> GroupMerge:
    """Group merge rule (W2): size sums, support is the
    size-weighted mean, secrecy is the minimum. No merge path
    resets support."""
    total = size_a + size_b
    if total <= 0.0:
        return GroupMerge(group_a="", group_b="", merged_size=0.0,
                          merged_support=0.0,
                          merged_secrecy=min(secrecy_a, secrecy_b))
    support = (size_a * support_a + size_b * support_b) / total
    return GroupMerge(group_a="", group_b="", merged_size=total,
                      merged_support=support,
                      merged_secrecy=min(secrecy_a, secrecy_b))


# GP22-R TEST-ONLY merged_capability: no live world_sim caller (fixpoint census, register 6081-6083); revival deletes this label in the same commit.
def merged_capability(merged_size: float, merged_support: float) -> float:
    """Capability of a merged group: size * (0.4 + support)."""
    return merged_size * (0.4 + merged_support)


# GP22-R TEST-ONLY attribute_death: no live world_sim caller (fixpoint census, register 6081-6083); revival deletes this label in the same commit.
def attribute_death(is_attacker: bool, home_town: str,
                    engagement_town: str, country: str) -> tuple:
    """Death-debit town for one killed record. Attacker deaths
    debit the force home town when known; defender deaths in
    their own town debit the engagement town; otherwise the
    home-country pool debits with a stated town split.
    Returns (debit_town, pool_flag)."""
    if is_attacker and home_town:
        return (home_town, False)
    if not is_attacker and engagement_town:
        return (engagement_town, False)
    return (f"pool:{country}", True)


# GP22-R TEST-ONLY repair_days: no live world_sim caller (fixpoint census, register 6081-6083); revival deletes this label in the same commit.
def repair_days(cost: float, paid: float) -> Optional[float]:
    """Days to repair a facility at REPAIR_RATE_PER_DAY, scaled
    by paid share. Unpaid (paid share zero) never recovers:
    returns None."""
    if cost <= 0.0:
        return 0.0
    if paid <= 0.0:
        return None
    paid_share = min(1.0, paid / cost)
    return cost / (REPAIR_RATE_PER_DAY * paid_share)


# GP22-R TEST-ONLY pension_due: no live world_sim caller (fixpoint census, register 6081-6083); revival deletes this label in the same commit.
def pension_due(count: float, rate: float = VETERAN_PENSION_RATE) -> float:
    """Pension due per day: veteran stock times rate."""
    return max(0.0, count) * rate


@dataclass
class WarRounds:
    """All war-round registries, one list per record kind.
    Plain containers so they pickle with the world (M-C3).
    WarLayer owns exactly one of these as ``war_rounds``."""

    spoils: List[SpoilsRecord] = field(default_factory=list)
    household_finance: List[HouseholdWarContribution] = field(
        default_factory=list)
    stand_down_plans: List[StandDownPlan] = field(default_factory=list)
    entrenchments: List[Entrenchment] = field(default_factory=list)
    alliances: List[Alliance] = field(default_factory=list)
    sieges: List[SiegeState] = field(default_factory=list)
    leader_ledger: List[LeaderLedgerEntry] = field(default_factory=list)
    evacuations: List[EvacuationDecision] = field(default_factory=list)
    mobilisations: List[Mobilisation] = field(default_factory=list)
    experience: List[CombatExperience] = field(default_factory=list)
    desertions: List[DesertionEvent] = field(default_factory=list)
    weariness: List[WarWeariness] = field(default_factory=list)
    follower_trust: List[FollowerTrust] = field(default_factory=list)
    defeat_memory: List[DefeatMemory] = field(default_factory=list)
    peace_violations: List[PeaceTermViolation] = field(
        default_factory=list)
    occupations: List[Occupation] = field(default_factory=list)
    facility_repairs: List[FacilityRepair] = field(default_factory=list)
    veterans: List[VeteranRecord] = field(default_factory=list)
    group_merges: List[GroupMerge] = field(default_factory=list)
    prisoners: List[PrisonerRecord] = field(default_factory=list)
    surrenders: List[SurrenderRecord] = field(default_factory=list)
    commanders: List[CommanderRecord] = field(default_factory=list)
    leaders: List[Leader] = field(default_factory=list)
    death_attributions: List[WarDeathAttribution] = field(
        default_factory=list)
    perceptions: List[Perception] = field(default_factory=list)
    civil_wars: List[CivilWar] = field(default_factory=list)
    declaration_costs: List[WarDeclarationCost] = field(
        default_factory=list)
    country_formations: List[CountryFormation] = field(
        default_factory=list)
    # GP-E (Q4): one projected-power trajectory row per ordered
    # dyad per stepped day (29th registry, NEW in GP-E).
    power_trajectories: List[PowerTrajectory] = field(
        default_factory=list)


# ---------------------------------------------------------------- war-round writes
# Each function appends exactly one record to the layer's
# registries and returns it. No existing layer state changes.


# GP22-R TEST-ONLY record_spoils: no live world_sim caller (fixpoint census, register 6081-6083); revival deletes this label in the same commit.
def record_spoils(layer, battle_id: str, place: str, victor: str,
                  loser_stocks: Dict[str, float], day: int) -> SpoilsRecord:
    """Award spoils at battle end (R11)."""
    record = SpoilsRecord(
        battle_id=battle_id, place=place, victor=victor,
        loser_stocks=dict(loser_stocks),
        awarded=spoils_for(loser_stocks),
        window_end_day=day + SALVAGE_WINDOW_DAYS)
    layer.war_rounds.spoils.append(record)
    return record


def record_household_contribution(layer, household_id: str, war_id: str,
                                  bonds: float, day: int
                                  ) -> HouseholdWarContribution:
    """File a household war-bond contribution (GP9-household,
    register 6066-6068): household_id carries the paying
    family's entity_id; fork_pending is False — the person-cash
    fork has landed and the cash movement (Family.cash debit +
    ledger DebitRow, then reader-gated treasury credit) is
    performed by declare_war around this record."""
    record = HouseholdWarContribution(
        household_id=household_id, war_id=war_id, bonds=bonds, day=day,
        fork_pending=False)
    layer.war_rounds.household_finance.append(record)
    return record


# GP22-R TEST-ONLY plan_stand_down: no live world_sim caller (fixpoint census, register 6081-6083); revival deletes this label in the same commit.
def plan_stand_down(layer, force_id: str, wartime: float,
                    peacetime: float, start_day: int) -> StandDownPlan:
    """Plan post-peace stand-down (R7 decision rule only)."""
    record = StandDownPlan(
        force_id=force_id, wartime_level=wartime,
        peacetime_level=peacetime, start_day=start_day)
    layer.war_rounds.stand_down_plans.append(record)
    return record


# GP22-R TEST-ONLY build_entrenchment: no live world_sim caller (fixpoint census, register 6081-6083); revival deletes this label in the same commit.
def build_entrenchment(layer, place: str, level: float,
                       day: int) -> Entrenchment:
    """Build or refresh an entrenchment stock (R8)."""
    record = Entrenchment(place=place, level=level,
                          last_maintained_day=day)
    layer.war_rounds.entrenchments.append(record)
    return record


def form_alliance(layer, alliance_id: str, members: List[str],
                  terms: str, aims: List[str],
                  reliability: Optional[float] = None) -> Alliance:
    """Form an alliance (R10). GP-D (Q4): reliability defaults to
    the filed initial (GP_D_ALLIANCE_RELIABILITY_INITIAL)."""
    if reliability is None:
        from world_sim.governments import (
            GP_D_ALLIANCE_RELIABILITY_INITIAL)
        reliability = GP_D_ALLIANCE_RELIABILITY_INITIAL
    record = Alliance(alliance_id=alliance_id, members=list(members),
                      terms=terms, shared_aims=list(aims),
                      reliability=float(reliability))
    layer.war_rounds.alliances.append(record)
    return record


# GP22-R TEST-ONLY declare_siege: no live world_sim caller (fixpoint census, register 6081-6083); revival deletes this label in the same commit.
def declare_siege(layer, town: str, battle_id: str, day: int) -> SiegeState:
    """Declare a siege: a cut-line battle running at the town
    (R13). The inbound factor is computed here; food_chain
    owns applying it."""
    record = SiegeState(town=town, battle_id=battle_id, cut_line=True,
                        start_day=day,
                        inbound_factor=siege_inbound_factor(True))
    layer.war_rounds.sieges.append(record)
    return record


# GP22-R TEST-ONLY record_leader_entry: no live world_sim caller (fixpoint census, register 6081-6083); revival deletes this label in the same commit.
def record_leader_entry(layer, leader_id: str, decision: str,
                        estimate: float, outcome: float, day: int,
                        sanction: bool = False) -> LeaderLedgerEntry:
    """Append one leader track-record row (G2-3)."""
    record = LeaderLedgerEntry(
        leader_id=leader_id, decision=decision, estimate=estimate,
        outcome=outcome, day=day, sanction=sanction)
    layer.war_rounds.leader_ledger.append(record)
    return record


# GP22-R TEST-ONLY order_evacuation: no live world_sim caller (fixpoint census, register 6081-6083); revival deletes this label in the same commit.
def order_evacuation(layer, town: str, destination: str,
                     duration_days: int, grievance_price: float,
                     return_key: str, day: int) -> EvacuationDecision:
    """Order an evacuation before battle (G2-5)."""
    record = EvacuationDecision(
        town=town, destination=destination, duration_days=duration_days,
        grievance_price=grievance_price, return_key=return_key, day=day)
    layer.war_rounds.evacuations.append(record)
    return record


# GP22-R TEST-ONLY set_mobilisation: no live world_sim caller (fixpoint census, register 6081-6083); revival deletes this label in the same commit.
def set_mobilisation(layer, country: str, war_id: str, level: str,
                     day: int) -> Mobilisation:
    """Set a war-scope mobilisation level (G2-6)."""
    if level not in MOBILISATION_LEVELS:
        raise ValueError(f"unknown mobilisation level: {level!r}")
    record = Mobilisation(country=country, war_id=war_id, level=level,
                          day=day)
    layer.war_rounds.mobilisations.append(record)
    return record


def record_combat_experience(layer, force_id: str, survived: bool,
                             days: int = 0) -> CombatExperience:
    """Accumulate combat experience (R6)."""
    current = 0.0
    battles = 0
    for entry in layer.war_rounds.experience:
        if entry.force_id == force_id:
            current = entry.experience
            battles = entry.battles_survived
    record = CombatExperience(
        force_id=force_id,
        battles_survived=battles + (1 if survived else 0),
        experience=experience_after(current, survived, days))
    layer.war_rounds.experience.append(record)
    return record


def record_power_trajectory(layer, dyad: Tuple[str, str], day: int,
                            projected_a: float, projected_b: float,
                            share_a: float, p: float, c: float
                            ) -> PowerTrajectory:
    """GP-E (Q4): one projected-power trajectory row per ordered
    dyad per stepped day. Projected combat power is the
    posture-implied power (combat_power over the dyad's p/c
    rows); share_a is a's projected share. Recorded, not
    local-only: the Q6 initiation payoff reads it back."""
    record = PowerTrajectory(
        dyad=dyad, day=day, projected_a=projected_a,
        projected_b=projected_b, share_a=share_a, p=p, c=c)
    layer.war_rounds.power_trajectories.append(record)
    return record


# GP22-R TEST-ONLY record_desertion: no live world_sim caller (fixpoint census, register 6081-6083); revival deletes this label in the same commit.
def record_desertion(layer, force_id: str, day: int, staff: float,
                     trust: float, morale: float) -> DesertionEvent:
    """Record one day of desertion flow (R9). Deserters flow
    into the §7.3 displaced stock as a dict record."""
    rate = desertion_rate(morale, trust)
    record = DesertionEvent(force_id=force_id, day=day,
                            count=staff * rate, trust=trust,
                            morale=morale)
    layer.war_rounds.desertions.append(record)
    return record


# GP22-R TEST-ONLY record_weariness: no live world_sim caller (fixpoint census, register 6081-6083); revival deletes this label in the same commit.
def record_weariness(layer, country: str, war_id: str,
                     deaths_per_capita: float, displacement: float,
                     duration_days: int, at_peace: bool) -> WarWeariness:
    """Accumulate war-weariness stock (R12)."""
    current = 0.0
    for entry in layer.war_rounds.weariness:
        if entry.country == country and entry.war_id == war_id:
            current = entry.weariness
    record = WarWeariness(
        country=country, war_id=war_id,
        weariness=weariness_after(current, deaths_per_capita,
                                  displacement, duration_days, at_peace),
        deaths_per_capita=deaths_per_capita, displacement=displacement,
        duration_days=duration_days, at_peace=at_peace)
    layer.war_rounds.weariness.append(record)
    return record


# GP22-R TEST-ONLY record_follower_trust: no live world_sim caller (fixpoint census, register 6081-6083); revival deletes this label in the same commit.
def record_follower_trust(layer, leader_id: str, group: str,
                          trust: float) -> FollowerTrust:
    """Record a follower-trust stock (G2-2)."""
    record = FollowerTrust(leader_id=leader_id, group=group, trust=trust)
    layer.war_rounds.follower_trust.append(record)
    return record


# GP22-R TEST-ONLY record_defeat: no live world_sim caller (fixpoint census, register 6081-6083); revival deletes this label in the same commit.
def record_defeat(layer, country: str, deaths_per_capita: float,
                  reparations: float, territory_use_lost: float,
                  day: int) -> DefeatMemory:
    """Record a defeat memory (G2-4)."""
    record = DefeatMemory(
        country=country, deaths_per_capita=deaths_per_capita,
        reparations=reparations, territory_use_lost=territory_use_lost,
        day=day)
    layer.war_rounds.defeat_memory.append(record)
    return record


def record_peace_violation(layer, war_id: str, term: str,
                            broken_days: int, mediated: bool
                            ) -> PeaceTermViolation:
    """Record a peace-term compliance state (G3-1)."""
    violated = peace_violated(broken_days)
    record = PeaceTermViolation(
        war_id=war_id, term=term, broken_days=broken_days,
        violated=violated, mediated=mediated,
        mediator_leverage_lost=bool(violated and mediated))
    layer.war_rounds.peace_violations.append(record)
    return record


# GP22-R TEST-ONLY occupy_place: no live world_sim caller (fixpoint census, register 6081-6083); revival deletes this label in the same commit.
def occupy_place(layer, place: str, occupier: str,
                 policing_force: str) -> Occupation:
    """Administer a gained-use place (G3-2). Tax recipient and
    grievance target default to the occupier."""
    record = Occupation(
        place=place, occupier=occupier, tax_recipient=occupier,
        grievance_target=occupier, policing_force=policing_force)
    layer.war_rounds.occupations.append(record)
    return record


# GP22-R TEST-ONLY record_facility_damage: no live world_sim caller (fixpoint census, register 6081-6083); revival deletes this label in the same commit.
def record_facility_damage(layer, facility: str, damage: float,
                           cost: float, paid: float,
                           repairer: str = "committing_forces",
                           priority: int = 0) -> FacilityRepair:
    """Record battle damage and its repair terms (G3-3)."""
    record = FacilityRepair(
        facility=facility, damage=damage, cost=cost, paid=paid,
        repairer=repairer, priority=priority)
    layer.war_rounds.facility_repairs.append(record)
    return record


# GP22-R TEST-ONLY record_veteran: no live world_sim caller (fixpoint census, register 6081-6083); revival deletes this label in the same commit.
def record_veteran(layer, country: str, count: float,
                   unpaid_days: int = 0) -> VeteranRecord:
    """Record a veteran stock (G3-4). Arrears accrue at stock
    times rate per unpaid day; grievance equals arrears."""
    due = pension_due(count) * unpaid_days
    record = VeteranRecord(country=country, count=count, arrears=due,
                           grievance=due)
    layer.war_rounds.veterans.append(record)
    return record


# GP22-R TEST-ONLY record_group_merge: no live world_sim caller (fixpoint census, register 6081-6083); revival deletes this label in the same commit.
def record_group_merge(layer, size_a: float, support_a: float,
                       secrecy_a: float, size_b: float, support_b: float,
                       secrecy_b: float) -> GroupMerge:
    """Merge two population groups (W2)."""
    record = merge_groups(size_a, support_a, secrecy_a,
                          size_b, support_b, secrecy_b)
    layer.war_rounds.group_merges.append(record)
    return record


# GP22-R TEST-ONLY hold_prisoners: no live world_sim caller (fixpoint census, register 6081-6083); revival deletes this label in the same commit.
def hold_prisoners(layer, engagement_id: str, capturing_side: str,
                   count: float, holding_place: str) -> PrisonerRecord:
    """Hold staff as prisoners of war (W4)."""
    record = PrisonerRecord(
        engagement_id=engagement_id, capturing_side=capturing_side,
        count=count, holding_place=holding_place)
    layer.war_rounds.prisoners.append(record)
    return record


# GP22-R TEST-ONLY surrender_force: no live world_sim caller (fixpoint census, register 6081-6083); revival deletes this label in the same commit.
def surrender_force(layer, engagement_id: str, force_id: str,
                    cp_ratio: float, line_cut: bool,
                    stocks_below_floor: bool,
                    remaining_trained: float) -> Optional[SurrenderRecord]:
    """Surrender a force (R3). Returns None when the surrender
    condition does not hold; otherwise remaining trained
    become held staff."""
    if not surrender_check(cp_ratio, line_cut, stocks_below_floor):
        return None
    record = SurrenderRecord(
        engagement_id=engagement_id, force_id=force_id,
        remaining_trained=remaining_trained, held=remaining_trained)
    layer.war_rounds.surrenders.append(record)
    return record


# GP22-R TEST-ONLY register_commander: no live world_sim caller (fixpoint census, register 6081-6083); revival deletes this label in the same commit.
def register_commander(layer, force_id: str, judgment: float,
                       trust: float) -> CommanderRecord:
    """Register a commander (R1). One record serves the war
    use and the §9 security-commander use."""
    record = CommanderRecord(
        force_id=force_id, judgment=judgment, trust=trust,
        perception_bias=judgment)
    layer.war_rounds.commanders.append(record)
    return record


# GP22-R TEST-ONLY register_leader: no live world_sim caller (fixpoint census, register 6081-6083); revival deletes this label in the same commit.
def register_leader(layer, leader_id: str, kind: str, trait: float,
                    perception: float) -> Leader:
    """Register a leader in the general layer (G2-1)."""
    record = Leader(leader_id=leader_id, kind=kind, trait=trait,
                    perception=perception)
    layer.war_rounds.leaders.append(record)
    return record


# GP22-R TEST-ONLY attribute_war_death: no live world_sim caller (fixpoint census, register 6081-6083); revival deletes this label in the same commit.
def attribute_war_death(layer, engagement_id: str, killed: float,
                        is_attacker: bool, home_town: str,
                        engagement_town: str, country: str
                        ) -> WarDeathAttribution:
    """Attribute war deaths to a debit town (W3)."""
    debit_town, pool = attribute_death(
        is_attacker, home_town, engagement_town, country)
    record = WarDeathAttribution(
        engagement_id=engagement_id, killed=killed, home_town=home_town,
        debit_town=debit_town, pool=pool,
        pool_split=f"pool:{country}" if pool else "")
    layer.war_rounds.death_attributions.append(record)
    return record


# GP22-R TEST-ONLY record_perception: no live world_sim caller (fixpoint census, register 6081-6083); revival deletes this label in the same commit.
def record_perception(layer, engagement_id: str, true_a: float,
                      true_b: float, judgment: float) -> Perception:
    """Record fog-of-war perception (R2)."""
    record = Perception(
        engagement_id=engagement_id, true_a=true_a, true_b=true_b,
        perceived_a=perceived_strength(true_a, judgment),
        perceived_b=perceived_strength(true_b, judgment),
        judgment=judgment)
    layer.war_rounds.perceptions.append(record)
    return record


def declare_civil_war(layer, country: str, insurgent_id: str,
                      aims: List[str]) -> CivilWar:
    """Declare a civil-war state (R4)."""
    record = CivilWar(country=country, insurgent_id=insurgent_id,
                      stage="tension", aims=list(aims))
    layer.war_rounds.civil_wars.append(record)
    return record


def terminate_civil_war(layer, civil_war, war_id: str = "",
                        breach: bool = False, broken_days: int = 0
                        ) -> CivilWar:
    """GP-E (Q7): terminate a civil war. Ceasefire when the
    insurgent is suppressed or gone; frozen on a breach of the
    ceasefire (broken compliance >= PEACE_VIOLATION_DAYS).
    Writes civil_wars (the stage change is on the record) and,
    on breach, a peace_violations row. Never writes the treaty
    record (TreatyRecord.kind admits accord|alliance only)."""
    civil_war.stage = "frozen" if breach else "ceasefire"
    if breach:
        record_peace_violation(
            layer,
            war_id or f"{civil_war.country}:{civil_war.insurgent_id}",
            "ceasefire", broken_days, False)
    return civil_war


def assess_declaration_cost(layer, country: str, war_id: str,
                            staff: float, scope: str
                            ) -> WarDeclarationCost:
    """Assess the cost of declaring war (R5). The treasury
    charge itself lives with the treasury layer."""
    total = (staff * DECLARATION_COST_PER_STAFF_DAY
             * DECLARATION_FIRST_MONTH_DAYS)
    record = WarDeclarationCost(
        country=country, war_id=war_id, staff=staff, scope=scope,
        total_first_month=total)
    layer.war_rounds.declaration_costs.append(record)
    return record


def declare_war(layer, country: str, war_id: str, staff: float,
                scope: str, day: int, government,
                household_cash_ledger, towns) -> dict:
    """Live declaration path (GP9-household, register 6066-6068):
    declare war and pay for it. Settling: one war cost is paid
    from a named treasury, and one household bond moves cash.
    (1) Resolve bond payers through the ledger (option 4: ledger
    resolves via _families_fn/_families_by_town, HousingWorld
    authoritative; war.py debits; ledger never moves cash).
    Towns non-empty with ledger/resolver None raises BEFORE any
    spending; empty towns / no cash -> raised 0.0 honest.
    (2) Assess the declaration cost (staff x $2.00 x 30 days) and
    debit the declaring treasury in full via add_spending(total)
    — the skirmish debit to Force.cash is NOT a treasury payment
    and is never used here. (3) Compulsory bond (no consent
    mechanism invented): target=total_first_month,
    raised=min(target, sum eligible cash), all cash>0 families
    in the declaring towns deduped by entity_id ascending, each
    debited min(cash, remaining) from Family.cash, recorded via
    ledger.record_family_bond (payer family:<entity_id>, payee
    treasury:<country>, edge family_to_treasury_bond) and a
    HouseholdWarContribution (household_id=entity_id,
    fork_pending=False). (4) Reader-gated credit: the
    CashDebitReader bond maxima must hold within 1e-6 before
    add_revenue(raised) credits the treasury separately.
    Returns {"cost": WarDeclarationCost, "raised": float,
    "contributions": [HouseholdWarContribution]}. No war fires on
    canonical seeds, so this path moves no canonical figure."""
    towns_list = [str(town) for town in (towns or [])]
    target = (float(staff) * DECLARATION_COST_PER_STAFF_DAY
              * DECLARATION_FIRST_MONTH_DAYS)
    plan = []
    if towns_list:
        if household_cash_ledger is None or getattr(
                household_cash_ledger, "_families_fn", None) is None:
            raise ValueError(
                "declare_war: towns non-empty but household cash "
                "ledger/resolver missing; bond payers cannot be "
                "resolved, no treasury spending performed")
        plan = household_cash_ledger.bond_payers(towns_list, target)
    cost = assess_declaration_cost(layer, country, war_id, staff, scope)
    total = float(cost.total_first_month)
    government.add_spending(total)
    contributions = []
    raised = 0.0
    for fam, town, amount in plan:
        before = float(fam.cash)
        fam.cash = before - float(amount)
        after = float(fam.cash)
        household_cash_ledger.record_family_bond(
            day, town, country, str(fam.entity_id), amount,
            before, after)
        contributions.append(record_household_contribution(
            layer, str(fam.entity_id), war_id, float(amount), day))
        raised += float(amount)
    if raised > 0.0:
        from world_sim.cash_debit import CashDebitReader

        reader = CashDebitReader(
            household_cash_ledger, None, None, None)
        reader.step(int(day))
        gap = reader.maxima["family_to_treasury_bond_vs_live"]
        if gap > 1e-6:
            raise ValueError(
                "declare_war: bond reader identity gap "
                f"{gap:.3e} > 1e-6; treasury credit withheld")
        government.add_revenue(raised)
    return {"cost": cost, "raised": raised,
            "contributions": contributions}


# GP22-R TEST-ONLY register_country_formation: no live world_sim caller (fixpoint census, register 6081-6083); revival deletes this label in the same commit.
def register_country_formation(layer, country: str, military_staff: float,
                               police_staff: float, towns: List[str]
                               ) -> CountryFormation:
    """Register a per-country formation (W1). Force creation
    itself lives in the security layer."""
    record = CountryFormation(
        country=country, military_staff=military_staff,
        police_staff=police_staff, towns=list(towns),
        readiness=1.0 if (military_staff > 0.0
                          or police_staff > 0.0) else 0.0)
    layer.war_rounds.country_formations.append(record)
    return record


def validate_lane_j_trace(trace) -> bool:
    """Lane J (register 6329): a trace proves only the filed-held
    form -- GP13 held, detection absent, leak identity-free,
    fingerprint self-consistent. Any live/closed claim fails."""
    try:
        if not isinstance(trace, dict) or trace.get("off"):
            return False
        if trace["gp13_status"] != "held":
            return False
        if trace["detection"] != "absent":
            return False
        if trace["leak_identity_free"] is not True:
            return False
        for key in ("radicals", "engagements", "active_skirmishes",
                    "leak_signals", "declaration_costs",
                    "household_contributions", "war_rounds_total",
                    "morale_forces"):
            if not isinstance(trace[key], int) or trace[key] < 0:
                return False
        fields = {k: v for k, v in trace.items()
                  if k not in ("fingerprint", "proved")}
        want = hashlib.md5(
            repr(sorted(fields.items())).encode("utf-8")).hexdigest()
        return trace["fingerprint"] == want
    except (KeyError, TypeError, ValueError, AttributeError):
        return False


def _lane_j_trace(layer) -> Dict:
    """Measured-absence trace for GP13/war (register 6329).
    Read-only: counts live layer state, names detection absent,
    checks filed leak signals carry no group identity. Never
    creates a detection/org record or consent surface."""
    if getattr(layer, "_lane_j_off", False):
        return {"proved": False, "off": True}
    identity_fields = ("entity_id", "name", "parent_ids", "tags",
                       "group", "group_id", "radical_id")
    leak_identity_free = all(
        not any(hasattr(sig, f) for f in identity_fields)
        for sig in getattr(layer, "leak_signals", []))
    war_rounds = getattr(layer, "war_rounds", None)
    rounds_total = 0
    declaration_costs = 0
    household_contributions = 0
    if war_rounds is not None:
        for value in vars(war_rounds).values():
            if isinstance(value, (list, dict)):
                rounds_total += len(value)
        declaration_costs = len(
            getattr(war_rounds, "declaration_costs", []))
        household_contributions = len(
            getattr(war_rounds, "household_finance", []))
    trace = {
        "gp13_status": "held",
        "detection": "absent",
        "radicals": len(getattr(layer, "radicals", {})),
        "engagements": len(getattr(layer, "engagements", [])),
        "active_skirmishes": len(
            getattr(layer, "active_skirmishes", {})),
        "leak_signals": len(getattr(layer, "leak_signals", [])),
        "leak_identity_free": bool(leak_identity_free),
        "information_graph_attached": (
            getattr(layer, "information_graph", None) is not None),
        "declaration_costs": declaration_costs,
        "household_contributions": household_contributions,
        "war_rounds_total": rounds_total,
        "morale_forces": len(getattr(layer, "morale", {})),
    }
    trace["fingerprint"] = hashlib.md5(
        repr(sorted(trace.items())).encode("utf-8")).hexdigest()
    proved = validate_lane_j_trace(trace)
    if getattr(layer, "detection_records", None):
        proved = False
    trace["proved"] = bool(proved)
    return trace
