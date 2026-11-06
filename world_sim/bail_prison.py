"""Bail + prison fix (audit package 3 of 3).

BailPrisonWorld wraps MigrationSettlementWorld (ranks 1-2 +
ranks 6-8 chain).  It adds TWO things, and nothing else:

1. BAIL, which did not exist anywhere before this package.
   Courts, a prison/custody system and a case record already
   exist, so bail's prerequisites exist -- a service forms
   when its prerequisite system exists, not as a checklist
   item to chase.  Bail is a layer ledger system (like the
   settlement facilities, care funds and other wrapper
   layers): it never writes a backbone ledger, never writes
   a backbone treasury or company cash, and never changes
   a security case's stage or outcome.  It reads verdicts;
   it never re-decides them, so there is exactly one
   verdict per case.

2. THE PRISON FIX, in world_sim/security_forces.py (not
   here): the oversight bribe-flip branch now increments
   prison releases when the flipped case was in prison.
   That fix is proved case-by-case in the design report:
   on the pre-fix chain, day 360 register 15 vs security
   18, gap 3, exactly 3 prison-stage flips (sentence > 0,
   release_day rewritten to the flip day); all other flips
   were arrested/court/investigation-stage and correctly
   add no release.  This wrapper only reports the two
   prison counts; it does not recompute them.

BAIL RULES, STATED EXACTLY
--------------------------
* Setter: the arresting authority in the case's town --
  an operating court if one operates there (backbone
  court, or a settlement court via the security layer's
  _operating_court hook), otherwise the police force.
  Recorded as "court" or "police" per record.
* Set: the first day a security case is seen in stage
  "arrested" (after the base step, so the case has just
  been arrested).  Cases closed in investigation never
  get bail, because they were never arrested.
* Amount: base by kind -- petty_crime $150, white_collar
  $750 -- times (1 + flight_risk), capped at $2,000.
  flight_risk is a deterministic md5 draw in [0, 1) from
  the case id: a per-case proxy draw, NOT a measured
  history, because security cases carry no accused
  identity or prior-record field.  So petty bail is
  $150-$300 and white-collar bail is $750-$1,500.
* Posting window: while the case is in stage "arrested"
  or "court" (pre-verdict).  Posting is attempted every
  wrapper day, bondsman first, then self:
    - Bondsman, if an operating bondsman in the town has
      cash >= amount: the bondsman posts the full amount
      into escrow and keeps a 10% fee, paid at posting
      from the accused household pool (a layer ledger,
      not a backbone account) and non-refundable.
    - Self, if no bondsman post happened and amount <=
      SELF_POST_LIMIT = 90 x mean economy wage band
      ($2.67/day mean of $1.50/$2.50/$4.00 = $240, or
      90 x $2.00 = $180 if the economy layer is absent):
      the accused household pool posts the full amount
      into escrow.  This is a wealth proxy, not a named
      person's cash -- security cases have no accused
      cash field, and deducting from a named family's
      book would break family reconciliation.
    - Otherwise the bail stays unposted: the accused is
      remanded through the court stage, and the case
      still proceeds to its (single) verdict.
* Bondsman formation (NOT a preset business type): a
  bondsman forms in a town only when BOTH hold -- an
  operating court in the town, AND at least 10 bail
  records set in that town in the last 30 days (demand
  plus a short history).  Seed $500, staff 1 (a count,
  not a labour-pool hire).  A bondsman can post only
  when its cash covers the full amount, so it cannot
  promise what it cannot forfeit.  It closes when its
  cash goes below $0 (insolvent); escrow is segregated,
  so a closure never strands a posted bail -- refunds
  and forfeitures are still paid out of escrow.
* Release pending trial, with a court date: while a
  posted case is in stage "court", it counts as released
  on bail (released_days, court_day = first court day);
  an unposted case in stage "court" counts as remanded
  (remanded_days).  Bail does not release anyone from
  prison -- prison follows conviction, after bail has
  already resolved (see below).
* Resolution, on the FIRST sighting of a verdict or
  dismissal (stage "prison" or "acquitted" = trial
  appearance, because the verdict was rendered;
  stage "dismissed" = case dismissed, e.g. by an
  oversight bribe flip; stage "closed" = closed
  without a verdict after bail was set):
    - Appeared (verdict rendered, and the post-verdict
      compliance draw does NOT fail): escrow refunded
      in full to the poster.  A bondsman keeps its 10%
      fee; a self-poster gets the full amount back.
    - Failed to appear for the post-verdict compliance
      hearing: a deterministic md5 draw per case,
      FTA_RATE = 0.10.  This is NOT a second verdict
      and does NOT overturn the verdict: the verdict
      stands, the bail is forfeited to the bail
      forfeiture fund (a layer ledger, not a backbone
      treasury), and the poster loses the amount (a
      bondsman keeps its fee but loses the amount).
      Trial appearance itself is the verdict; FTA here
      is failure to appear for compliance after it.
    - Dismissed / closed: refunded in full (bondsman
      keeps its fee), never forfeited -- there is no
      verdict to fail to comply with.
    - Unposted at resolution: expired, counted, no
      cash movement (nothing was ever in escrow).
* Cash identities (validated every run):
    escrow_held = posted - refunded - forfeited, and
    escrow_held = sum(amount over still-posted records);
    per bondsman: cash = seed + fees + returns - posts.
    Forfeited amounts are posts never returned, so a
    bondsman's forfeiture loss is already in its cash
    identity (cash down by the post, no return).

WHAT IS NOT BUILT, STATED PLAINLY
---------------------------------
* No named accused, no family-book deduction, no
  backbone cash movement, no pre-trial detention
  facility (remand is a counted state during the
  court stage, not a building), no bail schedule by
  statute, no probation/parole, no bail for courts
  disputes that are not security cases (bail attaches
  to the security pipeline, which is the pipeline
  with arrest and prison; courts-only civil disputes
  are never arrested and so never get bail).
* The prison fix changes one counter in one branch;
  it does not change any verdict, sentence, or case
  stage, and it does not touch the register rebuild.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from typing import Dict, List, Optional

from world_sim.migration_settlement import MigrationSettlementWorld

# Bail constants (layer constants, documented above).
BAIL_BASE = {"petty_crime": 150.0, "white_collar": 750.0}
BAIL_CAP = 2000.0
FTA_RATE = 0.10
BOND_FEE_RATE = 0.10
BOND_SEED = 500.0
BOND_FORM_MIN_SET_30D = 10
SELF_POST_DAYS = 90.0
FALLBACK_WAGE = 2.0


def clamp(x: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, x))


def md5_draw(key: str) -> float:
    return int(hashlib.md5(key.encode()).hexdigest()[:8], 16) / 0xFFFFFFFF


@dataclass
class BailRecord:
    bail_id: str
    case_id: str
    town: str
    kind: str
    amount: float
    flight_risk: float
    setter: str  # "court" | "police"
    set_day: int
    status: str = "set"  # set | posted | refunded | forfeited | expired
    poster: str = ""  # "" | "self" | "bondsman"
    bondsman_id: str = ""
    fee: float = 0.0
    court_day: int = 0
    released_days: int = 0
    remanded_days: int = 0
    resolution_day: int = 0


@dataclass
class Bondsman:
    bondsman_id: str
    town: str
    formed_day: int
    status: str = "operating"  # operating | closed
    cash: float = BOND_SEED
    seed: float = BOND_SEED
    fees_total: float = 0.0
    posts_total: float = 0.0
    returns_total: float = 0.0
    forfeits_total: float = 0.0
    cases_posted: int = 0


class BailPrisonWorld:
    """MigrationSettlementWorld + bail (layer) + prison-count report."""

    def __init__(self, seed: int = 20261024, countries=None):
        self.seed = seed
        self.day = 0
        self.base = MigrationSettlementWorld(seed=seed, countries=countries)
        self.cw = self.base.cw
        self.events: List[str] = []
        self._counter = 0
        self.bail_records: Dict[str, BailRecord] = {}
        self.bondsmen: List[Bondsman] = []
        # _find_obj cache (optimisation Tier A item 1, pure
        # engineering, no rule change): see _find_obj below.
        # A plain dict, never a set of strings, so lookup
        # order is insertion order and determinism does not
        # depend on hash seed.  Counters are diagnostics
        # only and never feed any rule or total.
        self._find_cache: Dict[object, object] = {}
        self._find_cache_hits = 0
        self._find_cache_misses = 0
        # Counters (floats, for totals()).
        self.bail_set_count = 0.0
        self.bail_posted_count = 0.0
        self.bail_self_posted_count = 0.0
        self.bail_bondsman_posted_count = 0.0
        self.bail_refunded_count = 0.0
        self.bail_forfeited_count = 0.0
        self.bail_expired_count = 0.0
        self.bail_released_days = 0.0
        self.bail_remanded_days = 0.0
        # Cash (layer ledgers).
        self.bail_posted_total = 0.0
        self.bail_refunded_total = 0.0
        self.bail_forfeited_total = 0.0
        self.bail_fees_total = 0.0
        self.bail_forfeiture_fund = 0.0

    # -- helpers ------------------------------------------------------
    def _next_id(self, prefix: str) -> str:
        self._counter += 1
        return f"{prefix}_{self._counter:04d}"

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
        # PERFORMANCE (optimisation Tier A item 1, no rule
        # change): the wrap chain is built once at
        # construction and its layer objects are never
        # replaced, so cache the walk result by type name
        # instead of re-traversing the whole object graph
        # on every lookup (called >=2x/day by step(), plus
        # totals()).  This follows the existing pattern in
        # IntegrationWorld / MissingGapsWorld /
        # TownsCapitalWorld: the cache is keyed also on
        # the base object's identity, so if a caller ever
        # replaces the chain root it rebuilds instead of
        # returning a stale object, and a miss is cached
        # as None only for this base.  The cache holds
        # references into the same object graph, so after
        # a pickle round-trip it still points at the
        # resumed graph's layer objects; and worlds
        # unpickled from pre-cache checkpoints get an
        # empty cache via the getattr fallback below and
        # rebuild on first lookup.  The walk itself is
        # unchanged (first match in walk order), so a
        # cached result is exactly the uncached result.
        # The cache is a dict (insertion order), never a
        # set of strings, and no md5 draw is replaced.
        cache = getattr(self, "_find_cache", None)
        if cache is None:
            cache = {}
            self._find_cache = cache
        key = (id(getattr(self, "base", None)), type_name)
        if key in cache:
            self._find_cache_hits = getattr(
                self, "_find_cache_hits", 0) + 1
            return cache[key]
        self._find_cache_misses = getattr(
            self, "_find_cache_misses", 0) + 1
        found = None
        for obj in self._walk():
            if type(obj).__name__ == type_name:
                found = obj
                break
        cache[key] = found
        return found

    def _invalidate_find_cache(self) -> None:
        """Drop all cached _find_obj results.

        Not used on the step path (the chain is never
        rebuilt mid-run); provided for tests and for any
        caller that replaces the chain root and wants an
        explicit rebuild rather than relying on the
        id(base) key change.
        """
        self._find_cache = {}
        self._find_cache_hits = 0
        self._find_cache_misses = 0

    def _sec(self):
        return self._find_obj("SecurityForcesWorld")

    def _self_post_limit(self) -> float:
        econ = self._find_obj("EconomyWorld")
        if econ is not None:
            bands = getattr(econ, "band_wage", {}) or {}
            if bands:
                mean = sum(float(v) for v in bands.values()) / len(bands)
                return SELF_POST_DAYS * mean
        return SELF_POST_DAYS * FALLBACK_WAGE

    def _court_operating(self, town: str, sec) -> bool:
        try:
            if sec is not None and sec._operating_court(town):
                return True
        except Exception:
            pass
        return False

    # -- bail steps ---------------------------------------------------
    def _set_bail(self, sec) -> None:
        if sec is None:
            return
        for case in list(sec.cases.values()):
            if case.stage != "arrested":
                continue
            if case.case_id in self.bail_records:
                continue
            flight = md5_draw(f"bail-flight-{case.case_id}")
            base = BAIL_BASE.get(case.kind, BAIL_BASE["petty_crime"])
            amount = round(min(BAIL_CAP, base * (1.0 + flight)), 2)
            setter = "court" if self._court_operating(case.town, sec) else "police"
            rec = BailRecord(
                bail_id=self._next_id("bail"), case_id=case.case_id,
                town=case.town, kind=case.kind, amount=amount,
                flight_risk=flight, setter=setter, set_day=self.day)
            self.bail_records[case.case_id] = rec
            self.bail_set_count += 1
            self.events.append(
                f"day {self.day}: bail set ${amount:,.2f} for case "
                f"{case.case_id} in {case.town} ({case.kind}, setter "
                f"{setter}, flight risk {flight:.2f})")

    def _form_bondsmen(self, sec) -> None:
        if sec is None:
            return
        towns = {r.town for r in self.bail_records.values()}
        for town in sorted(towns):
            if any(b.town == town and b.status == "operating"
                   for b in self.bondsmen):
                continue
            if not self._court_operating(town, sec):
                continue
            recent = sum(1 for r in self.bail_records.values()
                         if r.town == town and r.set_day > self.day - 30)
            if recent < BOND_FORM_MIN_SET_30D:
                continue
            bm = Bondsman(bondsman_id=self._next_id("bondsman"),
                          town=town, formed_day=self.day)
            self.bondsmen.append(bm)
            self.events.append(
                f"day {self.day}: bondsman formed in {town} "
                f"(court operating, {recent} bail set in last 30 days)")

    def _attempt_posts(self, sec) -> None:
        if sec is None:
            return
        limit = self._self_post_limit()
        for rec in list(self.bail_records.values()):
            if rec.status != "set":
                continue
            case = sec.cases.get(rec.case_id)
            if case is None or case.stage not in ("arrested", "court"):
                continue
            posted = False
            bm = next((b for b in self.bondsmen
                       if b.town == rec.town and b.status == "operating"
                       and b.cash >= rec.amount), None)
            if bm is not None:
                fee = round(rec.amount * BOND_FEE_RATE, 2)
                bm.cash = bm.cash - rec.amount + fee
                bm.posts_total += rec.amount
                bm.fees_total += fee
                bm.cases_posted += 1
                rec.poster = "bondsman"
                rec.bondsman_id = bm.bondsman_id
                rec.fee = fee
                self.bail_fees_total += fee
                self.bail_bondsman_posted_count += 1
                posted = True
            elif rec.amount <= limit:
                rec.poster = "self"
                posted = True
            if posted:
                rec.status = "posted"
                self.bail_posted_total += rec.amount
                self.bail_posted_count += 1
                if rec.poster == "self":
                    self.bail_self_posted_count += 1

    def _track_court(self, sec) -> None:
        if sec is None:
            return
        for rec in list(self.bail_records.values()):
            if rec.status not in ("set", "posted"):
                continue
            case = sec.cases.get(rec.case_id)
            if case is None or case.stage != "court":
                continue
            if rec.court_day == 0:
                rec.court_day = self.day
            if rec.status == "posted":
                rec.released_days += 1
                self.bail_released_days += 1
            else:
                rec.remanded_days += 1
                self.bail_remanded_days += 1

    def _refund(self, rec: BailRecord) -> None:
        self.bail_refunded_total += rec.amount
        self.bail_refunded_count += 1
        if rec.poster == "bondsman":
            bm = next((b for b in self.bondsmen
                       if b.bondsman_id == rec.bondsman_id), None)
            if bm is not None:
                bm.cash += rec.amount
                bm.returns_total += rec.amount
        rec.status = "refunded"
        rec.resolution_day = self.day

    def _forfeit(self, rec: BailRecord) -> None:
        self.bail_forfeited_total += rec.amount
        self.bail_forfeiture_fund += rec.amount
        self.bail_forfeited_count += 1
        if rec.poster == "bondsman":
            bm = next((b for b in self.bondsmen
                       if b.bondsman_id == rec.bondsman_id), None)
            if bm is not None:
                bm.forfeits_total += rec.amount
        rec.status = "forfeited"
        rec.resolution_day = self.day

    def _resolve_bails(self, sec) -> None:
        if sec is None:
            return
        for rec in list(self.bail_records.values()):
            if rec.status not in ("set", "posted"):
                continue
            case = sec.cases.get(rec.case_id)
            if case is None:
                # Archived guard: the case left the live list
                # without the wrapper seeing a verdict.  Refund
                # any escrow (never forfeit on a missing case)
                # and count it as refunded; expected 0 in-run.
                if rec.status == "posted":
                    self._refund(rec)
                else:
                    rec.status = "expired"
                    rec.resolution_day = self.day
                    self.bail_expired_count += 1
                continue
            if case.stage in ("prison", "acquitted"):
                if rec.status == "posted":
                    if md5_draw(f"fta-{rec.case_id}") < FTA_RATE:
                        self._forfeit(rec)
                    else:
                        self._refund(rec)
                else:
                    rec.status = "expired"
                    rec.resolution_day = self.day
                    self.bail_expired_count += 1
            elif case.stage in ("dismissed", "closed"):
                if rec.status == "posted":
                    self._refund(rec)
                else:
                    rec.status = "expired"
                    rec.resolution_day = self.day
                    self.bail_expired_count += 1

    def _close_insolvent_bondsmen(self) -> None:
        for bm in self.bondsmen:
            if bm.status == "operating" and bm.cash < 0.0:
                bm.status = "closed"
                self.events.append(
                    f"day {self.day}: bondsman {bm.bondsman_id} in "
                    f"{bm.town} closed insolvent (cash ${bm.cash:,.2f}); "
                    f"escrow segregated, posted bails still resolve)")

    def _step_bail(self) -> None:
        sec = self._sec()
        self._set_bail(sec)
        self._form_bondsmen(sec)
        self._attempt_posts(sec)
        self._track_court(sec)
        self._resolve_bails(sec)
        self._close_insolvent_bondsmen()

    def step(self) -> None:
        self.day = self.base.day + 1
        self.base.step()
        self.day = self.base.day
        self._step_bail()

    def run(self, days: int) -> "BailPrisonWorld":
        for _ in range(days):
            self.step()
        return self

    # -- reporting ----------------------------------------------------
    def bail_summary(self) -> Dict[str, object]:
        posted_pending = sum(1 for r in self.bail_records.values()
                             if r.status == "posted")
        return {
            "bail_set": int(self.bail_set_count),
            "bail_posted": int(self.bail_posted_count),
            "bail_self_posted": int(self.bail_self_posted_count),
            "bail_bondsman_posted": int(self.bail_bondsman_posted_count),
            "bail_refunded": int(self.bail_refunded_count),
            "bail_forfeited": int(self.bail_forfeited_count),
            "bail_expired": int(self.bail_expired_count),
            "bail_pending_set": sum(1 for r in self.bail_records.values()
                                    if r.status == "set"),
            "bail_pending_posted": posted_pending,
            "bail_released_days": int(self.bail_released_days),
            "bail_remanded_days": int(self.bail_remanded_days),
            "bail_posted_total": self.bail_posted_total,
            "bail_refunded_total": self.bail_refunded_total,
            "bail_forfeited_total": self.bail_forfeited_total,
            "bail_fees_total": self.bail_fees_total,
            "bail_forfeiture_fund": self.bail_forfeiture_fund,
            "bail_escrow_held": self.bail_posted_total
            - self.bail_refunded_total - self.bail_forfeited_total,
            "bondsmen_operating": len([b for b in self.bondsmen
                                       if b.status == "operating"]),
            "bondsmen_total": len(self.bondsmen),
            "bondsmen_cash": sum(b.cash for b in self.bondsmen),
            "bondsmen_by_town": {
                b.town: {"status": b.status, "cash": round(b.cash, 2),
                         "formed_day": b.formed_day,
                         "cases_posted": b.cases_posted}
                for b in self.bondsmen},
        }

    def totals(self) -> Dict[str, float]:
        t: Dict[str, float] = dict(self.base.totals())
        s = self.bail_summary()
        for k, v in s.items():
            if isinstance(v, (int, float)):
                t[k] = float(v)
        # Prison counts, read directly from the register layer
        # (base totals do not carry these keys through the
        # demographics-package totals dict, so read them here).
        mg = self._find_obj("MissingGapsWorld")
        if mg is not None:
            t["register_prison"] = float(mg.register_prison_count())
            t["security_prison"] = float(mg.security_prison_count())
        return t

    def validate(self):
        checks: List[str] = []
        gaps: List[str] = []
        passed, base_checks, base_gaps = self.base.validate()
        checks.extend(base_checks)
        gaps.extend(base_gaps)
        s = self.bail_summary()
        # Record-count identity.
        total = len(self.bail_records)
        resolved = (s["bail_refunded"] + s["bail_forfeited"]
                    + s["bail_expired"])
        pending = s["bail_pending_set"] + s["bail_pending_posted"]
        if total != resolved + pending:
            gaps.append(f"bail records do not reconcile: {total} != "
                        f"{resolved} resolved + {pending} pending")
        else:
            checks.append(f"bail records reconcile: {total} = "
                          f"{resolved} resolved + {pending} pending")
        # Posted-count identity.
        if s["bail_posted"] != (s["bail_refunded"] + s["bail_forfeited"]
                                + s["bail_pending_posted"]):
            gaps.append("bail posted count does not reconcile")
        # Escrow identity.
        held = sum(r.amount for r in self.bail_records.values()
                   if r.status == "posted")
        if abs(s["bail_escrow_held"] - held) > 1.0:
            gaps.append(f"bail escrow does not reconcile: held "
                        f"${s['bail_escrow_held']:,.2f} != posted records "
                        f"${held:,.2f}")
        else:
            checks.append(f"bail escrow reconciles: held "
                          f"${held:,.2f} = posted ${s['bail_posted_total']:,.2f} "
                          f"- refunded ${s['bail_refunded_total']:,.2f} "
                          f"- forfeited ${s['bail_forfeited_total']:,.2f}")
        # Bondsman cash identities.
        for bm in self.bondsmen:
            expected = (bm.seed + bm.fees_total + bm.returns_total
                        - bm.posts_total)
            if abs(bm.cash - expected) > 1.0:
                gaps.append(f"bondsman {bm.bondsman_id} cash off by "
                            f"${bm.cash - expected:,.2f}")
        checks.append(f"bail: set {s['bail_set']}, posted "
                      f"{s['bail_posted']} (self {s['bail_self_posted']}, "
                      f"bondsman {s['bail_bondsman_posted']}), refunded "
                      f"{s['bail_refunded']}, forfeited {s['bail_forfeited']}, "
                      f"expired {s['bail_expired']}, bondsmen operating "
                      f"{s['bondsmen_operating']}, escrow held "
                      f"${s['bail_escrow_held']:,.2f}")
        return len(gaps) == 0, checks, gaps
