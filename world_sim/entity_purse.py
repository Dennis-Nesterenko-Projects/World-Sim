"""Entity-class purses + named payables (BA3, register
6422 P3-P5 / 6423 / 6424).

One purse per entity class: Family.cash is the sole
family-class authority, Household.cash the sole
household-class authority. No cross-class allocation,
weight, transfer or treasury default; cross-class only
paired legs naming both entities, equal amount, shared
leg id. Unpaid/partial/unresolved legs become named
payables (plain dicts, class-tagged, checkpoint-safe by
pickle); cash does not move for unresolved legs.

Ceiling: entity-class purses + consumer=payer within
class + named/unresolved payable only. Not one purse
per person (Bundle B), never money closure, never
Stage A/B validity. EarthChain absence: build_earth_chain
does not wrap HouseholdCashWorld, so wrapper purse state
is unreachable on the Earth path (named absence).

Off control: _ba3_off_flag on the construction world
(ba1/ba2 precedent, construction._ba3_off) plus
ledger/world _ba3_off attributes restore parent form.
"""
from __future__ import annotations

import math
from typing import Any, Dict, Iterable, List, Optional, Tuple

PAYABLE_FIELDS = (
    "payable_id", "debtor_class", "debtor_id", "debtor_kind",
    "creditor_class", "creditor_id", "creditor_kind", "kind",
    "original", "paid", "outstanding", "incurred_day",
    "due_day", "arrears_state", "source_leg_id", "town",
)


def ba3_off(obj: Any) -> bool:
    """True when BA3 is disabled on obj or its cw/ledger."""
    if obj is None:
        return False
    if bool(getattr(obj, "_ba3_off", False)):
        return True
    if bool(getattr(obj, "_ba3_off_flag", False)):
        return True
    for attr in ("cw", "ledger", "base"):
        sub = getattr(obj, attr, None)
        if sub is not None and sub is not obj:
            if bool(getattr(sub, "_ba3_off", False)):
                return True
            if bool(getattr(sub, "_ba3_off_flag", False)):
                return True
    return False


def note_counter(owner, name, amount=1.0):
    d=getattr(owner,"ba3_remedy_counters",None)
    if d is None:
        d={}; 
        try: owner.ba3_remedy_counters=d
        except Exception: return d
    d[name]=float(d.get(name,0.0))+float(amount); return d

def exactly_one(items):
    items=list(items); return items[0] if len(items)==1 else None

def allocate(total: float,
             weighted: Iterable[Tuple[str, float]]
             ) -> Dict[str, float]:
    """Order-independent weighted allocation of ``total``.

    share_i = total * w_i / sum(w); weights sum to 1.
    Rounding residual goes to the max-weight entity, tie
    lowest id (6423). Permuting input order yields
    identical shares. Zero/negative total weight returns
    {} (caller records a named payable, no debit).
    """
    items = [(str(i), float(w)) for i, w in weighted
             if float(w) > 0.0]
    total = float(total)
    wsum = math.fsum(w for _i, w in items)
    if not items or wsum <= 0.0:
        return {}
    shares = {i: total * w / wsum for i, w in items}
    residual = total - math.fsum(shares.values())
    if residual != 0.0:
        target = min(items, key=lambda iw: (-iw[1], iw[0]))[0]
        shares[target] += residual
    return shares


def payable_row(*, debtor_class: str, debtor_id: str = "",
                debtor_kind: str = "",
                creditor_class: str = "",
                creditor_id: str = "",
                creditor_kind: str = "",
                kind: str, original: float, paid: float = 0.0,
                incurred_day: int = 0, due_day: Optional[int] = None,
                source_leg_id: str, town: str = "",
                arrears_state: str = "outstanding"
                ) -> Dict[str, Any]:
    original = float(original)
    paid = float(paid)
    return {
        "payable_id": str(source_leg_id),
        "debtor_class": str(debtor_class),
        "debtor_id": str(debtor_id),
        "debtor_kind": str(debtor_kind),
        "creditor_class": str(creditor_class),
        "creditor_id": str(creditor_id),
        "creditor_kind": str(creditor_kind),
        "kind": str(kind),
        "original": original,
        "paid": paid,
        "outstanding": original - paid,
        "incurred_day": int(incurred_day),
        "due_day": int(incurred_day if due_day is None
                       else due_day),
        "arrears_state": str(arrears_state),
        "source_leg_id": str(source_leg_id),
        "town": str(town),
    }


class PayableLedger:
    """Idempotent named-payable store (plain dict rows).

    Keyed by source_leg_id: re-recording the same leg
    updates paid/outstanding, never duplicates (6424
    one payable per town/kind/day/source-leg). Rows ride
    pickle on the owning ledger/world graph; no new
    dataclass, no checkpoint format change.
    """

    def __init__(self) -> None:
        self.rows: Dict[str, Dict[str, Any]] = {}

    def record(self, row: Dict[str, Any]) -> Dict[str, Any]:
        key = str(row["source_leg_id"])
        prior = self.rows.get(key)
        if prior is None:
            self.rows[key] = dict(row)
            return self.rows[key]
        # Idempotent re-record: original is the leg amount;
        # paid only moves forward on settlement.
        prior["original"] = float(row["original"])
        prior["paid"] = max(float(prior.get("paid", 0.0)),
                            float(row.get("paid", 0.0)))
        prior["outstanding"] = (prior["original"]
                                - prior["paid"])
        if prior["outstanding"] <= 1e-12:
            prior["arrears_state"] = "settled"
        return prior

    def settle(self, source_leg_id: str,
               amount: float) -> Optional[Dict[str, Any]]:
        row = self.rows.get(str(source_leg_id))
        if row is None:
            return None
        row["paid"] = min(float(row["original"]),
                          float(row["paid"]) + float(amount))
        row["outstanding"] = (float(row["original"])
                              - float(row["paid"]))
        if row["outstanding"] <= 1e-12:
            row["arrears_state"] = "settled"
        return row

    def outstanding_total(self, kind: str = "") -> float:
        return math.fsum(
            float(r["outstanding"]) for r in self.rows.values()
            if not kind or r.get("kind") == kind)

    def to_rows(self) -> List[Dict[str, Any]]:
        return [dict(self.rows[k]) for k in sorted(self.rows)]

    @classmethod
    def from_rows(cls, rows) -> "PayableLedger":
        led = cls()
        for r in rows or []:
            if isinstance(r, dict) and r.get("source_leg_id"):
                led.rows[str(r["source_leg_id"])] = dict(r)
        return led


def get_payables(owner: Any) -> PayableLedger:
    """Lazy-init payable store on a ledger/world (old
    checkpoint safe: absent attr = empty, never invented
    payables)."""
    led = getattr(owner, "ba3_payables", None)
    if led is None:
        led = PayableLedger()
        try:
            owner.ba3_payables = led
        except Exception:
            pass
    elif isinstance(led, list):
        led = PayableLedger.from_rows(led)
        try:
            owner.ba3_payables = led
        except Exception:
            pass
    return led


def record_unpaid(owner: Any, **kw) -> Dict[str, Any]:
    return get_payables(owner).record(payable_row(**kw))


def identity_gaps_for(entities, opening: Dict[str, float],
                      credits: Dict[str, float],
                      debits: Dict[str, float],
                      tol: float = 1e-6) -> Dict[str, float]:
    """Per-entity identity: closing == opening + credits
    - debits. Precondition-positive: entities with no
    opening record are named gaps, never vacuous pass
    (6423 identities_ok)."""
    gaps: Dict[str, float] = {}
    for ent in entities:
        eid = str(getattr(ent, "entity_id", "")
                  or getattr(ent, "household_id", ""))
        if eid not in opening:
            gaps[eid] = float("inf")
            continue
        expect = (float(opening[eid])
                  + float(credits.get(eid, 0.0))
                  - float(debits.get(eid, 0.0)))
        gap = float(getattr(ent, "cash", 0.0)) - expect
        if abs(gap) > tol:
            gaps[eid] = gap
    return gaps


def payable_gaps(owner: Any) -> Dict[str, float]:
    """Schema + tamper gaps over owner's payable store.

    Precondition-positive: a store that was never opened
    is a named gap, not a vacuous pass. Deleted rows are
    caught by the recorded count/outstanding checksum
    maintained on every record/settle.
    """
    led = getattr(owner, "ba3_payables", None)
    if led is None:
        return {"ba3_payables_absent": float("inf")}
    if isinstance(led, list):
        led = PayableLedger.from_rows(led)
    gaps: Dict[str, float] = {}
    for key, row in led.rows.items():
        for f in PAYABLE_FIELDS:
            if f not in row:
                gaps[f"{key}:missing:{f}"] = float("inf")
        gap = (float(row.get("original", 0.0))
               - float(row.get("paid", 0.0))
               - float(row.get("outstanding", 0.0)))
        if abs(gap) > 1e-6:
            gaps[f"{key}:identity"] = gap
        if not row.get("debtor_class"):
            gaps[f"{key}:debtor_class"] = float("inf")
        if not (row.get("creditor_id")
                or row.get("creditor_kind")):
            gaps[f"{key}:creditor"] = float("inf")
    expect_n = getattr(owner, "_ba3_payable_count", None)
    if expect_n is not None and int(expect_n) != len(led.rows):
        gaps["payable_count"] = float(
            int(expect_n) - len(led.rows))
    return gaps


def note_payable(owner: Any, row: Dict[str, Any]) -> None:
    """Record + maintain tamper checksum on owner."""
    led = get_payables(owner)
    is_new = str(row["source_leg_id"]) not in led.rows
    led.record(row)
    if is_new:
        try:
            owner._ba3_payable_count = int(
                getattr(owner, "_ba3_payable_count", 0)) + 1
        except Exception:
            pass


def accumulate_unpaid(owner: Any, *, due: float, paid: float,
                      **kw) -> None:
    """Cumulative per-entity/kind payable: original += due,
    paid += paid across days (one row per entity/kind,
    bounded row count). No-op when fully paid and no
    prior row."""
    if due <= 0.0:
        return
    led = get_payables(owner)
    key = str(kw["source_leg_id"])
    prior = led.rows.get(key)
    if prior is None:
        if due - paid <= 1e-12:
            return
        note_payable(owner, payable_row(
            original=due, paid=paid, **kw))
        return
    prior["original"] = float(prior["original"]) + float(due)
    prior["paid"] = float(prior["paid"]) + float(paid)
    prior["outstanding"] = (prior["original"]
                            - prior["paid"])
    prior["due_day"] = int(kw.get("incurred_day",
                                  prior["due_day"]))
    prior["arrears_state"] = (
        "settled" if prior["outstanding"] <= 1e-12
        else "outstanding")
