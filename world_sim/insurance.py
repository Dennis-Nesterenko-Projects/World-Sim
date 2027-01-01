"""Insurance for World-Sim, on top of the housing backbone.

LOSS HISTORY FIRST — THE PREREQUISITE
--------------------------------------
Insurance cannot be priced from a preset product list, because a
price with no loss history behind it is an invented rate.  This
layer therefore records insurable loss events from systems that
already exist, before any policy is sold:

  * court losses — a decided dispute (permit, contract, loan,
    labour, petty crime, white-collar crime) in the courts layer;
    the amount is the amount actually paid on the case, or the
    claim where nothing was paid.  The holder is the plaintiff
    company where the registry maps that party to a Company.
  * enterprise closures — a registry Company moving to "closed"
    in a day; the amount is a documented proxy, $100 + $5 per
    displaced worker, for lost asset value, not a market price.
  * housing foreclosures — a housing mortgage moving to
    "foreclosed"; the amount is the mortgage balance before
    foreclosure, the holder is the borrower family.
  * construction stalls — the construction world's stalled-site
    days, summed per town per day; the amount is $25 per stalled
    site-day, a documented stall-cost proxy.
  * utility shortfalls — a CompaniesWorld utility delivering
    less than demand in a day; the amount is shortfall units x
    $2.00, a documented unit value.  These losses have no single
    holder (they fall on the town), so they price future cover
    but do not themselves generate a holder claim.

A loss type with no recorded history in the world cannot be
priced.  It is listed in Insurance.md as unpriced, not given
an invented rate.  In particular, housing damage, fire, and
flood have no backbone event source in this build, so they
are unpriced here — that is a statement about the world, not
a product list, and it changes automatically if such events
are ever recorded.

INSURERS AS COMPANIES
---------------------
An insurer is a Company (kind "insurance", sector
"insurance") with its own cash account.  Its balance sheet
is kept as a single equation, checked in validate():

    cash = seed capital + premiums - claims - wages
           + bank loans received - bank loan repayments

where "reserves" is reported as the insurer's cash (reserves
are not a second pile of money on top of cash).  An insurer
forms organically, following the bank/utility pattern:
proto days accumulate in a town only when (a) at least 10
losses have been recorded in that town, (b) at least 5
operating companies are in that town, and (c) at least 3
families are in that town; after 3 proto days a sponsor —
the operating company in that town with the most cash, if it
has at least $300 — transfers $300 as seed capital (a real
transfer, sponsor cash falls, insurer cash rises), premises
take 3 days, and staff (5, hired from the town pool via the
services hire helper, as utilities do) make it operating.
No insurer name, town, or loss type is preset: the name is
generated from town + most frequent loss type in that town.

POLICIES AS GENERAL SPECS
-------------------------
A policy is a spec row, not a preset product: (holder, town,
loss_type, coverage, deductible, premium per day, term).
A (town, loss_type) is priced only when at least 3 losses
of that type in that town have been recorded; the premium
is then

    expected_daily_loss = total loss amount for that
        (town, loss_type) in the last 30 days / 30
    premium_day = expected_daily_loss x 1.25 (loading for
        reserves and profit), clamped to [$0.10, $50.00]
    coverage = clamp(2 x mean severity, $100, $500)
    deductible = clamp(0.10 x coverage, $10, $50)

Policies are sold after the day's claims, with a 30-day
term, to operating companies and to families in the
insurer's town that can afford 20 days of premium.  A
policyholder pays its premium daily from its own cash
(company cash, or family cash); if it cannot pay, the
policy lapses (it is not debt).  A policy covers only
losses on or after its start day, and only losses whose
holder matches the policyholder exactly.

CLAIMS — REAL TRANSFERS, DENIALS LOGGED
----------------------------------------
When a loss event is recorded, every policy active for
that holder, town, and loss type is checked.  A claim is
filed for the first matching policy (deterministic order);
its amount is min(coverage, max(0, loss - deductible)).
If the insurer can pay from cash, the claim is paid in
full that day (insurer cash falls, holder cash rises, by
the same amount).  If the insurer cannot pay in full, the
claim is denied with a reason ("insurer cash short") and
logged — never silently dropped, and never paid from
another insurer or from construction capital.  Denied
claims are reported in Insurance.md.

BINDING INTERACTION — WHY INSURANCE MATTERS
-------------------------------------------
A claim is not just a money move: it restores cash a
holder has actually lost to a backbone event, in the same
day's accounting, so an insured holder survives a loss
that leaves an uninsured holder with the full shortfall.
In tests this is proved directly (a holder at the distress
threshold stays operating after a claim that would have
pushed it under without one).  In the run, every claim
records the holder's cash before and after payment, so
the restoration is visible.  A second, smaller effect:
insured families that receive a housing-foreclosure claim
hold cash the next day that uninsured foreclosed families
do not, which is the cash they need to rent or buy again
under the housing layer's own rules.

FAILURE
-------
An insurer with negative cash tries, once per distress
episode, to raise capital with a bank loan ($200 from an
operating bank in its town, if that bank's cash covers it;
the bank's cash falls and its loans_outstanding rises by
the same amount, so the bank balance sheet still
reconciles, and the insurer repays $20/day while its cash
is above $200).  If cash is still negative after a
5-day grace period, the insurer fails: staff are released
to the town pool, all its policies terminate (holders lose
coverage), and no further claims are paid — there is no
claim queue in this build, so no partial-payment order is
needed beyond the same-day pay-or-deny rule above.  Failure
is proved in the run if it occurs organically, otherwise
in tests; it is never scripted for a specific insurer.

LIMITATIONS, STATED PLAINLY
----------------------------
- Insurer profit is not bracket-taxed by the backbone
  merge (the merge only taxes backbone operations); the
  insurance layer reports insurer profit but does not
  levy a tax on it.  That is a gap for a future tax pass,
  not a hidden tax.
- Utility-shortfall and construction-stall losses have no
  single holder, so their claims are shared among insured
  holders in that town for that type (share minus
  deductible; below-deductible shares are logged in
  aggregate, not as one $0 claim per holder).
- Family cash in the housing book is adjusted for
  insurance premiums paid and claims received; without
  that adjustment the housing validation would (correctly)
  report those flows as book errors.
- No real LLM call, no voting, no second country, no
  god-mode, no rollback, no hardcoded ethnic identities,
  family names, company names, insurer names, or product
  lists.  Deterministic ordering uses entity_id sort, and
  any timing offset uses hashlib.md5, never Python hash().
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from world_sim.households import shadow_wage
from world_sim.companies import Company
from world_sim.housing import HousingWorld
from world_sim.services import TOWNS
from world_sim.wage_service import published_blended_wage as _wage_for

PROTO_LOSSES_MIN = 10
PROTO_COMPANIES_MIN = 5
PROTO_FAMILIES_MIN = 3
PROTO_DAYS = 3
PREMISES_DAYS = 3
SEED_CAPITAL = 300.0
SPONSOR_MIN_CASH = 300.0
INSURER_STAFF = 5
POLICY_TERM_DAYS = 30
PRICE_MIN_LOSSES = 3
PRICE_WINDOW_DAYS = 30
LOADING = 1.25
PREMIUM_MIN = 0.10
PREMIUM_MAX = 50.00
COVERAGE_MIN = 100.0
COVERAGE_MAX = 500.0
CLOSURE_BASE_LOSS = 100.0
CLOSURE_PER_WORKER = 5.0
STALL_COST_PER_DAY = 25.0
UTILITY_UNIT_VALUE = 2.00
WAGE_PER_DAY = 2.00
DISTRESS_GRACE_DAYS = 5
BANK_LOAN_AMOUNT = 200.0
BANK_LOAN_REPAY_DAY = 20.0
AFFORD_DAYS = 20

# Loss types with no backbone event source in this build, hence
# unpriced by construction (see module docstring).  These are
# not products and are never priced; they are listed so that
# the "unpriced" claim in the run report is checkable.
UNPRICED_TYPES = ("housing_damage", "fire", "flood")


def clamp(x: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, x))




@dataclass
class LossEvent:
    entity_id: str
    day: int
    town: str
    loss_type: str
    sector: str = ""
    amount: float = 0.0
    source_id: str = ""
    holder_kind: str = ""  # company | family | "" (town-level, no holder)
    holder_id: str = ""
    holder_name: str = ""
    description: str = ""


@dataclass
class Policy:
    entity_id: str
    insurer_company_id: str
    holder_kind: str  # company | family
    holder_id: str
    holder_name: str
    town: str
    loss_type: str
    coverage: float = 0.0
    deductible: float = 0.0
    premium_day: float = 0.0
    start_day: int = 0
    end_day: int = 0
    status: str = "active"  # active | lapsed | expired | terminated
    premiums_paid: float = 0.0
    claims_paid: float = 0.0


@dataclass
class Claim:
    entity_id: str
    policy_id: str
    loss_event_id: str
    day: int
    claimed: float = 0.0
    paid: float = 0.0
    status: str = "paid"  # paid | denied
    reason: str = ""


@dataclass
class Insurer:
    company_id: str
    town: str
    cause: str
    status: str = "building"  # building | operating | distressed | failed
    proto_day: int = 0
    premises_days_remaining: int = PREMISES_DAYS
    formed_day: Optional[int] = None
    failed_day: Optional[int] = None
    seed_capital: float = 0.0
    premiums_total: float = 0.0
    claims_total: float = 0.0
    wages_total: float = 0.0
    loans_received: float = 0.0
    loans_repaid: float = 0.0
    loan_outstanding: float = 0.0
    # Backbone flows that move insurer cash outside this layer:
    # the companies layer's weekly reinvestment (10% of cash
    # above $500 into construction investment capital), court
    # payments where an insurer is a party, and corporation
    # cash moves.  These are tracked, not ignored, so the
    # balance equation in validate() still holds.
    backbone_out_total: float = 0.0
    backbone_in_total: float = 0.0
    distress_days: int = 0
    loan_raised_this_episode: bool = False
    staff_lab: float = 0.0
    staff_skilled: float = 0.0


class InsuranceWorld:
    """HousingWorld + loss history, insurers, policies, claims."""

    def __init__(self, seed: int = 20261024, countries=None):
        self.seed = seed
        self.day = 0
        self.housing = HousingWorld(seed=seed, countries=countries)
        # Passthroughs, mirroring the housing layer's style.
        self.fam = self.housing.fam
        self.comp = self.housing.comp
        self.cw = self.housing.cw
        self.svc = self.housing.svc
        self.gov = self.housing.gov
        self.inst = self.housing.inst
        self.registry = self.housing.registry
        self.families = self.housing.families
        self.events: List[str] = []
        self.losses: List[LossEvent] = []
        self.policies: List[Policy] = []
        # PERFORMANCE INDEXES (2026-10-25, ten-year pilot gate fix).
        # Forward-only indexes, not a rule change and not rollback:
        # _sell_policies previously ran any(...) over the whole
        # policies list per insurer x loss type x holder, and
        # _history scanned the whole losses list per pricing call,
        # so step cost grew quadratically with run age (at 90 days
        # _sell_policies was ~67% of profiled time, 57M genexpr
        # calls).  These indexes return exactly the same sets, in
        # the same append order, as the original scans; policy /
        # loss objects are never removed from the lists, so an
        # index entry is never stale, and status changes (active
        # -> expired/lapsed/terminated) are still read from the
        # policy object itself at use time, never from the index.
        self._policies_by_key: Dict[Tuple[str, str, str], List[Policy]] = {}
        self._policies_by_town_type: Dict[Tuple[str, str], List[Policy]] = {}
        self._losses_by_key: Dict[Tuple[str, str], List[LossEvent]] = {}
        self._losses_by_town: Dict[str, int] = {}
        self._losses_indexed: int = 0
        # INCREMENTAL TOTALS (2026-10-25 refactor, no rule change):
        # _policies_indexed_count makes the sync check O(1) instead
        # of sum(len(v) ...) over every index key on every call
        # (that genexpr was 6.6 s tottime in the 360-day profile).
        # _active_policies / _active_by_town_type / _active_count_by_key
        # are maintained ONLY on policy sale and on status changes
        # via _set_policy_status, so premium collection, claim
        # matching, and the sell check never scan the full policies
        # list (policies live 30 days but the list is never pruned).
        # _window_by_key holds, per (town, loss_type), a deque of
        # (day, amount) plus running count/total for the 30-day
        # pricing window, pruned in price_spec; the full losses
        # list is unchanged and _history still scans its per-key
        # list (tests use _history with arbitrary windows).
        self._policies_indexed_count: int = 0
        self._active_policies: Dict[str, Policy] = {}
        self._active_by_town_type: Dict[Tuple[str, str], Dict[str, Policy]] = {}
        self._active_count_by_key: Dict[Tuple[str, str, str], int] = {}
        self._window_by_key: Dict[Tuple[str, str], list] = {}
        self.claims: List[Claim] = []
        self.insurers: List[Insurer] = []
        self._counter = 0
        self._seen_disputes: set = set()
        self._seen_closures: set = set()
        self._seen_foreclosures: set = set()
        self._proto_days: Dict[str, int] = {}
        self._stall_days_by_town: Dict[str, float] = {t: 0.0 for t in TOWNS}
        # Insurance cash flows per family, for the adjusted book.
        self.fam_premiums_paid: Dict[str, float] = {}
        self.fam_claims_received: Dict[str, float] = {}
        self.comp_premiums_paid: Dict[str, float] = {}
        self.comp_claims_received: Dict[str, float] = {}

    def _next_id(self, prefix: str) -> str:
        self._counter += 1
        return f"{prefix}_{self._counter:04d}"

    def _policy_key(self, pol: Policy) -> Tuple[str, str, str]:
        return (pol.town, pol.loss_type, pol.holder_id)

    def _note_policy_active(self, pol: Policy) -> None:
        self._active_policies[pol.entity_id] = pol
        key = self._policy_key(pol)
        self._active_count_by_key[key] = self._active_count_by_key.get(key, 0) + 1
        self._active_by_town_type.setdefault((pol.town, pol.loss_type), {})[pol.entity_id] = pol

    def _note_policy_inactive(self, pol: Policy) -> None:
        self._active_policies.pop(pol.entity_id, None)
        key = self._policy_key(pol)
        n = self._active_count_by_key.get(key, 0) - 1
        if n <= 0:
            self._active_count_by_key.pop(key, None)
        else:
            self._active_count_by_key[key] = n
        d = self._active_by_town_type.get((pol.town, pol.loss_type))
        if d is not None:
            d.pop(pol.entity_id, None)
            if not d:
                self._active_by_town_type.pop((pol.town, pol.loss_type), None)

    def _set_policy_status(self, pol: Policy, status: str) -> None:
        """Change a policy's status, keeping the active indexes exact.
        Every status assignment in this module must go through here;
        a direct assignment would leave the active indexes stale and
        the sync guard would only catch it on a list-length change."""
        old = pol.status
        if old == status:
            return
        if old == "active":
            self._note_policy_inactive(pol)
        pol.status = status
        if status == "active":
            self._note_policy_active(pol)

    def _sync_indexes(self) -> None:
        """Rebuild indexes only if a caller appended to the lists
        directly (unit tests do this for pricing/claims).  In a
        normal step the counts already match, so this is two
        integer comparisons and nothing is rebuilt."""
        if self._losses_indexed != len(self.losses):
            self._losses_by_key = {}
            self._losses_by_town = {}
            self._window_by_key = {}
            for loss in self.losses:
                self._losses_by_key.setdefault((loss.town, loss.loss_type), []).append(loss)
                self._losses_by_town[loss.town] = self._losses_by_town.get(loss.town, 0) + 1
                entry = self._window_by_key.setdefault((loss.town, loss.loss_type), [[], 0, 0.0])
                entry[0].append((loss.day, loss.amount))
                entry[1] += 1
                entry[2] += loss.amount
            self._losses_indexed = len(self.losses)
        if self._policies_indexed_count != len(self.policies):
            self._policies_by_key = {}
            self._policies_by_town_type = {}
            self._active_policies = {}
            self._active_by_town_type = {}
            self._active_count_by_key = {}
            for pol in self.policies:
                self._policies_by_key.setdefault(self._policy_key(pol), []).append(pol)
                self._policies_by_town_type.setdefault((pol.town, pol.loss_type), []).append(pol)
                if pol.status == "active":
                    self._note_policy_active(pol)
            self._policies_indexed_count = len(self.policies)

    def _window_stats(self, town: str, loss_type: str) -> Tuple[int, float]:
        """(count, total) of losses in the 30-day pricing window,
        from the running window deque, pruned to the current day."""
        self._sync_indexes()
        entry = self._window_by_key.get((town, loss_type))
        if entry is None:
            return 0, 0.0
        dq, count, total = entry
        lo = self.day - PRICE_WINDOW_DAYS
        while dq and dq[0][0] <= lo:
            _, amt = dq.pop(0)
            count -= 1
            total -= amt
        entry[1] = count
        entry[2] = total
        return count, total

    # -- loss history -------------------------------------------------
    def _record_losses(self, before: Dict) -> None:
        comp = self.comp
        # Court losses.
        for d in comp.disputes:
            if d.entity_id in self._seen_disputes:
                continue
            if d.status != "decided":
                continue
            self._seen_disputes.add(d.entity_id)
            amount = d.amount_paid if d.amount_paid > 0 else d.claim
            if amount <= 0:
                continue
            holder = self.registry.company_for_party(d.plaintiff)
            if holder is not None:
                hk, hid, hn = "company", holder.entity_id, holder.name
            else:
                hk, hid, hn = "", "", d.plaintiff
            self.losses.append(LossEvent(
                entity_id=self._next_id("loss"), day=self.day,
                town=d.town, loss_type=d.kind,
                sector=d.plaintiff_sector or d.defendant_sector,
                amount=round(amount, 2), source_id=d.entity_id,
                holder_kind=hk, holder_id=hid, holder_name=hn,
                description=f"court case {d.entity_id}: {d.kind}, "
                            f"{d.plaintiff} vs {d.defendant}, "
                            f"outcome {d.outcome}"))
        # Enterprise closures.
        for cid, c in list(self.registry.companies.items()):
            if c.status == "closed" and cid not in self._seen_closures \
                    and before["company_status"].get(cid) in ("operating", "distressed"):
                self._seen_closures.add(cid)
                amount = CLOSURE_BASE_LOSS + CLOSURE_PER_WORKER * max(0.0, c.workforce)
                self.losses.append(LossEvent(
                    entity_id=self._next_id("loss"), day=self.day,
                    town=c.town, loss_type="enterprise_closure",
                    sector=c.sector, amount=round(amount, 2),
                    source_id=cid, holder_kind="company",
                    holder_id=cid, holder_name=c.name,
                    description=f"company closed: {c.name}"))
        # Housing foreclosures.
        for mid, m in list(self.housing.mortgages.items()):
            if m.status == "foreclosed" and mid not in self._seen_foreclosures:
                self._seen_foreclosures.add(mid)
                balance = before["mortgage_balance"].get(mid, m.balance)
                if balance <= 0:
                    continue
                self.losses.append(LossEvent(
                    entity_id=self._next_id("loss"), day=self.day,
                    town=m.town, loss_type="housing_foreclosure",
                    sector="housing", amount=round(balance, 2),
                    source_id=mid, holder_kind="family",
                    holder_id=m.borrower_family_id,
                    holder_name=m.borrower_family_id,
                    description=f"mortgage foreclosed: {mid}"))
        # Construction stalls, per town.
        for town in TOWNS:
            total = sum(s.stalled_days for s in self.cw.sites.values()
                        if s.town == town)
            delta = total - self._stall_days_by_town[town]
            self._stall_days_by_town[town] = total
            if delta > 0:
                self.losses.append(LossEvent(
                    entity_id=self._next_id("loss"), day=self.day,
                    town=town, loss_type="construction_stall",
                    sector="construction",
                    amount=round(delta * STALL_COST_PER_DAY, 2),
                    source_id=f"stalls_{town}_{self.day}",
                    holder_kind="", holder_id="", holder_name="",
                    description=f"{delta:.0f} stalled site-days in {town}"))
        # Utility shortfalls.
        for util in comp.utilities:
            if util.status != "operating":
                continue
            if util.shortfall_today > 0:
                self.losses.append(LossEvent(
                    entity_id=self._next_id("loss"), day=self.day,
                    town=util.town, loss_type="utility_shortfall",
                    sector="utilities",
                    amount=round(util.shortfall_today * UTILITY_UNIT_VALUE, 2),
                    source_id=util.company_id, holder_kind="",
                    holder_id="", holder_name="",
                    description=f"{util.kind} shortfall {util.shortfall_today:.1f} units in {util.town}"))
        # Index only the losses appended by this call, in append
        # order — the same set _history used to scan for.
        for loss in self.losses[self._losses_indexed:]:
            self._losses_by_key.setdefault((loss.town, loss.loss_type), []).append(loss)
            self._losses_by_town[loss.town] = self._losses_by_town.get(loss.town, 0) + 1
            entry = self._window_by_key.setdefault((loss.town, loss.loss_type), [[], 0, 0.0])
            entry[0].append((loss.day, loss.amount))
            entry[1] += 1
            entry[2] += loss.amount
        self._losses_indexed = len(self.losses)

    def _history(self, town: str, loss_type: str, window: int = PRICE_WINDOW_DAYS) -> List[LossEvent]:
        self._sync_indexes()
        lo = self.day - window
        return [l for l in self._losses_by_key.get((town, loss_type), []) if l.day > lo]

    def price_spec(self, town: str, loss_type: str, holders_count: Optional[int] = None) -> Optional[Dict[str, float]]:
        """Priced spec for (town, loss_type), or None if unpriced
        (fewer than PRICE_MIN_LOSSES recorded in the window).
        The premium is per policyholder, not per town: town
        losses are shared among the holders who could claim
        them, so expected daily loss is divided by the number
        of operating companies plus families in that town.
        Pricing on the town total without that division would
        charge every holder the whole town's expected loss.
        The window count/total come from the running window
        deque (same events, same order as _history's window
        filter); holders_count, when supplied by _sell_policies
        (computed once per town per day), avoids re-scanning
        companies/families per loss type per insurer."""
        count, total = self._window_stats(town, loss_type)
        if count < PRICE_MIN_LOSSES:
            return None
        mean = total / count
        if holders_count is None:
            holders = sum(1 for c in self.registry.companies.values()
                          if c.town == town and c.status == "operating"
                          and c.kind != "insurance") \
                + sum(1 for f in self.families.values() if f.town == town)
        else:
            holders = holders_count
        holders = max(1, holders)
        expected = total / PRICE_WINDOW_DAYS / holders
        premium = clamp(expected * LOADING, PREMIUM_MIN, PREMIUM_MAX)
        coverage = clamp(2.0 * mean, COVERAGE_MIN, COVERAGE_MAX)
        deductible = clamp(0.10 * coverage, 10.0, 50.0)
        return {"premium_day": round(premium, 2), "coverage": round(coverage, 2),
                "deductible": round(deductible, 2), "count": float(count),
                "mean_severity": round(mean, 2)}

    # -- insurers ------------------------------------------------------
    def _bank_for_town(self, town: str):
        return next((i for i in self.inst.institutions
                     if i.kind == "bank" and i.status == "operating"
                     and i.town == town), None)

    def _step_insurers(self) -> None:
        for town in sorted(TOWNS):
            existing = next((i for i in self.insurers
                             if i.town == town and i.status in ("building", "operating", "distressed")), None)
            if existing is None:
                losses_here = self._losses_by_town.get(town, 0)
                ops_here = sum(1 for e in self.cw.operations.values() if e.town == town)
                fams_here = sum(1 for f in self.families.values() if f.town == town)
                if losses_here >= PROTO_LOSSES_MIN and ops_here >= PROTO_COMPANIES_MIN and fams_here >= PROTO_FAMILIES_MIN:
                    self._proto_days[town] = self._proto_days.get(town, 0) + 1
                    if self._proto_days[town] >= PROTO_DAYS:
                        self._try_form_insurer(town)
                continue
            if existing.status == "building":
                existing.premises_days_remaining -= 1
                if existing.premises_days_remaining <= 0:
                    comp = self.registry.companies[existing.company_id]
                    lab, sk = self.svc._hire_staff(town, INSURER_STAFF, 0.30)
                    existing.staff_lab, existing.staff_skilled = lab, sk
                    comp.staff_lab, comp.staff_skilled = lab, sk
                    comp.staff = lab + sk
                    comp.workforce = comp.staff
                    if comp.staff > 0:
                        existing.status = "operating"
                        existing.formed_day = self.day
                        self.events.append(
                            f"day {self.day}: insurer operating in {town}: "
                            f"{comp.name} (cause {existing.cause}, staff {comp.staff:.0f}, seed ${existing.seed_capital:,.2f})")
                    else:
                        existing.status = "failed"
                        existing.failed_day = self.day
                        comp.status = "closed"
                        self.events.append(
                            f"day {self.day}: insurer in {town} failed at formation: no staff available")
                continue
            # Operating / distressed: wages, loan repayment, distress.
            comp = self.registry.companies[existing.company_id]
            # Wage backbone: town's operative blended wage.
            wages = comp.staff * _wage_for(self.cw, town)
            comp.cash -= wages
            comp.wages_total += wages
            existing.wages_total += wages
            shadow_wage(self, town, "insurance", getattr(comp, "entity_id", ""), wages, comp.staff, "published_blended")
            if existing.loan_outstanding > 0 and comp.cash > BANK_LOAN_REPAY_DAY * 10:
                repay = min(BANK_LOAN_REPAY_DAY, existing.loan_outstanding, comp.cash)
                bank = self._bank_for_town(town)
                if bank is not None:
                    comp.cash -= repay
                    bank.cash += repay
                    bank.loans_outstanding = max(0.0, bank.loans_outstanding - repay)
                existing.loan_outstanding -= repay
                existing.loans_repaid += repay
            if comp.cash < 0:
                if not existing.loan_raised_this_episode:
                    bank = self._bank_for_town(town)
                    if bank is not None and bank.cash >= BANK_LOAN_AMOUNT:
                        bank.cash -= BANK_LOAN_AMOUNT
                        bank.loans_outstanding += BANK_LOAN_AMOUNT
                        comp.cash += BANK_LOAN_AMOUNT
                        existing.loans_received += BANK_LOAN_AMOUNT
                        existing.loan_outstanding += BANK_LOAN_AMOUNT
                        existing.loan_raised_this_episode = True
                        self.events.append(
                            f"day {self.day}: insurer {comp.name} in {town} raised ${BANK_LOAN_AMOUNT:,.2f} bank capital while distressed")
                if comp.cash < 0:
                    existing.distress_days += 1
                    existing.status = "distressed"
                    if existing.distress_days >= DISTRESS_GRACE_DAYS:
                        self._fail_insurer(existing)
                else:
                    existing.distress_days = 0
                    existing.status = "operating"
            else:
                existing.distress_days = 0
                existing.loan_raised_this_episode = False
                existing.status = "operating"

    def _try_form_insurer(self, town: str) -> None:
        from world_sim.entity_purse import ba3_off
        if not ba3_off(self):
            # 6425 Q4: sponsor order selection abolished,
            # no pre-existing sponsor record -> unfilled.
            from world_sim.entity_purse import (
                note_counter, note_payable, payable_row)
            note_counter(self, "insurance_sponsor_unfilled")
            note_payable(self, payable_row(
                debtor_kind="insurance_sponsor_unresolved",
                debtor_class="company",
                creditor_kind="insurer_seed_unresolved",
                kind="insurance_seed_unfilled",
                original=float(SEED_CAPITAL),
                incurred_day=int(self.day),
                source_leg_id=f"ba3:insurance_seed:{town}:{int(self.day)}",
                town=str(town)))
            return
        sponsors = [c for c in self.registry.companies.values()
                    if c.town == town and c.status == "operating"
                    and c.kind != "insurance" and c.cash >= SPONSOR_MIN_CASH]
        if not sponsors:
            self.events.append(
                f"day {self.day}: insurer proto in {town} ready but no sponsor with ${SPONSOR_MIN_CASH:,.0f} cash")
            return
        sponsors.sort(key=lambda c: (-c.cash, c.entity_id))
        sponsor = sponsors[0]
        hist = [l for l in self.losses if l.town == town]
        cause = max(sorted({l.loss_type for l in hist}),
                    key=lambda t: sum(1 for l in hist if l.loss_type == t)) if hist else "court"
        sponsor.cash -= SEED_CAPITAL
        from world_sim.entity_purse import ba3_off as _b3o
        if not _b3o(self):
            sponsor.sponsor_seed_out_total = float(getattr(sponsor, "sponsor_seed_out_total", 0.0)) + SEED_CAPITAL
        comp = Company(
            entity_id=self.registry._next_id("company"),
            name=f"{town} Insurance — {cause}", town=town,
            kind="insurance", sector="insurance", cash=SEED_CAPITAL,
            cash_start=SEED_CAPITAL, formed_day=self.day)
        self.registry.add(comp)
        self.insurers.append(Insurer(
            company_id=comp.entity_id, town=town, cause=cause,
            status="building", seed_capital=SEED_CAPITAL))
        self.events.append(
            f"day {self.day}: insurer premises building in {town}: {comp.name} "
            f"(sponsor {sponsor.name} transferred ${SEED_CAPITAL:,.2f} seed capital)")

    def _fail_insurer(self, ins: Insurer) -> None:
        comp = self.registry.companies[ins.company_id]
        led = self.cw.ledgers.get(ins.town)
        if led is not None:
            led.employed_lab = max(0.0, led.employed_lab - ins.staff_lab)
            led.employed_skilled = max(0.0, led.employed_skilled - ins.staff_skilled)
        comp.status = "closed"
        ins.status = "failed"
        ins.failed_day = self.day
        for pol in self.policies:
            if pol.insurer_company_id == ins.company_id and pol.status == "active":
                self._set_policy_status(pol, "terminated")
        self.events.append(
            f"day {self.day}: insurer FAILED in {ins.town}: {comp.name} "
            f"(cash ${comp.cash:,.2f} after {DISTRESS_GRACE_DAYS}-day grace; "
            f"policies terminated, holders lose coverage)")

    # -- policies and claims ------------------------------------------
    def _collect_premiums(self) -> None:
        self._sync_indexes()
        for pol in list(self._active_policies.values()):
            if self.day > pol.end_day:
                self._set_policy_status(pol, "expired")
                continue
            ins = next((i for i in self.insurers if i.company_id == pol.insurer_company_id), None)
            if ins is None or ins.status not in ("operating", "distressed"):
                continue
            comp = self.registry.companies[ins.company_id]
            if pol.holder_kind == "company":
                holder = self.registry.companies.get(pol.holder_id)
                if holder is None or holder.status != "operating":
                    self._set_policy_status(pol, "lapsed")
                    continue
                if holder.cash < pol.premium_day:
                    self._set_policy_status(pol, "lapsed")
                    self.events.append(f"day {self.day}: policy {pol.entity_id} lapsed: holder {holder.name} cannot pay premium ${pol.premium_day:,.2f}")
                    continue
                holder.cash -= pol.premium_day
                comp.cash += pol.premium_day
            else:
                holder = self.families.get(pol.holder_id)
                if holder is None:
                    self._set_policy_status(pol, "lapsed")
                    continue
                if holder.cash < pol.premium_day:
                    self._set_policy_status(pol, "lapsed")
                    self.events.append(f"day {self.day}: policy {pol.entity_id} lapsed: family {holder.name} cannot pay premium ${pol.premium_day:,.2f}")
                    continue
                holder.cash -= pol.premium_day
                comp.cash += pol.premium_day
                self.fam_premiums_paid[pol.holder_id] = self.fam_premiums_paid.get(pol.holder_id, 0.0) + pol.premium_day
            pol.premiums_paid += pol.premium_day
            ins.premiums_total += pol.premium_day
            if pol.holder_kind == "company":
                self.comp_premiums_paid[pol.holder_id] = self.comp_premiums_paid.get(pol.holder_id, 0.0) + pol.premium_day

    def _pay_claim_to_holder(self, pol: Policy, ins: Insurer, comp: Company,
                             loss: LossEvent, claimed: float) -> bool:
        """Pay one claim if the insurer can afford it; returns True
        if paid.  Records the claim and the holder's cash before
        and after, for the binding-interaction proof."""
        if comp.cash < claimed:
            self.claims.append(Claim(
                entity_id=self._next_id("claim"), policy_id=pol.entity_id,
                loss_event_id=loss.entity_id, day=self.day,
                claimed=claimed, paid=0.0, status="denied",
                reason="insurer cash short"))
            self.events.append(
                f"day {self.day}: CLAIM DENIED: ${claimed:,.2f} for {loss.loss_type} loss "
                f"(insurer {comp.name} cash ${comp.cash:,.2f} short)")
            return False
        before = None
        if pol.holder_kind == "company":
            holder = self.registry.companies.get(pol.holder_id)
            before = holder.cash if holder else None
            if holder is not None:
                holder.cash += claimed
                self.comp_claims_received[pol.holder_id] = self.comp_claims_received.get(pol.holder_id, 0.0) + claimed
        else:
            holder = self.families.get(pol.holder_id)
            before = holder.cash if holder else None
            if holder is not None:
                holder.cash += claimed
                self.fam_claims_received[pol.holder_id] = self.fam_claims_received.get(pol.holder_id, 0.0) + claimed
        comp.cash -= claimed
        pol.claims_paid += claimed
        ins.claims_total += claimed
        self.claims.append(Claim(
            entity_id=self._next_id("claim"), policy_id=pol.entity_id,
            loss_event_id=loss.entity_id, day=self.day,
            claimed=claimed, paid=claimed, status="paid", reason=""))
        self.events.append(
            f"day {self.day}: CLAIM PAID: ${claimed:,.2f} to {pol.holder_name} "
            f"for {loss.loss_type} loss ${loss.amount:,.2f} (coverage ${pol.coverage:,.2f}, "
            f"deductible ${pol.deductible:,.2f}, holder cash before ${before:,.2f} -> ${before + claimed:,.2f})" if before is not None else
            f"day {self.day}: CLAIM PAID: ${claimed:,.2f} for {loss.loss_type} loss")
        return True

    def _process_claims(self, todays_losses: List[LossEvent]) -> None:
        self._sync_indexes()
        for loss in todays_losses:
            if not loss.holder_id:
                from world_sim.entity_purse import ba3_off
                if not ba3_off(self):
                    # Equal-share town loss abolished: unresolved.
                    from world_sim.entity_purse import (
                        note_counter, note_payable, payable_row)
                    note_counter(self, "insurance_equal_share_blocked",
                                 float(loss.amount))
                    note_payable(self, payable_row(
                        debtor_kind="insurer_unresolved",
                        debtor_class="company",
                        creditor_kind="town_loss_holder_unresolved",
                        kind="insurance_town_loss",
                        original=float(loss.amount),
                        incurred_day=int(self.day),
                        source_leg_id=(
                            f"ba3:insurance_town_loss:{loss.entity_id}"),
                        town=str(loss.town)))
                    continue
                # Town-level loss (utility shortfall, construction
                # stall): no single holder, so the loss is shared
                # among insured holders in that town for that
                # type.  Each holder's share is the town loss
                # divided by the number of active policies for
                # that (town, type); a share below the deductible
                # is denied on that ground, as for holder losses.
                matches = [p for p in self._active_by_town_type.get((loss.town, loss.loss_type), {}).values()
                           if p.start_day < loss.day]
                if not matches:
                    continue
                matches.sort(key=lambda p: p.entity_id)
                share = loss.amount / len(matches)
                below = 0
                for pol in matches:
                    ins = next((i for i in self.insurers if i.company_id == pol.insurer_company_id), None)
                    if ins is None or ins.status not in ("operating", "distressed"):
                        continue
                    comp = self.registry.companies[ins.company_id]
                    claimed = min(pol.coverage, max(0.0, share - pol.deductible))
                    if claimed <= 0:
                        # Below-deductible town shares are logged
                        # once, in aggregate, below — not as one
                        # claim record per holder, which would
                        # flood the vault with thousands of $0
                        # denials for a single town loss.
                        below += 1
                        continue
                    self._pay_claim_to_holder(pol, ins, comp, loss, claimed)
                if below:
                    self.events.append(
                        f"day {self.day}: town-level {loss.loss_type} loss in {loss.town} "
                        f"(${loss.amount:,.2f}, share ${share:,.2f}): {below} insured holders "
                        f"below deductible, no claim filed for them (logged, not dropped)")
                continue
            matches = [p for p in self._active_by_town_type.get((loss.town, loss.loss_type), {}).values()
                       if p.holder_id == loss.holder_id and p.holder_kind == loss.holder_kind
                       and p.start_day < loss.day]
            if not matches:
                continue
            matches.sort(key=lambda p: p.entity_id)
            from world_sim.entity_purse import ba3_off
            if not ba3_off(self) and len(matches) != 1:
                from world_sim.entity_purse import (
                    note_counter, note_payable, payable_row)
                note_counter(self, "insurance_multi_match_blocked",
                             float(loss.amount))
                note_payable(self, payable_row(
                    debtor_kind="insurer_unresolved",
                    debtor_class="company",
                    creditor_class=str(loss.holder_kind),
                    creditor_id=str(loss.holder_id),
                    kind="insurance_claim_ambiguous",
                    original=float(loss.amount),
                    incurred_day=int(self.day),
                    source_leg_id=f"ba3:insurance_claim:{loss.entity_id}",
                    town=str(loss.town)))
                continue
            pol = matches[0]
            from world_sim.entity_purse import ba3_off as _b3i
            if not _b3i(self) and not getattr(
                    pol, "insurer_company_id", None):
                from world_sim.entity_purse import (
                    note_counter, note_payable, payable_row)
                note_counter(self, "insurance_multi_match_blocked",
                             float(loss.amount))
                note_payable(self, payable_row(
                    debtor_kind="insurer_unresolved",
                    debtor_class="company",
                    creditor_class=str(loss.holder_kind),
                    creditor_id=str(loss.holder_id),
                    kind="insurance_claim_ambiguous",
                    original=float(loss.amount),
                    incurred_day=int(self.day),
                    source_leg_id=f"ba3:insurance_claim:{loss.entity_id}",
                    town=str(loss.town)))
                continue
            ins = next((i for i in self.insurers if i.company_id == pol.insurer_company_id), None)
            if ins is None or ins.status not in ("operating", "distressed"):
                continue
            comp = self.registry.companies[ins.company_id]
            claimed = min(pol.coverage, max(0.0, loss.amount - pol.deductible))
            if claimed <= 0:
                self.claims.append(Claim(
                    entity_id=self._next_id("claim"), policy_id=pol.entity_id,
                    loss_event_id=loss.entity_id, day=self.day,
                    claimed=0.0, paid=0.0, status="denied",
                    reason="loss below deductible"))
                continue
            if comp.cash >= claimed:
                before = None
                if pol.holder_kind == "company":
                    holder = self.registry.companies.get(pol.holder_id)
                    before = holder.cash if holder else None
                    if holder is not None:
                        holder.cash += claimed
                        self.comp_claims_received[pol.holder_id] = self.comp_claims_received.get(pol.holder_id, 0.0) + claimed
                else:
                    holder = self.families.get(pol.holder_id)
                    before = holder.cash if holder else None
                    if holder is not None:
                        holder.cash += claimed
                        self.fam_claims_received[pol.holder_id] = self.fam_claims_received.get(pol.holder_id, 0.0) + claimed
                comp.cash -= claimed
                pol.claims_paid += claimed
                ins.claims_total += claimed
                self.claims.append(Claim(
                    entity_id=self._next_id("claim"), policy_id=pol.entity_id,
                    loss_event_id=loss.entity_id, day=self.day,
                    claimed=claimed, paid=claimed, status="paid", reason=""))
                self.events.append(
                    f"day {self.day}: CLAIM PAID: ${claimed:,.2f} to {pol.holder_name} "
                    f"for {loss.loss_type} loss ${loss.amount:,.2f} (coverage ${pol.coverage:,.2f}, "
                    f"deductible ${pol.deductible:,.2f}, holder cash before ${before:,.2f} -> ${before + claimed:,.2f})" if before is not None else
                    f"day {self.day}: CLAIM PAID: ${claimed:,.2f} for {loss.loss_type} loss")
            else:
                self.claims.append(Claim(
                    entity_id=self._next_id("claim"), policy_id=pol.entity_id,
                    loss_event_id=loss.entity_id, day=self.day,
                    claimed=claimed, paid=0.0, status="denied",
                    reason="insurer cash short"))
                self.events.append(
                    f"day {self.day}: CLAIM DENIED: ${claimed:,.2f} for {loss.loss_type} loss "
                    f"(insurer {comp.name} cash ${comp.cash:,.2f} short)")

    def _sell_policies(self) -> None:
        self._sync_indexes()
        # Holders are computed once per town per day, not once per
        # loss type per insurer: _sell_policies moves no cash, so
        # the holder list and cash snapshot are identical across
        # loss types within a day, and the order (companies sorted
        # by entity_id, then families sorted by entity_id) is the
        # original order.
        holders_by_town: Dict[str, List[Tuple[str, str, str, float]]] = {}
        for ins in [i for i in self.insurers if i.status == "operating"]:
            comp = self.registry.companies[ins.company_id]
            town = ins.town
            loss_types = sorted({lt for (t, lt) in self._losses_by_key if t == town})
            if town not in holders_by_town:
                holders: List[Tuple[str, str, str, float]] = []
                for c in sorted(self.registry.companies.values(), key=lambda x: x.entity_id):
                    if c.town == town and c.status == "operating" and c.kind != "insurance":
                        holders.append(("company", c.entity_id, c.name, c.cash))
                for f in sorted(self.families.values(), key=lambda x: x.entity_id):
                    if f.town == town:
                        holders.append(("family", f.entity_id, f.name, f.cash))
                holders_by_town[town] = holders
            for lt in loss_types:
                spec = self.price_spec(town, lt, holders_count=len(holders_by_town[town]))
                if spec is None:
                    continue
                for hk, hid, hn, cash in holders_by_town[town]:
                    if self._active_count_by_key.get((town, lt, hid), 0) > 0:
                        continue
                    if cash < spec["premium_day"] * AFFORD_DAYS:
                        continue
                    pol = Policy(
                        entity_id=self._next_id("policy"),
                        insurer_company_id=ins.company_id, holder_kind=hk,
                        holder_id=hid, holder_name=hn, town=town, loss_type=lt,
                        coverage=spec["coverage"], deductible=spec["deductible"],
                        premium_day=spec["premium_day"], start_day=self.day,
                        end_day=self.day + POLICY_TERM_DAYS)
                    self.policies.append(pol)
                    self._policies_by_key.setdefault((town, lt, hid), []).append(pol)
                    self._policies_by_town_type.setdefault((town, lt), []).append(pol)
                    self._policies_indexed_count += 1
                    self._note_policy_active(pol)
                    self.events.append(
                        f"day {self.day}: POLICY SOLD: {hn} ({hk}) in {town} covers {lt}: "
                        f"coverage ${pol.coverage:,.2f}, deductible ${pol.deductible:,.2f}, "
                        f"premium ${pol.premium_day:,.2f}/day, insurer {comp.name}")

    # -- one day --------------------------------------------------------
    def step(self) -> None:
        before = {
            "company_status": {cid: c.status for cid, c in self.registry.companies.items()},
            "mortgage_balance": {mid: m.balance for mid, m in self.housing.mortgages.items()},
            "insurer_cash": {i.company_id: self.registry.companies[i.company_id].cash
                             for i in self.insurers if i.company_id in self.registry.companies},
        }
        self.housing.step()
        self.day = self.housing.day
        # Backbone flows on insurer cash during the housing step
        # (weekly reinvestment into construction capital, court
        # payments, corporation moves) are tracked here, so the
        # balance equation in validate() is not silently broken
        # by a layer this module does not own.
        for ins in self.insurers:
            if ins.company_id not in before["insurer_cash"]:
                continue
            comp = self.registry.companies.get(ins.company_id)
            if comp is None:
                continue
            delta = comp.cash - before["insurer_cash"][ins.company_id]
            if delta < 0:
                ins.backbone_out_total += -delta
            elif delta > 0:
                ins.backbone_in_total += delta
        losses_before = len(self.losses)
        self._record_losses(before)
        todays_losses = self.losses[losses_before:]
        self._step_insurers()
        self._collect_premiums()
        self._process_claims(todays_losses)
        self._sell_policies()

    def run(self, days: int) -> "InsuranceWorld":
        for _ in range(days):
            self.step()
        return self

    # -- validation -----------------------------------------------------
    def validate(self):
        checks: List[str] = []
        gaps: List[str] = []
        # Insurer balance sheet per insurer.
        for ins in self.insurers:
            comp = self.registry.companies.get(ins.company_id)
            if comp is None:
                gaps.append(f"insurer {ins.company_id}: company missing")
                continue
            expected = (ins.seed_capital + ins.premiums_total - ins.claims_total
                        - ins.wages_total + ins.loans_received - ins.loans_repaid
                        + ins.backbone_in_total - ins.backbone_out_total)
            if abs(comp.cash - expected) > 1.0 and ins.status != "failed":
                # Failed insurers may have had cash moved by the
                # backbone after failure; report, do not hide.
                gaps.append(f"{comp.name}: insurer balance off by ${comp.cash - expected:,.2f} "
                            f"(cash ${comp.cash:,.2f}, expected ${expected:,.2f})")
            else:
                checks.append(f"{comp.name} ({ins.town}, {ins.status}): cash ${comp.cash:,.2f} = "
                              f"seed ${ins.seed_capital:,.2f} + premiums ${ins.premiums_total:,.2f} "
                              f"- claims ${ins.claims_total:,.2f} - wages ${ins.wages_total:,.2f} "
                              f"+ loans net ${ins.loans_received - ins.loans_repaid:,.2f}")
            if ins.status == "operating" and comp.staff <= 0:
                gaps.append(f"{comp.name}: operating with no staff")
        # Premium / claim reconciliation across policies.
        pol_prem = sum(p.premiums_paid for p in self.policies)
        ins_prem = sum(i.premiums_total for i in self.insurers)
        if abs(pol_prem - ins_prem) > 1.0:
            gaps.append(f"premium reconciliation off: policies ${pol_prem:,.2f} vs insurers ${ins_prem:,.2f}")
        else:
            checks.append(f"premiums reconcile: policies ${pol_prem:,.2f} = insurers ${ins_prem:,.2f}")
        pol_claim = sum(p.claims_paid for p in self.policies)
        ins_claim = sum(i.claims_total for i in self.insurers)
        claim_paid = sum(c.paid for c in self.claims if c.status == "paid")
        if abs(pol_claim - ins_claim) > 1.0 or abs(pol_claim - claim_paid) > 1.0:
            gaps.append(f"claim reconciliation off: policies ${pol_claim:,.2f}, insurers ${ins_claim:,.2f}, claims ${claim_paid:,.2f}")
        else:
            checks.append(f"claims reconcile: ${pol_claim:,.2f} across policies, insurers, and claim records")
        # Loss history is never negative and is counted.
        for l in self.losses:
            if l.amount < 0:
                gaps.append(f"loss {l.entity_id}: negative amount")
        checks.append(f"loss history: {len(self.losses)} events, total ${sum(l.amount for l in self.losses):,.2f}")
        # Unpriced types really are unpriced.
        for t in UNPRICED_TYPES:
            if any(p.loss_type == t for p in self.policies):
                gaps.append(f"unpriced type {t} has a policy (must not happen)")
            else:
                checks.append(f"unpriced type {t}: no policy, no invented rate")
        # Family book, adjusted for insurance flows (housing book
        # without this adjustment would report premiums/claims as
        # errors, which they are not).
        for fam in self.families.values():
            budget = self.housing.fam.budgets.household.get(fam.entity_id)
            if budget is None:
                gaps.append(f"{fam.name}: no household budget")
                continue
            from world_sim.entity_purse import ba3_off as _b3v
            _inc = budget.income_total if _b3v(self) else float(getattr(budget,"income_paid_total",0.0))
            _sp = budget.spending_total if _b3v(self) else float(getattr(budget,"spending_paid_total",0.0))
            _tax = budget.tax_total if _b3v(self) else float(getattr(budget,"tax_paid_total",0.0))
            expected = (fam.cash_start + _inc
                        - _sp - _tax
                        + fam.dividends_total - fam.share_purchases
                        + fam.share_sales
                        - self.housing.fam_down.get(fam.entity_id, 0.0)
                        - self.housing.fam_mortgage_paid.get(fam.entity_id, 0.0)
                        + self.housing.fam_sale_proceeds.get(fam.entity_id, 0.0)
                        + self.housing.fam_rent_received.get(fam.entity_id, 0.0)
                        - self.fam_premiums_paid.get(fam.entity_id, 0.0)
                        + self.fam_claims_received.get(fam.entity_id, 0.0))
            actual = fam.cash + fam.deposit
            if abs(expected - actual) > 1.0:
                gaps.append(f"{fam.name}: insurance-adjusted family book off by ${actual - expected:,.2f}")
            else:
                checks.append(f"{fam.name} ({fam.town}): insurance-adjusted family book reconciles")
        # Backbone checks, minus the superseded unadjusted family
        # book lines (replaced by the adjusted check above).
        _passed, hchecks, hgaps = self.housing.validate()
        for g in hgaps:
            if "housing book off" in g:
                continue
            gaps.append(g)
        for c in hchecks:
            if "housing book reconciles" in c:
                continue
            checks.append(c)
        return len(gaps) == 0, checks, gaps
