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

    # -- Programme 4 follow-ups (additive; existing gate
    # behaviour above is untouched) -----------------------------

    def check_all(self, kinds, town_name: str,
                  resource: Optional[str] = None) -> List[str]:
        """Every blocking refusal across kinds, in order (S6-C2).

        check_many reports the first block only; this returns the
        full block set so multi-cause sites stop looking
        single-cause. Empty list means no gate blocks.
        """
        out = []
        for kind in kinds:
            refusal = self.check(kind, town_name, resource)
            if refusal is not None:
                out.append(refusal)
        return out

    def check_and_record(self, kind: str, town_name: str,
                         resource: Optional[str] = None,
                         day: Optional[int] = None) -> Optional[str]:
        """check() plus steward and failed-site recording.

        Appends one steward entry per call and, on a block, one
        failed-site entry (S6-C34, S6-C29). Returns the refusal
        or None, exactly as check() would.
        """
        refusal = self.check(kind, town_name, resource)
        when = day if day is not None else self._last_day
        rec = self._steward.setdefault(
            town_name, {"town": town_name, "checks": [], "rechecks": []})
        rec["checks"].append({"day": when, "kind": kind,
                              "resource": resource, "refusal": refusal})
        if refusal is not None:
            self.record_refusal(town_name, refusal, day=when)
        return refusal

    def steward_record(self, town_name: str) -> Dict[str, Any]:
        """Per-town steward gate-status record (S6-C34), copied."""
        rec = self._steward.get(town_name)
        if rec is None:
            return {"town": town_name, "checks": [], "rechecks": []}
        return {"town": town_name, "checks": list(rec["checks"]),
                "rechecks": list(rec["rechecks"])}

    def record_refusal(self, town_name: str, refusal: str,
                       day: Optional[int] = None) -> Dict[str, Any]:
        """Record one failed site for town and cell (S6-C29).

        Later siting reads this history: score_cell penalises
        failed cells, and succession reads it (S6-C28).
        """
        when = day if day is not None else self._last_day
        cell = _cell_of(town_name, self.towns, self.ps, self.grid)
        entry = {"town": town_name, "cell": cell, "refusal": refusal,
                 "day": when}
        self._failed_sites.setdefault(town_name, []).append(entry)
        if cell is not None:
            self._failed_cells.setdefault(cell, []).append(entry)
        return dict(entry)

    def failed_history(self, town_name: str) -> List[Dict[str, Any]]:
        """Failed-site history for one town, copied (S6-C29)."""
        return [dict(e) for e in self._failed_sites.get(town_name, [])]

    def failed_cells(self) -> Dict[int, List[Dict[str, Any]]]:
        """Failed-site history keyed by cell, copied (S6-C29)."""
        return {c: [dict(e) for e in v]
                for c, v in self._failed_cells.items()}

    def cell_failure_count(self, cell: int) -> int:
        """Number of recorded failures on one cell (S6-C29)."""
        return len(self._failed_cells.get(cell, []))

    def temp_history(self, town_name: str) -> List[float]:
        """Recorded D-1 temperatures for one town (S6-C9)."""
        return list(self._temp_history.get(town_name, []))

    def rain_history(self, town_name: str) -> List[float]:
        """Recorded D-1 rainfall values for one town (S6-C9).

        Rainfall is captured as a gate input here; no rainfall
        block threshold is set by this build (that needs a
        tribunal-set threshold, deferred).
        """
        return list(self._rain_history.get(town_name, []))

    def sea_level_history(self) -> List[float]:
        """Recorded sea levels per begin_day call (S6-C12)."""
        return list(self._sea_history)

    def climate_cycle_summary(self, town_name: str) -> Dict[str, Any]:
        """Cycle summary over recorded D-1 temperatures (S6-C9)."""
        hist = self._temp_history.get(town_name, [])
        if not hist:
            return {"town": town_name, "n": 0, "mean": None,
                    "min": None, "max": None, "outside_share": None}
        outside = sum(1 for t in hist
                      if t < CLIMATE_MIN_C or t > CLIMATE_MAX_C)
        return {"town": town_name, "n": len(hist),
                "mean": sum(hist) / len(hist), "min": min(hist),
                "max": max(hist), "outside_share": outside / len(hist)}

    def climate_cycle_verdict(self, town_name: str) -> Optional[str]:
        """Cycle climate verdict (S6-C9): block when the MEAN of
        recorded D-1 temperatures falls outside the existing
        climate band. Reuses CLIMATE_MIN_C/CLIMATE_MAX_C; no new
        threshold. None with no history (pass on absent data,
        like every other gate).
        """
        summary = self.climate_cycle_summary(town_name)
        mean = summary["mean"]
        if mean is None:
            return None
        if mean < CLIMATE_MIN_C or mean > CLIMATE_MAX_C:
            return REF_CLIMATE_TEMPERATURE
        return None

    def mine_grade(self, town_name: str, resource: str) -> Optional[float]:
        """Seam grade for one town's cell (S6-C10).

        Uses ps.grade() when the attached stocks offer it, else
        the seam remaining/initial ratio. None when the town is
        unattached or grade data is absent.
        """
        cell = _cell_of(town_name, self.towns, self.ps, self.grid)
        if cell is None or self.ps is None:
            return None
        grade_fn = getattr(self.ps, "grade", None)
        if callable(grade_fn):
            try:
                return float(grade_fn(cell, resource))
            except Exception:
                return None
        try:
            stock = self.ps.seam_stock[resource][cell]
            initial = self.ps.seam_initial[resource][cell]
            if initial <= 0.0:
                return 0.0
            return float(stock) / float(initial)
        except Exception:
            return None

    def check_mine_grade(self, town_name: str,
                         resource: str) -> Optional[str]:
        """Below-grade mine block (S6-C10): grade under the filed
        GRADE_FLOOR blocks. Existing check("mine") is unchanged
        and still passes any positive seam; this is the grade
        leg the old gate lacked.
        """
        grade = self.mine_grade(town_name, resource)
        if grade is not None and grade < GRADE_FLOOR:
            return REF_MINE_GRADE
        return None

    def check_fault_zone(self, town_name: str) -> Optional[str]:
        """Neighbour-cell fault block (S6-C11): any neighbour cell
        at or above STRESS_THRESHOLD blocks with fault:proximity.
        Own-cell stress still goes through check("fault").
        """
        cell = _cell_of(town_name, self.towns, self.ps, self.grid)
        if cell is None:
            return None
        prev = self._prev.get(town_name)
        if prev is None:
            return None
        zone = prev.get("fault_zone")
        if zone is not None and zone >= STRESS_THRESHOLD:
            return REF_FAULT_PROXIMITY
        return None

    def flood_inputs(self, town_name: str) -> Dict[str, Any]:
        """Flood-gate inputs beyond still-water sea level (S6-C12).

        Tide comes from ocean.tide_range when the attached ocean
        offers it; trend is the recorded sea-level slope per day;
        rainfall is the last recorded D-1 rainfall. Missing inputs
        read None and never invent a block. Intrusion, erosion,
        and harbour legs have no gate-readable field in the
        attached worlds and stay deferred (see report).
        """
        cell = _cell_of(town_name, self.towns, self.ps, self.grid)
        if cell is None:
            return {}
        prev = self._prev.get(town_name, {})
        exposure = prev.get("exposure")
        tide = None
        if self.ocean is not None:
            tide_fn = getattr(self.ocean, "tide_range", None)
            if callable(tide_fn):
                try:
                    tide = float(tide_fn(cell, self._last_day))
                except Exception:
                    tide = None
        tide_adjusted = None
        if exposure is not None and tide is not None:
            tide_adjusted = exposure - tide
        trend = None
        if len(self._sea_history) >= 2:
            trend = ((self._sea_history[-1] - self._sea_history[0])
                     / max(1, len(self._sea_history) - 1))
        rain = self._rain_history.get(town_name, [])
        return {"exposure": exposure, "tide": tide,
                "tide_adjusted_exposure": tide_adjusted,
                "sea_level_trend_per_day": trend,
                "rainfall_last": rain[-1] if rain else None}

    def check_flood_tide(self, town_name: str) -> Optional[str]:
        """Tide-adjusted flood block (S6-C12): tide-adjusted
        exposure at or below the existing FLOOD_FREEBOARD_M
        blocks. Reuses the existing freeboard threshold; no new
        threshold. Other flood legs stay input-only.
        """
        adjusted = self.flood_inputs(town_name).get(
            "tide_adjusted_exposure")
        if adjusted is not None and adjusted <= FLOOD_FREEBOARD_M:
            return REF_FLOOD_TIDE
        return None

    def recheck_occupied(self, town_name: str) -> List[str]:
        """Occupied-town recheck (S6-C8): rerun the site gate
        order against the latest D-1 snapshot and flag the
        outcome on the steward record. Evacuation, hardening,
        abandonment, and insurance actions belong to other
        modules and stay deferred; the flag itself lands here.
        """
        refusals = self.check_all(GATE_ORDER_SITE, town_name)
        rec = self._steward.setdefault(
            town_name, {"town": town_name, "checks": [], "rechecks": []})
        rec["rechecks"].append({"day": self._last_day,
                                "refusals": list(refusals)})
        return refusals

    def score_cell(self, cell: int, child_share: Optional[float] = None,
                   frontier: bool = False,
                   zone: Optional[str] = None) -> float:
        """Site-quality score for one cell (S6-C4, S6-C35, S6-C27,
        S6-C23, S6-C29, S6-C14). Unit weights, documented here:
        +1 each for soil, aquifer, and any positive seam present;
        plus the attached rainfall_factor (its own 0.2-1.2 scale);
        -1 for floodplain; -1 for industry-relief terrain; -2 per
        recorded failure on the cell; -1 when a placed town sits
        in an adjacent cell (spacing); +child_share on safe
        ground only (floodplain-free and below relief limit);
        +1 for frontier cells (garrison-anchoring preference);
        -2 for "restricted" zones; -2 for taboo sacred cells.
        Missing inputs contribute 0, never a penalty by default.
        """
        score = 0.0
        ps = self.ps
        safe = True
        if ps is not None:
            try:
                if (ps.soil_stock[cell] or 0.0) > 0.0:
                    score += 1.0
                if (ps.aquifer_stock[cell] or 0.0) > 0.0:
                    score += 1.0
                seam = ps.seam_stock or {}
                if any((vals[cell] or 0.0) > 0.0
                       for vals in seam.values()):
                    score += 1.0
                if hasattr(ps, "rainfall_factor"):
                    score += float(ps.rainfall_factor(cell))
                if (ps.floodplain[cell] or 0) == 1:
                    score -= 1.0
                    safe = False
                grad = ps._gradient[cell] if hasattr(ps, "_gradient") else None
                if grad is not None and grad >= INDUSTRY_MAX_RELIEF_M:
                    score -= 1.0
                    safe = False
            except Exception:
                pass
        failures = self._failed_cells.get(cell)
        if failures:
            score -= 2.0 * len(failures)
        if ps is not None:
            try:
                placed = set((ps.town_cells or {}).values())
                ci = cell_lat_lon(cell)
                for other in placed:
                    oi = cell_lat_lon(other)
                    if max(abs(ci[0] - oi[0]),
                           abs(ci[1] - oi[1])) <= 1:
                        score -= 1.0
                        break
            except Exception:
                pass
        if child_share is not None and safe:
            score += float(child_share)
        if frontier:
            score += 1.0
        if zone == "restricted":
            score -= 2.0
        if self._sacred_cells.get(cell, {}).get("taboo"):
            score -= 2.0
        return score

    def place_town_scored(self, town_name: str,
                          child_share: Optional[float] = None,
                          frontier_cells=None,
                          zones: Optional[Dict[int, str]] = None):
        """Scored placement (S6-C4): place one town on the
        highest-scoring free land cell, ties to the lowest cell
        id (deterministic). place_town() rng placement is
        unchanged; this is the quality-aware path the old
        placement lacked. frontier_cells is a set of frontier
        cell ids; zones maps cell id to a zone label.
        Raises ValueError with no grid, no planet stocks, an
        unknown town, or no unoccupied land cell left.
        """
        if self.grid is None:
            raise ValueError("scored placement needs a grid")
        if self.ps is None:
            raise ValueError("scored placement needs planet stocks")
        town = self.towns.get(town_name)
        if town is None:
            raise ValueError(f"unknown town: {town_name!r}")
        existing = _cell_of(town_name, self.towns, self.ps, self.grid)
        if existing is not None:
            lat = float(getattr(town, "lat"))
            lon = float(getattr(town, "lon"))
            return attach_town(town_name, lat, lon, "rule")
        occupied = set(self.ps.town_cells.values())
        frontier_cells = set(frontier_cells or ())
        zones = zones or {}
        free = [c for c in range(NCELLS)
                if self.grid.mask[c] == 1 and c not in occupied]
        if not free:
            raise ValueError("no unoccupied land cell left")
        best = max(free, key=lambda c: (
            self.score_cell(c, child_share=child_share,
                            frontier=c in frontier_cells,
                            zone=zones.get(c)),
            -c))
        lat, lon = cell_center(best)
        town.lat = lat
        town.lon = lon
        self.ps.town_cells[town_name] = best
        if town_name not in self._placed:
            self._placed.append(town_name)
        return attach_town(town_name, lat, lon, "rule")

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

    def terrain_route_km(self, cell_a: int, cell_b: int) -> float:
        """Terrain-aware route kilometres (S6-C5): great-circle
        segments along the cell line, each scaled by
        1 + grade, where grade is elevation change over
        horizontal segment metres (dimensionless, no invented
        constant). Falls back to plain great-circle when
        elevation data is absent. Never overrides registry
        rows; see file_route_rows_adjusted.
        """
        if cell_a == cell_b:
            return 0.0
        path = self._bresenham_cells(cell_a, cell_b)
        elev = None
        if self.ps is not None:
            elev = getattr(self.ps, "_grid_elevation", None)
        total = 0.0
        for first, second in zip(path, path[1:]):
            seg = grid_distance_km(first, second)
            if elev is not None:
                try:
                    e0, e1 = elev[first], elev[second]
                    if e0 is not None and e1 is not None and seg > 0.0:
                        seg *= 1.0 + abs(e1 - e0) / (seg * 1000.0)
                except Exception:
                    pass
            total += seg
        return total

    def file_route_rows_adjusted(self, registry) -> List[Tuple[str, str, float]]:
        """File terrain-adjusted route rows (S6-C5).

        Mirrors file_route_rows, but files terrain_route_km
        instead of centre-to-centre great-circle km. A row is
        filed ONLY when the pair has no registry row in either
        order; live rows are never overridden. Returns the filed
        (a, b, km) rows in sorted-pair order.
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
                km = self.terrain_route_km(cell_a, cell_b)
                registry.routes[(a, b)] = RouteLeg(
                    a, b, km,
                    registry.town_country.get(a, ""),
                    registry.town_country.get(b, ""))
                filed.append((a, b, km))
        return filed

    def request_variance(self, town_name: str, refusal: str,
                         action: str) -> Dict[str, Any]:
        """Variance/mitigation/appeal request record (S6-C6).

        Status stays "pending": the live permit effect belongs
        to construction.py and is deferred, never invented here.
        """
        if action not in VARIANCE_ACTIONS:
            raise ValueError(f"unknown variance action: {action!r}")
        entry = {"town": town_name, "refusal": refusal, "action": action,
                 "status": "pending", "day": self._last_day}
        self._variances.setdefault(town_name, []).append(entry)
        return dict(entry)

    def variance_requests(self, town_name: str) -> List[Dict[str, Any]]:
        """Variance/mitigation/appeal requests for one town (S6-C6)."""
        return [dict(e) for e in self._variances.get(town_name, [])]

    @staticmethod
    def apply_lateral_drawdown(values, cell: int, amount: float):
        """Equal-share lateral drawdown (S6-C41, computation only).

        Pumping one cell lowers its 8 neighbours: the pumped
        amount splits equally across the cell plus its in-range
        neighbours, so mass is conserved and no coefficient is
        invented. Returns a new list; the input is untouched.
        Live draw_aquifer wiring stays in planet_stocks.py.
        """
        out = list(values)
        nbs = [nb for nb in neighbours(cell) if 0 <= nb < len(out)]
        share = float(amount) / (1 + len(nbs))
        if 0 <= cell < len(out):
            out[cell] -= share
        for nb in nbs:
            out[nb] -= share
        return out

    def site_facility(self, kind: str, town_name: str,
                      cell: int) -> Dict[str, Any]:
        """Facility cell record (S6-C15 school, S6-C16 police
        station, S6-C32 clinic/hospital). The record and the
        distance helpers land here; education, security, and
        health module wiring stays deferred.
        """
        if kind not in FACILITY_KINDS:
            raise ValueError(f"unknown facility kind: {kind!r}")
        entry = {"kind": kind, "town": town_name, "cell": cell,
                 "day": self._last_day}
        self._facilities[f"{kind}:{town_name}"] = entry
        return dict(entry)

    def facility_record(self, kind: str, town_name: str) -> Optional[Dict[str, Any]]:
        """Facility cell record for one kind and town, copied."""
        entry = self._facilities.get(f"{kind}:{town_name}")
        return dict(entry) if entry is not None else None

    def facility_cell(self, kind: str, town_name: str) -> Optional[int]:
        """Cell of one facility record, else None."""
        entry = self._facilities.get(f"{kind}:{town_name}")
        return entry["cell"] if entry is not None else None

    @staticmethod
    def response_distance_km(cell_a: int, cell_b: int) -> float:
        """Station-to-site distance in km (S6-C16)."""
        return grid_distance_km(cell_a, cell_b)

    @staticmethod
    def care_distance_km(cell_a: int, cell_b: int) -> float:
        """Facility-to-patient distance in km (S6-C32)."""
        return grid_distance_km(cell_a, cell_b)

    def commute_km(self, town_name: str, job_cells) -> Optional[float]:
        """Nearest-job commute distance in km (S6-C33).

        job_cells is caller-supplied: live job locations belong
        to other modules and stay deferred. None when the town
        is unattached or no job cell is given.
        """
        cell = _cell_of(town_name, self.towns, self.ps, self.grid)
        if cell is None or not job_cells:
            return None
        return min(grid_distance_km(cell, job) for job in job_cells)

    def commute_record(self, town_name: str,
                       job_cells) -> Dict[str, Any]:
        """Commute record for one town (S6-C33), copied on read."""
        entry = {"town": town_name, "job_cells": list(job_cells),
                 "km": self.commute_km(town_name, job_cells),
                 "day": self._last_day}
        self._commutes[town_name] = entry
        return dict(entry)

    def citizen_notice(self, town_name: str, refusal: str,
                       message: str = "") -> Dict[str, Any]:
        """Citizen siting notice record (S6-C31). Live notice
        delivery, protest, and relocation paths belong to other
        modules and stay deferred.
        """
        entry = {"town": town_name, "refusal": refusal,
                 "message": message, "day": self._last_day}
        self._notices.setdefault(town_name, []).append(entry)
        return dict(entry)

    def notices(self, town_name: str) -> List[Dict[str, Any]]:
        """Citizen siting notices for one town (S6-C31)."""
        return [dict(e) for e in self._notices.get(town_name, [])]

    def household_water_fallback(self, town_name: str,
                                 source: str) -> Dict[str, Any]:
        """Household water fallback record (S6-C31)."""
        entry = {"town": town_name, "source": source,
                 "day": self._last_day}
        self._water_fallbacks.setdefault(town_name, []).append(entry)
        return dict(entry)

    def water_fallbacks(self, town_name: str) -> List[Dict[str, Any]]:
        """Household water fallback records for one town (S6-C31)."""
        return [dict(e) for e in self._water_fallbacks.get(town_name, [])]

    def consecrate_cell(self, cell: int, name: Optional[str] = None,
                        taboo: bool = False) -> Dict[str, Any]:
        """Sacred-site cell record (S6-C14). Taboo cells cost
        -2 in score_cell, so consecration has a siting effect
        here; faith-module wiring stays deferred.
        """
        entry = {"cell": cell, "name": name, "taboo": bool(taboo),
                 "day": self._last_day}
        self._sacred_cells[cell] = entry
        return dict(entry)

    def sacred_cell(self, cell: int) -> Optional[Dict[str, Any]]:
        """Sacred-site record for one cell, copied, else None."""
        entry = self._sacred_cells.get(cell)
        return dict(entry) if entry is not None else None

    def sacred_cells(self) -> Dict[int, Dict[str, Any]]:
        """All sacred-site cell records, copied (S6-C14)."""
        return {c: dict(e) for c, e in self._sacred_cells.items()}

    def taboo_cells(self) -> List[int]:
        """Cells marked taboo (S6-C14)."""
        return [c for c, e in self._sacred_cells.items() if e["taboo"]]

    def refuse_with_fallback(self, town_name: str, population: float,
                             cell: Optional[int] = None) -> Dict[str, Any]:
        """Informal-settlement record for refused ground (S6-C20).

        Call when a formation refusal leaves a population without
        formal ground: the population gains an informal, camp, or
        nomadic record instead of vanishing. Population-system
        effects belong to other modules and stay deferred.
        """
        at = cell if cell is not None else _cell_of(
            town_name, self.towns, self.ps, self.grid)
        entry = {"town": town_name, "population": float(population),
                 "cell": at, "kind": "informal_settlement",
                 "day": self._last_day}
        self._informal[town_name] = entry
        return dict(entry)

    def informal_settlements(self) -> Dict[str, Dict[str, Any]]:
        """All informal-settlement records, copied (S6-C20)."""
        return {t: dict(e) for t, e in self._informal.items()}

    def inherit_refusal_memory(self, heir_name: str,
                               parent_name: str) -> List[Dict[str, Any]]:
        """Copy a parent town's refusal history to an heir (S6-C28)."""
        inherited = [dict(e)
                     for e in self._failed_sites.get(parent_name, [])]
        self._failed_sites.setdefault(heir_name, []).extend(inherited)
        return inherited

    def succession_escape(self, heir_name: str) -> Dict[str, Any]:
        """Succession escape verdict for one heir town (S6-C28).

        Escape is available when the heir is unattached, or when
        its cell carries no failure history and no site gate
        currently blocks it. Returns the verdict with its inputs.
        """
        cell = _cell_of(heir_name, self.towns, self.ps, self.grid)
        if cell is None:
            return {"heir": heir_name, "cell": None, "blocked": [],
                    "failed_history": False, "escape": True}
        blocked = self.check_all(GATE_ORDER_SITE, heir_name)
        failed = bool(self._failed_cells.get(cell))
        return {"heir": heir_name, "cell": cell, "blocked": blocked,
                "failed_history": failed,
                "escape": (not blocked) and (not failed)}

    def record_liability(self, town_name: str, risk: str,
                         claim: Optional[str] = None) -> Dict[str, Any]:
        """Siting liability record for one town (S6-C24). Payment
        and compensation mechanics belong to legal/finance modules
        and stay deferred; the record lands here.
        """
        entry = {"town": town_name, "risk": risk, "claim": claim,
                 "status": "recorded", "day": self._last_day}
        self._liabilities.setdefault(town_name, []).append(entry)
        return dict(entry)

    def liabilities(self, town_name: str) -> List[Dict[str, Any]]:
        """Siting liability records for one town (S6-C24)."""
        return [dict(e) for e in self._liabilities.get(town_name, [])]

    def gate_risk_screen(self, town_name: str) -> Dict[str, Any]:
        """Gate-risk mortgage screen (S6-C18, computation only).

        risk_factor is blocked site kinds over all site kinds;
        suggested_haircut equals risk_factor (proportional v1,
        not a price). Housing-module pricing wiring stays
        deferred.
        """
        refusals = self.check_all(GATE_ORDER_SITE, town_name)
        kinds = len(GATE_ORDER_SITE)
        risk = len(refusals) / kinds if kinds else 0.0
        return {"town": town_name, "refusals": refusals,
                "risk_factor": risk, "suggested_haircut": risk}

    def spillover_demand(self, blocked_town: str,
                         neighbour_towns) -> Dict[str, float]:
        """Gate-driven spillover demand shares (S6-C19).

        One unit of refused demand splits equally across the
        given neighbours (equal-share v1, no invented
        coefficient). Empty dict with no neighbours. Live demand
        wiring belongs to construction.py and stays deferred.
        """
        neighbours_list = list(neighbour_towns or [])
        if not neighbours_list:
            return {}
        share = 1.0 / len(neighbours_list)
        return {name: share for name in neighbours_list}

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
