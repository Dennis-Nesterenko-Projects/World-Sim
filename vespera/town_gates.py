"""Step 6 formation gates (tribunal R6-1..R6-14, DECIDED 2026-10-29).

A formation gate is a BLOCK on site formation for an Earth-attached
town, read from prior-day (D-1) state only (R6-11). Every gate
returns a named refusal (draft item R); silent gates never invent a
cost (R6-10: BLOCK is the framework default, and this build names
no cost gate, so every gate blocks).

Scope rules, all deliberate:
- Gates fire ONLY for attached towns: a town with lat/lon fields
  set (R6-1) whose cell is known. Unattached towns (every Valdris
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

from vespera.country_registry import RouteLeg
from vespera.disasters import STRESS_THRESHOLD
from vespera.earth_grid import (
    NCELLS,
    attach_town,
    cell_center,
    cell_for_town,
    grid_distance_km,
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
# STRESS_THRESHOLD = 10.0 (vespera/disasters.py). A fault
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

# Gate kinds, in check order: hazards first, then climate,
# water, then the kind-specific gate. First blocking gate wins,
# so the reported refusal is deterministic.
GATE_ORDER_SITE = ("fault", "surge", "flood", "climate", "water", "industry")
GATE_ORDER_MINE = ("fault", "surge", "flood", "climate", "water", "mine")
GATE_ORDER_FARM = ("fault", "surge", "flood", "climate", "water", "farm")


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
        self._placed: List[str] = []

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
        if town_name not in self._placed:
            self._placed.append(town_name)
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
            snap[name] = entry
        return snap

    # -- snapshot round-trip (resume identity, draft item D) -------------

    def snapshot_state(self) -> Dict[str, Any]:
        """Plain-dict snapshot state (pickle-safe)."""
        return {"prev": self._prev, "current": self._current}

    def restore_snapshot_state(self, state: Dict[str, Any]) -> None:
        """Restore snapshot state from ``snapshot_state`` output."""
        self._prev = dict(state.get("prev", {}))
        self._current = dict(state.get("current", {}))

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

    # -- route kilometres (R6-13) -----------------------------------------

    @staticmethod
    def route_km(registry, a: str, b: str) -> Optional[float]:
        """Registry-first route km. Registry tables are the sole
        live truth: a pair with no registry row returns None,
        never a geometry invention."""
        leg = registry.routes.get((a, b)) or registry.routes.get((b, a))
        return float(leg.km) if leg is not None else None

    def file_route_rows(self, registry) -> List[Tuple[str, str, float]]:
        """File geometry-proposed rows for placed-town pairs.

        A row is filed ONLY when the pair has no registry row in
        either order; live rows are never overridden. Countries
        come from the registry's town mapping, "" when unknown.
        Returns the filed (a, b, km) rows in sorted-pair order.
        Raises ValueError with no grid.
        """
        if self.grid is None:
            raise ValueError("route filing needs a grid")
        placed = sorted(
            name for name in self.towns
            if _cell_of(name, self.towns, self.ps, self.grid) is not None)
        filed = []
        for i, a in enumerate(placed):
            for b in placed[i + 1:]:
                if (a, b) in registry.routes or (b, a) in registry.routes:
                    continue
                cell_a = _cell_of(a, self.towns, self.ps, self.grid)
                cell_b = _cell_of(b, self.towns, self.ps, self.grid)
                km = grid_distance_km(cell_a, cell_b)
                registry.routes[(a, b)] = RouteLeg(
                    a, b, km,
                    registry.town_country.get(a, ""),
                    registry.town_country.get(b, ""))
                filed.append((a, b, km))
        return filed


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
    None and gates stay absent, so Valdris-only chains keep
    behaviour identical. It runs before day-1 formation when
    called at the start of a world's first step.

    Disasters source is ps.disasters ONLY (blocker 5):
    world.disasters is never read and never substituted.
    When ps.disasters is absent, gates still attach with
    disasters None and ``gates.disasters_absent`` True, so
    fault and surge pass on absent input (R7-10) while the
    other kinds still gate; the absence is recorded, never
    silent. Existing towns are placed at wiring (formation
    for existing towns, blocker 2); Valdris-only chains skip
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
    gates.disasters_absent = disasters is None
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
