"""Household records, roster, FTE assignment, shadow settlement (H1).

H1 is inert-only (household H1 amendment synthesis 2026-12-20;
household panel synthesis 2026-12-22 dec. 1/4/6/9): household
records exist, follow the live town population / housing stock /
cohort bands, carry fractional FTE assignment and tagged shadow
rows, and a shared end-of-day settlement waterfall is computed in
shadow. Nothing here debits or credits any pre-existing cash,
delivered quantity, formation, or reader: household ``cash`` is a
shadow balance with no reader in H1 (H2 wires the movers), opening
cash is zero, cash never goes negative in the waterfall, and no
credit/floor exists. E (margin-embedded wage term) is a diagnostic
row field only, never income, in any configuration.

No generic pools: cash sits on the household entity, claims are
rows, assignment links are stored flat per town. No invented names:
ids are generated at construction from town order + index and
cached; no name field exists. Roster follows, never drives:
births/deaths/migration/stock changes rescale persons, age bands
and tenure exact with an explicit residual; fission/fusion is out
by name. Families are an overlay (panel dec. 5): households cover
the full cohort, family counts are labelled overlay counters,
never summed with household persons.

Checkpoint persistence is HELD (register 6201): lazy attributes,
no checkpoint edits; persistence needing checkpoint edits is a
STOP + panel, never a builder edit.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

# Frozen discretionary claim order (panel dec. 3): current rent,
# then arrears (all cash, no rate dial), then discretionary in
# this frozen step order. Power sits between rent and arrears only
# when a grid ruling lands it (grid out of H1 by name).
CLAIM_ORDER = ("rent", "power", "arrears", "fares", "accommodation",
               "services", "media", "telecom", "transit", "food")
TENURES = ("owner", "renter", "unhoused")
AGE_BANDS = ("children", "working", "elderly")


def shadow_wage(owner: Any, town: str, kind: str, employer_id: str,
                gross: float, fte: float = 0.0,
                rate_source: str = "", category: str = "B",
                withholding: float = 0.0,
                extra: Optional[Dict[str, Any]] = None) -> None:
    """Category-B recorder call: one tagged shadow row from the
    subtracted variable as paid, never recomputed. No-op when no
    sink is attached (standalone layers, earth chain): inertness
    is structural, the row append is the only effect."""
    sink = getattr(owner, "household_shadow_sink", None)
    if sink is None:
        return
    sink.record_shadow_wage(
        day=int(getattr(owner, "day", 0) or 0), town=str(town),
        kind=str(kind), employer_id=str(employer_id),
        gross=float(gross), withholding=float(withholding),
        fte=float(fte), rate_source=str(rate_source),
        category=str(category), extra=extra)


@dataclass
class Household:
    household_id: str
    town: str
    tenure: str  # owner | renter | unhoused
    persons: float = 0.0
    children: float = 0.0
    working: float = 0.0
    elderly: float = 0.0
    cash: float = 0.0       # shadow balance H1, no reader, >= 0
    arrears: float = 0.0    # shadow rent arrears pair total
    fte: float = 0.0        # assigned fractional FTE today
    formed_day: int = 0


@dataclass
class HouseholdRoster:
    """Day-0 roster per registry/stock town + daily follow.

    Construction: households = occupied units + unhoused, from the
    housing stock form (owner_pop / rental_pop units at
    HOUSEHOLD_SIZE persons, unhoused = population not in occupied
    units). Integer households per tenure plus one explicit
    residual household per tenure carrying fractional persons, so
    persons / age bands / tenure sum exact, never silent rounding.
    """
    households: List[Household] = field(default_factory=list)
    by_town: Dict[str, List[Household]] = field(default_factory=dict)
    residuals: Dict[str, Dict[str, float]] = field(default_factory=dict)
    overlay: Dict[str, Dict[str, float]] = field(default_factory=dict)
    assignment: Dict[str, List[Dict[str, Any]]] = field(default_factory=dict)
    unassigned_fte: Dict[str, float] = field(default_factory=dict)
    day: int = 0
    shares: Dict[str, Dict[str, float]] = field(default_factory=dict)

    @classmethod
    def build(cls, towns: Dict[str, Dict[str, Any]]) -> "HouseholdRoster":
        """towns: town -> {population, owner_pop, rental_pop,
        household_size, cohort_shares {children,working,elderly}}"""
        roster = cls()
        for ti, (town, spec) in enumerate(towns.items()):
            pop = float(spec["population"])
            size = float(spec.get("household_size", 4.0))
            shares = spec.get("cohort_shares") or {}
            persons_by_tenure = {
                "owner": float(spec.get("owner_pop", 0.0)) * size,
                "renter": float(spec.get("rental_pop", 0.0)) * size,
            }
            persons_by_tenure["unhoused"] = max(
                0.0, pop - persons_by_tenure["owner"]
                - persons_by_tenure["renter"])
            town_hh: List[Household] = []
            idx = 0
            for tenure in TENURES:
                persons = persons_by_tenure[tenure]
                if persons <= 0:
                    continue
                full = int(persons // size)
                counts = [size] * full
                residual_persons = persons - full * size
                if residual_persons > 1e-9:
                    counts.append(residual_persons)
                for p in counts:
                    hh = Household(
                        household_id=f"hh_{ti}_{idx}", town=str(town),
                        tenure=tenure, persons=float(p))
                    idx += 1
                    town_hh.append(hh)
            roster._apply_age_bands(town_hh, pop, shares)
            roster.by_town[str(town)] = town_hh
            roster.households.extend(town_hh)
            roster.shares[str(town)] = dict(shares)
            roster.residuals[str(town)] = roster._residual(
                town_hh, pop, persons_by_tenure, shares)
        return roster

    @staticmethod
    def _apply_age_bands(town_hh, pop, shares):
        # Proportional exact allocation; last household carries
        # the float residual per band so band sums are exact.
        totals = {b: pop * float(shares.get(b, 0.0)) for b in AGE_BANDS}
        if pop <= 0 or not town_hh:
            return
        # Cumulative allocation: band sums telescope exact.
        cum_persons = 0.0
        prev = {b: 0.0 for b in AGE_BANDS}
        for hh in town_hh:
            cum_persons += hh.persons
            for b in AGE_BANDS:
                upto = totals[b] * cum_persons / pop
                setattr(hh, b, upto - prev[b])
                prev[b] = upto

    @staticmethod
    def _residual(town_hh, pop, persons_by_tenure, shares):
        out = {"persons": math.fsum(h.persons for h in town_hh) - pop}
        for tenure in TENURES:
            out[f"persons_{tenure}"] = (
                math.fsum(h.persons for h in town_hh
                          if h.tenure == tenure)
                - persons_by_tenure.get(tenure, 0.0))
        for b in AGE_BANDS:
            out[b] = (math.fsum(getattr(h, b) for h in town_hh)
                      - pop * float(shares.get(b, 0.0)))
        return out

    def follow(self, town: str, population: float, owner_pop: float,
               rental_pop: float, household_size: float,
               cohort_counts: Optional[Dict[str, float]] = None,
               family_overlay: Optional[Dict[str, float]] = None
               ) -> Dict[str, float]:
        """Roster-follow one town for one day: rescale persons /
        tenure / age bands to live totals exact, marginal
        household carries each residual. Never drives the sim:
        reads live totals only, writes roster fields only.
        Family overlay counters are labelled, never summed."""
        town = str(town)
        town_hh = self.by_town.get(town)
        if not town_hh:
            return {}
        pop = float(population)
        size = float(household_size)
        target = {
            "owner": float(owner_pop) * size,
            "renter": float(rental_pop) * size,
        }
        target["unhoused"] = max(0.0, pop - target["owner"]
                                 - target["renter"])
        for tenure in TENURES:
            group = [h for h in town_hh if h.tenure == tenure]
            if not group:
                continue
            current = math.fsum(h.persons for h in group)
            if current > 0:
                scale = target[tenure] / current
                for h in group:
                    h.persons *= scale
            elif target[tenure] > 0:
                group[-1].persons = target[tenure]
            drift = target[tenure] - math.fsum(h.persons for h in group)
            group[-1].persons += drift
        if cohort_counts:
            total_cohort = math.fsum(
                float(cohort_counts.get(b, 0.0)) for b in AGE_BANDS)
            shares = ({b: float(cohort_counts.get(b, 0.0)) / total_cohort
                       for b in AGE_BANDS} if total_cohort > 0 else {})
        else:
            # No live cohort counts in this stack: construction
            # shares carried, labelled; age bands rescale with
            # population, residual still exact vs carried shares.
            shares = self.shares.get(town, {})
        if shares:
            self._apply_age_bands(town_hh, pop, shares)
        if family_overlay is not None:
            self.overlay[town] = {
                "families": float(family_overlay.get("families", 0.0)),
                "family_members": float(
                    family_overlay.get("family_members", 0.0)),
                "label": "overlay_double_count_never_summed",
            }
        residual = self._residual(town_hh, pop, target, shares)
        self.residuals[town] = residual
        return residual

    def assign_fte(self, town: str,
                   employer_rows: List[Dict[str, Any]]) -> float:
        """Assign today's employer FTE to households, capped at
        working-age persons per household, marginal rebalance:
        proportional to working persons, residual FTE (supply
        overflow, stop-7 form) recorded loud, never double-jobs.
        Returns unassigned FTE."""
        town = str(town)
        town_hh = self.by_town.get(town, [])
        total_fte = math.fsum(float(r.get("fte", 0.0))
                              for r in employer_rows)
        supply = math.fsum(h.working for h in town_hh)
        assigned = min(total_fte, supply)
        # Marginal fill in roster order, capped at working
        # persons: zero-FTE households are a counted class,
        # never smeared proportionally over every household.
        remaining = assigned
        for h in town_hh:
            take = min(h.working, remaining) if remaining > 0 else 0.0
            h.fte = take
            remaining -= take
        self.assignment[town] = [
            {"employer_id": str(r.get("employer_id", "")),
             "kind": str(r.get("kind", "")),
             "fte": float(r.get("fte", 0.0)),
             "rate_source": str(r.get("rate_source", ""))}
            for r in employer_rows]
        unassigned = total_fte - assigned
        self.unassigned_fte[town] = unassigned
        return unassigned

    def totals(self) -> Dict[str, Any]:
        out: Dict[str, Any] = {
            "households": len(self.households),
            "persons": math.fsum(h.persons for h in self.households),
            "shadow_cash": math.fsum(h.cash for h in self.households),
            "shadow_arrears": math.fsum(h.arrears
                                        for h in self.households),
            "fte_assigned": math.fsum(h.fte for h in self.households),
            "unassigned_fte": math.fsum(self.unassigned_fte.values()),
            "zero_income_households": sum(
                1 for h in self.households if h.fte <= 0),
        }
        for tenure in TENURES:
            group = [h for h in self.households if h.tenure == tenure]
            out[f"households_{tenure}"] = len(group)
            out[f"persons_{tenure}"] = math.fsum(h.persons for h in group)
        out["max_residual"] = max(
            (abs(v) for r in self.residuals.values() for v in r.values()),
            default=0.0)
        return out


def settle_waterfall(households: List[Household],
                     income: Dict[str, float],
                     claims: Dict[str, List[Dict[str, Any]]],
                     ba3_off: bool = False,
                     day: int = 0
                     ) -> List[Dict[str, Any]]:
    """End-of-day settlement waterfall, shared H1-shadow / H2-live
    form (panel dec. 3). Income credits first (wages credit after
    everything else in the day), then claims settle in frozen
    CLAIM_ORDER: current rent, arrears all-cash, discretionary.
    Prepaid-or-cut: a claim is paid min(cash, due), the unpaid
    remainder is a named row; rent shortfall adds to the arrears
    pair, arrears payment reduces it. Cash never negative, no
    credit, no backfill. Payee status re-check is the caller's
    row field ``payee_operating``: a closed payee is a named
    unpaid row, never a credit. Mutates household cash/arrears
    only; returns tagged settlement rows."""
    rows: List[Dict[str, Any]] = []
    order = {kind: i for i, kind in enumerate(CLAIM_ORDER)}
    for hh in households:
        inc = float(income.get(hh.household_id, 0.0))
        if inc and not ba3_off:
            # BA3 P3: shadow income credit abolished;
            # income recorded as stopped, never credited.
            rows.append({"household_id": hh.household_id,
                         "town": hh.town, "kind": "income",
                         "due": inc, "paid": 0.0,
                         "unpaid": inc,
                         "unpaid_reason": "shadow_income_stopped"})
            inc = 0.0
        if inc:
            hh.cash += inc
            rows.append({"household_id": hh.household_id,
                         "town": hh.town, "kind": "income",
                         "due": inc, "paid": inc, "unpaid": 0.0})
        due_claims = sorted(
            claims.get(hh.household_id, []),
            key=lambda c: order.get(str(c.get("kind", "")), 99))
        for claim in due_claims:
            kind = str(claim.get("kind", ""))
            due = float(claim.get("due", 0.0))
            if due <= 0:
                continue
            if kind == "arrears":
                due = min(due, hh.arrears)
                if due <= 0:
                    continue
            if not claim.get("payee_operating", True):
                rows.append({"household_id": hh.household_id,
                             "town": hh.town, "kind": kind,
                             "payee_id": str(claim.get("payee_id", "")),
                             "due": due, "paid": 0.0, "unpaid": due,
                             "unpaid_reason": "payee_closed"})
                if kind == "rent":
                    hh.arrears += due
                continue
            paid = min(hh.cash, due)
            hh.cash -= paid
            unpaid = due - paid
            if kind == "rent":
                hh.arrears += unpaid
            elif kind == "arrears":
                hh.arrears -= paid
            _row = {"household_id": hh.household_id,
                    "town": hh.town, "kind": kind,
                    "payee_id": str(claim.get("payee_id", "")),
                    "due": due, "paid": paid, "unpaid": unpaid}
            if not ba3_off and unpaid > 0:
                from world_sim.entity_purse import payable_row
                _row["payable"] = payable_row(
                    debtor_class="household",
                    debtor_id=hh.household_id,
                    creditor_id=str(claim.get("payee_id", "")),
                    creditor_kind=(
                        "" if claim.get("payee_id")
                        else f"{kind}_payee_unresolved"),
                    kind=kind, original=due, paid=paid,
                    incurred_day=int(day),
                    source_leg_id=(
                        f"ba3:hh:{kind}:{hh.household_id}"),
                    town=hh.town)
            rows.append(_row)
    return rows
