"""Ocean layer (Earth Step 4, planet programme).

One module, class ``OceanWorld``, constructor
``OceanWorld(grid, planet_stocks)``. NOT inside ``earth_grid.py``.
No ocean module reads the seed artifact; the grid object and the
PlanetStocks working copies are the only inputs.

Filed constants (tribunal-set at Step 4 filing; Earth-anchored
values as cited, design/calibrated values as DESIGN values, never
cited as measured constants). The filing record is the Step 4
Phase 1 report sections B-H as confirmed at filing; the tribunal
rulings file is binding where it differs from the draft.

LIMITATIONS STATED UP FRONT (ruled + filed):
- Sea level is THERMAL TERM + LAND-ICE MELT TERM (post
  land-ice merge; the Step 4 thermal-only limitation is
  superseded). The melt term is 0.0 when no land ice is
  attached. OC-2 never reads OC-4 ``ice_cover`` as a
  sea-level input.
- Deep loop is TEMPERATURE-ONLY: no salinity field, no
  density computation, no density-driven circulation claim.
- Gyres are EASTWARD-BIASED in v1 (wind form (i): uniform
  eastward 1 cell/day, the Step 3 eastward rule); no gyre
  structure is claimed. The logged Step 3 wind gap
  (LOW-MEDIUM, wind blows east forever) is NOT settled by
  Step 4; Step 7 remains its natural home.
- "Summer melt" means seasonal sea-ice-cover reduction ONLY,
  never a sea-level source; land-ice melt is a separate
  sea-level term (the OC-2 melt term). Ice seasons are
  NORTHERN-SHAPED (same known limitation as the Step 3
  seasons gap, stated).
- SST seasonal amplitude shape is inherited, NOT Earth-exact
  (real SST seasonal amplitude peaks at mid-latitudes, not
  poles); a latitude-shaped amplitude is a later refinement.
- The coastal 0.7/0.3 blend mixes two scales (land-temp scale
  base 12.0 is NOT degrees C; SST scale is degrees-C-order);
  the blend is a design rule, stated.
- pH values are MECHANISM INDICATORS, not Earth pH
  predictions (PH_SCALE is a compressed-scale design value).
- Below-sea-level inland land reads as ocean under the ruled
  elevation-only derived-coast form (no connectivity model);
  connectivity is a later refinement.
- Uptake distribution is area-weighted; SST-solubility
  dependence is a stated later refinement, NOT silently
  dropped.
- Surge leg deferred to DI-3/Step 5; storm-history erosion
  term is zero in Step 4 (storm_history = 0 until DI-3 ships);
  catch live operations are follow-up (API + probes only);
  ice-to-erosion modifier NOT in v1 (erosion modifiers are
  silt + reef only).
- Greenhouse term scoped out (Q-S3-10): emissions do not warm
  SST in v1, so no emissions-to-heat coupled measurement is
  reported (A-OC5-3 split: accounting + inertia measured,
  coupled leg deferred with the greenhouse term).

Cadence (v1, filed section K): DAILY for all ocean fields.
Step 7 aggregation (filed, for tiering): SST MEAN; currents
MEAN speed + prevailing direction; sea_level_m END-OF-PERIOD;
tide_range MEAN; erosion END-OF-PERIOD elevation; sediment
END-OF-PERIOD; fish/reef END-OF-PERIOD; ice_cover MEAN;
uptake END-OF-PERIOD cumulative; ph MEAN; heat_content
END-OF-PERIOD.

Mask rule (ruling 6): the working mask changes ONLY by the
elevation-vs-sea-level recompute after any sea-level step or
elevation write. A cell is land iff its working elevation is
not None and >= sea_level_m; otherwise ocean. Changes are
recorded per cell in ``mask_change_records`` with reason +
actor ("OC-2"). Elevation writes go ONLY through
``PlanetStocks.apply_elevation_change`` (reason + actor
required); erosion writes use reason "erosion", actor "OC-2".
ONE sediment stock, ONE shared heat accounting, ONE
emissions accounting (activity counted ONCE from the
pre-plume town ``add``).

Step order per day: SST relax -> SST advect eastward ->
deep loop -> ice -> fish (growth, migration, drift) -> reef ->
carbon/heat -> sea level (thermal term) -> erosion ->
mask recompute -> region recompute (only if mask changed).
"""

import hashlib
import math
from collections import deque

from world_sim.earth_grid import NCELLS, NLAT, NLON, cell_center, cell_lat_lon
from world_sim.planet_stocks import current_coast_cells as _ps_coast_cells
from world_sim.planet_stocks import is_current_coast as _ps_is_coast

# ------------------------------------------------------------------
# Filed constants (Phase 1 report sections B-H, confirmed at filing)
# ------------------------------------------------------------------

# OC-1 currents + SST
CURRENT_EAST = 1.0  # cells/day eastward (Step 3 WIND_DLON_PER_DAY reuse)
SST_EQUATOR = 28.0  # temp units, inherited calibration (J1)
SST_LAT_GRADIENT = 0.30  # temp units per degree |lat|, inherited (J1)
SST_SEASONAL = 2.0  # temp units, scaled by |lat|/90, inherited (J1)
SST_REF = 15.0  # temp units, design reference for anomalies/heat
K_SST = 0.02  # /day, design (lag order: ~50-day timescale)
K_DEEP = 0.001  # /day, design (F1, ruling 10: single stated
# rate for both deep legs; deep ventilation centuries-to-
# millennium order, 1000-day timescale is 20x slower than the
# surface K_SST 50-day timescale, probe-visible in one year)
COASTAL_BLEND_LAND = 0.7  # unchanged from Step 3
COASTAL_BLEND_SST = 0.3  # unchanged from Step 3

# OC-2 coasts, tides, erosion, sea level
TIDE_BASE = 1.0  # m, Earth typical order
TIDE_BASIN_COEF = 0.25  # dimensionless, design
TIDE_MOON_AMP = 0.5  # m, design amplitude on the lunar term
TIDE_MOON_PERIOD = 27.3  # days, Earth sidereal month 27.32
WAVE_EROSION = 0.0001  # m/day per coastal cell, design
SL_EROSION_COEF = 0.00005  # m/day per m of sea_level_m (only when > 0)
STORM_EROSION_COEF = 0.001  # m per storm-history unit, term zero in v1
SL_RATE = 0.0001  # m/day per temp unit of mean ocean SST anomaly
# (Earth anchor: alpha ~2e-4/degC x depth ~3700 m ~ 0.74 m/degC at
# equilibrium; sim rate is COMPRESSED so drowning is visible over
# sim decades: 0.0365 m/year per degC anomaly.)

# OC-3 fish + reefs
FISH_K_BASE = 1000.0  # biomass units per cell (EC-3 pattern)
FISH_K_R = 0.01  # /day, EC-3 VEGETATION_K_R pattern reuse
MIG_RATE = 0.02  # /day fraction moving to the coldest adjacent ocean cell
FISH_DRIFT = 0.01  # /day fraction advected eastward (J8: separate probes)
REEF_K_BASE = 1000.0  # reef units per coastal cell
REEF_K_R = 0.005  # /day, design (reef-building slower than fish)
REEF_BUFFER = 0.5  # conservative design (NOT the 0.97 headline figure)
REEF_NURSERY = 0.25  # dimensionless K multiplier complement
PH_STRESS = 1.0  # per pH unit, design

# OC-4 sea ice + albedo
POLAR_LAT = 60  # degrees, |lat| >= 60 design rule
ICE_FREEZE_RATE = 0.02  # /day fraction of open water freezing, SST < 0
ICE_MELT_RATE = 0.02  # /day fraction of ice melting, SST > 0
OCEAN_ALBEDO = 0.06  # Earth-reference (standard albedo tables)
ICE_ALBEDO = 0.60  # Earth-reference (sea-ice albedo ~0.5-0.7)
ALBEDO_COEF = 5.0  # temp units per unit albedo, design
INSULATION_FACTOR = 0.5  # dimensionless, design

# OC-5 carbon + heat
CARBON_PER_PLUME_UNIT = 10.0  # tonnes C per plume-activity unit,
# CALIBRATED design value (per-capita anchor, order-of-magnitude
# only; plume units are activity proxies, NOT metered emissions).
UPTAKE_SHARE_0 = 0.25  # dimensionless initial share (IPCC AR6 ~25%)
K_SAT = 1_000_000  # carbon units cumulative uptake (saturation scale)
PH_SCALE = 1000.0  # carbon units per pH unit, per cell (compressed)
PH_REF = 8.2  # pH units (preindustrial surface-ocean pH ~8.2)
K_PH = 0.02  # /day, design (F2: surface-ocean air-sea CO2
# equilibration months-scale order; 50-day timescale, in the
# K_SST surface-layer family, probe-visible in one year)
CELL_HEAT = 1.0  # heat unit per temp unit per cell (design unit)

# Sediment (ruling 6, section G)
SEDIMENT_PER_M = 100.0  # sediment units per metre eroded, design
SEDIMENT_LOSS = 0.001  # /day, slow loss to deep water, design
K_SED = 500.0  # sediment units, silt-buffer half-point


def sst_equilibrium(lat: float, day: int) -> float:
    """SST equilibrium (filed form, new names; the deleted
    placeholder's instantaneous formula is NOT resurrected --
    this is the equilibrium toward which stepped SST relaxes).

    SST_eq(lat, day) = SST_EQUATOR - SST_LAT_GRADIENT x |lat|
    + SST_SEASONAL x sin(2*pi*(doy-80)/360) x (|lat|/90).
    """
    doy = (day - 1) % 360 + 1
    return (SST_EQUATOR - SST_LAT_GRADIENT * abs(lat)
            + SST_SEASONAL * math.sin(2 * math.pi * (doy - 80) / 360.0)
            * (abs(lat) / 90.0))


def _clamp01(x: float) -> float:
    return 0.0 if x < 0.0 else (1.0 if x > 1.0 else x)


def _neighbours(cell: int):
    """8-neighbour cell ids (lon wraps; lat clamps at the poles)."""
    lat_idx, lon_idx = cell_lat_lon(cell)
    for dlat in (-1, 0, 1):
        nlat = lat_idx + dlat
        if nlat < 0 or nlat >= NLAT:
            continue
        base = nlat * NLON
        for dlon in (-1, 0, 1):
            if dlat == 0 and dlon == 0:
                continue
            yield base + (lon_idx + dlon) % NLON


def _west(cell: int) -> int:
    lat_idx, lon_idx = cell_lat_lon(cell)
    return lat_idx * NLON + (lon_idx - 1) % NLON


def _fish_suitability(sst: float) -> float:
    """Temperate preference, design form (qualitative Earth pattern):
    clamp(1 - |SST - 15| / 15, 0.2, 1.0)."""
    return max(0.2, min(1.0, 1.0 - abs(sst - 15.0) / 15.0))


def _reef_warmth(sst: float) -> float:
    """Reef warmth factor: clamp((SST - 18) / 10, 0, 1). Earth
    thresholds: negligible growth below ~18 degC, optimal ~26-28."""
    return max(0.0, min(1.0, (sst - 18.0) / 10.0))


def _fish_migration_deltas(fish, sst, ocean_mask):
    """Gradient migration deltas (J8 probe unit): for each ocean
    cell, fraction MIG_RATE of its stock moves to the coldest
    adjacent ocean cell, if colder than current. Returns a
    delta list (same length as fish). Pure function of the
    passed arrays -- the Step 4 gradient probe runs it directly
    so the gradient leg is measured SEPARATELY from drift."""
    delta = [0.0] * NCELLS
    for cell in range(NCELLS):
        if ocean_mask[cell] != 0 or fish[cell] <= 0.0:
            continue
        best = None
        best_sst = sst[cell]
        for nb in _neighbours(cell):
            if ocean_mask[nb] == 0 and sst[nb] < best_sst:
                best = nb
                best_sst = sst[nb]
        if best is not None:
            move = MIG_RATE * fish[cell]
            delta[cell] -= move
            delta[best] += move
    return delta


def _fish_drift_deltas(fish, ocean_mask):
    """Current drift deltas (J8 probe unit): fraction FISH_DRIFT
    of each ocean cell's stock moves one cell eastward, only
    into an ocean cell (conservative; land to the east blocks
    the outflow). Returns a delta list. Pure function of the
    passed arrays -- the Step 4 drift probe runs it directly
    so the drift leg is measured SEPARATELY from gradient."""
    delta = [0.0] * NCELLS
    for cell in range(NCELLS):
        if ocean_mask[cell] != 0 or fish[cell] <= 0.0:
            continue
        lat_idx, lon_idx = cell_lat_lon(cell)
        east = lat_idx * NLON + (lon_idx + 1) % NLON
        if ocean_mask[east] == 0:
            move = FISH_DRIFT * fish[cell]
            delta[cell] -= move
            delta[east] += move
    return delta


def ocean_of(world):
    """Accessor mirroring ``planet_stocks_of``: the attached
    OceanWorld, or None. A world with no ocean simply has no
    ``ocean`` attribute."""
    return getattr(world, "ocean", None)


class OceanWorld:
    """Stepped ocean layer: currents + SST (OC-1), coasts +
    tides + erosion + sea level (OC-2), fish + reefs (OC-3),
    polar sea ice + albedo (OC-4), carbon + heat (OC-5).

    State is per-cell on the 1-degree grid (64,800 cells),
    daily cadence in v1. The working mask and working
    elevation live on PlanetStocks; this module reads them
    (same package) and writes elevation ONLY through the
    PlanetStocks protocol.
    """

    def __init__(self, grid, planet_stocks):
        self.grid = grid
        self.ps = planet_stocks
        self.day = 0
        self.sea_level_m = 0.0  # ONE planet scalar, Step 1 datum
        # Land-ice components (LI, F-LI-3): cumulative thermal
        # and melt parts, both initial 0.0 matching the scalar.
        # Invariant: sea_level_m == thermal + melt (exact by
        # construction in the OC-2 step below).
        self.thermal_sea_level_m = 0.0
        self.melt_sea_level_m = 0.0
        self.storm_history = 0.0  # Step 5: written by DI-3 only
        self.cum_emitted = 0.0
        self.cum_uptake = 0.0
        self._pending_emission_activity = 0.0
        self.mask_change_records = []  # (cell, old, new, reason, actor)
        # Cell latitude table (static geometry, one pass).
        self._cell_lat = [cell_center(c)[0] for c in range(NCELLS)]
        # Attach at construction (J4 interface): ps.ocean.
        planet_stocks.ocean = self
        # Apply the elevation-vs-sea-level mask rule at init so
        # day-0 state is already rule-consistent (below-sea-level
        # inland land reads as ocean under the ruled form; see
        # module header limitation).
        self._recompute_mask()
        # Ocean field state. SST starts at equilibrium (a
        # formula, not data); stocks start empty and grow
        # toward K by the EC-3 approach form.
        mask = self.ps._grid_mask
        self.sst = [0.0] * NCELLS
        self.ice_cover = [0.0] * NCELLS
        self.fish = [0.0] * NCELLS
        self.reef = [0.0] * NCELLS
        self.sediment = [0.0] * NCELLS
        self.ph = [PH_REF] * NCELLS
        for cell in range(NCELLS):
            if mask[cell] == 0:
                self.sst[cell] = sst_equilibrium(self._cell_lat[cell], 0)
        # F1 deep reservoir (ruling 10, temperature-only two-box
        # exchange, haline component removed): ONE planet scalar.
        # Initial value = mean SST over polar ocean cells
        # (|lat| >= POLAR_LAT) after the day-0 SST equilibrium
        # initialisation above; SST_REF fallback when no polar
        # ocean cell exists. Deep feeds back into nothing except
        # SST, and rides the existing pickle path (plain scalar
        # attribute, no new record field, 17-field record
        # untouched).
        polar_cells = [c for c in range(NCELLS)
                       if mask[c] == 0
                       and abs(self._cell_lat[c]) >= POLAR_LAT]
        self.deep_temp = (sum(self.sst[c] for c in polar_cells)
                          / len(polar_cells) if polar_cells else SST_REF)
        self._recompute_regions()
        # Per-region cumulative uptake (distribution ∝ region cell
        # count, section F). Per-cell share is uniform across
        # regions under proportional distribution; the dict keeps
        # the distribution load-bearing for ph (not a shortcut).
        self.cum_uptake_by_region = {rid: 0.0
                                     for rid in self.region_cells}

    # -- mask + regions ------------------------------------------------

    def _recompute_mask(self):
        """Elevation-vs-sea-level recompute (ruling 6). Land iff
        working elevation is not None and >= sea_level_m;
        otherwise ocean. Returns the changed cells."""
        mask = self.ps._grid_mask
        elev = self.ps._grid_elevation
        sea = self.sea_level_m
        changed = []
        for cell in range(NCELLS):
            e = elev[cell]
            new = 1 if (e is not None and e >= sea) else 0
            old = mask[cell]
            if new != old:
                mask[cell] = new
                reason = "drowned" if new == 0 else "emerged"
                self.mask_change_records.append(
                    (cell, old, new, reason, "OC-2"))
                changed.append(cell)
        return changed

    def _recompute_regions(self):
        """Fish regions (J5): connected components of
        working-mask ocean cells, 8-connectivity. Recomputed
        at init and after any mask change; region totals are
        aggregates, the per-cell stock is the stock's home."""
        mask = self.ps._grid_mask
        self.region_id = [-1] * NCELLS
        self.region_cells = {}
        next_id = 0
        for start in range(NCELLS):
            if mask[start] != 0 or self.region_id[start] != -1:
                continue
            cells = []
            queue = deque([start])
            self.region_id[start] = next_id
            while queue:
                cell = queue.popleft()
                cells.append(cell)
                for nb in _neighbours(cell):
                    if mask[nb] == 0 and self.region_id[nb] == -1:
                        self.region_id[nb] = next_id
                        queue.append(nb)
            self.region_cells[next_id] = cells
            next_id += 1

    def _ocean_cells(self):
        mask = self.ps._grid_mask
        return [c for c in range(NCELLS) if mask[c] == 0]

    # -- RQ-9 derived coast (section L) --------------------------------

    def is_current_coast(self, cell):
        """Derived current-coast reading for one cell (delegates
        to the PlanetStocks function with this ocean's sea
        level)."""
        return _ps_is_coast(self.ps, cell, self.sea_level_m)

    def current_coast_cells(self):
        """Derived current-coast set (delegates to the
        PlanetStocks function with this ocean's sea level)."""
        return _ps_coast_cells(self.ps, self.sea_level_m)

    # -- readings ------------------------------------------------------

    def tide_range(self, cell, day=None):
        """Filed tide formula (reading only; no surge use).
        Basin factor = 1 + 0.25 x (land neighbours / 8), land
        neighbours counted on the working mask."""
        if day is None:
            day = self.day
        mask = self.ps._grid_mask
        land_nb = sum(1 for nb in _neighbours(cell) if mask[nb] == 1)
        return (TIDE_BASE * (1.0 + TIDE_BASIN_COEF * land_nb / 8.0)
                + TIDE_MOON_AMP * math.sin(
                    2 * math.pi * day / TIDE_MOON_PERIOD))

    def flood_exposure(self, cell):
        """Flood-exposure reading (ruling 9, candidate owner
        OC-2): working elevation minus sea level, per coastal
        cell. None for cells with no ground elevation. Reading
        only; surge leg deferred to DI-3."""
        elev = self.ps._grid_elevation[cell]
        if elev is None:
            return None
        return elev - self.sea_level_m

    def coastal_exposure_by_polity(self, town_to_polity):
        """Per-polity coastal exposure reading (LIA-39 record
        fix, reader only): for each polity in the
        caller-supplied town-to-polity mapping, the towns at
        risk, the mean town exposure, and the drowned-change
        count. At-risk means flood_exposure below 0, the
        existing mask rule. Towns with no ground elevation
        report no exposure and count in neither the at-risk
        list nor the mean. Towns absent from town_cells and
        polities with no attached town report empty at-risk
        lists, a None mean, and zero drowned changes.
        Drowned changes count mask_change_records with reason
        "drowned" on a mapped town's own cell only; drowned
        cells with no mapped town belong to no polity. No new
        state is stored; the mapping argument is never
        mutated."""
        result = {}
        for polity in town_to_polity.values():
            if polity not in result:
                result[polity] = {
                    "towns_at_risk": [],
                    "mean_exposure": None,
                    "drowned_changes": 0,
                }
        drowned_counts = {}
        for record in self.mask_change_records:
            if record[3] == "drowned":
                drowned_counts[record[0]] = drowned_counts.get(record[0], 0) + 1
        exposures = {polity: [] for polity in result}
        for town, cell in self.ps.town_cells.items():
            polity = town_to_polity.get(town)
            if polity is None:
                continue
            entry = result[polity]
            exposure = self.flood_exposure(cell)
            if exposure is not None:
                if exposure < 0:
                    entry["towns_at_risk"].append(town)
                exposures[polity].append(exposure)
            entry["drowned_changes"] += drowned_counts.get(cell, 0)
        for polity, values in exposures.items():
            if values:
                result[polity]["mean_exposure"] = sum(values) / len(values)
        return result

    # -- emissions feed (section J interface 2) ------------------------

    def set_emission_activity(self, value):
        """Record one day's pre-plume town activity sum, counted
        ONCE (EnvironmentWorld computes it from the town loop).
        Consumed by the next step() call, then reset."""
        self._pending_emission_activity = float(value)

    def record_storm_day(self, landfall_surge_total: float) -> None:
        """Step 5 (DI-3, R5-6): the SINGLE writer of
        storm_history. Filed decay 0.95/day + 0.01 x the day's
        landfall surge sum, called every day (0.0 on storm-free
        days, so decay still applies). This is the ONLY Step 5
        change to this module: no coefficient and no thermal
        term is touched (protects land-ice A-LI-1)."""
        self.storm_history = (0.95 * self.storm_history
                              + 0.01 * float(landfall_surge_total))

    # -- catch (Q-PR-8 semantics, probes only) -------------------------

    def catch(self, cell, amount, actor, allow_shortfall=False):
        """Draw fish from one ocean cell (GE-1 harvest pattern:
        throttle-primary, refusal-backstop, starve-recorded).
        Returns the amount actually drawn. No live callers in
        v1: formed fishing operations are follow-up."""
        if self.ps._grid_mask[cell] != 0:
            raise ValueError(f"catch on non-ocean cell {cell}")
        if not actor:
            raise ValueError("catch requires actor")
        capped = min(float(amount), self.fish[cell])
        if capped < float(amount):
            self.ps.starve_records.append(
                (cell, "fish", "catch throttled by fish stock", actor))
        new_value = self.fish[cell] - capped
        if new_value < 0.0 and not allow_shortfall:
            raise ValueError("catch refused: negative fish")
        self.fish[cell] = new_value
        return capped

    # -- summary -------------------------------------------------------

    def summary_record(self):
        """The 17 filed summary fields + fingerprint (section H).
        Summary/reference fields ONLY -- never cell arrays."""
        mask = self.ps._grid_mask
        ocean_cells = [c for c in range(NCELLS) if mask[c] == 0]
        if ocean_cells:
            ssts = [self.sst[c] for c in ocean_cells]
            sst_mean = sum(ssts) / len(ssts)
            sst_min = min(ssts)
            sst_max = max(ssts)
            ph_mean = sum(self.ph[c] for c in ocean_cells) / len(ocean_cells)
            heat_total = sum((self.sst[c] - SST_REF) * CELL_HEAT
                             for c in ocean_cells)
            ice_cells = sum(1 for c in ocean_cells
                            if self.ice_cover[c] > 0.0)
        else:
            sst_mean = sst_min = sst_max = ph_mean = heat_total = 0.0
            ice_cells = 0
        polar = [c for c in ocean_cells if abs(self._cell_lat[c]) >= POLAR_LAT]
        ice_cover_mean = (sum(self.ice_cover[c] for c in polar) / len(polar)
                          if polar else 0.0)
        fields = {
            "sst_mean": sst_mean,
            "sst_min": sst_min,
            "sst_max": sst_max,
            "current_cells": len(ocean_cells),
            "sea_level_m": self.sea_level_m,
            "ice_cells": ice_cells,
            "ice_cover_mean": ice_cover_mean,
            "fish_total": sum(self.fish),
            "reef_total": sum(self.reef),
            "ph_mean": ph_mean,
            "heat_total": heat_total,
            "uptake_total": self.cum_uptake,
            "emitted_total": self.cum_emitted,
            "remainder_total": self.cum_emitted - self.cum_uptake,
            "sediment_total": sum(self.sediment),
            "coast_cells": len(self.current_coast_cells()),
            "day": self.day,
        }
        fingerprint = hashlib.md5(
            repr(sorted(fields.items())).encode()).hexdigest()
        fields["fingerprint"] = fingerprint
        return fields

    # -- step ----------------------------------------------------------

    def step(self, day=None):
        """One ocean day. EnvironmentWorld calls this after
        ps.step() and after its town loop (so OC-5 consumes the
        same day's emission activity)."""
        if day is None:
            self.day += 1
        else:
            self.day = day
        day = self.day
        doy = (day - 1) % 360 + 1
        ps = self.ps
        mask = ps._grid_mask
        ocean_cells = self._ocean_cells()
        coast_set = set(self.current_coast_cells())
        sst = self.sst
        ice = self.ice_cover
        fish = self.fish
        reef = self.reef
        sediment = self.sediment
        ph = self.ph
        lat = self._cell_lat

        # OC-1: relax toward albedo-adjusted equilibrium, then
        # advect eastward (sample from the cell 1 lon west).
        for cell in ocean_cells:
            eq = sst_equilibrium(lat[cell], day)
            albedo = OCEAN_ALBEDO + (ICE_ALBEDO - OCEAN_ALBEDO) * ice[cell]
            eq_adj = eq - ALBEDO_COEF * (albedo - OCEAN_ALBEDO)
            k_eff = K_SST * (1.0 - INSULATION_FACTOR * ice[cell])
            sst[cell] += k_eff * (eq_adj - sst[cell])
        new_sst = sst[:]
        for cell in ocean_cells:
            west = _west(cell)
            if mask[west] == 0:
                new_sst[cell] = sst[west]
        self.sst = new_sst
        sst = new_sst

        # F1 deep loop (ruling 10, temperature-only two-box
        # exchange, haline component removed): sinking leg then
        # return leg, after SST advection and before ice. No
        # salinity field, no density computation, no salt
        # transport. Skipped entirely when no polar ocean cell
        # exists (no sinking source); otherwise the return leg
        # applies to every ocean cell.
        polar_cells = [c for c in ocean_cells
                       if abs(lat[c]) >= POLAR_LAT]
        if polar_cells:
            polar_mean = (sum(sst[c] for c in polar_cells)
                          / len(polar_cells))
            self.deep_temp += K_DEEP * (polar_mean - self.deep_temp)
            for cell in ocean_cells:
                sst[cell] += K_DEEP * (self.deep_temp - sst[cell])

        # OC-4: polar ice freeze/melt (SST in degC-order units).
        summer_factor = max(0.0, math.sin(2 * math.pi * (doy - 80) / 360.0))
        for cell in ocean_cells:
            if abs(lat[cell]) < POLAR_LAT:
                continue
            if sst[cell] < 0.0:
                ice[cell] += ICE_FREEZE_RATE * (1.0 - ice[cell])
            elif sst[cell] > 0.0:
                ice[cell] -= (ICE_MELT_RATE * (1.0 + 0.5 * summer_factor)
                              * ice[cell])
            ice[cell] = _clamp01(ice[cell])

        # OC-3: fish growth (EC-3 approach form), then migration,
        # then drift. Growth K reuses the EC-3 neighbour form.
        for cell in ocean_cells:
            nb_sum = 0.0
            nb_count = 0
            for nb in _neighbours(cell):
                if mask[nb] == 0:
                    nb_sum += fish[nb]
                    nb_count += 1
            mean_nb = (nb_sum / nb_count / FISH_K_BASE) if nb_count else 0.0
            reef_frac = 0.0
            reef_count = 0
            for nb in _neighbours(cell):
                if nb in coast_set:
                    reef_frac += max(0.0, min(1.0, reef[nb] / REEF_K_BASE))
                    reef_count += 1
            if reef_count:
                reef_frac /= reef_count
            k_fish = (FISH_K_BASE * _fish_suitability(sst[cell])
                      * (0.75 + 0.25 * mean_nb)
                      * (1.0 + REEF_NURSERY * reef_frac))
            ph_factor = max(0.0, 1.0 - PH_STRESS
                            * max(0.0, PH_REF - ph[cell]))
            fish[cell] += (k_fish - fish[cell]) * FISH_K_R * ph_factor
        for delta in (_fish_migration_deltas(fish, sst, mask),
                      _fish_drift_deltas(fish, mask)):
            for cell in ocean_cells:
                fish[cell] += delta[cell]
        self.fish = fish

        # OC-3: reef growth on coastal cells (adjacent ocean SST
        # mean; pH factor from adjacent ocean pH mean).
        # Sorted order: exact determinism (A-X-2).
        for cell in sorted(coast_set):
            sst_sum = 0.0
            ph_sum = 0.0
            count = 0
            for nb in _neighbours(cell):
                if mask[nb] == 0:
                    sst_sum += sst[nb]
                    ph_sum += ph[nb]
                    count += 1
            if not count:
                continue
            k_reef = REEF_K_BASE * _reef_warmth(sst_sum / count)
            ph_factor = max(0.0, 1.0 - PH_STRESS
                            * max(0.0, PH_REF - ph_sum / count))
            reef[cell] += (k_reef - reef[cell]) * REEF_K_R * ph_factor
        self.reef = reef

        # OC-5: carbon + heat. Activity counted ONCE from the
        # pre-plume town add (never the plume stock). Remainder
        # is defined as emitted - uptake (unmodelled, no
        # radiative effect, no greenhouse term). pH relaxes
        # toward its equilibrium (F2 K_PH lag); reef ph_factor
        # reads the lagged state, never the equilibrium.
        activity = self._pending_emission_activity
        self._pending_emission_activity = 0.0
        emitted = activity * CARBON_PER_PLUME_UNIT
        share = UPTAKE_SHARE_0 * (1.0 - self.cum_uptake / K_SAT)
        share = max(0.0, share)
        uptake = emitted * share
        self.cum_emitted += emitted
        self.cum_uptake += uptake
        if ocean_cells and uptake:
            for rid, cells in self.region_cells.items():
                self.cum_uptake_by_region[rid] = \
                    self.cum_uptake_by_region.get(rid, 0.0) \
                    + uptake * len(cells) / len(ocean_cells)
        if ocean_cells:
            for cell in ocean_cells:
                rid = self.region_id[cell]
                per_cell_share = (self.cum_uptake_by_region[rid]
                                  / len(self.region_cells[rid]))
                ph_eq = PH_REF - per_cell_share / PH_SCALE
                ph[cell] += K_PH * (ph_eq - ph[cell])
        self.ph = ph

        # OC-2: sea level = thermal term + land-ice melt term
        # (LI). The melt term is 0.0 when no land ice is
        # attached (F-LI-2 guard, mirroring EnvironmentWorld's
        # `if ocean is not None` pattern), so every Step 4
        # ocean test on a world without land ice is unaffected.
        # The melt value is the ONLY value OC-2 reads from land
        # ice; OC-2 never reads OC-4 sea ice for sea level
        # (Step 4 ruling 2, unchanged). The scalar is rebuilt
        # from its components each step, so the thermal + melt
        # invariant holds exactly, not within a tolerance.
        if ocean_cells:
            # Migration for Step-4 pickles (FORMAT_VERSION
            # is 2, so version-1 pickles refuse to load under
            # verify_config; this covers only oceans restored
            # outside the checkpoint loader): all its prior sea was
            # thermal-only, so the thermal component starts
            # at the restored scalar and melt at 0.0.
            if not hasattr(self, "thermal_sea_level_m"):
                self.thermal_sea_level_m = self.sea_level_m
                self.melt_sea_level_m = 0.0
            mean_anomaly = (sum(sst[c] for c in ocean_cells)
                            / len(ocean_cells) - SST_REF)
            thermal_term = SL_RATE * mean_anomaly
            self.thermal_sea_level_m += thermal_term
            land_ice = getattr(self.ps, "land_ice", None)
            melt_term = (land_ice.meltwater_sle_m_today()
                         if land_ice is not None else 0.0)
            self.melt_sea_level_m += melt_term
            self.sea_level_m = (self.thermal_sea_level_m
                                + self.melt_sea_level_m)

        # OC-2: erosion on coastal cells, via the one protocol.
        # Sorted order: exact determinism (A-X-2).
        for cell in sorted(coast_set):
            silt_factor = 1.0 / (1.0 + sediment[cell] / K_SED)
            reef_fraction = max(0.0, min(1.0, reef[cell] / REEF_K_BASE))
            reef_factor = 1.0 - REEF_BUFFER * reef_fraction
            erosion = (WAVE_EROSION
                       + SL_EROSION_COEF * max(0.0, self.sea_level_m)
                       + STORM_EROSION_COEF * self.storm_history) \
                * silt_factor * reef_factor
            ps.apply_elevation_change(cell, -erosion, "erosion", "OC-2")
            sediment[cell] = sediment[cell] * (1.0 - SEDIMENT_LOSS) \
                + erosion * SEDIMENT_PER_M
        self.sediment = sediment

        # Mask recompute (elevation + sea-level changes), then
        # region recompute only if the mask changed. Newly
        # drowned cells start at equilibrium SST; emerged cells
        # stop carrying ocean fields.
        changed = self._recompute_mask()
        if changed:
            new_mask = ps._grid_mask
            # Region identities rebuild: redistribute cumulative
            # uptake proportionally to new region sizes, which
            # preserves the uniform per-cell share exactly.
            for cell in changed:
                if new_mask[cell] == 0:
                    self.sst[cell] = sst_equilibrium(lat[cell], day)
                    self.ice_cover[cell] = 0.0
                    self.fish[cell] = 0.0
                    self.ph[cell] = PH_REF
                else:
                    self.sst[cell] = 0.0
                    self.ice_cover[cell] = 0.0
                    self.fish[cell] = 0.0
                    self.ph[cell] = PH_REF
            self._recompute_regions()
            total_cells = sum(len(c) for c in self.region_cells.values())
            if total_cells:
                self.cum_uptake_by_region = {
                    rid: self.cum_uptake * len(cells) / total_cells
                    for rid, cells in self.region_cells.items()}
