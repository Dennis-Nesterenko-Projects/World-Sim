"""One live spine combining FoodChainWorld and BorderCoreWorld.

Roadmap Step 0, F1 (SE-panel verdict, ruling register:635; amended
order register:685-698). The spine shares ONE TransportLegWorld
between the two layers and steps both on it in ONE step() call, in
a recorded order (leg, food, border), deterministically. Combine,
not stack: stacking (each world on its own leg) double-counts
transport.

Closing measurement (SE panel, register 998-1033): three together.
(a) A 360-day spine run reproduces cbbe6ba 12/12 exact at 1e-9.
(b) leg_steps == 360, double-counted legs == 0.
(c) Conservation identity, split tolerances: border cash mirror
<= 1e-6 absolute per day (the per-shipment identity as coded in
BorderCoreWorld.validate); food physical identity per town per
day <= 0.01 (as coded in FoodChainWorld.validate).

The spine record (SpineDayRecord, one row per stepped day) is the
F1 record, analogous to F2's PopulationIdentity record.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from world_sim.border_core import BorderCoreWorld
from world_sim.food_chain import FoodChainWorld
from world_sim.transport_leg import TransportLegWorld

BORDER_CASH_TOLERANCE = 1e-6
FOOD_IDENTITY_TOLERANCE = 0.01


@dataclass(frozen=True)
class SpineDayRecord:
    """One stepped day of the live spine.

    Cumulative food/border/leg figures are end-of-day totals;
    *_day fields are the same day's flow (cum minus previous
    day). border_cash_max is the largest per-shipment cash
    identity diff among delivered border shipments that day
    (importer paid vs received + duty + freight + storage, in
    importer currency). food_identity_max is the largest
    per-town physical identity diff that day (grain and food,
    same formulas as FoodChainWorld.validate). shared_flow_day
    is the cross-layer transfer term: leg shipped quantity
    moved that day on the shared leg.
    """

    day: int
    leg_steps: int
    food_produced_cum: float
    food_consumed_hh_cum: float
    food_consumed_inst_cum: float
    food_produced_day: float
    food_consumed_hh_day: float
    food_consumed_inst_day: float
    border_shipments: int
    border_shipments_day: int
    border_delivered_qty: float
    border_crossings: int
    leg_shipped_qty_cum: float
    shared_flow_day: float
    border_cash_max: float
    border_delivered: int
    food_identity_max: float


def _border_cash_max(border: BorderCoreWorld) -> Tuple[float, int]:
    """Largest per-shipment cash identity diff, delivered only.

    Same formula as BorderCoreWorld.validate: importer paid vs
    received (converted) + duty + freight gross (converted) +
    storage, in importer currency. Returns (max diff, count).
    """
    worst = 0.0
    delivered = 0
    for s in border.shipments.values():
        if s.status != "delivered":
            continue
        delivered += 1
        rate = s.fx_rate
        received = s.price_foreign * rate * s.delivered_qty
        freight = s.leg1_gross * rate + s.leg2_gross
        expect = received + s.duty_total + freight + s.storage_total
        worst = max(worst, abs(s.importer_paid_total - expect))
    return worst, delivered


def _food_identity_max(food: FoodChainWorld) -> float:
    """Largest per-town physical identity diff.

    Same formulas as FoodChainWorld.validate: grain identity
    (backbone towns) and food identity (backbone towns with
    distributor terms; settlements transfer-only). Returns the
    largest absolute diff across towns and both identities.
    """
    worst = 0.0
    mkt = food._market()
    for town, st in food.town_state.items():
        if town in food._backbone_towns():
            lhs = st.grain_produced_cum
            rhs = (st.grain_consumed_cum + st.grain_spoiled_cum
                   + st.grain_stock)
            worst = max(worst, abs(lhs - rhs))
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
                     + st.food_stock + d_now
                     - st.food_dist_buys_unbacked_cum)
            worst = max(worst, abs(lhs_f - rhs_f))
        else:
            lhs_f = st.food_transfer_in_cum
            rhs_f = (st.food_consumed_hh_cum + st.food_spoiled_cum
                     + st.food_stock)
            worst = max(worst, abs(lhs_f - rhs_f))
    return worst


def check_spine_day(spine: "SpineWorld", day: int) -> Tuple[SpineDayRecord, bool]:
    """Build one spine record row for a post-step day.

    Verdict: leg_steps == day (one leg step per stepped day),
    border cash mirror <= 1e-6, food identity <= 0.01. The
    verdict is per-day, never sum-level only.
    """
    food = spine.food
    border = spine.border
    leg = spine.base
    ft = food.totals()
    bt = border.totals()
    leg_shipped = float(leg.totals()["shipped_qty"])
    prev = spine._prev
    border_cash_max, border_delivered = _border_cash_max(border)
    row = SpineDayRecord(
        day=day,
        leg_steps=int(getattr(leg, "leg_steps", 0)),
        food_produced_cum=float(ft["fc_food_produced"]),
        food_consumed_hh_cum=float(ft["fc_food_consumed_hh"]),
        food_consumed_inst_cum=float(ft["fc_food_consumed_inst"]),
        food_produced_day=float(ft["fc_food_produced"]) - prev["food_produced"],
        food_consumed_hh_day=float(ft["fc_food_consumed_hh"]) - prev["food_consumed_hh"],
        food_consumed_inst_day=float(ft["fc_food_consumed_inst"]) - prev["food_consumed_inst"],
        border_shipments=int(bt["cb_shipments"]),
        border_shipments_day=int(bt["cb_shipments"]) - prev["border_shipments"],
        border_delivered_qty=float(bt["cb_delivered_qty"]),
        border_crossings=int(bt["cb_crossings"]),
        leg_shipped_qty_cum=leg_shipped,
        shared_flow_day=leg_shipped - prev["leg_shipped"],
        border_cash_max=border_cash_max,
        border_delivered=border_delivered,
        food_identity_max=_food_identity_max(food),
    )
    prev["food_produced"] = float(ft["fc_food_produced"])
    prev["food_consumed_hh"] = float(ft["fc_food_consumed_hh"])
    prev["food_consumed_inst"] = float(ft["fc_food_consumed_inst"])
    prev["border_shipments"] = int(bt["cb_shipments"])
    prev["leg_shipped"] = leg_shipped
    verdict = (
        row.leg_steps == day
        and row.border_cash_max <= BORDER_CASH_TOLERANCE
        and row.food_identity_max <= FOOD_IDENTITY_TOLERANCE
    )
    return row, verdict


def write_spine_csv(path: str | Path, rows: List[SpineDayRecord]) -> None:
    """Append spine record rows to a CSV, writing the header once."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    header = list(SpineDayRecord.__dataclass_fields__)
    new = not path.exists() or path.stat().st_size == 0
    with open(path, "a", newline="") as fh:
        w = csv.writer(fh)
        if new:
            w.writerow(header)
        for r in rows:
            w.writerow([getattr(r, h) for h in header])


def read_live(spine: "SpineWorld") -> Dict[str, Any]:
    """Read a live stepped value from the spine, never a default.

    Returns the latest stepped day's record as plain values.
    Raises ValueError before the first step: there is no live
    value to read yet, and a default would be a lie.
    """
    if not spine.records:
        raise ValueError("spine has no stepped day yet; no live value")
    r = spine.records[-1]
    return {
        "day": r.day,
        "leg_steps": r.leg_steps,
        "food_produced_day": r.food_produced_day,
        "food_consumed_hh_day": r.food_consumed_hh_day,
        "food_consumed_inst_day": r.food_consumed_inst_day,
        "border_shipments_day": r.border_shipments_day,
        "border_delivered_qty": r.border_delivered_qty,
        "border_crossings": r.border_crossings,
        "shared_flow_day": r.shared_flow_day,
        "border_cash_max": r.border_cash_max,
        "food_identity_max": r.food_identity_max,
    }


class SpineWorld:
    """FoodChainWorld + BorderCoreWorld on ONE TransportLegWorld.

    Step order, recorded: shared leg, food layer, border layer.
    The spine steps the shared base exactly once per day and
    calls both layers with step_base=False, so the leg is never
    double-stepped. Construction fails closed on a duplicated
    leg: food and border must hold the identical leg object.
    """

    def __init__(self, seed: int = 20261024, countries=None):
        self.seed = seed
        self.day = 0
        self.base = TransportLegWorld(seed=seed, countries=countries)
        self.cw = self.base.cw
        self.food = FoodChainWorld(seed=seed, base=self.base)
        self.border = BorderCoreWorld(seed=seed, countries=countries, base=self.base)
        if not (self.food.base is self.base and self.border.base is self.base):
            raise AssertionError(
                "spine layers must share the identical TransportLegWorld"
            )
        self.events: List[str] = []
        self.records: List[SpineDayRecord] = []
        self._prev: Dict[str, float] = {
            "food_produced": 0.0,
            "food_consumed_hh": 0.0,
            "food_consumed_inst": 0.0,
            "border_shipments": 0,
            "leg_shipped": 0.0,
        }

    # -- delegation (the runner and FertilityWorld use the food layer)
    def _construction(self):
        return self.food._construction()

    def _market(self):
        return self.food._market()

    @property
    def closures(self):
        return self.food.closures

    @property
    def town_state(self):
        return self.food.town_state

    # -- one day ---------------------------------------------------
    def step(self) -> None:
        self.base.step()
        self.day = self.base.day
        self.food.step(step_base=False)
        self.border.step(step_base=False)
        self.day = self.base.day
        row, _ = check_spine_day(self, self.day)
        self.records.append(row)

    def run(self, days: int) -> "SpineWorld":
        for _ in range(days):
            self.step()
        return self

    def live(self) -> Dict[str, Any]:
        """Live reader: the latest stepped day, never a default."""
        return read_live(self)

    # -- totals / validation ---------------------------------------
    def totals(self) -> Dict[str, float]:
        t: Dict[str, float] = dict(self.food.totals())
        t.update(self.border.totals())
        t["sp_day"] = float(self.day)
        t["sp_leg_steps"] = float(getattr(self.base, "leg_steps", 0))
        t["sp_shared_flow_cum"] = float(self.base.totals()["shipped_qty"])
        t["sp_shared_flow_day"] = (
            self.records[-1].shared_flow_day if self.records else 0.0
        )
        t["sp_border_cash_max"] = (
            self.records[-1].border_cash_max if self.records else 0.0
        )
        t["sp_food_identity_max"] = (
            self.records[-1].food_identity_max if self.records else 0.0
        )
        t["sp_records"] = float(len(self.records))
        return t

    def validate(self) -> Tuple[bool, List[str], List[str]]:
        checks: List[str] = []
        gaps: List[str] = []
        f_passed, f_checks, f_gaps = self.food.validate()
        b_passed, b_checks, b_gaps = self.border.validate()
        checks.extend(f"food: {c}" for c in f_checks)
        checks.extend(f"border: {c}" for c in b_checks)
        gaps.extend(f"food: {g}" for g in f_gaps)
        gaps.extend(f"border: {g}" for g in b_gaps)
        # Shared leg, stepped exactly once per day.
        leg_steps = int(getattr(self.base, "leg_steps", 0))
        if leg_steps != self.day:
            gaps.append(
                f"spine leg steps {leg_steps} != days {self.day}"
            )
        else:
            checks.append(f"spine leg stepped once per day: {leg_steps}")
        # Shared object identity (fail-closed on a duplicated leg).
        if not (self.food.base is self.base and self.border.base is self.base):
            gaps.append("spine layers do not share the identical leg")
        else:
            checks.append("spine food and border share the identical leg")
        # Shipment ids unique across food (leg) and border.
        leg_ids = [s.shipment_id for s in self.base.shipments.values()]
        border_ids = [s.shipment_id for s in self.border.shipments.values()]
        if len(set(leg_ids + border_ids)) != len(leg_ids) + len(border_ids):
            gaps.append("shipment ids collide across food and border")
        else:
            checks.append(
                f"shipment ids unique across layers: "
                f"{len(leg_ids)} leg + {len(border_ids)} border"
            )
        # Shared flow nonzero is a RUN-level property, not a
        # per-day invariant: the leg ships nothing until the first
        # contract forms (day 41 at seed 20261024, measured), so
        # validate() must not fail a young spine for zero flow.
        # The proof checks it over the full 360 days (runner
        # figures spine.shared_flow_nonzero; test_spine runs 90
        # days and asserts cum flow > 0).
        # Per-day identity maxima from the latest record.
        if self.records:
            r = self.records[-1]
            if r.border_cash_max > BORDER_CASH_TOLERANCE:
                gaps.append(
                    f"spine border cash mirror {r.border_cash_max:.6f} "
                    f"> {BORDER_CASH_TOLERANCE} on day {r.day}"
                )
            else:
                checks.append(
                    f"spine border cash mirror <= 1e-6: {r.border_cash_max:.6f}"
                )
            if r.food_identity_max > FOOD_IDENTITY_TOLERANCE:
                gaps.append(
                    f"spine food identity {r.food_identity_max:.4f} "
                    f"> {FOOD_IDENTITY_TOLERANCE} on day {r.day}"
                )
            else:
                checks.append(
                    f"spine food identity <= 0.01: {r.food_identity_max:.4f}"
                )
        return (not gaps), checks, gaps
