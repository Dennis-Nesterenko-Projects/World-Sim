"""Environment, climate, and ecology for World-Sim, on top of the
safety-net backbone.

WRAP, PLUS A DOCUMENTED ACCOUNTING BOUNDARY
---------------------------------------------
This layer WRAPS ``world_sim/safety_net.py`` (and, through it,
the education / health / emergency / wiring / vehicle /
security-forces / god-mode / central-bank / demographics /
reporting / corruption / expansion / media / transport /
property / insurance / housing / families / companies /
courts / unified backbone).  It follows the school /
hospital / station pattern: a real system with its own
stocks and ledgers — but it does NOT rewrite backbone
ledgers.

WHAT WAS MISSING, AND WHAT THIS ADDS
--------------------------------------
Before this layer, the first entry had no climate at all except
a god-mode storm (forced, labelled, one town) and the
old drought scenario in the detailed-world run.  There
were no seasons, no rainfall, no ecology, no pollution,
and no resource stocks: construction consumed a shared
materials stock, but water, timber, and soil were not
stocks that could run low, and industry left no trace
in the air or the land.

This layer adds, per town (backbone towns plus operating
expansion settlements, created lazily as they appear):

* CLIMATE — a documented sim calendar (reporting: week
  7d, month 30d, quarter 90d, year 360d).  Seasons are
  90-day blocks of the 360-day year: Spring days 1-90,
  Summer 91-180, Autumn 181-270, Winter 271-360.
  Temperature is a documented formula, not real-world
  climate data claimed for the first entry: base 12C + a town
  offset from md5 (in [-2, 2]) + 8 * sin(2*pi*(doy-80)/360)
  + md5 noise in [-1.5, 1.5].  Rainfall is a seasonal
  base (3.0 + 1.2 * sin(2*pi*(doy-100)/360)) plus md5
  noise in [-3, 3], floored at 0.  A 75-day run therefore
  covers Spring only (days 1-75) — stated plainly, not
  filled with seasons that did not occur.
* WEATHER EVENTS — emerging from documented thresholds,
  never scripted per day: rain (daily rain >= 1.0),
  storm (rain >= 4.0 and a md5 wind draw > 0.5),
  flood (rain >= 5.0, or a 3-day rain sum >= 11.0),
  drought (a 10-day rain sum < 15.0, counted as drought
  days and as episodes when the condition starts).
  Thresholds were tuned so every type occurs in a
  75-day run across five towns; the tuning is the
  thresholds themselves, documented here, not a
  scripted event for a specific town or day.
* ECOLOGY — four general spec rows per town (not a
  preset species list, and no real species names used
  as if they were simulated): forest, farmland,
  water_body, wildlife.  Each has a carrying capacity
  K, a growth rate, and a stock that grows logistically
  (r * stock * (1 - stock/K)), is harvested by
  construction/industry activity read from the backbone,
  and is damaged by pollution, drought, storms, and
  floods.  A stock below 5% of K for 10 consecutive
  days collapses: growth stops and the collapse is
  recorded (see distress/closure).
* POLLUTION — a level per town (0-100, abstract units,
  not a preset pollutant list claimed as real
  pollutants).  Daily additions: industry (0.02 per
  backbone operation in the town), transport (0.02 per
  1,000 residents, a documented proxy for the town's
  vehicle/passenger activity), construction (0.5 per
  operation opened that day in the town).  Daily
  removal: 3% decay plus 0.3 per unit of rain (washout).
* RESOURCES — three stocks per town (abstract units):
  water (inflow rain * population * 0.015, outflow
  population * 0.04), timber (inflow 1% of the forest
  stock per day, outflow 0.8 per backbone operation),
  soil (inflow 2.0 recovery per day, outflow 1.5
  farmland harvest plus a pollution term).  Seeds are
  documented primitives: water 10,000, timber 5,000,
  soil 8,000.

BINDING EFFECTS — WHAT ACTUALLY CHANGES
----------------------------------------
1. Water scarcity binds: utility demand multiplier =
   1 + 0.5 * water_scarcity, where water_scarcity =
   clamp(1 - water / (population * 1.0), 0, 1).  A town
   whose water stock falls below one unit per resident
   (the documented per-capita buffer) sees its utility
   demand rise, reported per town per day.
2. Timber scarcity binds: construction cost multiplier
   = 1 + 0.4 * timber_scarcity, where timber_scarcity =
   clamp(1 - timber / 5000, 0, 1) (5000 is the
   documented comfortable stock, equal to the seed).
   Days with any positive timber scarcity (multiplier
   above 1.0) are counted as timber-scarce days (a
   layer count, not a backbone stall).
3. Pollution binds: health demand factor = 1 +
   pollution / 400 (up to 1.25 at pollution 100), and
   ecology stocks lose pollution/100 * 0.002 of stock
   per day.  The health factor is a layer outcome: it
   is NOT written into the health layer's disease
   counts, and disease deaths are never double-counted
   with it.
4. Drought binds: drought days have zero rain inflow
   by construction (the condition is a low 10-day sum),
   so water stocks fall and the utility multiplier
   rises; flood and storm days damage ecology stocks
   directly (flood 2% of stock, storm 1% of stock).

ACCOUNTING BOUNDARY (read this before claiming more)
-----------------------------------------------------
Climate, weather, ecology, pollution, and resource
stocks are THIS layer's ledgers, seeded as documented
primitives.  They are never added to a backbone total,
and backbone ledgers are never mutated: backbone
operations are READ (count, workforce, opened day,
starved days) never written; demographics cohorts are
READ, never written; the health layer's disease counts
are READ, never written.  Construction stall-days
reported here are the backbone's own starved-day
increases, read-only, and are never claimed as caused
by this layer unless they coincide with a timber-scarce
day (reported as a coincidence count, not a causal
claim).

No real LLM call, no voting, no god-mode interventions
in this run, no rollback, no second country (the first entry
only).  Ecology and resource stocks are abstract units
by town and type only; no named species, forest, lake,
or mine is modelled.  Determinism: hashlib.md5, never
Python hash(), for every threshold and timing.
"""

from __future__ import annotations

import hashlib
import math
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from world_sim.disasters import (
    KNOWN_KINDS, disasters_of, housing_stocks_of)
from world_sim.land_ice import land_ice_of
from world_sim.ocean import ocean_of
from world_sim.planet_stocks import planet_stocks_of
from world_sim.safety_net import SafetyNetWorld
from world_sim.services import TOWNS, TOWN_POPULATION

# -- calendar ---------------------------------------------------------
SEASONS: Tuple[Tuple[str, int, int], ...] = (
    ("Spring", 1, 90),
    ("Summer", 91, 180),
    ("Autumn", 181, 270),
    ("Winter", 271, 360),
)

# -- weather thresholds (documented, tuned, never scripted) -----------
RAIN_THRESHOLD = 1.0
STORM_RAIN = 4.0
STORM_WIND = 0.5
FLOOD_RAIN = 5.0
FLOOD_3DAY = 11.0
DROUGHT_10DAY = 15.0

# -- ecology spec rows -------------------------------------------------
# (key, carrying capacity, daily growth rate)
ECO_SPECS: Tuple[Tuple[str, float, float], ...] = (
    ("forest", 1000.0, 0.020),
    ("farmland", 800.0, 0.015),
    ("water_body", 600.0, 0.010),
    ("wildlife", 500.0, 0.025),
)
ECO_SEED_FRACTION = 0.60  # stocks start at 60% of K
COLLAPSE_FRACTION = 0.05
COLLAPSE_DAYS = 10

# -- pollution ---------------------------------------------------------
POLLUTION_INDUSTRY = 0.02    # per backbone operation in town
POLLUTION_TRANSPORT = 0.02   # per 1,000 residents (documented proxy)
POLLUTION_CONSTRUCTION = 0.5  # per operation opened that day
POLLUTION_DECAY = 0.03
POLLUTION_WASHOUT = 0.3      # per unit of rain

# -- resources ---------------------------------------------------------
WATER_SEED = 10000.0
TIMBER_SEED = 5000.0
SOIL_SEED = 8000.0
WATER_INFLOW_PER_RAIN = 0.015  # x rain x population
WATER_OUTFLOW_PER_CAPITA = 0.04
TIMBER_INFLOW_FRACTION = 0.01  # of forest stock per day
TIMBER_OUTFLOW_PER_OP = 0.8
SOIL_INFLOW = 2.0
SOIL_OUTFLOW = 1.5


def clamp(x: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, x))


def md5_offset(key: str) -> float:
    digest = hashlib.md5(key.encode("utf-8")).hexdigest()
    return int(digest[:8], 16) / 0xFFFFFFFF


def season_of(day: int) -> str:
    doy = (day - 1) % 360 + 1
    for name, lo, hi in SEASONS:
        if lo <= doy <= hi:
            return name
    return "Spring"


@dataclass
class TownEnvironment:
    town: str
    pollution: float = 10.0
    water: float = WATER_SEED
    timber: float = TIMBER_SEED
    soil: float = SOIL_SEED
    eco: Dict[str, float] = field(default_factory=dict)
    eco_collapsed: Dict[str, bool] = field(default_factory=dict)
    eco_low_days: Dict[str, int] = field(default_factory=dict)
    rain_history: List[float] = field(default_factory=list)
    # cumulative counters
    rain_days: int = 0
    storm_days: int = 0
    flood_days: int = 0
    drought_days: int = 0
    drought_episodes: int = 0
    timber_scarce_days: int = 0
    # last-day values (for reports)
    temperature: float = 0.0
    rainfall: float = 0.0
    season: str = "Spring"
    utility_multiplier: float = 1.0
    construction_multiplier: float = 1.0
    health_factor: float = 1.0
    water_scarcity: float = 0.0
    timber_scarcity: float = 0.0


class EnvironmentWorld:
    """SafetyNetWorld + climate, ecology, pollution, resources.

    Backbone ledgers are never mutated.
    """

    def __init__(self, seed: int = 20261024, countries=None):
        self.seed = seed
        self.day = 0
        # Step 4 (OC-5): one day's pre-plume town activity sum,
        # counted ONCE (see step() / _step_town). Zero when no
        # towns step or no ocean is attached.
        self.daily_emission_activity = 0.0
        self.base = SafetyNetWorld(seed=seed, countries=countries)
        self.cw = self.base.cw
        self.exp = self.base.exp
        self.demo = self.base.demo
        self.events: List[str] = []
        self._first_events: set = set()
        self.env: Dict[str, TownEnvironment] = {}
        self._starved_prev: Dict[str, float] = {}
        self.starved_days_by_town: Dict[str, float] = {}
        # Lane F (register 6319): eco harvest/rain/clamp reader.
        # _lane_f_off = parent form exact (no rows recorded).
        self._lane_f_off = False
        self.lane_f_rows: List[Dict] = []
        # Lane G (register 6321): tank-flow reader. Non-grid
        # outflow recipient absent_uncredited, inflow
        # natural_inflow; nominal_out (=outflow_requested) split
        # actual_out + floor_shortfall (=floor_discard, unmet
        # nominal outflow at zero stock, not consumption/sale/
        # discarded stock); grid rows cell-stock readings.
        # _lane_g_off = parent form exact.
        self._lane_g_off = False
        self.lane_g_rows: List[Dict] = []
        # Lane H2 (register 6325): daily earth-layer summary
        # series. _lane_h_off = parent form exact (no rows, and
        # earth_chain attaches no disasters layer).
        self._lane_h_off = False
        self.lane_h_rows: List[Dict] = []

    def _lane_h_record(self, ps, land_ice, ocean, disasters) -> None:
        if getattr(self, "_lane_h_off", False):
            return
        row: Dict = {"day": int(self.day)}
        for name, layer in (("planet", ps), ("land_ice", land_ice),
                            ("ocean", ocean),
                            ("disasters", disasters)):
            if layer is not None:
                row[name] = layer.summary_record()
        if len(row) == 1:
            return
        rows = getattr(self, "lane_h_rows", None)
        if rows is None:
            rows = self.lane_h_rows = []
        rows.append(row)

    def lane_h_trace(self) -> Dict:
        rows = getattr(self, "lane_h_rows", []) or []
        proved = bool(rows)

        def no_lists(v) -> bool:
            if isinstance(v, (list, tuple, set)):
                return False
            if isinstance(v, dict):
                return all(no_lists(x) for x in v.values())
            return True

        def fp_ok(name, s) -> bool:
            fp = s.get("fingerprint")
            if not (isinstance(fp, str) and len(fp) == 32
                    and all(c in "0123456789abcdef" for c in fp)):
                return False
            if name == "planet":
                want = hashlib.md5(repr(sorted(
                    s["families"].items())).encode("utf-8")).hexdigest()
            else:
                fields = {k: v for k, v in s.items()
                          if k != "fingerprint"}
                want = hashlib.md5(repr(sorted(
                    fields.items())).encode("utf-8")).hexdigest()
            return fp == want

        layers = ("planet", "land_ice", "ocean", "disasters")
        for i, r in enumerate(rows):
            try:
                if not set(r) <= {"day", *layers} or len(r) == 1:
                    proved = False
                if i and r["day"] != rows[i - 1]["day"] + 1:
                    proved = False
                if not no_lists(r):
                    proved = False
                for name in layers:
                    if name not in r:
                        continue
                    s = r[name]
                    sday = (s["families"]["day"] if name == "planet"
                            else s["day"])
                    if sday != r["day"] or not fp_ok(name, s):
                        proved = False
                if "disasters" in r:
                    d = r["disasters"]
                    if not set(d["by_kind"]) <= set(KNOWN_KINDS):
                        proved = False
                    if sum(d["by_kind"].values()) != d["events_total"]:
                        proved = False
            except (KeyError, TypeError, ValueError, AttributeError):
                proved = False
        return {
            "proved": proved, "rows": len(rows),
            "first_day": rows[0]["day"] if rows else None,
            "last_day": rows[-1]["day"] if rows else None,
            "layers": {n: sum(1 for r in rows if n in r)
                       for n in layers},
            "events_total": (rows[-1]["disasters"]["events_total"]
                             if rows and "disasters" in rows[-1]
                             else None),
        }

    def _lane_g_record(self, row: Dict) -> None:
        if getattr(self, "_lane_g_off", False):
            return
        rows = getattr(self, "lane_g_rows", None)
        if rows is None:
            rows = self.lane_g_rows = []
        rows.append(row)

    def lane_g_trace(self) -> Dict:
        rows = getattr(self, "lane_g_rows", []) or []
        proved = bool(rows)
        by_res = {}
        for res in ("water", "timber", "soil"):
            by_res[res] = {
                "inflow_total": sum(r[res]["inflow"] for r in rows),
                "outflow_total": sum(r[res]["outflow"] for r in rows),
                "nominal_out_total": sum(
                    r[res]["nominal_out"] for r in rows),
                "outflow_requested_total": sum(
                    r[res]["outflow_requested"] for r in rows),
                "actual_out_total": sum(
                    r[res]["actual_out"] for r in rows),
                "floor_discard_total": sum(
                    r[res]["floor_discard"] for r in rows),
                "floor_shortfall_total": sum(
                    r[res]["floor_shortfall"] for r in rows),
                "floor_hits": sum(
                    1 for r in rows if r[res]["floor_discard"] > 0),
            }
        for r in rows:
            if r["branch"] == "grid":
                if (r["recipient"] != "cell_reading"
                        or r["source"] != "cell_stock"):
                    proved = False
                for res in ("water", "timber", "soil"):
                    leg = r[res]
                    if abs(leg["end"] - leg["cell_stock"]) > 1e-6:
                        proved = False
                    if (leg["inflow"] or leg["outflow"]
                            or leg["nominal_out"] or leg["actual_out"]
                            or leg["floor_discard"]
                            or leg["floor_shortfall"]):
                        proved = False
            elif r["branch"] == "nongrid":
                if (r["recipient"] != "absent_uncredited"
                        or r["source"] != "natural_inflow"):
                    proved = False
                for res in ("water", "timber", "soil"):
                    leg = r[res]
                    raw = (leg["start"] + leg["inflow"]
                           - leg["outflow_requested"])
                    if abs(leg["end"] - (raw + leg["floor_discard"])) > 1e-6:
                        proved = False
                    if abs(leg["end"] - (leg["start"] + leg["inflow"]
                                         - leg["actual_out"])) > 1e-6:
                        proved = False
                    if (leg["nominal_out"] != leg["outflow_requested"]
                            or leg["outflow"] != leg["nominal_out"]
                            or leg["floor_shortfall"]
                            != leg["floor_discard"]
                            or abs(leg["actual_out"]
                                   - (leg["nominal_out"]
                                      - leg["floor_shortfall"])) > 1e-6
                            or leg["actual_out"] < 0):
                        proved = False
                    if leg["floor_discard"] < 0 or leg["end"] < 0:
                        proved = False
                    if leg["floor_discard"] > 0 and leg["end"] != 0.0:
                        proved = False
            else:
                proved = False
        return {
            "proved": proved, "rows": len(rows),
            "town_days": len(rows),
            "grid_days": sum(1 for r in rows if r["branch"] == "grid"),
            "nongrid_days": sum(
                1 for r in rows if r["branch"] == "nongrid"),
            "by_res": by_res,
            "floor_discard_total": sum(
                v["floor_discard_total"] for v in by_res.values()),
        }

    def _lane_f_record(self, row: Dict) -> None:
        if getattr(self, "_lane_f_off", False):
            return
        rows = getattr(self, "lane_f_rows", None)
        if rows is None:
            rows = self.lane_f_rows = []
        rows.append(row)

    def lane_f_trace(self) -> Dict:
        rows = getattr(self, "lane_f_rows", []) or []
        eco = [r for r in rows if r.get("link") == "eco"]
        pol = [r for r in rows if r.get("link") == "pollution"]
        proved = bool(rows)
        by_key = {}
        for key, _cap, _rate in ECO_SPECS:
            kr = [r for r in eco if r["key"] == key]
            by_key[key] = {
                "rows": len(kr),
                "active_rows": sum(1 for r in kr if not r["collapsed"]),
                "collapsed_rows": sum(1 for r in kr if r["collapsed"]),
                "harvest_total": sum(r["harvest"] for r in kr),
                "rain_bonus_total": sum(r["rain_bonus"] for r in kr),
                "growth_total": sum(r["growth"] for r in kr),
                "damage_total": sum(r["damage"] for r in kr),
                "floor_discard_total": sum(r["floor_discard"] for r in kr),
                "floor_hits": sum(1 for r in kr if r["floor_discard"] > 0),
            }
        for r in eco:
            raw = (r["start"] + r["growth"] - r["harvest"]
                   - r["damage"] + r["rain_bonus"])
            if abs(r["end"] - (raw + r["floor_discard"])) > 1e-6:
                proved = False
            if r["floor_discard"] < 0 or r["end"] < 0:
                proved = False
            if r["harvest_recipient"] != "absent_uncredited":
                proved = False
            want_src = "natural_inflow" if r["rain_bonus"] > 0 else "none"
            if r["rain_source"] != want_src:
                proved = False
            if r["collapsed"] and (r["start"] != r["end"] or r["harvest"]
                                   or r["rain_bonus"] or r["growth"]):
                proved = False
        for r in pol:
            if abs(r["clamped"] - (r["pre_clamp"] - r["discard_hi"]
                                    + r["discard_lo"])) > 1e-6:
                proved = False
            if r["discard_hi"] < 0 or r["discard_lo"] < 0:
                proved = False
            if r["discard_hi"] > 0 and r["discard_lo"] > 0:
                proved = False
            if r["plume_overwrite"]:
                if r["governing"] != "plume" or abs(
                        r["end"] - r["plume_value"]) > 1e-6:
                    proved = False
                if abs(r["overwrite_qty"]
                       - (r["plume_value"] - r["clamped"])) > 1e-6:
                    proved = False
            elif r["governing"] != "town_clamp" or abs(
                    r["end"] - r["clamped"]) > 1e-6:
                proved = False
        return {
            "proved": proved, "rows": len(rows),
            "town_days": len(pol), "eco_rows": len(eco),
            "by_key": by_key,
            "harvest_total": sum(r["harvest"] for r in eco),
            "rain_bonus_total": sum(r["rain_bonus"] for r in eco),
            "floor_discard_total": sum(r["floor_discard"] for r in eco),
            "clamp_lo_hits": sum(1 for r in pol if r["discard_lo"] > 0),
            "clamp_hi_hits": sum(1 for r in pol if r["discard_hi"] > 0),
            "discard_lo_total": sum(r["discard_lo"] for r in pol),
            "discard_hi_total": sum(r["discard_hi"] for r in pol),
            "plume_overwrite_days": sum(
                1 for r in pol if r["plume_overwrite"]),
        }

    def _event_once(self, key: str, text: str) -> None:
        if key not in self._first_events:
            self._first_events.add(key)
            self.events.append(text)

    # -- places / read-only backbone reads ---------------------------
    def places(self) -> List[str]:
        return self.base.places()

    def _place_population(self, town: str) -> float:
        return self.base._place_population(town)

    def _ops_by_town(self) -> Dict[str, Dict[str, float]]:
        out: Dict[str, Dict[str, float]] = {}
        for op in self.cw.operations.values():
            town = getattr(op, "town", "")
            if not town:
                continue
            row = out.setdefault(town, {"count": 0.0, "workforce": 0.0,
                                        "starved": 0.0, "opened_today": 0.0})
            row["count"] += 1.0
            row["workforce"] += float(getattr(op, "workforce", 0.0) or 0.0)
            row["starved"] += float(getattr(op, "starved_days", 0.0) or 0.0)
            if getattr(op, "opened_day", -1) == self.day:
                row["opened_today"] += 1.0
        return out

    def _ensure(self, town: str) -> TownEnvironment:
        if town not in self.env:
            te = TownEnvironment(town=town)
            for key, cap, _r in ECO_SPECS:
                te.eco[key] = cap * ECO_SEED_FRACTION
                te.eco_collapsed[key] = False
                te.eco_low_days[key] = 0
            self.env[town] = te
        return self.env[town]

    # -- climate --------------------------------------------------------
    def _temperature(self, town: str, doy: int) -> float:
        offset = (md5_offset(f"temp:{town}") - 0.5) * 4.0
        noise = (md5_offset(f"temp:{town}:{self.day}") - 0.5) * 3.0
        return 12.0 + offset + 8.0 * math.sin(2 * math.pi * (doy - 80) / 360.0) + noise

    def _rainfall(self, town: str, doy: int) -> float:
        base = 3.0 + 1.2 * math.sin(2 * math.pi * (doy - 100) / 360.0)
        noise = (md5_offset(f"rain:{town}:{self.day}") - 0.5) * 6.0
        return max(0.0, base + noise)

    # -- one town, one day ----------------------------------------------
    def _step_town(self, town: str, ops: Dict[str, float]) -> None:
        te = self._ensure(town)
        pop = self._place_population(town)
        doy = (self.day - 1) % 360 + 1
        te.season = season_of(self.day)
        te.temperature = self._temperature(town, doy)
        rain = self._rainfall(town, doy)
        # STEP 3 EC-1/EC-4/EC-5 (grid towns only): when planet
        # stocks are attached and this town is mapped to a cell,
        # the cell field replaces the per-town scalar draws, and
        # the per-town water/timber/soil tanks retire into the
        # cell stocks (aquifer / EC-3 forest / GE-5 soil).
        # Non-grid towns keep the old draws until Step 6.
        ps = planet_stocks_of(self)
        cell = ps.town_cells.get(town) if ps is not None else None
        if ps is not None and cell is not None:
            te.temperature = ps.temperature_of(cell, self.day)
            rain = ps.rainfall_of(cell)
        te.rainfall = rain
        te.rain_history.append(rain)
        if len(te.rain_history) > 10:
            te.rain_history.pop(0)

        # -- weather events (thresholds, never scripted) ---------------
        in_drought = False
        if rain >= RAIN_THRESHOLD:
            te.rain_days += 1
        wind = md5_offset(f"wind:{town}:{self.day}")
        if rain >= STORM_RAIN and wind > STORM_WIND:
            te.storm_days += 1
            self._event_once(f"storm:{town}",
                             f"Day {self.day}: first storm in {town} "
                             f"(rain {rain:.1f})")
        if rain >= FLOOD_RAIN or sum(te.rain_history[-3:]) >= FLOOD_3DAY:
            te.flood_days += 1
            self._event_once(f"flood:{town}",
                             f"Day {self.day}: first flood in {town} "
                             f"(rain {rain:.1f})")
        if len(te.rain_history) >= 10 and sum(te.rain_history) < DROUGHT_10DAY:
            was_drought = getattr(te, "_was_drought", False)
            te.drought_days += 1
            in_drought = True
            if not was_drought:
                te.drought_episodes += 1
                self._event_once(f"drought:{town}",
                                 f"Day {self.day}: first drought in {town} "
                                 f"(10-day rain {sum(te.rain_history):.1f})")
        te._was_drought = in_drought  # type: ignore[attr-defined]

        # -- pollution --------------------------------------------------
        add = (ops["count"] * POLLUTION_INDUSTRY
               + pop / 1000.0 * POLLUTION_TRANSPORT
               + ops["opened_today"] * POLLUTION_CONSTRUCTION)
        # Step 4 (OC-5): count this town's pre-plume activity
        # ONCE for the ocean carbon leg. The plume stock
        # (decayed/washed, capped) is NEVER the denominator.
        self.daily_emission_activity += add
        _pre_clamp = (te.pollution + add
                      - te.pollution * POLLUTION_DECAY
                      - rain * POLLUTION_WASHOUT)
        _clamped = clamp(_pre_clamp, 0.0, 100.0)
        te.pollution = _clamped
        _plume_value = None
        if cell is not None:
            # EC-5: today's emissions enter the cell plume field
            # (decay + washout already applied in ps.step()); the
            # health binding (integration.py) reads health_factor,
            # computed below from this plume value.
            ps.add_plume(cell, add)
            te.pollution = ps.plume[cell]
            _plume_value = te.pollution
        self._lane_f_record({
            "link": "pollution", "day": self.day, "town": town,
            "add": add, "pre_clamp": _pre_clamp, "clamped": _clamped,
            "discard_hi": _pre_clamp - 100.0 if _pre_clamp > 100.0 else 0.0,
            "discard_lo": -_pre_clamp if _pre_clamp < 0.0 else 0.0,
            "plume_overwrite": cell is not None,
            "plume_value": _plume_value,
            "overwrite_qty": (_plume_value - _clamped)
                if _plume_value is not None else 0.0,
            "governing": "plume" if cell is not None else "town_clamp",
            "end": te.pollution})

        # -- resources ---------------------------------------------------
        _g_start = {"water": te.water, "timber": te.timber,
                    "soil": te.soil}
        _g_forest = te.eco.get("forest", 0.0)
        if cell is not None:
            # Step 3 retirement: per-town tanks become readings of
            # the cell stocks (aquifer / EC-3 forest / GE-5 soil).
            te.water = ps.aquifer_stock[cell]
            te.timber = ps.forest_stock[cell]
            te.soil = ps.soil_stock[cell]
            te.water_scarcity = ps.water_scarcity(cell, pop)
            te.timber_scarcity = ps.timber_scarcity(cell)
        else:
            te.water = max(0.0, te.water + rain * pop * WATER_INFLOW_PER_RAIN
                           - pop * WATER_OUTFLOW_PER_CAPITA)
            te.timber = max(0.0, te.timber
                            + te.eco.get("forest", 0.0) * TIMBER_INFLOW_FRACTION
                            - ops["count"] * TIMBER_OUTFLOW_PER_OP)
            te.soil = max(0.0, te.soil + SOIL_INFLOW - SOIL_OUTFLOW
                          - te.pollution * 0.001)
            te.water_scarcity = clamp(1.0 - te.water / (pop * 1.0), 0.0, 1.0) if pop > 0 else 0.0
            te.timber_scarcity = clamp(1.0 - te.timber / 5000.0, 0.0, 1.0)
        te.utility_multiplier = 1.0 + 0.5 * te.water_scarcity
        te.construction_multiplier = 1.0 + 0.4 * te.timber_scarcity
        if cell is not None:
            _g_legs = {
                res: {"start": _g_start[res], "inflow": 0.0,
                      "outflow": 0.0, "outflow_requested": 0.0,
                      "nominal_out": 0.0, "actual_out": 0.0,
                      "floor_discard": 0.0, "floor_shortfall": 0.0,
                      "end": getattr(te, res),
                      "cell_stock": stock}
                for res, stock in (
                    ("water", ps.aquifer_stock[cell]),
                    ("timber", ps.forest_stock[cell]),
                    ("soil", ps.soil_stock[cell]))}
            self._lane_g_record({
                "day": self.day, "town": town, "branch": "grid",
                "cell": cell, "recipient": "cell_reading",
                "source": "cell_stock",
                "water_scarcity": te.water_scarcity,
                "timber_scarcity": te.timber_scarcity, **_g_legs})
        else:
            _g_flows = {
                "water": (rain * pop * WATER_INFLOW_PER_RAIN,
                          pop * WATER_OUTFLOW_PER_CAPITA),
                "timber": (_g_forest * TIMBER_INFLOW_FRACTION,
                           ops["count"] * TIMBER_OUTFLOW_PER_OP),
                "soil": (SOIL_INFLOW,
                         SOIL_OUTFLOW + te.pollution * 0.001)}
            _g_legs = {}
            for _res, (_in, _out) in _g_flows.items():
                _raw = _g_start[_res] + _in - _out
                _short = -_raw if _raw < 0 else 0.0
                _g_legs[_res] = {
                    "start": _g_start[_res], "inflow": _in,
                    "outflow": _out, "outflow_requested": _out,
                    "nominal_out": _out,
                    "actual_out": _out - _short,
                    "floor_discard": _short,
                    "floor_shortfall": _short,
                    "end": getattr(te, _res), "cell_stock": None}
            self._lane_g_record({
                "day": self.day, "town": town, "branch": "nongrid",
                "cell": None, "recipient": "absent_uncredited",
                "source": "natural_inflow",
                "water_scarcity": te.water_scarcity,
                "timber_scarcity": te.timber_scarcity, **_g_legs})
        if te.timber_scarcity > 0.0:
            te.timber_scarce_days += 1
        te.health_factor = 1.0 + te.pollution / 400.0

        # -- ecology ------------------------------------------------------
        storm = rain >= STORM_RAIN and wind > STORM_WIND
        flood = rain >= FLOOD_RAIN or sum(te.rain_history[-3:]) >= FLOOD_3DAY
        for key, cap, rate in ECO_SPECS:
            if te.eco_collapsed[key]:
                self._lane_f_record({
                    "link": "eco", "day": self.day, "town": town,
                    "key": key, "collapsed": True,
                    "start": te.eco[key], "growth": 0.0, "harvest": 0.0,
                    "damage": 0.0, "rain_bonus": 0.0,
                    "floor_discard": 0.0, "end": te.eco[key],
                    "harvest_recipient": "absent_uncredited",
                    "rain_source": "none"})
                continue
            stock = te.eco[key]
            growth = rate * stock * (1.0 - stock / cap) if cap > 0 else 0.0
            harvest = 0.0
            if key == "forest":
                harvest = ops["count"] * 0.3
            elif key == "farmland":
                harvest = 1.0
            damage = stock * te.pollution / 100.0 * 0.002
            if flood:
                damage += stock * 0.02
            if storm:
                damage += stock * 0.01
            if in_drought and key in ("farmland", "water_body"):
                damage += stock * 0.005
            rain_bonus = rain * 0.5 if key in ("farmland", "water_body") else 0.0
            _start_stock = stock
            _raw_stock = stock + growth - harvest - damage + rain_bonus
            _floor_discard = -_raw_stock if _raw_stock < 0.0 else 0.0
            stock = max(0.0, _raw_stock)
            te.eco[key] = stock
            self._lane_f_record({
                "link": "eco", "day": self.day, "town": town,
                "key": key, "collapsed": False, "start": _start_stock,
                "growth": growth, "harvest": harvest, "damage": damage,
                "rain_bonus": rain_bonus, "floor_discard": _floor_discard,
                "end": stock,
                "harvest_recipient": "absent_uncredited",
                "rain_source": "natural_inflow" if rain_bonus > 0 else "none"})
            if stock < cap * COLLAPSE_FRACTION:
                te.eco_low_days[key] += 1
                if te.eco_low_days[key] >= COLLAPSE_DAYS:
                    te.eco_collapsed[key] = True
                    self._event_once(f"collapse:{town}:{key}",
                                     f"Day {self.day}: {key} collapsed in {town} "
                                     f"(stock {stock:.1f} below 5% of K for "
                                     f"{COLLAPSE_DAYS} days)")
            else:
                te.eco_low_days[key] = 0

    # -- step / run -------------------------------------------------------
    def step(self) -> None:
        # S6-X1: live formation-gate wiring. Attach before
        # day-1 formation, only once Earth layers (grid,
        # planet stocks, ocean) exist on this world; without
        # them this is a no-op and the first entry chains are
        # behaviour-identical. Idempotent: an attached world
        # returns its existing gates, never re-places towns.
        from world_sim.town_gates import attach_formation_gates
        attach_formation_gates(self)
        self.day += 1
        self.base.step()
        self.day = self.base.day
        # Step 3: planet fields step on the same day clock
        # (day-keyed, so resume reproduces uninterrupted values).
        # No-op for worlds without attached planet stocks.
        ps = planet_stocks_of(self)
        if ps is not None:
            ps.step(day=self.day)
        # Land ice (LI, F-LI-5): step immediately after ps.step()
        # (current-day fields) and before the town loop, so OC-2
        # reads same-day meltwater. No-op for worlds without
        # attached land ice. This insertion is in-contract, not
        # a wrap-chain-top edit.
        land_ice = land_ice_of(self)
        if land_ice is not None:
            land_ice.step(day=self.day)
        ops = self._ops_by_town()
        # Step 4 (OC-5): reset the day's activity accumulator
        # before the town loop; _step_town adds each town's
        # pre-plume `add` exactly once.
        self.daily_emission_activity = 0.0
        for town in self.places():
            row = ops.get(town, {"count": 0.0, "workforce": 0.0,
                                 "starved": 0.0, "opened_today": 0.0})
            prev = self._starved_prev.get(town, 0.0)
            self.starved_days_by_town[town] = row["starved"]
            self._starved_prev[town] = row["starved"]
            self._step_town(town, row)
        # P2 wiring: publish today's scarcity cost multipliers
        # onto the shared construction world, so live cost paths
        # can consume them (companies _step_utilities reads the
        # utility multiplier; the construction multiplier is
        # published for the construction-cost path, which lives
        # in construction.py and is not wired in this build).
        # Consumers read yesterday's published values when the
        # environment step has not run yet today; absent the
        # publish the factor is 1.0 and costs are unchanged.
        self.cw.env_utility_multiplier_by_town = {  # type: ignore[attr-defined]
            town: te.utility_multiplier for town, te in self.env.items()}
        self.cw.env_construction_multiplier_by_town = {  # type: ignore[attr-defined]
            town: te.construction_multiplier for town, te in self.env.items()}
        # Step 4 (J1): ocean steps after ps.step() -- and after
        # the town loop, so OC-5 consumes the SAME day's
        # emission activity (both orderings are required: after
        # ps.step, and with today's activity known). No-op for
        # worlds without an attached ocean.
        ocean = ocean_of(self)
        if ocean is not None:
            ocean.set_emission_activity(self.daily_emission_activity)
            ocean.step(day=self.day)
        # Step 5 (R5-11(e)): disaster layer steps AFTER
        # ocean.step() (it needs same-day SST + sea level +
        # storm state). No-op for worlds without attached
        # disasters. Town stocks resolve through the wrap
        # chain when housing is present; without them records
        # are cells-only.
        disasters = disasters_of(self)
        if disasters is not None:
            disasters.step(day=self.day,
                           town_stocks=housing_stocks_of(self))
        # Lane H2 (register 6325): daily summary series row,
        # read-only, present layers only; no layer -> no row.
        self._lane_h_record(ps, land_ice, ocean, disasters)

    def run(self, days: int) -> "EnvironmentWorld":
        for _ in range(days):
            self.step()
        return self

    # -- totals / validation ----------------------------------------------
    def totals(self) -> Dict[str, float]:
        out: Dict[str, float] = {}
        for kind in ("rain_days", "storm_days", "flood_days", "drought_days",
                     "drought_episodes", "timber_scarce_days"):
            out[kind] = float(sum(getattr(te, kind) for te in self.env.values()))
        for key, _cap, _r in ECO_SPECS:
            out[f"eco_{key}"] = float(sum(te.eco.get(key, 0.0) for te in self.env.values()))
            out[f"eco_{key}_collapsed"] = float(sum(
                1 for te in self.env.values() if te.eco_collapsed.get(key)))
        out["pollution_avg"] = (sum(te.pollution for te in self.env.values())
                                / len(self.env)) if self.env else 0.0
        out["pollution_max"] = max((te.pollution for te in self.env.values()), default=0.0)
        out["water_total"] = float(sum(te.water for te in self.env.values()))
        out["timber_total"] = float(sum(te.timber for te in self.env.values()))
        out["soil_total"] = float(sum(te.soil for te in self.env.values()))
        out["utility_multiplier_max"] = max(
            (te.utility_multiplier for te in self.env.values()), default=1.0)
        out["construction_multiplier_max"] = max(
            (te.construction_multiplier for te in self.env.values()), default=1.0)
        out["health_factor_max"] = max(
            (te.health_factor for te in self.env.values()), default=1.0)
        out["starved_days_total"] = float(sum(self.starved_days_by_town.values()))
        out["seasons_seen"] = float(len({te.season for te in self.env.values()}))
        return out

    def weather_by_town(self) -> Dict[str, Dict[str, float]]:
        return {t: {"rain_days": float(te.rain_days),
                    "storm_days": float(te.storm_days),
                    "flood_days": float(te.flood_days),
                    "drought_days": float(te.drought_days),
                    "drought_episodes": float(te.drought_episodes),
                    "temperature": te.temperature,
                    "rainfall": te.rainfall,
                    "season": te.season,
                    "pollution": te.pollution,
                    "utility_multiplier": te.utility_multiplier,
                    "construction_multiplier": te.construction_multiplier,
                    "health_factor": te.health_factor}
                for t, te in self.env.items()}

    def validate(self):
        checks: List[str] = []
        gaps: List[str] = []
        passed, base_checks, base_gaps = self.base.validate()
        checks.extend(base_checks)
        gaps.extend(base_gaps)
        for town, te in self.env.items():
            for key, cap, _r in ECO_SPECS:
                stock = te.eco.get(key, 0.0)
                if stock < -1.0 or stock > cap * 1.5 + 100.0:
                    gaps.append(f"eco {town}/{key}: stock {stock:.1f} outside [0, K+margin]")
            if not (0.0 <= te.pollution <= 100.0):
                gaps.append(f"pollution {town}: {te.pollution:.2f} outside [0, 100]")
            for res in ("water", "timber", "soil"):
                if getattr(te, res) < -1.0:
                    gaps.append(f"resource {town}/{res}: negative")
            if te.rain_days + te.storm_days < 0:
                gaps.append(f"weather {town}: negative counts")
        if getattr(self, "lane_f_rows", None) and not self.lane_f_trace()["proved"]:
            gaps.append("lane_f eco trace identity broken")
        if getattr(self, "lane_g_rows", None) and not self.lane_g_trace()["proved"]:
            gaps.append("lane_g tank trace identity broken")
        if getattr(self, "lane_h_rows", None) and not self.lane_h_trace()["proved"]:
            gaps.append("lane_h summary series identity broken")
        tot = self.totals()
        checks.append(f"environment totals: {tot}")
        checks.append(f"weather by town: {self.weather_by_town()}")
        return (len(gaps) == 0 and passed), checks, gaps
