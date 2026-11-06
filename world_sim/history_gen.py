"""Generated pre-sim history: algorithm skeleton, trace readers, texture seam.

Design: ``~/workspace/your_files/world_sim-think-tank-generated-history.md``
(think tank + audit §16, master 3244c98). This module implements the
design's gated build order, steps 1, 2 (readers that exist today),
4-stub and 5:

1. Skeleton + record store + reconciliation (algorithm only).
2. Trace readers that exist today: faction starting influence,
   population composition (town populations + age cohorts, creation
   time), resource depletion capped by geological potential, tariff
   starting levels (country pairs only).
3. Culture path (a) ONLY: history shapes the measurable inputs
   traits already derive from (population composition, wealth
   distribution via population deltas, infrastructure state via
   depletion). No new trait code, no ethic labels anywhere.
4. H1 seed API stub: the skeleton ships as the world's chronicle
   (timeline dump) + reconciliation report, and seeds a
   ``ChronicleArchive`` with salience from magnitude. H1 itself is
   not built here; when it arrives it implements the same
   ``bulk_insert_history`` method.
5. LLM texture seam as ``chronicle_text`` ONLY: nothing parses
   texture, nothing reads it into state. Template fallback on any
   validation rejection. Template world vs texture world have
   identical day-0 state by architecture (texture is never an
   input to any trace), and the test suite proves it.

DEFERRED — deliberately NOT built here (gaps G1-G6, audit §16.6).
If a build step needs one of these, it stops and reports
blocked-by-gap; it does not build around it silently:

- G1 day-0 grievance seed target: grievance effects for recent
  events are RECORDED in the skeleton and bounded by
  reconciliation check 5, but NOT applied — no day-0 stock exists
  to land in. The design's §12 acceptance example (recent-war
  grievance -> strike in 30 days) is therefore read as "after G1
  closes" and is NOT this build's acceptance gate.
- G2 defunct-faction representation: this build generates NO
  defunct actors. Every actor id in every event is a live faction
  id that exists at day 0, so reconciliation check 1 holds
  without a defunct record. Defunct predecessors await G2.
- G3 family origin/lineage fields: founder family ids are
  RECORDED in the skeleton (trace metadata) but not stamped onto
  Family objects — no Family objects exist at day 0 (families
  form during runs, ``families.py`` FamiliesWorld starts empty).
- G4 town founding/charter record: H-FOUND events are generated
  (exactly one per town, enforced by check 7) and recorded in the
  skeleton + chronicle, but no town charter field is written —
  none exists. The charter trace awaits G4.
- G5 shared-experience ledger (culture path (b)): NOT built.
  Path (a) only. Any per-kind ethic weight would be the
  forbidden event->ethic lookup with extra steps.
- G6 shared seeded name pool: NOT extracted. Template names come
  from skeleton fields as-is; the LLM name pool reuses the
  existing pieces only when a caller supplies display names.

OTHER DELIBERATE LIMITS (stated, not hidden):

- H-TREATY and H-TRADE are generated ONLY when a cross-country
  town pair exists (two-country worlds). In first-entry-only worlds
  they have no tariff reader (tariffs are keyed by country pair),
  and the cut rule (no reader -> cut) removes them from
  generation there. The kinds, reconciliation rules and tariff
  reader stay in place for multi-country worlds.
- H-TRADE's "distributor presence" trace is dropped to the
  tariff trace alone (audit §16.4 restatement): distributor
  presence at day 0 is a formation outcome, not a seedable
  record.
- Infrastructure traces (war/disaster/boom rebuild dates,
  reduced capacity) are skeleton + chronicle only in this build:
  no Facility objects exist at day 0 to stamp, and construction
  operations do not exist at day 0 either. The fallback is
  narrowed to "operations, not Facilities" per audit U2, and
  applies when operations exist (later builds, not this one).
- Country founding is folded into the earliest town founding of
  that country (recorded in skeleton metadata), not emitted as a
  second H-FOUND event for the capital — otherwise the capital
  would carry two H-FOUND events and break check 7's "exactly
  one per town" reading. Check 7 counts town-founding events per
  town name and country-founding events per country id.
- Single skeleton per world (not one per country plus mirrored
  joint events). Per-country skeletons + joint-event mirroring
  is trio-scale work (design §11), not this build.

CALIBRATION CHOICES (flagged for audit — values picked here,
not derived from the design, because the design left them open):

- ``MAX_RECONCILIATION_ATTEMPTS = 5``: total generation
  attempts (initial + 4 re-rolls with derived seed offsets)
  before failing loudly. Small bound; re-rolls are deterministic
  per offset, so termination is not at risk.
- ``MAX_CHRONICLE_CHARS = 1500``: the length cap the design
  left unstated (audit §16.5 hole (c)).
- Sentence-initial capital exemption (audit §16.5 hole (a)):
  a sentence-initial capitalised token is exempt ONLY if it is
  in ``SENTENCE_START_ALLOWLIST`` (function words) or in the
  skeleton name set / generic lexicon like any other token. A
  new actor smuggled in at a sentence start ("Borovia
  attacked...") is REJECTED, not exempted.
- Effect keyword matching (audit §16.5 hole (b)) is approximate
  by design: false positives fall back to template, never block
  the world. The real guarantee is architectural (texture never
  feeds state), not the keyword list.

CULTURE RULE (hard): no event->ethic lookup anywhere in this
module. No per-kind ethic weight, no ethic label in any skeleton
field, template, or trace. ``ETHIC_LABEL_WORDS`` exists so tests
can scan skeleton output for leaks; it is a guard list, not a
mapping.

DETERMINISM: same seed -> same skeleton, same traces, same
day-0 state. The generator uses only the world seed (plus
derived per-attempt offsets). No wall-clock, no LLM output, no
template choice feeds back into state.

INTEGRATION: this module touches no shared/integrator file.
World integration is ``generate_history_for_world`` (walks the
wrapper chain by class name, the same pattern as
``_find_obj``) plus optional ``--history`` / ``--history-depth``
flags on the ``run_border.py`` evidence harness (default OFF,
so existing runs are byte-identical). ``world_factory.py`` is
the demo factory, not the run path, and is untouched.
Default-OFF is the conservative choice while Dennis's §13 Q2
(default-ON vs opt-out) is still open; flipping the default
later is a one-line change, not a redesign.
"""

from __future__ import annotations
from world_sim.neutral_gen import (
    PRIMARY_COUNTRY_ID,
)

import hashlib
import json
import random
import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

# ---------------------------------------------------------------- constants
# Calibration choices (see header): picked here, flagged for audit.
MAX_RECONCILIATION_ATTEMPTS = 5
MAX_CHRONICLE_CHARS = 1500
# Grievance seeds only for events this close to day 0 (design §6.1:
# resentment decays x0.98/day, so only ~2 sim years carry live
# grievance; older events work through influence/composition).
GRIEVANCE_RECENT_YEARS = 2
# Reconciliation bound (design §7 check 2): net history delta per
# town may not exceed this fraction of base population without a
# matching trace; this build has no matching-trace mechanism, so
# the generator clamps to the bound by proportional scaling.
POPULATION_NET_BOUND = 0.25
# Faction starting influence band (design §6.2 proposal).
INFLUENCE_MIN = 0.05
INFLUENCE_MAX = 0.70
# Tariff band/step (mirror border_core.py:46-47 TARIFF_STEP 0.05,
# TARIFF_MAX 0.25; duplicated, not imported, to keep this module
# free of the border import chain — a test asserts equality).
TARIFF_STEP = 0.05
TARIFF_MAX = 0.25
# Grievance magnitude bands (design §6.1 proposal).
GRIEVANCE_BANDS = {"LOW": 0.10, "MED": 0.25, "HIGH": 0.40}
# Population delta fractions by kind and band (fractions of the
# affected town's BASE population; migration moves an absolute
# amount from source to destination so it conserves total).
POP_FRACTIONS = {
    "H-WAR": {"LOW": 0.01, "MED": 0.03, "HIGH": 0.06},
    "H-FAMINE": {"LOW": 0.02, "MED": 0.06, "HIGH": 0.12},
    "H-PLAGUE": {"LOW": 0.02, "MED": 0.05, "HIGH": 0.10},
    "H-DISASTER": {"LOW": 0.005, "MED": 0.015, "HIGH": 0.03},
    "H-BOOM": {"LOW": 0.01, "MED": 0.03, "HIGH": 0.06},  # net bust exodus
}
# Migration moves this fraction of the SOURCE town's population.
MIGRATION_FRACTIONS = {"LOW": 0.02, "MED": 0.05, "HIGH": 0.10}
# Depletion fractions of geological potential (design §6.8).
DEPLETION_FRACTIONS = {"LOW": 0.05, "MED": 0.15, "HIGH": 0.30}
# Influence deltas (design §6.2; applied to the generator's
# running influences, renormalised at the end).
WAR_INFLUENCE = {"LOW": 0.03, "MED": 0.06, "HIGH": 0.10}
DYNASTY_INFLUENCE = 0.04
UPRISING_INFLUENCE = 0.05
# Salience for the H1 seed stub (design §9: HIGH salient by
# construction; LOW needs an institution to preserve it).
SALIENCE = {"LOW": 0.25, "MED": 0.55, "HIGH": 0.90}
# Event kinds in this build's taxonomy (design §2).
KINDS = (
    "H-FOUND", "H-WAR", "H-FAMINE", "H-PLAGUE", "H-MIGRATION",
    "H-DISASTER", "H-DISCOVERY", "H-DYNASTY", "H-UPRISING",
    "H-TREATY", "H-TRADE", "H-BOOM",
)
# Kinds that may only ever be emitted as consequences of a prior
# event (design §2 + §7 check 8). A consequence kind without a
# cause link fails reconciliation.
CONSEQUENCE_KINDS = ("H-MIGRATION", "H-TREATY")
# Generation thresholds (design §2: generation thresholds, NOT
# live-sim thresholds — they move no live threshold).
# (per-year probability, cooldown years)
GEN_PROBS = {
    "H-WAR": (0.04, 25),       # per faction pair, tension-gated
    "H-FAMINE": (0.025, 40),   # per town
    "H-PLAGUE": (0.02, 50),    # per country
    "H-DISASTER": (1.0 / 60.0, 60),  # per town
    "H-DISCOVERY": (0.01, 0),  # per undiscovered (town, resource)
    "H-DYNASTY": (0.04, 25),   # per faction
    "H-UPRISING": (0.025, 40),  # per faction, stock-gated
    "H-BOOM": (0.025, 40),     # per town
    "H-TRADE": (0.01, 30),     # per cross-country town pair
}
WAR_TENSION_THRESHOLD = 0.30   # generator's own tension stock
UPRISING_STOCK_THRESHOLD = 0.50  # generator's own grievance stock
BAND_WEIGHTS = (0.50, 0.35, 0.15)  # LOW / MED / HIGH draw weights
# Cohort shares (mirror demographics.py INITIAL_SHARES: children
# 0.22, young_working 0.24, prime_working 0.26, older_working
# 0.14, elderly 0.14 — a test asserts equality, so drift fails
# loudly instead of silently changing plague splits).
COHORTS = ("children", "young_working", "prime_working",
           "older_working", "elderly")
COHORT_SHARES = {"children": 0.22, "young_working": 0.24,
                 "prime_working": 0.26, "older_working": 0.14,
                 "elderly": 0.14}
# Chronicle validation (design §5 + audit §16.5 holes).
GENERIC_LEXICON = {
    # Months.
    "January", "February", "March", "April", "May", "June", "July",
    "August", "September", "October", "November", "December",
    # Office titles (only when the office exists in the world;
    # the validator cannot check existence, so these are the
    # generic set the design allows).
    "Chancellor", "Governor", "Mayor", "Minister", "Council",
    "Assembly", "Senate", "Parliament", "Court", "Crown",
}
SENTENCE_START_ALLOWLIST = {
    "The", "A", "An", "In", "After", "When", "During", "Before",
    "Under", "Over", "From", "With", "Without", "Between",
    "Through", "Upon", "Against", "Despite", "While", "Although",
    "Because", "If", "Then", "Thus", "And", "But", "So", "For",
    "Yet", "Nor", "It", "Its", "They", "Their", "He", "She",
    "We", "You", "This", "That", "These", "Those", "There",
    "Here", "No", "Yes", "At", "On", "By", "To", "Of",
}
# Effect-assertion verbs the keyword check looks for. Per-kind
# allowed sets below; a candidate verb outside the event's set
# rejects the text (approximate — false positives fall back to
# template, never block the world).
EFFECT_VERB_CANDIDATES = (
    "built", "founded", "destroyed", "ended", "signed",
    "conquered", "annexed", "collapsed", "burned", "flooded",
    "damaged", "rebuilt", "established", "defeated", "besieged",
    "settled",
)
EFFECT_VERBS_ALLOWED = {
    "H-FOUND": {"founded", "established", "settled"},
    "H-WAR": {"defeated", "besieged", "conquered", "destroyed",
              "damaged", "ended"},
    "H-FAMINE": set(),
    "H-PLAGUE": set(),
    "H-MIGRATION": {"settled", "established"},
    "H-DISASTER": {"destroyed", "damaged", "burned", "flooded",
                   "collapsed", "rebuilt"},
    "H-DISCOVERY": set(),
    "H-DYNASTY": {"founded", "established", "ended"},
    "H-UPRISING": {"defeated", "ended", "destroyed"},
    "H-TREATY": {"signed", "ended", "established"},
    "H-TRADE": {"established", "founded"},
    "H-BOOM": {"built", "established", "collapsed"},
}
# Culture-rule guard list (design §10): words that must NEVER
# appear in any skeleton field, template, or trace. This is a
# scan list for tests, NOT a mapping — nothing maps an event to
# any of these words.
ETHIC_LABEL_WORDS = (
    "stoic", "martial", "industrious", "pious", "decadent",
    "honorable", "honourable", "warlike", "peaceful", "greedy",
    "generous", "cunning", "brave", "cowardly", "stoicism",
    "martialness",
)
# Cause-link mechanisms (fixed set; a link naming anything else
# fails reconciliation check 8).
MECHANISMS = (
    "war raised grievance",
    "famine pushed migration",
    "plague pushed migration",
    "war pushed migration",
    "war settled by treaty",
    "trade settled by treaty",
    "disaster caused bust",
    "boom exhausted resource",
)


class HistoryReconciliationError(Exception):
    """Raised when a skeleton fails reconciliation after all
    re-roll attempts. Carries the last reconciliation report;
    the world must NOT be created from a failed skeleton."""

    def __init__(self, report: dict) -> None:
        self.report = report
        super().__init__(
            "history skeleton failed reconciliation after "
            f"{report.get('attempts', '?')} attempts: "
            + "; ".join(
                f"{c['check']}: {c['detail']}"
                for c in report.get("checks", [])
                if not c["passed"]))


# ---------------------------------------------------------------- records
@dataclass
class HistoryEvent:
    """One skeleton record (design §4). All fields algorithm-set;
    none LLM-set. ``effects`` keys (all optional):

    - ``population_delta``: {town: float} (negative = loss).
    - ``cohort_delta``: {town: {cohort: float}}; sums to that
      town's population_delta (plague only).
    - ``grievance``: {town: float} RECORDED ONLY (G1 deferred —
      the applier never writes it to live state).
    - ``depletion``: {"town|resource": float} (amount removed
      from day-0 potential).
    - ``tariff``: {"imp_country|good": float} (starting level).
    - ``wealth_skew``: {town: float} RECORDED ONLY (no live
      field for wealth distribution skew at creation).
    - ``founder_family``: {family_id: town} RECORDED ONLY
      (G3 deferred — no Family objects at day 0).
    - ``fully_depleted``: ["town|resource", ...] closed-mine
      trace notes (a fully depleted seam must carry one).
    - Kind-specific annotation keys (never state): ``relief``
      (famine), ``disaster_kind``, ``cohort_focus`` (plague),
      ``uprising_outcome``, ``bust_cause`` (boom), ``goods``
      (trade). Migration legs may differ post-clamp (amounts
      are pre-day-0 deltas, not live migrants).
    ``trace_refs`` names day-0 records the event created; in
    this build that is the chronicle entry itself plus any
    applied trace, never a charter/family/court record (G3/G4
    deferred).
    """

    event_id: str
    kind: str
    start_year: int  # negative: years before day 0
    end_year: int  # >= start_year, < 0
    places: Tuple[str, ...] = ()
    actors: Tuple[str, ...] = ()
    cause_links: Tuple[Tuple[str, str], ...] = ()
    magnitude_band: str = "LOW"
    effects: Dict = field(default_factory=dict)
    trace_refs: Dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "event_id": self.event_id,
            "kind": self.kind,
            "start_year": self.start_year,
            "end_year": self.end_year,
            "places": list(self.places),
            "actors": list(self.actors),
            "cause_links": [list(c) for c in self.cause_links],
            "magnitude_band": self.magnitude_band,
            "effects": json.loads(json.dumps(self.effects, default=str)),
            "trace_refs": dict(self.trace_refs),
        }


@dataclass
class WorldPrimitives:
    """Day-0 world facts the generator reads (never writes).
    No new entities: towns, factions and resources come from the
    constructed world (or from explicit test fixtures)."""

    towns: Dict[str, float]  # town -> base population
    town_resources: Dict[str, Dict[str, float]]  # town -> resource -> potential
    factions: Tuple[str, ...]  # live faction ids
    faction_influences: Dict[str, float]
    countries: Tuple[str, ...]
    town_country: Dict[str, str]
    trade_goods: Tuple[str, ...] = ()


@dataclass
class HistorySkeleton:
    """The generated past: events plus the aggregates the
    applier writes to day-0 state. Aggregates are derived from
    event effects at finalise time, never hand-set."""

    seed: int
    depth_years: int
    events: List[HistoryEvent]
    base_populations: Dict[str, float]
    base_resources: Dict[str, Dict[str, float]]
    base_influences: Dict[str, float]
    influence_values: Dict[str, float]  # final starting influences
    population_deltas: Dict[str, float]
    tariff_levels: Dict[str, float]
    depletion: Dict[str, float]
    country_founding_year: Dict[str, int]  # country -> year
    generation_attempts: int = 1  # set by generate_history

    def to_dict(self) -> dict:
        return {
            "seed": self.seed,
            "depth_years": self.depth_years,
            "events": [e.to_dict() for e in self.events],
            "base_populations": dict(self.base_populations),
            "base_resources": {t: dict(r)
                               for t, r in self.base_resources.items()},
            "base_influences": dict(self.base_influences),
            "influence_values": dict(self.influence_values),
            "population_deltas": dict(self.population_deltas),
            "tariff_levels": dict(self.tariff_levels),
            "depletion": dict(self.depletion),
            "country_founding_year": dict(self.country_founding_year),
            "generation_attempts": self.generation_attempts,
        }


@dataclass
class HistoryStore:
    """What a world carries: skeleton + chronicle + report.
    Attached to the world as ``world.history``. Texture lives
    here only; nothing in the sim reads ``chronicle``.

    Step 2 (P-T1): ``to_dict`` also serialises ``archive``
    (None when the store carries no archive, else the
    entries list exactly as stored), and ``from_dict``
    restores it.  Restore preserves stored salience
    VERBATIM: entries that carry a salience are inserted
    without routing through the band-defaulting branch,
    so a later change to the SALIENCE mapping can never
    silently rewrite the archived past.  Only entries
    that carry NO salience fall back to the band mapping
    at restore, documented here as a legacy fallback,
    not the rule.  Each ``from_dict`` call builds a fresh
    ChronicleArchive, so a double restore cannot
    duplicate entries."""

    skeleton: HistorySkeleton
    chronicle: Dict[str, str]  # event_id -> chronicle text
    report: Dict  # reconciliation + application report
    archive: object = None  # ChronicleArchive (H1 seed stub)

    def timeline_dump(self) -> str:
        lines = [
            "# Generated pre-sim history",
            f"# seed {self.skeleton.seed}, depth "
            f"{self.skeleton.depth_years} years, "
            f"{len(self.skeleton.events)} events",
            "",
        ]
        for ev in self.skeleton.events:
            start = abs(ev.start_year)
            end = abs(ev.end_year)
            span = f"{start} years before day 0" if start == end \
                else f"{start} to {end} years before day 0"
            lines.append(
                f"- {span} — {ev.kind} ({ev.magnitude_band}): "
                + (", ".join(ev.places) if ev.places else "—")
                + (f" — actors: {', '.join(ev.actors)}" if ev.actors else ""))
            text = self.chronicle.get(ev.event_id, "")
            if text:
                lines.append(f"  {text}")
        return "\n".join(lines) + "\n"

    def to_dict(self) -> dict:
        archive = None
        if self.archive is not None:
            archive = json.loads(json.dumps(
                self.archive.entries, default=str))
        return {
            "skeleton": self.skeleton.to_dict(),
            "chronicle": dict(self.chronicle),
            "report": json.loads(json.dumps(self.report, default=str)),
            "archive": archive,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "HistoryStore":
        """Restore a store serialised by ``to_dict`` (P-T1).

        The skeleton is rebuilt from its own ``to_dict``
        output (no skeleton code is changed by this path);
        the archive is rebuilt as a FRESH ChronicleArchive
        whose entries are inserted verbatim — salience
        values exactly as stored.  ``bulk_insert_history``
        only defaults salience for entries that carry
        none, so salience-carrying entries never pass
        through the defaulting branch.  A store whose
        serialised archive is None restores with no
        archive, preserving the no-archive / empty-archive
        distinction."""
        skel = data["skeleton"]
        events = []
        for ev in skel["events"]:
            events.append(HistoryEvent(
                event_id=ev["event_id"], kind=ev["kind"],
                start_year=ev["start_year"], end_year=ev["end_year"],
                places=tuple(ev.get("places", ())),
                actors=tuple(ev.get("actors", ())),
                cause_links=tuple(tuple(c)
                                  for c in ev.get("cause_links", ())),
                magnitude_band=ev.get("magnitude_band", "LOW"),
                effects=ev.get("effects", {}),
                trace_refs=ev.get("trace_refs", {})))
        skeleton = HistorySkeleton(
            seed=skel["seed"], depth_years=skel["depth_years"],
            events=events,
            base_populations=skel["base_populations"],
            base_resources=skel["base_resources"],
            base_influences=skel["base_influences"],
            influence_values=skel["influence_values"],
            population_deltas=skel["population_deltas"],
            tariff_levels=skel["tariff_levels"],
            depletion=skel["depletion"],
            country_founding_year=skel["country_founding_year"],
            generation_attempts=skel.get("generation_attempts", 1))
        raw_archive = data.get("archive")
        if raw_archive is None:
            archive = None
        else:
            archive = ChronicleArchive()
            entries = json.loads(json.dumps(raw_archive, default=str))
            archive.bulk_insert_history(entries)
        return cls(skeleton=skeleton, chronicle=dict(data["chronicle"]),
                   report=data["report"], archive=archive)


# ---------------------------------------------------------------- generator
class _Builder:
    """Internal generation state. Events are built with
    provisional ids (``tmp-NNNN``) and cause links pointing at
    them; :func:`_finalise` sorts chronologically, renumbers
    deterministically, and rewrites links. Nothing outside this
    module ever sees a provisional id."""

    def __init__(self, prim: WorldPrimitives, seed: int,
                 depth_years: int) -> None:
        self.prim = prim
        self.rng = random.Random(seed)
        self.depth = depth_years
        self.events: List[dict] = []
        self.counter = 0
        self.tension: Dict[Tuple[str, str], float] = {}
        self.grievance_stock = 0.0  # generator-internal, NOT live state
        self.cooldowns: Dict[Tuple[str, str], int] = {}
        self.discovered: set = set()
        self.running_influence = dict(prim.faction_influences)
        self.pop_delta: Dict[str, float] = {t: 0.0 for t in prim.towns}
        self.cohort_delta: Dict[str, Dict[str, float]] = {}
        self.depletion: Dict[str, float] = {}
        self.tariffs: Dict[str, float] = {}
        self.grievance: Dict[str, float] = {}
        self.wealth_skew: Dict[str, float] = {}
        self.founder_family: Dict[str, str] = {}
        self.fully_depleted: List[str] = []
        self.clamps: List[dict] = []
        # (kind, place, year) already claimed: reconciliation
        # check 7 forbids duplicates, and two faction pairs can
        # war in one town in one year. Claims are taken via
        # _claim BEFORE any mutation, so a refused event
        # leaves no aggregate trace behind.
        self.claimed_kpy: Set[Tuple[str, str, int]] = set()

    # -- helpers ------------------------------------------------------
    def _tmp(self) -> str:
        self.counter += 1
        return f"tmp-{self.counter:04d}"

    def _band(self) -> str:
        r = self.rng.random()
        if r < BAND_WEIGHTS[0]:
            return "LOW"
        if r < BAND_WEIGHTS[0] + BAND_WEIGHTS[1]:
            return "MED"
        return "HIGH"

    def _claim(self, kind: str, places: Tuple[str, ...],
               start: int) -> bool:
        # Uniqueness claim (reconciliation check 7), taken
        # BEFORE any state mutation: a second event of the
        # same kind in the same place in the same year must
        # not exist at all — not even as aggregate effects
        # without an event (the pre-fix bug: _maybe_migrate
        # mutated pop_delta, then _emit skipped, leaving a
        # phantom migration in the aggregates). Callers return
        # early on False, having mutated nothing. Start is
        # clamped exactly as _emit clamps it.
        start = min(start, -1)
        keys = [(kind, place, start) for place in places]
        if any(key in self.claimed_kpy for key in keys):
            return False
        for key in keys:
            self.claimed_kpy.add(key)
        return True

    def _emit(self, kind: str, start: int, end: int,
              places: Tuple[str, ...], actors: Tuple[str, ...],
              band: str, effects: dict,
              links: Tuple[Tuple[str, str], ...] = (),
              trace_refs: Optional[dict] = None) -> dict:
        # Timeline clamp (reconciliation check 4): no event may
        # start or end at/after day 0. Durations near the end of
        # the window compress to a single year rather than
        # spilling past day 0 and failing every re-roll.
        start = min(start, -1)
        end = max(start, min(end, -1))
        ev = {
            "tmp_id": self._tmp(), "kind": kind,
            "start_year": start, "end_year": end,
            "places": tuple(places), "actors": tuple(actors),
            "cause_links": tuple(links), "magnitude_band": band,
            "effects": dict(effects),
            "trace_refs": dict(trace_refs or {}),
        }
        self.events.append(ev)
        return ev

    def _on_cooldown(self, kind: str, scope: str, year: int) -> bool:
        last = self.cooldowns.get((kind, scope))
        return last is not None and (year - last) < GEN_PROBS[kind][1]

    def _mark(self, kind: str, scope: str, year: int) -> None:
        self.cooldowns[(kind, scope)] = year

    def _town(self) -> str:
        return self.rng.choice(list(self.prim.towns.keys()))

    def _pop_effect(self, kind: str, town: str, band: str) -> float:
        delta = -POP_FRACTIONS[kind][band] * self.prim.towns[town]
        self.pop_delta[town] += delta
        return delta

    def _grievance_effect(self, town: str, band: str, year: int) -> float:
        # Recorded only (G1 deferred). Only recent events seed.
        # Returns the per-event value so callers store it on the
        # event (reconciliation check 5 reads per-event values).
        if year >= -GRIEVANCE_RECENT_YEARS:
            value = GRIEVANCE_BANDS[band]
            self.grievance[town] = min(
                1.0, self.grievance.get(town, 0.0) + value)
            return value
        return 0.0

    def _maybe_migrate(self, push_ev: dict, source: str,
                       band: str, year: int, mechanism: str) -> None:
        if band == "LOW" or self.rng.random() >= 0.6:
            return
        others = [t for t in self.prim.towns if t != source]
        if not others:
            return
        dest = self.rng.choice(others)
        # Claim AFTER the draw (which mutates nothing) but
        # BEFORE mutating pop_delta: a skipped migration must
        # leave no aggregate trace (see _claim).
        if not self._claim("H-MIGRATION", (source, dest), year):
            return
        amount = MIGRATION_FRACTIONS[band] * self.prim.towns[source]
        self.pop_delta[source] -= amount
        self.pop_delta[dest] += amount
        self._emit(
            "H-MIGRATION", year, year + self.rng.randint(1, 2),
            (source, dest), (),
            band,
            {"population_delta": {source: -amount, dest: amount}},
            links=((push_ev["tmp_id"], mechanism),))

    # -- generation passes --------------------------------------------
    def _foundings(self) -> Dict[str, int]:
        """Exactly one H-FOUND per town, in the first 20% of the
        window. Returns country -> founding year (earliest town
        founding in that country; country founding is metadata,
        not a second event — see header)."""
        window = max(1, self.depth // 5)
        founding_year: Dict[str, int] = {}
        for town in self.prim.towns:
            year = self.rng.randint(-self.depth, -self.depth + window)
            if not self._claim("H-FOUND", (town,), year):
                continue
            faction = self.rng.choice(self.prim.factions) \
                if self.prim.factions else None
            fam = f"founder:{town}"
            self.founder_family[fam] = town
            self._emit(
                "H-FOUND", year, year, (town,),
                (faction,) if faction else (), "HIGH", {},
                trace_refs={"founder_family": fam})
            cid = self.prim.town_country.get(town)
            if cid is not None:
                founding_year[cid] = min(
                    founding_year.get(cid, year), year)
        return founding_year

    def _war(self, year: int, f1: str, f2: str) -> None:
        band = self._band()
        duration = self.rng.randint(1, 5)
        town = self._town()
        if not self._claim("H-WAR", (town,), year):
            return
        s1 = self.running_influence.get(f1, 0.0) + self.rng.uniform(0, 0.2)
        s2 = self.running_influence.get(f2, 0.0) + self.rng.uniform(0, 0.2)
        if abs(s1 - s2) < 0.05:
            winner = loser = None
        elif s1 > s2:
            winner, loser = f1, f2
        else:
            winner, loser = f2, f1
        d = WAR_INFLUENCE[band]
        if winner is not None:
            self.running_influence[winner] = \
                self.running_influence.get(winner, 0.0) + d
            self.running_influence[loser] = \
                self.running_influence.get(loser, 0.0) - d
        delta = self._pop_effect("H-WAR", town, band)
        grievance = self._grievance_effect(town, band, year)
        self.grievance_stock = min(1.0, self.grievance_stock
                                   + GRIEVANCE_BANDS[band])
        self.tension[(f1, f2)] = 0.0
        war_effects = {"population_delta": {town: delta}}
        if grievance > 0.0:
            war_effects["grievance"] = {town: grievance}
        ev = self._emit(
            "H-WAR", year, year + duration, (town,), (f1, f2), band,
            war_effects)
        if ev is not None:
            self._maybe_migrate(ev, town, band, year + duration,
                                "war pushed migration")

    def _famine(self, year: int, town: str) -> None:
        if not self._claim("H-FAMINE", (town,), year):
            return
        band = self._band()
        duration = self.rng.randint(1, 3)
        relief = self.rng.random()
        relief_kind = "faction" if relief < 0.4 else \
            "town" if relief < 0.7 else "none"
        delta = self._pop_effect("H-FAMINE", town, band)
        famine_effects = {"population_delta": {town: delta},
                          "relief": relief_kind}
        if relief_kind == "none":
            grievance = self._grievance_effect(town, band, year)
            if grievance > 0.0:
                famine_effects["grievance"] = {town: grievance}
        self.grievance_stock = min(1.0, self.grievance_stock + 0.10)
        ev = self._emit(
            "H-FAMINE", year, year + duration, (town,), (), band,
            famine_effects)
        if ev is not None:
            self._maybe_migrate(ev, town, band, year + duration,
                                "famine pushed migration")

    def _plague(self, year: int, country: str) -> None:
        band = self._band()
        towns = [t for t in self.prim.towns
                 if self.prim.town_country.get(t) == country]
        if not towns:
            return
        affected = self.rng.sample(
            towns, k=self.rng.randint(1, min(3, len(towns))))
        duration = self.rng.randint(1, 2)
        elderly_weighted = self.rng.random() < 0.5
        first = None
        for town in affected:
            if not self._claim("H-PLAGUE", (town,), year):
                continue
            total = -POP_FRACTIONS["H-PLAGUE"][band] \
                * self.prim.towns[town]
            self.pop_delta[town] += total
            split: Dict[str, float] = {}
            focus = "elderly" if elderly_weighted else "children"
            rest = [c for c in COHORTS if c != focus]
            rest_share = sum(COHORT_SHARES[c] for c in rest)
            split[focus] = total * 0.50
            for c in rest:
                split[c] = total * 0.50 * COHORT_SHARES[c] / rest_share
            self.cohort_delta.setdefault(town, {})
            for c, v in split.items():
                self.cohort_delta[town][c] = \
                    self.cohort_delta[town].get(c, 0.0) + v
            ev_town = self._emit(
                "H-PLAGUE", year, year + duration, (town,), (), band,
                {"population_delta": {town: total},
                 "cohort_delta": {town: dict(split)},
                 "cohort_focus": focus})
            # Migration source must be the push event's own town
            # (shared-place rule, check 8): only the event for
            # affected[0] may anchor the migration link.
            if town == affected[0]:
                first = ev_town
        if first is not None and band in ("MED", "HIGH"):
            self._maybe_migrate(first, affected[0], band,
                                year + duration,
                                "plague pushed migration")

    def _disaster(self, year: int, town: str) -> None:
        if not self._claim("H-DISASTER", (town,), year):
            return
        band = self._band()
        # Step 5 (R5-11(h)): skeleton supply for kinds that exist
        # only as live events today. H-DISASTER carries pre-sim
        # history only; live events use the §5.1 record shape.
        kind = self.rng.choice(("flood", "quake", "fire", "tsunami",
                                "hurricane", "tornado", "volcano",
                                "wildfire"))
        delta = self._pop_effect("H-DISASTER", town, band)
        # Infrastructure trace is skeleton + chronicle only in
        # this build (no Facility objects at day 0 to stamp).
        self._emit(
            "H-DISASTER", year, year, (town,), (), band,
            {"population_delta": {town: delta},
             "disaster_kind": kind})

    def _discovery(self, year: int, town: str, resource: str) -> None:
        if not self._claim("H-DISCOVERY", (town,), year):
            return
        self.discovered.add((town, resource))
        self._emit("H-DISCOVERY", year, year, (town,), (), "MED", {})

    def _dynasty(self, year: int, faction: str) -> None:
        town = self._town()
        if not self._claim("H-DYNASTY", (town,), year):
            return
        fam = f"fam:{faction}:{abs(year)}"
        self.founder_family[fam] = town
        self.running_influence[faction] = \
            self.running_influence.get(faction, 0.0) + DYNASTY_INFLUENCE
        self._emit(
            "H-DYNASTY", year, year, (town,), (faction,), "MED", {},
            trace_refs={"founder_family": fam})

    def _uprising(self, year: int, faction: str) -> None:
        band = self._band()
        town = self._town()
        if not self._claim("H-UPRISING", (town,), year):
            return
        duration = self.rng.randint(1, 2)
        r = self.rng.random()
        outcome = "suppressed" if r < 0.50 else \
            "conceded" if r < 0.85 else "transferred"
        if outcome == "conceded":
            self.running_influence[faction] = \
                self.running_influence.get(faction, 0.0) \
                + UPRISING_INFLUENCE
        elif outcome == "suppressed":
            self.running_influence[faction] = \
                self.running_influence.get(faction, 0.0) \
                - UPRISING_INFLUENCE
        grievance = self._grievance_effect(town, band, year)
        refs = {}
        uprising_effects = {"uprising_outcome": outcome}
        if grievance > 0.0:
            uprising_effects["grievance"] = {town: grievance}
        if outcome == "transferred":
            # Legitimacy trace only: bites once constitutions
            # exist (already-logged upheaval gap, not built here).
            refs["legitimacy_trace"] = "archive-only"
        self._emit(
            "H-UPRISING", year, year + duration, (town,),
            (faction,), band, uprising_effects,
            trace_refs=refs)

    def _boom(self, year: int, town: str) -> None:
        if not self._claim("H-BOOM", (town,), year):
            return
        band = self._band()
        duration = self.rng.randint(2, 6)
        # Sorted, not set order: set iteration is hash-seeded
        # per process, and rng.choice over it would break
        # cross-process determinism (same seed, same skeleton).
        resources = sorted(r for (t, r) in self.discovered
                           if t == town)
        sector = self.rng.choice(resources) if resources \
            and self.rng.random() < 0.7 else "industry"
        delta = self._pop_effect("H-BOOM", town, band)
        depletion_here: Dict[str, float] = {}
        if sector != "industry":
            potential = self.prim.town_resources.get(town, {}).get(sector, 0.0)
            already = self.depletion.get(f"{town}|{sector}", 0.0)
            add = min(DEPLETION_FRACTIONS[band] * potential,
                      max(0.0, potential - already))
            if add > 0:
                self.depletion[f"{town}|{sector}"] = already + add
                depletion_here[f"{town}|{sector}"] = add
                if self.depletion[f"{town}|{sector}"] >= potential > 0:
                    self.fully_depleted.append(f"{town}|{sector}")
            bust_cause = "resource exhaustion"
        else:
            bust_cause = "demand collapse"
        self.wealth_skew[town] = POP_FRACTIONS["H-BOOM"][band]
        links: Tuple[Tuple[str, str], ...] = ()
        prior_disasters = [e for e in self.events
                           if e["kind"] == "H-DISASTER"
                           and town in e["places"]]
        if prior_disasters and self.rng.random() < 0.5:
            links = ((prior_disasters[-1]["tmp_id"],
                      "disaster caused bust"),)
            bust_cause = "disaster link"
        effects = {"population_delta": {town: delta},
                   "bust_cause": bust_cause}
        if depletion_here:
            effects["depletion"] = depletion_here
        self._emit("H-BOOM", year, year + duration, (town,), (),
                   band, effects, links=links)

    def _trade(self, year: int, town_a: str, town_b: str) -> Optional[dict]:
        band = self._band()
        goods = self.rng.sample(
            list(self.prim.trade_goods),
            k=min(len(self.prim.trade_goods),
                  self.rng.randint(1, 3))) \
            if self.prim.trade_goods else []
        ca = self.prim.town_country.get(town_a)
        cb = self.prim.town_country.get(town_b)
        if ca is None or cb is None or ca == cb or not goods:
            return None
        if not self._claim("H-TRADE", (town_a, town_b), year):
            return None
        level = {"LOW": 0.05, "MED": 0.10, "HIGH": 0.10}[band]
        tariff_here: Dict[str, float] = {}
        for good in goods:
            key = f"{cb}|{good}"
            self.tariffs[key] = level
            tariff_here[key] = level
        ev = self._emit(
            "H-TRADE", year, year, (town_a, town_b), (), band,
            {"tariff": tariff_here, "goods": goods})
        # Settlement treaty (multi-country only): lowers the
        # pair's tariffs one step. Start after the trade ends so
        # the cause link points strictly backward. Skipped if
        # the trade itself was skipped (uniqueness collision).
        if ev is not None and self.rng.random() < 0.4:
            t_year = year + self.rng.randint(0, 3)
            if not self._claim("H-TREATY", (town_a, town_b), t_year):
                return ev
            lowered: Dict[str, float] = {}
            for good in goods:
                key = f"{cb}|{good}"
                new = max(0.0, round(
                    self.tariffs.get(key, level) - TARIFF_STEP, 2))
                self.tariffs[key] = new
                lowered[key] = new
            self._emit(
                "H-TREATY", t_year, t_year, (town_a, town_b), (),
                band, {"tariff": lowered},
                links=((ev["tmp_id"], "trade settled by treaty"),))
        return ev

    def _walk(self) -> None:
        pairs = [(a, b) for i, a in enumerate(self.prim.factions)
                 for b in self.prim.factions[i + 1:]]
        cross_pairs = [(a, b) for a in self.prim.towns
                       for b in self.prim.towns
                       if a < b and self.prim.town_country.get(a)
                       != self.prim.town_country.get(b)]
        for year in range(-self.depth, 0):
            # Decay generator-internal stocks (NOT live state).
            self.grievance_stock *= 0.95
            for pair in pairs:
                self.tension[pair] = self.tension.get(pair, 0.0) \
                    + self.rng.uniform(0, 0.06)
            # War: tension-gated, per pair.
            for f1, f2 in pairs:
                p, _ = GEN_PROBS["H-WAR"]
                if self.tension.get((f1, f2), 0.0) > WAR_TENSION_THRESHOLD \
                        and not self._on_cooldown("H-WAR", f"{f1}|{f2}", year) \
                        and self.rng.random() < p:
                    self._mark("H-WAR", f"{f1}|{f2}", year)
                    self._war(year, f1, f2)
            # Famine / disaster / boom: per town.
            for town in self.prim.towns:
                for kind, fn in (("H-FAMINE", self._famine),
                                 ("H-DISASTER", self._disaster),
                                 ("H-BOOM", self._boom)):
                    p, _ = GEN_PROBS[kind]
                    if not self._on_cooldown(kind, town, year) \
                            and self.rng.random() < p:
                        self._mark(kind, town, year)
                        fn(year, town)
            # Plague: per country.
            for country in self.prim.countries:
                p, _ = GEN_PROBS["H-PLAGUE"]
                if not self._on_cooldown("H-PLAGUE", country, year) \
                        and self.rng.random() < p:
                    self._mark("H-PLAGUE", country, year)
                    self._plague(year, country)
            # Discovery: per undiscovered (town, resource).
            for town, resources in self.prim.town_resources.items():
                for resource in resources:
                    if (town, resource) in self.discovered:
                        continue
                    p, _ = GEN_PROBS["H-DISCOVERY"]
                    if self.rng.random() < p:
                        self._discovery(year, town, resource)
            # Dynasty / uprising: per faction.
            for faction in self.prim.factions:
                p, _ = GEN_PROBS["H-DYNASTY"]
                if not self._on_cooldown("H-DYNASTY", faction, year) \
                        and self.rng.random() < p:
                    self._mark("H-DYNASTY", faction, year)
                    self._dynasty(year, faction)
                p, _ = GEN_PROBS["H-UPRISING"]
                if self.grievance_stock > UPRISING_STOCK_THRESHOLD \
                        and not self._on_cooldown("H-UPRISING", faction, year) \
                        and self.rng.random() < p:
                    self._mark("H-UPRISING", faction, year)
                    self._uprising(year, faction)
            # Trade: per cross-country town pair (none in
            # first-entry-only worlds — the kind is cut there by
            # the reader rule, not by a special case).
            for town_a, town_b in cross_pairs:
                p, _ = GEN_PROBS["H-TRADE"]
                if not self._on_cooldown("H-TRADE",
                                         f"{town_a}|{town_b}", year) \
                        and self.rng.random() < p:
                    self._mark("H-TRADE", f"{town_a}|{town_b}", year)
                    self._trade(year, town_a, town_b)


def _renormalise_influences(values: Dict[str, float]) -> Dict[str, float]:
    """Clamp to [INFLUENCE_MIN, INFLUENCE_MAX] and normalise to
    sum 1.0 (feasible for any faction count >= 2: min sum 0.10,
    max sum 3.50 for five factions). Single-faction worlds keep
    1.0 (clamped into the band only if the band allows it —
    with one faction the sum rule wins and the band is noted
    as unachievable, not faked)."""
    if not values:
        return {}
    if len(values) == 1:
        only = next(iter(values))
        return {only: 1.0}
    out = {k: min(INFLUENCE_MAX, max(INFLUENCE_MIN, v))
           for k, v in values.items()}
    for _ in range(20):
        total = sum(out.values())
        if abs(total - 1.0) < 1e-9:
            break
        out = {k: v / total for k, v in out.items()}
        out = {k: min(INFLUENCE_MAX, max(INFLUENCE_MIN, v))
               for k, v in out.items()}
    return out


def _finalise(builder: _Builder, seed: int,
              depth_years: int) -> HistorySkeleton:
    prim = builder.prim
    # Clamp net population deltas to the reconciliation bound by
    # proportional scaling (recorded, not hidden).
    for town, net in list(builder.pop_delta.items()):
        base = prim.towns[town]
        bound = POPULATION_NET_BOUND * base
        if abs(net) > bound > 0:
            factor = bound / abs(net)
            builder.clamps.append({
                "town": town, "pre_clamp_net": net,
                "post_clamp_net": net * factor, "factor": factor})
            builder.pop_delta[town] = net * factor
            for ev in builder.events:
                pd = ev["effects"].get("population_delta", {})
                if town in pd:
                    pd[town] = pd[town] * factor
            if town in builder.cohort_delta:
                for c in builder.cohort_delta[town]:
                    builder.cohort_delta[town][c] *= factor
                for ev in builder.events:
                    cd = ev["effects"].get("cohort_delta", {})
                    if town in cd:
                        for c in cd[town]:
                            cd[town][c] *= factor
    # Cap cumulative recorded grievance per town at 1.0.
    for town in list(builder.grievance):
        builder.grievance[town] = min(1.0, builder.grievance[town])
    influences = _renormalise_influences(builder.running_influence)
    # Sort chronologically, then renumber deterministically and
    # rewrite cause links from provisional to final ids.
    ordered = sorted(
        builder.events,
        key=lambda e: (e["start_year"], e["end_year"], e["kind"],
                       e["tmp_id"]))
    id_map: Dict[str, str] = {}
    for i, ev in enumerate(ordered):
        final = f"{ev['kind']}-{i + 1:03d}"
        id_map[ev["tmp_id"]] = final
    events: List[HistoryEvent] = []
    for ev in ordered:
        links = tuple((id_map[tmp], mech)
                      for tmp, mech in ev["cause_links"]
                      if tmp in id_map)
        effects = dict(ev["effects"])
        events.append(HistoryEvent(
            event_id=id_map[ev["tmp_id"]], kind=ev["kind"],
            start_year=ev["start_year"], end_year=ev["end_year"],
            places=tuple(ev["places"]), actors=tuple(ev["actors"]),
            cause_links=links, magnitude_band=ev["magnitude_band"],
            effects=effects, trace_refs=dict(ev["trace_refs"])))
    skeleton = HistorySkeleton(
        seed=seed, depth_years=depth_years, events=events,
        base_populations=dict(prim.towns),
        base_resources={t: dict(r)
                        for t, r in prim.town_resources.items()},
        base_influences=dict(prim.faction_influences),
        influence_values=influences,
        population_deltas=dict(builder.pop_delta),
        tariff_levels={k: round(v / TARIFF_STEP) * TARIFF_STEP
                       for k, v in builder.tariffs.items()},
        depletion=dict(builder.depletion),
        country_founding_year={},
    )
    # Attach non-event aggregates the applier/report need
    # (plain attributes; HistorySkeleton is not frozen).
    skeleton.grievance_effects = dict(builder.grievance)
    skeleton.wealth_skew = dict(builder.wealth_skew)
    skeleton.founder_families = dict(builder.founder_family)
    skeleton.cohort_deltas = {t: dict(c)
                              for t, c in builder.cohort_delta.items()}
    skeleton.fully_depleted = list(builder.fully_depleted)
    skeleton.clamps = list(builder.clamps)
    # Country founding years: earliest town founding per country.
    founding_year: Dict[str, int] = {}
    for ev in events:
        if ev.kind != "H-FOUND":
            continue
        for place in ev.places:
            cid = prim.town_country.get(place)
            if cid is not None:
                founding_year[cid] = min(
                    founding_year.get(cid, ev.start_year),
                    ev.start_year)
    skeleton.country_founding_year = founding_year
    return skeleton


def generate_skeleton(prim: WorldPrimitives, seed: int,
                      depth_years: int) -> HistorySkeleton:
    """One generation attempt (no re-rolls). Raises nothing on
    a bad skeleton — callers must run :func:`reconcile_skeleton`
    (or :func:`generate_history`, which does both)."""
    if depth_years <= 0:
        raise ValueError("depth_years must be positive")
    if not prim.towns:
        raise ValueError("cannot generate history with no towns")
    builder = _Builder(prim, seed, depth_years)
    builder._foundings()
    builder._walk()
    return _finalise(builder, seed, depth_years)


# ---------------------------------------------------------------- reconciliation
def reconcile_skeleton(skeleton: HistorySkeleton,
                       prim: WorldPrimitives) -> List[dict]:
    """Run the design §7 checks (plus the culture-rule check).
    Returns one dict per check: {check, passed, detail}. Empty
    failures mean the skeleton may be applied; ANY failure
    blocks the world (see :func:`generate_history`)."""
    checks: List[dict] = []

    def _add(name: str, passed: bool, detail: str) -> None:
        checks.append({"check": name, "passed": passed, "detail": detail})

    events = skeleton.events
    by_id = {e.event_id: e for e in events}
    towns = set(prim.towns)
    countries = set(prim.countries)
    factions = set(prim.factions)

    # 1. Referential integrity (no defunct actors in this build:
    # every actor must be a live faction id).
    bad_actors = sorted({a for e in events for a in e.actors
                         if a not in factions})
    bad_places = sorted({p for e in events for p in e.places
                         if p not in towns and p not in countries})
    empty_places = [e.event_id for e in events if not e.places]
    _add("referential",
         not bad_actors and not bad_places and not empty_places,
         f"bad actors {bad_actors}; bad places {bad_places}; "
         f"empty places {empty_places}")

    # 2. Population conservation (bound form: net delta within
    # ±25% of base, post-trace population positive) PLUS the
    # legs==aggregate invariant: event population legs must
    # sum to the aggregate delta per town (a skipped emission
    # must never leave a phantom aggregate behind — the
    # pre-claim bug this check now guards). Same for plague
    # cohort splits vs the cohort aggregate.
    over = {}
    for town, net in skeleton.population_deltas.items():
        base = prim.towns.get(town, 0.0)
        if abs(net) > POPULATION_NET_BOUND * base + 1e-9:
            over[town] = net
        if base + net <= 0:
            over[town] = net
    leg_sums: Dict[str, float] = {}
    for ev in skeleton.events:
        for t, v in ev.effects.get("population_delta", {}).items():
            leg_sums[t] = leg_sums.get(t, 0.0) + v
    leg_mismatch = {
        t: (leg_sums.get(t, 0.0), net)
        for t, net in skeleton.population_deltas.items()
        if abs(leg_sums.get(t, 0.0) - net) > 1e-6}
    cohort_mismatch = {}
    for t, split in getattr(skeleton, "cohort_deltas", {}).items():
        ev_sum: Dict[str, float] = {}
        for ev in skeleton.events:
            if ev.kind != "H-PLAGUE":
                continue
            for c, v in ev.effects.get("cohort_delta", {}) \
                    .get(t, {}).items():
                ev_sum[c] = ev_sum.get(c, 0.0) + v
        for c, v in split.items():
            if abs(ev_sum.get(c, 0.0) - v) > 1e-6:
                cohort_mismatch[f"{t}|{c}"] = (ev_sum.get(c, 0.0), v)
    _add("population", not over and not leg_mismatch
         and not cohort_mismatch,
         f"over-bound towns {over}; leg mismatches "
         f"{leg_mismatch}; cohort mismatches {cohort_mismatch}")

    # 3. Resource conservation (depletion <= potential;
    # fully depleted seams carry a closed-mine trace note).
    over_dep = {}
    missing_trace = []
    for key, amount in skeleton.depletion.items():
        town, resource = key.split("|", 1)
        potential = prim.town_resources.get(town, {}).get(resource, 0.0)
        if amount > potential + 1e-9:
            over_dep[key] = amount
        if amount >= potential - 1e-9 and potential > 0 \
                and key not in getattr(skeleton, "fully_depleted", []):
            missing_trace.append(key)
    _add("resource", not over_dep and not missing_trace,
         f"over-depleted {over_dep}; missing closed-mine trace "
         f"{missing_trace}")

    # 4. Timeline monotonicity (start <= end < 0; cause links
    # point strictly backward: prior end <= event start).
    bad_time = [e.event_id for e in events
                if not (e.start_year <= e.end_year < 0)]
    bad_links = []
    for e in events:
        for prior_id, _mech in e.cause_links:
            prior = by_id.get(prior_id)
            if prior is None or prior.end_year > e.start_year:
                bad_links.append((e.event_id, prior_id))
    _add("timeline", not bad_time and not bad_links,
         f"bad times {bad_time}; non-backward links {bad_links} "
         "(rebuild dates: no facility records at day 0, vacuous)")

    # 5. Grievance bounds (per-event values in [0, 1], recent
    # events only, cumulative per town <= 1.0). Values are
    # RECORDED only (G1 deferred) — the check validates the
    # record, not a live write.
    bad_griev = []
    for e in events:
        for town, value in e.effects.get("grievance", {}).items():
            if not (0.0 <= value <= 1.0):
                bad_griev.append((e.event_id, town, value))
            if e.start_year < -GRIEVANCE_RECENT_YEARS:
                bad_griev.append((e.event_id, town, "not recent"))
    cum = getattr(skeleton, "grievance_effects", {})
    over_cum = {t: v for t, v in cum.items() if v > 1.0 + 1e-9}
    _add("grievance", not bad_griev and not over_cum,
         f"bad grievance effects {bad_griev}; over-cumulative "
         f"{over_cum}")

    # 6. Tariff bounds (0–25%, 0.05 steps).
    bad_tariff = {k: v for k, v in skeleton.tariff_levels.items()
                  if not (0.0 <= v <= TARIFF_MAX + 1e-9)
                  or abs(v / TARIFF_STEP - round(v / TARIFF_STEP)) > 1e-9}
    _add("tariff", not bad_tariff, f"bad tariff levels {bad_tariff}")

    # 7. Uniqueness (exactly one town-founding per town, at most
    # one country-founding per country, no duplicate
    # (kind, place, year)).
    found_per_town: Dict[str, int] = {}
    found_per_country: Dict[str, int] = {}
    for e in events:
        if e.kind != "H-FOUND":
            continue
        for place in e.places:
            if place in towns:
                found_per_town[place] = found_per_town.get(place, 0) + 1
            if place in countries:
                found_per_country[place] = \
                    found_per_country.get(place, 0) + 1
    missing_found = sorted(set(towns) - set(found_per_town))
    extra_found = {t: n for t, n in found_per_town.items() if n != 1}
    extra_country = {c: n for c, n in found_per_country.items()
                     if n > 1}
    seen = set()
    dupes = []
    for e in events:
        for place in e.places:
            key = (e.kind, place, e.start_year)
            if key in seen:
                dupes.append(key)
            seen.add(key)
    _add("uniqueness",
         not missing_found and not extra_found and not extra_country
         and not dupes,
         f"towns without founding {missing_found}; extra town "
         f"foundings {extra_found}; extra country foundings "
         f"{extra_country}; duplicate (kind, place, year) {dupes}")

    # 8. Causal link validity (target exists, shared actor or
    # place, named mechanism; consequence kinds must link;
    # migration pushes and treaty priors restricted by kind).
    bad_causal = []
    for e in events:
        for prior_id, mech in e.cause_links:
            prior = by_id.get(prior_id)
            if prior is None:
                bad_causal.append((e.event_id, prior_id, "missing"))
                continue
            if not (set(prior.actors) & set(e.actors)
                    or set(prior.places) & set(e.places)):
                bad_causal.append((e.event_id, prior_id, "no shared"))
            if mech not in MECHANISMS:
                bad_causal.append((e.event_id, prior_id, "mechanism"))
        if e.kind in CONSEQUENCE_KINDS and not e.cause_links:
            bad_causal.append((e.event_id, "", "unlinked consequence"))
        if e.kind == "H-MIGRATION":
            for prior_id, _m in e.cause_links:
                prior = by_id.get(prior_id)
                if prior is not None and prior.kind not in (
                        "H-WAR", "H-FAMINE", "H-PLAGUE"):
                    bad_causal.append(
                        (e.event_id, prior_id, "bad push kind"))
        if e.kind == "H-TREATY":
            for prior_id, _m in e.cause_links:
                prior = by_id.get(prior_id)
                if prior is not None and prior.kind not in (
                        "H-WAR", "H-TRADE"):
                    bad_causal.append(
                        (e.event_id, prior_id, "bad settled kind"))
    _add("causal", not bad_causal, f"bad causal links {bad_causal}")

    # 9. Culture rule: no ethic label words anywhere in the
    # skeleton (kind names, mechanisms, annotations, traces).
    blob = json.dumps([e.to_dict() for e in events]).lower()
    leaks = sorted({w for w in ETHIC_LABEL_WORDS if w in blob})
    _add("culture_rule", not leaks, f"ethic label leaks {leaks}")

    # 10. Kind/band vocabulary.
    bad_vocab = [e.event_id for e in events
                 if e.kind not in KINDS
                 or e.magnitude_band not in ("LOW", "MED", "HIGH")]
    _add("vocabulary", not bad_vocab, f"bad kind/band {bad_vocab}")
    return checks


def generate_history(prim: WorldPrimitives, seed: int,
                     depth_years: int,
                     max_attempts: int = MAX_RECONCILIATION_ATTEMPTS
                     ) -> HistorySkeleton:
    """Generate + reconcile, re-rolling with derived seed
    offsets on failure. After ``max_attempts`` failures raises
    :class:`HistoryReconciliationError` — the world must not be
    created from a failed skeleton. Attempt 0 uses ``seed``
    exactly; later attempts use ``seed + attempt * 7919``."""
    last_report: dict = {}
    for attempt in range(max_attempts):
        skeleton = generate_skeleton(
            prim, seed + attempt * 7919, depth_years)
        checks = reconcile_skeleton(skeleton, prim)
        failures = [c for c in checks if not c["passed"]]
        last_report = {
            "seed": seed, "depth_years": depth_years,
            "attempts": attempt + 1, "checks": checks,
        }
        if not failures:
            skeleton.generation_attempts = attempt + 1
            return skeleton
    raise HistoryReconciliationError(last_report)


# ---------------------------------------------------------------- trace application
@dataclass
class HistoryTargets:
    """Live day-0 objects the applier writes to. Any field may
    be None (absent layer) — the applier skips absent targets
    and reports them as skipped, never inventing a target."""

    towns: Dict[str, object]  # .population, .resources dict
    gov_factions: Optional[Dict[str, dict]] = None  # fid -> {"influence": f}
    cw_factions: Optional[list] = None  # objects with .entity_id, .influence
    cohorts: Optional[Dict[str, object]] = None  # .counts dict + properties
    prev_remaining: Optional[Dict[str, float]] = None
    initial_labour: Optional[Dict[str, float]] = None
    initial_dependency: Optional[Dict[str, float]] = None
    tariffs: Optional[Dict[tuple, float]] = None  # (imp_country, good) -> f
    expansion: object = None  # ExpansionWorld: records day-0 baseline


def apply_traces(targets: HistoryTargets,
                 skeleton: HistorySkeleton) -> dict:
    """Apply a reconciled skeleton to day-0 state, pre-day-1.
    Callers must run this BEFORE the first step() call: town
    ledgers derive from town populations via properties, and
    demographics cohorts reconcile from ``_prev_remaining``,
    which this function resets to the post-trace values so day
    1 does not re-apply history as a migration delta.

    Returns the application report (applied + deferred +
    verification). Raises RuntimeError if post-application
    verification fails — a failed application must not ship.
    Deferred readers (G1 grievance, G3 family origins, G4
    charters, wealth skew, facility rebuild dates, veteran
    cohort, treaty object) are LISTED, never silently dropped.
    """
    applied: Dict[str, object] = {}
    deferred: Dict[str, object] = {}

    # Faction starting influence (both live stores, same values).
    influence = skeleton.influence_values
    if targets.gov_factions is not None:
        for fid, value in influence.items():
            if fid in targets.gov_factions:
                targets.gov_factions[fid]["influence"] = value
        applied["influence_gov"] = {
            fid: influence[fid] for fid in targets.gov_factions
            if fid in influence}
    if targets.cw_factions is not None:
        done = {}
        for fac in targets.cw_factions:
            fid = getattr(fac, "entity_id", None)
            if fid in influence:
                fac.influence = influence[fid]
                done[fid] = influence[fid]
        applied["influence_cw"] = done

    # Town populations + cohorts (creation-time application,
    # audit U4 correction for plague: cohort deltas land here,
    # not via any live epidemic path).
    pop_applied: Dict[str, float] = {}
    cohort_towns: List[str] = []
    for town, delta in skeleton.population_deltas.items():
        town_obj = targets.towns.get(town)
        if town_obj is None:
            continue
        base = skeleton.base_populations.get(town, 0.0)
        new_pop = base + delta
        town_obj.population = new_pop
        pop_applied[town] = new_pop
        if targets.cohorts is not None \
                and town in targets.cohorts:
            tc = targets.cohorts[town]
            counts = dict(tc.counts)
            current_total = sum(counts.values())
            plague = getattr(skeleton, "cohort_deltas", {}).get(town, {})
            for cohort, dv in plague.items():
                counts[cohort] = counts.get(cohort, 0.0) + dv
            subtotal = sum(counts.values())
            remainder = new_pop - subtotal
            if remainder != 0.0 and subtotal > 0:
                for cohort in counts:
                    counts[cohort] += remainder * counts[cohort] / subtotal
            elif remainder != 0.0:
                for cohort in counts:
                    counts[cohort] += remainder * COHORT_SHARES[cohort]
            # Fix float residual into the largest cohort.
            residual = new_pop - sum(counts.values())
            if counts:
                biggest = max(counts, key=counts.get)
                counts[biggest] += residual
            for cohort, value in counts.items():
                tc.counts[cohort] = value
            cohort_towns.append(town)
            if targets.prev_remaining is not None:
                # Day-0 baseline reset: history is not a day-1
                # migration, so day 1 must see delta 0 here.
                targets.prev_remaining[town] = new_pop
            if targets.initial_labour is not None:
                try:
                    targets.initial_labour[town] = tc.labour_supply
                except Exception:
                    pass
            if targets.initial_dependency is not None:
                try:
                    targets.initial_dependency[town] = \
                        tc.dependency_ratio
                except Exception:
                    pass
    applied["population"] = pop_applied
    applied["cohorts"] = cohort_towns

    # Day-0 baseline for the expansion conservation check
    # (towns_capital.py): that check compares the expansion
    # total against the geography constant, which history
    # legitimately redefines (§6.7 net deltas). Record the
    # post-trace populations per town; the check sums over
    # its own town scope and falls back to the constant when
    # no history ran, so OFF runs are unaffected.
    if targets.expansion is not None and pop_applied:
        targets.expansion.history_day0_populations = dict(pop_applied)
        applied["expansion_baseline"] = dict(pop_applied)

    # Resource depletion (capped by potential by construction;
    # floor at 0.0 guards against float drift).
    dep_applied: Dict[str, float] = {}
    for key, amount in skeleton.depletion.items():
        town, resource = key.split("|", 1)
        town_obj = targets.towns.get(town)
        if town_obj is None:
            continue
        base = skeleton.base_resources.get(town, {}).get(resource, 0.0)
        town_obj.resources[resource] = max(0.0, base - amount)
        dep_applied[key] = town_obj.resources[resource]
    applied["depletion"] = dep_applied

    # Tariff starting levels (country pairs only; first-entry-only
    # worlds have no pair, so this is a no-op there).
    tariff_applied: Dict[str, float] = {}
    if targets.tariffs is not None:
        for key, level in skeleton.tariff_levels.items():
            imp_country, good = key.split("|", 1)
            targets.tariffs[(imp_country, good)] = level
            tariff_applied[key] = level
    applied["tariffs"] = tariff_applied

    # Deferred readers — listed with counts, never hidden.
    deferred["grievance_G1"] = {
        "towns": len(getattr(skeleton, "grievance_effects", {})),
        "note": "recorded in skeleton, not applied: no day-0 "
                "grievance stock exists (gap G1)"}
    deferred["wealth_skew_no_field"] = {
        "towns": len(getattr(skeleton, "wealth_skew", {})),
        "note": "recorded in skeleton, not applied: no live "
                "wealth-distribution field at creation"}
    deferred["founder_family_G3"] = {
        "families": len(getattr(skeleton, "founder_families", {})),
        "note": "recorded in skeleton, not stamped: no Family "
                "objects exist at day 0 (gap G3)"}
    deferred["charter_G4"] = {
        "foundings": sum(1 for e in skeleton.events
                         if e.kind == "H-FOUND"),
        "note": "recorded in skeleton + chronicle, not written: "
                "no town charter record exists (gap G4)"}
    deferred["facility_rebuild_no_day0"] = {
        "events": sum(1 for e in skeleton.events
                      if e.kind in ("H-WAR", "H-DISASTER", "H-BOOM")),
        "note": "skeleton + chronicle only: no Facility or "
                "operation objects exist at day 0 to stamp"}
    deferred["veteran_already_logged"] = {
        "wars": sum(1 for e in skeleton.events
                    if e.kind == "H-WAR"),
        "note": "no force discharge record exists "
                "(already-logged gap, not re-logged here)"}
    deferred["treaty_object_already_logged"] = {
        "treaties": sum(1 for e in skeleton.events
                        if e.kind == "H-TREATY"),
        "note": "tariff trace applied; no live treaty object "
                "(already-logged gap, not re-logged here)"}

    # Verification (design §7 check 2, post-application form):
    # base + deltas must equal post-trace state exactly.
    failures = []
    for town, delta in skeleton.population_deltas.items():
        town_obj = targets.towns.get(town)
        if town_obj is None:
            continue
        expected = skeleton.base_populations.get(town, 0.0) + delta
        if abs(town_obj.population - expected) > 1e-6:
            failures.append(
                f"{town} population {town_obj.population} != "
                f"expected {expected}")
        if targets.cohorts is not None and town in targets.cohorts:
            total = sum(targets.cohorts[town].counts.values())
            if abs(total - town_obj.population) > 1e-6:
                failures.append(
                    f"{town} cohorts {total} != population "
                    f"{town_obj.population}")
    verification = {"passed": not failures, "failures": failures}
    if failures:
        raise RuntimeError(
            "history trace application verification failed: "
            + "; ".join(failures))
    return {"applied": applied, "deferred": deferred,
            "verification": verification}


# ---------------------------------------------------------------- world wiring
_WALK_ATTRS = ("base", "unified", "media", "exp", "gov", "demo",
               "uw", "inst", "trans", "fam", "housing", "trades",
               "svc", "vehicles", "housing_world")


def _walk_objects(root: object) -> List[object]:
    """Walk the wrapper chain the way ``_find_obj`` does
    (``base`` links plus the alias attributes layers publish),
    cycle-safe. Returns every distinct object found."""
    seen: set = set()
    stack = [root]
    out: List[object] = []
    while stack:
        obj = stack.pop()
        if obj is None or id(obj) in seen:
            continue
        seen.add(id(obj))
        out.append(obj)
        for attr in _WALK_ATTRS:
            try:
                nxt = getattr(obj, attr, None)
            except Exception:
                continue
            if nxt is not None and hasattr(nxt, "__dict__"):
                stack.append(nxt)
    return out


def _find_by_class(root: object, class_name: str) -> Optional[object]:
    for obj in _walk_objects(root):
        if type(obj).__name__ == class_name:
            return obj
    return None


def primitives_from_world(world: object) -> WorldPrimitives:
    """Read day-0 primitives from a constructed world (never
    writes). Towns/factions/resources come from the shared
    construction world and the registry; trade goods come from
    the market goods list (lazy import — the world already
    imported it transitively)."""
    cw = world.cw
    towns = {name: float(t.population) for name, t in cw.towns.items()}
    town_resources = {name: dict(t.resources)
                      for name, t in cw.towns.items()}
    gov = _find_by_class(world, "GovernmentsWorld")
    factions: Tuple[str, ...] = ()
    influences: Dict[str, float] = {}
    if gov is not None and getattr(gov, "factions", None):
        factions = tuple(gov.factions.keys())
        influences = {fid: float(f.get("influence", 0.0))
                      for fid, f in gov.factions.items()}
    elif getattr(cw, "primary_factions", None):
        factions = tuple(f.entity_id for f in cw.primary_factions)
        influences = {f.entity_id: float(f.influence)
                      for f in cw.primary_factions}
    reg = getattr(cw, "country_registry", None)
    countries: Tuple[str, ...] = ()
    town_country: Dict[str, str] = {}
    if reg is not None:
        entries = reg.entries_in_order()
        countries = tuple(e.country_id for e in entries)
        for entry in entries:
            for town in entry.towns:
                town_country[town] = entry.country_id
    if not countries:
        countries = (PRIMARY_COUNTRY_ID,)
        town_country = {t: PRIMARY_COUNTRY_ID for t in towns}
    try:
        from world_sim.market import GOODS as _MARKET_GOODS
        goods = tuple(_MARKET_GOODS)
    except Exception:
        goods = tuple(sorted({r for res in town_resources.values()
                              for r in res}))
    return WorldPrimitives(
        towns=towns, town_resources=town_resources,
        factions=factions, faction_influences=influences,
        countries=countries, town_country=town_country,
        trade_goods=goods)


def targets_from_world(world: object) -> HistoryTargets:
    """Build the applier's targets from a constructed world."""
    cw = world.cw
    gov = _find_by_class(world, "GovernmentsWorld")
    demo = _find_by_class(world, "DemographicsWorld")
    gov_factions = None
    if gov is not None and getattr(gov, "factions", None):
        gov_factions = gov.factions
    cw_factions = getattr(cw, "primary_factions", None)
    cohorts = None
    prev_remaining = None
    initial_labour = None
    initial_dependency = None
    if demo is not None:
        cohorts = getattr(demo, "cohorts", None)
        prev_remaining = getattr(demo, "_prev_remaining", None)
        initial_labour = getattr(demo, "_initial_labour", None)
        initial_dependency = getattr(demo, "_initial_dependency", None)
    tariffs = getattr(world, "tariffs", None)
    if not isinstance(tariffs, dict):
        tariffs = None
    expansion = _find_by_class(world, "ExpansionWorld")
    return HistoryTargets(
        towns=cw.towns, gov_factions=gov_factions,
        cw_factions=cw_factions, cohorts=cohorts,
        prev_remaining=prev_remaining,
        initial_labour=initial_labour,
        initial_dependency=initial_dependency, tariffs=tariffs,
        expansion=expansion)


def generate_history_for_world(world: object, seed: int,
                               depth_years: int = 100) -> HistoryStore:
    """Generate + reconcile + apply for a constructed world,
    pre-day-1. Attaches the store as ``world.history`` and
    returns it. Raises HistoryReconciliationError (no world
    ships a failed skeleton) or RuntimeError (application
    verification failed)."""
    prim = primitives_from_world(world)
    skeleton = generate_history(prim, seed, depth_years)
    targets = targets_from_world(world)
    app_report = apply_traces(targets, skeleton)
    chronicle = {ev.event_id: render_chronicle(ev)
                 for ev in skeleton.events}
    checks = reconcile_skeleton(skeleton, prim)
    report = {
        "seed": seed, "depth_years": depth_years,
        "attempts": getattr(skeleton, "generation_attempts", 1),
        "checks": checks,
        "application": app_report,
        "counts": {kind: sum(1 for e in skeleton.events
                             if e.kind == kind) for kind in KINDS},
        "clamps": getattr(skeleton, "clamps", []),
    }
    store = HistoryStore(skeleton=skeleton, chronicle=chronicle,
                         report=report)
    store.archive = seed_archive(skeleton, chronicle)
    world.history = store
    return store


# ---------------------------------------------------------------- texture seam
def _display_name(token: str) -> str:
    return token.replace("_", " ").strip().title()


def render_chronicle(event: HistoryEvent) -> str:
    """Deterministic template chronicle, filled ONLY from
    skeleton fields. Templates are not LLM output, so years
    (skeleton fields) appear as numbers here by design — the
    digit rule applies to LLM/stand-in text, never to
    templates. No ethic words appear in any template."""
    start = abs(event.start_year)
    end = abs(event.end_year)
    span = f"{start} years before day 0" if start == end \
        else f"{start} to {end} years before day 0"
    places = ", ".join(_display_name(p) for p in event.places) or "—"
    actors = ", ".join(_display_name(a) for a in event.actors)
    band_word = {"LOW": "minor", "MED": "significant",
                 "HIGH": "great"}.get(event.magnitude_band, "notable")
    templates = {
        "H-FOUND": f"In {span}, {places} was founded"
                   + (f" under {actors}." if actors else "."),
        "H-WAR": f"In {span}, a {band_word} war was fought over "
                 f"{places}" + (f" between {actors}." if actors else "."),
        "H-FAMINE": f"In {span}, {places} suffered a {band_word} "
                    "famine.",
        "H-PLAGUE": f"In {span}, a {band_word} epidemic struck "
                    f"{places}.",
        "H-MIGRATION": f"In {span}, people moved from {places} "
                       "after hardship at home.",
        "H-DISASTER": f"In {span}, {places} was struck by a "
                      f"{event.effects.get('disaster_kind', 'disaster')}.",
        "H-DISCOVERY": f"In {span}, a resource seam was found "
                       f"near {places}.",
        "H-DYNASTY": f"In {span}, leadership changed in {places}"
                     + (f" under {actors}." if actors else "."),
        "H-UPRISING": f"In {span}, an uprising rose in {places}"
                      + (f" led by {actors}." if actors else "."),
        "H-TREATY": f"In {span}, an agreement was reached over "
                    f"{places}.",
        "H-TRADE": f"In {span}, a trade route opened between "
                   f"{places}.",
        "H-BOOM": f"In {span}, {places} went through a boom and "
                  "then a bust.",
    }
    return templates.get(event.kind,
                         f"In {span}, something happened at {places}.")


def _sentence_initial_positions(text: str) -> set:
    """Character offsets of sentence-initial tokens: the first
    token of the text, and the first token after '.', '!' or
    '?' followed by whitespace."""
    positions = set()
    for match in re.finditer(r"[A-Za-z][A-Za-z'\-]*", text):
        start = match.start()
        if start == 0:
            positions.add(start)
            continue
        prefix = text[:start].rstrip()
        if prefix and prefix[-1] in ".!?":
            positions.add(start)
    return positions


def validate_chronicle_text(text: str, event: HistoryEvent,
                            allowed_names: Optional[set] = None
                            ) -> List[str]:
    """Validation gate for LLM/stand-in chronicle text (design
    §5, audit §16.5 holes addressed). Returns error strings;
    empty means accepted. ANY error means full rejection —
    callers must fall back to template, never repair.

    1. Any digit rejects (numbers belong to the skeleton).
    2. Any capitalised token outside the skeleton name set +
       generic lexicon rejects — INCLUDING sentence-initial
       tokens, except function words in
       SENTENCE_START_ALLOWLIST. A new actor smuggled in at a
       sentence start is rejected, not exempted.
    3. Any effect-assertion verb outside the event kind's
       allowed set rejects (approximate: false positives fall
       back to template, never block the world).
    4. Over MAX_CHRONICLE_CHARS rejects.
    """
    errors: List[str] = []
    if any(ch.isdigit() for ch in text):
        errors.append("text contains a digit")
    if len(text) > MAX_CHRONICLE_CHARS:
        errors.append(
            f"text exceeds {MAX_CHRONICLE_CHARS} characters "
            f"({len(text)})")
    if allowed_names is None:
        allowed_names = set()
        for place in event.places:
            allowed_names.update(_display_name(place).split())
        for actor in event.actors:
            allowed_names.update(_display_name(actor).split())
    initials = _sentence_initial_positions(text)
    words = [m.group(0) for m in
             re.finditer(r"[A-Za-z][A-Za-z'\-]*", text)]
    lowered = [w.lower() for w in words]
    for match in re.finditer(r"[A-Za-z][A-Za-z'\-]*", text):
        token = match.group(0)
        if not token[0].isupper():
            continue
        base = token
        if base.endswith("'s"):
            base = base[:-2]
        if base in allowed_names or base in GENERIC_LEXICON:
            continue
        if match.start() in initials \
                and base in SENTENCE_START_ALLOWLIST:
            continue
        errors.append(
            f"capitalised token '{token}' not in skeleton name "
            "set or generic lexicon")
    allowed_verbs = EFFECT_VERBS_ALLOWED.get(event.kind, set())
    for word in lowered:
        if word in EFFECT_VERB_CANDIDATES \
                and word not in allowed_verbs:
            errors.append(
                f"effect verb '{word}' has no matching skeleton "
                "effect for this kind")
    return errors


def render_with_standin(event: HistoryEvent, text: str,
                        allowed_names: Optional[set] = None
                        ) -> Tuple[str, List[str]]:
    """Manual stand-in path (labelled ``manual_muse_standin``
    by callers): validate stand-in text through the same gate.
    On ANY error returns the template + errors (never repair,
    never partial application). On pass returns the text.
    The returned text is chronicle_text ONLY — nothing in this
    module or its callers parses it back into state."""
    errors = validate_chronicle_text(text, event, allowed_names)
    if errors:
        return render_chronicle(event), errors
    return text, []


# ---------------------------------------------------------------- H1 seed stub
class ChronicleArchive:
    """In-memory archive store implementing the H1 seed API
    shape (design §9 extension): bulk-insert skeleton entries
    with precomputed salience. When H1 arrives, its store
    implements ``bulk_insert_history`` the same way and this
    stub is replaced, not forked."""

    def __init__(self) -> None:
        self.entries: List[dict] = []

    def bulk_insert_history(self, entries: List[dict]) -> int:
        for entry in entries:
            if "event_id" not in entry or "kind" not in entry:
                raise ValueError(
                    "archive entry needs event_id and kind")
            stored = dict(entry)
            if "salience" not in stored:
                stored["salience"] = SALIENCE.get(
                    stored.get("magnitude_band", "LOW"), 0.25)
            self.entries.append(stored)
        return len(entries)


def seed_archive(skeleton: HistorySkeleton,
                 chronicle: Dict[str, str]) -> ChronicleArchive:
    """Seed an archive from a skeleton + chronicle texts.
    Salience comes from skeleton magnitude, never from prose."""
    archive = ChronicleArchive()
    entries = []
    for ev in skeleton.events:
        entries.append({
            "event_id": ev.event_id, "kind": ev.kind,
            "start_year": ev.start_year, "end_year": ev.end_year,
            "places": list(ev.places), "actors": list(ev.actors),
            "magnitude_band": ev.magnitude_band,
            "salience": SALIENCE.get(ev.magnitude_band, 0.25),
            "chronicle_text": chronicle.get(ev.event_id, ""),
        })
    archive.bulk_insert_history(entries)
    return archive
