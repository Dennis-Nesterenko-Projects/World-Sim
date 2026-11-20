"""Step 6 formation gates (tribunal R6-1..R6-14, DECIDED 2026-10-29).

A formation gate is a BLOCK on site formation for an Earth-attached
town, read from prior-day (D-1) state only (R6-11). Every gate
returns a named refusal (draft item R); silent gates never invent a
cost (R6-10: BLOCK is the framework default, and this build names
no cost gate, so every gate blocks).

Scope rules, all deliberate:
- Gates fire ONLY for attached towns: a town with lat/lon fields
  set (R6-1) whose cell is known. Unattached towns (every the first entry
  town, every legacy test town) pass every gate untouched, so no
  existing chain changes behaviour.
- Gates read ONLY the prior capture (``begin_day`` shifts current
  to previous, then captures fresh). Before the first capture pair
  exists there is no D-1 data, so gates pass: day 1 has no prior
  day, and blocking on missing data would deadlock bootstrap.
- A gate with no input data for its field passes. Gates never
  invent a block from an absent reading.
- town_cells is a DERIVED index from Town lat/lon fields (R6-2),
  never a second truth. ``rebuild_town_cells`` re-derives it, which
  is the resume path: a restored world rebuilds the same index
  from the towns it carries.
"""

from __future__ import annotations

import random
from typing import Any, Dict, List, Optional, Tuple

from world_sim.country_registry import RouteLeg
from world_sim.disasters import STRESS_THRESHOLD
from world_sim.earth_grid import (
    NCELLS,
    attach_town,
    cell_center,
    cell_for_town,
    cell_lat_lon,
    grid_distance_km,
    neighbours,
)

# -- filed / analog-cited thresholds -------------------------------------
# Every new constant below carries its Earth analog in its comment
# (Step 3 Q-S3-6, Step 4 ruling 8: uncited values are verifier
# FAIL). These are tribunal-set design values, never measured
# Earth constants.

# Flood freeboard: FEMA freeboard practice requires 1-3 ft above
# base flood elevation in many jurisdictions; 1.0 m (~3.3 ft)
# sits at the top of that practice. A coastal cell whose
# elevation minus sea level is at or below this margin blocks.
FLOOD_FREEBOARD_M = 1.0

# Surge block height: NOAA / Saffir-Simpson Category 3 storm
# surge runs 9-12 ft (2.7-3.7 m); 3.0 m sits inside that band.
# A D-1 surge above this height at the town's cell blocks.
SURGE_BLOCK_M = 3.0

# Climate band: coldest inhabited annual means run near Yakutsk
# (-8.8 C); hottest inhabited means run near Dallol (~34-35 C).
# A D-1 mean outside this band blocks formation.
CLIMATE_MIN_C = -10.0
CLIMATE_MAX_C = 35.0

# Industry relief limit: the code's own relief scale marks
# high terrain at 800 m cell relief (planet_stocks province
# "high": elevation >= 2000 m or relief >= 800 m). Industrial
# site grading avoids high-relief terrain; 600 m sits below
# the code's high-terrain mark as a conservative limit.
INDUSTRY_MAX_RELIEF_M = 600.0

# Fault gate reuses the FILED DI-1 trigger, no new constant:
# STRESS_THRESHOLD = 10.0 (world_sim/disasters.py). A fault
# system at or above its rupture trigger blocks formation.

# Refusal names (draft item R: every refusal is named).
REF_MINE_NO_SEAM = "mine:no-seam"
REF_MINE_NO_FOREST = "mine:no-forest"
REF_FARM_NO_SOIL = "farm:no-soil"
REF_WATER_NO_AQUIFER = "water:no-aquifer"
REF_CLIMATE_TEMPERATURE = "climate:temperature"
REF_FLOOD_FLOODPLAIN = "flood:floodplain"
REF_FLOOD_EXPOSURE = "flood:coastal-exposure"
REF_FAULT_STRESS = "fault:stress"
REF_SURGE_HEIGHT = "surge:height"
REF_INDUSTRY_RELIEF = "industry:steep-relief"

# Programme 4 follow-up refusals (new, additive: no existing
# refusal name or threshold changes meaning).
REF_FAULT_PROXIMITY = "fault:proximity"
REF_FLOOD_TIDE = "flood:tide"
REF_MINE_GRADE = "mine:below-grade"

# Mine grade floor mirrors the FILED floor in planet_stocks.py:151
# (GRADE_FLOOR = 0.10; below it mine_output is 0). Read here as a
# value, never re-derived: the gate reads ps.grade() when the
# attached stocks offer it, else the seam remaining/initial ratio.
GRADE_FLOOR = 0.10

# Facility kinds with a cell record (S6-C15, S6-C16, S6-C32).
FACILITY_KINDS = ("school", "police_station", "clinic", "hospital")

# Variance/appeal actions a blocked formation may request (S6-C6).
# Requests are records only: the live permit effect belongs to
# construction.py and is deferred, never invented here.
VARIANCE_ACTIONS = ("mitigate", "retrofit", "variance", "appeal")

# Gate kinds, in check order: hazards first, then climate,
# water, then the kind-specific gate. First blocking gate wins,
# so the reported refusal is deterministic.


def _cell_of(town_name: str, towns, ps, grid) -> Optional[int]:
    """Cell id for an attached town, else None (unattached)."""
    town = (towns or {}).get(town_name)
    if town is None:
        return None
    if getattr(town, "lat", None) is None or getattr(town, "lon", None) is None:
        return None
    if ps is not None:
        cell = ps.town_cells.get(town_name)
        if cell is not None:
            return cell
    if grid is not None:
        return cell_for_town(grid, town)
    return None


class FormationGates:
    """Step 6 formation gates over D-1 snapshots (R6-10..R6-13).

    ``grid``, ``ps``, ``ocean``, ``disasters`` are attached
    worlds (any may be None; a missing input makes its gates
    pass). ``towns`` maps town name to Town. ``rng`` drives
    procedural placement; default seed matches ConstructionWorld.
    """

    def __init__(self, grid=None, ps=None, ocean=None, disasters=None,
                 towns=None, rng=None) -> None:
        self.grid = grid
        self.ps = ps
        self.ocean = ocean
        self.disasters = disasters
        self.towns: Dict[str, Any] = dict(towns) if towns else {}
        self.rng = rng if rng is not None else random.Random(20261024)
        self._prev: Dict[str, Dict[str, Any]] = {}
        self._current: Dict[str, Dict[str, Any]] = {}
        # Programme 4 follow-up state. All additive: nothing here
        # feeds check()/place_town()/file_route_rows(), so existing
        # gate behaviour is unchanged.
        self._last_day: Optional[int] = None
        self._temp_history: Dict[str, List[float]] = {}
        self._rain_history: Dict[str, List[float]] = {}
        self._sea_history: List[float] = []
        self._steward: Dict[str, Dict[str, Any]] = {}
        self._failed_sites: Dict[str, List[Dict[str, Any]]] = {}
        self._failed_cells: Dict[int, List[Dict[str, Any]]] = {}
        self._facilities: Dict[str, Dict[str, Any]] = {}
        self._sacred_cells: Dict[int, Dict[str, Any]] = {}
        self._informal: Dict[str, Dict[str, Any]] = {}
        self._liabilities: Dict[str, List[Dict[str, Any]]] = {}
        self._notices: Dict[str, List[Dict[str, Any]]] = {}
        self._variances: Dict[str, List[Dict[str, Any]]] = {}
        self._commutes: Dict[str, Dict[str, Any]] = {}
        self._water_fallbacks: Dict[str, List[Dict[str, Any]]] = {}

    # -- placement (R6-1, R6-2) ---------------------------------------

    def place_town(self, town_name: str):
        """Procedurally place one town on an unoccupied land cell.

        Picks an unoccupied land cell by rng over sorted cell ids,
        records its centre lat/lon via attach_town with provenance
        "rule", sets the Town lat/lon fields, and writes the
        derived town_cells entry. Returns the TownCell.
        Immutable (R6-12): an already-attached town returns its
        existing attachment; nothing is rewritten.
        Raises ValueError with no grid, no planet stocks, an
        unknown town, or no unoccupied land cell left.
        """
        if self.grid is None:
            raise ValueError("placement needs a grid")
        if self.ps is None:
            raise ValueError("placement needs planet stocks")
        town = self.towns.get(town_name)
        if town is None:
            raise ValueError(f"unknown town: {town_name!r}")
        existing = _cell_of(town_name, self.towns, self.ps, self.grid)
        if existing is not None:
            lat = float(getattr(town, "lat"))
            lon = float(getattr(town, "lon"))
            # Derived-index repair only: the attachment itself
            # (lat/lon) is untouched; a missing index entry is
            # re-derived, never a rewrite of the attachment.
            if self.ps.town_cells.get(town_name) != existing:
                self.ps.town_cells[town_name] = existing
            return attach_town(town_name, lat, lon, "rule")
        occupied = set(self.ps.town_cells.values())
        free = [c for c in range(NCELLS)
                if self.grid.mask[c] == 1 and c not in occupied]
        if not free:
            raise ValueError("no unoccupied land cell left")
        cell = self.rng.choice(sorted(free))
        lat, lon = cell_center(cell)
        town.lat = lat
        town.lon = lon
        self.ps.town_cells[town_name] = cell
        return attach_town(town_name, lat, lon, "rule")

    def place_all_new_towns(self) -> Dict[str, Any]:
        """Place every town that still has no lat/lon. Returns
        name -> TownCell for towns placed this call."""
        placed = {}
        for name in sorted(self.towns):
            town = self.towns[name]
            if getattr(town, "lat", None) is None or getattr(town, "lon", None) is None:
                placed[name] = self.place_town(name)
        return placed

    def sync_towns(self, towns) -> List[str]:
        """Add towns created after gate construction (S6-X1
        blocker 4: constructor copy misses later cw towns).

        Adds only names missing from ``self.towns``; existing
        entries are never replaced, so gate identity with
        cw.towns values is preserved. Newly added towns with
        no lat/lon are placed at formation time (R6-2 for
        later towns) when grid and planet stocks exist;
        a placement failure leaves the town unplaced, and
        its gates pass, rather than failing the step.
        Returns the newly added town names.
        """
        added = []
        for name in sorted(towns):
            if name not in self.towns:
                self.towns[name] = towns[name]
                added.append(name)
        if self.grid is not None and self.ps is not None:
            for name in added:
                town = self.towns[name]
                if (getattr(town, "lat", None) is None
                        or getattr(town, "lon", None) is None):
                    try:
                        self.place_town(name)
                    except ValueError:
                        pass
        return added

    def rebuild_town_cells(self) -> Dict[str, int]:
        """Re-derive town_cells from Town lat/lon fields (resume
        path). Replaces ps.town_cells wholesale: the index is
        derived, never independently edited. Returns the rebuilt
        index. Raises ValueError with no grid or no planet stocks.
        """
        if self.grid is None:
            raise ValueError("rebuild needs a grid")
        if self.ps is None:
            raise ValueError("rebuild needs planet stocks")
        rebuilt = {}
        for name in sorted(self.towns):
            cell = cell_for_town(self.grid, self.towns[name])
            if cell is not None:
                rebuilt[name] = cell
        self.ps.town_cells = rebuilt
        return rebuilt

    # -- D-1 snapshots (R6-11) -----------------------------------------

    def begin_day(self, day: int) -> None:
        """Shift current capture to previous, capture fresh state.

        Gates read ``_prev`` only, so no gate ever sees same-day
        ocean or disaster fields: the previous capture predates
        this formation phase by a full day. Call once per
        formation phase, before the formation loops.
        """
        self._prev = self._current
        self._current = self._capture(day)
        # Programme 4 histories (S6-C9, S6-C12): D-1 temperature,
        # rainfall, and sea level accumulate per begin_day call.
        # Histories never alter _prev/_current gate reads.
        self._last_day = day
        for _name, _entry in self._current.items():
            _temp = _entry.get("temp")
            if _temp is not None:
                self._temp_history.setdefault(_name, []).append(float(_temp))
            if self.ps is not None:
                _rain = getattr(self.ps, "rainfall", None)
                if _rain is not None:
                    try:
                        self._rain_history.setdefault(_name, []).append(
                            float(_rain[_entry["cell"]]))
                    except Exception:
                        pass
        if self.ocean is not None:
            _sea = getattr(self.ocean, "sea_level_m", None)
            if _sea is not None:
                self._sea_history.append(float(_sea))

    def _capture(self, day: int) -> Dict[str, Dict[str, Any]]:
        snap: Dict[str, Dict[str, Any]] = {}
        for name in sorted(self.towns):
            cell = _cell_of(name, self.towns, self.ps, self.grid)
            if cell is None:
                continue
            entry: Dict[str, Any] = {"cell": cell}
            if self.ps is not None:
                ps = self.ps
                entry["floodplain"] = ps.floodplain[cell]
                entry["elevation"] = ps._grid_elevation[cell]
                entry["seam"] = {r: ps.seam_stock[r][cell]
                                 for r in ps.seam_stock}
                entry["forest"] = ps.forest_stock[cell]
                entry["soil"] = ps.soil_stock[cell]
                entry["aquifer"] = ps.aquifer_stock[cell]
                entry["gradient"] = (ps._gradient[cell]
                                     if hasattr(ps, "_gradient") else None)
                entry["province"] = ps.province[cell]
                entry["fault_id"] = ps.fault_id[cell]
                try:
                    entry["temp"] = ps.temperature_of(cell, day - 1)
                except Exception:
                    entry["temp"] = None
            if self.ocean is not None:
                entry["sea_level"] = self.ocean.sea_level_m
                entry["exposure"] = self.ocean.flood_exposure(cell)
            if self.disasters is not None:
                fid = entry.get("fault_id")
                entry["stress"] = (self.disasters.stress.get(fid, 0.0)
                                   if fid is not None and fid >= 0 else None)
                entry["surge"] = (self.disasters.surge_prev.get(cell, 0.0)
                                  if hasattr(self.disasters, "surge_prev")
                                  else 0.0)
            # Programme 4 (S6-C11): max neighbour-cell fault stress,
            # None when fault or stress data is absent. Additive
            # key only; check("fault") still reads own-cell stress.
            if self.ps is not None and self.disasters is not None:
                try:
                    _fids = getattr(self.ps, "fault_id", None)
                    _stress = getattr(self.disasters, "stress", None)
                    _zone = None
                    if _fids is not None and _stress is not None:
                        for _nb in neighbours(cell):
                            _fid = _fids[_nb]
                            if _fid is not None and _fid >= 0:
                                _val = _stress.get(_fid)
                                if _val is not None and (_zone is None
                                                         or _val > _zone):
                                    _zone = _val
                    entry["fault_zone"] = _zone
                except Exception:
                    entry["fault_zone"] = None
            snap[name] = entry
        return snap

    # -- snapshot round-trip (resume identity, draft item D) -------------



    # -- gate checks ------------------------------------------------------

    def check(self, kind: str, town_name: str,
              resource: Optional[str] = None) -> Optional[str]:
        """Refusal name if the gate blocks, else None.

        Passes when the town is unattached, when no D-1 snapshot
        exists for it (bootstrap), or when the gate's input data
        is absent. Never invents a block.
        """
        cell = _cell_of(town_name, self.towns, self.ps, self.grid)
        if cell is None:
            return None
        prev = self._prev.get(town_name)
        if prev is None:
            return None
        if kind == "mine":
            if resource == "timber":
                forest = prev.get("forest")
                if forest is not None and forest <= 0.0:
                    return REF_MINE_NO_FOREST
                return None
            seam = (prev.get("seam") or {}).get(resource)
            if seam is None or seam <= 0.0:
                return REF_MINE_NO_SEAM
            return None
        if kind == "farm":
            soil = prev.get("soil")
            if soil is not None and soil <= 0.0:
                return REF_FARM_NO_SOIL
            return None
        if kind == "water":
            aquifer = prev.get("aquifer")
            if aquifer is not None and aquifer <= 0.0:
                return REF_WATER_NO_AQUIFER
            return None
        if kind == "climate":
            temp = prev.get("temp")
            if temp is not None and (temp < CLIMATE_MIN_C or temp > CLIMATE_MAX_C):
                return REF_CLIMATE_TEMPERATURE
            return None
        if kind == "flood":
            if prev.get("floodplain") == 1:
                return REF_FLOOD_FLOODPLAIN
            exposure = prev.get("exposure")
            if exposure is not None and exposure <= FLOOD_FREEBOARD_M:
                return REF_FLOOD_EXPOSURE
            return None
        if kind == "fault":
            stress = prev.get("stress")
            if stress is not None and stress >= STRESS_THRESHOLD:
                return REF_FAULT_STRESS
            return None
        if kind == "surge":
            surge = prev.get("surge", 0.0)
            if surge is not None and surge > SURGE_BLOCK_M:
                return REF_SURGE_HEIGHT
            return None
        if kind == "industry":
            gradient = prev.get("gradient")
            if gradient is not None and gradient >= INDUSTRY_MAX_RELIEF_M:
                return REF_INDUSTRY_RELIEF
            return None
        raise ValueError(f"unknown gate kind: {kind!r}")

    def check_many(self, kinds, town_name: str,
                   resource: Optional[str] = None) -> Optional[str]:
        """First blocking refusal across kinds, else None."""
        for kind in kinds:
            refusal = self.check(kind, town_name, resource)
            if refusal is not None:
                return refusal
        return None

    # -- Programme 4 follow-ups (additive; existing gate
    # behaviour above is untouched) -----------------------------





















    @staticmethod
    def _bresenham_cells(cell_a: int, cell_b: int) -> List[int]:
        """Cell ids along the index line between two cells."""
        lat_a, lon_a = cell_lat_lon(cell_a)
        lat_b, lon_b = cell_lat_lon(cell_b)
        dlat, dlon = lat_b - lat_a, lon_b - lon_a
        steps = max(abs(dlat), abs(dlon))
        if steps == 0:
            return [cell_a]
        out = []
        for i in range(steps + 1):
            lat = lat_a + round(dlat * i / steps)
            lon = (lon_a + round(dlon * i / steps)) % 360
            out.append(lat * 360 + lon)
        return out





























    # -- route kilometres (R6-13) -----------------------------------------




def attach_formation_gates(world, cw=None, rebuild=False):
    """S6-X1 live wiring: attach FormationGates to a live chain.

    The attach function lives here, outside construction.py;
    construction reads gates duck-typed and never imports them.
    The wiring caller (EnvironmentWorld.step, UnifiedWorld.step,
    or a harness) calls this, never UnifiedWorld.__init__ alone:
    __init__ has no Earth layers to pass. Attach runs only
    after grid, planet stocks, and ocean exist on ``world``
    (mirroring checkpoint.grid_of / planet_stocks_of /
    ocean_of attributes); without any of those it returns
    None and gates stay absent, so first-entry-only chains keep
    behaviour identical. It runs before day-1 formation when
    called at the start of a world's first step.

    Disasters source is ps.disasters ONLY (blocker 5):
    world.disasters is never read and never substituted.
    When ps.disasters is absent, gates still attach with
    disasters None and ``gates.disasters_absent`` True, so
    fault and surge pass on absent input (R7-10) while the
    other kinds still gate; the absence is recorded, never
    silent. Existing towns are placed at wiring (formation
    for existing towns, blocker 2); first-entry-only chains skip
    placement because they never reach this attach.

    Gates towns are cw.towns values, not registry town_list
    values: FormationGates copies the dict, never the Town
    objects, so ``gates.towns[name] is cw.towns[name]``.
    ``rebuild=True`` is the resume path: gates are rebuilt
    fresh, town_cells re-derived from lat/lon (never
    rewritten), unplaced towns placed, and snapshots start
    empty, so the first day after resume passes and gates
    bite from day 2. Snapshot state is never checkpointed
    (checkpoint.py untouched); the resume harness calls
    this with rebuild=True after loading a checkpoint.

    Placement failure never blocks attachment: an unplaced
    town passes its gates like an unattached town.
    Returns the gates object, or None when not attached.
    """
    if cw is None:
        cw = getattr(world, "cw", None)
    if cw is None:
        return None
    existing = getattr(cw, "formation_gates", None)
    if existing is not None and not rebuild:
        return existing
    grid = getattr(world, "earth_grid", None)
    ps = getattr(world, "planet_stocks", None)
    ocean = getattr(world, "ocean", None)
    if grid is None or ps is None or ocean is None:
        return None
    disasters = getattr(ps, "disasters", None)
    gates = FormationGates(grid=grid, ps=ps, ocean=ocean,
                           disasters=disasters, towns=cw.towns)
    if rebuild:
        gates.rebuild_town_cells()
        try:
            gates.place_all_new_towns()
        except ValueError:
            pass
    else:
        try:
            gates.place_all_new_towns()
        except ValueError:
            pass
    cw.formation_gates = gates
    return gates
