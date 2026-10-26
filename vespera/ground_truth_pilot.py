"""Ground-truth pilot Phase 0: shared machinery for the USA, Canada, and
Australia standalone pilots (spec: vespera-ground-truth-pilot-specs.md §7).

Phase 0 is LIBRARY CODE, not a layer. It provides the profile schema, the
2010 overlay application interface, the shadow-ledger base, the
county-function audit, the coastal-flag store, and the shared
Run_Summary sections. It contains NO country calibration data and NO
running world: every calibration value is a named CALIB placeholder
(spec §8), and every computation below takes its quantities as
arguments. A Phase 1 pilot wrapper imports this module; it never edits
it, and no Phase 1 builder may fill a CALIB placeholder from memory or
a search snippet — placeholders are filled only from the research
committee's source library (vespera-ground-truth-sources.md).

SHADOW DISCIPLINE (spec §1.2)
-----------------------------
Healthcare bills, tax legs, welfare entitlements, award-floor and
superannuation accruals, and intergovernmental transfers are computed
in pilot-layer ledgers from backbone-measured quantities. Backbone
collection, payment, and cash are NEVER touched by this module: it
reads no world object, writes no world object, and holds no backbone
reference. Every shadow figure rendered by this module is labelled
"shadow" and must never be summed with a backbone total. A shadow
ledger balances (billed = payer shares summed; legs summed = shadow
total) to $0.00 within floating-point rounding; a gap is reported,
never hidden.

NO PRESET LISTS
---------------
No faction, culture, or business type is seeded here. The county
shapes below are FUNCTION SETS (which tier functions a profile treats
as live at the county layer), not entity lists. Outlet formation is
an outcome gate (a form label check), never a spawned outlet.

NO INNER HOOK IS WIRED IN BY THIS MODULE
-----------------------------------------
Phase 0 applies the 2010 overlay to DATA (profiles, ledgers, audit
records), not to a live world. Applying "academia start stage 4" to a
live ConstructionWorld needs the inner hook proposed in
HOOK_PROPOSAL below; Phase 0 proposes it and stops there, per spec
§1.3. A builder that silently edits a backbone module has failed the
build, even if its figures look right.

Determinism: insertion order only. No Python set of strings anywhere
in this module (shapes and placeholder lists are tuples), no hash()
draws, no randomness. math.fsum is used for money sums so a shadow
identity gap is a real gap, not a summation artefact.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Mapping, Optional, Sequence, Tuple

# ---------------------------------------------------------------------------
# CALIB placeholders (spec §8, authoritative list: 43, not the brief's 42)
# ---------------------------------------------------------------------------

CALIB_BY_DOMAIN: Dict[str, Tuple[str, ...]] = {
    "demographics": (
        "CALIB:US-cohort-mix",
        "CALIB:CA-cohort-mix",
        "CALIB:AU-cohort-mix",
    ),
    "sector_resource": (
        "CALIB:US-sector-shares",
        "CALIB:CA-sector-shares",
        "CALIB:AU-sector-shares",
        "CALIB:US-resource-weights",
        "CALIB:CA-resource-weights",
        "CALIB:AU-resource-weights",
    ),
    "energy": (
        "CALIB:US-energy-mix",
        "CALIB:CA-energy-mix",
        "CALIB:AU-energy-mix",
    ),
    "money_banking": (
        "CALIB:US-deposit-cap",
        "CALIB:CA-deposit-cap",
        "CALIB:AU-deposit-cap",
        "CALIB:US-cb-mandate",
        "CALIB:CA-cb-mandate",
        "CALIB:AU-cb-mandate",
    ),
    "tax_legs": (
        "CALIB:US-tax-legs",
        "CALIB:CA-tax-legs",
        "CALIB:AU-tax-legs",
    ),
    "healthcare": (
        "CALIB:US-payer-shares",
        "CALIB:CA-payer-shares",
        "CALIB:AU-payer-shares",
        "CALIB:US-cost-sharing",
        "CALIB:CA-non-core-private-share",
        "CALIB:AU-gap-share",
    ),
    "welfare": (
        "CALIB:US-welfare",
        "CALIB:CA-welfare",
        "CALIB:AU-welfare",
        "CALIB:AU-super-accrual",
    ),
    "education": (
        "CALIB:US-school-funding",
        "CALIB:CA-school-funding",
        "CALIB:AU-school-funding",
    ),
    "labour": (
        "CALIB:AU-award-floor",
        "CALIB:CA-policing-form",
    ),
    "telecom": (
        "CALIB:telecom-rebase-formula",
        "CALIB:US-connected-share",
        "CALIB:CA-connected-share",
        "CALIB:AU-connected-share",
    ),
    "transfers": (
        "CALIB:US-grant-form",
        "CALIB:CA-equalisation-form",
        "CALIB:AU-GST-redistribution-form",
    ),
}

CALIB_PLACEHOLDERS: Tuple[str, ...] = tuple(
    name for domain in CALIB_BY_DOMAIN.values() for name in domain
)


def unfilled_calib() -> Tuple[str, ...]:
    """Phase 0 fills NO placeholder. Phase 1 fills from the library only.

    Returns all 43 placeholder names. A Phase 1 builder that reports a
    filled value must cite the library section, publisher, URL, and
    vintage for it; anything else is an unverified figure.
    """
    return CALIB_PLACEHOLDERS


# ---------------------------------------------------------------------------
# Country profile schema (spec §2.2)
# ---------------------------------------------------------------------------

COUNTRY_CODES: Tuple[str, str, str] = ("USA", "CAN", "AUS")

# County-layer function shapes, as configuration (spec §2.2). These are
# function sets, not entity lists: "live" means the pilot-layer audit
# treats activity in that function at the county layer as permitted.
# "property_tax" is the US county levy; "rates" is the Australian
# local-council levy. They are distinct labels on purpose: conflating
# them would silently give Australia a US county.
COUNTY_SHAPES: Dict[str, Tuple[str, ...]] = {
    # USA: strong county — every county-layer function live.
    "strong": (
        "property_tax",
        "courts",
        "jails",
        "police",
        "roads",
        "water",
        "waste",
        "transit",
        "libraries",
        "community_services",
    ),
    # Canada: regional-services shell only. County courts, jails, and
    # police are DISABLED at this layer in the profile.
    "thin_shell": ("water", "waste", "transit"),
    # Australia: local-council functions only. County courts, jails,
    # and police are DISABLED at this layer in the profile.
    "local_only": ("rates", "waste", "roads", "libraries", "community_services"),
}

# Pilot convention (spec §2.1, flagged as chosen, not a real-world
# figure and not a CALIB placeholder): three towns mirroring the
# Valdris 12,000 / 9,000 / 6,000 split for comparability, total 27,000.
TOWN_ROLE_POPULATIONS: Dict[str, float] = {
    "capital": 12000.0,
    "coastal": 9000.0,
    "agricultural": 6000.0,
}


@dataclass(frozen=True)
class CountryProfile:
    """A pilot's structural profile. Configuration, not calibration.

    country_code: one of COUNTRY_CODES (role label only; final display
        names are generated at build time by the existing town-naming
        path — no real place names are fixed here, spec §2.1).
    county_shape: one of COUNTY_SHAPES keys.
    towns: role labels in run order, e.g. ("capital", "coastal",
        "agricultural"). coastal_town: the role label flagged coastal
        (spec §2.1); it must be one of towns.
    calib_refs: placeholder names this profile's Phase 1 pilot needs,
        each drawn from CALIB_PLACEHOLDERS. Phase 0 does not fill them.
    """

    country_code: str
    county_shape: str
    towns: Tuple[str, ...]
    coastal_town: str
    calib_refs: Tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if self.country_code not in COUNTRY_CODES:
            raise ValueError(f"unknown country_code: {self.country_code!r}")
        if self.county_shape not in COUNTY_SHAPES:
            raise ValueError(f"unknown county_shape: {self.county_shape!r}")
        if not self.towns:
            raise ValueError("towns must not be empty")
        if self.coastal_town not in self.towns:
            raise ValueError(
                f"coastal_town {self.coastal_town!r} not in towns {self.towns!r}"
            )
        for ref in self.calib_refs:
            if ref not in CALIB_PLACEHOLDERS:
                raise ValueError(f"calib_ref {ref!r} is not a spec §8 placeholder")

    @property
    def live_county_functions(self) -> Tuple[str, ...]:
        return COUNTY_SHAPES[self.county_shape]

    def county_function_live(self, function: str) -> bool:
        return function in COUNTY_SHAPES[self.county_shape]


# ---------------------------------------------------------------------------
# Shadow ledger base (spec §1.2, §4)
# ---------------------------------------------------------------------------

_SHADOW_LABEL = "shadow — never summed with backbone totals"


def validate_shares(shares: Mapping[str, float]) -> None:
    """Shares must be non-negative and sum to 1.0 within 1e-9.

    Raises ValueError otherwise. A payer/tax share set that does not
    sum to 1.0 is a broken identity, not a rounding note.
    """
    if not shares:
        raise ValueError("shares must not be empty")
    for name, share in shares.items():
        if share < 0.0:
            raise ValueError(f"share {name!r} is negative: {share}")
    total = math.fsum(shares.values())
    if abs(total - 1.0) > 1e-9:
        raise ValueError(f"shares sum to {total}, not 1.0")


def route_payer_bill(bill: float, shares: Mapping[str, float]) -> Tuple[Dict[str, float], float]:
    """Route one treatment bill across payers (spec §4.2, row N6).

    bill: the engine's hospital-fee basis for the treatment (a
        backbone-measured quantity, passed in — never read here).
    shares: payer shares, supplied by Phase 1 from a filled CALIB
        placeholder (e.g. CALIB:US-payer-shares). Phase 0 never
        invents them.
    Returns (amounts in input order, gap = bill - fsum(amounts)).
    No payer ever pays backbone cash in a pilot; this is a shadow
    routing only. The gap is reported by the ledger, not hidden.
    """
    validate_shares(shares)
    amounts = {name: bill * share for name, share in shares.items()}
    return amounts, bill - math.fsum(amounts.values())


def compute_tax_leg_amounts(shadow_total: float, shares: Mapping[str, float]) -> Tuple[Dict[str, float], float]:
    """Compute shadow tax-leg amounts from shares of a shadow total
    (spec §4.3). The backbone's flat 21% corporate + graduated
    personal collection and 5/3/2/1 split continue to be the only
    actual collection; these legs are never added to backbone revenue
    and every figure carries the label "computed off pre-N1 revenue"
    until the arrears pipeline (row N1) lands.
    """
    validate_shares(shares)
    amounts = {name: shadow_total * share for name, share in shares.items()}
    return amounts, shadow_total - math.fsum(amounts.values())


def tax_leg_shares(leg_amounts: Mapping[str, float]) -> Dict[str, float]:
    """Shares of a shadow total from leg amounts (the reverse reading
    of compute_tax_leg_amounts). Total 0.0 yields all-zero shares."""
    total = math.fsum(leg_amounts.values())
    if total == 0.0:
        return {name: 0.0 for name in leg_amounts}
    return {name: amount / total for name, amount in leg_amounts.items()}


def entitlement_amount(average_wage: float, replacement_rate: float, cap: Optional[float]) -> float:
    """Earnings-linked entitlement shadow (spec §4.5).

    replacement_rate and cap are CALIB inputs supplied by Phase 1
    (e.g. CALIB:US-welfare, CALIB:CA-welfare, CALIB:AU-welfare).
    The gap between this shadow entitlement and the engine's flat
    amount actually paid ($0.80/day UI, $1.00/day pension) is the
    finding; the pilot never adjusts the flat rate to close it.
    """
    amount = replacement_rate * average_wage
    return min(amount, cap) if cap is not None else amount


def award_floor_binding(base_band_wage: float, award_floor: float) -> Tuple[bool, float]:
    """Award-floor binding shadow, Australia only (spec §4.5).

    Returns (binds, gap = award_floor - base_band_wage). The pilot
    reports binding counts; it does NOT impose the floor on backbone
    wages (that would be a wage-backbone change, not a wrapper change).
    award_floor is a CALIB input (CALIB:AU-award-floor).
    """
    return award_floor > base_band_wage, award_floor - base_band_wage


def superannuation_accrual(wage_bill: float, accrual_rate: float) -> Tuple[float, float]:
    """Superannuation shadow, Australia only (spec §4.5, adopted form).

    Returns (entitlement_increment, fund_balance_increment), both
    equal to wage_bill * accrual_rate: the adopted pilot form is
    entitlement + fund-balance series, NOT a separate accrual stock
    (that is a post-pilot decision; the entitlement-vs-fund-assets
    divergence series is the evidence that will inform it).
    accrual_rate is a CALIB input (CALIB:AU-super-accrual).
    """
    increment = wage_bill * accrual_rate
    return increment, increment


def compute_transfer(base_amount: float, share: float) -> float:
    """Intergovernmental transfer shadow, shape only (spec §2.2).

    share and the receiving tier/condition come from a filled CALIB
    transfer form (CALIB:US-grant-form, CALIB:CA-equalisation-form,
    CALIB:AU-GST-redistribution-form). Computed off pre-N1 revenue;
    no federalism conclusion may be drawn from absolute totals, only
    from the mechanism's shape (who receives, on what condition).
    """
    if share < 0.0 or share > 1.0:
        raise ValueError(f"transfer share out of [0, 1]: {share}")
    return base_amount * share


@dataclass
class ShadowEntry:
    """One shadow-ledger entry. billed_total is None for entries that
    are not a billed split (e.g. an entitlement or accrual series)."""

    kind: str  # payer | tax | welfare | award | super | transfer
    town: str
    day: int
    amounts: Dict[str, float]
    billed_total: Optional[float] = None
    basis: str = ""  # backbone-measured quantity this entry was computed from


class ShadowLedger:
    """Balance-checked shadow ledger. Holds pilot-layer figures only."""

    def __init__(self) -> None:
        self.entries: List[ShadowEntry] = []

    def add(self, entry: ShadowEntry) -> None:
        self.entries.append(entry)

    def balance_gaps(self) -> List[Tuple[int, str, float]]:
        """(entry_index, kind, gap) for every billed entry whose
        amounts do not sum to its billed total within 1e-6."""
        gaps = []
        for i, entry in enumerate(self.entries):
            if entry.billed_total is None:
                continue
            gap = entry.billed_total - math.fsum(entry.amounts.values())
            if abs(gap) > 1e-6:
                gaps.append((i, entry.kind, gap))
        return gaps

    def totals_by_kind(self) -> Dict[str, float]:
        totals: Dict[str, float] = {}
        for entry in self.entries:
            totals[entry.kind] = totals.get(entry.kind, 0.0) + math.fsum(entry.amounts.values())
        return totals

    def render(self) -> str:
        lines = [f"## Shadow ledgers ({_SHADOW_LABEL})", ""]
        lines.append("| kind | town | day | amounts (shadow) | billed total (shadow) | basis |")
        lines.append("|---|---|---|---|---|---|")
        for entry in self.entries:
            amounts = ", ".join(f"{k}={v:.2f}" for k, v in entry.amounts.items())
            billed = f"{entry.billed_total:.2f}" if entry.billed_total is not None else "—"
            lines.append(
                f"| {entry.kind} | {entry.town} | {entry.day} | {amounts} | {billed} | {entry.basis} |"
            )
        gaps = self.balance_gaps()
        lines.append("")
        lines.append(f"Shadow balance gaps: {len(gaps)} (must be 0 for a passing pilot)")
        for i, kind, gap in gaps:
            lines.append(f"- entry {i} ({kind}): gap {gap:.2f}")
        return "\n".join(lines)


# ---------------------------------------------------------------------------
# County-function audit (spec §4.1)
# ---------------------------------------------------------------------------


@dataclass
class CountyActivity:
    day: int
    town: str
    function: str
    value: float
    note: str = ""


class CountyAudit:
    """Compares county-layer activity against a profile and records
    every divergence as a must-not-exhibit finding (spec §4.1).

    A US (strong) pilot with zero divergences is unremarkable. A
    Canadian or Australian pilot with divergences has a finding, not
    a pass — divergences are listed, not averaged away.
    """

    def __init__(self, profile: CountryProfile) -> None:
        self.profile = profile
        self.activities: List[CountyActivity] = []

    def record(self, activity: CountyActivity) -> None:
        self.activities.append(activity)

    def divergences(self) -> List[CountyActivity]:
        return [
            a for a in self.activities
            if not self.profile.county_function_live(a.function)
        ]

    def summary(self) -> Tuple[int, float, Dict[str, float]]:
        """(divergence count, divergence total value, value by function
        in first-seen order)."""
        divs = self.divergences()
        by_function: Dict[str, float] = {}
        for a in divs:
            by_function[a.function] = by_function.get(a.function, 0.0) + a.value
        return len(divs), math.fsum(a.value for a in divs), by_function

    def render(self) -> str:
        count, total, by_function = self.summary()
        lines = [
            "## County-function audit",
            "",
            f"Profile county shape: {self.profile.county_shape}",
            f"Live county functions: {', '.join(self.profile.live_county_functions)}",
            f"Divergences: {count} (count + value, listed not averaged)",
            f"Divergence total value: {total:.2f}",
            "",
        ]
        for a in self.divergences():
            lines.append(f"- day {a.day} {a.town} {a.function} value {a.value:.2f} {a.note}")
        if by_function:
            lines.append("")
            lines.append("Divergence value by function:")
            for function, value in by_function.items():
                lines.append(f"- {function}: {value:.2f}")
        return "\n".join(lines)


# ---------------------------------------------------------------------------
# Coastal-flag store (spec §2.1, §5 seam)
# ---------------------------------------------------------------------------


class CoastalFlags:
    """Profile attributes only. A coastal flag is NOT a port, NOT a
    fleet, and NOT an engine geography attribute: no port forms in a
    standalone pilot (row 9.5 ABSENT — the coast condition does not
    exist yet), and no pilot may claim a port, a fleet, or sea trade
    from this flag. The flag exists so the later coast-condition
    build has a stated attachment point to read.
    """

    def __init__(self) -> None:
        self._flags: Dict[str, bool] = {}

    def set_coastal(self, town: str, coastal: bool = True) -> None:
        self._flags[town] = coastal

    def is_coastal(self, town: str) -> bool:
        return self._flags.get(town, False)

    def towns(self) -> List[str]:
        return list(self._flags.keys())

    def render(self) -> str:
        lines = ["## Coastal flags (profile attributes only — no port forms)", ""]
        for town, coastal in self._flags.items():
            lines.append(f"- {town}: coastal={coastal}")
        return "\n".join(lines)


# ---------------------------------------------------------------------------
# 2010 overlay (spec §3)
# ---------------------------------------------------------------------------

OVERLAY_ACADEMIA_START_STAGE = 4

# Audited readers of academia stage, from code (not from memory).
# Two DIFFERENT states share the name "academia stage" and must not be
# conflated:
#  * ConstructionWorld.academia_stage (cw.academia_stage) — the stage
#    the communication telecom gate reads. This is the overlay target.
#  * EmergentGenerationWorld AcademiaState.stage — a separate state
#    (tutoring -> school -> college -> university) with its own
#    thresholds. Starting cw stage does NOT start emergent academia.
ACADEMIA_STAGE_READERS: Tuple[Dict[str, str], ...] = (
    {
        "file": "vespera/communication.py",
        "line": "223",
        "reader": "broadband_internet prerequisite",
        "effect": "Unlocks only when cw.academia_stage >= 3 AND >= 1 telecom node "
                  "operating; on unlock, capacity_multiplier *= 1.20 and "
                  "operating node companies' capacity *= 1.20.",
        "category": "gate",
    },
    {
        "file": "vespera/communication.py",
        "line": "226",
        "reader": "recycling_efficiency prerequisite",
        "effect": "Unlocks only when cw.academia_stage >= 3 AND >= 1 waste hauler "
                  "operating; on unlock, 5% of town disposal is recovered "
                  "as lumber/metal stock.",
        "category": "gate",
    },
    {
        "file": "vespera/construction.py",
        "line": "2403-2448 (_advance_academia)",
        "reader": "academia stage progression",
        "effect": "Stage 0 -> 1 on enterprise/workforce/capital thresholds; "
                  "stages 1-3 -> next on stage age (+ skilled demand for "
                  "college, + research problems for university) via a "
                  "permit/site. Stage 4 is TERMINAL: no advance branch "
                  "runs at stage 4, so starting at 4 skips the "
                  "tutoring/school/college timeline entries entirely — "
                  "reported as an overlay consequence, not hidden.",
        "category": "progression",
    },
    {
        "file": "vespera/construction.py",
        "line": "2254-2259 (site completion)",
        "reader": "academia site completion",
        "effect": "Sets cw.academia_stage = site.academia_stage and, for a "
                  "stage-4 site, creates the university (departments "
                  "from current research problems, or General Studies "
                  "if none). Starting at stage 4 WITHOUT a completed "
                  "stage-4 site therefore leaves academia_students, "
                  "academia_faculty, academia_town, and the university "
                  "id unset — the hook proposal below must initialise "
                  "them, or graduates would be computed from defaults.",
        "category": "progression",
    },
    {
        "file": "vespera/construction.py",
        "line": "2449- ( _graduates_and_research)",
        "reader": "graduates and research",
        "effect": "Runs ONLY at stage 4: graduates = max(5.0, "
                  "academia_students / 30.0), placed against skilled "
                  "demand. At stage 4 with default (unset) students, "
                  "this yields 5.0 graduates from nothing — the reason "
                  "a bare setattr to 4 is NOT a safe overlay.",
        "category": "progression",
    },
    {
        "file": "vespera/construction.py",
        "line": "1662, 1863, 1888-1889 (site formation)",
        "reader": "academia site parameters",
        "effect": "Site kind/duration keyed by the site's academia_stage "
                  "parameter (durations {2: 4, 3: 6, 4: 8} days); these "
                  "read a site parameter, not the world stage, and are "
                  "unaffected by the overlay start stage except through "
                  "sites actually formed.",
        "category": "site-parameter",
    },
    {
        "file": "vespera/construction.py",
        "line": "2635 (validate)",
        "reader": "validate check string",
        "effect": "Reporting only: 'academia stage: N' in the check list.",
        "category": "reporting",
    },
    {
        "file": "vespera/wiring.py",
        "line": "385 (snapshot)",
        "reader": "wiring snapshot",
        "effect": "Reporting only: float(cw.academia_stage) in a snapshot.",
        "category": "reporting",
    },
    {
        "file": "vespera/emergent_generation.py",
        "line": "663-741 (AcademiaState, advance_academia)",
        "reader": "emergent academia state (SEPARATE STATE)",
        "effect": "Own stage 0-4 progression (tutoring groups -> school -> "
                  "college -> university) with its own thresholds and "
                  "its own graduates/research at stage 4. The "
                  "communication gate does NOT read this state. "
                  "Starting cw stage does not start emergent academia, "
                  "and vice versa — a pilot report must say which "
                  "academia it means.",
        "category": "separate-state",
    },
)

# 1995 telecom formation signal, from communication.py _telecom_demand:
# population * 0.01 + enterprises * 2.0. Retained as the control series
# in the vault so any re-basing is auditable, not hidden (spec §3).
BASELINE_1995_TELECOM_SIGNAL = "population * 0.01 + enterprises * 2.0"

# Outlet forms the overlay enables as FORMATION OUTCOMES (spec §3).
# This is a form-label gate, never a preset outlet: an outlet still
# forms only through the engine's own formation path. Audience choice
# (row 11.2) and closure on audience loss (row 11.3) remain ABSENT.
ONLINE_SOCIAL_OUTLET_FORMS: Tuple[str, str] = ("online", "social")


@dataclass
class Overlay2010:
    """The 2010 overlay, as data. 1995 engine + 2010 overlay (spec
    §3.2): every difference from the 1995 baseline is attributable to
    the overlay — one change, one diff.

    academia_start_stage: 4, the top of the existing tree (spec-fixed,
        NOT a CALIB placeholder). Beyond-stage-4 adoption is NOT
        represented — a stated limit, not a silent one.
    telecom_rebase_formula: the CALIB placeholder name for the formula
        re-basing the 1995 signal to 2010 broadband connected share.
        Until Phase 1 fills it from the library, telecom_rebase()
        returns the baseline un-re-based and says so.
    outlet_formation_enabled: online/social outlet formation enabled
        as an outcome gate (see outlet_formation_outcome()).
    """

    academia_start_stage: int = OVERLAY_ACADEMIA_START_STAGE
    telecom_rebase_formula: str = "CALIB:telecom-rebase-formula"
    outlet_formation_enabled: bool = True

    def audit_readers(self) -> Tuple[Dict[str, str], ...]:
        """Every audited academia_stage reader (spec §1.3 condition)."""
        return ACADEMIA_STAGE_READERS

    def start_stage_effects(self) -> List[str]:
        """What starting cw academia at stage 4 does, per reader."""
        return [
            "communication broadband_internet prerequisite: stage "
            "condition satisfied on stage alone (still needs >= 1 "
            "operating telecom node).",
            "communication recycling_efficiency prerequisite: stage "
            "condition satisfied on stage alone (still needs >= 1 "
            "operating waste hauler).",
            "construction stage progression: terminal at stage 4 — "
            "tutoring/school/college timeline entries are skipped.",
            "construction graduates/research: active at stage 4, but "
            "only meaningful once academia_students is initialised "
            "(see HOOK_PROPOSAL); with defaults it yields 5.0 "
            "graduates from nothing.",
            "emergent academia state: UNAFFECTED — separate state, "
            "separate thresholds, not started by this overlay.",
            "beyond-stage-4 adoption: NOT represented (stage 5 can "
            "never fire; overnight gap-watch finding, still open).",
        ]


def telecom_rebase(
    baseline_signal: float,
    rebase_fn: Optional[Callable[[float], float]] = None,
) -> Tuple[float, str]:
    """Re-base the 1995 telecom formation signal to 2010 broadband.

    rebase_fn is supplied by Phase 1 only after CALIB:telecom-rebase-formula
    is filled from the library. With no function, the baseline is
    returned unchanged with status NOT_REBASED_CALIB_UNFILLED — the
    formula is never invented here.
    """
    if rebase_fn is None:
        return baseline_signal, "NOT_REBASED_CALIB_UNFILLED"
    return rebase_fn(baseline_signal), "REBASED"


def outlet_formation_outcome(form: str) -> bool:
    """Outcome gate for online/social media formation (spec §3).

    True only for the "online" and "social" form labels, and only as
    a gate: the outlet itself still forms through the engine's own
    formation path. This function spawns nothing.
    """
    return form in ONLINE_SOCIAL_OUTLET_FORMS


HOOK_PROPOSAL = """PROPOSED INNER HOOK — NOT WIRED IN (spec §1.3, main-agent approval required)

Problem: no wrapper can safely start a pilot at academia stage 4 today.
ConstructionWorld.academia_stage is internal state advanced by
_advance_academia() and set by site completion (construction.py:2254).
A bare wrapper setattr to 4 would leave academia_students,
academia_faculty, academia_town, and academia_university_id at their
defaults, so _graduates_and_research() would yield 5.0 graduates from
nothing, with no university site ever completed. It would also skip
the tutoring/school/college timeline entries without record.

Proposal (smallest change that makes the overlay reachable):
  * ConstructionWorld.__init__ gains `academia_start_stage: int = 0`
    (default 0 = every pre-existing run unchanged; no other default
    changes, no threshold changes).
  * On first step, if academia_start_stage > 0, initialise:
    academia_stage = academia_start_stage, academia_town = largest
    town, academia_students / academia_faculty from ACADEMIA_SITE[stage],
    and, for stage 4 only, academia_university_id plus departments
    from current research problems (General Studies if none) — the
    same initialisation site completion performs.
  * EmergentGenerationWorld AcademiaState is explicitly NOT touched
    by this hook; the pilot report must state that the overlay starts
    the construction-world (telecom-gate) academia, not emergent
    academia.
  * The wrapper sets the field BEFORE the first base step (the
    fertility precedent: a pre-step field, not a post-step rewrite),
    and the pilot vault reports the skipped stages as an overlay
    consequence.

Default proof: with academia_start_stage = 0 (the default), the first-step
initialisation branch never runs, so every pre-existing run — including
the 75-day bail baseline (136 ops, $44,469.96, 27,018.8, 1/964.0) —
is byte-identical. The hook must be proved by that exact gate before
any pilot uses it, and it must NOT be written by a Phase 0 or Phase 1
builder without main-agent approval.
"""


# ---------------------------------------------------------------------------
# Shared Run_Summary sections (spec §1.2, §6.2)
# ---------------------------------------------------------------------------


def render_summary_sections(
    profile: CountryProfile,
    ledger: ShadowLedger,
    audit: CountyAudit,
    coastal: CoastalFlags,
    overlay: Overlay2010,
) -> str:
    """Shared vault sections for every pilot. Shadow sections are
    labelled shadow in every heading; no shadow figure appears in a
    backbone table, and no backbone figure appears in a shadow table."""
    sections = [
        "# Ground-truth pilot — shared sections",
        "",
        "## Country profile",
        "",
        f"- Country (role label): {profile.country_code}",
        f"- County shape: {profile.county_shape}",
        f"- Live county functions: {', '.join(profile.live_county_functions)}",
        f"- Towns (roles): {', '.join(profile.towns)}",
        f"- Coastal town (profile attribute only): {profile.coastal_town}",
        f"- CALIB placeholders referenced: {', '.join(profile.calib_refs) or 'none yet'}",
        f"- CALIB placeholders still unfilled (Phase 0 fills none): {len(unfilled_calib())}",
        "",
        ledger.render(),
        "",
        audit.render(),
        "",
        coastal.render(),
        "",
        "## 2010 overlay",
        "",
        f"- Academia start stage: {overlay.academia_start_stage} (top of existing tree; beyond-stage-4 NOT represented)",
        f"- Telecom re-base formula: {overlay.telecom_rebase_formula} (placeholder until filled from the library)",
        f"- 1995 telecom signal (control series): {BASELINE_1995_TELECOM_SIGNAL}",
        f"- Online/social outlet formation enabled as outcome gate: {overlay.outlet_formation_enabled} (audience choice row 11.2 ABSENT; closure on audience loss row 11.3 ABSENT)",
        "",
        "## What this pilot does NOT do (spec §5)",
        "",
        "- No interaction with other pilots; no FX; no customs/tariffs; no sea/air freight; no cross-border migration; no diplomacy/relationship index; no smuggling; no conflict escalation.",
        "- The coastal flag is a profile attribute awaiting the coast-condition build (row 9.5 ABSENT).",
        "- Payer/tax/welfare figures above are SHADOW computations on backbone-measured quantities, computed off pre-N1 revenue, never summed with backbone totals.",
    ]
    return "\n".join(sections)
