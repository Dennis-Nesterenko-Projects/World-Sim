"""Voting v1 records phase: pure records, no behaviour.

Decided design: hidden_files/voting-design-decisions-2026-10-28.md
sections 0-16, and hidden_files/voting-tribunal-constants-2026-10-29.md
section 16. Both are decided and overrulable only by Dennis; this module
never reinterprets them.

RECORDS ONLY. This module runs no election, counts no vote, certifies
no result, seats no holder, and moves no policy. Policy still moves by
faction influence only (governments.py). Counting (including D'Hondt),
certification, candidacy, campaign finance, vote effects on policy, and
removal procedures are OUT of this phase and have no code here. A later
phase wires behaviour onto these records; until then they are inert.

Regime-conditionality (design section 0) gates everything: voting rules
apply only where a government's regime_kind provides for them. The
five-value taxonomy is closed. A formation record silent on mechanism
records ``appointed`` as a holding status, never democratic.

Scale (design section 10): bulk populations are aggregate roll counts by
cohort. Individual per-person ballots for billions are never stored.
Secret-ballot aggregation means counts by option only: no field anywhere
in this module links a voter to a choice, and none may be added.

Determinism (design section 10): canonical order everywhere. Roll hashes
use SHA-256 over canonical JSON with sorted keys. No RNG, no wall-clock
time, no Python hash(), no set or dict iteration order enters any
record or hash. Twin runs with the same seed, inputs, and code version
produce identical records.

Pre-vote checkpoints: GovernmentsWorld objects unpickled from before
this phase lack the ``voting`` attribute, and Government objects lack
the regime fields. Readers must use ``getattr`` fallbacks (``voting``
defaults to an empty VotingRecords, regime fields default to
``appointed`` holding), following the governments.py precedent.

Scope items covered (design section 13 gaps list): V01 voter entity,
voter roll, constituency record; V02 ballot entity, ballot measure
record, secret-ballot aggregation; V03 council entity as voting body;
V04 election calendar, election event, polling-access system; V05
office term system; V10 regime-kind property and selection-method
field; V11 appointer and parent pointer; V15 regency record; V24
residency-duration tracking; V25 age-cohort-to-franchise link; V34
electoral-aggregation layer on the geography tree.

Deferred, never silently built: anything needing an excluded file is
deferred by the builder and reported, not worked around here.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

# ---------------------------------------------------------------------------
# Decided constants (design section + tribunal constants section, cited)
# ---------------------------------------------------------------------------

# Design section 0: closed five-value regime taxonomy.
REGIME_KINDS: Tuple[str, ...] = (
    "democratic",
    "council_elected",
    "hereditary",
    "appointed",
    "force_held",
)
# Design section 0: formation default, holding status, never democratic.
REGIME_HOLDING_DEFAULT = "appointed"

# Design section 10: regime_set_by values.
REGIME_SET_BY: Tuple[str, ...] = (
    "formation",
    "founding_referendum",
    "regime_referendum",
    "succession_event",
    "seizure_event",
    "legacy_hold",
)

# Design section 3: franchise.
FRANCHISE_MIN_AGE = 18
FRANCHISE_RESIDENCE_DAYS = 90
ROLL_SNAPSHOT_LEAD_DAYS = 30
ROLL_GAIN_DAY = 91
DEPARTURE_REMOVAL_DAYS = 180
DISPLACEMENT_HOME_ROLL_DAYS = 180
SETTLEMENT_ROLL_MIN_ADULTS = 100

# Design section 3: candidacy bars, recorded here as constants only.
# The candidacy system itself is OUT of this phase.
LOCAL_CANDIDACY_RESIDENCE_DAYS = 180
HEAD_CANDIDACY_RESIDENCE_DAYS = 365
HEAD_CANDIDACY_MIN_AGE = 21

# Design section 2: terms and calendar.
DAYS_PER_YEAR = 360
COUNCIL_TERM_DAYS = 1440
HEAD_MAX_CONSECUTIVE_TERMS = 2
HEAD_TERM_OUT_DAYS = 1440
HEAD_TERM_COUNT_THRESHOLD_DAYS = 720
FILING_OPEN_OFFSET = 90
FILING_CLOSE_OFFSET = 179
ROLL_SNAPSHOT_OFFSET = 150
POLLING_OFFSET = 180
CERTIFICATION_OFFSET = 194
TERM_START_OFFSET = 195
# Design section 2: compressed early-election schedule, from trigger day T.
EARLY_FILING_CLOSE_OFFSET = 59
EARLY_ROLL_SNAPSHOT_OFFSET = 60
EARLY_POLLING_OFFSET = 90
EARLY_CERTIFICATION_OFFSET = 104
EARLY_TERM_START_OFFSET = 105
# Design section 2: stagger, polling year Y mod 4 (town/org use a cohort).
LEVEL_STAGGER_MOD: Dict[str, int] = {"country": 0, "state": 2, "county": 1}
GOVERNMENT_LEVELS: Tuple[str, ...] = ("country", "state", "county", "town")

# Design section 2: council seat bands, frozen at roll snapshot.
# Town: pop < 2000 -> 5; < 10000 -> 7; < 50000 -> 9; < 200000 -> 13;
# < 1000000 -> 17; else 21. County: < 100000 -> 15; < 500000 -> 25;
# < 2000000 -> 35; < 10000000 -> 51; else 75. State: 101. Country: 301.
SEAT_BANDS_TOWN: Tuple[Tuple[float, int], ...] = (
    (2000, 5),
    (10000, 7),
    (50000, 9),
    (200000, 13),
    (1000000, 17),
    (float("inf"), 21),
)
SEAT_BANDS_COUNTY: Tuple[Tuple[float, int], ...] = (
    (100000, 15),
    (500000, 25),
    (2000000, 35),
    (10000000, 51),
    (float("inf"), 75),
)
SEAT_BANDS_ORGANISATION: Tuple[Tuple[float, int], ...] = (
    (50, 5),
    (500, 7),
    (float("inf"), 9),
)

# Design section 2: council sessions. Record constants only; no session
# behaviour runs in this phase.
SESSION_MIN_GAP_DAYS = 7
MOTION_LEAD_DAYS = 3
MOTION_DEFERRAL_LAPSE_COUNT = 3
MOTION_TYPES: Tuple[str, ...] = ("ordinary", "confidence", "constitutional",
                                 "depot_upkeep")
MOTION_STATUSES: Tuple[str, ...] = ("queued", "deferred", "lapsed")
COUNCIL_VOTE_OUTCOMES: Tuple[str, ...] = ("pass", "fail", "deferred", "lapsed")

# Design section 10: record statuses. Certification is OUT of this phase,
# so no ballot or election status here means certified.
ELECTION_STATUSES: Tuple[str, ...] = ("scheduled", "early", "postponed")
BALLOT_STATUSES: Tuple[str, ...] = ("scheduled", "open", "closed")
TERM_STATUSES: Tuple[str, ...] = ("active", "holdover", "ended")
TERM_HOW_SEATED: Tuple[str, ...] = (
    "elected",
    "holdover",
    "caretaker",
    "appointed",
    "legacy",
)
BALLOT_MEASURE_SCOPES: Tuple[str, ...] = (
    "council_seats",
    "referendum",
    "recall",
    "policy",
)
SUBJECT_KINDS: Tuple[str, ...] = ("cohort", "person")


# ---------------------------------------------------------------------------
# Canonical hashing (design section 10)
# ---------------------------------------------------------------------------

def canonical_hash(value) -> str:
    """SHA-256 hex over canonical JSON: sorted keys, tight separators.

    Never Python hash(): it is randomised per process. Callers pass
    JSON-serialisable values only; dict key order never affects output.
    """
    text = json.dumps(value, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


# ---------------------------------------------------------------------------
# Calendar arithmetic (design section 2): pure functions, no behaviour
# ---------------------------------------------------------------------------

def polling_year_matches(year: int, level: str, cohort: int = 0) -> bool:
    """True when ``year`` is a polling year for ``level``.

    Country votes in years Y mod 4 == 0, state Y mod 4 == 2,
    county Y mod 4 == 1, town Y mod 4 == its stored election_cohort
    (formation-order index mod 4, immutable). Democratic organisation
    boards use their formation cohort the same way.
    """
    if level in LEVEL_STAGGER_MOD:
        return year % 4 == LEVEL_STAGGER_MOD[level]
    if level in ("town", "organisation"):
        return year % 4 == (cohort % 4)
    raise ValueError(f"unknown level for polling stagger: {level!r}")


def next_polling_year(from_year: int, level: str, cohort: int = 0) -> int:
    """First polling year at or after ``from_year`` for ``level``."""
    year = from_year
    while not polling_year_matches(year, level, cohort):
        year += 1
    return year


def scheduled_election_days(year: int) -> Dict[str, int]:
    """Fixed calendar offsets within polling year ``year`` (design §2).

    Filing opens day 1 month 4 (offset 90), closes end of day 30
    month 5 (offset 179), roll snapshot freezes day 1 month 6
    (offset 150, 30 days before polling), polling day 1 month 7
    (offset 180), certification deadline polling + 14 (offset 194),
    term start polling + 15 (offset 195). Start-to-start is 1440 days.
    """
    base = year * DAYS_PER_YEAR
    return {
        "filing_open_day": base + FILING_OPEN_OFFSET,
        "filing_close_day": base + FILING_CLOSE_OFFSET,
        "roll_snapshot_day": base + ROLL_SNAPSHOT_OFFSET,
        "polling_day": base + POLLING_OFFSET,
        "certification_day": base + CERTIFICATION_OFFSET,
        "term_start_day": base + TERM_START_OFFSET,
    }


def early_election_days(trigger_day: int) -> Dict[str, int]:
    """Compressed schedule from early-election trigger day T (§2).

    Filing closes end of T+59, roll snapshot T+60, polling T+90,
    certification T+104, term start T+105. The early term is a full
    1440 days from its start, re-anchoring the cycle.
    """
    return {
        "filing_open_day": trigger_day,
        "filing_close_day": trigger_day + EARLY_FILING_CLOSE_OFFSET,
        "roll_snapshot_day": trigger_day + EARLY_ROLL_SNAPSHOT_OFFSET,
        "polling_day": trigger_day + EARLY_POLLING_OFFSET,
        "certification_day": trigger_day + EARLY_CERTIFICATION_OFFSET,
        "term_start_day": trigger_day + EARLY_TERM_START_OFFSET,
    }


def election_id_for(gov_id: str, polling_day: int) -> str:
    """Election id per design section 10: gov_id + polling_day."""
    return f"{gov_id}:{polling_day}"


def council_seats(level: str, population: float) -> int:
    """Council size band for ``level`` at ``population`` (design §2).

    Frozen at roll snapshot for that election; population change
    during the term does not resize the sitting council. This is a
    sizing record helper only: it allocates no seats to any list.
    """
    if population < 0:
        raise ValueError("council_seats population must be >= 0")
    if level == "town":
        bands = SEAT_BANDS_TOWN
    elif level == "county":
        bands = SEAT_BANDS_COUNTY
    elif level == "state":
        return 101
    elif level == "country":
        return 301
    elif level == "organisation":
        bands = SEAT_BANDS_ORGANISATION
    else:
        raise ValueError(f"unknown level for council seats: {level!r}")
    for ceiling, seats in bands:
        if population < ceiling:
            return seats
    raise ValueError("council_seats band table exhausted")


def franchise_eligible(age_years: int, continuous_residence_days: int,
                       custodial: bool = False,
                       incapacity: bool = False) -> bool:
    """Franchise predicate (design §3): age 18+, 90 days residence.

    Vote is suspended while serving a custodial sentence and restored
    on release; incapacity bars only where a coded court/medical
    incapacity-to-understand-voting state exists. No property, wealth,
    literacy, gender, faith, or occupation bar exists. This predicate
    records eligibility; it runs no election.
    """
    if age_years < FRANCHISE_MIN_AGE:
        return False
    if continuous_residence_days < FRANCHISE_RESIDENCE_DAYS:
        return False
    if custodial or incapacity:
        return False
    return True


# ---------------------------------------------------------------------------
# Records (design section 10, gaps V01-V05, V10, V11, V15, V24, V25, V34)
# ---------------------------------------------------------------------------

@dataclass
class CohortCount:
    """Aggregate count for one cohort. Counts only, never persons."""
    cohort_id: str
    count: int

    def __post_init__(self):
        if self.count < 0:
            raise ValueError("cohort count must be >= 0")


@dataclass
class RegimeHistoryEntry:
    """One append-only regime history entry (design §0).

    History is append-only: entries are never edited or deleted.
    The current kind is always the last entry. ``to_day`` is None
    while the entry is current; a later entry supersedes it by
    position, never by editing it.
    """
    kind: str
    from_day: int
    to_day: Optional[int]
    cause: str
    authorizing_record_id: str

    def __post_init__(self):
        if self.kind not in REGIME_KINDS:
            raise ValueError(f"unknown regime_kind: {self.kind!r}")
        if self.to_day is not None and self.to_day < self.from_day:
            raise ValueError("regime history to_day precedes from_day")


@dataclass
class RegimeRecord:
    """V10: regime-kind property for one government or organisation.

    ``regime_kind`` is set from the formation record and carried in
    append-only ``regime_history``. It is never inferred from a name
    and never assigned by type label. Level never implies regime.
    """
    entity_id: str
    regime_kind: str
    regime_set_day: int
    regime_set_by: str
    regime_history: List[RegimeHistoryEntry] = field(default_factory=list)

    def __post_init__(self):
        if self.regime_kind not in REGIME_KINDS:
            raise ValueError(f"unknown regime_kind: {self.regime_kind!r}")
        if self.regime_set_by not in REGIME_SET_BY:
            raise ValueError(f"unknown regime_set_by: {self.regime_set_by!r}")

    def append_history(self, entry: RegimeHistoryEntry) -> None:
        """Append one history entry. Refuses non-monotonic days."""
        if self.regime_history and entry.from_day < self.regime_history[-1].from_day:
            raise ValueError("regime history from_day moves backwards")
        self.regime_history.append(entry)


@dataclass
class VoterRoll:
    """V01: voter roll for one settlement within one polity.

    Tied to the settlement resident register, derived from population
    cohorts plus the household register, never to faction, family,
    employer, or faith body. One person, one roll entry, one
    constituency; bulk populations are aggregate counts by cohort.
    """
    roll_id: str
    gov_id: str
    settlement_id: str
    constituency_id: str
    eligible_count: int
    eligible_by_cohort: List[CohortCount] = field(default_factory=list)
    updated_day: int = 0

    def __post_init__(self):
        if self.eligible_count < 0:
            raise ValueError("roll eligible_count must be >= 0")
        if sum(c.count for c in self.eligible_by_cohort) != self.eligible_count:
            raise ValueError("roll eligible_by_cohort does not sum to eligible_count")


@dataclass
class VoterRollSnapshot:
    """V01: frozen roll snapshot, 30 days before polling (design §§2-3).

    Eligibility is judged at freeze, except death/departure rules.
    The roll hash is the canonical hash of the frozen roll, so twin
    runs can be compared mechanically.
    """
    election_id: str
    snapshot_day: int
    eligible_count: int
    eligible_by_cohort: List[CohortCount] = field(default_factory=list)
    roll_hash: str = ""

    def __post_init__(self):
        if self.eligible_count < 0:
            raise ValueError("snapshot eligible_count must be >= 0")
        if sum(c.count for c in self.eligible_by_cohort) != self.eligible_count:
            raise ValueError("snapshot cohorts do not sum to eligible_count")

    @staticmethod
    def compute_hash(eligible_by_cohort: List[CohortCount]) -> str:
        """Canonical hash of the frozen roll, sorted by cohort id."""
        rows = sorted(
            ((c.cohort_id, c.count) for c in eligible_by_cohort),
            key=lambda row: row[0],
        )
        return canonical_hash(rows)


@dataclass
class BallotMeasure:
    """V02: ballot measure record. Text is stored by hash only.

    The question text hash follows the ReferendumRecord pattern
    (design §10). Scope is one of council seats, referendum, recall,
    or policy. A measure record moves no policy by itself.
    """
    measure_id: str
    gov_id: str
    scope: str
    question_text_hash: str
    created_day: int = 0

    def __post_init__(self):
        if self.scope not in BALLOT_MEASURE_SCOPES:
            raise ValueError(f"unknown ballot measure scope: {self.scope!r}")

    @staticmethod
    def hash_question(question_text: str) -> str:
        return canonical_hash(question_text)


@dataclass
class Ballot:
    """V02: ballot entity. Counts live on BallotTally, never here.

    No field here links a voter to a choice: the secret ballot is
    inviolable, and auditability covers counts and roll marks only.
    """
    ballot_id: str
    gov_id: str
    election_id: str
    measure_id: str
    day_open: int
    day_close: int
    status: str = "scheduled"

    def __post_init__(self):
        if self.status not in BALLOT_STATUSES:
            raise ValueError(f"unknown ballot status: {self.status!r}")
        if self.day_close < self.day_open:
            raise ValueError("ballot day_close precedes day_open")


@dataclass
class BallotTally:
    """V02: secret-ballot aggregation. Integer counts only, no winner.

    Valid votes, blank, and spoiled are integers. Abstentions equal
    eligible minus cast. There is deliberately NO winner field: winner
    determination is counting machinery, OUT of this phase. Counts
    are test-injected or supplied by a later phase; this record only
    validates their internal consistency. No per-person vote record
    exists anywhere in this module.
    """
    ballot_id: str
    eligible: int
    cast: int
    per_option: Dict[str, int] = field(default_factory=dict)
    blank: int = 0
    spoiled: int = 0

    def __post_init__(self):
        for name, value in list(self.per_option.items()) + [
            ("blank", self.blank), ("spoiled", self.spoiled),
        ]:
            if value < 0:
                raise ValueError(f"tally {name} count must be >= 0")
        if self.cast != sum(self.per_option.values()) + self.blank + self.spoiled:
            raise ValueError("tally cast does not equal options + blank + spoiled")
        if self.cast > self.eligible:
            raise ValueError("tally cast exceeds eligible roll")

    @property
    def abstentions(self) -> int:
        """Eligible minus cast (design §10)."""
        return self.eligible - self.cast

    @property
    def valid(self) -> int:
        """Valid votes: ballots cast minus blank and spoiled (§3)."""
        return self.cast - self.blank - self.spoiled


@dataclass
class CouncilMember:
    """One council seat holder, by id and list order (design §2).

    Members are recorded, never invented: lists start empty, and
    membership formation is a later phase. Seats go down the
    validated list in order; that allocation is counting, OUT here.
    """
    member_id: str
    list_id: str
    list_order: int
    seat_number: Optional[int] = None


@dataclass
class CouncilRecord:
    """V03: council entity as a voting body (record only).

    A council is a deliberative voting body created by a regime
    record, not a preset institution and not the permit-party name
    string. Seats follow the section 2 bands and freeze at snapshot;
    this record stores the frozen seat count and the member table.
    Council votes, sessions, and membership formation behaviour are
    later phases; only their records exist here.
    """
    council_id: str
    gov_id: str
    level: str
    seats: int
    members: List[CouncilMember] = field(default_factory=list)
    speaker_id: Optional[str] = None
    formed_day: int = 0

    def __post_init__(self):
        if self.level not in GOVERNMENT_LEVELS + ("organisation",):
            raise ValueError(f"unknown council level: {self.level!r}")
        if self.seats <= 0:
            raise ValueError("council seats must be > 0")
        member_ids = [m.member_id for m in self.members]
        if len(set(member_ids)) != len(member_ids):
            raise ValueError("council member ids must be unique")
        if len(self.members) > self.seats:
            raise ValueError("council members exceed seats")


@dataclass
class CouncilSession:
    """V03: one council session record. Cadence is record-only here."""
    session_id: str
    council_id: str
    session_day: int
    motion_ids: List[str] = field(default_factory=list)


@dataclass
class MotionQueueEntry:
    """V03: one motion in a council motion queue.

    Motions filed at least 3 days before a session (design §2).
    ``defer()`` is record bookkeeping only: after 3 deferrals the
    motion lapses, recorded as lapsed. It decides nothing.
    """
    motion_id: str
    council_id: str
    motion_type: str
    filed_day: int
    session_day: int
    status: str = "queued"
    deferral_count: int = 0

    def __post_init__(self):
        if self.motion_type not in MOTION_TYPES:
            raise ValueError(f"unknown motion type: {self.motion_type!r}")
        if self.status not in MOTION_STATUSES:
            raise ValueError(f"unknown motion status: {self.status!r}")
        if self.session_day - self.filed_day < MOTION_LEAD_DAYS:
            raise ValueError("motion filed fewer than 3 days before session")

    def defer(self) -> None:
        """Record one deferral; the third lapses the motion (§2)."""
        if self.status == "lapsed":
            raise ValueError("lapsed motion cannot defer again")
        self.deferral_count += 1
        if self.deferral_count >= MOTION_DEFERRAL_LAPSE_COUNT:
            self.status = "lapsed"
        else:
            self.status = "deferred"


@dataclass
class CouncilVoteRecord:
    """V03: one council vote record (design §§2, 10).

    Quorum is derived from record fields alone: more than 50% of
    filled seats casting yes, no, or abstain (design §2). The outcome
    is stored as given, never derived here: ordinary, confidence, and
    constitutional passage rules (decided in design §2) are council-vote
    machinery, OUT of this phase. Design §2 holds that in hereditary,
    appointed, and force_held regimes a council body is advisory only
    and its deliberation is an advice note, never a CouncilVoteRecord;
    that rule is NOT enforced here — this record carries no regime
    field, no constructor checks regime, and the depot-upkeep
    constructor (machinery.py) records CouncilVoteRecords for town
    governments, which default to appointed.
    """
    gov_id: str
    council_id: str
    session_day: int
    motion_id: str
    motion_type: str
    yes: int
    no: int
    abstain: int
    absent: int
    filled_seats: int
    outcome: str

    def __post_init__(self):
        if self.motion_type not in MOTION_TYPES:
            raise ValueError(f"unknown motion type: {self.motion_type!r}")
        if self.outcome not in COUNCIL_VOTE_OUTCOMES:
            raise ValueError(f"unknown council vote outcome: {self.outcome!r}")
        for name, value in [("yes", self.yes), ("no", self.no),
                            ("abstain", self.abstain),
                            ("absent", self.absent)]:
            if value < 0:
                raise ValueError(f"council vote {name} must be >= 0")
        if self.filled_seats <= 0:
            raise ValueError("council vote filled_seats must be > 0")

    @property
    def quorum_met(self) -> bool:
        """Quorum: > 50% of filled seats casting yes, no, or abstain."""
        casting = self.yes + self.no + self.abstain
        return casting * 2 > self.filled_seats


@dataclass
class ElectionEvent:
    """V04: election event record (design §10).

    election_id is gov_id + polling_day. Status is scheduled, early,
    or postponed with a reason record id. Certification is OUT of
    this phase, so no status here means certified.
    """
    election_id: str
    gov_id: str
    level: str
    regime_kind_at_polling: str
    polling_day: int
    term_start_day: int
    seats_contested: int
    status: str = "scheduled"
    postponement_reason_record_id: Optional[str] = None

    def __post_init__(self):
        if self.regime_kind_at_polling not in REGIME_KINDS:
            raise ValueError(
                f"unknown regime_kind_at_polling: {self.regime_kind_at_polling!r}")
        if self.status not in ELECTION_STATUSES:
            raise ValueError(f"unknown election status: {self.status!r}")
        if self.seats_contested < 0:
            raise ValueError("seats_contested must be >= 0")
        if self.election_id != election_id_for(self.gov_id, self.polling_day):
            raise ValueError("election_id must be gov_id + polling_day")


@dataclass
class PollingAccessRecord:
    """V04: polling-access record for one polling place.

    Records station presence, distance, closure, and deferral. It
    computes no turnout penalty: the turnout model is OUT of phase.
    """
    place_id: str
    constituency_id: str
    settlement_id: str
    station_exists: bool
    distance_km: Optional[float] = None
    closed: bool = False
    closure_reason: Optional[str] = None
    deferred: bool = False
    deferral_reason: Optional[str] = None

    def __post_init__(self):
        if self.distance_km is not None and self.distance_km < 0:
            raise ValueError("polling distance must be >= 0")


@dataclass
class TermRecord:
    """V05: office term system record (design §§2, 10).

    Council terms are 4 years, 1440 days, co-terminous for all seats;
    the head is co-terminous with the council that chose them, with
    no separate executive term. Term expiry without an election is
    holdover (design §12): the incumbent stays, logged as holdover,
    and no vacancy crash occurs. Holdover is a status, not an
    extended end day, so term length stays exactly 1440 days.
    """
    gov_id: str
    council_id: str
    term_number: int
    term_start_day: int
    term_end_day: int
    members: List[CouncilMember] = field(default_factory=list)
    head_id: Optional[str] = None
    coalition_list_ids: List[str] = field(default_factory=list)
    confidence_votes: List[str] = field(default_factory=list)
    how_seated: str = "legacy"
    status: str = "active"

    def __post_init__(self):
        if self.term_end_day - self.term_start_day != COUNCIL_TERM_DAYS:
            raise ValueError("council term length must be exactly 1440 days")
        if self.how_seated not in TERM_HOW_SEATED:
            raise ValueError(f"unknown how_seated: {self.how_seated!r}")
        if self.status not in TERM_STATUSES:
            raise ValueError(f"unknown term status: {self.status!r}")


@dataclass
class HeadTenure:
    """V05: head term-limit counts. Counts only, never enforced here.

    A head serves at most 2 consecutive council terms (2880 days),
    then 1 full term (1440 days) out before eligibility returns. A
    successor serving more than 720 days of a term counts that term
    toward the limit; 720 days or fewer does not. Limit enforcement
    is removal/succession machinery, OUT of this phase.
    """
    head_id: str
    gov_id: str
    consecutive_terms: int = 0
    days_as_head_in_term: int = 0
    term_out_until_day: Optional[int] = None

    def __post_init__(self):
        if self.consecutive_terms < 0 or self.days_as_head_in_term < 0:
            raise ValueError("head tenure counts must be >= 0")

    @property
    def counts_toward_limit(self) -> bool:
        """Successor serving > 720 days counts the term (§2)."""
        return self.days_as_head_in_term > HEAD_TERM_COUNT_THRESHOLD_DAYS


@dataclass
class AppointerRecord:
    """V11: appointer and parent pointer for one appointive entity.

    Code has no parent/appointer pointer today, so appointive
    removal cannot run until this record exists. ``charter_term_fixed``
    records whether the entity charter fixes a term: with a fixed
    term the appointer removes mid-term only for cause, otherwise
    at will. Removal itself is OUT of this phase.
    """
    entity_id: str
    appointer_id: Optional[str]
    parent_id: Optional[str]
    appointment_day: int = 0
    charter_term_fixed: bool = False


@dataclass
class RegencyRecord:
    """V15: regency record for hereditary incapacity (design §8).

    The heir presumptive (highest-relationship member) acts as
    regent, exercising powers WITHOUT taking the office, logged as
    regency, until death or departure triggers succession.
    Incapacity never vacates a hereditary office by itself.
    """
    gov_id: str
    regent_id: str
    heir_presumptive_id: str
    start_day: int
    end_day: Optional[int] = None
    reason: str = "incapacity"

    def __post_init__(self):
        if self.end_day is not None and self.end_day < self.start_day:
            raise ValueError("regency end_day precedes start_day")


@dataclass
class ResidencyRecord:
    """V24: residency-duration tracking for one subject.

    Populations are cohorts, so the subject is usually a cohort
    aggregate; ``person`` applies only where named individuals exist.
    Continuous residence drives the 90-day franchise rule, the
    180-day local candidacy bar, and the 365-day head candidacy bar.
    """
    subject_id: str
    subject_kind: str
    polity_id: str
    settlement_id: str
    continuous_residence_days: int
    residence_start_day: int
    last_move_day: Optional[int] = None
    absence_days: int = 0

    def __post_init__(self):
        if self.subject_kind not in SUBJECT_KINDS:
            raise ValueError(f"unknown residency subject kind: {self.subject_kind!r}")
        if self.continuous_residence_days < 0 or self.absence_days < 0:
            raise ValueError("residency day counts must be >= 0")


@dataclass
class AgeCohortFranchise:
    """V25: age-cohort-to-franchise link for one cohort.

    Age cohorts exist demographically but are not linked to any
    franchise computation until this record. A cohort counts as
    franchise-age only when its whole band is 18 or older: bands
    straddling 18 must be split by the caller before use, never
    silently counted as adult.
    """
    cohort_id: str
    age_min: int
    age_max: int
    population: int

    def __post_init__(self):
        if self.age_min < 0 or self.age_max < self.age_min:
            raise ValueError("invalid cohort age band")
        if self.population < 0:
            raise ValueError("cohort population must be >= 0")

    @property
    def franchise_population(self) -> int:
        """Population of this cohort that counts toward the roll."""
        return self.population if self.age_min >= FRANCHISE_MIN_AGE else 0


def franchise_population_total(links: List[AgeCohortFranchise]) -> int:
    """Total franchise-age population across cohort links."""
    return sum(link.franchise_population for link in links)


@dataclass
class ConstituencyNode:
    """V34: one node of the electoral-aggregation tree.

    The electoral jurisdiction tree runs town -> county -> state ->
    country. Permit routing routes facilities, not voters; this tree
    is the aggregation layer for rolls. Counts aggregate upward by
    summation; no apportionment happens here.
    """
    node_id: str
    level: str
    parent_id: Optional[str] = None
    child_ids: List[str] = field(default_factory=list)
    eligible_count: int = 0

    def __post_init__(self):
        if self.level not in GOVERNMENT_LEVELS + ("organisation",):
            raise ValueError(f"unknown constituency level: {self.level!r}")
        if self.eligible_count < 0:
            raise ValueError("constituency eligible_count must be >= 0")


def aggregate_roll(nodes: Dict[str, ConstituencyNode], node_id: str) -> int:
    """Roll total for a subtree: the node's count plus descendants'."""
    seen = set()
    total = 0
    stack = [node_id]
    while stack:
        current = stack.pop()
        if current in seen:
            raise ValueError("constituency tree contains a cycle")
        seen.add(current)
        node = nodes.get(current)
        if node is None:
            raise ValueError(f"constituency node missing: {current!r}")
        total += node.eligible_count
        stack.extend(node.child_ids)
    return total


def validate_constituency_tree(nodes: Dict[str, ConstituencyNode]) -> None:
    """Refuse parent/child mismatches and missing parents."""
    for node in nodes.values():
        if node.parent_id is not None and node.parent_id not in nodes:
            raise ValueError(f"constituency parent missing: {node.parent_id!r}")
        for child_id in node.child_ids:
            child = nodes.get(child_id)
            if child is None:
                raise ValueError(f"constituency child missing: {child_id!r}")
            if child.parent_id != node.node_id:
                raise ValueError("constituency child parent mismatch")


# ---------------------------------------------------------------------------
# Container owned by GovernmentsWorld (design section 12)
# ---------------------------------------------------------------------------

class VotingRecords:
    """Pure-records state owned by GovernmentsWorld.

    Mirrors how bargaining state already lives on GovernmentsWorld
    (policy_changes, packages, bargaining_log, gov_events): new lists
    ride the single-pickle checkpoint graph the same way. No method
    here runs an election, counts a vote, seats a holder, or moves a
    policy. ``add_*`` methods refuse duplicate ids; that is record
    integrity, not behaviour.
    """

    def __init__(self):
        self.regimes: Dict[str, RegimeRecord] = {}
        self.rolls: Dict[str, VoterRoll] = {}
        self.roll_snapshots: Dict[str, VoterRollSnapshot] = {}
        self.measures: Dict[str, BallotMeasure] = {}
        self.ballots: Dict[str, Ballot] = {}
        self.tallies: Dict[str, BallotTally] = {}
        self.councils: Dict[str, CouncilRecord] = {}
        self.sessions: Dict[str, CouncilSession] = {}
        self.motions: Dict[str, MotionQueueEntry] = {}
        self.council_votes: Dict[str, CouncilVoteRecord] = {}
        self.elections: Dict[str, ElectionEvent] = {}
        self.polling_access: Dict[str, PollingAccessRecord] = {}
        self.terms: Dict[str, TermRecord] = {}
        self.tenures: Dict[str, HeadTenure] = {}
        self.appointers: Dict[str, AppointerRecord] = {}
        self.regencies: Dict[str, RegencyRecord] = {}
        self.residencies: Dict[str, ResidencyRecord] = {}
        self.franchise_links: Dict[str, AgeCohortFranchise] = {}
        self.constituencies: Dict[str, ConstituencyNode] = {}

    @staticmethod
    def _add(store: Dict[str, object], key: str, value: object) -> None:
        if key in store:
            raise ValueError(f"duplicate voting record id: {key!r}")
        store[key] = value

    def add_regime(self, record: RegimeRecord) -> None:
        self._add(self.regimes, record.entity_id, record)

    def add_roll(self, roll: VoterRoll) -> None:
        self._add(self.rolls, roll.roll_id, roll)

    def add_roll_snapshot(self, snapshot: VoterRollSnapshot) -> None:
        self._add(self.roll_snapshots, snapshot.election_id, snapshot)

    def add_measure(self, measure: BallotMeasure) -> None:
        self._add(self.measures, measure.measure_id, measure)

    def add_ballot(self, ballot: Ballot) -> None:
        self._add(self.ballots, ballot.ballot_id, ballot)

    def add_tally(self, tally: BallotTally) -> None:
        self._add(self.tallies, tally.ballot_id, tally)

    def add_council(self, council: CouncilRecord) -> None:
        self._add(self.councils, council.council_id, council)

    def add_session(self, session: CouncilSession) -> None:
        self._add(self.sessions, session.session_id, session)

    def add_motion(self, motion: MotionQueueEntry) -> None:
        self._add(self.motions, motion.motion_id, motion)

    def add_council_vote(self, vote_id: str, vote: CouncilVoteRecord) -> None:
        self._add(self.council_votes, vote_id, vote)

    def add_election(self, election: ElectionEvent) -> None:
        self._add(self.elections, election.election_id, election)

    def add_polling_access(self, record: PollingAccessRecord) -> None:
        self._add(self.polling_access, record.place_id, record)

    def add_term(self, term: TermRecord) -> None:
        key = f"{term.gov_id}:{term.term_number}"
        self._add(self.terms, key, term)

    def add_tenure(self, tenure: HeadTenure) -> None:
        key = f"{tenure.gov_id}:{tenure.head_id}"
        self._add(self.tenures, key, tenure)

    def add_appointer(self, record: AppointerRecord) -> None:
        self._add(self.appointers, record.entity_id, record)

    def add_regency(self, regency: RegencyRecord) -> None:
        key = f"{regency.gov_id}:{regency.regent_id}:{regency.start_day}"
        self._add(self.regencies, key, regency)

    def add_residency(self, record: ResidencyRecord) -> None:
        key = f"{record.polity_id}:{record.subject_id}"
        self._add(self.residencies, key, record)

    def add_franchise_link(self, link: AgeCohortFranchise) -> None:
        self._add(self.franchise_links, link.cohort_id, link)

    def add_constituency(self, node: ConstituencyNode) -> None:
        self._add(self.constituencies, node.node_id, node)


def attached_records(world) -> Optional[VotingRecords]:
    """Voting records for a GovernmentsWorld, or None if pre-vote.

    Pre-vote checkpoints lack the ``voting`` attribute entirely;
    readers must use this helper (or an equivalent getattr fallback)
    instead of touching ``world.voting`` directly.
    """
    records = getattr(world, "voting", None)
    if records is not None and not isinstance(records, VotingRecords):
        raise ValueError("world.voting is not a VotingRecords object")
    return records
