"""Step 7 performance tiering profiles (R7-1..R7-4 group decision).

Tier names are identifiers only, never semantic names. One record
exists per tier_name identifier and one read path serves all tiers.
Profile fields are exactly tier_name, profile_version,
resolution_multiplier, cadences, aggregation_rules and
non_coarsenable_subsystems. No other profile field exists.

Cadences and aggregation rules are the filed RQ-2 confirmation
(2026-10-29): state-update cadence, not reader cadence, unless
stated otherwise. Backbone days are never skipped; only field
state updates coarsen. Replay means daily inputs replayed or
accumulated, never one sampled day scaled. Interpolation means
daily readers interpolate between computed states.

Downscaled fields are derived, never overwriting base fields.
Base-resolution grid fields remain the truth. Spatial coarsening
never applies to seam, fault, elevation, mask or gate inputs.

A2 band (filed confirmation): plus or minus 25 percent relative,
floor 0.5 rain units per day, 80 percent of towns inside band,
planet mean within 10 percent. Floor interpretation, stated
before any measurement: the allowed difference for a town is
max(0.25 * |Max rate|, 0.5) rain units per day, so a town whose
Max rate is below 0.5 is judged against the 0.5 floor, not
against a vanishing relative band. The verifier may challenge
this reading; it is not tribunal text.

A8 tolerance (filed confirmation): plus or minus 1 percent
relative on conserved totals, per family, over 30 days and
over 360 days. Totals below 1e-12 absolute use 1e-9 absolute
in field units. The sea-level invariant stays exact, never
within A8 tolerance. Sampling one day and scaling by N
fails A8, always.

Budget caps (R7-12, tribunal-set, not code constants):
180 s/day total, 60 s/day field layer. A configuration
exceeding a cap is refused with the cap named.

UNVERIFIED, carried explicitly, never asserted: 1075/0,
1.06 s/day, Step 3 diffusion term. Prior figures 26.25x
and 55.06x are context only, never baselines.

Q-B-2, Q-GW-1 and Q-GW-5 are Dennis pending. Q-GW-3 is
tribunal pending. None is settled silently here.
"""

from __future__ import annotations

import copy

PROFILE_VERSION = 1
DEFAULT_TIER = "Max"
TIER_NAMES = ("Max", "High", "Balanced", "Low")

# Filed non-coarsenable subsystems, all tiers, explicit list.
# Silence is not a list: every tier carries this full list.
NON_COARSENABLE_SUBSYSTEMS = (
    "Seam, aquifer, geothermal per-site potential",
    "Fault_id, stress threshold, genesis scans",
    "Disaster damage, loss, displacement accounting",
    "Formation gate thresholds, gate reads name tier",
    "Seasons, 90-day blocks",
    "Tier stamp, schema, day-keyed determinism",
    "Base mask, elevation truth",
    "Sea-level thermal plus melt exact invariant",
    "Rolling T30, R30 daily inputs",
    "Mask-change records, elevation-write protocol",
)

# RQ-2 field families: (family label, Max cadence,
# Balanced cadence, Low cadence, aggregation rule).
# High uses the Max column in every row.
_FAMILIES = (
    ("EC-1 cloud", "D", "D", "D", "MEAN"),
    ("EC-1 rainfall", "D", "D", "D", "SUM; town rate SUM/N"),
    ("EC-1 temperature", "D sampled", "D sampled", "D sampled", "MEAN"),
    ("EC-1 wind", "D", "D", "D", "MEAN speed, prevailing direction"),
    ("EC-1 climate accumulation", "D", "7R", "7R", "360-day sums"),
    ("EC-3 vegetation herbs, fibre, forest", "D", "7R", "30R", "END-OF-PERIOD"),
    ("EC-3 wildlife", "D", "7R", "30R", "END-OF-PERIOD"),
    ("EC-3 succession", "B", "B", "B", "END-OF-PERIOD stage"),
    ("GE soil stock", "D", "7R", "30R", "END-OF-PERIOD"),
    ("GE seam, aquifer, heat, geothermal", "E", "E", "E", "END-OF-PERIOD"),
    ("EC-4 river flow", "D", "D", "D", "MEAN rate; volume SUM"),
    ("EC-5 plume", "D", "D", "D", "MEAN"),
    ("EC-4 floodplain, flow_target", "E", "E", "E", "END-OF-PERIOD"),
    ("OC-1 SST", "D", "7I", "7I", "MEAN"),
    ("OC-1 currents, eastward advection", "D", "7I", "7I", "MEAN speed, prevailing direction"),
    ("OC-1 deep loop", "D", "30R", "30R", "END-OF-PERIOD"),
    ("OC-2 sea level, thermal plus melt", "D", "7R", "7R", "END-OF-PERIOD"),
    ("OC-2 erosion", "D", "7R", "30R", "END-OF-PERIOD elevation"),
    ("OC-2 sediment", "D", "7R", "30R", "END-OF-PERIOD"),
    ("OC-2 mask, coast recompute", "At ocean step", "At ocean step", "At ocean step", "END-OF-PERIOD"),
    ("OC-3 fish", "D", "7R", "7R", "END-OF-PERIOD"),
    ("OC-3 reef", "D", "30R", "30R", "END-OF-PERIOD"),
    ("OC-4 sea ice", "D", "30I", "30I", "MEAN"),
    ("OC-5 carbon uptake, heat", "D", "30R", "30R", "END-OF-PERIOD cumulative"),
    ("OC-5 pH", "D", "30I", "30I", "MEAN"),
    ("OC-2 tide reading", "D", "D", "D", "MEAN"),
    ("DI-1 fault stress", "D", "D", "D", "END-OF-PERIOD"),
    ("DI rolling T30, R30", "D", "D", "D", "MEAN, 30-day"),
    ("DI genesis scans", "D", "D", "D", "Event records, no aggregation"),
    ("DI active events", "D while active", "D while active", "D while active", "END-OF-PERIOD state"),
    ("DI damage, loss, displacement, penalty", "E dated daily", "E dated daily", "E dated daily", "END-OF-PERIOD totals"),
    ("DI ash state, conversion", "D check, 720d conversion", "D check, 720d conversion", "D check, 720d conversion", "END-OF-PERIOD"),
    ("DI storm_history, surge ledger", "D", "D", "D", "END-OF-PERIOD"),
    ("LI snow, melt, meltwater SLE", "D", "7R", "7R", "END-OF-PERIOD stock; melt SUM"),
)

FAMILY_COUNT = 34
assert len(_FAMILIES) == FAMILY_COUNT

_REPORTING = {
    "Max": "Daily records",
    "High": "Daily, reduced verbosity",
    "Balanced": "Daily, reduced detail",
    "Low": "Period-only detail",
}

_SPATIAL = {
    "Max": "Base 1-degree",
    "High": "Base 1-degree",
    "Balanced": "2-degree, 2x2 base cells",
    "Low": "3-degree, 3x3 base cells",
}

_MULTIPLIER = {"Max": 1, "High": 1, "Balanced": 2, "Low": 3}

# A8 fallback order, stated in advance (filed confirmation).
FALLBACK_FIRST = ("deep", "carbon", "reef", "succession")
FALLBACK_SECOND = ("vegetation", "wildlife", "fish", "SST", "ice")
FALLBACK_NEVER = ("weather", "plume", "river", "genesis", "damage", "gates", "stress")

# Budget caps, tribunal-set (R7-12), not measured code constants.
TOTAL_CAP_S_PER_DAY = 180.0
FIELD_CAP_S_PER_DAY = 60.0

# D20 gate (R7-5..R7-7 group decision), threshold unchanged.
D20_THRESHOLD = 3.0


def _profile(tier_name: str) -> dict:
    if tier_name not in TIER_NAMES:
        raise ValueError(f"unknown tier {tier_name!r}")
    cadences = {}
    aggregation_rules = {}
    for label, max_cad, bal_cad, low_cad, agg in _FAMILIES:
        cadences[label] = {
            "Max": max_cad,
            "High": max_cad,
            "Balanced": bal_cad,
            "Low": low_cad,
        }[tier_name]
        aggregation_rules[label] = agg
    return {
        "tier_name": tier_name,
        "profile_version": PROFILE_VERSION,
        "resolution_multiplier": _MULTIPLIER[tier_name],
        "cadences": cadences,
        "aggregation_rules": aggregation_rules,
        "non_coarsenable_subsystems": list(NON_COARSENABLE_SUBSYSTEMS),
    }


def get_profile(tier_name: str) -> dict:
    """One read path for all tiers. Returns a fresh copy."""
    return copy.deepcopy(_profile(tier_name))


def list_profiles() -> list:
    """All four tier profiles, in identifier order."""
    return [get_profile(name) for name in TIER_NAMES]


def validate_profile(profile: dict) -> None:
    """Raise ValueError on any profile that is not exactly filed."""
    expected_fields = {
        "tier_name", "profile_version", "resolution_multiplier",
        "cadences", "aggregation_rules", "non_coarsenable_subsystems",
    }
    if set(profile) != expected_fields:
        raise ValueError(
            f"profile fields {sorted(profile)} != {sorted(expected_fields)}")
    if profile["tier_name"] not in TIER_NAMES:
        raise ValueError(f"unknown tier {profile['tier_name']!r}")
    if profile["profile_version"] != PROFILE_VERSION:
        raise ValueError(
            f"profile_version {profile['profile_version']!r} != {PROFILE_VERSION}")
    if profile["resolution_multiplier"] != _MULTIPLIER[profile["tier_name"]]:
        raise ValueError("resolution_multiplier does not match tier")
    if len(profile["cadences"]) != FAMILY_COUNT:
        raise ValueError(f"cadences cover {len(profile['cadences'])} families, not 34")
    if len(profile["aggregation_rules"]) != FAMILY_COUNT:
        raise ValueError("aggregation_rules do not cover 34 families")
    if list(profile["non_coarsenable_subsystems"]) != list(NON_COARSENABLE_SUBSYSTEMS):
        raise ValueError("non_coarsenable_subsystems is not the filed explicit list")
    filed = get_profile(profile["tier_name"])
    if profile["cadences"] != filed["cadences"]:
        raise ValueError("cadences differ from the filed RQ-2 profile")
    if profile["aggregation_rules"] != filed["aggregation_rules"]:
        raise ValueError("aggregation_rules differ from the filed RQ-2 profile")


def aggregate_block(values, aggregation: str, weights=None) -> float:
    """Aggregate one block of base cells. Input is never mutated.

    Aggregation is the filed rule for the family, not a free
    choice: MEAN is area-weighted when weights are given,
    SUM is a plain sum, MAX is a plain maximum, and
    END-OF-PERIOD is the last value in the block.
    """
    vals = list(values)
    if not vals:
        raise ValueError("cannot aggregate an empty block")
    if aggregation.startswith("MEAN"):
        if weights is None:
            return sum(vals) / len(vals)
        wts = list(weights)
        if len(wts) != len(vals):
            raise ValueError("weights length != values length")
        if sum(wts) == 0:
            raise ValueError("weights sum to zero")
        return sum(v * w for v, w in zip(vals, wts)) / sum(wts)
    if aggregation.startswith("SUM"):
        return sum(vals)
    if aggregation.startswith("MAX"):
        return max(vals)
    if aggregation.startswith("END-OF-PERIOD"):
        return vals[-1]
    raise ValueError(f"unknown aggregation rule {aggregation!r}")


def downscale(values, tier_name: str, aggregation: str, weights=None) -> float:
    """Derive one downscaled value from base cells. Base untouched.

    Block size must equal resolution_multiplier squared, except
    multiplier 1, where the block is a single base cell. The
    input list is copied, never written to.
    """
    profile = get_profile(tier_name)
    multiplier = profile["resolution_multiplier"]
    vals = list(values)
    if multiplier == 1:
        if len(vals) != 1:
            raise ValueError("multiplier 1 requires exactly 1 base cell")
    elif len(vals) != multiplier * multiplier:
        raise ValueError(
            f"multiplier {multiplier} requires {multiplier * multiplier} base cells, got {len(vals)}")
    return aggregate_block(vals, aggregation, weights=weights)


class TierChangeError(ValueError):
    """Mid-run tier change refused, loudly, never silently re-gridded."""


class TierRun:
    """A run with its tier stamp attached at creation, before day 1.

    The stamp never changes. Any attempt to change the tier
    after creation raises TierChangeError. Setting the same
    tier is a no-op, not a change.
    """

    def __init__(self, tier_name: str = DEFAULT_TIER) -> None:
        profile = get_profile(tier_name)
        self.tier_name = tier_name
        self.day = 0
        self._stamp = {
            "tier_name": tier_name,
            "profile_version": profile["profile_version"],
            "created_before_day_1": True,
            "day": 0,
        }

    @property
    def stamp(self) -> dict:
        """A copy of the stamp. Mutating it changes nothing."""
        return copy.deepcopy(self._stamp)

    def set_tier(self, tier_name: str) -> None:
        if tier_name == self.tier_name:
            return
        raise TierChangeError(
            f"mid-run tier change refused: {self.tier_name!r} -> {tier_name!r}; "
            "no silent re-grid, no partial re-aggregation")

    def advance_day(self) -> None:
        self.day += 1


def check_budget(total_s_per_day: float, field_s_per_day: float) -> dict:
    """Refuse, naming the cap, any configuration over a cap."""
    if total_s_per_day > TOTAL_CAP_S_PER_DAY:
        raise ValueError(
            f"total {total_s_per_day} s/day exceeds cap {TOTAL_CAP_S_PER_DAY} s/day")
    if field_s_per_day > FIELD_CAP_S_PER_DAY:
        raise ValueError(
            f"field layer {field_s_per_day} s/day exceeds cap {FIELD_CAP_S_PER_DAY} s/day")
    return {
        "total_s_per_day": total_s_per_day,
        "field_s_per_day": field_s_per_day,
        "total_cap_s_per_day": TOTAL_CAP_S_PER_DAY,
        "field_cap_s_per_day": FIELD_CAP_S_PER_DAY,
    }


def a2_check(max_rates: dict, lower_rates: dict) -> dict:
    """Cross-tier rainfall check (A2): 30-day mean town rates.

    Pass requires at least 80 percent of towns inside the
    band and the planet mean within 10 percent. Per-tier
    verdicts are separate: failure at Low does not fail
    Balanced. Town sets must match exactly.
    """
    if set(max_rates) != set(lower_rates):
        raise ValueError("A2 town sets differ between tiers")
    if not max_rates:
        raise ValueError("A2 needs at least one town")
    inside = {}
    for town, max_rate in max_rates.items():
        lower = lower_rates[town]
        tolerance = max(0.25 * abs(max_rate), 0.5)
        inside[town] = abs(lower - max_rate) <= tolerance
    fraction = sum(inside.values()) / len(inside)
    max_mean = sum(max_rates.values()) / len(max_rates)
    lower_mean = sum(lower_rates.values()) / len(lower_rates)
    mean_diff = 0.0 if max_mean == 0 else abs(lower_mean - max_mean) / abs(max_mean)
    verdict = fraction >= 0.80 and mean_diff <= 0.10
    return {
        "towns_inside_band": inside,
        "fraction_inside_band": fraction,
        "max_planet_mean": max_mean,
        "lower_planet_mean": lower_mean,
        "planet_mean_relative_diff": mean_diff,
        "verdict": verdict,
    }


def a8_check(max_total: float, coarsened_total: float) -> dict:
    """Cadence-coarsening conservation check (A8), plus or minus 1%.

    Totals below 1e-12 absolute use 1e-9 absolute in field
    units. This tolerance never applies to the sea-level
    invariant, which stays exact (see sea_level_invariant).
    """
    if abs(max_total) < 1e-12:
        tolerance = 1e-9
    else:
        tolerance = 0.01 * abs(max_total)
    diff = abs(coarsened_total - max_total)
    return {
        "max_total": max_total,
        "coarsened_total": coarsened_total,
        "absolute_diff": diff,
        "tolerance": tolerance,
        "verdict": diff <= tolerance,
    }


def sea_level_invariant(thermal_m: float, melt_m: float, sea_level_m: float) -> bool:
    """Exact invariant: sea_level_m == thermal + melt within 1e-12.

    Never judged within A8 tolerance. This is the land-ice
    invariant, carried unchanged into Step 7.
    """
    return abs(sea_level_m - (thermal_m + melt_m)) <= 1e-12


def d20_harness_definition() -> dict:
    """D20 harness plus Earth world definition, publish-first.

    This is a specification, not a measurement. No 360-day
    timing run has been started on it in this phase, and no
    D20 ratio is claimed. ready_for_360_day is False for
    two stated blockers, either of which alone blocks the
    run: the separate S6-X1 fix has not landed, and no
    Earth town set exists on 02b85de to name as the town
    set. Valdris scaffolding towns are explicitly not the
    target and are not named as the town set here.
    """
    return {
        "world_mode": "earth",
        "seed": 20261024,
        "python_hash_seed": "0",
        "grid": "1-degree, 64800 cells, via earth_seed generation",
        "chain": [
            "EconomyWorld at economy.py:280, step at economy.py:849",
            "InfrastructureWorld at infrastructure.py:231, step at infrastructure.py:427",
            "EnvironmentWorld at environment.py:239, step at environment.py:441",
        ],
        "not_the_chain": "BorderCoreWorld at border_core.py:203, step at border_core.py:1900",
        "tier": DEFAULT_TIER,
        "capital": None,
        "town_set": None,
        "town_set_status": (
            "UNSUPPLIED: no Earth towns exist on 02b85de; "
            "population_refresh.py states there are no Earth towns to refresh. "
            "A town set must be supplied and confirmed before any 360-day run."
        ),
        "population_basis": (
            "population_refresh output; no Earth towns exist on 02b85de, "
            "so no Earth population basis can be stated from code today."
        ),
        "field_families": [label for label, _m, _b, _l, _a in _FAMILIES],
        "field_family_count": FAMILY_COUNT,
        "step_time_definition": "wall time of world.step() only",
        "excluded_from_step_time": ["totals", "validate", "checkpoint writes", "census"],
        "profiler_numbers_in_gate": False,
        "run_configuration_fixed_for_360_days": [
            "seed", "world mode", "capital/town set", "population basis",
            "tier", "field families active",
        ],
        "no_mid_run_changes": ["tier", "world", "threshold"],
        "load_conditions": "no concurrent full suite, suite lock 1, CPU contention noted not hidden",
        "xdist": "D20 timing runs without xdist; gate suites may use -n 2 only",
        "day_keyed_noise": "md5, day-keyed, never counter-keyed",
        "measurement": {
            "early_window": "days 1-15 mean s/day",
            "late_window": "days 301-360 mean s/day",
            "ratio": "late mean / early mean",
            "threshold": D20_THRESHOLD,
            "entity_counts": "at both ends",
            "decomposition": "backbone cost versus environment cost, re-shown not assumed",
        },
        "gate_outcome": (
            "ratio at most 3.0x passes the D20 leg; ratio above 3.0x fails it, "
            "blocks the 10-year run and the 3-year Earth run, and is a finding, "
            "never a tuning prompt"
        ),
        "ready_for_360_day": False,
        "blockers": [
            "S6-X1 separate fix build has not landed (R7-8..R7-9 group decision)",
            "Earth town set unsupplied: no Earth towns on 02b85de",
        ],
        "probe": "75-day probe validates the harness first; 360-day run follows only on a clean probe",
    }
