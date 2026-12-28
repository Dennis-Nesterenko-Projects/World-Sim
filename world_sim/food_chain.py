"""Food chain: farms, grain stocks, processors, consumption (D8 step 11a).

TransportLegWorld + a real food supply chain.  This is a Class R
build: backbone outcomes INTENTIONALLY change where food becomes
real (processor/farm earnings follow actual output, not capacity;
grievance reads delivered supply; institutions draw from town
stocks; fertility's food signal reads real stock cover).  The gate
is the attributed diff, not a zero diff.

What was wrong before (design s1): three food accountings never
met.  Backbone local_supply was a capacity flow, never
materialised, stocked, or consumed.  MissingGapsWorld FoodTown
stock was conjured inflow of 0.46-0.50/person/day against a need
of 0.50, so the stock could only drain to 0.0 (the completed
10-year run's food stock is 0.0 from ~day 210 -- structural
certainty, not famine).  Hospitals/force stations procured food
to a fixed target of 100.0 from no seller.  Nothing grew grain:
grain entered as a town resource potential (a summed number, not
a stock), and the live operation kinds contained no farm kind.

What this layer does, in step order (after the whole base chain
has stepped, so market records and institution orders for today
already exist):

  1. Farms (construction kind "farm", formed by try_form_farm on
     measured unmet grain demand) harvest grain into the town
     grain stock.  Yield = workforce x base yield x soil x water
     x season x skill x labour x training x power.  The town
     grain potential is a per-farm capacity CEILING (mine
     pattern), not supply.
  2. Food processors convert town grain stock to town food stock,
     1:1, up to min(effective_capacity, grain stock).  Sustained
     grain starvation (zero output while a farm operates in the
     town) closes a processor after 3 days, unless the site is
     inside its recorded clock grace (grace_until_day); idling
     processors still pay clearing wages from the shared capital pool.
  3. Settlement supply lines: a settlement draws its daily need
     from its dominant origin town's food stock, pro-rata with
     that town's own households and institutions (O6).
  4. Households and institutions consume from the town food
     stock, pro-rata by demand share when short (O6).
     Distributor food buys draw from the town stock (capped by
     it; any excess is reported unbacked, never silently
     created); distributor food sales to households count as
     household consumption from distributor inventory.
  5. Spoilage closes the day: grain 0.5%/day (O3), food 2%/day
     (market O2, inherited).  Storage capacity is premises-based
     (O5): 500 per farm (grain) / per food operation or food
     distributor (food), flat 500 for a settlement granary;
     inflow refuses above 90% of capacity and the throttled
     amount is counted as overflow, never conjured away.

  Holders (HL1 lane): the town food and grain stocks are the
  roll-up of six holder kinds recorded in world_sim/holders.py
  (farm store, distributor warehouse, shop shelf, household
  pantry, storage reserve, institution stock).  Harvest lands in
  the farm store first; processor output lands on the shop shelf;
  distributor buys draw from the shelf only; the household draw
  passes through the pantry; institution fills land in the
  institution's own stock.  The master TownFood scalars keep
  their exact float operations (the holder sums mirror them), so
  the reproduction figures do not move.

Staging (design s5): the food layer publishes yesterday's
values onto shared objects at step end (publish pattern, same
as the transport leg): construction.food_delivered_prev (for
town_grievance), construction.food_actual_prev (for
output-based earnings), cw.food_hunger_share_prev (for the
health outbreak multiplier), cw.food_derived (for the
MissingGapsWorld derived view).  Readers use getattr defaults,
so every standalone chain behaves exactly as before.

Retired, not zeroed: FoodTown inflow_factor / inflow_cum are
DELETED from missing_gaps.py; _step_food is now a derived view
over the published food-layer state.  Without a food layer, a
standalone MissingGapsWorld leaves food stocks untouched -- no
conjuring, no consumption -- and says so in its totals.

Units: NEEDS food is 0.10/person/day (design O1).  The old
FoodTown 0.50 scale is retired everywhere, including the
fertility food signal (stock cover now divides by 0.10 x pop).

No preset farm lists; farms form only from measured unmet
demand; no threshold lowering to manufacture food; no scripted
yields; no LLM calls; no voting; no hardcoded identities.

Determinism: this layer draws no RNG (formation draws are
construction's, deterministic).  Dict iteration follows
insertion order.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from world_sim.households import shadow_wage
from world_sim.transport_leg import TransportLegWorld
from world_sim.holders import HolderBook, HolderMove
from world_sim.wage_service import published_blended_wage as _wage_for
from world_sim.world_state import town_population

# ---------------------------------------------------------------- constants
# Design s10 open decisions, adopted as proposed unless noted in
# Decisions.md (vault).  O1: NEEDS scale, FoodTown 0.50 retired.
FOOD_NEED_PER_PERSON = 0.10
# One-time initial food stock per person, carried from the old
# FoodTown seed (pop x 1.2).  It is an initial condition, set
# once at construction; it never recurs, unlike the old daily
# conjured inflow it replaces.
FOOD_SEED_PER_PERSON = 1.2
GRAIN_SPOILAGE_PER_DAY = 0.005  # O3
FOOD_SPOILAGE_PER_DAY = 0.02  # market O2, inherited
STORAGE_PER_PREMISE = 500.0  # O5, transport buffer precedent
STORAGE_REFUSAL_SHARE = 0.90  # O5
SETTLEMENT_STORAGE = 500.0  # a settlement granary premise
FARM_BASE_YIELD = 2.0  # O4, calibration start (see Decisions.md)
HUNGER_LABOUR_PER_PERSON = 0.10  # hungry persons x 0.10 lost
HUNGER_HEALTH_FACTOR = 0.20  # outbreak multiplier per hunger share
STARVED_DAYS_TO_CLOSE = 3  # mirror construction STARVED_DAYS_TO_CLOSE
SEASON_FACTOR = 1.0  # v1: flat; a 75-day run covers Spring only


@dataclass
class TownFood:
    """Physical food state for one place (backbone town or settlement)."""

    town: str
    grain_stock: float = 0.0
    food_stock: float = 0.0
    # cumulative flows (food identity terms)
    grain_produced_cum: float = 0.0
    grain_consumed_cum: float = 0.0
    grain_spoiled_cum: float = 0.0
    grain_overflow_cum: float = 0.0  # potential yield throttled by storage
    food_produced_cum: float = 0.0
    food_consumed_hh_cum: float = 0.0
    food_consumed_inst_cum: float = 0.0
    food_dist_buys_cum: float = 0.0  # physical draws backing distributor buys
    food_dist_buys_unbacked_cum: float = 0.0
    food_dist_sales_cum: float = 0.0
    food_dist_company_cum: float = 0.0  # buyer split: company, not eaten by households
    food_paid_shelf_cum: float = 0.0
    food_free_draw_cum: float = 0.0
    food_market_fill_debit_cum: float = 0.0  # :14894 spot-flow stock debits
    food_dist_spoiled_cum: float = 0.0
    food_spoiled_cum: float = 0.0
    food_overflow_cum: float = 0.0  # potential output throttled by storage
    food_transfer_out_cum: float = 0.0  # to settlements (origin towns)
    food_transfer_in_cum: float = 0.0  # from origin town (settlements)
    # FT lane (R4): DISTINCT inter-town terms -- the settlement-
    # share terms above are cashless and must never be reused.
    food_transfer_inter_town_out_cum: float = 0.0
    food_transfer_inter_town_in_cum: float = 0.0
    # hunger bookkeeping (derived-view fields)
    consumption_cum: float = 0.0  # household consumption (derived view)
    unmet_cum: float = 0.0
    # Today's household need / unmet, exactly as computed in section
    # 4 for this place (backbone: live refreshed Town.population
    # basis; settlement: the _place_population-chain basis). The
    # published hunger share is unmet_today / need_today, so both
    # sides always share one basis by construction.
    unmet_today: float = 0.0
    need_today: float = 0.0
    hunger_days: int = 0
    hungry_cum: float = 0.0
    hungry_today: float = 0.0
    labour_lost_cum: float = 0.0
    labour_lost_today: float = 0.0
    seed_food: float = 0.0


class FoodChainWorld:
    """TransportLegWorld + farms, grain/food stocks, real consumption."""

    def __init__(self, seed: int = 20261024, base=None):
        self.seed = seed
        self.day = 0
        # _walk ablation (2026-11-09): the whole-graph _walk per
        # _find_obj call is the proven cause of the linear per-day
        # cost ramp (graph 1,429 -> 29,219 objects over 60 days,
        # call counts constant). Cache found layer objects
        # persistently. The result is stored unconditionally,
        # INCLUDING None: the probe showed _find_obj("ConstructionWorld")
        # never finds one in the standalone food run, so without
        # caching None it re-walked the whole graph on every call
        # (12/day, 106,600 yields on day 30 alone). Layers are fixed
        # at construction -- lookups search downward from self.base,
        # which is complete before __init__ finishes -- so a
        # not-found result can never become found later in the same
        # instance. The 60-day ablation cached None identically
        # (figures max diff 0).
        self._obj_cache: Dict[str, object] = {}
        # F1: the spine shares one TransportLegWorld between the
        # food and border layers. A caller may pass it as base;
        # standalone construction (base None) keeps its own leg.
        self.base = base if base is not None else TransportLegWorld(seed=seed)
        self.cw = self.base.cw
        self.events: List[str] = []
        self.town_state: Dict[str, TownFood] = {}
        self._dist_prev: Dict[str, Dict[str, float]] = {}
        self._starved: Dict[str, int] = {}
        self._labour_lost_prev: Dict[str, float] = {}
        self._day1_capacity_booking: Optional[float] = None
        self._actual_margin_days: List[float] = []
        self._opening_bookings: Dict[int, float] = {}
        self.closures: List[Dict[str, object]] = []
        self._first_farm_towns: set = set()
        # Publish the layer flag before any step runs, so day-1
        # institution procurement already orders instead of
        # void-buying, and construction's grain rules already defer
        # to the food layer (see construction.py adaptations).
        self.cw.food_layer_active = True  # type: ignore[attr-defined]
        self.cw.food_institution_orders = {}  # type: ignore[attr-defined]
        self.cw.food_hunger_share_prev = {}  # type: ignore[attr-defined]
        cw_con = self._construction()
        if cw_con is not None:
            cw_con.food_layer_active = True  # type: ignore[attr-defined]
        # Seed: one-time initial food stock per backbone town
        # (pop x 1.2, the old FoodTown seed, now an initial
        # condition only).  Grain starts at 0: farms are the only
        # grain source, and processors idle until the first farm
        # opens (no starvation clock before then -- see _convert).
        for town in self._backbone_towns():
            pop = self._town_population(town)
            st = TownFood(town=town, food_stock=pop * FOOD_SEED_PER_PERSON,
                          seed_food=pop * FOOD_SEED_PER_PERSON)
            self.town_state[town] = st
        # Holder bookkeeping (HL1 lane): the six holder kinds under
        # the town roll-up.  The seed food stock starts in the
        # storage reserve; the farm store, shelf, pantry, warehouse
        # and institution records start empty.
        self.holders = HolderBook(
            towns=list(self.town_state.keys()),
            seed_food={t: s.seed_food for t, s in self.town_state.items()})
        self._dist_deltas: Dict[str, Dict[str, float]] = {}
        # :14894: per-day market-fill record (sections 1/4) and the
        # worst filled-minus-physical figure per town (validate
        # alarm).  Pre-fix control flag: no fill debit, old netting.
        self._market_filled_today: Dict[str, float] = {}
        self._market_flow_today: Dict[str, float] = {}
        self._dist_sales_today: Dict[str, float] = {}
        self._market_fill_debit_today: Dict[str, float] = {}
        self._filled_minus_physical_worst: Dict[str, List[float]] = {}
        self._fill_debit_off = False
        self._publish_derived()

    def _ensure_holders(self):
        """Holder book, creating it for worlds restored from a
        checkpoint saved before the HL1 lane."""
        holders = getattr(self, "holders", None)
        if holders is None:
            holders = HolderBook(
                towns=list(self.town_state.keys()),
                seed_food={t: s.seed_food for t, s in self.town_state.items()})
            self.holders = holders
        return holders

    # -- chain walk (same vars-traversal as fertility) -----------
    def _walk(self):
        seen = set()
        stack = [self.base]
        while stack:
            obj = stack.pop()
            if obj is None or id(obj) in seen:
                continue
            seen.add(id(obj))
            yield obj
            try:
                vals = list(vars(obj).values())
            except Exception:
                continue
            for v in vals:
                if isinstance(v, dict):
                    stack.extend(v.values())
                elif isinstance(v, list):
                    stack.extend(v)
                elif hasattr(v, "__dict__"):
                    stack.append(v)

    def _find_obj(self, type_name: str):
        if type_name in self._obj_cache:
            return self._obj_cache[type_name]
        found = None
        for obj in self._walk():
            if type(obj).__name__ == type_name:
                found = obj
                break
        self._obj_cache[type_name] = found
        return found

    def _construction(self):
        con = self._find_obj("ConstructionWorld")
        if con is not None:
            return con
        return self.cw if hasattr(self.cw, "operations") else None

    def _market(self):
        return self._find_obj("MarketWorld")

    def _institution_stocks(self):
        """Per-(town, good) institution food stocks and their
        openings, from the live holders: hospitals (HealthWorld),
        force stations (EmergencyWorld), and Institution objects
        (which hold no food).  Openings are the formation-time
        initial stocks, so the holder identity starts from them,
        not from zero."""
        totals: Dict[Tuple[str, str], float] = {}
        openings: Dict[Tuple[str, str], float] = {}
        sources = []
        health = self._find_obj("HealthWorld")
        if health is not None:
            sources.extend(getattr(health, "hospitals", {}).values())
        emergency = self._find_obj("EmergencyWorld")
        if emergency is not None:
            sources.extend(getattr(emergency, "stations", {}).values())
        inst_world = self._find_obj("InstitutionsWorld")
        if inst_world is not None:
            sources.extend(getattr(inst_world, "institutions", []) or [])
        for obj in sources:
            town = getattr(obj, "town", None)
            if town is None:
                continue
            for good, amount in (getattr(obj, "stocks", {}) or {}).items():
                totals[(town, good)] = totals.get((town, good), 0.0) \
                    + float(amount)
            for good, amount in (getattr(obj, "initial_stocks", {}) or {}).items():
                openings[(town, good)] = openings.get((town, good), 0.0) \
                    + float(amount)
        return totals, openings

    def _institution_consumed_deltas(self):
        """Today's institution food consumption, from the consumed
        counters hospitals and stations update in the base step.
        Returns [(town, inst_id, amount)]."""
        deltas = []
        # First call ever (a world restored from a pre-HL1
        # checkpoint has no previous counters): seed only, record
        # no deltas, so the restored consumption is not double
        # counted as a new move.
        prev = getattr(self, "_inst_consumed_prev", None)
        current = {}
        sources = []
        health = self._find_obj("HealthWorld")
        if health is not None:
            sources.extend(getattr(health, "hospitals", {}).values())
        emergency = self._find_obj("EmergencyWorld")
        if emergency is not None:
            sources.extend(getattr(emergency, "stations", {}).values())
        for obj in sources:
            inst_id = (getattr(obj, "hospital_id", None)
                       or getattr(obj, "station_id", None) or "?")
            key = (type(obj).__name__, inst_id)
            town = getattr(obj, "town", None)
            consumed = float((getattr(obj, "consumed", {}) or {}).get(
                "food", 0.0))
            current[key] = consumed
            delta = consumed - prev.get(key, 0.0) if prev is not None else 0.0
            if delta > 0 and town is not None:
                deltas.append((town, inst_id, delta))
        self._inst_consumed_prev = current
        return deltas

    def _missing_gaps(self):
        return self._find_obj("MissingGapsWorld")

    def _environment(self):
        return self._find_obj("EnvironmentWorld")

    def places(self) -> List[str]:
        try:
            return list(self.base.places())
        except Exception:
            return list(self.town_state.keys())

    def _place_population(self, place: str) -> float:
        mg = self._missing_gaps()
        if mg is not None:
            try:
                return float(mg._place_population(place))
            except Exception:
                pass
        con = self._construction()
        if con is not None and place in getattr(con, "towns", {}):
            return town_population(con.towns[place])
        return 0.0

    def _backbone_towns(self) -> List[str]:
        con = self._construction()
        if con is not None:
            return sorted(getattr(con, "towns", {}).keys())
        return []

    def _town_population(self, town: str) -> float:
        con = self._construction()
        if con is not None and town in getattr(con, "towns", {}):
            return town_population(con.towns[town])
        return self._place_population(town)

    # -- one day ---------------------------------------------------
    def step(self, step_base: bool = True) -> None:
        # F1: the spine steps the shared base once per day and
        # calls step(step_base=False) on both layers, so the leg
        # is never double-stepped. Standalone keeps step_base True.
        if step_base:
            self.base.step()
        self.day = self.base.day
        self._food_step()

    def run(self, days: int) -> "FoodChainWorld":
        for _ in range(days):
            self.step()
        return self

    # -- helpers ---------------------------------------------------
    def _soil_water_factors(self, town: str, env=None) -> Tuple[float, float]:
        if env is None:
            env = self._environment()
        if env is None:
            return 1.0, 1.0
        te = (getattr(env, "env", {}) or {}).get(town)
        if te is None:
            return 1.0, 1.0
        soil = max(0.0, min(1.0, float(getattr(te, "soil", 8000.0)) / 8000.0))
        water = max(0.0, min(1.0, float(getattr(te, "water", 10000.0)) / 10000.0))
        return soil, water

    def _skill_factor(self, town: str, mkt=None) -> float:
        if mkt is None:
            mkt = self._market()
        comp = 0.0
        if mkt is not None:
            try:
                comp = float(mkt._competence(town))
            except Exception:
                comp = 0.0
        # Market quality formula: 0.50 + 0.50 x competence.
        return 0.5 + 0.5 * comp

    def _grain_capacity(self, town: str, con) -> float:
        farms = sum(1 for e in con.operations.values()
                    if e.town == town and e.kind == "farm")
        return STORAGE_PER_PREMISE * farms

    def _food_capacity(self, town: str, con, mkt) -> float:
        ops = sum(1 for e in con.operations.values()
                  if e.town == town and e.output == "food")
        dists = 0
        if mkt is not None:
            # Sale-backing lane: an intermediation-shortage food
            # distributor's stock is held in its own storage, not the
            # town's premises, so it must not raise the town food
            # storage capacity (that would move the production room
            # and the production figure).
            dists = sum(1 for d in mkt.distributors.values()
                        if d.town == town and d.good == "food"
                        and d.status == "operating"
                        and getattr(d, "formation_path", "arbitrage")
                        != "intermediation-shortage")
        # Chain build: store facilities hold food at retail; their
        # recorded per-good capacity adds to the town food storage
        # capacity (additive: zero stores live at d31e2f8f, so the
        # figure is unchanged until store formation lands).
        stores = sum(
            float(f.capacity.get("food", 0.0))
            for f in getattr(con, "facilities", {}).values()
            if getattr(f, "town", None) == town
            and getattr(f, "kind", None) == "store")
        return STORAGE_PER_PREMISE * (ops + dists) + stores

    def _room(self, stock: float, capacity: float) -> float:
        """Inflow room under the 90% refusal rule: nothing in at or
        above 90% of capacity; below that, fill up to capacity."""
        if capacity <= 0 or stock >= STORAGE_REFUSAL_SHARE * capacity:
            return 0.0
        return capacity - stock

    def _publish_derived(self) -> None:
        """Derived view for MissingGapsWorld._step_food (next day)."""
        derived = {}
        for town, st in self.town_state.items():
            derived[town] = {
                "stock": st.food_stock,
                # Grain stock + cumulative food production, for the
                # market's food stock cap (sale-backing lane): the
                # market cannot reach FoodChainWorld via _walk, so it
                # reads yesterday's published leftovers here.
                "grain_stock": st.grain_stock,
                "food_produced_cum": st.food_produced_cum,
                "consumption_cum": st.consumption_cum,
                "unmet_cum": st.unmet_cum,
                "hunger_days": st.hunger_days,
                "hungry_cum": st.hungry_cum,
                "hungry_today": st.hungry_today,
                "labour_lost_cum": st.labour_lost_cum,
                "labour_lost_today": st.labour_lost_today,
            }
        self.cw.food_derived = derived  # type: ignore[attr-defined]

    # -- the food day ----------------------------------------------
    def _food_step(self) -> None:
        con = self._construction()
        mkt = self._market()
        mg = self._missing_gaps()
        env = self._environment()
        if con is None:
            return
        day = self.day
        towns = self._backbone_towns()
        # Joined food validator raw day rows (6151): one row per
        # backbone town-day, every physical term named, the free
        # direct draw explicit. food_validator.py recomputes the
        # identity from these rows and shares no helper here.
        self._food_row_open = {
            t: (float(self.town_state[t].food_stock)
                if t in self.town_state else 0.0,
                float(self.town_state[t].food_produced_cum)
                if t in self.town_state else 0.0) for t in towns}
        self._food_rows_today = {}
        holders = self._ensure_holders()
        # Holder bookkeeping (HL1 lane): step counters, live
        # warehouse balances, shop-holder refresh, and the morning
        # reserve -> shelf transfer that stocks the day's trade.
        shop_holders = {
            town: [e.entity_id for e in con.operations.values()
                   if e.town == town and e.output == "food"]
            for town in towns}
        holders.begin_day(day, market=mkt, shop_holders=shop_holders)

        # --- 1. Market food deltas (distributor buys/sales/spoilage,
        # filled flow, clearing price) for today. ---
        dist_buys: Dict[str, float] = {}
        dist_sales: Dict[str, float] = {}
        dist_spoiled: Dict[str, float] = {}
        market_filled: Dict[str, float] = {}
        market_flow: Dict[str, float] = {}
        market_clearing: Dict[str, float] = {}
        self._dist_deltas = {}
        self._market_fill_debit_today = {}
        if mkt is not None:
            for d in list(mkt.distributors.values()):
                if d.good != "food":
                    continue
                prev = self._dist_prev.get(d.dist_id, {
                    "bought": 0.0, "sold": 0.0, "spoiled": 0.0})
                buys = float(d.bought_total) - prev["bought"]
                sales = float(d.sold_total) - prev["sold"]
                spoiled = float(d.spoiled_total) - prev["spoiled"]
                self._dist_deltas[d.dist_id] = {
                    "town": d.town, "buys": buys, "sales": sales,
                    "spoiled": spoiled}
                if buys:
                    dist_buys[d.town] = dist_buys.get(d.town, 0.0) + buys
                if sales:
                    dist_sales[d.town] = dist_sales.get(d.town, 0.0) + sales
                if spoiled:
                    dist_spoiled[d.town] = dist_spoiled.get(d.town, 0.0) + spoiled
                self._dist_prev[d.dist_id] = {
                    "bought": float(d.bought_total),
                    "sold": float(d.sold_total),
                    "spoiled": float(d.spoiled_total)}
            for r in mkt.day_records:
                if r.day == day and r.good == "food":
                    market_filled[r.town] = float(r.flow_to_buyers) + float(r.sold_from_stock)
                    market_flow[r.town] = float(r.flow_to_buyers)
                    if r.clearing_price is not None:
                        market_clearing[r.town] = float(r.clearing_price)
        # :14894: today's market-fill record, for the record method
        # and the daily CSV vault (read-only after this point).
        self._market_filled_today = dict(market_filled)
        self._market_flow_today = dict(market_flow)
        self._dist_sales_today = dict(dist_sales)
        # FT lane: today's inter-town food-transfer rows (leg
        # transfers, kind "food_transfer", written by the
        # transport leg during the base step that already ran
        # today). Both sources land in the destination (in_cum);
        # the origin's out_cum takes both sources too (the
        # distributor-source leg draw already counted as a sale
        # in the origin via the F1c §1 sold_total delta, and
        # d_now falls by the same qty, so the out_cum is what
        # balances the origin identity -- a distributor-source
        # lot must NOT also debit the origin stock, which
        # already fell at buy time). Only a spot-source lot
        # debits the origin stock (the out-debit in §4, capped
        # by the stock on hand; the origin store debit recorded
        # on the row is the shelf part, the reserve covers the
        # rest).
        self._ft_out_today = {}
        self._ft_out_spot_today = {}
        self._ft_in_today = {}
        self._ft_in_household_today = {}
        self._ft_origin_debited_today = {}
        self._ft_out_shortfalls = []
        for _r in (getattr(self.base, "transfers", None) or []):
            if _r.get("kind") != "food_transfer":
                continue
            if int(_r.get("day", -1)) != int(day):
                continue
            _qty = float(_r.get("qty", 0.0) or 0.0)
            if _qty <= 0.0:
                continue
            _origin = _r.get("origin")
            _dest = _r.get("dest")
            _src = _r.get("source")
            _od = float(_r.get("origin_debited", 0.0) or 0.0)
            if _origin:
                self._ft_out_today[_origin] = (
                    self._ft_out_today.get(_origin, 0.0) + _qty)
                if _src == "unsold_flow":
                    self._ft_out_spot_today[_origin] = (
                        self._ft_out_spot_today.get(_origin, 0.0) + _qty)
                self._ft_origin_debited_today[_origin] = (
                    self._ft_origin_debited_today.get(_origin, 0.0) + _od)
            if _dest:
                self._ft_in_today[_dest] = (
                    self._ft_in_today.get(_dest, 0.0) + _qty)
                if _r.get("operator") == "household":
                    self._ft_in_household_today[_dest] = (
                        self._ft_in_household_today.get(_dest, 0.0) + _qty)
        # Holder lane: today's institution food consumption, from
        # the hospitals' and stations' consumed counters (the base
        # step already ran today).
        self._inst_consumed = self._institution_consumed_deltas()

        # --- 2. Farm production into town grain stocks. ---
        actual: Dict[str, float] = {}  # op_id -> output today (earnings publish)
        for town in towns:
            st = self.town_state.setdefault(town, TownFood(town=town))
            # Holder lane: rebase the farm store from the master
            # grain stock when the master was written outside the
            # harvest flow (test fixture, checkpoint restore); a
            # no-op in a live run, where the two are always equal.
            holders.sync_farm_store(town, st.grain_stock)
            cap = self._grain_capacity(town, con)
            room = self._room(st.grain_stock, cap)
            soil, water = self._soil_water_factors(town, env)
            skill = self._skill_factor(town, mkt)
            pop = self._town_population(town)
            labour = 1.0 - (self._labour_lost_prev.get(town, 0.0) / pop if pop > 0 else 0.0)
            labour = max(0.0, min(1.0, labour))
            for op in list(con.operations.values()):
                if op.town != town or op.kind != "farm":
                    continue
                if getattr(op, "opened_day", -1) == day and town not in self._first_farm_towns:
                    self._first_farm_towns.add(town)
                    self.events.append(
                        f"Day {day}: first farm operating in {town} "
                        f"({op.name}, workforce {op.workforce:.0f})")
                potential = (float(op.workforce) * FARM_BASE_YIELD * soil * water
                             * SEASON_FACTOR * skill * labour
                             * float(getattr(op, "training_factor", 1.0))
                             * float(getattr(op, "power_factor", 1.0)))
                harvest = min(potential, room)
                st.grain_overflow_cum += potential - harvest
                room -= harvest
                # Holder lane: harvest lands in the farm store first;
                # the town grain stock is then assigned from it (the
                # farm store is the only grain holder, so the value
                # is exactly the old sequential addition).
                holders.harvest(day, town, harvest)
                st.grain_produced_cum += harvest
                actual[op.entity_id] = harvest
            st.grain_stock = holders.balance(town, "farm_store", "grain")

        # --- 3. Processor conversion: grain stock -> food stock, 1:1. ---
        idle_wages = 0.0
        for town in towns:
            st = self.town_state.setdefault(town, TownFood(town=town))
            cap = self._food_capacity(town, con, mkt)
            room = self._room(st.food_stock, cap)
            has_farm = any(e.town == town and e.kind == "farm"
                           for e in con.operations.values())
            for op in list(con.operations.values()):
                if op.town != town or op.output != "food":
                    continue
                eff = float(op.effective_capacity)
                # Potential output is capacity against grain; the
                # room rule throttles it (grain for throttled output
                # stays in stock, unconsumed -- see Decisions D-F8).
                potential = 0.0
                if eff > 0 and st.grain_stock > 0:
                    potential = min(eff, st.grain_stock)
                output = min(potential, room)
                # Holder lane: conversion draws unhoarded farm-store
                # grain only (live hoarded is 0, so this is a no-op
                # on the reproduction trajectory; a hoarding farm
                # withholds grain while the town still sells food).
                output = min(output, holders.grain_available(town))
                st.food_overflow_cum += potential - output
                # Starvation clock: only once supply infrastructure
                # exists in the town (a farm operates) AND the
                # operation could produce (eff > 0).  Before the
                # first farm, processors idle without a closure
                # clock -- closure punishes sustained shortage with
                # supply present, not bootstrap absence.
                if eff > 0 and st.grain_stock <= 0 and has_farm:
                    self._starved[op.entity_id] = self._starved.get(op.entity_id, 0) + 1
                else:
                    self._starved[op.entity_id] = 0
                if output <= 0:
                    # Idling still costs clearing wages (design s3.2):
                    # margin nets wage only when producing, so an
                    # idle operation pays its workforce explicitly
                    # from the op's own Company cash, capped at the
                    # company's balance (the shortfall is arrears,
                    # derivable: wage - paid). No stall. If the op
                    # has no Company yet, the wage is unpaid and no
                    # row is written.
                    wage = float(op.workforce) * float(_wage_for(con, town))
                    _reg = getattr(con, "company_registry", None)
                    _comp = (_reg.company_for_source(op.entity_id)
                             if _reg is not None else None)
                    if _comp is not None:
                        _paid = min(wage, max(0.0, float(_comp.cash)))
                        _cb = float(_comp.cash)
                        _comp.cash -= _paid
                        con.record_sponsor_decision(
                            day=day, site_id=op.entity_id,
                            site_kind=op.kind, town=town,
                            country_id=con._country_of_town(town),
                            permit_id="", sponsor_id=_comp.entity_id,
                            sponsor_kind="company",
                            rule_fired="company-pick",
                            decision_kind="daily", amount=_paid,
                            sponsor_cash_before=_cb,
                            sponsor_cash_after=float(_comp.cash),
                            formed_reason="")
                        idle_wages += _paid
                        shadow_wage(self, town, "food_idle_processor", getattr(_comp, "entity_id", ""), _paid, float(op.workforce), "published_blended_capped")
                else:
                    # Holder lane: grain leaves the farm store and
                    # food lands on the shop shelf; the town grain
                    # stock is then assigned from the farm store.
                    holders.convert(day, town, output, output, cw=self.cw)
                    st.grain_stock = holders.balance(
                        town, "farm_store", "grain")
                    st.grain_consumed_cum += output
                    st.food_stock += output
                    st.food_produced_cum += output
                    room -= output
                actual[op.entity_id] = output
                # Clock-grace read (SETT item 14, A5 follow-up): a
                # site still inside its recorded grace never closes
                # for starvation. getattr default 0: pre-trio
                # checkpoints lack the field and close as before.
                # The starvation counter above keeps counting; only
                # the closure firing is gated, the clock is untouched.
                grace_until = getattr(op, "grace_until_day", 0) or 0
                if (self._starved.get(op.entity_id, 0) >= STARVED_DAYS_TO_CLOSE
                        and day >= grace_until):
                    reason = (f"grain-starved: zero output for "
                              f"{STARVED_DAYS_TO_CLOSE} days with a farm "
                              f"operating in {town}")
                    self.closures.append({
                        "day": day, "town": town,
                        "entity_id": op.entity_id, "name": op.name,
                        "reason": reason})
                    self.events.append(
                        f"Day {day}: processor {op.name} in {town} closed "
                        f"({reason})")
                    con._close_operation(op, reason)
                    self._starved.pop(op.entity_id, None)
                    actual.pop(op.entity_id, None)
        self._idle_wages_today = idle_wages
        self._idle_wages_cum = getattr(self, "_idle_wages_cum", 0.0) + idle_wages

        # --- 4. Settlement supply lines + consumption, pro-rata. ---
        # Settlement objects live on ExpansionWorld.settlements.
        settlements = []
        exp = self._find_obj("ExpansionWorld")
        if exp is not None:
            settlements = list(getattr(exp, "settlements", []) or [])
        settlements_by_origin: Dict[str, list] = {}
        for s in settlements:
            if getattr(s, "status", "") == "closed":
                continue
            origin = getattr(s, "dominant_origin", "")
            if origin:
                settlements_by_origin.setdefault(origin, []).append(s)
        # Institution orders recorded during the base step.
        orders = getattr(self.cw, "food_institution_orders", {}) or {}
        for town in towns:
            st = self.town_state.setdefault(town, TownFood(town=town))
            pop = self._town_population(town)
            hh_need = FOOD_NEED_PER_PERSON * pop
            town_orders = list(orders.get(town, []) or [])
            inst_need = sum(float(q) for (_o, q) in town_orders)
            stl_needs = {}
            for s in settlements_by_origin.get(town, []):
                spop = 0.0
                if mg is not None:
                    try:
                        spop = float(mg._place_population(s.name))
                    except Exception:
                        spop = float(getattr(s, "population", 0.0) or 0.0)
                else:
                    spop = float(getattr(s, "population", 0.0) or 0.0)
                stl_needs[s.name] = FOOD_NEED_PER_PERSON * spop
            # Distributor buys draw from the stock first, capped by
            # it (any excess is unbacked market stock, counted).
            # Holder lane: the buy is capped by the shop shelf, not
            # the town total.  In the live run the morning transfer
            # puts the whole town stock on the shelf, so the cap is
            # the old cap exactly; an empty shelf sells nothing
            # even while the town record is nonzero.
            buys = dist_buys.get(town, 0.0)
            _shelf_before_buy = float(holders.shelf_balance(town))
            buys_draw = min(buys, holders.backed_buy(town, buys))
            st.food_stock -= buys_draw
            st.food_dist_buys_cum += buys_draw
            st.food_dist_buys_unbacked_cum += buys - buys_draw
            # Holder lane: name the seller and the buyer per
            # distributor.  The capped draw is allocated across the
            # town's distributors in dist_id order; the warehouse
            # balance is read live each morning, so the buy only
            # carries the ledger here.
            remaining_buy = buys_draw
            for dist_id in sorted(self._dist_deltas):
                delta = self._dist_deltas[dist_id]
                if delta["town"] != town:
                    continue
                take = min(float(delta["buys"]), remaining_buy)
                if take > 0:
                    holders.distributor_buy(day, town, dist_id, take)
                    remaining_buy -= take
            # Holder lane: the shelf debits the single buys_draw
            # operation, exactly as the master does -- not the
            # per-distributor split (float association would drift
            # the shelf from the town stock and feed the buy cap).
            holders.shelf_debit(town, buys_draw, cw=self.cw)
            # Food paid leg buyer split (6150): the old delta was
            # buyer-blind -- every distributor sale landed in
            # the pantry and counted as household consumption.
            # The market's Phase 4 rows name the buyer; the
            # residual (transport/contract sold_total writers)
            # keeps the legacy household term, named in the day
            # row. Link off restores the buyer-blind form exact.
            _link_on = mkt is not None and not getattr(
                mkt, "_food_paid_leg_off", False)
            _rows_town = [r for r in (getattr(
                mkt, "food_sale_rows", None) or [])
                if int(r["day"]) == int(day) and r["town"] == town] \
                if mkt is not None else []
            _split = {k: float(sum(float(r["qty"]) for r in _rows_town
                                   if r["buyer_kind"] == k))
                      for k in ("store", "household", "company")}
            _residual = float(dist_sales.get(town, 0.0)) - sum(_split.values())
            for dist_id in sorted(self._dist_deltas):
                delta = self._dist_deltas[dist_id]
                if delta["town"] != town:
                    continue
                if float(delta["sales"]) > 0:
                    if not _link_on:
                        holders.distributor_sale(
                            day, town, dist_id, float(delta["sales"]))
                    else:
                        _mine = {k: float(sum(
                            float(r["qty"]) for r in _rows_town
                            if r["buyer_kind"] == k
                            and r["dist_id"] == dist_id))
                            for k in _split}
                        _res = float(delta["sales"]) - sum(_mine.values())
                        holders.distributor_sale_to_store(
                            day, town, dist_id, _mine["store"])
                        holders.distributor_sale_to_company(
                            day, town, dist_id, _mine["company"])
                        # BA1: float residual can land at
                        # -1e-17; a non-positive sale is no sale.
                        if _mine["household"] + _res > 0.0:
                            holders.distributor_sale(
                                day, town, dist_id,
                                _mine["household"] + _res)
            # :14894: household market fills draw from the town food
            # stock, so one unit has one consumer.  The spot flow
            # (flow_to_buyers) is debited here, capped at the stock
            # on hand after the distributor-buy debit; distributor
            # sales were already debited at buy time, so they are
            # not debited again.  The capped quantity is what counts
            # as filled.  Pre-fix control (--pre-fix-control) skips
            # the debit and keeps the old sales-only netting.
            flow_today = self._market_flow_today.get(town, 0.0)
            if getattr(self, "_fill_debit_off", False):
                flow_debit = 0.0
            else:
                flow_debit = min(flow_today, max(0.0, st.food_stock))
            if flow_debit:
                st.food_stock -= flow_debit
                st.food_market_fill_debit_cum = getattr(
                    st, "food_market_fill_debit_cum", 0.0) + flow_debit
                holders.shelf_debit(town, flow_debit, cw=self.cw)
                holders.market_fill(day, town, flow_debit)
            self._market_fill_debit_today[town] = flow_debit
            # FT lane: inter-town food transfers (leg rows read
            # in §1). The destination town receives the shipped
            # qty (both sources); the origin town ships it out.
            # The origin's out-debit touches the stock ONLY for
            # a spot-source lot (a distributor-source lot already
            # left the stock at buy time, and d_now falls by the
            # same qty). The origin store already debited the
            # row's origin_debited share (leg, shelf part); the
            # storage reserve covers the remainder so the holder
            # sum falls by exactly the shipped qty. A
            # leg-delivered household lot bypasses the shelf, so
            # its share credits the pantry directly.
            ft_in = self._ft_in_today.get(town, 0.0)
            ft_in_hh = self._ft_in_household_today.get(town, 0.0)
            ft_out = self._ft_out_today.get(town, 0.0)
            ft_out_spot = self._ft_out_spot_today.get(town, 0.0)
            ft_od = self._ft_origin_debited_today.get(town, 0.0)
            if ft_in > 0:
                st.food_stock += ft_in
                st.food_transfer_inter_town_in_cum = getattr(
                    st, "food_transfer_inter_town_in_cum", 0.0) + ft_in
                if ft_in_hh > 0:
                    # Leg-delivered household food is eaten on
                    # arrival (the pantry must be empty at
                    # night). Credit the pantry from the LEG,
                    # never household_draw: that records a
                    # shelf -> pantry move with no shelf debit
                    # (the shelf identity breaks). Then consume
                    # it the same day; the master consumes it
                    # too, so the stock nets +ft_in_store only.
                    _pan = holders.record(
                        town, "household_pantry", "food")
                    _pan.balance += ft_in_hh
                    holders.moves.append(HolderMove(
                        day=day, kind="transfer", seller="leg",
                        buyer=holders._name(
                            "household_pantry", town),
                        good="food", amount=ft_in_hh))
                    holders.household_consume(day, town, ft_in_hh)
                    st.food_stock -= ft_in_hh
                    st.food_consumed_hh_cum += ft_in_hh
                    st.consumption_cum += ft_in_hh
            if ft_out > 0:
                # Out-cum takes the full shipped qty (both
                # sources); the stock debit below is spot-only,
                # capped at the stock on hand. A capped debit
                # is recorded (the food physically left); the
                # identity stays exact because the out-cum
                # books only the distributor share + the capped
                # spot debit.
                out_debit = min(ft_out_spot, max(0.0, st.food_stock))
                st.food_transfer_inter_town_out_cum = getattr(
                    st, "food_transfer_inter_town_out_cum", 0.0) \
                    + (ft_out - ft_out_spot) + out_debit
                # Grid D food fix (register 6271 bar 5, arrival
                # cons->out transfer): a distributor-source leg
                # draw incremented sold_total at draw, so the
                # residual booked it as origin household
                # consumption; the arrival row above books the
                # same qty inter_out (dest inter_in). Counted
                # twice. On arrival, reclassify exactly the
                # distributor-source qty out of consumption:
                # in-transit qty stays the cons placeholder,
                # damaged qty stays cons (the loss), arrived
                # qty is inter_out only. Holder mirror is a
                # ledger move consumed->shipped (both sinks,
                # holder nets unchanged; the pantry sale/consume
                # moves at draw stand). _grid_d_off restores
                # parent exact whole lane.
                _ft_dist = ft_out - ft_out_spot
                if _ft_dist > 0 and not getattr(
                        self.cw, "_grid_d_off", False):
                    st.food_consumed_hh_cum -= _ft_dist
                    st.consumption_cum -= _ft_dist
                    holders.moves.append(HolderMove(
                        day=day, kind="transfer",
                        seller="consumed", buyer="shipped",
                        good="food", amount=_ft_dist))
                if ft_out_spot > 0:
                    # Cover for the part the origin store did
                    # not debit (the shelf already fell by
                    # ft_od via the leg debit + the §4 re-mirror;
                    # do NOT shelf_debit here, it would debit
                    # the store a second time). The cover comes
                    # from the reserve first, then the shelf:
                    # begin_day empties the reserve into the
                    # shelf for a no-store town, so a
                    # reserve-only cover caps at 0. Cover
                    # moves use buyer "shipped" (a sink for
                    # _move_key): the food left the town, no
                    # holder gains it.
                    cover = max(0.0, out_debit - ft_od)
                    if cover > 0:
                        _res = holders.record(
                            town, "storage_reserve", "food")
                        _from_res = min(
                            cover, max(0.0, float(_res.balance)))
                        if _from_res > 0:
                            _res.balance -= _from_res
                            holders.moves.append(HolderMove(
                                day=day, kind="transfer",
                                seller=holders._name(
                                    "storage_reserve", town),
                                buyer="shipped",
                                good="food", amount=_from_res))
                        _rem = cover - _from_res
                        if _rem > 0:
                            # Debit the facility stock, NOT
                            # the shelf mirror: _refresh_shelf
                            # re-derives the shelf from
                            # fac.stock, so a direct shelf
                            # debit is overwritten and leaks
                            # _rem per transfer. _store_debit
                            # caps at the facility stock and
                            # books to sold.
                            _from_store = (
                                HolderBook._store_debit(
                                    self.cw, town, "food",
                                    _rem))
                            if _from_store > 0:
                                holders.moves.append(
                                    HolderMove(
                                        day=day,
                                        kind="transfer",
                                        seller=holders._name(
                                            "shop_shelf",
                                            town),
                                        buyer="shipped",
                                        good="food",
                                        amount=_from_store))
                            _rem2 = _rem - _from_store
                            if _rem2 > 0 and not (
                                    HolderBook._has_stores(
                                        self.cw, town)):
                                # No-store town: the shelf is
                                # a standalone holder record,
                                # never re-mirrored, so a
                                # direct debit sticks (begin_day
                                # emptied the reserve into it).
                                # A store town never reaches
                                # here: its shelf is a mirror
                                # (re-derived by _refresh_shelf)
                                # and the facility debit above
                                # is the only shelf path.
                                _shelf = holders.record(
                                    town, "shop_shelf",
                                    "food")
                                _from_shelf = min(
                                    _rem2, max(
                                        0.0,
                                        float(
                                            _shelf.balance)))
                                if _from_shelf > 0:
                                    _shelf.balance -= _from_shelf
                                    holders.moves.append(
                                        HolderMove(
                                            day=day,
                                            kind="transfer",
                                            seller=holders._name(
                                                "shop_shelf",
                                                town),
                                            buyer="shipped",
                                            good="food",
                                            amount=_from_shelf))
                    if out_debit < ft_out_spot - 1e-9:
                        self._ft_out_shortfalls.append({
                            "day": day, "town": town,
                            "short": float(ft_out_spot - out_debit)})
                    st.food_stock -= out_debit
            # Sale-backing lane, remaining-need allocation: the
            # distributor's sales today go to households first, so
            # only the household need left after those sales, plus
            # institution and settlement needs, draws on the town
            # stock.  The scale applies to the town stock only, so
            # direct draws can never drive food_stock negative.
            sales_today = dist_sales.get(town, 0.0)
            _paid_shelf = 0.0
            _store_excess = 0.0
            _store_return = 0.0
            if _link_on and _split["store"] > 0:
                # Store stock is real stock: the market credited
                # the facility, so the town master takes the same
                # units back, then the paid shelf debit leaves
                # through this layer up to remaining household
                # need. Excess stays store stock (closing, filed;
                # prepaid-but-uneaten can't hide) and the free
                # draw below cannot eat it today.
                _store_return = float(_split["store"])
                st.food_stock += _store_return
                _hh_sales = _split["household"] + _residual
                _paid_shelf = min(_store_return, max(0.0, hh_need
                    - self._market_fill_debit_today.get(town, 0.0)
                    - _hh_sales))
                _store_excess = _store_return - _paid_shelf
                if _paid_shelf:
                    st.food_stock -= _paid_shelf
                    holders.shelf_debit(town, _paid_shelf, cw=self.cw)
                    holders.paid_shelf_draw(day, town, _paid_shelf)
                    st.food_paid_shelf_cum = getattr(
                        st, "food_paid_shelf_cum", 0.0) + _paid_shelf
            # The fill counts toward the household need only as far
            # as it was physically delivered (the capped quantity).
            if getattr(self, "_fill_debit_off", False):
                fill_counted = sales_today
            elif _link_on:
                fill_counted = (self._market_fill_debit_today.get(town, 0.0)
                              + _paid_shelf + _split["household"]
                              + _residual)
            else:
                fill_counted = (self._market_fill_debit_today.get(town, 0.0)
                              + sales_today)
            hh_remaining = max(0.0, hh_need - fill_counted)
            remaining_need = hh_remaining + inst_need + sum(stl_needs.values())
            _direct_stock = max(0.0, st.food_stock - _store_excess)
            if remaining_need > 0 and _direct_stock > 0:
                scale_direct = min(1.0, _direct_stock / remaining_need)
            else:
                scale_direct = 0.0 if remaining_need > 0 else 1.0
            # Netting (sale-backing lane): the distributor's sales
            # to households are part of the household consumption,
            # so the direct draw is the remaining household need
            # after those sales, scaled on the town stock only.
            # The sales are added to food_consumed_hh_cum below,
            # so the total is hh_direct + sales == hh_draw.
            hh_direct = hh_remaining * scale_direct
            inst_filled = inst_need * scale_direct
            st.food_stock -= (hh_direct + inst_filled)
            # Holder lane: the shelf debits the single combined
            # operation, exactly as the master does -- not the
            # household and institution split.
            holders.shelf_debit(town, hh_direct + inst_filled, cw=self.cw)
            # Holder lane: the household draw debits the pantry
            # only (shelf -> pantry, then pantry -> consumed, so
            # the town stock is never debited directly for it).
            holders.household_draw(day, town, hh_direct)
            # Total household consumption is the distributor sales
            # plus the direct draw; hunger/unmet use this total.
            hh_draw = fill_counted + hh_direct
            st.food_consumed_hh_cum += hh_direct + flow_debit + _paid_shelf
            st.consumption_cum += hh_direct + flow_debit + _paid_shelf
            st.food_free_draw_cum = getattr(
                st, "food_free_draw_cum", 0.0) + hh_direct
            st.food_consumed_inst_cum += inst_filled
            # Institution settlement: pro-rata by order size.
            if town_orders and inst_need > 0:
                for (inst, qty) in town_orders:
                    filled = float(qty) * scale_direct
                    try:
                        inst.stocks["food"] = inst.stocks.get("food", 0.0) + filled
                        inst.procured["food"] = inst.procured.get("food", 0.0) + filled
                    except Exception:
                        pass
                    # Holder lane: shelf -> institution stock.
                    # The orderers are hospitals and force stations
                    # (hospital_id / station_id), not Institution
                    # objects (entity_id).
                    inst_id = (getattr(inst, "hospital_id", None)
                               or getattr(inst, "station_id", None)
                               or getattr(inst, "entity_id", "?"))
                    holders.institution_fill(day, town, inst_id, filled)
            # Holder lane: today's institution consumption from
            # their own stocks (read as deltas in section 1).
            for (itown, inst_id, amount) in getattr(
                    self, "_inst_consumed", []):
                if itown == town:
                    holders.institution_consume(day, town, inst_id, amount)
            holders.household_consume(day, town, hh_draw)
            _settlement_out = 0.0
            # Settlement shares move to settlement stocks, then the
            # settlement consumes from its own stock.
            for s in settlements_by_origin.get(town, []):
                sst = self.town_state.setdefault(s.name, TownFood(town=s.name))
                share = stl_needs.get(s.name, 0.0) * scale_direct
                _settlement_out += share
                st.food_stock -= share
                st.food_transfer_out_cum += share
                sst.food_stock += share
                sst.food_transfer_in_cum += share
                holders.settlement_share(day, town, s.name, share, cw=self.cw)
            # Household shortfall -> hunger bookkeeping (backbone town).
            unmet = hh_need - hh_draw
            st.unmet_cum += unmet
            st.unmet_today = unmet
            st.need_today = hh_need
            if unmet > 0:
                st.hunger_days += 1
                hungry = unmet / FOOD_NEED_PER_PERSON
                st.hungry_cum += hungry
                st.hungry_today = hungry
                lost = hungry * HUNGER_LABOUR_PER_PERSON
                st.labour_lost_cum += lost
                st.labour_lost_today = lost
            else:
                st.hungry_today = 0.0
                st.labour_lost_today = 0.0
            # Distributor sales to households count as household
            # consumption from distributor inventory (not town stock).
            sales = dist_sales.get(town, 0.0)
            if sales:
                st.food_dist_sales_cum += sales
                if _link_on:
                    _hh_part = _split["household"] + _residual
                    st.food_consumed_hh_cum += _hh_part
                    st.consumption_cum += _hh_part
                    st.food_dist_company_cum = getattr(
                        st, "food_dist_company_cum", 0.0) + _split["company"]
                else:
                    st.food_consumed_hh_cum += sales
                    st.consumption_cum += sales
            spoiled_d = dist_spoiled.get(town, 0.0)
            if spoiled_d:
                st.food_dist_spoiled_cum += spoiled_d
                holders.distributor_spoilage(day, town, spoiled_d)
            _sale_rows = [r for r in (getattr(
                mkt, "food_sale_rows", None) or [])
                if int(r["day"]) == int(day) and r["town"] == town] \
                if mkt is not None else []
            _by_buyer = {k: float(sum(
                float(r["qty"]) for r in _sale_rows
                if r["buyer_kind"] == k))
                for k in ("store", "household", "company")}
            _open, _prod0 = self._food_row_open.get(town, (0.0, 0.0))
            self._food_rows_today[town] = {
                "day": int(day), "town": town, "link_on": bool(_link_on),
                "open": _open,
                "production": float(st.food_produced_cum) - _prod0,
                "buys": float(buys), "buys_draw": float(buys_draw),
                "shelf_before_buy": _shelf_before_buy,
                "flow_debit": float(flow_debit),
                "ft_in": float(ft_in), "ft_in_hh": float(ft_in_hh),
                "ft_out_debit": float(out_debit) if ft_out > 0 else 0.0,
                "store_return": float(_store_return),
                "paid_shelf": float(_paid_shelf),
                "store_excess": float(_store_excess),
                "hh_direct": float(hh_direct),
                "inst_filled": float(inst_filled),
                "settlement_out": float(_settlement_out),
                "spoiled": 0.0, "close": 0.0,
                "need": float(hh_need), "hh_draw": float(hh_draw),
                "fill_counted": float(fill_counted),
                "sales_total": float(sales_today),
                "sale_store": _by_buyer["store"],
                "sale_household": _by_buyer["household"],
                "sale_company": _by_buyer["company"],
                "sale_residual": float(sales_today)
                - sum(_by_buyer.values()),
                "dist_spoiled": float(spoiled_d)}
        # Settlement consumption from settlement stocks (closed
        # settlements consume nothing -- they were already skipped
        # for supply lines above).
        for s in settlements:
            if getattr(s, "status", "") == "closed":
                continue
            sst = self.town_state.get(s.name)
            if sst is None:
                continue
            spop = 0.0
            if mg is not None:
                try:
                    spop = float(mg._place_population(s.name))
                except Exception:
                    spop = float(getattr(s, "population", 0.0) or 0.0)
            else:
                spop = float(getattr(s, "population", 0.0) or 0.0)
            need = FOOD_NEED_PER_PERSON * spop
            draw = min(need, sst.food_stock)
            sst.food_stock -= draw
            sst.food_consumed_hh_cum += draw
            sst.consumption_cum += draw
            unmet = need - draw
            sst.unmet_cum += unmet
            sst.unmet_today = unmet
            sst.need_today = need
            if unmet > 0:
                sst.hunger_days += 1
                hungry = unmet / FOOD_NEED_PER_PERSON
                sst.hungry_cum += hungry
                sst.hungry_today = hungry
                lost = hungry * HUNGER_LABOUR_PER_PERSON
                sst.labour_lost_cum += lost
                sst.labour_lost_today = lost
            else:
                sst.hungry_today = 0.0
                sst.labour_lost_today = 0.0
        # Orders are single-day: clear for tomorrow's base step.
        try:
            orders.clear()
        except Exception:
            pass

        # --- 5. Spoilage closes the day. ---
        backbone_set = set(towns)
        for town, st in self.town_state.items():
            if town in backbone_set:
                spoiled_g = st.grain_stock * GRAIN_SPOILAGE_PER_DAY
                st.grain_spoiled_cum += spoiled_g
                # Holder lane: grain spoilage leaves the farm store;
                # the town grain stock is then assigned from it.
                holders.spoilage(day, town, 0.0, spoiled_g)
                st.grain_stock = holders.balance(town, "farm_store", "grain")
            spoiled_f = st.food_stock * FOOD_SPOILAGE_PER_DAY
            st.food_stock -= spoiled_f
            st.food_spoiled_cum += spoiled_f
            _frow = getattr(self, "_food_rows_today", {}).get(town)
            if _frow is not None:
                _frow["spoiled"] = float(spoiled_f)
                _frow["close"] = float(st.food_stock)
                _all = getattr(self, "food_day_rows", None)
                if _all is None:
                    _all = self.food_day_rows = []
                _all.append(_frow)
            # Holder lane: food spoilage leaves the shop shelf
            # (backbone towns only; settlements hold no records).
            if town in backbone_set:
                holders.spoilage(day, town, spoiled_f, 0.0, cw=self.cw)

        # --- 6. Publish (one-day lag readers). ---
        delivered = {}
        hunger_share = {}
        for town, st in self.town_state.items():
            # Delivered supply for grievance: today's household
            # consumption in the town (draw + distributor sales).
            # Settlement consumption is not backbone-town delivery.
            if town in backbone_set:
                delivered[town] = st.food_consumed_hh_cum - getattr(
                    self, "_hh_prev", {}).get(town, 0.0)
            # Hunger share = today's unmet fraction of today's
            # household need, both taken from this place's own
            # section-4 computation, so numerator and denominator
            # always share one basis by construction. The old form
            # divided hungry_today (= unmet / FOOD_NEED_PER_PERSON)
            # by _place_population, which bottoms out at the fixed
            # seed table, while backbone need uses _town_population
            # (live refreshed Town.population): once the live
            # figure drifted above the seed figure the share
            # exceeded 1.0 (the iron town 12001.57 / 12000.0 =
            # 1.000131). No clamp anywhere: 0 <= unmet_today <=
            # need_today holds in float (draw <= need, both
            # non-negative), so the ratio is in [0, 1] exactly --
            # including the total-starvation case, which is 1.0,
            # not 1.0 plus a NEED round-trip ulp.
            hunger_share[town] = ((st.unmet_today / st.need_today)
                                  if st.need_today > 0 else 0.0)
        self._hh_prev = {t: s.food_consumed_hh_cum
                         for t, s in self.town_state.items()}
        if con is not None:
            con.food_delivered_prev = delivered  # type: ignore[attr-defined]
            con.food_actual_prev = dict(actual)  # type: ignore[attr-defined]
        self.cw.food_hunger_share_prev = hunger_share  # type: ignore[attr-defined]
        self._labour_lost_prev = {t: s.labour_lost_today
                                  for t, s in self.town_state.items()}
        self._publish_derived()
        # :14894: retain the worst filled-minus-physical figure per
        # town seen so far, so validate() alarms on any divergence
        # in the run, not only on the last day.
        worst = getattr(self, "_filled_minus_physical_worst", None)
        if worst is None:
            worst = self._filled_minus_physical_worst = {}
        for town, figure in self.filled_minus_physical_by_town().items():
            prev = worst.get(town)
            if prev is None or figure > prev[0]:
                filled = getattr(self, "_market_filled_today", {}).get(town, 0.0)
                physical = filled - figure
                worst[town] = [figure, float(filled), float(physical), day]
        # Earnings bookkeeping: day-1 capacity booking + per-day
        # actual-margin for surviving ops (see validate()).
        if day == 1 and self._day1_capacity_booking is None:
            booking = 0.0
            for op in con.operations.values():
                if op.output in ("grain", "food") and op.kind not in ("generator", "distributor"):
                    booking += float(op.capacity) * float(op.margin)
            self._day1_capacity_booking = booking
        margin_day = 0.0
        for op_id, out in actual.items():
            op = con.operations.get(op_id)
            if op is not None:
                margin_day += out * float(op.margin)
        self._actual_margin_days.append(margin_day)
        # Opening-day capacity bookings: an operation that opened
        # during today's construction step was absent from
        # yesterday's published actuals, so construction booked
        # capacity x margin for it today (fallback).  Day 1 is
        # excluded: the day-1 booking already covers every
        # operation present at end of day 1.
        if day >= 2:
            opening = 0.0
            for op in con.operations.values():
                if (op.output in ("grain", "food")
                        and op.kind not in ("generator", "distributor")
                        and getattr(op, "opened_day", -1) == day):
                    opening += float(op.capacity) * float(op.margin)
            if opening:
                self._opening_bookings[day] = opening
        # Holder bookkeeping (HL1 lane): night return of the unsold
        # shelf remainder to the reserve, institution refresh, and
        # the town balance check (master stock vs holder sum).
        inst_stocks, inst_openings = self._institution_stocks()
        holders.end_day(
            day,
            inst_stocks=inst_stocks,
            inst_openings=inst_openings,
            market=mkt,
            master={town: (self.town_state[town].food_stock,
                           self.town_state[town].grain_stock)
                    for town in towns
                    if town in self.town_state})

    # -- totals / validation ---------------------------------------
    def totals(self) -> Dict[str, float]:
        t: Dict[str, float] = dict(self.base.totals())
        st_all = list(self.town_state.values())
        backbone = [s for s in st_all if s.town in self._backbone_towns()]
        t["fc_grain_stock"] = float(sum(s.grain_stock for s in backbone))
        t["fc_food_stock"] = float(sum(s.food_stock for s in st_all))
        t["fc_grain_produced"] = float(sum(s.grain_produced_cum for s in backbone))
        t["fc_grain_consumed"] = float(sum(s.grain_consumed_cum for s in backbone))
        t["fc_grain_spoiled"] = float(sum(s.grain_spoiled_cum for s in backbone))
        t["fc_grain_overflow"] = float(sum(s.grain_overflow_cum for s in backbone))
        t["fc_food_produced"] = float(sum(s.food_produced_cum for s in backbone))
        t["fc_food_consumed_hh"] = float(sum(s.food_consumed_hh_cum for s in st_all))
        t["fc_food_consumed_inst"] = float(sum(s.food_consumed_inst_cum for s in backbone))
        t["fc_food_dist_buys"] = float(sum(s.food_dist_buys_cum for s in backbone))
        t["fc_food_dist_buys_unbacked"] = float(
            sum(s.food_dist_buys_unbacked_cum for s in backbone))
        t["fc_food_dist_sales"] = float(sum(s.food_dist_sales_cum for s in backbone))
        t["fc_food_dist_spoiled"] = float(sum(s.food_dist_spoiled_cum for s in backbone))
        t["fc_food_spoiled"] = float(sum(s.food_spoiled_cum for s in st_all))
        t["fc_food_overflow"] = float(sum(s.food_overflow_cum for s in backbone))
        t["fc_food_transfer_out"] = float(sum(s.food_transfer_out_cum for s in backbone))
        t["fc_food_transfer_in"] = float(sum(s.food_transfer_in_cum for s in st_all))
        filled = self.filled_minus_physical_by_town()
        t["fc_food_filled_minus_physical"] = float(sum(filled.values()))
        t["fc_food_filled_minus_physical_max"] = float(
            max(filled.values(), default=0.0))
        t["fc_food_hungry_today"] = float(sum(s.hungry_today for s in st_all))
        t["fc_food_hungry_cum"] = float(sum(s.hungry_cum for s in st_all))
        t["fc_food_unmet"] = float(sum(s.unmet_cum for s in st_all))
        t["fc_food_hunger_days"] = float(sum(s.hunger_days for s in st_all))
        t["fc_food_labour_lost"] = float(sum(s.labour_lost_cum for s in st_all))
        t["fc_food_idle_wages"] = float(getattr(self, "_idle_wages_cum", 0.0))
        con = self._construction()
        if con is not None:
            t["fc_farms"] = float(sum(1 for e in con.operations.values()
                                      if e.kind == "farm"))
            t["fc_farm_capacity"] = float(sum(e.capacity for e in con.operations.values()
                                              if e.kind == "farm"))
            t["fc_food_ops"] = float(sum(1 for e in con.operations.values()
                                         if e.output == "food"))
            t["fc_food_capacity"] = float(sum(e.effective_capacity
                                              for e in con.operations.values()
                                              if e.output == "food"))
        t["fc_closures"] = float(len(self.closures))
        # Holder records under the town roll-up (HL1 lane).
        holders = getattr(self, "holders", None)
        if holders is not None:
            t.update(holders.totals())
        return t

    def filled_minus_physical_by_town(self) -> Dict[str, float]:
        """Per-town market food filled minus physical food drawn.

        Market filled is the day's market record (flow_to_buyers +
        sold_from_stock, the section-1 pattern).  Physical drawn is
        the town food stock debited for household market fills that
        day: the spot-flow debit (section 4) plus distributor sales,
        whose backing was debited at buy time.  Empty when no market
        stepped today.  Read-only; the validate alarm reads this
        same figure, never a second computation.
        """
        filled = getattr(self, "_market_filled_today", {}) or {}
        debit = getattr(self, "_market_fill_debit_today", {}) or {}
        sales = getattr(self, "_dist_sales_today", {}) or {}
        out: Dict[str, float] = {}
        for town, f in filled.items():
            out[town] = float(f) - (
                float(debit.get(town, 0.0)) + float(sales.get(town, 0.0)))
        return out

    def market_fill_rows(self):
        """Per-town (town, filled, physical, figure) rows for today.

        The daily FoodDoubleCount.csv vault reads these, never a
        second computation of the figure.
        """
        filled = getattr(self, "_market_filled_today", {}) or {}
        debit = getattr(self, "_market_fill_debit_today", {}) or {}
        sales = getattr(self, "_dist_sales_today", {}) or {}
        rows = []
        for town in sorted(filled):
            f = float(filled[town])
            physical = (float(debit.get(town, 0.0))
                        + float(sales.get(town, 0.0)))
            rows.append((town, f, physical, f - physical))
        return rows

    def validate(self):
        passed, checks, gaps = self.base.validate()
        checks = list(checks)
        gaps = list(gaps)
        con = self._construction()
        # Food identity, per place: produced + seed + transfers_in
        # == consumed + spoiled + transfers_out + stock now (+
        # distributor terms for backbone towns).
        for town, st in self.town_state.items():
            # Grain identity (backbone only; settlements hold no grain).
            if town in self._backbone_towns():
                lhs = st.grain_produced_cum
                rhs = (st.grain_consumed_cum + st.grain_spoiled_cum
                       + st.grain_stock)
                if abs(lhs - rhs) > 0.01:
                    gaps.append(f"food grain identity failed in {town}: "
                                f"produced {lhs:.2f} vs consumed+spoiled+stock {rhs:.2f}")
                # Food identity with distributor inventory terms.
                mkt = self._market()
                d_now = 0.0
                if mkt is not None:
                    d_now = sum(float(d.stock) for d in mkt.distributors.values()
                                if d.town == town and d.good == "food")
                lhs_f = (st.food_produced_cum + st.seed_food
                         + getattr(st, "food_transfer_inter_town_in_cum", 0.0))
                rhs_f = (st.food_consumed_hh_cum + st.food_consumed_inst_cum
                         + st.food_spoiled_cum + st.food_dist_spoiled_cum
                         + st.food_transfer_out_cum
                         + getattr(st, "food_transfer_inter_town_out_cum", 0.0)
                         + getattr(st, "food_dist_company_cum", 0.0)
                         + st.food_stock + d_now)
                # Sale-backing lane: the masking term is removed.  The
                # unbacked term must vanish (buys capped by realizable
                # physical stock), not cancel.  If unbacked buys are
                # nonzero, this identity now fails outright.
                if abs(lhs_f - rhs_f) > 0.01:
                    gaps.append(f"food identity failed in {town}: "
                                f"produced+seed {lhs_f:.2f} vs {rhs_f:.2f}")
                # :14894: alarm when the worst market fill for this
                # town exceeded the physical food drawn for it.
                worst = (getattr(
                    self, "_filled_minus_physical_worst", {}) or {}).get(town)
                if worst is not None and worst[0] > 0.01:
                    gaps.append(
                        f"food market fill exceeds physical in {town}: "
                        f"filled {worst[1]:.2f} vs physical {worst[2]:.2f}")
            else:
                lhs_f = st.food_transfer_in_cum
                rhs_f = (st.food_consumed_hh_cum + st.food_spoiled_cum
                         + st.food_stock)
                if abs(lhs_f - rhs_f) > 0.01:
                    gaps.append(f"food identity failed in settlement {town}: "
                                f"transfers {lhs_f:.2f} vs {rhs_f:.2f}")
            if st.grain_stock < -0.01 or st.food_stock < -0.01:
                gaps.append(f"food stock negative in {town}: grain "
                            f"{st.grain_stock:.2f} food {st.food_stock:.2f}")
        # Holder records under the town roll-up (HL1 lane): the
        # ledger-vs-balance identity per holder per good.
        holders = getattr(self, "holders", None)
        if holders is not None:
            _hp, hchecks, hgaps = holders.validate(cw=self.cw)
            checks.extend(hchecks)
            gaps.extend(hgaps)
        # Earnings booking: construction books day-1 capacity, then
        # each day's previous-day actuals (one-day lag) plus
        # capacity for operations that opened that day.
        if con is not None:
            booked = float(getattr(con, "food_earned_booked_total", 0.0) or 0.0)
            expected = self._day1_capacity_booking or 0.0
            for d in range(2, self.day + 1):
                expected += self._actual_margin_days[d - 2] \
                    if d - 2 < len(self._actual_margin_days) else 0.0
                expected += self._opening_bookings.get(d, 0.0)
            if abs(booked - expected) > 0.01:
                gaps.append(f"food earnings booking mismatch: booked "
                            f"{booked:.2f} vs expected {expected:.2f}")
            # Orphans: every farm has a town with grain potential, and
            # every food operation has a grain path (farm or potential).
            for e in con.operations.values():
                if e.kind == "farm":
                    pot = con.towns[e.town].resources.get("grain", 0.0) \
                        if e.town in con.towns else 0.0
                    if pot <= 0:
                        gaps.append(f"farm {e.entity_id} in {e.town} with "
                                    f"zero grain potential")
        checks.append(f"food chain: grain stock "
                      f"{sum(s.grain_stock for s in self.town_state.values()):.1f}, "
                      f"food stock "
                      f"{sum(s.food_stock for s in self.town_state.values()):.1f}, "
                      f"farms {self.totals().get('fc_farms', 0):.0f}, "
                      f"closures {len(self.closures)}")
        passed = passed and not gaps
        return passed, checks, gaps
