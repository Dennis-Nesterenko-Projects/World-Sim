"""Cash debit records (F3, roadmap Step 0).

The real household-cash pay-IN debit ledger: the missing half of
person-cash fork 13(a). One per-town per-day debit row for each of
four edges, all through the frozen interface
HouseholdCashLedger.debit (world_sim/household_cash.py:246) or
through the ledger's record methods:

- pool_to_market: pool funds a household market purchase. The row
  amount equals the market household-shadow diff for the town that
  day AND the day-record shadow_expenditure for the town that day
  (all goods, price x quantity). The pool is a ledger in v1, never
  a rationing gate: a debit may drive the pool negative. The
  negative is published as an unfunded-consumption deficit, never
  a block.
- treasury_to_fund: a named government treasury funds a fund
  pay-in (contribution or allocation). Pension takes the single
  country government, unemployment the single state government,
  welfare the town government containing the town. A welfare
  pay-in for a town with no town government (a settlement) has
  no named treasury: NO debit is invented. It is recorded as an
  unbacked pay-in on the ledger anomalies and counted separately.
- fund_to_family: a fund payment reaches the town's recipient
  families directly (Q5 ruling register 5741-5749). The row
  amount equals the fund's paid amount for the town that day,
  and the fund balance identity (before + pay-in - paid = after)
  holds within 1e-6.
- fund_to_treasury: a fund payment reaches the level-matched
  treasury where the town has no families. Same identity.
- family_to_treasury_bond (GP9-household, register 6066-6068): a
  named family pays a compulsory war bond to the declaring
  country's treasury. The row amount equals the family's cash
  fall (balance_before - balance_after); the reader recomputes
  that identity per town/kind and declare_war gates the treasury
  credit on it.
- treasury_to_mobilisation (GP-D, register 5187-5196): a named
  country treasury funds a mobilisation debit (a dyadic demand
  signal, GP12). The row amount equals the demand's
  mobilisation_cost (staff x filed GP12 rate x days). The town
  field carries the sender country identifier as a scope marker
  (mobilisation is country-level); the row is identity-checked
  generically by the reader, with no live-value branch.

CashDebitReader is an outside reader over the ledger. It is
stepped daily by HouseholdCashWorld.step, recomputes every row
against live values (market shadow, day records, fund records,
treasury balances), and publishes totals() and validate().
It never writes to the world.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional

TOLERANCE = 1e-6

EDGE_POOL_TO_MARKET = "pool_to_market"
EDGE_TREASURY_TO_FUND = "treasury_to_fund"
EDGE_FUND_TO_FAMILY = "fund_to_family"
EDGE_FUND_TO_TREASURY = "fund_to_treasury"
EDGE_TREASURY_TO_MOBILISATION = "treasury_to_mobilisation"
EDGE_POOL_TO_STORE = "pool_to_store"
EDGE_FAMILY_TO_STORE = "family_to_store"
EDGE_TREASURY_TO_DEPOT = "treasury_to_depot"
EDGE_DEPOT_TO_TREASURY = "depot_to_treasury"
# Family vehicles #7 (P-V3): named family vehicle payments.
EDGE_FAMILY_TO_MANUFACTURER = "family_to_manufacturer"
EDGE_FAMILY_TO_FUEL_FUND = "family_to_fuel_fund"
EDGE_FAMILY_TO_OPERATOR = "family_to_operator"
EDGE_FAMILY_TO_TREASURY_BOND = "family_to_treasury_bond"
# Tax incidence (6139): buyer-borne successor retail sales tax,
# family -> the transaction town's own treasuries (tier split in
# market._pay_tax_split). Its own edge/kind, never folded into
# household_store_purchases, which carries store credits only.
EDGE_FAMILY_TO_GOVERNMENT_TAX = "family_to_government_tax"

FUND_KINDS = ("welfare", "pension", "unemployment")


@dataclass
class DebitRow:
    """One per-town per-day cash debit."""

    day: int
    town: str
    kind: str  # market_spending | welfare | pension | unemployment
               # | mobilisation | store_payment | bonds_bought
               # | vehicle_purchase | vehicle_fuel | vehicle_resale
    amount: float
    payer: str  # treasury:<gov_id> | fund:<kind>:<town>
                # | family:<entity_id>
    payee: str  # market:<town> | fund:<kind>:<town>
                # | families:<town> | treasury:<gov_id>
                # | treasury:<country> | mobilisation:<country>
                # | store:<facility>
    balance_before: float
    balance_after: float
    source_counterpart: str
    identity_gap: float
    edge: str
    good: str = ""  # successor retail good; "" = food/legacy

    def to_dict(self) -> Dict:
        return {
            "day": int(self.day),
            "town": str(self.town),
            "kind": str(self.kind),
            "amount": float(self.amount),
            "payer": str(self.payer),
            "payee": str(self.payee),
            "balance_before": float(self.balance_before),
            "balance_after": float(self.balance_after),
            "source_counterpart": str(self.source_counterpart),
            "identity_gap": float(self.identity_gap),
            "edge": str(self.edge),
            "good": str(getattr(self, "good", "") or ""),
        }

    @classmethod
    def from_dict(cls, d: Dict) -> "DebitRow":
        return cls(
            day=int(d["day"]),
            town=str(d["town"]),
            kind=str(d["kind"]),
            amount=float(d["amount"]),
            payer=str(d["payer"]),
            payee=str(d["payee"]),
            balance_before=float(d["balance_before"]),
            balance_after=float(d["balance_after"]),
            source_counterpart=str(d["source_counterpart"]),
            identity_gap=float(d["identity_gap"]),
            edge=str(d["edge"]),
            good=str(d.get("good", "") or ""),
        )


def fund_cumulative(safety_net):
    """Cumulative per-town fund pay-in and paid, by kind.

    Reads the live fund records only: pension and unemployment
    keep per-town cumulative breakdowns on their single funds;
    welfare funds are one Fund per town. Returns
    (payin, paid) as {kind: {town: float}}.
    """
    payin = {k: {} for k in FUND_KINDS}
    paid = {k: {} for k in FUND_KINDS}
    if safety_net is None:
        return payin, paid
    for town in safety_net.places():
        payin["pension"][town] = float(
            safety_net.pension_fund.contrib_by_town.get(town, 0.0))
        paid["pension"][town] = float(
            safety_net.pension_fund.payments_by_town.get(town, 0.0))
        payin["unemployment"][town] = float(
            safety_net.unemployment_fund.contrib_by_town.get(town, 0.0))
        paid["unemployment"][town] = float(
            safety_net.unemployment_fund.payments_by_town.get(town, 0.0))
        fund = safety_net.welfare_funds.get(town)
        if fund is not None:
            payin["welfare"][town] = float(fund.allocations_total)
            paid["welfare"][town] = float(fund.payments_total)
        else:
            payin["welfare"][town] = 0.0
            paid["welfare"][town] = 0.0
    return payin, paid


class TreasuryDebitor:
    """Debits a named government treasury for a fund pay-in.

    Resolution is by level and town membership only, never by
    hardcoded name. Pension takes the single country government,
    unemployment the single state government, welfare the town
    government containing the town. When no government matches
    (a settlement has no town government), no debit is invented:
    the pay-in is recorded as unbacked on the ledger anomalies
    and counted in unassigned_total.
    """

    def __init__(self, governments_world, ledger):
        self.governments = governments_world
        self.ledger = ledger
        self.unassigned: List[Dict] = []
        self.unassigned_total: float = 0.0

    def _single_level(self, level: str):
        matches = [g for g in self.governments.governments.values()
                   if g.level == level]
        if len(matches) == 1:
            return matches[0]
        self.ledger.anomalies.append(
            {"type": "treasury_ambiguous",
             "level": level, "matches": len(matches)})
        return None

    def _town_government(self, town: str):
        matches = [g for g in self.governments.governments.values()
                   if g.level == "town" and town in g.towns]
        if len(matches) == 1:
            return matches[0]
        return None

    def government_for(self, kind: str, town: str):
        """The named government funding this pay-in, or None."""
        if kind == "pension":
            return self._single_level("country")
        if kind == "unemployment":
            return self._single_level("state")
        if kind == "welfare":
            return self._town_government(town)
        if kind in ("depot_repair", "depot_maint"):
            return self._town_government(town)
        return None

    def debit(self, day: int, kind: str, town: str, amount: float):
        """Debit the named treasury; return the gov id or None.

        Zero pay-ins move no cash and record no row. A pay-in
        with no named treasury records an anomaly and returns
        None without touching any treasury.
        """
        if amount == 0.0:
            return None
        gov = self.government_for(kind, town)
        if gov is None:
            self.unassigned.append(
                {"day": int(day), "kind": kind, "town": str(town),
                 "amount": float(amount)})
            self.unassigned_total += float(amount)
            self.ledger.anomalies.append(
                {"type": "treasury_unassigned",
                 "day": int(day), "kind": kind, "town": str(town),
                 "amount": float(amount)})
            return None
        before = float(gov.treasury)
        gov.add_spending(amount)
        after = float(gov.treasury)
        self.ledger.record_treasury_debit(
            day=day, town=town, kind=kind, amount=amount,
            gov_id=gov.entity_id, gov_name=gov.name,
            treasury_before=before, treasury_after=after)
        return gov.entity_id

    def debit_depot(self, day: int, kind: str, town: str, amount: float,
                    facility_id: str):
        """Debit the town treasury for a depot repair/maint charge.

        Machinery depot lane (pool programme #5, dispatch panel
        register 5622-5630): the depot owns orphaned machines;
        the town government pays their maintenance and breakdown
        repair from its treasury. Mirrors debit(): zero charges
        move no cash and record no row; a charge with no town
        government records an anomaly and returns None without
        touching any treasury. Returns the gov id or None.
        """
        if amount == 0.0:
            return None
        gov = self.government_for(kind, town)
        if gov is None:
            self.unassigned.append(
                {"day": int(day), "kind": kind, "town": str(town),
                 "amount": float(amount)})
            self.unassigned_total += float(amount)
            self.ledger.anomalies.append(
                {"type": "treasury_unassigned",
                 "day": int(day), "kind": kind, "town": str(town),
                 "amount": float(amount)})
            return None
        before = float(gov.treasury)
        gov.add_spending(amount)
        after = float(gov.treasury)
        self.ledger.record_depot_debit(
            day=day, town=town, kind=kind, amount=amount,
            gov_id=gov.entity_id, gov_name=gov.name,
            treasury_before=before, treasury_after=after,
            facility_id=facility_id)
        return gov.entity_id


class CashDebitReader:
    """Outside reader over the F3 debit ledger.

    Stepped daily by HouseholdCashWorld.step. Recomputes every
    row against live values and publishes totals() / validate().
    Never writes to the world.
    """

    def __init__(self, ledger, market, safety_net, governments,
                 machinery=None):
        self.ledger = ledger
        self.market = market
        self.safety_net = safety_net
        self.governments = governments
        self.machinery = machinery
        self.day = 0
        self.last_shadow: Dict[str, float] = {}
        self.last_store_purchases: Dict[str, float] = {}
        self.last_pool_in: Dict[str, Dict[str, float]] = {}
        self.last_fund_payin: Dict[str, Dict[str, float]] = {}
        self.last_fund_paid: Dict[str, Dict[str, float]] = {}
        self.last_depot: Dict[str, Dict[str, float]] = {}
        self.maxima = {
            "pool_to_market_vs_shadow": 0.0,
            "pool_to_market_vs_day_record": 0.0,
            "pool_to_store_vs_store_sales": 0.0,
            "family_to_store_vs_store_sales": 0.0,
            "treasury_vs_payin": 0.0,
            "fund_vs_family": 0.0,
            "fund_vs_treasury": 0.0,
            "fund_identity": 0.0,
            "row_identity": 0.0,
            "treasury_to_depot_vs_live": 0.0,
            "treasury_to_depot_resale_vs_live": 0.0,
            "depot_to_treasury_vs_live": 0.0,
            "family_to_treasury_bond_vs_live": 0.0,
            "family_to_government_tax_vs_retail_tax": 0.0,
        }
        self.totals_all = {
            "rows": 0,
            "rows_by_edge": {},
            "amount_by_edge": {},
            "amount_by_kind": {},
            "payin_unbacked": 0.0,
            "payin_unbacked_rows": 0,
            "days_read": 0,
        }
        # Days where the debit differs from the day-record shadow.
        # A closure sale to households adds shadow after the day
        # record is written (market.py:1972-1988 updates
        # filled_backlog/sold_from_stock but not
        # shadow_expenditure), so such days diverge by exactly
        # the closure-sale shadow. The contract leg is the shadow
        # diff; the day record is the cross-check. Divergent days
        # must be distributor closure days, never other days.
        self.day_record_divergent: List[Dict] = []
        self.gaps: List[str] = []
        self.anomalies: List[str] = []
        # Unbacked pay-ins are NOT gaps: a settlement fund pay-in
        # has no town treasury by construction, so no debit can
        # exist for it. The ledger is correct; the world simply
        # has no named treasury for that pay-in. Recorded here
        # (and in totals) as a known coverage anomaly, never in
        # ok and never in the world's validate(). The (b2)
        # contract figure is the payin_unbacked total, reported
        # separately for the panel to rule on.

    # -- live reads ------------------------------------------------

    def _shadow_now(self) -> Dict[str, float]:
        if self.market is None:
            return {}
        return {str(k): float(v) for k, v in
                self.market.household_shadow_by_town().items()}

    def _day_record_shadow(self, day: int) -> Dict[str, float]:
        """Day-record shadow_expenditure per town, all goods.

        The market cumulative shadow is keyed by town only, so
        the sum runs over every good. Food-only understates it
        (grain household sales carry shadow before food
        production starts, day 86). All-goods matches the
        cumulative diff to ~1e-12 (probe, days 34-45).
        """
        out: Dict[str, float] = {}
        if self.market is None:
            return out
        for r in getattr(self.market, "day_records", []) or []:
            if r.day == day:
                out[str(r.town)] = out.get(str(r.town), 0.0) + float(
                    getattr(r, "shadow_expenditure", 0.0))
        return out

    def _pool_in_today(self):
        # T3: no pools exist, so no pool inflows exist; returns {}
        # always. Retained for future readers; the fund_vs_pool
        # branch that consumed it is deleted (Q5 ruling).
        out = {}
        for town, pool in sorted(getattr(self.ledger, "pools", {}).items()):
            prev = self.last_pool_in.get(town, {})
            cur = {k: float(v) for k, v in pool.inflows.items()}
            out[town] = {k: float(cur.get(k, 0.0)) - float(prev.get(k, 0.0))
                         for k in set(prev) | set(cur)}
            self.last_pool_in[town] = cur
        return out

    def _depot_flow_today(self) -> Dict[str, Dict[str, float]]:
        """Today's depot flow diffs per town, from the machinery
        world's cumulative per-town depot-flow counters
        (repair/maint paid, resale received, scrap credited).
        Empty when no machinery world is attached: the depot
        live-value leg is then excluded from validate() (see
        below). The depot ledger is only ever written by
        MachineryWorld, which always attaches itself, so a depot
        row with no machinery world cannot arise in either
        chain."""
        if self.machinery is None:
            return {}
        cur = {str(t): {str(k): float(v) for k, v in kinds.items()}
               for t, kinds in
               getattr(self.machinery, "depot_flow_cum", {}).items()}
        out = {}
        for town in set(cur) | set(self.last_depot):
            kinds = set(cur.get(town, {})) | set(self.last_depot.get(town, {}))
            out[town] = {
                k: float(cur.get(town, {}).get(k, 0.0))
                - float(self.last_depot.get(town, {}).get(k, 0.0))
                for k in kinds}
        self.last_depot = cur
        return out

    def _store_purchases_now(self) -> Dict[str, float]:
        """Cumulative household store purchases per town (FT
        lane C2): the market's published retail amounts for the
        food the stores bought for households. The pool
        reimburses the store at retail via pool_to_store."""
        if self.market is None:
            return {}
        hsp = getattr(self.market,
                      "household_store_purchases_by_town", None)
        if hsp is None:
            return {}
        return {str(k): float(v) for k, v in hsp.items()}

    def step(self, day: int) -> None:
        """Read one day's rows and check them against live values."""
        self.day = int(day)
        self.totals_all["days_read"] += 1
        rows = [r for r in (getattr(self.ledger, "debit_rows", None) or [])
                if int(r.get("day", -1)) == int(day)]
        shadow_now = self._shadow_now()
        shadow_diff = {t: float(shadow_now.get(t, 0.0))
                       - float(self.last_shadow.get(t, 0.0))
                       for t in set(shadow_now) | set(self.last_shadow)}
        self.last_shadow = shadow_now
        store_now = self._store_purchases_now()
        store_diff = {t: float(store_now.get(t, 0.0))
                      - float(self.last_store_purchases.get(t, 0.0))
                      for t in set(store_now) | set(self.last_store_purchases)}
        self.last_store_purchases = store_now
        day_record = self._day_record_shadow(int(day))
        pool_in_today = self._pool_in_today()
        payin_cum, paid_cum = fund_cumulative(self.safety_net)
        payin_today = {}
        paid_today = {}
        for kind in FUND_KINDS:
            payin_today[kind] = {
                t: float(payin_cum[kind].get(t, 0.0))
                - float(self.last_fund_payin.get(kind, {}).get(t, 0.0))
                for t in set(payin_cum[kind])
                | set(self.last_fund_payin.get(kind, {}))}
            paid_today[kind] = {
                t: float(paid_cum[kind].get(t, 0.0))
                - float(self.last_fund_paid.get(kind, {}).get(t, 0.0))
                for t in set(paid_cum[kind])
                | set(self.last_fund_paid.get(kind, {}))}
        self.last_fund_payin = payin_cum
        self.last_fund_paid = paid_cum
        depot_today = self._depot_flow_today()

        # Per-row counting and row-identity checks.
        agg: Dict = {}
        for row in rows:
            edge = row.get("edge")
            amount = float(row.get("amount", 0.0))
            town = str(row.get("town"))
            kind = str(row.get("kind"))
            self.totals_all["rows"] += 1
            self.totals_all["rows_by_edge"][edge] = (
                self.totals_all["rows_by_edge"].get(edge, 0) + 1)
            self.totals_all["amount_by_edge"][edge] = (
                self.totals_all["amount_by_edge"].get(edge, 0.0) + amount)
            self.totals_all["amount_by_kind"][kind] = (
                self.totals_all["amount_by_kind"].get(kind, 0.0) + amount)
            gap = abs(float(row.get("identity_gap", 0.0)))
            self.maxima["row_identity"] = max(
                self.maxima["row_identity"], gap)
            if gap > TOLERANCE:
                self.gaps.append(
                    f"day {day} {edge} {town} {kind}: row identity "
                    f"gap {gap:.3e}")
            key = (edge, town, kind)
            agg[key] = agg.get(key, 0.0) + amount
            if edge in (EDGE_FUND_TO_FAMILY, EDGE_FUND_TO_TREASURY):
                payin = payin_today.get(kind, {}).get(town, 0.0)
                before = float(row.get("balance_before", 0.0))
                after = float(row.get("balance_after", 0.0))
                d2 = abs(before + payin - amount - after)
                self.maxima["fund_identity"] = max(
                    self.maxima["fund_identity"], d2)
                if d2 > TOLERANCE:
                    self.gaps.append(
                        f"day {day} {edge} {town} {kind}: fund "
                        f"identity gap {d2:.3e}")

        # GP9 bond live value: summed family cash fall per
        # (town, kind) from the rows' own before/after balances.
        bond_live: Dict = {}
        for row in rows:
            if row.get("edge") == EDGE_FAMILY_TO_TREASURY_BOND:
                bkey = (str(row.get("town")), str(row.get("kind")))
                bond_live[bkey] = bond_live.get(bkey, 0.0) + (
                    float(row.get("balance_before", 0.0))
                    - float(row.get("balance_after", 0.0)))

        # Aggregate checks: the SUMMED rows per (edge, town, kind)
        # must equal the live value. Summing catches a duplicated
        # leg, which a per-row check cannot (each copy equals the
        # live value on its own). Settling check 7.
        for (edge, town, kind), amount in sorted(agg.items()):
            if edge == EDGE_POOL_TO_MARKET:
                want = shadow_diff.get(town, 0.0)
                d = abs(amount - want)
                self.maxima["pool_to_market_vs_shadow"] = max(
                    self.maxima["pool_to_market_vs_shadow"], d)
                if d > TOLERANCE:
                    self.gaps.append(
                        f"day {day} pool_to_market {town}: debit "
                        f"{amount:.2f} != shadow diff {want:.2f}")
                want_rec = day_record.get(town, 0.0)
                d2 = abs(amount - want_rec)
                self.maxima["pool_to_market_vs_day_record"] = max(
                    self.maxima["pool_to_market_vs_day_record"], d2)
                if d2 > TOLERANCE:
                    self.day_record_divergent.append(
                        {"day": int(day), "town": town,
                         "debit": float(amount),
                         "day_record": float(want_rec),
                         "diff": float(d2)})
                    self.gaps.append(
                        f"day {day} pool_to_market {town}: debit "
                        f"{amount:.2f} != day-record shadow "
                        f"{want_rec:.2f} (closure-sale shadow?)")
            elif edge == EDGE_TREASURY_TO_FUND:
                want = payin_today.get(kind, {}).get(town, 0.0)
                d = abs(amount - want)
                self.maxima["treasury_vs_payin"] = max(
                    self.maxima["treasury_vs_payin"], d)
                if d > TOLERANCE:
                    self.gaps.append(
                        f"day {day} treasury_to_fund {town} {kind}: "
                        f"debit {amount:.2f} != fund pay-in "
                        f"{want:.2f}")
            elif edge == EDGE_FUND_TO_FAMILY:
                want = paid_today.get(kind, {}).get(town, 0.0)
                d = abs(amount - want)
                self.maxima["fund_vs_family"] = max(
                    self.maxima["fund_vs_family"], d)
                if d > TOLERANCE:
                    self.gaps.append(
                        f"day {day} fund_to_family {town} {kind}: "
                        f"credited {amount:.2f} != fund paid "
                        f"{want:.2f}")
            elif edge == EDGE_FUND_TO_TREASURY:
                want = paid_today.get(kind, {}).get(town, 0.0)
                d = abs(amount - want)
                self.maxima["fund_vs_treasury"] = max(
                    self.maxima["fund_vs_treasury"], d)
                if d > TOLERANCE:
                    self.gaps.append(
                        f"day {day} fund_to_treasury {town} {kind}: "
                        f"credited {amount:.2f} != fund paid "
                        f"{want:.2f}")
            elif edge == EDGE_POOL_TO_STORE:
                want = store_diff.get(town, 0.0)
                d = abs(amount - want)
                self.maxima["pool_to_store_vs_store_sales"] = max(
                    self.maxima["pool_to_store_vs_store_sales"], d)
                if d > TOLERANCE:
                    self.gaps.append(
                        f"day {day} pool_to_store {town}: debit "
                        f"{amount:.2f} != store sales diff {want:.2f}")
            elif edge == EDGE_FAMILY_TO_STORE:
                # Published diff minus that day's unfunded food
                # store payment (recorded by the wrapper when the
                # town's families cannot cover it): retail is
                # always funded by construction, food is
                # all-or-event, and a retail row in an unfunded
                # food town-day must not fake a reader gap.
                _unf = getattr(self.ledger,
                               "_store_unfunded_by_day_town", {}) or {}
                # H3: food base is household-paid, not family;
                # family rows reconcile retail only.
                _fb = getattr(self.ledger,
                              "_h3_food_base_by_day_town", {}) or {}
                want = (store_diff.get(town, 0.0)
                        - float(_unf.get((int(day), town), 0.0))
                        - float(_fb.get((int(day), town), 0.0)))
                d = abs(amount - want)
                self.maxima["family_to_store_vs_store_sales"] = max(
                    self.maxima["family_to_store_vs_store_sales"], d)
                if d > TOLERANCE:
                    self.gaps.append(
                        f"day {day} family_to_store {town}: debit "
                        f"{amount:.2f} != store sales diff {want:.2f}")
            elif edge == EDGE_TREASURY_TO_DEPOT:
                # Repair/maint rows and resale rows share the edge
                # name but have distinct payers/kinds: sum them
                # SEPARATELY by row kind against the live flow.
                if self.machinery is None:
                    continue
                if kind in ("depot_repair", "depot_maint"):
                    want = depot_today.get(town, {}).get(kind, 0.0)
                    d = abs(amount - want)
                    self.maxima["treasury_to_depot_vs_live"] = max(
                        self.maxima["treasury_to_depot_vs_live"], d)
                    if d > TOLERANCE:
                        self.gaps.append(
                            f"day {day} treasury_to_depot {town} "
                            f"{kind}: debit {amount:.2f} != live "
                            f"{want:.2f}")
                elif kind == "depot_resale":
                    want = depot_today.get(town, {}).get("depot_resale", 0.0)
                    d = abs(amount - want)
                    self.maxima["treasury_to_depot_resale_vs_live"] = max(
                        self.maxima["treasury_to_depot_resale_vs_live"], d)
                    if d > TOLERANCE:
                        self.gaps.append(
                            f"day {day} treasury_to_depot {town} "
                            f"depot_resale: receipt {amount:.2f} != "
                            f"live {want:.2f}")
            elif edge == EDGE_FAMILY_TO_TREASURY_BOND:
                want = bond_live.get((town, kind), 0.0)
                d = abs(amount - want)
                self.maxima["family_to_treasury_bond_vs_live"] = max(
                    self.maxima["family_to_treasury_bond_vs_live"], d)
                if d > TOLERANCE:
                    self.gaps.append(
                        f"day {day} family_to_treasury_bond {town} "
                        f"{kind}: debit {amount:.2f} != family cash "
                        f"fall {want:.2f}")
            elif edge == EDGE_FAMILY_TO_GOVERNMENT_TAX:
                # Summed tax rows per town-day against the
                # market's own retail rows for that town-day
                # (6139). Purchases stay store-credit only, so
                # this edge is the only place the family tax
                # debit reconciles; dropping the term, folding
                # tax into purchases, or crediting the store
                # each break one of the two branches.
                want = (sum(
                    float(r.get("tax", 0.0))
                    for r in (getattr(self.market, "successor_sales",
                                      None) or [])
                    if r.get("link") == "store_to_household"
                    and int(r.get("day", -1)) == int(day)
                    and str(r.get("town")) == town)
                    # Food paid leg: final food tax rows join the
                    # same edge (retail_sales_tax, good=food).
                    + sum(float(r.get("tax", 0.0))
                          for r in (getattr(
                              self.market, "food_final_tax_rows",
                              None) or [])
                          if int(r.get("day", -1)) == int(day)
                          and str(r.get("town")) == town)) \
                    if self.market is not None else 0.0
                d = abs(amount - want)
                self.maxima[
                    "family_to_government_tax_vs_retail_tax"] = max(
                        self.maxima.get(
                            "family_to_government_tax_vs_retail_tax",
                            0.0), d)
                if d > TOLERANCE:
                    self.gaps.append(
                        f"day {day} family_to_government_tax "
                        f"{town}: debit {amount:.2f} != retail "
                        f"tax rows {want:.2f}")
            elif edge == EDGE_DEPOT_TO_TREASURY:
                if self.machinery is None:
                    continue
                want = depot_today.get(town, {}).get("depot_scrap_credit", 0.0)
                d = abs(amount - want)
                self.maxima["depot_to_treasury_vs_live"] = max(
                    self.maxima["depot_to_treasury_vs_live"], d)
                if d > TOLERANCE:
                    self.gaps.append(
                        f"day {day} depot_to_treasury {town}: credit "
                        f"{amount:.2f} != live {want:.2f}")

        # Unbacked pay-ins: a fund pay-in today with no matching
        # treasury_to_fund row for the same town-day-kind.
        rowed = {(str(r.get("town")), str(r.get("kind")))
                 for r in rows if r.get("edge") == EDGE_TREASURY_TO_FUND}
        for kind in FUND_KINDS:
            for town, payin in payin_today.get(kind, {}).items():
                if payin > 0.0 and (town, kind) not in rowed:
                    self.totals_all["payin_unbacked"] += float(payin)
                    self.totals_all["payin_unbacked_rows"] += 1
                    self.anomalies.append(
                        f"day {day} {kind} {town}: pay-in "
                        f"{payin:.2f} has no named treasury debit")

    def totals(self) -> Dict:
        return {
            "days_read": self.totals_all["days_read"],
            "rows": self.totals_all["rows"],
            "rows_by_edge": dict(self.totals_all["rows_by_edge"]),
            "amount_by_edge": dict(self.totals_all["amount_by_edge"]),
            "amount_by_kind": dict(self.totals_all["amount_by_kind"]),
            "payin_unbacked": self.totals_all["payin_unbacked"],
            "payin_unbacked_rows": self.totals_all["payin_unbacked_rows"],
            "day_record_divergent_days": sorted(
                {d["day"] for d in self.day_record_divergent}),
            "day_record_divergent_count": len(self.day_record_divergent),
            "maxima": dict(self.maxima),
            "gaps": len(self.gaps),
            "anomalies": len(self.anomalies),
        }

    def validate(self):
        """(ok, checks, gaps): contract maxima within 1e-6.

        The day-record maximum is a cross-check, not a contract
        leg: a distributor closure sale adds shadow after the day
        record is written, so it diverges on closure days. It is
        reported in totals(), never in ok.

        The depot live-value maxima (treasury_to_depot_vs_live,
        treasury_to_depot_resale_vs_live, depot_to_treasury_vs_live)
        are contract legs only when a machinery world is attached
        (machinery is not None): without it the live depot flow
        cannot be recomputed. They are reported in totals(),
        excluded from ok when no machinery world is attached.
        MachineryWorld always attaches itself, so the legs are
        live there.

        The unbacked settlement-welfare pay-ins are NOT in ok:
        they are a known coverage anomaly (no town treasury
        exists for a settlement), recorded in anomalies and in
        the payin_unbacked total for the panel to rule on.
        A world whose only reader findings are unbacked
        pay-ins validates True; its ledger identities hold.
        """
        checks = dict(self.maxima)
        checks["payin_unbacked"] = self.totals_all["payin_unbacked"]
        contract = {k: v for k, v in self.maxima.items()
                    if k != "pool_to_market_vs_day_record"
                    and not (self.machinery is None
                             and k in ("treasury_to_depot_vs_live",
                                       "treasury_to_depot_resale_vs_live",
                                       "depot_to_treasury_vs_live"))}
        ok = all(v <= TOLERANCE for v in contract.values())
        return ok, checks, list(self.gaps)
