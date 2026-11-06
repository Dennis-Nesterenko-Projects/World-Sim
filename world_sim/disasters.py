"""Step 5 disaster layer (DI-1–DI-7 + shared damage path + X-1 records).

Earth foundations programme, Step 5 (tribunal R5-1–R5-11, filing
CONFIRMED 2026-10-28 on master 0f5c97d). This module is a DRIVER
layer: it supplies magnitude + falloff + affected cells; the shared
damage path below supplies facility / housing / population effects.
No DI leg invents a second damage function (think-tank U-8).

Placement: DisasterWorld.step(day) runs AFTER ocean.step() in
EnvironmentWorld.step() (R5-11(e)). It needs same-day SST + sea
level + storm state; damage is dated the same day and facility
effects are visible at the next town step (a stated lag).

Attach (gate-1 verified, NO blocker): mirrors OceanWorld exactly.
``disasters_of(world)`` reads ``world.disasters`` (getattr, None
when absent); the attacher sets the attribute directly, exactly as
``checkpoint.attach_ocean`` sets ``world.ocean``. DisasterWorld
also sets ``planet_stocks.disasters = self`` at construction
(dynamic attribute, same pattern as ``planet_stocks.ocean``).
No simulation.py / world_factory.py / wrap-chain-top edit is
needed or made. Worlds without an attached DisasterWorld step
exactly as before (the environment insertion is a no-op).

Filed values (tribunal-set, step5-filing-confirmation.md §1):
DI-1: STRESS_LOAD 0.01/day, THRESHOLD 10.0, RESIDUAL 1.0,
  MAG = 5.0 + log10(1 + released),
  shaking = MAG - 1.2*log10(1 + d) + SOIL_AMP 0.3 (floodplain),
  aftershocks min(10, floor(released/3)).
DI-3: SST_GEN 24.0, band 5-30 deg, SHEAR_STORM <= 2.0,
  intensity (SST - SST_GEN) x days capped 30,
  decay x0.8 land / x0.7 cold water.
  Surge: 0.10 x INTENSITY + 0.30 x tide_range x SHALLOW.
  storm_history: 0.95/day decay + 0.01 x sum(landfall surge).
DI-2: speed sqrt(9.81 x depth) x 86400 / 111000 capped 160
  cells/day; shoaling (h_deep/h_shallow)^(1/4) capped x4;
  tsunamigenic proxy MAG >= 6.5 + ocean source cells;
  H0 = 2.0 x max(0, MAG - 6.5); landslide H0 = 0.02 x V^(1/4),
  SLIDE_DEPTH 2.0 m.
DI-4: SHEAR = mean neighbour |dT| + 0.001 x mean|delev|,
  SHEAR_TORNADO 2.5, INSTABILITY = T30 - T365 threshold 3.0,
  moisture R30 >= 1.0, slope suppression <= 10 deg,
  path 1 + floor(INSTABILITY/2) cells, width 1.
DI-5 (probe cells only; live placement OPEN O-1):
  MAGMA_FILL 0.01/day, ERUPTION_PRESSURE 100.0,
  VEI_proxy = log10(1 + released), LAVA 2 cells/day at +50 m
  via apply_elevation_change actor "DI-5", lava land lag D->D+1,
  ash cooling peak -0.5 with 360-day half-life,
  SOIL_DELAY 720 days at soil += 100 x ash_load,
  held_by_use cleared on covered cells.
DI-6: slope >= 10 deg + (R30 >= 4.0 OR quake >= 5.0 OR
  subsidence episode), DEBRIS_CELLS 5, BREACH_DAYS 30,
  subsidence_m = min(10.0, 0.000002 x drawdown_cum).
DI-7: DRYNESS = clamp(0.5 x (T30_anom/8) + 0.5 x (1 - R30/5.0),
  0, 1) >= 0.6, FUEL forest_stock >= 250,
  SPREAD 3 cells/day eastward bias + upslope preference.
Building-code bands: 0.10 -> 1.00, 0.20 -> 0.85, 0.30 -> 0.70.
Loss amount = condition_delta x total_units x BASE_RENT x 240.
TownStock.condition single writer, floor 0.10.
Loss types: disaster_quake/tsunami/hurricane/tornado/eruption/
  slide/wildfire/flood.
Displacement ADOPTS conflict.make_displaced_group; output penalty
ADOPTS the war numeric form as a NEW per-town accumulator
(0.25/day at x0.75).

DESIGN filings (builder-filed here, labelled DESIGN, for the
verifier to adjudicate — none of these is presented as a
tribunal-set or measured value):
D-DMG damage form: condition_delta = min(0.50,
  0.10 x max(0, severity)) x band_multiplier, where severity is
  the kind's filed magnitude measure (shaking, surge, height,
  intensity index). Cap = half a stock's condition per event-day.
D-DIST shaking distance d is in KM: Chebyshev cell distance x
  111.0 (the 111000 m/cell scale used by DI-2's speed formula).
D-SHALLOW: SHALLOW = 1 / (1 + depth/200), depth =
  max(0, -bathymetry); surge amplifies in shallow water.
D-T365: T365 is PlanetStocks' stepped climate mean
  (climate_temp_sum / climate_days); before day 365 it is a
  shorter-window mean (stated limitation, R5-11(c) "stepped
  means" wording).
D-GENESIS-P genesis noise gates (day-keyed md5 draws):
  storm < 0.0002, tornado < 0.0005, slide < 0.01,
  wildfire ignition < 0.01 per eligible cell per day.
D-LAVA-BUDGET: lava covers floor(released/10) cells total,
  advancing 2 cells/day.
D-ASH-PLUME: ash falls on the vent cell + an eastward run of
  2 + floor(VEI) cells, ash_load = VEI each, land cells only;
  ash clears when its soil enrichment lands at +720 days.
D-AFTERSHOCK: count min(10, floor(released/3)); aftershock on
  day +t has magnitude MAG - log10(1+t).
D-STORM-DEATH: a storm with intensity < 0.5 dissipates.
D-WAVE-AGE: a wave older than 30 days dissipates (safety bound;
  never binds at filed speeds on a 360-wide grid).
D-TORNADO-INT: recorded intensity index = SHEAR + INSTABILITY
  (an index, not a Fujita scale). Tornado season = Spring +
  Summer in the cell's hemisphere.
D-SNOWPACK (avalanche gate, filed before this leg codes per
  the filing confirmation's exception): grid-scale slope
  threshold 10 deg (the filed DI-6 value, grid-scale atan
  derivation per the DI-4 precedent) AND snowpack proxy =
  elevation >= 1500 m AND T30 <= 0 degC AND cold season
  (Winter in the cell's hemisphere). No snowpack field exists;
  the proxy gates the leg, it does not measure snow.
D-SUB-BAND: a subsidence episode is a 1 m band crossing
  (floor(subsidence_m) increases).
D-RIVER-CELL: a river cell is a cell with river_flow > 0.0.
D-DISPLACED: displaced persons =
  round(occupied_units x 4.0 x condition_delta),
  4.0 = housing.HOUSEHOLD_SIZE (cited, not imported).
D-WRITES: ash deposit, river flags, and soil enrichment write
  PlanetStocks state directly with reason/actor recorded in
  the event record. No soil-writer method exists in
  planet_stocks.py; a disciplined soil writer is a named
  follow-up, not a silently assumed system.
D-FACILITY: no facility objects are reachable from this layer,
  so the facility-damage channel is recorded as UNACCOUNTED
  in v1 (X-1 acceptance (c): the record SAYS SO), never
  silently zero.

Limitations (stated, not hidden):
- Ash cooling reads on land cells only (temperature_of's ash
  term); ocean-cell ash is never deposited.
- Facility damage is unaccounted (see D-FACILITY).
- T365 before day 365 is a shorter-window mean (see D-T365).
- Live volcano placement is OPEN O-1: DI-5 runs on probe
  cells only (test fixtures, never seed data, never read by
  live code paths outside this module's probe API).
- No Step 6 gates are wired here (R5-10/R5-11(l) boundary).
- Melt attribution is reporting-only (R5-9): every leg reads
  TOTAL sea_level_m; no leg branches on melt vs thermal.
- Scale-and-path boundary (R5-11(a)): only PLACE events
  (cells/facilities/town stock through this path) enter it.
  Single-person incidents have no event kind here and cannot
  enter: _new_event rejects unknown kinds.
"""

from __future__ import annotations

import hashlib
import math
from collections import deque
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from world_sim.conflict import make_displaced_group
from world_sim.earth_grid import NCELLS, NLON, cell_center

# ---------------------------------------------------------------- filed
STRESS_LOAD = 0.01
STRESS_THRESHOLD = 10.0
STRESS_RESIDUAL = 1.0
SOIL_AMP = 0.3
SST_GEN = 24.0
STORM_LAT_MIN = 5.0
STORM_LAT_MAX = 30.0
SHEAR_STORM_MAX = 2.0
STORM_INTENSITY_CAP = 30.0
STORM_DECAY_LAND = 0.8
STORM_DECAY_COLD = 0.7
STORM_HISTORY_DECAY = 0.95
STORM_HISTORY_COEF = 0.01
WAVE_SPEED_CAP = 160.0
SHOAL_CAP = 4.0
TSUNAMI_MAG_MIN = 6.5
SLIDE_DEPTH_M = 2.0
SHEAR_TORNADO_MIN = 2.5
INSTABILITY_MIN = 3.0
TORNADO_MOISTURE_MIN = 1.0
TORNADO_SLOPE_MAX_DEG = 10.0
MAGMA_FILL = 0.01
ERUPTION_PRESSURE = 100.0
LAVA_RATE_CELLS_DAY = 2
LAVA_LIFT_M = 50.0
ASH_COOLING_PEAK = 0.5
ASH_HALF_LIFE_DAYS = 360.0
ASH_SOIL_DELAY_DAYS = 720
ASH_SOIL_PER_LOAD = 100.0
SLIDE_SLOPE_MIN_DEG = 10.0
SLIDE_RAIN_MIN = 4.0
SLIDE_QUAKE_MIN = 5.0
DEBRIS_CELLS = 5
BREACH_DAYS = 30
SUBSIDENCE_COEF = 0.000002
SUBSIDENCE_CAP_M = 10.0
DRYNESS_MIN = 0.6
FUEL_MIN = 250.0
FIRE_SPREAD_CELLS_DAY = 3
FIRE_BURN_PER_DAY = 50.0
CONDITION_FLOOR = 0.10
CONDITION_DELTA_CAP = 0.50
CONDITION_DELTA_SCALE = 0.10
BASE_RENT_CITED = 2.50  # housing.BASE_RENT, cited not imported
HOUSEHOLD_SIZE_CITED = 4.0  # housing.HOUSEHOLD_SIZE, cited
LOSS_YEAR_MULTIPLIER = 240.0
OUTPUT_PENALTY_PER_DAY = 0.25  # war numeric form, per-town accumulator
OUTPUT_MULTIPLIER_ACTIVE = 0.75
BUILDING_CODE_BANDS = {0.10: 1.00, 0.20: 0.85, 0.30: 0.70}
LOSS_TYPES = (
    "disaster_quake", "disaster_tsunami", "disaster_hurricane",
    "disaster_tornado", "disaster_eruption", "disaster_slide",
    "disaster_wildfire", "disaster_flood",
)
KIND_TO_LOSS = {
    "quake": "disaster_quake", "tsunami": "disaster_tsunami",
    "hurricane": "disaster_hurricane", "tornado": "disaster_tornado",
    "eruption": "disaster_eruption", "slide": "disaster_slide",
    "wildfire": "disaster_wildfire", "flood": "disaster_flood",
    "subsidence": None, "drought": None,
}
KNOWN_KINDS = tuple(KIND_TO_LOSS.keys())
# DESIGN filings (see module header).
GENESIS_P_STORM = 0.0002
GENESIS_P_TORNADO = 0.0005
GENESIS_P_SLIDE = 0.01
GENESIS_P_FIRE = 0.01
STORM_DEATH_INTENSITY = 0.5
WAVE_MAX_AGE_DAYS = 30
AVALANCHE_ELEV_MIN_M = 1500.0
AVALANCHE_TEMP_MAX = 0.0
FLOOD_DAMAGE_SEVERITY = 2.0
WILDFIRE_DAMAGE_SEVERITY = 2.0
LAVA_DAMAGE_SEVERITY = 5.0
DAMAGE_SHAKING_FLOOR = 2.0
QUAKE_DAMAGE_CELLS_MIN_MAG = 5.0
TSUNAMI_SOURCE_RADIUS_CELLS = 5
CELL_KM = 111.0
SHALLOW_SCALE_M = 200.0

# Seasons mirror environment.SEASONS (Spring 1-90, Summer 91-180,
# Autumn 181-270, Winter 271-360) without importing environment
# (environment imports this module for the step insertion).
_SEASONS = (("Spring", 1, 90), ("Summer", 91, 180),
            ("Autumn", 181, 270), ("Winter", 271, 360))


def disasters_of(world):
    """Accessor mirroring ocean_of: the attached DisasterWorld,
    or None. A world with no disasters layer simply has no
    ``disasters`` attribute."""
    return getattr(world, "disasters", None)


def housing_stocks_of(world):
    """TownStock mapping reachable from a world, or {}.

    Walks the wrap chain's ``base`` links for an object with a
    ``housing`` attribute (the emergency._find pattern). Worlds
    whose chain holds no housing get cells-only records.
    """
    obj = getattr(world, "base", None)
    seen = set()
    while obj is not None and id(obj) not in seen:
        seen.add(id(obj))
        housing = getattr(obj, "housing", None)
        if housing is not None:
            return getattr(housing, "stocks", {}) or {}
        obj = getattr(obj, "base", None)
    return {}


def band_multiplier(code_value: float) -> float:
    """Building-code value -> damage multiplier band (filed)."""
    return BUILDING_CODE_BANDS.get(round(float(code_value), 2), 1.00)


def clamp(x: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, x))


def _md5_unit(key: str) -> float:
    digest = hashlib.md5(key.encode("utf-8")).hexdigest()
    return int(digest[:8], 16) / 0xFFFFFFFF


def _neighbours(cell: int):
    """8-neighbour cell ids (lon wraps; lat clamps at the poles).
    Same geometry as ocean._neighbours, defined locally so this
    module does not import ocean's private helper."""
    lat_idx, lon_idx = divmod(cell, NLON)
    for dlat in (-1, 0, 1):
        nlat = lat_idx + dlat
        if nlat < 0 or nlat >= 180:
            continue
        base = nlat * NLON
        for dlon in (-1, 0, 1):
            if dlat == 0 and dlon == 0:
                continue
            yield base + (lon_idx + dlon) % NLON


def _season_of(doy: int, lat: float) -> str:
    """Season name for a day-of-year in a cell's hemisphere
    (southern seasons mirror northern by 180 days)."""
    shifted = doy if lat >= 0 else (doy + 180 - 1) % 360 + 1
    for name, lo, hi in _SEASONS:
        if lo <= shifted <= hi:
            return name
    return "Spring"


def _shear(temps, elevs, mask, cell: int) -> float:
    """Derived shear proxy (R5-11(c)): mean neighbour |dT| +
    0.001 x mean|delev|. Elevation contrast counts only where
    both cells are land; ocean/land pairs contribute 0 there."""
    t0 = temps[cell]
    dt_sum = 0.0
    de_sum = 0.0
    n = 0
    for nb in _neighbours(cell):
        dt_sum += abs(temps[nb] - t0)
        if mask[cell] and mask[nb]:
            de_sum += abs(elevs[nb] - elevs[cell])
        n += 1
    if n == 0:
        return 0.0
    return dt_sum / n + 0.001 * (de_sum / n)


def _slope_deg(elevs, mask, cell: int) -> float:
    """Grid-scale slope in degrees (DI-4 precedent): atan of the
    max neighbour elevation contrast over 111000 m. Land cells
    only; ocean neighbours are skipped."""
    if not mask[cell]:
        return 0.0
    e0 = elevs[cell]
    if e0 is None:
        return 0.0
    best = 0.0
    for nb in _neighbours(cell):
        if not mask[nb] or elevs[nb] is None:
            continue
        best = max(best, abs(elevs[nb] - e0))
    return math.degrees(math.atan(best / 111000.0))


def _dryness(t30_anom: float, r30: float) -> float:
    """Filed DI-7 dryness derivation."""
    return clamp(0.5 * (t30_anom / 8.0) + 0.5 * (1.0 - r30 / 5.0),
                 0.0, 1.0)


def _surge_m(intensity: float, tide_range: float, depth: float) -> float:
    """Filed DI-3 surge form with the D-SHALLOW filing."""
    shallow = 1.0 / (1.0 + max(0.0, depth) / SHALLOW_SCALE_M)
    return 0.10 * intensity + 0.30 * tide_range * shallow


def _shaking(mag: float, d_km: float, floodplain: bool) -> float:
    """Filed DI-1 shaking form (d in km, see D-DIST)."""
    return mag - 1.2 * math.log10(1.0 + d_km) + (SOIL_AMP if floodplain else 0.0)


def _shoal_factor(d_deep: float, d_shallow: float) -> float:
    """Filed DI-2 shoaling form, capped x4."""
    return min(SHOAL_CAP, (max(1.0, d_deep) / max(1.0, d_shallow)) ** 0.25)


def _wave_speed_cells(depth: float) -> float:
    """Filed DI-2 propagation speed in cells/day, capped 160."""
    return min(WAVE_SPEED_CAP,
               math.sqrt(9.81 * max(1.0, depth)) * 86400.0 / 111000.0)


def _snowpack_proxy(elev_m, t30: float, season: str) -> bool:
    """D-SNOWPACK filing: elevation + cold T30 + cold season.
    Gates the avalanche leg; it does not measure snow."""
    return (elev_m is not None and elev_m >= AVALANCHE_ELEV_MIN_M
            and t30 <= AVALANCHE_TEMP_MAX and season == "Winter")


# ---------------------------------------------------------------- records
@dataclass
class DisasterEvent:
    """Live-disaster record, §5.1 shape (never the H-DISASTER
    skeleton shape): event id, kind, track, size, magnitude,
    cells hit, towns hit, displacement caused, plus day, source
    ids, loss records, and the X-1 accounting flag."""
    event_id: str
    kind: str
    day: int
    magnitude: float = 0.0
    track: List[int] = field(default_factory=list)
    cells_hit: List[int] = field(default_factory=list)
    towns_hit: List[str] = field(default_factory=list)
    displacement: float = 0.0
    loss_records: List[dict] = field(default_factory=list)
    source_ids: List[str] = field(default_factory=list)
    damage_accounted: bool = True
    notes: str = ""

    @property
    def size(self) -> int:
        return max(len(self.track), len(self.cells_hit))


@dataclass
class DamageResult:
    condition_deltas: Dict[str, float] = field(default_factory=dict)
    loss_records: List[dict] = field(default_factory=list)
    displacement_total: float = 0.0
    displaced_groups: list = field(default_factory=list)
    output_penalties: Dict[str, float] = field(default_factory=dict)
    towns_hit: List[str] = field(default_factory=list)


def apply_damage(cell_to_town, town_stocks, cell_impacts,
                 event_id: str, day: int,
                 building_code_by_town=None,
                 source_groups=None) -> DamageResult:
    """THE shared damage path (R5-2, QB7 subset). Single writer
    for disaster-condition damage; claim payment never repairs
    here (cash-only, insurance untouched); foreclosure state is
    never written here (O-3, mortgage system).

    cell_impacts: list of (cell, severity, loss_type) where
    severity is the kind's filed magnitude measure. Towns hit
    only via cell_to_town; cells with no town mapping produce
    cells-only effects (no town damage, no loss record).
    building_code_by_town maps town -> code value (default
    0.10 = weakest band, full damage). source_groups maps town
    -> PopulationGroup for displacement materialisation.
    """
    building_code_by_town = building_code_by_town or {}
    source_groups = source_groups or {}
    out = DamageResult()
    for cell, severity, loss_type in cell_impacts:
        town = cell_to_town.get(cell)
        if town is None:
            continue
        stock = town_stocks.get(town)
        if stock is None:
            continue
        band = band_multiplier(building_code_by_town.get(town, 0.10))
        delta = min(CONDITION_DELTA_CAP,
                    CONDITION_DELTA_SCALE * max(0.0, severity)) * band
        if delta <= 0.0:
            continue
        before = float(stock.condition)
        stock.condition = max(CONDITION_FLOOR, before - delta)
        actual = before - float(stock.condition)
        if actual <= 0.0:
            continue
        out.condition_deltas[town] = out.condition_deltas.get(town, 0.0) + actual
        amount = actual * float(stock.total) * BASE_RENT_CITED * LOSS_YEAR_MULTIPLIER
        out.loss_records.append({
            "entity_id": f"{event_id}:{town}",
            "day": day, "town": town, "loss_type": loss_type,
            "sector": "housing", "amount": amount,
            "source_id": event_id, "holder_kind": "",
            "holder_id": "", "holder_name": "",
            "description": (f"disaster {event_id} condition "
                            f"{before:.3f}->{stock.condition:.3f}"),
        })
        occupied = max(0.0, float(stock.total) - float(stock.vacant))
        persons = round(occupied * HOUSEHOLD_SIZE_CITED * actual)
        out.displacement_total += persons
        if persons > 0 and town in source_groups:
            out.displaced_groups.append(
                make_displaced_group(source_groups[town], float(persons)))
        out.output_penalties[town] = out.output_penalties.get(town, 0.0) + OUTPUT_PENALTY_PER_DAY
        if town not in out.towns_hit:
            out.towns_hit.append(town)
    return out


# ---------------------------------------------------------------- world
class DisasterWorld:
    """Stepped disaster layer: DI-1–DI-7 genesis + shared-path
    consequences + X-1 records (day-report-only until CZ-3).

    Constructed from (grid, planet_stocks) like OceanWorld, with
    an optional attached OceanWorld (needed for DI-2/DI-3) and
    optional town stocks (fixture stocks in tests; live runs
    resolve them through the environment insertion). Probe
    volcano cells are test fixtures only, never seed data.
    """

    def __init__(self, grid, planet_stocks, ocean=None,
                 town_stocks=None, probe_volcano_cells=()):
        self.grid = grid
        self.ps = planet_stocks
        self.ocean = ocean
        self.town_stocks = dict(town_stocks) if town_stocks else {}
        self.day = 0
        # Attach at construction (OceanWorld pattern): ps.disasters.
        planet_stocks.disasters = self
        # Per-fault-system stress stock (R5-4: system, not cell).
        self.stress: Dict[int, float] = {}
        self._fault_systems: List[int] = sorted(
            {int(v) for v in planet_stocks.fault_id if v >= 0})
        # Live objects, keyed by event id.
        self.storms: Dict[str, dict] = {}
        self.waves: Dict[str, dict] = {}
        # Step 6 (6(b) surge gate input): per-cell surge metres
        # for the current day and the previous day. Written by
        # the DI-3 surge branch only; shifted in step() on the
        # _quake_today pattern, so surge_prev is always D-1.
        # A ledger, not a behaviour change: no damage path reads
        # it, and no existing value is altered by recording it.
        self.surge_today: Dict[int, float] = {}
        self.surge_prev: Dict[int, float] = {}
        self.fires: Dict[str, dict] = {}
        self.volcanoes: Dict[int, dict] = {
            int(c): {"pressure": 0.0, "lava_remaining": 0,
                     "lava_front": []}
            for c in probe_volcano_cells}
        self._pending_aftershocks: List[dict] = []
        # Records (X-1 vehicle: reference record + event records).
        self.events: List[DisasterEvent] = []
        self.loss_events: List[dict] = []
        self.output_penalty_by_town: Dict[str, float] = {}
        self._counter = 0
        # Rolling 30-day temp/rain sums, owned here (filed).
        self._temp_ring: deque = deque(maxlen=30)
        self._rain_ring: deque = deque(maxlen=30)
        self._temp30_sum: List[float] = [0.0] * NCELLS
        self._rain30_sum: List[float] = [0.0] * NCELLS
        self._ring_days = 0
        self._prev_subsidence: Optional[List[float]] = None
        self._quake_today: Dict[int, float] = {}
        self._cell_to_town: Dict[int, str] = {}

    # -- helpers ------------------------------------------------------
    def _new_event(self, kind: str, day: int, magnitude: float = 0.0,
                   source_ids=None) -> DisasterEvent:
        if kind not in KNOWN_KINDS:
            # Scale-and-path boundary (R5-11(a)): only place
            # events enter this path. Single-person incidents
            # have no kind here and are rejected, never absorbed.
            raise ValueError(f"unknown disaster kind: {kind!r}")
        self._counter += 1
        ev = DisasterEvent(
            event_id=f"DI5-{self._counter:06d}", kind=kind, day=day,
            magnitude=magnitude, source_ids=list(source_ids or []))
        self.events.append(ev)
        return ev

    def _refresh_town_map(self) -> None:
        self._cell_to_town = {cell: town for town, cell
                              in self.ps.town_cells.items()}

    def _t30(self, cell: int) -> float:
        n = max(1, min(30, self._ring_days))
        return self._temp30_sum[cell] / n

    def _t365(self, cell: int) -> float:
        days = self.ps.climate_days[cell]
        if days <= 0:
            return 0.0
        return self.ps.climate_temp_sum[cell] / days

    def _r30(self, cell: int) -> float:
        return self._rain30_sum[cell]

    def _apply_damage(self, ev: DisasterEvent, cell_impacts,
                      town_stocks=None) -> DamageResult:
        stocks = town_stocks if town_stocks is not None else self.town_stocks
        res = apply_damage(self._cell_to_town, stocks, cell_impacts,
                           ev.event_id, ev.day)
        ev.cells_hit.extend(c for c, _s, _l in cell_impacts
                            if c not in ev.cells_hit)
        for town in res.towns_hit:
            if town not in ev.towns_hit:
                ev.towns_hit.append(town)
        ev.displacement += res.displacement_total
        ev.loss_records.extend(res.loss_records)
        self.loss_events.extend(res.loss_records)
        for town, pen in res.output_penalties.items():
            self.output_penalty_by_town[town] = (
                self.output_penalty_by_town.get(town, 0.0) + pen)
        return res

    def _damage_note(self, ev: DisasterEvent) -> None:
        """X-1 acceptance (c): a record with no damage accounting
        SAYS SO instead of implying damage that was not accounted."""
        if not ev.loss_records and not ev.cells_hit:
            ev.notes = ("no damage accounting in v1 for this leg; "
                        "record only (see D-FACILITY where facility "
                        "channels are concerned)")

    # -- GE-2 API + probe ---------------------------------------------
    def add_stress(self, fault_system: int, amount: float,
                   reason: str, actor: str) -> float:
        """GE-2 writer (R5-11(i)): the SAME stress stock DI-1
        reads, under reason/actor discipline. No new activity
        system is built here; the live activity reader is a
        named follow-up."""
        if not reason or not actor:
            raise ValueError("add_stress requires reason and actor")
        self.stress[fault_system] = self.stress.get(fault_system, 0.0) + float(amount)
        if fault_system not in self._fault_systems:
            self._fault_systems.append(fault_system)
            self._fault_systems.sort()
        return self.stress[fault_system]

    # -- rolling sums ---------------------------------------------------
    def _update_rolling(self, day: int) -> List[float]:
        """One full-grid temperature pass (day-keyed, identical
        values to ps.step()'s land pass) + rain read; ring sums
        updated incrementally. Returns today's temp array for
        shear reuse (no second temperature pass for genesis)."""
        ps = self.ps
        mask = ps._grid_mask
        temps = [0.0] * NCELLS
        for cell in range(NCELLS):
            if mask[cell]:
                temps[cell] = ps.temperature_of(cell, day)
            elif self.ocean is not None:
                temps[cell] = self.ocean.sst[cell]
        rains = list(ps.rainfall)
        if len(self._temp_ring) == 30:
            old_t = self._temp_ring[0]
            old_r = self._rain_ring[0]
            for cell in range(NCELLS):
                self._temp30_sum[cell] += temps[cell] - old_t[cell]
                self._rain30_sum[cell] += rains[cell] - old_r[cell]
        else:
            for cell in range(NCELLS):
                self._temp30_sum[cell] += temps[cell]
                self._rain30_sum[cell] += rains[cell]
        self._temp_ring.append(temps)
        self._rain_ring.append(rains)
        self._ring_days += 1
        return temps

    # -- step -----------------------------------------------------------
    def step(self, day: Optional[int] = None,
             town_stocks=None) -> None:
        """Advance one day. Order inside the layer: ash soil ->
        subsidence episodes -> DI-1 (+aftershocks) -> DI-3 ->
        DI-2 -> DI-4 -> DI-5 -> DI-6 -> DI-7. Caller (the
        environment insertion) passes town stocks when the
        chain holds housing; without them records are
        cells-only."""
        if day is None:
            self.day += 1
        else:
            self.day = int(day)
        day = self.day
        if town_stocks is not None:
            self.town_stocks = dict(town_stocks)
        self._refresh_town_map()
        self._quake_today = {}
        # Step 6 surge ledger shift: today's record becomes
        # yesterday's, and today starts empty.
        self.surge_prev, self.surge_today = self.surge_today, {}
        temps = self._update_rolling(day)
        self._step_ash_soil(day)
        self._step_subsidence(day)
        self._step_quakes(day)
        self._step_aftershocks(day)
        self._step_storms(day, temps)
        self._step_waves(day)
        self._step_tornadoes(day, temps)
        self._step_volcanoes(day)
        self._step_slides(day)
        self._step_fires(day)

    def _step_ash_soil(self, day: int) -> None:
        """DI-5 soil leg: ash deposited 720 days ago becomes
        soil (+100 x load) and clears (cooling ends with it)."""
        ps = self.ps
        for cell in range(NCELLS):
            if ps.ash_day[cell] >= 0 and day - ps.ash_day[cell] >= ASH_SOIL_DELAY_DAYS:
                ps.soil_stock[cell] += ASH_SOIL_PER_LOAD * ps.ash_load[cell]
                ps.ash_load[cell] = 0.0
                ps.ash_day[cell] = -1

    def _step_subsidence(self, day: int) -> None:
        """DI-6 subsidence episodes (R5-3): 1 m band crossings
        of the stepped subsidence_m state (stepped in ps.step()
        from drawdown_cum). State + event agree: one truth."""
        current = list(self.ps.subsidence_m)
        if self._prev_subsidence is None:
            self._prev_subsidence = current
            return
        for cell in range(NCELLS):
            if int(current[cell]) > int(self._prev_subsidence[cell]):
                ev = self._new_event("subsidence", day,
                                     magnitude=current[cell])
                ev.cells_hit.append(cell)
                ev.notes = ("state-only episode: subsidence_m "
                            "band crossing; no elevation write (O-4)")
        self._prev_subsidence = current

    # -- DI-1 -------------------------------------------------------------
    def _rupture(self, day: int, system: int, released: float,
                 source: str) -> DisasterEvent:
        mag = 5.0 + math.log10(1.0 + released)
        cells = [c for c in range(NCELLS) if self.ps.fault_id[c] == system]
        ev = self._new_event("quake", day, magnitude=mag,
                             source_ids=[source] if source else [])
        if not cells:
            ev.notes = "rupture on a system with no cells; no shaking"
            return ev
        # BFS shaking distances (Chebyshev) from rupture cells.
        dist = {c: 0 for c in cells}
        frontier = list(cells)
        depth = 0
        mask = self.ps._grid_mask
        while frontier:
            depth += 1
            nxt = []
            for c in frontier:
                for nb in _neighbours(c):
                    if nb not in dist:
                        dist[nb] = depth
                        nxt.append(nb)
            frontier = nxt
        flood = self.ps.floodplain
        impacts = []
        for cell, d in dist.items():
            shake = _shaking(mag, d * CELL_KM, bool(flood[cell]))
            if shake >= DAMAGE_SHAKING_FLOOR:
                impacts.append((cell, shake, KIND_TO_LOSS["quake"]))
                prev = self._quake_today.get(cell, 0.0)
                if mag > prev:
                    self._quake_today[cell] = mag
        if impacts:
            self._apply_damage(ev, impacts)
        self._damage_note(ev)
        # DI-2 source: ocean cells near the rupture (tsunamigenic
        # proxy MAG >= 6.5 + ocean source cells, limitation stated:
        # no fault-type field exists to distinguish strike-slip).
        if mag >= TSUNAMI_MAG_MIN:
            near = set()
            frontier = list(cells)
            seen = set(cells)
            for _ in range(TSUNAMI_SOURCE_RADIUS_CELLS):
                nxt = []
                for c in frontier:
                    for nb in _neighbours(c):
                        if nb not in seen:
                            seen.add(nb)
                            nxt.append(nb)
                            if not mask[nb]:
                                near.add(nb)
                frontier = nxt
            if near:
                h0 = 2.0 * max(0.0, mag - TSUNAMI_MAG_MIN)
                self._new_wave(day, ev.event_id, near, h0)
        return ev

    def _step_quakes(self, day: int) -> None:
        for system in list(self._fault_systems):
            stress = self.stress.get(system, 0.0) + STRESS_LOAD
            self.stress[system] = stress
            if stress >= STRESS_THRESHOLD:
                released = stress - STRESS_RESIDUAL
                self.stress[system] = STRESS_RESIDUAL
                ev = self._rupture(day, system, released, "DI-1")
                count = min(10, int(released // 3))
                for t in range(1, count + 1):
                    self._pending_aftershocks.append({
                        "day": day + t, "system": system,
                        "magnitude": ev.magnitude - math.log10(1.0 + t),
                        "source": ev.event_id})

    def _step_aftershocks(self, day: int) -> None:
        due = [a for a in self._pending_aftershocks if a["day"] == day]
        if not due:
            return
        self._pending_aftershocks = [a for a in self._pending_aftershocks
                                     if a["day"] != day]
        for a in due:
            # Aftershock magnitude is filed directly (D-AFTERSHOCK);
            # shaking/damage reuse the rupture machinery with the
            # aftershock's own magnitude and no fresh stress release.
            mag = a["magnitude"]
            cells = [c for c in range(NCELLS)
                     if self.ps.fault_id[c] == a["system"]]
            ev = self._new_event("quake", day, magnitude=mag,
                                 source_ids=[a["source"]])
            if cells:
                dist = {c: 0 for c in cells}
                frontier = list(cells)
                depth = 0
                while frontier:
                    depth += 1
                    nxt = []
                    for c in frontier:
                        for nb in _neighbours(c):
                            if nb not in dist:
                                dist[nb] = depth
                                nxt.append(nb)
                    frontier = nxt
                flood = self.ps.floodplain
                impacts = []
                for cell, d in dist.items():
                    shake = _shaking(mag, d * CELL_KM, bool(flood[cell]))
                    if shake >= DAMAGE_SHAKING_FLOOR:
                        impacts.append((cell, shake, KIND_TO_LOSS["quake"]))
                        if mag > self._quake_today.get(cell, 0.0):
                            self._quake_today[cell] = mag
                if impacts:
                    self._apply_damage(ev, impacts)
            self._damage_note(ev)

    # -- DI-2 -------------------------------------------------------------
    def _new_wave(self, day: int, source_event_id: str,
                  source_cells, height: float) -> DisasterEvent:
        ev = self._new_event("tsunami", day, magnitude=height,
                             source_ids=[source_event_id])
        init = {int(c): float(height) for c in source_cells}
        self.waves[ev.event_id] = {
            "event": ev, "cells": dict(init), "frontier": dict(init),
            "day_created": day, "arrivals": {}}
        return ev

    def new_wave(self, day: int, source_event_id: str,
                 source_cells, height: float) -> DisasterEvent:
        """Wave constructor: NO wave without a source event id
        (R5-11(j), enforced). Landslide waves call this with the
        slide event's id."""
        if not source_event_id:
            raise ValueError("DI-2 wave requires a source event id")
        return self._new_wave(day, source_event_id, source_cells, height)

    def _step_waves(self, day: int) -> None:
        if self.ocean is None:
            return
        ocw = self.ocean
        ps = self.ps
        mask = ps._grid_mask
        bath = self.grid.bathymetry
        dead = []
        for wid, wave in self.waves.items():
            ev = wave["event"]
            if day - wave["day_created"] > WAVE_MAX_AGE_DAYS:
                dead.append(wid)
                continue
            cells = wave["cells"]
            frontier = wave["frontier"]
            if not frontier:
                dead.append(wid)
                continue
            depths = [max(1.0, -bath[c]) if bath[c] is not None else 1.0
                      for c in frontier]
            mean_depth = sum(depths) / len(depths)
            steps = max(1, int(_wave_speed_cells(mean_depth)))
            grew = False
            for _ in range(steps):
                nxt = {}
                for cell, height in frontier.items():
                    d0 = max(1.0, -bath[cell]) if bath[cell] is not None else 1.0
                    for nb in _neighbours(cell):
                        if nb in cells or nb in nxt:
                            continue
                        if mask[nb]:
                            # Coast: inundation by elevation, not
                            # town identity; waves die at the coast.
                            exposure = ocw.flood_exposure(nb)
                            if exposure is not None and height > exposure:
                                if nb not in ev.cells_hit:
                                    ev.cells_hit.append(nb)
                                self._apply_damage(
                                    ev, [(nb, height, KIND_TO_LOSS["tsunami"])])
                            if nb not in wave["arrivals"]:
                                wave["arrivals"][nb] = day
                            continue
                        d1 = max(1.0, -bath[nb]) if bath[nb] is not None else 1.0
                        nxt[nb] = height * _shoal_factor(d0, d1)
                if not nxt:
                    break
                grew = True
                for nb, height in nxt.items():
                    cells[nb] = height
                    if nb not in wave["arrivals"]:
                        wave["arrivals"][nb] = day
                frontier = nxt
            wave["frontier"] = frontier
            if not grew:
                dead.append(wid)
        for wid in dead:
            wave = self.waves.pop(wid)
            self._damage_note(wave["event"])

    # -- DI-3 -------------------------------------------------------------
    def _storm_season(self, day: int, lat: float) -> bool:
        return _season_of((day - 1) % 360 + 1, lat) in ("Summer", "Autumn")

    def _step_storms(self, day: int, temps: List[float]) -> None:
        ocw = self.ocean
        ps = self.ps
        mask = ps._grid_mask
        elevs = ps._grid_elevation
        surge_total = 0.0
        if ocw is not None:
            doy = (day - 1) % 360 + 1
            # Genesis: live OC-1 SST + derived shear + season +
            # mask. Gates ordered cheapest-first; the day-keyed
            # noise draw fixes exact timing ONLY once all hold
            # (DRIVEN, NEVER SCRIPTED).
            for cell in range(NCELLS):
                if mask[cell]:
                    continue
                lat, _lon = cell_center(cell)
                if not (STORM_LAT_MIN <= abs(lat) <= STORM_LAT_MAX):
                    continue
                sst = ocw.sst[cell]
                if sst <= SST_GEN:
                    continue
                if not self._storm_season(day, lat):
                    continue
                if _shear(temps, elevs, mask, cell) > SHEAR_STORM_MAX:
                    continue
                if _md5_unit(f"disaster:storm:{cell}:{day}") >= GENESIS_P_STORM:
                    continue
                if any(s["cell"] == cell for s in self.storms.values()):
                    continue
                ev = self._new_event("hurricane", day,
                                     magnitude=sst - SST_GEN)
                ev.track.append(cell)
                self.storms[ev.event_id] = {
                    "event": ev, "cell": cell,
                    "intensity": sst - SST_GEN,
                    "landfall": []}
            # Step active storms: eastward + poleward-drift track,
            # intensity over warm water / decay over land or cold
            # water, landfall surge + damage, dissipation.
            dead = []
            for sid, storm in self.storms.items():
                ev = storm["event"]
                cell = storm["cell"]
                lat_idx, lon_idx = divmod(cell, NLON)
                lat, _lon = cell_center(cell)
                pole = 1 if lat >= 0 else -1
                nlat = min(179, max(0, lat_idx + pole))
                nlon = (lon_idx + 1) % NLON
                nxt = nlat * NLON + nlon
                storm["cell"] = nxt
                ev.track.append(nxt)
                if mask[nxt]:
                    storm["intensity"] *= STORM_DECAY_LAND
                    storm["landfall"].append(nxt)
                    # Surge on coastal cells within 1 cell of the
                    # landfall track cell (transient additive term
                    # on TOTAL sea level; sea_level_m never written).
                    for nb in _neighbours(nxt):
                        if not mask[nb]:
                            continue
                        if not any(not mask[x] for x in _neighbours(nb)):
                            continue  # not coastal
                        tide = ocw.tide_range(nb, day)
                        # Surge shoals on ADJACENT water depth (the
                        # land cell itself has no bathymetry).
                        water_depths = [
                            max(0.0, -self.grid.bathymetry[x])
                            for x in _neighbours(nb)
                            if not mask[x]
                            and self.grid.bathymetry[x] is not None]
                        depth = (sum(water_depths) / len(water_depths)
                                 if water_depths else 0.0)
                        surge = _surge_m(storm["intensity"], tide, depth)
                        if surge <= 0.0:
                            continue
                        surge_total += surge
                        # Step 6 surge ledger: max surge metres
                        # evaluated at this coastal cell today.
                        # Recorded whether or not it damages:
                        # the gate reads D-1 exposure, not damage.
                        self.surge_today[nb] = max(
                            self.surge_today.get(nb, 0.0), surge)
                        exposure = ocw.flood_exposure(nb)
                        if exposure is not None and surge > exposure:
                            self._apply_damage(
                                ev, [(nb, surge, KIND_TO_LOSS["hurricane"])])
                    # Wind damage on the land track cell itself.
                    self._apply_damage(
                        ev, [(nxt, storm["intensity"] * 0.1,
                              KIND_TO_LOSS["hurricane"])])
                else:
                    sst = ocw.sst[nxt]
                    if sst > SST_GEN:
                        storm["intensity"] = min(
                            STORM_INTENSITY_CAP,
                            storm["intensity"] + (sst - SST_GEN))
                    else:
                        storm["intensity"] *= STORM_DECAY_COLD
                ev.magnitude = storm["intensity"]
                if storm["intensity"] < STORM_DEATH_INTENSITY:
                    dead.append(sid)
                    self._damage_note(ev)
            for sid in dead:
                del self.storms[sid]
            # DI-3 is the SINGLE writer of storm_history (filed
            # decay + coefficient; OC-2's coefficient and thermal
            # term untouched). Called every day, 0.0 when no
            # storms, so decay still applies and the zero-before-
            # first-storm clause holds exactly.
            ocw.record_storm_day(surge_total)

    # -- DI-4 -------------------------------------------------------------
    def _step_tornadoes(self, day: int, temps: List[float]) -> None:
        ps = self.ps
        mask = ps._grid_mask
        elevs = ps._grid_elevation
        doy = (day - 1) % 360 + 1
        for cell in range(NCELLS):
            if not mask[cell]:
                continue
            lat, _lon = cell_center(cell)
            if _season_of(doy, lat) not in ("Spring", "Summer"):
                continue
            if _slope_deg(elevs, mask, cell) > TORNADO_SLOPE_MAX_DEG:
                continue
            shear = _shear(temps, elevs, mask, cell)
            if shear < SHEAR_TORNADO_MIN:
                continue
            t30 = self._t30(cell)
            instability = t30 - self._t365(cell)
            if instability < INSTABILITY_MIN:
                continue
            if self._r30(cell) < TORNADO_MOISTURE_MIN:
                continue
            if _md5_unit(f"disaster:tornado:{cell}:{day}") >= GENESIS_P_TORNADO:
                continue
            # Narrow path, eastward, width 1, length from the
            # filed formula; a path crossing empty cells is
            # recorded and damages nothing.
            length = 1 + int(instability // 2)
            lat_idx, lon_idx = divmod(cell, NLON)
            path = [lat_idx * NLON + (lon_idx + i) % NLON
                    for i in range(length)]
            ev = self._new_event(
                "tornado", day, magnitude=shear + instability)
            ev.track.extend(path)
            impacts = [(c, shear + instability, KIND_TO_LOSS["tornado"])
                       for c in path if mask[c]]
            if impacts:
                self._apply_damage(ev, impacts)
            self._damage_note(ev)

    # -- DI-5 -------------------------------------------------------------
    def _step_volcanoes(self, day: int) -> None:
        ps = self.ps
        mask = ps._grid_mask
        elevs = ps._grid_elevation
        for vent, volc in self.volcanoes.items():
            if volc["lava_remaining"] > 0:
                self._advance_lava(day, vent, volc)
                continue
            volc["pressure"] += MAGMA_FILL
            if volc["pressure"] < ERUPTION_PRESSURE:
                continue
            released = volc["pressure"]
            volc["pressure"] = 0.0
            vei = math.log10(1.0 + released)
            ev = self._new_event("eruption", day, magnitude=vei)
            ev.track.append(vent)
            # Ash plume (D-ASH-PLUME): vent + eastward run,
            # land cells only, deposited with event documentation.
            lat_idx, lon_idx = divmod(vent, NLON)
            plume_len = 2 + int(vei)
            for i in range(plume_len + 1):
                c = lat_idx * NLON + (lon_idx + i) % NLON
                if mask[c]:
                    ps.ash_load[c] += vei
                    ps.ash_day[c] = day
                    ev.cells_hit.append(c)
            volc["lava_remaining"] = int(released // 10)
            volc["lava_front"] = [vent]
            volc["event"] = ev
            ev.notes = ("probe-cell machinery only (O-1 open); "
                        "ash cooling via EC-1 ash term, soil "
                        "enrichment at +720 days")

    def _advance_lava(self, day: int, vent: int, volc: dict) -> None:
        ps = self.ps
        elevs = ps._grid_elevation
        front = volc["lava_front"]
        ev = volc.get("event")
        steps = min(LAVA_RATE_CELLS_DAY, volc["lava_remaining"])
        new_front = []
        for _ in range(steps):
            grown = False
            for cell in front:
                cands = [nb for nb in _neighbours(cell)
                         if nb not in new_front]
                if not cands:
                    continue
                # Prefer downhill, else any adjacent cell (lava
                # can enter ocean and create land by rule).
                cands.sort(key=lambda nb: (
                    elevs[nb] if elevs[nb] is not None else 0.0))
                nxt = cands[0]
                ps.apply_elevation_change(nxt, LAVA_LIFT_M, "lava", "DI-5")
                ps.held_by_use[nxt] = False
                new_front.append(nxt)
                volc["lava_remaining"] -= 1
                grown = True
                if ev is not None and nxt not in ev.cells_hit:
                    ev.cells_hit.append(nxt)
                if volc["lava_remaining"] <= 0:
                    break
            if not grown or volc["lava_remaining"] <= 0:
                break
            front = new_front
        volc["lava_front"] = new_front if new_front else front
        if volc["lava_remaining"] <= 0:
            volc["lava_front"] = []
        # Lava damage: covered cells are destroyed (max severity).
        if ev is not None and new_front:
            self._apply_damage(
                ev, [(c, LAVA_DAMAGE_SEVERITY, KIND_TO_LOSS["eruption"])
                     for c in new_front])

    # -- DI-6 -------------------------------------------------------------
    def _downhill_path(self, start: int, length: int) -> List[int]:
        elevs = self.ps._grid_elevation
        path = [start]
        cell = start
        for _ in range(length):
            cands = []
            for nb in _neighbours(cell):
                if elevs[nb] is None or elevs[cell] is None:
                    continue
                if elevs[nb] < elevs[cell]:
                    cands.append(nb)
            if not cands:
                break
            cell = min(cands, key=lambda nb: elevs[nb])
            path.append(cell)
        return path

    def _block_river(self, day: int, cell: int, ev: DisasterEvent) -> None:
        self.ps.river_blocked[cell] = 1
        self.ps.blocked_day[cell] = day
        ev.notes = (ev.notes + " river blocked; upstream flooding "
                    "until breach" if ev.notes else
                    "river blocked; upstream flooding until breach")

    def _upstream_cells(self, blocked: int) -> List[int]:
        """Cells whose flow_target chain reaches the blocked cell
        (reverse-map BFS; blockages are rare, so the full scan
        is acceptable)."""
        rev: Dict[int, List[int]] = {}
        for cell, target in enumerate(self.ps.flow_target):
            rev.setdefault(target, []).append(cell)
        out = []
        seen = {blocked}
        frontier = [blocked]
        while frontier:
            nxt = []
            for c in frontier:
                for src in rev.get(c, []):
                    if src not in seen:
                        seen.add(src)
                        out.append(src)
                        nxt.append(src)
            frontier = nxt
        return out

    def _step_slides(self, day: int) -> None:
        ps = self.ps
        mask = ps._grid_mask
        elevs = ps._grid_elevation
        # Breach + upstream flooding for existing blockages.
        for cell in range(NCELLS):
            if not ps.river_blocked[cell]:
                continue
            if day - ps.blocked_day[cell] >= BREACH_DAYS:
                ps.river_blocked[cell] = 0
                ps.blocked_day[cell] = -1
                continue
            upstream = self._upstream_cells(cell)
            if upstream:
                ev = self._new_event("flood", day, magnitude=1.0)
                ev.track.append(cell)
                impacts = [(c, FLOOD_DAMAGE_SEVERITY, KIND_TO_LOSS["flood"])
                           for c in upstream if mask[c]]
                if impacts:
                    self._apply_damage(ev, impacts)
                self._damage_note(ev)
        # New slide / avalanche triggers. Today's subsidence
        # cells are collected ONCE (state + event agree), not
        # rescanned per candidate cell.
        subs_today = set()
        for e in self.events:
            if e.kind == "subsidence" and e.day == day:
                subs_today.update(e.cells_hit)
        for cell in range(NCELLS):
            if not mask[cell]:
                continue
            if _slope_deg(elevs, mask, cell) < SLIDE_SLOPE_MIN_DEG:
                continue
            lat, _lon = cell_center(cell)
            season = _season_of((day - 1) % 360 + 1, lat)
            avalanche = _snowpack_proxy(elevs[cell], self._t30(cell), season)
            quake_trigger = self._quake_today.get(cell, 0.0) >= SLIDE_QUAKE_MIN
            saturated = self._r30(cell) >= SLIDE_RAIN_MIN
            subs_trigger = cell in subs_today
            if not (saturated or quake_trigger or subs_trigger):
                continue
            if avalanche:
                trigger_id = "snowpack-proxy"
            else:
                trigger_id = "slide"
            if _md5_unit(f"disaster:{trigger_id}:{cell}:{day}") >= GENESIS_P_SLIDE:
                continue
            self._do_slide(day, cell, trigger_id)

    def _do_slide(self, day: int, cell: int, trigger_id: str) -> DisasterEvent:
        """Slide machinery shared by landslides and avalanches
        (avalanche = slide + snowpack-proxy gate). Exposed for
        forced triggering in tests (trigger x susceptibility,
        controlled comparison)."""
        ps = self.ps
        mask = ps._grid_mask
        path = self._downhill_path(cell, DEBRIS_CELLS)
        ev = self._new_event("slide", day, magnitude=len(path),
                             source_ids=[trigger_id])
        ev.track.extend(path)
        # River blockage: a flag on EC-4's river, never a second
        # river. Block the first river cell on the debris path.
        for c in path:
            if ps.river_flow[c] > 0.0:
                self._block_river(day, c, ev)
                break
        # Coastal slide -> landslide wave (volume from filed
        # slide geometry: cells x depth x cell area).
        ocean_cells = [c for c in path if not mask[c]]
        if ocean_cells and self.ocean is not None:
            volume = len(path) * SLIDE_DEPTH_M * CELL_KM * 1000.0 * CELL_KM * 1000.0
            h0 = 0.02 * (volume ** 0.25)
            self.new_wave(day, ev.event_id, ocean_cells, h0)
        impacts = [(c, 3.0, KIND_TO_LOSS["slide"]) for c in path if mask[c]]
        if impacts:
            self._apply_damage(ev, impacts)
        self._damage_note(ev)
        return ev

    # -- DI-7 -------------------------------------------------------------
    def _step_fires(self, day: int) -> None:
        ps = self.ps
        mask = ps._grid_mask
        elevs = ps._grid_elevation
        # Genesis: dryness AND fuel, each gated separately.
        for cell in range(NCELLS):
            if not mask[cell]:
                continue
            if ps.forest_stock[cell] < FUEL_MIN:
                continue
            t30_anom = self._t30(cell) - self._t365(cell)
            if _dryness(t30_anom, self._r30(cell)) < DRYNESS_MIN:
                continue
            if _md5_unit(f"disaster:fire:{cell}:{day}") >= GENESIS_P_FIRE:
                continue
            if any(cell in f["burning"] for f in self.fires.values()):
                continue
            ev = self._new_event("wildfire", day,
                                 magnitude=ps.forest_stock[cell])
            ev.track.append(cell)
            self.fires[ev.event_id] = {
                "event": ev, "burning": {cell}, "burned": set()}
        # Step active fires: spread + consumption + damage.
        dead = []
        for fid, fire in self.fires.items():
            ev = fire["event"]
            burning = fire["burning"]
            new_burning = set()
            for cell in burning:
                burned = ps.harvest_forest(cell, FIRE_BURN_PER_DAY,
                                           "wildfire consumption", "DI-7")
                if ps.forest_stock[cell] > 0.0:
                    new_burning.add(cell)
                else:
                    fire["burned"].add(cell)
                    if cell not in ev.cells_hit:
                        ev.cells_hit.append(cell)
            # Spread: up to 3 new cells/day, eastward bias +
            # upslope preference, only into fuelled cells.
            spread = 0
            for cell in sorted(burning):
                if spread >= FIRE_SPREAD_CELLS_DAY:
                    break
                lat_idx, lon_idx = divmod(cell, NLON)
                east = lat_idx * NLON + (lon_idx + 1) % NLON
                ordered = [east]
                upslope = [nb for nb in _neighbours(cell)
                           if mask[nb] and elevs[nb] is not None
                           and elevs[cell] is not None
                           and elevs[nb] > elevs[cell]]
                upslope.sort(key=lambda nb: -elevs[nb])
                ordered.extend(upslope)
                ordered.extend(nb for nb in _neighbours(cell)
                               if nb not in ordered)
                for nb in ordered:
                    if spread >= FIRE_SPREAD_CELLS_DAY:
                        break
                    if not mask[nb] or ps.forest_stock[nb] < FUEL_MIN:
                        continue
                    if nb in burning or nb in fire["burned"]:
                        continue
                    if any(nb in f["burning"] for f in self.fires.values()):
                        continue
                    new_burning.add(nb)
                    ev.track.append(nb)
                    spread += 1
            fire["burning"] = new_burning
            if new_burning:
                impacts = [(c, WILDFIRE_DAMAGE_SEVERITY,
                            KIND_TO_LOSS["wildfire"]) for c in new_burning]
                self._apply_damage(ev, impacts)
            else:
                dead.append(fid)
                self._damage_note(ev)
        for fid in dead:
            del self.fires[fid]

    # -- god-mode forcing targets ----------------------------------------
    def force_quake(self, cell: int, magnitude: float, day: int):
        """Forced quake (god-mode): depletes EXACTLY the claimed
        release from the fault system at the cell. Rejected
        (ValueError) where no fault system exists — forcing
        must not invent a fault."""
        system = self.ps.fault_id[cell]
        if system < 0:
            raise ValueError("force_quake: no fault system at cell")
        before = self.stress.get(system, 0.0)
        claimed = 10.0 ** (magnitude - 5.0) - 1.0
        released = max(0.0, min(claimed, before - STRESS_RESIDUAL))
        self.stress[system] = before - released
        ev = self._rupture(day, system, released, "godmode")
        return ev, released

    def force_hurricane_seed(self, cell: int, day: int):
        """Forced hurricane seed: the storm then follows model
        physics (track, decay, surge) via the normal step.
        Rejected where the ocean is absent or too cold."""
        if self.ocean is None:
            raise ValueError("force_hurricane_seed: no ocean attached")
        if self.ps._grid_mask[cell]:
            raise ValueError("force_hurricane_seed: cell is land")
        sst = self.ocean.sst[cell]
        if sst <= SST_GEN:
            raise ValueError("force_hurricane_seed: SST below genesis")
        ev = self._new_event("hurricane", day, magnitude=sst - SST_GEN)
        ev.track.append(cell)
        self.storms[ev.event_id] = {
            "event": ev, "cell": cell,
            "intensity": sst - SST_GEN, "landfall": []}
        return ev

    def force_drought(self, cells, duration_days: int, severity: float,
                      day: int):
        """Forced regional drought: record-only in v1. Rain is
        stepped by ps.step(); no second rainfall system is built
        to enact a drought, so the record SAYS its damage
        accounting is not applicable (X-1(c) honesty)."""
        ev = self._new_event("drought", day, magnitude=severity)
        ev.track.extend(int(c) for c in cells)
        ev.notes = (f"forced drought, {duration_days} days, severity "
                    f"{severity}; no housing damage channel for "
                    f"drought in v1")
        return ev

    def force_terrain(self, cell: int, delta_m: float, day: int):
        """Forced terrain raise/lower: persists as elevation via
        the ONE elevation protocol. The mask is NOT rewritten
        here; it moves only when the erosion/sea-level machinery
        acts on it (next ocean step's recompute)."""
        self.ps.apply_elevation_change(cell, delta_m,
                                       "god-mode force_field_event",
                                       "godmode")
        return self.ps._grid_elevation[cell]

    def force_sea_level(self, delta_m: float, day: int):
        """Forced sea-level delta: sets STATE (ocean scalar),
        totals emerge. Labelled god-mode action."""
        if self.ocean is None:
            raise ValueError("force_sea_level: no ocean attached")
        self.ocean.sea_level_m += delta_m
        return self.ocean.sea_level_m

    # -- records ----------------------------------------------------------
    def summary_record(self) -> dict:
        """Disaster reference record, summary-only (Q-5 pattern):
        no cell arrays, only counts + totals + fingerprint."""
        by_kind: Dict[str, int] = {}
        towns: set = set()
        displacement = 0.0
        loss_total = 0.0
        for ev in self.events:
            by_kind[ev.kind] = by_kind.get(ev.kind, 0) + 1
            towns.update(ev.towns_hit)
            displacement += ev.displacement
            loss_total += sum(r["amount"] for r in ev.loss_records)
        fingerprint = hashlib.md5(
            ",".join(sorted(e.event_id for e in self.events)).encode(
                "utf-8")).hexdigest()
        return {
            "day": self.day,
            "event_count": len(self.events),
            "events_by_kind": by_kind,
            "towns_hit_total": len(towns),
            "displacement_total": displacement,
            "loss_total": loss_total,
            "active_storms": len(self.storms),
            "active_waves": len(self.waves),
            "active_fires": len(self.fires),
            "storm_history": (self.ocean.storm_history
                              if self.ocean is not None else None),
            "fingerprint": fingerprint,
        }
