"""Population refresh + Phase 1b mapping table (Earth foundation item).

Path 2, tribunal-ruled 2026-10-27 (see
``hidden_files/foundation-brief-drafts/population-refresh-tribunal-rulings.md``).
This item ships refresh + mapping table + interface + gate scaffolding.
It ships NO extraction writer: GE-1's decrement in Step 3 IS the first
real writer and Phase 1b's pilot. Phase 1b's gate stays OPEN through
this item. The honest status line is "refresh + mapping table +
interface; writer pending Step 3" -- never "Phase 1b complete".

REFRESH IDENTITY (tribunal Q-PR-1, re-derived by births-refill,
register 6193-6197)::

    armed:    Town.population(t) = remaining_population(t)
    unarmed:  Town.population(t) = remaining_population(t)
                                    + natural_change(t)

The armed form is the whole identity, full stop, because remaining
already carries natural change through yesterday plus today's
flows: demographics publishes the natural snapshot before the base
step and expansion derives remaining as (pinned base - net
migrants) + natural, in that order. Adding natural change here
again would double-count by the full cumulative term. The lag
hasn't moved -- the record still trails the cohorts by exactly
today's natural increment, because today's cohort step hasn't run
when the refresh writes -- but now the lag is the only difference
between the record and cohort truth, stated as an identity rather
than absorbed as slop. The unarmed/off form keeps the parent
formula exact: natural_change(t) is cumulative births minus deaths
from the cohorts, and remaining is the PINNED migration base minus
net migrants. The base is pinned at
creation (ExpansionWorld._migration_base, built at init from the live
population, which equals the seed value on fresh worlds) and
_town_population reads the base, never the live refreshed value.
Without pinning, refresh would set pop = base - M and the next day's
remaining would recompute as pop - M = base - 2M (double subtraction),
and demographics reconciliation would misread natural change as
migration. Pre-refresh pickles lack _migration_base; the refresh pins
it lazily at first refresh (fresh worlds: creation value; pre-refresh
pickles: seed value, since they were never refreshed before).

PLACEMENT AND LAG (tribunal Q-PR-1, Q-PR-2): daily, in the backbone
step sequence, after migration accounting, before formation-gate
reads. The single call site is DemographicsWorld.step(), immediately
after base.step() returns: migration accounting is current, cohorts
still hold day d-1 values (they step after the backbone in
DemographicsWorld.step()), and no outer formation step has read yet.
The natural term on day d is therefore through day d-1's cohort step
(a one-cohort-step lag, immaterial at ~0.25/day on the 75-day chain,
and stated here, not hidden). The refresh logic itself lives ONLY in
refresh_town_populations below -- one greppable write site.

WHAT THE REFRESH NEVER DOES: it writes Town.population ONLY. It never
writes migrants_by_origin, never writes cohort counts, never writes
settlement populations, never writes Town.resources potentials, never
changes the growth gate (towns_capital._growth_ready inputs identical
with refresh on/off; the 27,005 bar and all gate constants UNCHANGED).
It creates no towns, factions, cultures, deposits, or events, and
moves no population that migration, birth, or death did not already
move. It is a record write, not a population event (see R7).

EARTH (tribunal Q-PR-4): Earth refresh is DEFERRED to Step 6, not
re-derived here. There are no Earth towns to refresh on this master,
and a second Earth-specific refresh would be exactly the two-writer
failure C-PL-11 forbids. Step 6 preconditions (filing notes, not code
here): (i) each Earth town needs a pinned migration base at
formation; (ii) DemographicsWorld.cohorts is keyed at init, so Step 6
must seed cohorts for late-forming towns (or re-key) before Earth
refresh can run -- natural_change_by_town raises KeyError for a town
with no cohorts rather than silently contributing zero.

MAPPING TABLE (post-Phase-1 audit A2, tribunal Q-PR-6): the shared
EN-P1/GE-1 input, not two tables. Per resource: the rate field, the
potential field, the environment stock, which one depletes, and which
one formation gates read. Where current code gives no answer, the row
says so ("tribunal-set, value pending" or "UNSTATED") -- never a
placeholder rate a later build could mistake for measured (Q-PR-9).
No writer ships before its row exists, and no writer ships in THIS
build at all (Path 2).

PHASE 1b GATE FOR STEP 3 (tribunal Q-PR-12/Q-PR-7, draft W1-W6
transposed, Q-PR-8 semantics): documented in PHASE1B_STEP3_GATE below
as scaffolding for GE-1's decrement. Throttle-primary (the writer
decrements by the CAPPED output, never uncapped planned output);
adjust_resource refusal is the backstop guard (allow_shortfall=False
default; a refusal firing in a live run is a bug signal, never
caught-and-continued silently); starvation is recorded, never silent
(potential exhausted / output throttled, with a named reason).

Q-PR-11 ALONGSIDE ITEMS: (a) the loop-variable guard extension is
INCLUDED as a test in tests/test_population_refresh.py (an AST-based
inventory pin over .towns.values()/.items() bodies -- For loops,
comprehensions, and lambda keys -- with local aliases and result
uses documented as out of scope); (b) town_energy_supply is a
JUSTIFIED EXCLUSION, not an accessor: Town.energy_supply was DELETED
(TC14 Q3, 2026-11-15, panel ruling register 4020-4036) -- there is no
per-town supply field left to read, and grid delivered power is the
only power number, read via ConstructionWorld.grid_state. An accessor
would add interface with no underlying field, not capability. Owner
for revisiting: none -- the exclusion stands unless a per-town supply
field is ever reintroduced by a panel ruling.
(CORRECTED 2026-11-15 per TC14 Q7: the 2026-10-27 correction itself
is stale -- the live formation/validation reads it cited
(emergent_generation.py try_form energy-capacity check and
validate()) were deleted with the cap, so "live readers exist" is
no longer the ground; the deletion is.)

NO-ROLLBACK: the refresh extends the forward record (a truer
Town.population each day). It never restores, branches, or rewinds.
"""

from typing import Any, Dict, List

# ---------------------------------------------------------------------
# Refresh
# ---------------------------------------------------------------------


def refresh_town_populations(exp: Any, demographics: Any) -> Dict[str, float]:
    """Refresh every backbone town's Town.population record, daily.

    Identity: live remaining alone when the births snapshot is
    armed, remaining + natural otherwise, with the migration
    base pinned either way. ``exp`` is the ExpansionWorld (owner of
    remaining_population and migrants_by_origin); ``demographics`` is
    the DemographicsWorld (owner of the cohorts). The natural term is
    through the last completed cohort step (day d-1 when called from
    DemographicsWorld.step() after base.step()).

    This is the SINGLE write site for Town.population in live code.
    It writes Town.population ONLY. Towns absent from the demographics
    cohorts raise KeyError (loud, per the Step 6 precondition) rather
    than silently contributing zero natural change.
    """
    refreshed: Dict[str, float] = {}
    for town in exp._union_towns():
        base_map = getattr(exp, "_migration_base", None)
        if base_map is None:
            base_map = exp._migration_base = {}
        if town not in base_map:
            # First refresh pins the base: fresh worlds pin the
            # creation value; pre-refresh pickles pin the seed value
            # (they were never refreshed before, so the live value
            # IS the creation value).
            base_map[town] = exp._town_population(town)
        town_obj = exp.cw.towns[town]
        _snap = (exp._births_live_snapshot()
                 if hasattr(exp, "_births_live_snapshot") else None)
        if _snap is not None and town in (_snap.get("natural") or {}):
            town_obj.population = exp.remaining_population(town)
        else:
            town_obj.population = (
                exp.remaining_population(town)
                + demographics.natural_change_by_town(town)
            )
        refreshed[town] = town_obj.population
    return refreshed


# ---------------------------------------------------------------------
# Mapping table (post-Phase-1 audit A2, shared EN-P1/GE-1 input)
# ---------------------------------------------------------------------
#
# Fields per row:
#   rate_field: the per-day supply number formation reads (if any).
#   potential_field: the stock the supply draws on (if any).
#   environment_stock: the environment-layer stock (if any) -- a
#     SEPARATE stock from Town.resources, never reconciled today.
#   depletes: which stock a future writer depletes (Step 3), or
#     UNSTATED where current code gives no answer.
#   formation_reads: what formation gates read today.
#   stock_location_now / stock_location_after_step3: owner of record.
# No row contains a numeric rate. "tribunal-set, value pending" means
# the value must be set by tribunal or measured from a stated run
# before any writer for that row ships (Q-PR-9).

RESOURCE_MAPPING: Dict[str, Dict[str, Any]] = {
    "iron_ore": {
        "rate_field": "Town.resources['iron_ore'] (per-day supply, as capped by _mine_supply)",
        "potential_field": "Town.resources['iron_ore'] (SAME number today -- conflated with the rate)",
        "environment_stock": None,
        "depletes": "cell seam_stock via GE-1 extract_cell_stock (Step 3 writer; Phase 1b pilot)",
        "formation_reads": "_mine_supply: min(mine capacities, known cell seam_stock for grid towns; town potentials for unattached towns)",
        "stock_location_now": "Town.resources",
        "stock_location_after_step3": (
            "cell seam_stock per C-PL-11 Path 2; Town.resources "
            "value remains only as the pre-Step-6 fallback for "
            "unattached (registry) towns"
        ),
    },
    "coal": {
        "rate_field": "Town.resources['coal'] (per-day supply, as capped by _mine_supply)",
        "potential_field": "Town.resources['coal'] (SAME number today -- conflated with the rate)",
        "environment_stock": None,
        "depletes": "cell seam_stock via GE-1 extract_cell_stock (Step 3 writer; Phase 1b pilot)",
        "formation_reads": "_mine_supply: min(mine capacities, known cell seam_stock for grid towns; town potentials for unattached towns)",
        "stock_location_now": "Town.resources",
        "stock_location_after_step3": (
            "cell seam_stock per C-PL-11 Path 2; Town.resources "
            "value remains only as the pre-Step-6 fallback for "
            "unattached (registry) towns"
        ),
    },
    "timber": {
        "rate_field": "Town.resources['timber'] (pre-Step-6 fallback for unattached towns only)",
        "potential_field": "EC-3 forest stock (Step 3: the ONE timber source; the Town.resources number is retired as a formation-supply read for grid towns)",
        "environment_stock": (
            "EC-3 forest stock (Step 3); the environment timber "
            "stock (seed 5,000) is RETIRED into it -- two timber "
            "stocks coexisting is a build failure, per ruling 9"
        ),
        "depletes": (
            "EC-3 forest stock via GE-1-pattern harvest_forest "
            "(Step 3 writer); MINED_RESOURCES no longer contains "
            "timber -- forestry operations harvest forest stock, "
            "mines no longer produce timber"
        ),
        "formation_reads": (
            "_mine_supply for forestry camps: min(camp capacities, "
            "EC-3 forest stock for grid towns; town potentials for "
            "unattached towns until Step 6)"
        ),
        "stock_location_now": "Town.resources (mine potential) AND environment layer (forest stock)",
        "stock_location_after_step3": (
            "EC-3 forest stock is the ONE timber source; "
            "Town.resources['timber'] remains only as the "
            "pre-Step-6 fallback for unattached towns"
        ),
    },
    "grain": {
        "rate_field": (
            "Town.resources['grain'] when the food layer is INACTIVE; "
            "farm capacity when ACTIVE (construction._resource_supply)"
        ),
        "potential_field": (
            "Town.resources['grain'] as a LAND CEILING when the food "
            "layer is active (not supply); as supply when inactive"
        ),
        "environment_stock": (
            "environment soil stock (farms draw on soil -- EN-P1 "
            "design, no writer yet); environment water stock "
            "(irrigation draw -- EN-P1 design, no writer yet)"
        ),
        "depletes": (
            "with the food layer active, formation does NOT deplete "
            "grain (capacity, not stock); farm soil/water draws are "
            "future writers with tribunal-set or measured rates "
            "(Q-PR-9)"
        ),
        "formation_reads": (
            "_resource_supply: farm capacity when active, "
            "Town.resources sum when inactive"
        ),
        "stock_location_now": "Town.resources (ceiling/supply) AND environment layer (soil/water)",
        "stock_location_after_step3": (
            "grain ceiling/supply stays Town.resources-side; soil and "
            "water stay environment-layer (GE-5/EC-4)"
        ),
    },
    "herbs": {
        "rate_field": "harvested herb inventory per cell (Step 3 stocks; formation-supply read for grid towns is Step 6 work)",
        "potential_field": "cell vegetation stock (EC-3; harvest capacity is bounded by vegetation)",
        "environment_stock": "EC-3 cell vegetation stock (herbs)",
        "depletes": (
            "cell vegetation stock via gathering harvest_vegetation "
            "(producer kind 'gathering', home EC-3, GE-1-pattern "
            "writer, Step 3 ruling 9); inventory via "
            "consume_inventory (TRANSFORMS-consumption point "
            "deferred to the logged intermediate-inputs gap's build)"
        ),
        "formation_reads": "Step 6 work (NOT wired in Step 3): cell herb inventory for grid towns (bounded by vegetation via harvest capacity) — formation still reads the old static seed stock, unchanged from base; Town.resources sum for unattached towns until Step 6",
        "stock_location_now": "Town.resources",
        "stock_location_after_step3": "EC-3 cell vegetation stock + harvested herb inventory (two-stock reading, Q1 clarification: vegetation delta = regrowth - harvest; inventory delta = harvest - consumption)",
    },
    "fibre": {
        "rate_field": "harvested fibre inventory per cell (Step 3 stocks; formation-supply read for grid towns is Step 6 work)",
        "potential_field": "cell vegetation stock (EC-3; harvest capacity is bounded by vegetation)",
        "environment_stock": "EC-3 cell vegetation stock (fibre)",
        "depletes": (
            "cell vegetation stock via gathering harvest_vegetation "
            "(producer kind 'gathering', home EC-3, GE-1-pattern "
            "writer, Step 3 ruling 9); inventory via "
            "consume_inventory (TRANSFORMS-consumption point "
            "deferred to the logged intermediate-inputs gap's build)"
        ),
        "formation_reads": "Step 6 work (NOT wired in Step 3): cell fibre inventory for grid towns (bounded by vegetation via harvest capacity) — formation still reads the old static seed stock, unchanged from base; Town.resources sum for unattached towns until Step 6",
        "stock_location_now": "Town.resources",
        "stock_location_after_step3": "EC-3 cell vegetation stock + harvested fibre inventory (two-stock reading, Q1 clarification: vegetation delta = regrowth - harvest; inventory delta = harvest - consumption)",
    },
    "water": {
        "rate_field": (
            "none in Town.resources -- water is Town.water_supply "
            "(fixed at creation) plus the environment water stock"
        ),
        "potential_field": (
            "environment water stock (seed 10,000; inflow rain * "
            "population * 0.015; outflow population * 0.04)"
        ),
        "environment_stock": "environment water stock (see potential_field)",
        "depletes": (
            "environment water stock via modeled usage (already in "
            "the environment layer, not via adjust_resource); "
            "Town.water_supply is a cap, not a depleting stock"
        ),
        "formation_reads": (
            "Town.water_supply via guard-pinned sites (Phase 1 guard "
            "covers water_supply reads); environment water scarcity "
            "binds utility demand (environment layer)"
        ),
        "stock_location_now": (
            "environment layer (NOT Town.resources; Step 3 EC-4 "
            "hydrology owns the shared aquifer stock -- water must "
            "not move into seam_stock)"
        ),
        "stock_location_after_step3": "environment layer / shared aquifer stock (Step 3 draft EC-4)",
    },
    "soil": {
        "rate_field": "none in Town.resources",
        "potential_field": (
            "environment soil stock (seed 8,000; inflow 2.0 "
            "recovery/day; outflow 1.5 farmland harvest plus a "
            "pollution term)"
        ),
        "environment_stock": "environment soil stock (see potential_field)",
        "depletes": (
            "environment soil stock via farm harvest (EN-P1 design -- "
            "future writer, rates tribunal-set or measured, Q-PR-9)"
        ),
        "formation_reads": "none today (soil is not a formation input in current code; Step 3 GE-5 soil owns it)",
        "stock_location_now": "environment layer",
        "stock_location_after_step3": "environment layer (GE-5)",
    },
}

# ---------------------------------------------------------------------
# Phase 1b gate, as it will apply TO GE-1's decrement in Step 3
# ---------------------------------------------------------------------
#
# Scaffolding only (Path 2): these criteria are NOT satisfied by this
# build, and must not be reported as satisfied until GE-1's decrement
# passes them. If GE-1's decrement fails its gate, Phase 1b stays open
# and GE-1 stays a candidate -- the gate is never waived to let the
# headline candidate through.

PHASE1B_STEP3_GATE: List[str] = [
    "W1: a resource write lands in the ledger and is read back by the "
    "Phase 1 reads (pilot mine output decrements the named stock by "
    "exactly the operation's capped output; town_resource returns the "
    "decremented value).",
    "W2: refusal -- a delta that would drive a stock negative with "
    "allow_shortfall=False raises ValueError and leaves the stock "
    "unchanged; with allow_shortfall=True it applies and appears "
    "exactly once in SHORTFALL_EVENTS with the stated reason and actor.",
    "W3: attribution -- every pilot write carries reason + actor; a "
    "grep shows exactly ONE live adjust_resource caller for the pilot "
    "resource (history_gen creation-time depletion named as the "
    "exception, not a live caller).",
    "W4: gate -- zero-diff or attributed diffs across the full suite "
    "(every diff named in the evidence pack with its cause); full "
    "suite green; determinism (same seed -> same writes).",
    "W5: single writer -- grep proves no second decrement site for the "
    "pilot resource (no direct .resources[...] = writes in live code; "
    "no second stock written).",
    "W6: mapping-table conformance -- the pilot resource's row of "
    "RESOURCE_MAPPING exists before the writer, and the writer "
    "depletes exactly the field the table names.",
    "Q-PR-8: throttle-primary -- the writer decrements by the CAPPED "
    "output, never uncapped planned output; refusal is the backstop "
    "guard, never the planned path; starvation is recorded with a "
    "named reason (potential exhausted / output throttled), never "
    "silent.",
]
