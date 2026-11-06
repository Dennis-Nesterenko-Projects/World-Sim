"""Planet stocks and environment fields (Earth Step 3, planet programme).

Cell stocks and cell fields on the Step 1 grid, with live depletion
and live readers. This module NEVER reads the seed artifact: it
receives a Step 1 ``EarthGrid`` (static arrays already generated) and
derives everything else by stated PL-2 procedural rules constrained
by that terrain. No hand placement, no preset deposit list, no
climate-zone table, no latitude-table zone assignment.

Tribunal rulings implemented here (step3-tribunal-rulings.md):
  * Q-S3-1 deposit truth: PL-2 procedural detail constrained by seed
    terrain. Tectonic province is derived from elevation/bathymetry
    + coastline geometry by the rule in ``_province_of``; deposit
    placement and initial seam_stock follow the province. Truth is
    stored as world state (seam_stock initial + grade derivation),
    never re-read from seed at runtime. Knowledge comes only from
    GE-1 discovery: industry/formation read ``known`` only.
  * Q-S3-2 fault method: Q-B-3 procedural-constrained fallback.
    Faults are connected line networks following elevation-gradient
    maxima and coastline-parallel trends where terrain supports
    them (``_fault_cells``); ``fault_id`` is per connected system,
    static (no change without a Step 5 event). No quake, stress,
    rupture, magnitude, or shaking is built here (Step 5, DI-1).
  * Q-S3-3 / C-PL-4 SST placeholder: DELETED in Step 4 (ruling 4).
    Its provenance was a GENERIC latitude+season formula -- NOT
    Earth-baseline data. Its two readers (ocean-cell temperature,
    coastal moderation of adjacent land cells) now read OC-1 SST
    from the attached OceanWorld (world_sim/ocean.py). Q-B-4 is NOT
    invoked. The equilibrium calibration (28.0 / 0.30 / 2.0) lives
    on under new constant names in ocean.py (filing J1).
  * Q-S3-5 / U-6 advection stands: cloud samples advect downwind
    (eastward prevailing flow, stated simplification) and rain out
    over land. A8 stands as written; no static re-scope.
  * Q-S3-6 constants: grade floor 0.10 (tribunal design choice);
    discovery p0 0.05, province multipliers 3.0/1.0/0.25, cap 0.50
    per probe, probes independent; EC-2 band tolerance within one
    band step on >= 80% of land cells (land leg only); rainfall
    correlation tolerance Pearson r >= 0.7. Physical rates are
    filing-confirmed tribunal-set values (main-agent confirmation,
    tribunal ruling 5): soil S_max 10,000, k_f 0.001/day,
    k_d 0.01/day, bedrock floor 500; succession T_grass 720 days,
    T_scrub 3,600 days, forest maturity 18,000 days; herb/fibre
    regrowth k_r 0.01/day; K_base herbs 500, fibre 500, forest
    1,000. Earth-analog citations live in the evidence pack.
  * Q-S3-10 / C-PL-9 CO2: scoped out for v1 EXPLICITLY. EC-1
    temperature carries NO greenhouse term. OC-5 is redefined at
    Step 4 as the share of emitted carbon entering the ocean sink,
    with the atmospheric remainder carried as an explicit
    unmodelled remainder term (balanced-by-accounting, not dropped).
    Grep for CO2/greenhouse in this module must find only this
    header and the Step 4 handoff note.
  * Q-S3-11 / C-PL-10 floodplain: EC-4 watershed owns the spec.
    Per-cell floodplain flag + derivation rule (river paths +
    elevation + watershed flow). OC-2 (Step 4) owns flood EXPOSURE
    reading only. No surge or exposure claim is made here.
  * Q-S3-12 / C-PL-11 Path 2: GE-1's decrement IS the Phase 1b
    pilot writer; the per-resource mapping table is the ONE shared
    table (population_refresh.RESOURCE_MAPPING, extended by Step 3).
    Exactly one live decrement site per pilot resource.
  * Ruling 9 herbs/fibre/timber: producer kind "gathering" (wild
    harvest) in Step 3, home EC-3, GE-1-pattern writer. Cultivation
    is a queued follow-up, NOT a Step 3 deliverable. EC-3 forest
    stock is the ONE timber source. MINED_RESOURCES loses "timber"
    (construction.py); Town.resources['timber'] and the environment
    5,000 timber stock retire as formation-supply reads under the
    migration rule (grid towns read EC-3 forest; registry towns
    keep the town value until Step 6). No second timber stock.
  * Ruling 10 / C-PL-7 / A7: utility water-scarcity reads EC-4
    watershed/aquifer; construction timber-scarcity reads EC-3
    forest stock (new denominator rule: forest K_base 1,000, not
    the retired 5,000 per-town seed). Each multiplier has a movement
    acceptance; no unowned multiplier at merge.
  * Ruling 11 scoping: NO per-capita readers dependent on the
    canonical-total gap (#2). Step 3 deliverables are cell
    stocks/fields plus probe/demonstration reads; probe towns use
    stated probe populations, never the canonical total.
    Live-town downscaling and formation-gate wiring are Step 6.
  * Q-S3-7 / RQ-9: resolved in Step 4 (Option M); the derived
    current-coast reading (is_current_coast / current_coast_cells
    below) replaces the pilot flag class, which is deleted;
    the grid mask is the only coast source here. C-PL-12 binds:
    stored seed coastlines are measurement baselines only, never
    read as current coastline — current coastline is derived from
    mask + elevation vs sea level.
  * Q-S3-8 land ice: DEFERRED to Step 4; sea level is
    thermal-expansion-only until a land-ice stock exists; no melt
    term from OC-4 sea ice is cited here.
  * Q-S3-9 wildfire: DEFERRED to Step 5 (DI-7 brief or recorded
    exclusion); NO wildfire claim is made from dryness/fuel fields.

Rainfall units (filing condition on the soil filing value): the
EC-1 rainfall field is in RAIN UNITS per day on the Step 1 rain
scale (0-10, of mm/day order). The fertility formula's "mean annual
rainfall" is the 360-day mean of the daily rainfall field in those
units, and the 5.0 divisor is 5.0 rain units/day — the reference
mean daily rainfall at which rainfall_factor = 1.0. Hence
rainfall_factor = clamp(mean_daily_rain / 5.0, 0.2, 1.2).

Step 7 cadence + aggregation rules, per field (stated here so Step 7
has something to profile): temperature daily, aggregate MEAN;
rainfall daily, aggregate SUM; cloud daily, aggregate MEAN; wind
daily prevailing direction + speed, aggregate MEAN speed;
storm intensity daily, aggregate MAX; seam/soil/aquifer/forest/
vegetation stocks daily state, aggregate END-OF-PERIOD; climate
record 360-day sums; succession stage changes only at stage
boundaries, never daily; plume daily, aggregate MEAN.

Elevation-write protocol (ONE protocol, Step 3 establishes it,
Step 4 adopts it): elevation changes go ONLY through
``apply_elevation_change`` (reason + actor required, floor
applied, delta recorded in ``elevation_delta``). Step 3 itself
makes NO live elevation change: erosion acts on SOIL via k_d on
run timescales, not on elevation; cumulative elevation change at
literal rates is tracked as a DIAGNOSTIC only
(``elevation_change_diagnostic_m``), and subsidence values
(subsidence m = 0.000002 x cumulative aquifer drawdown, cap 10 m)
are FILED FOR STEP 5 INHERITANCE, not Step 3 acceptance values.

Step 3 / Step 5 split (draft section 3): Step 3 owns the aquifer
stock, the drawdown accounting, and the elevation-write protocol.
Erosion/subsidence dynamics needing OC-2 consequences ride with
Step 5. Step 3 claims neither half complete beyond this split.

No tier_stamp anywhere (Step 7 owns it, tribunal Q-4). No
person-cash, FX, or production-scaling dependency. No threshold
has been lowered (O7): grade floor, discovery curve, and
scarcity multipliers are tribunal-set or filed values, and the
formation-block reader names its reason instead of retuning a
trigger. Discovery COST is NOT set here: the costed exploration
activity's exact figure (one mine operation-day cost) awaits
main-agent filing confirmation, so NO discovery-spending code
ships in Step 3 — only the ruled probability curve and the
knowledge flag it reveals. See the evidence pack.

Determinism: hashlib.md5 only, never builtin hash(); noise is
day-keyed, never counter-keyed, so a resume never restarts a
field. All state is plain lists/dicts/str/int/float: the object
pickles inside the world graph on the Step 2 pickle path.
"""

from __future__ import annotations

import hashlib
import math
from typing import Any, Dict, List, Optional, Tuple

from world_sim.earth_grid import NCELLS, NLAT, NLON, cell_center, cell_lat_lon, neighbours

# ---------------------------------------------------------------- constants
# Tribunal-set (design choices) / filing-confirmed (physical rates).
GRADE_FLOOR = 0.10
DISCOVERY_P0 = 0.05
DISCOVERY_MULTIPLIER = {"high": 3.0, "normal": 1.0, "low": 0.25}
DISCOVERY_CAP = 0.50
SOIL_S_MAX = 10000.0
SOIL_K_F = 0.001  # /day, exponential approach toward S_max
SOIL_K_D = 0.01  # /day, intensive-use-proportional loss (10x k_f)
SOIL_BEDROCK_FLOOR = 500.0
T_GRASS_DAYS = 720  # 2 sim years
T_SCRUB_DAYS = 3600  # 10 sim years
FOREST_MATURITY_DAYS = 18000  # 50 sim years
K_BASE = {"herbs": 500.0, "fibre": 500.0, "forest": 1000.0}
VEGETATION_K_R = 0.01  # /day, exponential approach toward K
# Step 5 inheritance ONLY (filed, not a Step 3 acceptance value).
SUBSIDENCE_COEF_M_PER_UNIT = 0.000002
SUBSIDENCE_CAP_M = 10.0
RAINFALL_REFERENCE = 5.0  # rain units/day; see module header
SEAM_RESOURCES = ("iron_ore", "coal")
# Simplified prevailing flow: eastward (+1 lon cell/day). Stated
# simplification, not an Earth circulation claim.
WIND_DLON_PER_DAY = 1

# Analytic phases (tribunal Q3/Q4, 2026-11-02; Q5 analytic-phases
# ruling stands, sub-daily stepping rejected). Fixed code
# constants, version one. Fractions sum to 1.0 exactly; order is
# fixed night, morning, noon, evening; fractions are global, every
# cell shares them; no tilt term, no declination, no persisted
# state. Daily figures integrate analytically over the phases;
# no step-order change, no new stepping loop.
PHASE_NAMES = ("night", "morning", "noon", "evening")
PHASE_FRACTIONS = (0.25, 0.25, 0.25, 0.25)
# Sum of the morning, noon, and evening fractions: the daylight
# share of the day used by the solar capacity factor.
PHASE_DAYLIGHT_FRACTION = 0.75
# Diurnal temperature offsets in units of the amplitude below,
# summing to zero, so the fraction-weighted phase-temperature
# mean equals the daily temperature exactly.
PHASE_TEMPERATURE_OFFSETS = (-0.5, 0.0, 0.5, 0.0)
# CONVENTION, no live source (tribunal R2): conventional
# half-range of the diurnal cycle in degrees Celsius. Labelled
# convention in code and docs; never retuned to force a pass.
PHASE_DIURNAL_AMPLITUDE_C = 5.0


def phase_temperatures(daily_temp: float) -> Tuple[float, ...]:
    """Per-phase temperatures for one daily temperature.

    Phase temperature equals the daily temperature plus its
    offset times the conventional amplitude. The
    fraction-weighted mean of the returned values equals the
    daily temperature, because the offsets sum to zero.
    """
    return tuple(
        daily_temp + offset * PHASE_DIURNAL_AMPLITUDE_C
        for offset in PHASE_TEMPERATURE_OFFSETS
    )


CLOUD_DECAY = 0.95
PLUME_DECAY = 0.03  # /day, as the per-town scalar form
PLUME_WASHOUT = 0.3  # per unit of rain, as the per-town scalar form
EC2_BAND_TOLERANCE_SHARE = 0.80
RAINFALL_CORRELATION_MIN_R = 0.7


def _md5_unit(key: str) -> float:
    digest = hashlib.md5(key.encode("utf-8")).digest()
    return int.from_bytes(digest[:8], "big") / 2.0 ** 64


def _neighbour_mean(arr: List[float], cell: int) -> float:
    """Mean of an array over the 8-neighbourhood, computed with
    index arithmetic (no list allocation — the step loop calls
    this three times per land cell per day)."""
    lat_idx = cell // NLON
    lon_idx = cell % NLON
    total = 0.0
    count = 0
    for dlat in (-1, 0, 1):
        nlat = lat_idx + dlat
        if nlat < 0 or nlat >= 180:
            continue
        base = nlat * NLON
        for dlon in (-1, 0, 1):
            if dlat == 0 and dlon == 0:
                continue
            total += arr[base + (lon_idx + dlon) % NLON]
            count += 1
    return total / count if count else 0.0


def _any_ocean_neighbour(mask: List[int], cell: int) -> bool:
    lat_idx = cell // NLON
    lon_idx = cell % NLON
    for dlat in (-1, 0, 1):
        nlat = lat_idx + dlat
        if nlat < 0 or nlat >= 180:
            continue
        base = nlat * NLON
        for dlon in (-1, 0, 1):
            if dlat == 0 and dlon == 0:
                continue
            if not mask[base + (lon_idx + dlon) % NLON]:
                return True
    return False


def pearson_r(xs: List[float], ys: List[float]) -> float:
    """Pearson correlation (stdlib; empty / constant series -> 0.0)."""
    n = len(xs)
    if n == 0 or n != len(ys):
        return 0.0
    mx = sum(xs) / n
    my = sum(ys) / n
    sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    sxx = sum((x - mx) ** 2 for x in xs)
    syy = sum((y - my) ** 2 for y in ys)
    if sxx <= 0.0 or syy <= 0.0:
        return 0.0
    return sxy / math.sqrt(sxx * syy)


class PlanetStocks:
    """All Step 3 cell stocks + fields for one grid.

    Constructed ONLY from an EarthGrid (never from the seed
    artifact). Generation is deterministic in the grid arrays.
    """

    def __init__(self, grid) -> None:
        self.seed_version = grid.seed_version
        self.day = 0
        self._grid_mask = list(grid.mask)
        self._grid_elevation = list(grid.elevation)
        # Step 4 (J4): attached OceanWorld, or None. Set by
        # OceanWorld.__init__ at attach time; temperature_of's
        # ocean branch fail-fasts when no ocean is attached.
        self.ocean = None
        self._grid_coastline = list(grid.coastline)
        self.province: List[str] = ["normal"] * NCELLS
        self._gradient: List[float] = [0.0] * NCELLS
        self.seam_initial: Dict[str, List[float]] = {}
        self.seam_stock: Dict[str, List[float]] = {}
        self.known: Dict[str, List[bool]] = {}
        self.soil_stock: List[float] = [0.0] * NCELLS
        self.aquifer_stock: List[float] = [0.0] * NCELLS
        self.aquifer_drawdown_cum: List[float] = [0.0] * NCELLS
        self.heat_stock: List[float] = [0.0] * NCELLS
        self.geothermal_potential: List[float] = [0.0] * NCELLS
        self.fault_id: List[int] = [-1] * NCELLS
        self.vegetation_herbs: List[float] = [0.0] * NCELLS
        self.vegetation_fibre: List[float] = [0.0] * NCELLS
        self.forest_stock: List[float] = [0.0] * NCELLS
        self.wildlife_stock: List[float] = [0.0] * NCELLS
        self.herb_inventory: List[float] = [0.0] * NCELLS
        self.fibre_inventory: List[float] = [0.0] * NCELLS
        self.rain_proxy: List[float] = [0.0] * NCELLS
        self.climate_temp_sum: List[float] = [0.0] * NCELLS
        self.climate_rain_sum: List[float] = [0.0] * NCELLS
        self.climate_days: List[int] = [0] * NCELLS
        self.cloud: List[float] = [0.0] * NCELLS
        self.rainfall: List[float] = [0.0] * NCELLS
        self.plume: List[float] = [0.0] * NCELLS
        self.river_flow: List[float] = [0.0] * NCELLS
        self.flow_target: List[int] = list(range(NCELLS))
        self.floodplain: List[int] = [0] * NCELLS
        self.succession_stage: List[str] = ["grass"] * NCELLS
        self.succession_age: List[int] = [0] * NCELLS
        self.held_by_use: List[bool] = [False] * NCELLS
        # Step 5 (DI-6/GE-3, R5-3): stepped subsidence state
        # (from drawdown_cum, recomputed in step()), river
        # blockage flags, and DI-5 ash state (read by
        # temperature_of's ash term; written by DisasterWorld
        # with event documentation).
        self.subsidence_m: List[float] = [0.0] * NCELLS
        self.river_blocked: List[int] = [0] * NCELLS
        self.blocked_day: List[int] = [-1] * NCELLS
        self.ash_load: List[float] = [0.0] * NCELLS
        self.ash_day: List[int] = [-1] * NCELLS
        self.dam_factor: List[float] = [1.0] * NCELLS
        self.elevation_delta: List[float] = [0.0] * NCELLS
        self.elevation_change_diagnostic_m: List[float] = [0.0] * NCELLS
        self.starve_records: List[Tuple[int, str, str, str]] = []
        self.shortfall_events: List[Tuple[int, str, float, str, str]] = []
        self.town_cells: Dict[str, int] = {}
        self._generate(grid)

    # ---------------------------------------------------------- generation
    def _generate(self, grid) -> None:
        # Gradient + province from terrain only (index arithmetic,
        # no neighbour-list allocation — this loop runs 64,800x).
        for cell in range(NCELLS):
            elev = grid.elevation[cell]
            if elev is None:
                continue
            lat_idx, lon_idx = divmod(cell, NLON)
            grad = 0.0
            for dlat in (-1, 0, 1):
                nlat = lat_idx + dlat
                if nlat < 0 or nlat >= 180:
                    continue
                base = nlat * NLON
                for dlon in (-1, 0, 1):
                    if dlat == 0 and dlon == 0:
                        continue
                    ne = grid.elevation[base + (lon_idx + dlon) % NLON]
                    if ne is not None:
                        grad = max(grad, abs(elev - ne))
            self._gradient[cell] = grad
            if elev >= 2000.0 or grad >= 800.0:
                self.province[cell] = "high"
            elif elev < 200.0 and grad < 100.0:
                self.province[cell] = "low"
            else:
                self.province[cell] = "normal"
        for resource in SEAM_RESOURCES:
            self.seam_initial[resource] = [0.0] * NCELLS
            self.seam_stock[resource] = [0.0] * NCELLS
            self.known[resource] = [False] * NCELLS
        for cell in range(NCELLS):
            if not grid.is_land(cell):
                continue
            lat, _lon = cell_center(cell)
            mod = 0.8 + 0.4 * _md5_unit(f"planet:mod:{cell}")
            prov = self.province[cell]
            if prov == "high":
                iron, coal = 20000.0, 8000.0
            elif prov == "low":
                iron, coal = 4000.0, 6000.0
            else:
                iron, coal = 10000.0, 15000.0
            self.seam_initial["iron_ore"][cell] = iron * mod
            self.seam_initial["coal"][cell] = coal * mod
            self.seam_stock["iron_ore"][cell] = iron * mod
            self.seam_stock["coal"][cell] = coal * mod
            elev = grid.elevation[cell] or 0.0
            soil_frac = max(0.5, min(0.95, 0.85 - elev / 8000.0))
            soil_frac *= 0.8 + 0.4 * _md5_unit(f"planet:soil:{cell}")
            soil_frac = max(0.05, min(1.0, soil_frac))
            self.soil_stock[cell] = SOIL_S_MAX * soil_frac
            self.aquifer_stock[cell] = 10000.0 * (0.7 + 0.3 * _md5_unit(f"planet:aq:{cell}"))
            # Generation-time rainfall proxy: latitude band + seasonal
            # mean placeholder (NOT a climate label; EC-1 replaces it
            # with stepped fields once stepping starts).
            proxy = 3.0 + 1.2 * math.sin(2 * math.pi * (100 - 100) / 360.0)
            proxy = max(0.5, 3.5 - abs(lat) / 30.0)
            self.rain_proxy[cell] = proxy
            self.geothermal_potential[cell] = {"high": 1.0, "normal": 0.5, "low": 0.2}[prov]
            self.heat_stock[cell] = self.geothermal_potential[cell] * 10000.0
            k_h = self.carrying_capacity(cell, "herbs")
            k_f = self.carrying_capacity(cell, "fibre")
            k_fo = self.carrying_capacity(cell, "forest")
            self.vegetation_herbs[cell] = 0.6 * k_h
            self.vegetation_fibre[cell] = 0.6 * k_f
            self.forest_stock[cell] = 0.6 * k_fo
            self.wildlife_stock[cell] = 0.6 * 500.0 * (self.forest_stock[cell] / k_fo if k_fo > 0 else 0.0)
        # Fault systems: gradient-maxima cells, flood-filled into
        # connected systems (Q-B-3 constraint rule, stated here).
        def _is_local_max(c: int) -> bool:
            lat_idx, lon_idx = divmod(c, NLON)
            g = self._gradient[c]
            for dlat in (-1, 0, 1):
                nlat = lat_idx + dlat
                if nlat < 0 or nlat >= 180:
                    continue
                base = nlat * NLON
                for dlon in (-1, 0, 1):
                    if dlat == 0 and dlon == 0:
                        continue
                    if self._gradient[base + (lon_idx + dlon) % NLON] > g:
                        return False
            return True

        fault_cells = [c for c in range(NCELLS)
                       if grid.is_land(c) and self._gradient[c] >= 600.0
                       and _is_local_max(c)]
        seen = set()
        next_id = 0
        for start in fault_cells:
            if start in seen:
                continue
            stack = [start]
            seen.add(start)
            while stack:
                cur = stack.pop()
                self.fault_id[cur] = next_id
                for nb in neighbours(cur):
                    if nb in fault_cells and nb not in seen:
                        seen.add(nb)
                        stack.append(nb)
            next_id += 1
        # River routing: flow toward the lowest land neighbour
        # (simplified downhill proxy, stated); ocean cells are sinks.
        for cell in range(NCELLS):
            if not grid.is_land(cell):
                continue
            elev = grid.elevation[cell]
            if elev is None:
                continue
            best, best_elev = cell, elev
            lat_idx, lon_idx = divmod(cell, NLON)
            for dlat in (-1, 0, 1):
                nlat = lat_idx + dlat
                if nlat < 0 or nlat >= 180:
                    continue
                base = nlat * NLON
                for dlon in (-1, 0, 1):
                    if dlat == 0 and dlon == 0:
                        continue
                    nb = base + (lon_idx + dlon) % NLON
                    ne = grid.elevation[nb]
                    if ne is not None and grid.is_land(nb) and ne < best_elev:
                        best, best_elev = nb, ne
            self.flow_target[cell] = best
            # Floodplain (EC-4 spec): low elevation AND (coastline
            # cell OR a lower neighbour exists — i.e. water can
            # stand or arrive). Derivation rule, not a label.
            if elev < 150.0 and (grid.is_coastline(cell) or best != cell):
                self.floodplain[cell] = 1

    # ---------------------------------------------------------- readers
    def rainfall_factor(self, cell: int) -> float:
        """clamp(mean daily rain / 5.0, 0.2, 1.2); proxy before stepping."""
        if self.climate_days[cell] > 0:
            mean_rain = self.climate_rain_sum[cell] / self.climate_days[cell]
        else:
            mean_rain = self.rain_proxy[cell]
        return max(0.2, min(1.2, mean_rain / RAINFALL_REFERENCE))

    def soil_fraction(self, cell: int) -> float:
        return max(0.0, min(1.0, self.soil_stock[cell] / SOIL_S_MAX))

    def carrying_capacity(self, cell: int, kind: str) -> float:
        """K(cell) = K_base x soil_fraction x rainfall_factor x
        (0.75 + 0.25 x neighbour_vegetation_mean). Neighbour mean is
        over vegetation of the same kind; ocean neighbours count 0."""
        base = K_BASE[kind]
        veg = {"herbs": self.vegetation_herbs, "fibre": self.vegetation_fibre,
               "forest": self.forest_stock}[kind]
        mean_nb = _neighbour_mean(veg, cell) / base if base > 0 else 0.0
        return base * self.soil_fraction(cell) * self.rainfall_factor(cell) * (0.75 + 0.25 * mean_nb)

    def temperature_of(self, cell: int, day: int) -> float:
        """EC-1 land/ocean temperature for one cell on one day.

        Solar latitude term + seasonal term + elevation lapse +
        coastal moderation toward OC-1 SST (Step 4 replacement
        of the deleted placeholder; same 0.7/0.3 form, SST source
        = mean adjacent ocean cells' live SST) + day-keyed md5
        noise. NO greenhouse term (CO2 scoped out for v1, Q-S3-10).

        Step 4 (J4) fail-fast: an ocean-cell call without an
        attached ocean raises ValueError -- no silent
        placeholder resurrection, no fallback formula. The
        coastal blend applies only when an ocean is attached;
        without one the land temperature is unmoderated (the
        blend has no SST source once the placeholder is gone).
        """
        lat, _lon = cell_center(cell)
        doy = (day - 1) % 360 + 1
        seasonal = 8.0 * math.sin(2 * math.pi * (doy - 80) / 360.0)
        ocean = getattr(self, "ocean", None)
        if not self._grid_mask[cell]:
            if ocean is None:
                raise ValueError(
                    "temperature_of on ocean cell without an attached "
                    "ocean (Step 4 J4 fail-fast); attach an OceanWorld")
            return ocean.sst[cell]
        temp = 12.0 + seasonal - 0.20 * abs(lat)
        elev = self._grid_elevation[cell]
        if elev is not None:
            temp -= elev / 1000.0 * 6.5
        # Coastal moderation: blend toward OC-1 SST if any
        # neighbour is ocean and an ocean is attached.
        if ocean is not None and _any_ocean_neighbour(self._grid_mask, cell):
            sst_sum = 0.0
            sst_count = 0
            lat_idx = cell // NLON
            lon_idx = cell % NLON
            for dlat in (-1, 0, 1):
                nlat = lat_idx + dlat
                if nlat < 0 or nlat >= 180:
                    continue
                base = nlat * NLON
                for dlon in (-1, 0, 1):
                    if dlat == 0 and dlon == 0:
                        continue
                    nb = base + (lon_idx + dlon) % NLON
                    if not self._grid_mask[nb]:
                        sst_sum += ocean.sst[nb]
                        sst_count += 1
            if sst_count:
                temp = 0.7 * temp + 0.3 * (sst_sum / sst_count)
        # Step 5 (DI-5): ash cooling term. Peak -0.5 at fresh
        # deposit (load >= 1), 360-day half-life from deposit
        # day; land cells only (ash is never deposited on
        # ocean cells). Reads DisasterWorld's ash state.
        if self.ash_day[cell] >= 0:
            age = day - self.ash_day[cell]
            if age >= 0:
                temp -= 0.5 * min(1.0, self.ash_load[cell]) * (
                    0.5 ** (age / 360.0))
        noise = (_md5_unit(f"planet:temp:{cell}:{day}") - 0.5) * 3.0
        return temp + noise

    def rainfall_of(self, cell: int) -> float:
        """Stepped EC-1 rainfall for the current day (rain units/day)."""
        return self.rainfall[cell]

    def zone_reading(self, cell: int) -> str:
        """EC-2 derived reading (NOT a label): wet/dry + rain-shadow
        flag from stepped climate means + terrain + wind direction.
        No latitude-table assignment, no baseline attribute."""
        if self.climate_days[cell] == 0:
            return "unmeasured"
        mean_rain = self.climate_rain_sum[cell] / self.climate_days[cell]
        elev = self._grid_elevation[cell]
        shadow = False
        if elev is not None and elev >= 1000.0:
            # Rain shadow proxy: high cell whose western (upwind)
            # neighbour is higher still — the wind has already
            # rained out upwind. Readable from fields + terrain.
            lat_idx, lon_idx = cell_lat_lon(cell)
            west = lat_idx * NLON + (lon_idx - 1) % NLON
            we = self._grid_elevation[west]
            if we is not None and we > elev:
                shadow = True
        band = "wet" if mean_rain >= 3.0 else "dry"
        return band + ("+rain-shadow" if shadow else "")

    def grade(self, cell: int, resource: str) -> float:
        """Grade = remaining / initial, linear (tribunal-set form)."""
        initial = self.seam_initial[resource][cell]
        if initial <= 0.0:
            return 0.0
        return self.seam_stock[resource][cell] / initial

    def mine_output(self, cell: int, resource: str, capacity: float) -> float:
        """Output per operation-day scales with grade; below the
        0.10 floor output is 0 (starve-recorded by the caller)."""
        if self.grade(cell, resource) < GRADE_FLOOR:
            return 0.0
        return float(capacity) * self.grade(cell, resource)

    def formation_block_reason(self, cell: int, resource: str) -> Optional[str]:
        """Probe formation refusal: 'seam exhausted' at/below the
        floor, 'deposit unknown' before discovery, else None."""
        if resource in SEAM_RESOURCES:
            if not self.known[resource][cell]:
                return "deposit unknown — discovery required"
            if self.grade(cell, resource) < GRADE_FLOOR:
                return "seam exhausted"
            return None
        if resource == "timber":
            if self.forest_stock[cell] <= 0.0:
                return "forest exhausted"
            return None
        return None

    def water_scarcity(self, cell: int, population: float) -> float:
        """EC-4 reading: clamp(1 - aquifer / (pop x 1.0), 0, 1)."""
        if population <= 0:
            return 0.0
        return max(0.0, min(1.0, 1.0 - self.aquifer_stock[cell] / (population * 1.0)))

    def timber_scarcity(self, cell: int) -> float:
        """EC-3 reading, NEW denominator rule: forest K_base 1,000
        for grid towns. Unattached towns keep the legacy 5,000
        per-town seed denominator as a fallback (environment.py
        fallback, confirmed Q2; the fallback dies in Step 6)."""
        return max(0.0, min(1.0, 1.0 - self.forest_stock[cell] / K_BASE["forest"]))

    def utility_multiplier(self, cell: int, population: float) -> float:
        return 1.0 + 0.5 * self.water_scarcity(cell, population)

    def construction_multiplier(self, cell: int) -> float:
        return 1.0 + 0.4 * self.timber_scarcity(cell)

    def discovery_probability(self, cell: int, resource: str) -> float:
        """Ruled curve: p0 x province multiplier, capped at 0.50."""
        return min(DISCOVERY_CAP, DISCOVERY_P0 * DISCOVERY_MULTIPLIER[self.province[cell]])

    def discover(self, cell: int, resource: str, draw: float) -> bool:
        """One independent probe: draw in [0,1). Reveals the deposit
        (knowledge) without touching truth. Cost NOT applied here:
        the costed activity awaits filing confirmation (see header).
        """
        if self.known[resource][cell]:
            return True
        if draw < self.discovery_probability(cell, resource):
            self.known[resource][cell] = True
            return True
        return False

    # ---------------------------------------------------------- writers
    # GE-1 writer contract, transposed from adjust_resource verbatim:
    # reason + actor required; refusal-backstop on negative unless
    # allow_shortfall; starve recorded, never silent.
    def extract_cell_stock(self, cell: int, resource: str, amount: float,
                           reason: str, actor: str,
                           allow_shortfall: bool = False) -> float:
        """Decrement a cell seam stock by the CAPPED output (Q-PR-8
        throttle-primary). Returns the amount actually decremented.
        This is the ONE live decrement site for seam resources."""
        if not reason or not actor:
            raise ValueError("extract_cell_stock requires reason and actor")
        stock = self.seam_stock[resource]
        new_value = stock[cell] - float(amount)
        if new_value < 0.0 and not allow_shortfall:
            raise ValueError(
                f"extract_cell_stock refused: {resource} would go negative "
                f"({new_value}) at cell {cell}; pass allow_shortfall=True "
                f"with reason={reason!r} actor={actor!r} to apply it explicitly")
        if new_value < 0.0:
            self.shortfall_events.append((cell, resource, float(amount), reason, actor))
        stock[cell] = new_value
        return float(amount)

    def harvest_vegetation(self, cell: int, kind: str, amount: float,
                           reason: str, actor: str,
                           allow_shortfall: bool = False) -> float:
        """Gathering writer (ruling 9, GE-1 pattern): moves wild
        vegetation into the harvested inventory. Throttle-primary:
        callers pass the capped harvest, never uncapped demand."""
        if not reason or not actor:
            raise ValueError("harvest_vegetation requires reason and actor")
        veg = self.vegetation_herbs if kind == "herbs" else self.vegetation_fibre
        inv = self.herb_inventory if kind == "herbs" else self.fibre_inventory
        capped = min(float(amount), veg[cell])
        if capped < float(amount):
            self.starve_records.append((cell, kind, "harvest throttled by vegetation", actor))
        new_value = veg[cell] - capped
        if new_value < 0.0 and not allow_shortfall:
            raise ValueError("harvest_vegetation refused: negative vegetation")
        veg[cell] = new_value
        inv[cell] += capped
        return capped

    def consume_inventory(self, cell: int, kind: str, amount: float,
                          reason: str, actor: str,
                          allow_shortfall: bool = False) -> float:
        """Inventory decrement (the TRANSFORMS-consumption side of
        ruling 9's identity: stock change = harvest - consumption).
        No daily consumption POINT exists in the enterprise step
        (Q5 finding, logged intermediate-inputs gap) — this writer
        is the probe-level consumption site, and the enterprise
        consumption point is deferred to that gap's build."""
        if not reason or not actor:
            raise ValueError("consume_inventory requires reason and actor")
        inv = self.herb_inventory if kind == "herbs" else self.fibre_inventory
        new_value = inv[cell] - float(amount)
        if new_value < 0.0 and not allow_shortfall:
            raise ValueError("consume_inventory refused: negative inventory")
        if new_value < 0.0:
            self.shortfall_events.append((cell, kind, float(amount), reason, actor))
        inv[cell] = new_value
        return float(amount)

    def harvest_forest(self, cell: int, amount: float,
                       reason: str, actor: str) -> float:
        """Forestry writer (ruling 9, GE-1 pattern): the ONE timber
        decrement site for grid towns. Throttle-primary: callers
        pass the capped harvest; exhaustion is starve-recorded."""
        if not reason or not actor:
            raise ValueError("harvest_forest requires reason and actor")
        capped = min(float(amount), self.forest_stock[cell])
        if capped < float(amount):
            self.starve_records.append((cell, "timber", "harvest throttled by forest stock", actor))
        self.forest_stock[cell] -= capped
        return capped

    def draw_aquifer(self, cell: int, amount: float, reason: str, actor: str,
                     allow_shortfall: bool = False) -> float:
        """Shared-aquifer writer (EC-4/GE-3, one stock). Drawdown is
        cumulated for the Step 5 subsidence inheritance."""
        if not reason or not actor:
            raise ValueError("draw_aquifer requires reason and actor")
        new_value = self.aquifer_stock[cell] - float(amount)
        if new_value < 0.0 and not allow_shortfall:
            raise ValueError("draw_aquifer refused: negative aquifer")
        if new_value < 0.0:
            self.shortfall_events.append((cell, "aquifer", float(amount), reason, actor))
        self.aquifer_stock[cell] = new_value
        self.aquifer_drawdown_cum[cell] += float(amount)
        return float(amount)

    def degrade_soil(self, cell: int, intensive: bool = True) -> None:
        """Intensive-use soil loss (k_d); fallow recovery runs in
        step() at k_f. Bedrock floor bounds the runaway case."""
        if intensive:
            self.soil_stock[cell] = max(
                SOIL_BEDROCK_FLOOR,
                self.soil_stock[cell] * (1.0 - SOIL_K_D))

    def apply_elevation_change(self, cell: int, delta_m: float,
                               reason: str, actor: str) -> None:
        """THE single elevation-write protocol (Step 3 establishes,
        Step 4 adopts). Records the delta on this object's WORKING
        elevation copy (the Step 1 grid's static array is never
        mutated — it is generation output) and recomputes river
        routing + floodplain for the changed cell and its
        neighbours (A11's stated recompute trigger). Step 3
        itself makes no live call to this function."""
        if not reason or not actor:
            raise ValueError("apply_elevation_change requires reason and actor")
        self.elevation_delta[cell] += float(delta_m)
        base_elev = self._grid_elevation[cell]
        self._grid_elevation[cell] = (base_elev if base_elev is not None else 0.0) + float(delta_m)
        affected = [cell]
        lat_idx, lon_idx = divmod(cell, NLON)
        for dlat in (-1, 0, 1):
            nlat = lat_idx + dlat
            if nlat < 0 or nlat >= 180:
                continue
            base = nlat * NLON
            for dlon in (-1, 0, 1):
                if dlat == 0 and dlon == 0:
                    continue
                affected.append(base + (lon_idx + dlon) % NLON)
        for c in affected:
            if not self._grid_mask[c]:
                continue
            elev = self._grid_elevation[c]
            if elev is None:
                continue
            best, best_elev = c, elev
            clat, clon = divmod(c, NLON)
            for dlat in (-1, 0, 1):
                nlat = clat + dlat
                if nlat < 0 or nlat >= 180:
                    continue
                nbase = nlat * NLON
                for dlon in (-1, 0, 1):
                    if dlat == 0 and dlon == 0:
                        continue
                    nb = nbase + (clon + dlon) % NLON
                    ne = self._grid_elevation[nb]
                    if ne is not None and self._grid_mask[nb] and ne < best_elev:
                        best, best_elev = nb, ne
            self.flow_target[c] = best
            self.floodplain[c] = 1 if (elev < 150.0
                                       and (self._grid_coastline[c] == 1
                                            or best != c)) else 0

    def set_dam(self, cell: int, retention: float) -> None:
        """Dam operation on a river path (EC-4): downstream flow is
        multiplied by (1 - retention). Retention in [0, 1]."""
        if not 0.0 <= retention <= 1.0:
            raise ValueError("dam retention must be in [0, 1]")
        self.dam_factor[cell] = 1.0 - retention

    def subsidence_diagnostic_m(self, cell: int) -> float:
        """Step 5 inheritance value ONLY: min(10, 0.000002 x cum
        drawdown). Not a Step 3 acceptance value; elevation does
        not move in Step 3."""
        return min(SUBSIDENCE_CAP_M,
                   SUBSIDENCE_COEF_M_PER_UNIT * self.aquifer_drawdown_cum[cell])

    # ---------------------------------------------------------- stepping
    def step(self, day: Optional[int] = None) -> None:
        """Advance one day (or jump to an explicit day — the
        EnvironmentWorld passes its own day so the two clocks stay
        in sync; fields are day-keyed, so a jump reproduces the
        same values as stepping through). Full-grid cost is the
        A14 field-layer measurement."""
        if day is None:
            self.day += 1
        else:
            self.day = int(day)
        # --- EC-1 cloud advection + rainout (advected noise) ---
        old_cloud = self.cloud
        new_cloud = [0.0] * NCELLS
        for cell in range(NCELLS):
            lat_idx, lon_idx = divmod(cell, NLON)
            west = lat_idx * NLON + (lon_idx - 1) % NLON
            advected = 0.7 * old_cloud[west] + 0.3 * old_cloud[cell]
            if self._grid_mask[cell]:
                # Land: rain out, cloud decays.
                rain = advected * 5.0
                new_cloud[cell] = advected * 0.6
                self.rainfall[cell] = rain
            else:
                # Ocean: cloud forms from a pure latitude warmth
                # factor — NOT the SST placeholder. Q-S3-3 allows
                # exactly two placeholder readers (ocean-cell
                # temperature, coastal moderation), and this is
                # not one of them. Formation is a small daily
                # increment (0.1x) against advection decay at
                # CLOUD_DECAY 0.95, so the ocean background settles
                # at equilibrium 0.1f/0.05 = 2f, i.e. ~0.4 at the
                # equator (warmth ~1.0) and ~0.014 near the poles
                # (warmth ~0.036) — rather than saturating to 1.0,
                # which would erase every front signal.
                lat, _lon = cell_center(cell)
                warmth = max(0.0, 1.0 - 0.30 * abs(lat) / 28.0)
                formation = 0.20 * warmth
                new_cloud[cell] = min(1.0, advected * CLOUD_DECAY + formation * 0.1)
                self.rainfall[cell] = 0.0
        self.cloud = new_cloud
        # --- EC-1 temperature/rainfall climate accumulation + river flow ---
        new_flow = [0.0] * NCELLS
        for cell in range(NCELLS):
            if self._grid_mask[cell]:
                self.climate_temp_sum[cell] += self.temperature_of(cell, self.day)
                self.climate_rain_sum[cell] += self.rainfall[cell]
                self.climate_days[cell] += 1
                # Soil formation: slow approach toward S_max at k_f.
                self.soil_stock[cell] += (SOIL_S_MAX - self.soil_stock[cell]) * SOIL_K_F
                # Vegetation regrowth toward K at k_r. K is inlined
                # here (soil_fraction + rainfall_factor computed
                # once per cell, not once per kind) — same formula
                # as carrying_capacity(), which remains the reader.
                sf = self.soil_stock[cell] / SOIL_S_MAX
                if sf > 1.0:
                    sf = 1.0
                elif sf < 0.0:
                    sf = 0.0
                rf = self.rainfall_factor(cell)
                k_fo = 0.0
                for kind, veg, base in (("herbs", self.vegetation_herbs, K_BASE["herbs"]),
                                        ("fibre", self.vegetation_fibre, K_BASE["fibre"]),
                                        ("forest", self.forest_stock, K_BASE["forest"])):
                    mean_nb = _neighbour_mean(veg, cell) / base if base > 0 else 0.0
                    k = base * sf * rf * (0.75 + 0.25 * mean_nb)
                    if kind == "forest":
                        k_fo = k
                    veg[cell] += (k - veg[cell]) * VEGETATION_K_R
                # Wildlife follows forest (A10 propagation leg).
                frac = self.forest_stock[cell] / k_fo if k_fo > 0 else 0.0
                k_w = 500.0 * frac * self.soil_fraction(cell)
                self.wildlife_stock[cell] += (k_w - self.wildlife_stock[cell]) * 0.02
                # Succession: held land holds its stage.
                if not self.held_by_use[cell]:
                    self.succession_age[cell] += 1
                    stage = self.succession_stage[cell]
                    if stage == "grass" and self.succession_age[cell] >= T_GRASS_DAYS:
                        self.succession_stage[cell] = "scrub"
                        self.succession_age[cell] = 0
                    elif stage == "scrub" and self.succession_age[cell] >= T_SCRUB_DAYS:
                        self.succession_stage[cell] = "forest"
                        self.succession_age[cell] = 0
            # River flow: rain-driven inflow routed to flow_target,
            # decayed, dam-multiplied (stated lag: flow responds
            # over following days, not instantly).
            target = self.flow_target[cell]
            new_flow[target] += self.rainfall[cell] * 2.0 * self.dam_factor[cell]
        for cell in range(NCELLS):
            self.river_flow[cell] = 0.7 * self.river_flow[cell] + new_flow[cell]
        # --- EC-5 plume: advect east, decay 3%, washout 0.3/rain ---
        old_plume = self.plume
        new_plume = [0.0] * NCELLS
        for cell in range(NCELLS):
            lat_idx, lon_idx = divmod(cell, NLON)
            west = lat_idx * NLON + (lon_idx - 1) % NLON
            advected = 0.7 * old_plume[west] + 0.3 * old_plume[cell]
            new_plume[cell] = max(0.0, advected * (1.0 - PLUME_DECAY)
                                  - self.rainfall[cell] * PLUME_WASHOUT)
        self.plume = new_plume
        # Step 5 (R5-3): subsidence state steps here, from the
        # same drawdown accounting that owns the aquifer (single
        # writer). Elevation does NOT move from subsidence (O-4
        # deferred); DI-6 reads this state for episodes.
        for cell in range(NCELLS):
            self.subsidence_m[cell] = min(
                SUBSIDENCE_CAP_M,
                SUBSIDENCE_COEF_M_PER_UNIT * self.aquifer_drawdown_cum[cell])

    def copy(self) -> "PlanetStocks":
        """Deep copy of all list/dict state (generation is ~2s, a
        copy is ~0.4s). Used by tests for control-vs-treatment
        comparisons (e.g. dammed vs undammed) and by A13 resume
        proofs; never a second stock per thing in a live run."""
        new = object.__new__(PlanetStocks)
        for key, value in self.__dict__.items():
            if isinstance(value, list):
                setattr(new, key, list(value))
            elif isinstance(value, dict):
                setattr(new, key, {k: (list(v) if isinstance(v, list) else v)
                                   for k, v in value.items()})
            else:
                setattr(new, key, value)
        return new

    def add_plume(self, cell: int, amount: float) -> None:
        """Emission source add (EC-5): industry/transport/
        construction of the town mapped to this cell."""
        self.plume[cell] = min(100.0, self.plume[cell] + float(amount))

    # ---------------------------------------------------------- summary
    def summary_record(self) -> Dict[str, Any]:
        """Named summary/reference fields for the JSON snapshot
        (Q-5 pattern): totals + fingerprint per family, NEVER full
        64,800-cell arrays."""
        totals = {
            "seam_total": {r: round(sum(self.seam_stock[r]), 3) for r in SEAM_RESOURCES},
            "seam_known_total": {r: round(sum(self.seam_stock[r][c] for c in range(NCELLS)
                                              if self.known[r][c]), 3)
                                 for r in SEAM_RESOURCES},
            "soil_total": round(sum(self.soil_stock), 3),
            "aquifer_total": round(sum(self.aquifer_stock), 3),
            "forest_total": round(sum(self.forest_stock), 3),
            "vegetation_herb_total": round(sum(self.vegetation_herbs), 3),
            "vegetation_fibre_total": round(sum(self.vegetation_fibre), 3),
            "herb_inventory_total": round(sum(self.herb_inventory), 3),
            "fibre_inventory_total": round(sum(self.fibre_inventory), 3),
            "wildlife_total": round(sum(self.wildlife_stock), 3),
            "fault_cells": sum(1 for v in self.fault_id if v >= 0),
            "floodplain_cells": sum(self.floodplain),
            "day": int(self.day),
            "seed_version": self.seed_version,
        }
        fingerprint = hashlib.md5(
            repr(sorted(totals.items())).encode("utf-8")).hexdigest()
        return {"families": totals, "fingerprint": fingerprint}


def generate_planet_stocks(grid) -> PlanetStocks:
    """Build PlanetStocks from an EarthGrid (generation only)."""
    return PlanetStocks(grid)


def planet_stocks_of(world):
    """Accessor mirroring checkpoint.grid_of: PlanetStocks attached
    to a world, or None when the world carries none."""
    return getattr(world, "planet_stocks", None)


def _is_current_ocean(ps, cell: int, sea_level_m: float) -> bool:
    """Current-ocean membership for one cell (Step 4 tribunal ruling 1).

    Ocean = working-mask ocean cells PLUS working-mask land cells
    whose working elevation is below current sea level (drowned).
    Reads the WORKING copies only; the Step 1 static arrays are
    never consulted here, and the stored seed coastline is never
    read as current coast (C-PL-12).
    """
    if not ps._grid_mask[cell]:
        return True
    elev = ps._grid_elevation[cell]
    return elev is not None and elev < sea_level_m


def is_current_coast(ps, cell: int, sea_level_m: float) -> bool:
    """Derived current-coast reading for one cell (Step 4 tribunal
    ruling 1, RQ-9 Option M).

    A cell is current coast when it is current LAND (not current
    ocean by _is_current_ocean) and at least one of its 8 neighbours
    is current ocean. Neighbourhood is the module's 8-neighbour
    convention (see _any_ocean_neighbour); longitude wraps, latitude
    does not. sea_level_m is on the Step 1 elevation datum; OC-2
    passes its stepped sea_level_m, RQ-9 probes pass explicit values.
    """
    if _is_current_ocean(ps, cell, sea_level_m):
        return False
    lat_idx = cell // NLON
    lon_idx = cell % NLON
    for dlat in (-1, 0, 1):
        nlat = lat_idx + dlat
        if nlat < 0 or nlat >= NLAT:
            continue
        base = nlat * NLON
        for dlon in (-1, 0, 1):
            if dlat == 0 and dlon == 0:
                continue
            nb = base + (lon_idx + dlon) % NLON
            if _is_current_ocean(ps, nb, sea_level_m):
                return True
    return False


def current_coast_cells(ps, sea_level_m: float) -> set:
    """All current-coast cells for a sea level (Step 4 ruling 1).

    Derived from working mask + working elevation + sea level on
    every call; nothing is cached, so a mask or elevation change
    (erosion, sea-level move) changes the reading immediately.
    """
    return {c for c in range(NCELLS) if is_current_coast(ps, c, sea_level_m)}
