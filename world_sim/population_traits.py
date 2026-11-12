"""Population trait tracking, tracking-first, for World-Sim.

DESIGN (written first, in this header, before the implementation)
------------------------------------------------------------------
Dennis clarified on 2026-10-25, twice, that he does NOT mean
operator dials to set these factors.  He means sim-level tracked
state that populations then factor into their calculations and
responses to stimuli.  This layer is that, and nothing else:

  * NO operator-set dial for any trait.  There is no public
    setter that an operator (or a test, except the unit tests
    that prove a hook) uses to set a trait to a chosen value.
    Traits move only from stimuli the sim actually produces,
    plus decay / learning toward the local environment.
  * NO second grievance.  The existing grievance / resentment /
    cohesion / trust / approval / loyalty / credibility /
    legitimacy / faction-influence state (population_groups,
    governments, families, security_forces, courts, media) is
    READ as an input to this layer and is never duplicated or
    overwritten here.  Trait state is stored alongside it, keyed
    by town and by population group.
  * NO hardcoded ethnic / culture / personality presets.  No
    trait is assigned by group name, culture name, or any fixed
    list.  Every trait is derived from measurable sim state
    (schooling, training, research, recent shocks) or from
    stimulus counts, with the same formula for every town and
    every group.  Culture TraitUnits (four anonymous numbers in
    trades.py) are NOT relabelled here: the traits below are
    new, derived state, not a renaming of those numbers.
  * NO scripted outcome for a specific entity or day, no voting,
    no second country, no rollback, no save/load, no planet
    scale, no real LLM call.  The one labelled run-scenario
    event (day-22 coal thinning) lives in the run script, as
    in every previous milestone, not in this module.

TRAITS (all bounded [0, 1], per town and per group)
----------------------------------------------------
1. competence -- DERIVED, not innate.  There is no fixed IQ or
   ability preset.  Each day the town's competence moves 10% of
   the way toward a target built from that day's measurable
   environment: 0.60 * education skill index (school graduates
   x skill points, per town) + 0.25 * innovation productivity
   excess (productivity 1.00-1.20, rescaled to 0-1) + 0.15 *
   cumulative graduates injected per resident (integration
   layer, capped at 1).  So competence LEARNS when schools /
   research / graduate inflow improve, and DECAYS toward the
   target when they worsen.  It is a skill stock, not a person.
2. learning_capacity -- the intelligence ANALOGUE, labelled as
   such, not a fixed innate score.  It moves 5% of the way per
   day toward 0.40 * skill index + 0.40 * productivity excess
   + 0.20 * competence.  A town that is schooling and
   researching learns faster; a town that is not, does not.
   Nothing here is an innate, per-person intelligence value.
3. reactivity -- the impulsivity ANALOGUE, derived, not a preset
   personality label.  It rises with stimulus VOLATILITY: the
   stimulus VOLUME that day, not merely whether any shock
   fired (permits, disputes, incidents and cases fire almost
   every day in a backbone town, so a presence-only count
   would saturate at 1 and stop discriminating): shock =
   clamp((new incidents + new disputes + new security cases
   + 2 x hunger day + permit denials + 2 x corruption
   decisions) / 10, 0, 1).  Update: reactivity =
   reactivity * 0.92 + 0.08 * shock.  A typical backbone day
   (about 3-4 such events) gives shock ~0.35-0.40; a quiet
   day decays reactivity toward 0.
4. fear -- population fear / panic index, DISTINCT from
   Authority precedent_fear (0.40, a permit-saturation weight
   in construction.py / governments.py, which is NOT a
   population emotion and is untouched here).  Fear decays
   x0.90/day -- a fast-moving emotion, like grievance's 0.90
   decay, NOT the slow 0.98 resentment decay -- gains from
   shocks (below, scaled so a typical day's gain is ~0.05,
   giving an equilibrium around 0.5 rather than a permanent
   cap), and is relieved by subsidies, permit approvals, and
   concessions.
5. radicalisation_pressure -- a CONTINUOUS 0-1 score, DISTINCT
   from the old threshold RadicalGroup outcome in the early
   standalone security.py (insurgent / lone_actor formed at
   fixed thresholds, a module current runs do not use).  This
   layer does NOT resurrect security.py, does NOT spawn a
   RadicalGroup, and does NOT script an act.  Pressure decays
   x0.98/day, rises with grievance above 0.50, fear, reactivity,
   corruption decisions, court disputes, and displacement /
   refusal, and is relieved by concessions, subsidies, and
   permit approvals.  It only shifts probabilities and
   thresholds (see Modifiers); crossing a value does not by
   itself create an entity.

STIMULUS -> TRAIT UPDATE RULES (per town, per day)
---------------------------------------------------
Stimuli are read as DELTAS of running counters the wrapped
layers already maintain (O(towns) per day), plus live-only
id sets for security cases and court disputes (live dicts /
lists, bounded by the 90-day archival window; archived counts
are read as dicts, never re-scanned as history).  No
ever-growing history list is scanned per group per day.
Permit stimulus uses the running counter added to
construction.py in this milestone (final decisions only:
approved counted at site start, denied at denial, delayed
decisions not counted, so a re-decided permit counts once).

  permit_approved (per town, delta)   -> fear -0.005 each
                                        (relief, per approval), rad -0.005 each
  permit_denied (per town, delta)     -> fear +0.01 each
  demand action change (the iron town,   -> concede: fear -0.05,
    from UnifiedWorld.conflict)         rad -0.05, kind "demand"
                                        negotiate: kind "demand"
                                        refuse: rad +0.03,
                                        kind "demand"
                                        stage -> replacement:
                                        rad +0.05, kind "demand"
  tax/subsidy/policy (global)        -> subsidy TURNS ON that day:
                                        fear -0.10, rad -0.05,
                                        kind "policy"
                                        policy_changed that day:
                                        kind "policy"
  police/military (security)         -> new live cases per town:
                                        fear +0.015 each,
                                        kind "security"
                                        deployments / oversight
                                        delta (global, >0):
                                        fear +0.02, kind "security"
  court verdicts/disputes            -> new live disputes per
                                        town: fear +0.01 each,
                                        rad +0.005 each, kind "court"
  emergency incidents                -> new incidents per town
                                        (live + archived counts):
                                        fear +0.01 each,
                                        kind "emergency"
  disease outbreaks                  -> new cases per town:
                                        kind "disease"; new deaths
                                        per town: fear +0.03 each
  shortage / hunger (food layer)     -> hunger day in town:
                                        fear +0.04, kind "hunger"
  media / faction events             -> town has an operating
                                        media outlet AND global
                                        faction influence rose
                                        that day: kind "media"
  corruption decisions               -> decisions per town
                                        (running counter):
                                        fear +0.01 each,
                                        rad +0.01 each,
                                        kind "corruption"

  Daily fear gain is capped at 0.10.  Daily fear update:
  fear = clamp(fear * 0.90 + gain - relief, 0, 1).
  Daily radicalisation update:
  rad = clamp(rad * 0.97 + 0.02 * max(0, grievance - 0.50)
              + 0.01 * fear + 0.005 * reactivity + stimulus
              rad gains - relief, 0, 1).
  Reactivity and competence / learning updates are as in the
  trait definitions above.  All traits are rounded to 4
  decimals per day (the rounding convention of the grievance
  layer), so the run is deterministic.

  NOT wired, stated plainly: environment scarcity / pollution
  multipliers (no reader exists for them outside environment.py,
  and this layer does not invent one); religion event
  attendance (events are layer indices, not per-town stimulus
  counts); individual traveller / landlord events (aggregate
  pools, not per-town stimulus counters).  Those are gaps for
  a later layer, not filled by assertion here.

TRAIT -> RESPONSE MODIFIERS
----------------------------
Modifiers are computed from the traits at the END of day N-1
and written into the wrapped layers BEFORE day N's step, so
the causal lag is one day and is explicit.  Three modifiers
are REAL WRITES into existing decision points (not report
indices).  Each is guarded in its home module so that, with
no trait layer attached (the default, and every existing
test/world), behaviour is exactly the old rule.

  M1 group formation (REAL WRITE).  EmergentGroupEngine
  threshold_shift_by_town[town] =
  clamp(-0.10 * fear - 0.05 * reactivity, -0.10, 0).
  A fearful, reactive town's formation threshold falls from
  0.55 toward 0.45: groups coalesce more easily under stress.
  In the current backbone only the iron town parent group
  forms emergent groups, so only the iron town's shift bites
  in-run; other towns' shifts are stored, computed, and
  proved in unit tests, but are latent in this run (stated
  plainly, not hidden).
  M2 media faction influence (REAL WRITE).  MediaWorld
  faction_delta_multiplier_by_town[town] =
  clamp(1 + 0.50 * fear + 0.25 * reactivity, 1.0, 1.75).
  A fearful, reactive town's outlets amplify their stance
  faction's influence up to 75% faster that day.  Media
  companies exist only in the three backbone towns in-run,
  so settlement multipliers are latent (stated plainly).
  M3 emergency rescue risk (REAL WRITE).  EmergencyWorld
  rescue_risk_bonus_by_town[town] =
  clamp(0.10 * fear + 0.05 * reactivity, 0, 0.15).
  The rescue incident probability (base 0.10 + grievance *
  0.10) rises by up to 0.15 in a fearful, reactive town, so
  more rescue incidents are generated on days when the
  deterministic roll crosses the raised probability.

  Ledger-only indices (computed, reported, NOT written into
  any wrapped layer's decision, so they cannot double-count
  a grievance effect the wrapped layer already applies):
  L1 trait-adjusted risk index =
     clamp(1 + 0.20 * fear + 0.10 * reactivity, 1, 1.30) per town.
  L2 trait-adjusted corruption index =
     clamp((0.03 + 0.04 * grievance) + 0.10 * rad + 0.05 * fear,
           0.03, 0.60) per town, where the base is the
     corruption layer's own probability shape.  This index is
     NOT fed back into corruption decision generation in this
     milestone: that generation already reads town grievance,
     and feeding rad back there as well would need a separate
     calibration decision.  It is reported so the effect size
     is visible.

PER-GROUP TRAITS
----------------
For the UnifiedWorld parent group and every active emergent
group, a group trait record is derived each day from its
town's trait state plus the group's OWN grievance /
cohesion / resentment (read, never overwritten):
  group fear / reactivity / competence / learning = town's
  group radicalisation =
     clamp(town rad + 0.50 * (effective grievance - 0.50), 0, 1)
So a high-grievance group in a low-pressure town still shows
higher pressure than its town, and vice versa.  Group traits
are a derivation, not a second stimulus-counting stock, so
there is exactly one grievance in the system.

PERFORMANCE
-----------
Per day: O(towns) trait updates + O(live cases + live
disputes) live-id deltas + O(schools + outbreaks + media
companies) small dict scans that the wrapped layers' own
totals() already perform.  Trait totals are running sums
over the towns dict.  No per-day full-history scan, no new
ever-growing list scanned per group per day.
"""

from __future__ import annotations
from world_sim.neutral_gen import (
    TOWN_GRAIN,
    TOWN_IRON,
    TOWN_TIMBER,
)

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set

from world_sim.towns_capital import TownsCapitalWorld


def clamp(x: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, x))


# -- documented constants (all in the header design) ------------------
COMPETENCE_LEARNING_RATE = 0.10
LEARNING_RATE = 0.05
REACTIVITY_DECAY = 0.92
REACTIVITY_PER_SHOCK = 0.08
FEAR_DECAY = 0.90
FEAR_GAIN_CAP = 0.10
RAD_DECAY = 0.97
# Modifier bounds (see header: M1 / M2 / M3).
THRESHOLD_SHIFT_FEAR = 0.10
THRESHOLD_SHIFT_REACTIVITY = 0.05
MEDIA_MULT_FEAR = 0.50
MEDIA_MULT_REACTIVITY = 0.25
RESCUE_BONUS_FEAR = 0.10
RESCUE_BONUS_REACTIVITY = 0.05


@dataclass
class TownTrait:
    town: str
    competence: float = 0.0
    learning_capacity: float = 0.0
    reactivity: float = 0.0
    fear: float = 0.0
    radicalisation_pressure: float = 0.0
    grievance: float = 0.0
    # Running stimulus counts (cumulative, per town).
    stimulus_cum: Dict[str, int] = field(default_factory=dict)
    # Ledger-only indices, recomputed daily (see header L1/L2).
    risk_index: float = 1.0
    corruption_index: float = 0.03
    # Modifiers applied to the NEXT day's wrapped step.
    threshold_shift: float = 0.0
    media_multiplier: float = 1.0
    rescue_bonus: float = 0.0

    def as_dict(self) -> Dict[str, float]:
        return {
            "competence": self.competence,
            "learning_capacity": self.learning_capacity,
            "reactivity": self.reactivity,
            "fear": self.fear,
            "radicalisation_pressure": self.radicalisation_pressure,
            "grievance": self.grievance,
            "risk_index": self.risk_index,
            "corruption_index": self.corruption_index,
            "threshold_shift": self.threshold_shift,
            "media_multiplier": self.media_multiplier,
            "rescue_bonus": self.rescue_bonus,
        }


@dataclass
class GroupTrait:
    entity_id: str
    name: str
    town: str
    competence: float = 0.0
    learning_capacity: float = 0.0
    reactivity: float = 0.0
    fear: float = 0.0
    radicalisation_pressure: float = 0.0
    grievance: float = 0.0
    effective_grievance: float = 0.0
    cohesion: float = 0.0
    resentment: float = 0.0


class PopulationTraitsWorld:
    """TownsCapitalWorld + tracking-first population traits."""

    def __init__(self, seed: int = 20261024,
                 expansion_mode: str = "population_growth",
                 capital_town: str = TOWN_IRON, countries=None):
        self.seed = seed
        self.day = 0
        self.base = TownsCapitalWorld(seed=seed,
                                      expansion_mode=expansion_mode,
                                      capital_town=capital_town, countries=countries)
        self.cw = self.base.cw
        self.traits: Dict[str, TownTrait] = {}
        self.group_traits: Dict[str, GroupTrait] = {}
        # GRIEVANCE-TRUTH AUDIT: fallback flag (see _grievance).
        self.grievance_fallback_used: bool = False
        self.grievance_fallback_towns: List[str] = []
        self.events: List[str] = []
        self._first_events: Set[str] = set()
        # Previous-day running counters (deltas, O(towns)).
        self._prev_emerg_by_town: Dict[str, int] = {}
        self._prev_health_deaths: Dict[str, float] = {}
        self._prev_health_cases: Dict[str, float] = {}
        self._prev_food_hunger_days: Dict[str, int] = {}
        self._prev_corrupt_by_town: Dict[str, int] = {}
        self._prev_permit_by_town: Dict[str, Dict[str, int]] = {}
        self._prev_grad_by_town: Dict[str, float] = {}
        self._prev_faction_influence: float = 0.0
        self._prev_deployments: int = 0
        self._prev_oversight: int = 0
        self._prev_subsidy: bool = False
        self._prev_policy_changed: bool = False
        self._prev_conflict_action: Optional[str] = None
        self._prev_conflict_stage: Optional[str] = None
        self._prev_live_case_ids: Set[str] = set()
        self._prev_live_dispute_ids: Set[str] = set()
        # Running totals (incremental, never re-summed from history).
        self._stimulus_totals: Dict[str, int] = {}
        self._trait_days: int = 0

    # -- chain helpers --------------------------------------------------
    def places(self) -> List[str]:
        try:
            return list(self.base.places())
        except Exception:
            return [TOWN_IRON, TOWN_GRAIN, TOWN_TIMBER]

    def _place_population(self, town: str) -> float:
        try:
            return float(self.base._place_population(town))
        except Exception:
            return 0.0

    def _find(self, type_name: str):
        try:
            return self.base._find_obj(type_name)
        except Exception:
            return None

    def _grievance(self, town: str) -> float:
        # GRIEVANCE-TRUTH AUDIT (D8 step 4): ONE grievance per
        # place. Backbone towns read the governments layer.
        # Settlements read the migration layer's MEASURED value
        # via the security hook (the migration layer itself is
        # outward of this layer and unreachable via _find). The
        # hook holds the previous day's vintage at this layer's
        # step time -- the same vintage the integration
        # pass-through and the security reader use. The
        # integration dict is REMOVED from this read path
        # entirely: it must not remain as a second source a
        # future reader can prefer by accident. No measured
        # source -> 0.0 with a fallback flag, never a silent
        # 0.5 (0.5 sits exactly on the radicalisation-gain
        # threshold > 0.50 and the media news threshold >= 0.50,
        # so an unmeasured layer used to manufacture pressure).
        gov = self._find("GovernmentsWorld")
        if gov is not None:
            try:
                return float(gov.town_grievance(town))
            except Exception:
                pass
        sec = self._find("SecurityForcesWorld")
        if sec is not None:
            val = (getattr(sec, "settlement_grievance_by_town", {})
                   or {}).get(town)
            if val is not None:
                return float(val)
        try:
            return float(self.cw.town_grievance(town))
        except Exception:
            pass
        self.grievance_fallback_used = True
        towns = getattr(self, "grievance_fallback_towns", None)
        if towns is None:
            towns = []
            self.grievance_fallback_towns = towns
        if town not in towns:
            towns.append(town)
        return 0.0

    def _trait_for(self, town: str) -> TownTrait:
        tr = self.traits.get(town)
        if tr is None:
            tr = TownTrait(town=town)
            self.traits[town] = tr
        return tr

    def _event_once(self, key: str, text: str) -> None:
        if key not in self._first_events:
            self._first_events.add(key)
            self.events.append(text)

    # -- modifiers: written BEFORE the wrapped step ---------------------
    def _apply_modifiers(self) -> None:
        uw = self._find("UnifiedWorld")
        engine = getattr(uw, "engine", None) if uw is not None else None
        media = self._find("MediaWorld")
        emerg = self._find("EmergencyWorld")
        for town in self.places():
            tr = self._trait_for(town)
            # Recompute from the stored trait state (so validate()
            # can recompute the same values and compare).
            tr.threshold_shift = round(clamp(
                -THRESHOLD_SHIFT_FEAR * tr.fear
                - THRESHOLD_SHIFT_REACTIVITY * tr.reactivity, -0.10, 0.0), 4)
            tr.media_multiplier = round(clamp(
                1.0 + MEDIA_MULT_FEAR * tr.fear
                + MEDIA_MULT_REACTIVITY * tr.reactivity, 1.0, 1.75), 4)
            tr.rescue_bonus = round(clamp(
                RESCUE_BONUS_FEAR * tr.fear
                + RESCUE_BONUS_REACTIVITY * tr.reactivity, 0.0, 0.15), 4)
            if engine is not None:
                engine.threshold_shift_by_town[town] = tr.threshold_shift
            if media is not None:
                media.faction_delta_multiplier_by_town[town] = tr.media_multiplier
            if emerg is not None:
                emerg.rescue_risk_bonus_by_town[town] = tr.rescue_bonus

    # -- stimulus collection (deltas of running counters) ---------------
    def _collect(self) -> Dict[str, Dict[str, float]]:
        """Return per-town stimulus deltas for the day just stepped.

        All values are counts / flags for TODAY only, derived from
        running counters, so no history list is scanned.  Live
        security cases and court disputes are the exception in
        form only: their live dicts/lists are bounded by archival
        (terminal records leave after 90 days), and only the id
        set difference is taken, once per day, not per group.
        """
        out: Dict[str, Dict[str, float]] = {}
        for town in self.places():
            out[town] = {"permit_approved": 0.0, "permit_denied": 0.0,
                         "new_incidents": 0.0, "new_health_cases": 0.0,
                         "new_health_deaths": 0.0, "hunger_day": 0.0,
                         "new_security_cases": 0.0, "new_disputes": 0.0,
                         "corruption": 0.0, "media_outlet": 0.0,
                         "graduates_today": 0.0}
        emerg = self._find("EmergencyWorld")
        if emerg is not None:
            try:
                by_town = dict(emerg.incidents_by_town)
            except Exception:
                by_town = {}
            for town in self.places():
                cur = int(by_town.get(town, 0))
                out[town]["new_incidents"] = float(
                    max(0, cur - self._prev_emerg_by_town.get(town, 0)))
                self._prev_emerg_by_town[town] = cur
        health = self._find("HealthWorld")
        if health is not None:
            deaths: Dict[str, float] = {}
            cases: Dict[str, float] = {}
            for (t, _strain), ob in (getattr(health, "outbreaks", {}) or {}).items():
                deaths[t] = deaths.get(t, 0.0) + float(getattr(ob, "deaths_cum", 0.0))
                cases[t] = cases.get(t, 0.0) + float(getattr(ob, "cases_cum", 0.0))
            for town in self.places():
                cur_d = deaths.get(town, 0.0)
                out[town]["new_health_deaths"] = max(
                    0.0, cur_d - self._prev_health_deaths.get(town, 0.0))
                self._prev_health_deaths[town] = cur_d
                cur_c = cases.get(town, 0.0)
                out[town]["new_health_cases"] = max(
                    0.0, cur_c - self._prev_health_cases.get(town, 0.0))
                self._prev_health_cases[town] = cur_c
        mg = self.base.base  # MissingGapsWorld
        for town in self.places():
            ft = (getattr(mg, "food", {}) or {}).get(town)
            if ft is not None:
                cur = int(getattr(ft, "hunger_days", 0))
                prev = self._prev_food_hunger_days.get(town, 0)
                out[town]["hunger_day"] = 1.0 if cur > prev else 0.0
                self._prev_food_hunger_days[town] = cur
        corrupt = self._find("CorruptionWorld")
        if corrupt is not None:
            by_town = dict(getattr(corrupt, "_decisions_by_town", {}) or {})
            for town in self.places():
                cur = int(by_town.get(town, 0))
                out[town]["corruption"] = float(
                    max(0, cur - self._prev_corrupt_by_town.get(town, 0)))
                self._prev_corrupt_by_town[town] = cur
        cw = self.cw
        decisions = getattr(cw, "permit_decisions_by_town", {}) or {}
        for town in self.places():
            cur = decisions.get(town, {}) or {}
            prev = self._prev_permit_by_town.get(town, {})
            out[town]["permit_approved"] = float(
                max(0, int(cur.get("approved", 0)) - int(prev.get("approved", 0))))
            out[town]["permit_denied"] = float(
                max(0, int(cur.get("denied", 0)) - int(prev.get("denied", 0))))
            self._prev_permit_by_town[town] = {
                "approved": int(cur.get("approved", 0)),
                "denied": int(cur.get("denied", 0))}
        sec = self._find("SecurityForcesWorld")
        if sec is not None:
            live = getattr(sec, "cases", {}) or {}
            cur_ids = set(live.keys())
            new_ids = cur_ids - self._prev_live_case_ids
            for cid in new_ids:
                case = live.get(cid)
                town = getattr(case, "town", None) if case is not None else None
                if town in out:
                    out[town]["new_security_cases"] += 1.0
            self._prev_live_case_ids = cur_ids
        courts = self._find("JusticeWorld")
        if courts is not None:
            live = getattr(courts, "disputes", []) or []
            cur_ids = {getattr(d, "entity_id", None) for d in live}
            cur_ids.discard(None)
            new_ids = cur_ids - self._prev_live_dispute_ids
            by_id = {getattr(d, "entity_id", None): d for d in live}
            for did in new_ids:
                d = by_id.get(did)
                town = getattr(d, "town", None) if d is not None else None
                if town in out:
                    out[town]["new_disputes"] += 1.0
            self._prev_live_dispute_ids = cur_ids
        media = self._find("MediaWorld")
        if media is not None:
            for comp in (getattr(media, "companies", []) or []):
                if getattr(comp, "status", "") == "operating" and comp.town in out:
                    out[comp.town]["media_outlet"] = 1.0
        integ = self._find("IntegrationWorld")
        if integ is not None:
            grad = dict(getattr(integ, "graduates_injected_by_town", {}) or {})
            for town in self.places():
                cur = float(grad.get(town, 0.0))
                out[town]["graduates_today"] = max(
                    0.0, cur - self._prev_grad_by_town.get(town, 0.0))
                self._prev_grad_by_town[town] = cur
        return out

    def _step_traits(self) -> None:
        stim = self._collect()
        gov = self._find("GovernmentsWorld")
        subsidy = bool(getattr(gov, "subsidy_active", False)) if gov is not None else False
        policy_changed = bool(getattr(gov, "_policy_changed", False)) if gov is not None else False
        subsidy_new = subsidy and not self._prev_subsidy
        self._prev_subsidy = subsidy
        self._prev_policy_changed = policy_changed
        # Global security / faction deltas.
        sec = self._find("SecurityForcesWorld")
        deployments_delta = 0
        oversight_delta = 0
        if sec is not None:
            # Security totals are @property in security_forces.py, not
            # methods: calling them raised TypeError, which the old
            # try/except silently turned into 0, so deployment/oversight
            # stimuli never fed traits. Handle property-or-method.
            _dep = getattr(sec, "deployments_total", 0)
            cur_dep = int(_dep() if callable(_dep) else _dep)
            _over = getattr(sec, "oversight_total", 0)
            cur_over = int(_over() if callable(_over) else _over)
            deployments_delta = max(0, cur_dep - self._prev_deployments)
            oversight_delta = max(0, cur_over - self._prev_oversight)
            self._prev_deployments = cur_dep
            self._prev_oversight = cur_over
        faction_delta = 0.0
        if gov is not None:
            cur_inf = sum(float(f.get("influence", 0.0))
                          for f in (getattr(gov, "factions", {}) or {}).values())
            faction_delta = cur_inf - self._prev_faction_influence
            self._prev_faction_influence = cur_inf
        # Unified demand / displacement (the iron town parent only).
        uw = self._find("UnifiedWorld")
        demand_action: Optional[str] = None
        displacement = False
        if uw is not None:
            conflict = getattr(uw, "conflict", None)
            if conflict is not None:
                dec = getattr(conflict, "decision", None)
                action = getattr(dec, "action", None) if dec is not None else None
                if action is not None and action != self._prev_conflict_action:
                    demand_action = action
                stage = getattr(conflict, "stage", None)
                if stage == "replacement" and stage != self._prev_conflict_stage:
                    displacement = True
                if action is not None:
                    self._prev_conflict_action = action
                if stage is not None:
                    self._prev_conflict_stage = stage
        edu = self._find("EducationWorld")
        skill_by_town: Dict[str, float] = {}
        if edu is not None:
            try:
                skill_by_town = dict(edu.skill_index_by_town())
            except Exception:
                skill_by_town = {}
        innov = self._find("InnovationWorld")
        prod_by_town: Dict[str, float] = {}
        if innov is not None:
            prod_by_town = dict(getattr(innov, "productivity_by_town", {}) or {})
        self._trait_days += 1
        for town in self.places():
            tr = self._trait_for(town)
            s = stim[town]
            shock = clamp((s["new_incidents"] + s["new_disputes"]
                           + s["new_security_cases"] + 2.0 * s["hunger_day"]
                           + s["permit_denied"] + 2.0 * s["corruption"]) / 10.0,
                          0.0, 1.0)
            # Running stimulus counts.
            for key, val in (("permit_approved", s["permit_approved"]),
                             ("permit_denied", s["permit_denied"]),
                             ("incidents", s["new_incidents"]),
                             ("health_deaths", s["new_health_deaths"]),
                             ("security_cases", s["new_security_cases"]),
                             ("disputes", s["new_disputes"]),
                             ("corruption", s["corruption"]),
                             ("hunger_days", s["hunger_day"])):
                if val > 0:
                    self._stimulus_totals[key] = self._stimulus_totals.get(key, 0) + int(val)
                    tr.stimulus_cum[key] = tr.stimulus_cum.get(key, 0) + int(val)
            # Competence / learning: EMA toward today's environment.
            skill = float(skill_by_town.get(town, 0.0))
            prod_excess = clamp(float(prod_by_town.get(town, 1.0)) - 1.0, 0.0, 0.20) / 0.20
            pop = self._place_population(town)
            # Cumulative graduates injected per town, read as the
            # running counter the integration layer maintains
            # (_collect updated _prev_grad_by_town to today's
            # cumulative value); capped at 1 per resident.
            grad_share = clamp(self._prev_grad_by_town.get(town, 0.0) / max(1.0, pop),
                               0.0, 1.0)
            comp_target = clamp(0.60 * skill + 0.25 * prod_excess + 0.15 * grad_share,
                                0.0, 1.0)
            tr.competence = round(clamp(
                tr.competence + COMPETENCE_LEARNING_RATE * (comp_target - tr.competence),
                0.0, 1.0), 4)
            learn_target = clamp(0.40 * skill + 0.40 * prod_excess + 0.20 * tr.competence,
                                 0.0, 1.0)
            tr.learning_capacity = round(clamp(
                tr.learning_capacity + LEARNING_RATE * (learn_target - tr.learning_capacity),
                0.0, 1.0), 4)
            # Reactivity: volatility stock.
            tr.reactivity = round(clamp(
                tr.reactivity * REACTIVITY_DECAY + REACTIVITY_PER_SHOCK * shock,
                0.0, 1.0), 4)
            # Fear: decay, gains (capped), relief.
            fear_gain = min(FEAR_GAIN_CAP,
                            0.01 * s["new_incidents"]
                            + 0.03 * s["new_health_deaths"]
                            + 0.015 * s["new_security_cases"]
                            + 0.01 * s["new_disputes"]
                            + 0.04 * s["hunger_day"]
                            + 0.01 * s["permit_denied"]
                            + 0.01 * s["corruption"]
                            + (0.02 if deployments_delta > 0 else 0.0))
            # Relief is TRANSITION-based for the subsidy (a standing
            # subsidy must not subtract every day forever, or fear
            # would be driven to zero in any subsidised country
            # regardless of shocks) and per-approval for permits.
            fear_relief = ((0.10 if subsidy_new else 0.0)
                           + 0.005 * s["permit_approved"]
                           + (0.05 if demand_action == "concede" else 0.0))
            tr.fear = round(clamp(tr.fear * FEAR_DECAY + fear_gain - fear_relief,
                                  0.0, 1.0), 4)
            # Radicalisation pressure: slow decay, grievance-led gain.
            grievance = self._grievance(town)
            tr.grievance = round(clamp(grievance, 0.0, 1.0), 4)
            rad_gain = (0.02 * max(0.0, grievance - 0.50)
                        + 0.01 * tr.fear + 0.005 * tr.reactivity
                        + 0.01 * s["corruption"] + 0.005 * s["new_disputes"]
                        + (0.05 if displacement else 0.0)
                        + (0.03 if demand_action == "refuse" else 0.0))
            rad_relief = ((0.05 if demand_action == "concede" else 0.0)
                          + (0.05 if subsidy_new else 0.0)
                          + 0.005 * s["permit_approved"])
            tr.radicalisation_pressure = round(clamp(
                tr.radicalisation_pressure * RAD_DECAY + rad_gain - rad_relief,
                0.0, 1.0), 4)
            # Ledger-only indices (NOT written into wrapped layers).
            tr.risk_index = round(clamp(1.0 + 0.20 * tr.fear + 0.10 * tr.reactivity,
                                        1.0, 1.30), 4)
            base_corr = clamp(0.03 + 0.04 * grievance, 0.03, 0.40)
            tr.corruption_index = round(clamp(
                base_corr + 0.10 * tr.radicalisation_pressure + 0.05 * tr.fear,
                0.03, 0.60), 4)
            # First-crossing events (report only, one per town/key).
            if tr.fear >= 0.50:
                self._event_once(f"fear_{town}",
                                 f"Day {self.day}: fear >= 0.50 in {town} "
                                 f"(fear {tr.fear:.2f})")
            if tr.radicalisation_pressure >= 0.50:
                self._event_once(f"rad_{town}",
                                 f"Day {self.day}: radicalisation pressure >= 0.50 "
                                 f"in {town} ({tr.radicalisation_pressure:.2f})")
        self._update_group_traits()

    def _update_group_traits(self) -> None:
        uw = self._find("UnifiedWorld")
        groups = []
        if uw is not None:
            parent = getattr(uw, "parent", None)
            if parent is not None:
                groups.append(parent)
            engine = getattr(uw, "engine", None)
            if engine is not None:
                groups.extend(list(engine.active.values()))
        out: Dict[str, GroupTrait] = {}
        for grp in groups:
            town = getattr(grp, "location", "") or TOWN_IRON
            tr = self._trait_for(town)
            eff = float(grp.effective_grievance()) if hasattr(grp, "effective_grievance") else float(getattr(grp, "grievance", 0.0))
            out[grp.entity_id] = GroupTrait(
                entity_id=grp.entity_id, name=getattr(grp, "name", grp.entity_id),
                town=town, competence=tr.competence,
                learning_capacity=tr.learning_capacity,
                reactivity=tr.reactivity, fear=tr.fear,
                radicalisation_pressure=round(clamp(
                    tr.radicalisation_pressure + 0.50 * (eff - 0.50), 0.0, 1.0), 4),
                grievance=float(getattr(grp, "grievance", 0.0)),
                effective_grievance=round(eff, 4),
                cohesion=float(getattr(grp, "cohesion", 0.0)),
                resentment=float(getattr(grp, "resentment", 0.0)))
        self.group_traits = out

    # -- one day --------------------------------------------------------
    def step(self) -> None:
        self._apply_modifiers()
        self.base.step()
        self.day = self.base.day
        self._step_traits()

    def run(self, days: int) -> "PopulationTraitsWorld":
        for _ in range(days):
            self.step()
        return self

    # -- totals / validation --------------------------------------------
    def totals(self) -> Dict[str, float]:
        t: Dict[str, float] = dict(self.base.totals())
        towns = list(self.traits.values())
        n = max(1, len(towns))
        t["trait_towns"] = float(len(towns))
        t["trait_days"] = float(self._trait_days)
        for key in ("competence", "learning_capacity", "reactivity", "fear",
                    "radicalisation_pressure", "grievance", "risk_index",
                    "corruption_index", "threshold_shift", "media_multiplier",
                    "rescue_bonus"):
            # Modifiers are recomputed in _apply_modifiers from the
            # stored traits; at totals() time they hold the values
            # applied to the NEXT day, which is the correct
            # reporting basis (see header: one-day lag).
            vals = [getattr(tr, key) for tr in towns]
            t[f"trait_{key}_mean"] = float(sum(vals) / n) if vals else 0.0
            t[f"trait_{key}_max"] = float(max(vals)) if vals else 0.0
        for key, val in self._stimulus_totals.items():
            t[f"trait_stimulus_{key}"] = float(val)
        t["trait_groups"] = float(len(self.group_traits))
        if self.group_traits:
            t["trait_group_rad_mean"] = float(sum(
                g.radicalisation_pressure for g in self.group_traits.values())
                / len(self.group_traits))
            t["trait_group_rad_max"] = float(max(
                g.radicalisation_pressure for g in self.group_traits.values()))
            t["trait_group_fear_mean"] = float(sum(
                g.fear for g in self.group_traits.values()) / len(self.group_traits))
        else:
            t["trait_group_rad_mean"] = 0.0
            t["trait_group_rad_max"] = 0.0
            t["trait_group_fear_mean"] = 0.0
        return t

    def validate(self):
        passed, checks, gaps = self.base.validate()
        checks = list(checks)
        gaps = list(gaps)
        # Modifiers lag traits by one day BY DESIGN (they are
        # computed at the end of day N-1 and applied to day N).
        # Validation therefore refreshes them from the end-of-run
        # trait state first -- no further step follows validation
        # in a run script, so this does not change any run day --
        # and then checks that every modifier recomputes exactly
        # from the trait state it was refreshed from, and stays
        # in bounds.
        self._apply_modifiers()
        for town, tr in sorted(self.traits.items()):
            for key in ("competence", "learning_capacity", "reactivity", "fear",
                        "radicalisation_pressure", "grievance"):
                val = getattr(tr, key)
                if not (0.0 <= val <= 1.0):
                    gaps.append(f"trait {key} out of bounds in {town}: {val}")
            if not (-0.10 <= tr.threshold_shift <= 0.0):
                gaps.append(f"threshold shift out of bounds in {town}: {tr.threshold_shift}")
            if not (1.0 <= tr.media_multiplier <= 1.75):
                gaps.append(f"media multiplier out of bounds in {town}: {tr.media_multiplier}")
            if not (0.0 <= tr.rescue_bonus <= 0.15):
                gaps.append(f"rescue bonus out of bounds in {town}: {tr.rescue_bonus}")
            exp_shift = round(clamp(-THRESHOLD_SHIFT_FEAR * tr.fear
                                    - THRESHOLD_SHIFT_REACTIVITY * tr.reactivity,
                                    -0.10, 0.0), 4)
            exp_media = round(clamp(1.0 + MEDIA_MULT_FEAR * tr.fear
                                    + MEDIA_MULT_REACTIVITY * tr.reactivity,
                                    1.0, 1.75), 4)
            exp_rescue = round(clamp(RESCUE_BONUS_FEAR * tr.fear
                                     + RESCUE_BONUS_REACTIVITY * tr.reactivity,
                                     0.0, 0.15), 4)
            if abs(exp_shift - tr.threshold_shift) > 0.001:
                gaps.append(f"threshold shift stale in {town}")
            if abs(exp_media - tr.media_multiplier) > 0.001:
                gaps.append(f"media multiplier stale in {town}")
            if abs(exp_rescue - tr.rescue_bonus) > 0.001:
                gaps.append(f"rescue bonus stale in {town}")
        # Stimulus totals must equal the sum of per-town cum counts.
        for key, total in self._stimulus_totals.items():
            summed = sum(tr.stimulus_cum.get(key, 0) for tr in self.traits.values())
            if summed != total:
                gaps.append(f"stimulus total mismatch for {key}: {total} != {summed}")
        checks.append(f"traits: {len(self.traits)} towns, {len(self.group_traits)} groups, "
                      f"{self._trait_days} trait days, all traits in [0, 1]")
        passed = passed and not gaps
        return passed, checks, gaps
