"""Supply-chain core for World-Sim.

Small, testable, and deliberately independent of the pydantic engine in
``world_sim.core`` / ``world_sim.simulation`` so it can be unit-tested in
isolation and so a run does not need the full-vault exporter.

Design rules (see run_supply_chain.py for the worked chain):

* Inventory is per node, per item, capped at capacity, and consumption
  never drives a stock negative: ``consume`` clamps at zero.
* A recipe's output is limited by the SCARCEST input, by available
  workforce versus required workforce, and by a power/water factor
  (default 1.0). There is no hand-written percentage formula for the
  chain outcome: a missing component cuts production by arithmetic,
  and that cut then propagates through inventories and transport.
* Transport links have a per-day capacity and a lead time in days.
  Goods dispatched today are in transit and arrive only after the
  lead time has elapsed.
* Company cash: a buyer pays the seller when a shipment ARRIVES
  (not when it is dispatched), a store earns revenue when it sells,
  and every company pays daily wages for the workforce groups tied
  to its facility.
* Model dispatch: production handlers run only for production kinds,
  sales runs only for stores, transport runs only for links. No model
  is run on every entity.
* History index: ``history_index`` is a dict ``entity_id -> [Change]``.
  Daily reports are built from that day's delta only; nothing scans
  a global history list per entity.

Relationship hooks (no system built on them in this milestone):
``employed_by`` ties a workforce population group to its facility.
``subgroup_of`` is the supported relationship type a future split of
a workforce group (for example a subgroup organising separately)
would use. No union system, no ethnic-community system, no voting
system and no LLM call is implemented here.
"""

from __future__ import annotations
from world_sim.households import shadow_wage

from dataclasses import dataclass, field
from typing import Dict, List, Optional

# Node kinds. Only kinds in PRODUCTION_KINDS produce; only "store" sells.
PRODUCTION_KINDS = {"raw_supplier", "producer", "packaging", "assembly"}
RELATIONSHIP_TYPES = {"employed_by", "supplies", "owns", "subgroup_of",
                      "located_in", "ships_to"}


@dataclass
class Inventory:
    """Per-node, per-item stock with per-item capacity."""

    stock: Dict[str, float] = field(default_factory=dict)
    capacity: Dict[str, float] = field(default_factory=dict)

    def get(self, item: str) -> float:
        return float(self.stock.get(item, 0.0))

    def add(self, item: str, qty: float) -> float:
        """Add stock, capped at capacity (unlimited if no capacity set)."""
        if qty <= 0:
            return 0.0
        cap = self.capacity.get(item)
        current = self.get(item)
        room = float("inf") if cap is None else max(0.0, cap - current)
        added = min(float(qty), room)
        self.stock[item] = current + added
        return added

    def consume(self, item: str, qty: float) -> float:
        """Consume stock, clamped at zero. Never returns a negative stock."""
        if qty <= 0:
            return 0.0
        current = self.get(item)
        taken = min(float(qty), current)
        self.stock[item] = current - taken
        return taken

    def snapshot(self) -> Dict[str, float]:
        return {k: float(v) for k, v in self.stock.items()}


@dataclass
class Recipe:
    """inputs: item -> qty consumed per batch. One batch makes
    ``output_qty`` units of ``output_item``."""

    inputs: Dict[str, float] = field(default_factory=dict)
    output_item: str = ""
    output_qty: float = 1.0


@dataclass
class Node:
    entity_id: str
    name: str
    kind: str  # raw_supplier | producer | packaging | assembly | distribution | store
    company_id: str
    inventory: Inventory = field(default_factory=Inventory)
    recipe: Optional[Recipe] = None
    base_capacity: float = 0.0  # batches per day at full workforce, factor 1.0
    required_workers: float = 0.0
    power_water_factor: float = 1.0
    halted: bool = False
    # Set by emergent population groups (world_sim/population_groups.py):
    # slowdown pressure (<1) and wage demand (>1). Default: no effect.
    output_multiplier: float = 1.0
    wage_multiplier: float = 1.0
    # Store-only fields.
    base_price: float = 0.0
    demand_per_day: float = 0.0
    price_reference_stock: float = 0.0  # stock at/below which price starts rising


@dataclass
class WorkforceGroup:
    entity_id: str
    name: str
    node_id: str
    workers: float
    wage_per_day: float


@dataclass
class Company:
    entity_id: str
    name: str
    cash: float = 0.0


@dataclass
class TransportLink:
    entity_id: str
    source_id: str
    dest_id: str
    item: str
    capacity_per_day: float
    lead_time_days: int
    unit_price: float
    target_stock: float  # dest stock (plus in-transit) the link tries to hold


@dataclass
class Shipment:
    link_id: str
    item: str
    qty: float
    arrival_day: int
    seller_company_id: str
    buyer_company_id: str
    unit_price: float


@dataclass
class Change:
    entity_id: str
    field: str
    old: float
    new: float
    day: int
    note: str = ""


@dataclass
class DayRecord:
    day: int
    production: Dict[str, float] = field(default_factory=dict)
    sales: Dict[str, float] = field(default_factory=dict)
    prices: Dict[str, float] = field(default_factory=dict)
    node_inventory: Dict[str, Dict[str, float]] = field(default_factory=dict)
    company_cash: Dict[str, float] = field(default_factory=dict)
    changed_entities: List[str] = field(default_factory=list)
    notes: List[str] = field(default_factory=list)


class SupplyChainWorld:
    """One supply chain. Nodes are visited in the order supplied
    (upstream first), which is the dispatch order, not a global scan."""

    def __init__(self, nodes: List[Node], companies: List[Company],
                 workforce: List[WorkforceGroup],
                 links: List[TransportLink]) -> None:
        self.nodes: Dict[str, Node] = {n.entity_id: n for n in nodes}
        self.node_order: List[str] = [n.entity_id for n in nodes]
        self.companies: Dict[str, Company] = {c.entity_id: c for c in companies}
        self.workforce: List[WorkforceGroup] = list(workforce)
        self.links: List[TransportLink] = list(links)
        self.in_transit: List[Shipment] = []
        # Per-entity history index: the performance guardrail.
        self.history_index: Dict[str, List[Change]] = {}
        self.day_records: List[DayRecord] = []
        self._day_delta: Dict[str, List[Change]] = {}

    # -- helpers ------------------------------------------------------
    def workforce_for(self, node_id: str) -> float:
        return sum(g.workers for g in self.workforce if g.node_id == node_id)

    def workforce_factor(self, node: Node) -> float:
        if node.required_workers <= 0:
            return 1.0
        return min(1.0, self.workforce_for(node.entity_id) / node.required_workers)

    def _record(self, entity_id: str, field_name: str, old: float,
                new: float, day: int, note: str = "") -> None:
        if abs(new - old) < 1e-9:
            return
        change = Change(entity_id, field_name, float(old), float(new), day, note)
        self.history_index.setdefault(entity_id, []).append(change)
        self._day_delta.setdefault(entity_id, []).append(change)

    def _set_cash(self, company_id: str, new_cash: float, day: int, note: str) -> None:
        company = self.companies[company_id]
        self._record(company_id, "cash", company.cash, new_cash, day, note)
        company.cash = float(new_cash)

    def current_day_delta(self) -> Dict[str, List[Change]]:
        """That day's changes only, grouped by entity (a slice of the
        per-entity history index). Daily reports are built from this."""
        return {k: list(v) for k, v in self._day_delta.items()}

    def in_transit_qty(self, link_id: str) -> float:
        return sum(s.qty for s in self.in_transit if s.link_id == link_id)

    # -- production ---------------------------------------------------
    def compute_production(self, node: Node) -> float:
        """Batches producible today, before any stock is consumed.

        Limited by, in order: halt, base capacity, workforce factor,
        power/water factor, scarcest input, and output headroom.
        """
        if node.halted or node.base_capacity <= 0 or node.recipe is None:
            return 0.0
        limit = (node.base_capacity * self.workforce_factor(node)
                 * node.power_water_factor * node.output_multiplier)
        for item, per_batch in node.recipe.inputs.items():
            if per_batch > 0:
                limit = min(limit, node.inventory.get(item) / per_batch)
        out_cap = node.inventory.capacity.get(node.recipe.output_item)
        if out_cap is not None and node.recipe.output_qty > 0:
            room = max(0.0, out_cap - node.inventory.get(node.recipe.output_item))
            limit = min(limit, room / node.recipe.output_qty)
        return max(0.0, limit)

    def store_price(self, node: Node) -> float:
        """Store price rises as stock falls below the reference stock.

        At or above the reference stock the price is the base price;
        at zero stock it is twice the base price, linearly in between.
        """
        if node.base_price <= 0:
            return 0.0
        ref = node.price_reference_stock or 1.0
        stock = node.inventory.get("packaged_lantern")
        scarcity = max(0.0, min(1.0, (ref - stock) / ref))
        return node.base_price * (1.0 + scarcity)

    # -- one simulated day, dispatched by kind ------------------------
    def step_day(self, day: int, halted_ids: Optional[set] = None) -> DayRecord:
        self._day_delta = {}
        record = DayRecord(day=day)
        halted_ids = halted_ids or set()
        for node in self.nodes.values():
            node.halted = node.entity_id in halted_ids
        if halted_ids:
            record.notes.append(
                "Halted today: " + ", ".join(sorted(halted_ids)))

        # 1. Arrivals (transport links only). Buyer pays seller on arrival.
        due = [s for s in self.in_transit if s.arrival_day <= day]
        self.in_transit = [s for s in self.in_transit if s.arrival_day > day]
        for shipment in due:
            dest = self.nodes[self._link(shipment.link_id).dest_id]
            old = dest.inventory.get(shipment.item)
            added = dest.inventory.add(shipment.item, shipment.qty)
            self._record(dest.entity_id, f"stock:{shipment.item}", old,
                         dest.inventory.get(shipment.item), day,
                         f"arrival via {shipment.link_id}")
            amount = added * shipment.unit_price
            if amount:
                buyer = self.companies[shipment.buyer_company_id]
                seller = self.companies[shipment.seller_company_id]
                self._set_cash(buyer.entity_id, buyer.cash - amount, day,
                               f"paid {shipment.seller_company_id} for {added:.0f} {shipment.item}")
                self._set_cash(seller.entity_id, seller.cash + amount, day,
                               f"received from {shipment.buyer_company_id} for {added:.0f} {shipment.item}")

        # 2. Production (production kinds only, upstream first).
        for node_id in self.node_order:
            node = self.nodes[node_id]
            if node.kind not in PRODUCTION_KINDS:
                continue
            batches = self.compute_production(node)
            if batches <= 0:
                record.production[node_id] = 0.0
                continue
            for item, per_batch in node.recipe.inputs.items():
                old = node.inventory.get(item)
                node.inventory.consume(item, batches * per_batch)
                self._record(node_id, f"stock:{item}", old,
                             node.inventory.get(item), day, "production input")
            out = node.recipe.output_item
            old = node.inventory.get(out)
            node.inventory.add(out, batches * node.recipe.output_qty)
            self._record(node_id, f"stock:{out}", old,
                         node.inventory.get(out), day, "production output")
            record.production[node_id] = batches * node.recipe.output_qty

        # 3. Transport dispatch (links only): ship toward the dest target.
        for link in self.links:
            source = self.nodes[link.source_id]
            dest = self.nodes[link.dest_id]
            desired = max(0.0, link.target_stock - dest.inventory.get(link.item)
                          - self.in_transit_qty(link.entity_id))
            qty = min(link.capacity_per_day, source.inventory.get(link.item), desired)
            if qty <= 0:
                continue
            old = source.inventory.get(link.item)
            source.inventory.consume(link.item, qty)
            self._record(source.entity_id, f"stock:{link.item}", old,
                         source.inventory.get(link.item), day,
                         f"dispatched via {link.entity_id}")
            self.in_transit.append(Shipment(
                link_id=link.entity_id, item=link.item, qty=qty,
                arrival_day=day + link.lead_time_days,
                seller_company_id=source.company_id,
                buyer_company_id=dest.company_id,
                unit_price=link.unit_price))

        # 4. Sales (stores only).
        for node_id in self.node_order:
            node = self.nodes[node_id]
            if node.kind != "store":
                continue
            price = self.store_price(node)
            record.prices[node_id] = price
            if price > 0 and node.demand_per_day > 0:
                qty = min(node.inventory.get("packaged_lantern"),
                          node.demand_per_day * node.base_price / price)
                if qty > 0:
                    old = node.inventory.get("packaged_lantern")
                    node.inventory.consume("packaged_lantern", qty)
                    self._record(node_id, "stock:packaged_lantern", old,
                                 node.inventory.get("packaged_lantern"), day, "retail sale")
                    company = self.companies[node.company_id]
                    self._set_cash(company.entity_id,
                                   company.cash + qty * price, day, "retail revenue")
                    record.sales[node_id] = qty

        # 5. Wages (every company with a facility workforce).
        for node_id in self.node_order:
            node = self.nodes[node_id]
            groups = [g for g in self.workforce if g.node_id == node_id]
            wage_bill = (sum(g.workers * g.wage_per_day for g in groups)
                         * node.wage_multiplier)
            if wage_bill:
                company = self.companies[node.company_id]
                self._set_cash(company.entity_id, company.cash - wage_bill,
                               day, f"wages for {node.name}")
                shadow_wage(self, getattr(node, "town", ""), "lantern_supply", getattr(company, "entity_id", ""), wage_bill, sum(g.workers for g in groups), "group_wage_table")

        record.node_inventory = {nid: n.inventory.snapshot()
                                 for nid, n in self.nodes.items()}
        record.company_cash = {cid: c.cash for cid, c in self.companies.items()}
        record.changed_entities = sorted(self._day_delta.keys())
        self.day_records.append(record)
        return record

    def _link(self, link_id: str) -> TransportLink:
        for link in self.links:
            if link.entity_id == link_id:
                return link
        raise KeyError(link_id)
