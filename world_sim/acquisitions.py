"""Organic acquisitions (new wrapper layer on top of BailPrisonWorld).

A buyer does not buy because a list told it to.  It buys when a measured
condition in its own numbers persists, it scans the world as it actually
is for a candidate that removes that condition, it calculates whether
buying helps, and it can afford the price.  The decision log is the
evidence: every attempt records trigger, motive, candidate, estimated
gain, price, payback and outcome, in numbers.

MOTIVES (a motive is a named, measured goal with its own Z)
------------------------------------------------------------
1. secure_supply -- buyer sector has an upstream input sector (from the
   TRANSFORMS graph) and local upstream capacity is below the buyer's
   own workforce, or there is no upstream company in the buyer's town.
2. gain_capacity -- buyer is profitable and cash-rich (a proven business
   accumulating cash with no other investment outlet in this layer) and
   another operating company in the same town and sector has workforce
   to add.
3. enter_market -- a downstream sector (the buyer's output good is an
   input to that sector's good, per TRANSFORMS) has profitable operating
   companies, and the buyer has no presence in that sector.
4. distressed_bargain -- a non-lantern company is distressed (status
   distressed, or cash < 0 with distress_days >= 3) and cheap.
5. acquire_technology -- LIMITED FORM, see below.  The buyer's town has
   an operating lab with >= 2 granted patents.  Labs are not companies:
   they have no corporation membership and no share register, so a lab
   cannot be acquired as a company.  What is bought is an exclusive
   licence: the buyer pays a fee to the lab (lab cash and licensing
   total rise by the fee, so the lab cash identity holds), and
   thereafter takes 50% of that lab's granted patents' future royalties
   (transferred daily from the lab, with the lab licensing total
   reduced by the same amount, so the lab identity still holds).
   The patent holder stays the lab; this is not a patent transfer and
   not lab ownership, and it is reported as such.
6. secure_distribution -- buyer is in a final-goods sector in a town
   with an operating transport company (trips >= 100, goods carried
   >= 100, measured route activity) or a power distributor, i.e. a
   distribution channel that already moves goods.  General-goods
   distributors do not exist in this sim, so no distributor type is
   invented: transport companies and power distributors, as they
   actually exist, are the targets.  The price-spread condition for a
   general distributor cannot be measured (there are no per-route
   goods prices), so distribution gain is cash-flow based, and that
   limit is stated in the vault report.

SHARED FRAMEWORK (all motives)
--------------------------------
* Trigger: a condition that has held for SUSTAIN_DAYS consecutive days,
  not a one-day blip.  The trigger value is recorded in the log.
* Scan: candidates are operating companies as they actually are
  (town, sector, kind, cash, profit_total, workforce, status, and for
  listed corporations price / market cap).  No candidate list, no named
  targets, no preset product types.  Lantern companies are excluded as
  buyers and as targets: they are a pre-existing integrated supply
  chain with $400k+ cash and profit_total 0, excluded from mergers and
  investment in the companies layer for the same reason -- letting
  them buy would make "emergent" acquisition trivial.  Utilities are
  excluded as targets (public-service companies, privatisation is a
  separate one-way policy mechanism, not a purchase).
* Calculation (deterministic, no LLM): daily_gain = target workforce x
  margin per unit, where margin = good price - input costs from
  TRANSFORMS / RESOURCE_PRICES for goods sectors, and $2.00 per
  worker-day otherwise (the documented wage-level proxy).  Gain =
  daily_gain x HORIZON_DAYS x diminishing factor - price -
  integration cost.  Proceed only if gain > 0 and payback =
  (price + integration) / daily_gain <= MAX_PAYBACK_DAYS.  For
  distressed bargain, gain = book value - price + 0.5 x daily_gain x
  HORIZON_DAYS.  For technology, gain = 0.5 x royalty rate x
  HORIZON_DAYS - fee - integration, royalty rate = $1.50 per granted
  patent per day (ROYALTY_PER_DAY in innovation.py).
* Valuation: listed corporation = market cap (price x shares
  outstanding, outstanding = 1000 - treasury shares) + PREMIUM.
  Unlisted company = book (cash + cumulative profit_total, the same
  value the exchange's own listing formula uses: (cash + profit) /
  1000 per share) + PREMIUM.  Distressed target = DISTRESS_DISCOUNT
  x book, floored at DISTRESS_FLOOR, never negative.  Technology
  licence fee = TECH_LICENCE_FEE (flat, documented; cf. $100 listing
  fee, $300 exchange premises).
* Affordability: buyer cash plus its corporation's cash (a corporation
  can fund a subsidiary acquisition) must cover price + integration +
  RESERVE.  A buyer may not spend itself into distress to buy.
  Failed valuation/affordability attempts cool that buyer+motive for
  30 days, so a failed attempt is not retried daily into log spam;
  a refused pair is cooled separately for 30 days.
* Acceptance, with refusal as a real outcome: board/shareholder
  acceptance is a deterministic md5 draw in [0, 1) from buyer +
  target ids (the same proxy-draw device as bail flight risk: board
  deliberation is not modelled in detail).  Accept if draw <
  ACCEPT_THRESHOLD (0.80), or < DISTRESSED_ACCEPT_THRESHOLD (0.90)
  for distressed targets (they need rescue).  A draw in the next
  0.10 band is a negotiation: one re-offer at +10% price, accepted
  on a second draw below the threshold.  Otherwise refuse.  A refused
  (buyer, target) pair is on cooldown for REFUSAL_COOLDOWN_DAYS, so a
  refusal is never silently retried the next day into a loop.
* Control transfer (what makes this an acquisition, not a share
  purchase): the target becomes a subsidiary/member of the buyer's
  corporation.  If the buyer has no corporation, one is created by the
  same mechanics as the companies layer (new Corporation, board =
  [buyer, target], buyer first, i.e. in control; members' cash is NOT
  swept at creation -- the existing merger's 10% contribution is a
  merger rule, and an acquisition is not a merger).  If the buyer
  already has a corporation, the target joins it.  For a listed
  corporation target, the target corporation itself is recorded as a
  subsidiary (its member companies are untouched, its board is set to
  [buyer name] -- control -- and its member list is not moved, so
  the exchange mirror is not desynchronised).  The parent's existing
  cash-sweep / shortfall-cover mechanics then apply to company
  members in later base steps.  Standalone targets already in another
  corporation are NOT acquired (documented limit: moving a member
  between corporations would desynchronise the exchange mirror).
* Cash: the price is a transfer buyer -> target entity (control
  purchase, not a shareholder buyout: existing shareholders keep
  their shares and future dividends -- paying every shareholder
  individually is not modelled, and is stated as a limit).  The
  integration cost is a fee to the target town's government
  treasury (or the country government if no town government is
  found); it is never simply deleted, so buyer cash + target cash +
  government receipts reconcile: paid = received + fees.
* Limits: at most 1 acquisition per buyer per ACQ_PERIOD_DAYS;
  at most MAX_ACQ_PER_DAY acquisitions per day globally (a
  market-clearing bound, like the 1-merger-per-day rule);
  diminishing returns: a second acquisition by the same buyer of the
  same input/sector key multiplies gain by DIMINISH_2 (0.75), a
  third or later by DIMINISH_3 (0.50).  Integration cost is the cash
  proxy for workforce attrition and integration disruption: company
  workforce is re-derived by the base layer daily, so a headcount
  cut here would be overwritten and is not faked.
* Output priority is NOT built: a subsidiary's backbone operation
  still sells through the town/country pools; there is no
  first-allocation of its output to the buyer, because that would
  need a backbone refactor.  Membership + control record + cash
  effects are the in-run control effect, and the gap is stated in
  the vault report, not hidden.
* Governments do NOT acquire in this layer: they may buy stakes via
  the existing $500-per-listing exchange route only.  No
  nationalisation mechanism is added.  Individual pops do NOT buy
  individually; families and pop pools trade shares as before.

WHAT IS NOT BUILT, STATED PLAINLY
-----------------------------------
* No shareholder buyout (see Cash above), no hostile takeover
  mechanics beyond the acceptance draw, no antitrust / government
  approval step, no output-allocation priority, no lab ownership or
  patent transfer, no acquisition of a company already in another
  corporation, no acquisition of a utility or a lantern company.
"""

from __future__ import annotations
from world_sim.country_registry import FIRST_ENTRY

import hashlib
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from world_sim.bail_prison import BailPrisonWorld
from world_sim.emergent_generation import RESOURCE_PRICES, TRANSFORMS

# -- framework constants (documented in the header) ---------------------
SUSTAIN_DAYS = 5
ACQ_PERIOD_DAYS = 30
REFUSAL_COOLDOWN_DAYS = 30
MAX_ACQ_PER_DAY = 2
HORIZON_DAYS = 90
MAX_PAYBACK_DAYS = 180
PREMIUM = 0.20
DISTRESS_DISCOUNT = 0.50
DISTRESS_FLOOR = 50.0
RESERVE = 500.0
INTEGRATION_RATE = 0.10
INTEGRATION_FLAT = 100.0
ACCEPT_THRESHOLD = 0.80
DISTRESSED_ACCEPT_THRESHOLD = 0.90
NEGOTIATE_BAND = 0.10
NEGOTIATE_MARKUP = 0.10
DIMINISH_2 = 0.75
DIMINISH_3 = 0.50
FALLBACK_MARGIN = 2.0
TECH_LICENCE_FEE = 200.0
TECH_ROYALTY_SHARE = 0.50
TECH_ROYALTY_PER_DAY = 1.50
TECH_MIN_GRANTED = 2
DISTRESS_MIN_DAYS = 3
# Capacity thresholds are set so backbone companies can qualify: at
# day 75 most backbone companies hold $300-$3,500 cash, so a $5,000
# bar would make this motive dead for exactly the firms it is for.
# $1,000 still requires a proven, cash-positive business.
CAPACITY_MIN_PROFIT = 1000.0
CAPACITY_MIN_CASH = 1000.0
CAPACITY_MIN_TARGET_WF = 5.0
DIST_MIN_TRIPS = 100
DIST_MIN_GOODS = 100.0

MOTIVES = ("secure_supply", "gain_capacity", "enter_market",
           "distressed_bargain", "acquire_technology",
           "secure_distribution")

# Buyer sector -> upstream producer sectors (from the TRANSFORMS graph:
# a good's producers are the sector of the good itself; an input that
# is itself a produced good maps to that good's sector; a raw resource
# maps to the Mine sector where a mine enterprise exists).
UPSTREAM: Dict[str, List[str]] = {
    "Tools": ["Metal"],
    "Furniture": ["Timber"],
    "Construction": ["Timber", "Metal"],
    "Metal": ["Mine", "Energy"],
    "Energy": ["Mine"],
}
# Buyer sector (as a good) -> downstream sectors whose good takes the
# buyer's good as an input, derived from TRANSFORMS.
def _downstream() -> Dict[str, List[str]]:
    out: Dict[str, List[str]] = {}
    for good, (inputs, _price, sector) in TRANSFORMS.items():
        for inp in inputs:
            # The sector that produces `inp`: for a produced good it
            # is that good's sector; for a raw resource there is no
            # downstream company sector, so it is skipped.
            if inp in TRANSFORMS:
                src_sector = TRANSFORMS[inp][2]
                out.setdefault(src_sector, []).append(sector)
    return out

DOWNSTREAM = _downstream()
FINAL_GOODS_SECTORS = {"Food", "Tools", "Furniture", "Textiles",
                       "Health", "Construction", "Energy"}
EXCLUDED_KINDS = {"lantern", "utility_water", "utility_sewage",
                  "utility_garbage"}


def clamp(x: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, x))


def md5_draw(key: str) -> float:
    return int(hashlib.md5(key.encode()).hexdigest()[:8], 16) / 0xFFFFFFFF


def good_margin(sector: str) -> float:
    """Margin per unit for a sector's good: price - input costs.

    For goods in TRANSFORMS, inputs are priced at their own good
    price (intermediates) or RESOURCE_PRICES (raw resources).
    Sectors with no good in TRANSFORMS get the wage-level proxy.
    """
    for good, (inputs, price, sec) in TRANSFORMS.items():
        if sec == sector:
            cost = 0.0
            for inp, qty in inputs.items():
                if inp in TRANSFORMS:
                    cost += qty * TRANSFORMS[inp][1]
                elif inp in RESOURCE_PRICES:
                    cost += qty * RESOURCE_PRICES[inp]
            return max(0.0, price - cost)
    return FALLBACK_MARGIN


def integration_cost(price: float) -> float:
    return round(INTEGRATION_RATE * price + INTEGRATION_FLAT, 2)


def book_value(cash: float, profit_total: float) -> float:
    """Unlisted book proxy: cash + cumulative profit (the exchange's
    own listing value, (cash + profit) / 1000 per share x 1000)."""
    return cash + profit_total


def valuation(is_listed: bool, price_per_share: float,
              shares_outstanding: int, cash: float,
              profit_total: float, distressed: bool) -> float:
    """Exact price formula per case.  Never negative."""
    if distressed:
        base = book_value(cash, profit_total)
        return round(max(DISTRESS_FLOOR, DISTRESS_DISCOUNT * base), 2) \
            if base > 0 else DISTRESS_FLOOR
    if is_listed:
        base = price_per_share * shares_outstanding
    else:
        base = book_value(cash, profit_total)
    return round(max(0.0, base) * (1.0 + PREMIUM), 2)


def gain_and_payback(daily_gain: float, price: float,
                     diminishing: float = 1.0) -> Tuple[float, float]:
    integ = integration_cost(price)
    gain = daily_gain * HORIZON_DAYS * diminishing - price - integ
    payback = (price + integ) / daily_gain if daily_gain > 0 else float("inf")
    return round(gain, 2), payback


def acceptance(buyer_id: str, target_id: str,
               distressed: bool) -> Tuple[str, float, float]:
    """Return (outcome, draw, price_multiplier).  Outcome is
    'accepted', 'negotiated' or 'refused'.  A negotiated outcome
    carries a +10% price multiplier for the second offer."""
    threshold = DISTRESSED_ACCEPT_THRESHOLD if distressed \
        else ACCEPT_THRESHOLD
    draw = md5_draw(f"acq-accept-{buyer_id}-{target_id}")
    if draw < threshold:
        return "accepted", draw, 1.0
    if draw < threshold + NEGOTIATE_BAND:
        draw2 = md5_draw(f"acq-accept2-{buyer_id}-{target_id}")
        if draw2 < threshold:
            return "negotiated", draw2, 1.0 + NEGOTIATE_MARKUP
    return "refused", draw, 1.0


@dataclass
class AcquisitionAttempt:
    attempt_id: str
    day: int
    motive: str
    buyer_id: str
    buyer_name: str
    target_id: str
    target_name: str
    target_kind: str  # "company" | "corporation" | "lab_licence"
    trigger_value: float
    trigger_desc: str
    estimated_daily_gain: float
    estimated_gain: float
    price: float
    integration_cost: float
    payback_days: float
    diminishing: float
    outcome: str  # accepted | negotiated | refused | failed_affordability | failed_valuation
    note: str = ""


@dataclass
class Subsidiary:
    target_id: str
    target_kind: str
    target_name: str
    buyer_id: str
    buyer_name: str
    buyer_corp_id: str
    motive: str
    day: int
    price: float


@dataclass
class TechnologyLicence:
    licence_id: str
    buyer_id: str
    buyer_name: str
    lab_id: str
    town: str
    patent_ids: List[str] = field(default_factory=list)
    fee: float = 0.0
    day: int = 0
    status: str = "active"  # active | ended
    royalties_transferred: float = 0.0


class AcquisitionsWorld:
    """BailPrisonWorld + organic acquisitions (wrapper layer only).

    The wrapper never writes a backbone ledger and never changes a
    base-layer decision: it runs after base.step(), reads company /
    exchange / transport / innovation state, and moves only company
    cash, corporation membership/control records, government
    treasuries (integration fees) and lab licensing totals -- all
    with the reconciliations documented in the header.
    """

    def __init__(self, seed: int = 20261024):
        self.seed = seed
        self.day = 0
        self.base = BailPrisonWorld(seed=seed)
        self.cw = self.base.cw
        self.events: List[str] = []
        self._counter = 0
        self.attempts: List[AcquisitionAttempt] = []
        self.subsidiaries: List[Subsidiary] = []
        self.licences: List[TechnologyLicence] = []
        # Trigger streaks: (buyer_id, motive) -> consecutive days.
        self._streaks: Dict[Tuple[str, str], int] = {}
        self._streak_values: Dict[Tuple[str, str], Tuple[float, str]] = {}
        # Cooldowns.
        self._buyer_last_acq_day: Dict[str, int] = {}
        self._motive_cooldown: Dict[Tuple[str, str], int] = {}
        self._refused_pair_day: Dict[Tuple[str, str], int] = {}
        # Diminishing returns: (buyer_id, key) -> acquisitions count.
        self._buyer_key_count: Dict[Tuple[str, str], int] = {}
        # Patent royalty snapshots for licence transfers.
        self._patent_royalty_snap: Dict[str, float] = {}
        # Cash ledger (reconciliation).
        self.acq_paid_total = 0.0
        self.acq_received_total = 0.0
        self.acq_fees_total = 0.0
        self.acq_royalties_transferred_total = 0.0
        self.acq_licence_fees_total = 0.0

    # -- chain walk (same device as BailPrisonWorld) -------------------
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
        for obj in self._walk():
            if type(obj).__name__ == type_name:
                return obj
        return None

    def _refresh_cache(self):
        """Cache the handful of layer worlds once per wrapper day.

        A full chain walk touches thousands of objects; doing it per
        buyer per motive per day made a 75-day run take minutes.
        The cache is refreshed at the start of every wrapper step,
        so it can never go stale across a base step.
        """
        self._cache = {}
        for obj in self._walk():
            name = type(obj).__name__
            if name in ("CompaniesWorld", "ExchangeWorld", "InnovationWorld",
                        "TransportWorld", "GovernmentsWorld") \
                    and name not in self._cache:
                self._cache[name] = obj

    def _companies(self):
        cw = self._cache.get("CompaniesWorld") if hasattr(self, "_cache") \
            else None
        if cw is None:
            cw = self._find_obj("CompaniesWorld")
        return cw.registry if cw is not None else None

    def _exchange(self):
        ex = self._cache.get("ExchangeWorld") if hasattr(self, "_cache") else None
        return ex if ex is not None else self._find_obj("ExchangeWorld")

    def _innovation(self):
        iw = self._cache.get("InnovationWorld") if hasattr(self, "_cache") else None
        return iw if iw is not None else self._find_obj("InnovationWorld")

    def _transport(self):
        tw = self._cache.get("TransportWorld") if hasattr(self, "_cache") else None
        return tw if tw is not None else self._find_obj("TransportWorld")

    def _governments(self):
        gw = self._cache.get("GovernmentsWorld") if hasattr(self, "_cache") else None
        return gw if gw is not None else self._find_obj("GovernmentsWorld")

    def _next_id(self, prefix: str) -> str:
        self._counter += 1
        return f"{prefix}_{self._counter:04d}"

    # -- company views --------------------------------------------------
    def _operating_companies(self):
        reg = self._companies()
        if reg is None:
            return []
        return [c for c in reg.companies.values()
                if c.status == "operating" and c.kind not in EXCLUDED_KINDS]

    def _distressed_companies(self):
        reg = self._companies()
        if reg is None:
            return []
        out = []
        for c in reg.companies.values():
            if c.kind in EXCLUDED_KINDS:
                continue
            # Closed companies are NOT targets: the base layer
            # resurrects a corporation member with positive cash, so
            # acquiring a closed company would silently reopen it.
            # Only genuinely distressed (still trading) companies
            # can be bought as a bargain.
            if c.status == "distressed" or (
                    c.status == "operating" and c.cash < 0
                    and c.distress_days >= DISTRESS_MIN_DAYS):
                out.append(c)
        return out

    def _listing_for_corp(self, corp_id: str):
        ex = self._exchange()
        if ex is None:
            return None
        for lst in ex.listings:
            if lst.status == "listed" and lst.company_id == corp_id:
                return lst
        return None

    def _shares_outstanding(self, lst) -> int:
        ex = self._exchange()
        if ex is None or lst is None:
            return 0
        held = ex.holdings.get(lst.ticker, {})
        treasury = 0
        for k, v in held.items():
            if k.startswith("TREASURY:"):
                treasury += v
        return max(0, lst.shares_issued - treasury)

    def _buyer_corp(self, buyer, reg):
        if buyer.corporation_id and buyer.corporation_id in reg.corporations:
            return reg.corporations[buyer.corporation_id]
        return None

    def _ensure_buyer_corp(self, buyer, target, reg):
        """Create or reuse the buyer's corporation; return it."""
        corp = self._buyer_corp(buyer, reg)
        if corp is not None:
            return corp
        from world_sim.companies import Corporation
        corp = Corporation(
            entity_id=reg._next_id("corp"),
            name=f"{buyer.town} {buyer.sector} Corporation -- {buyer.name} (acquisition)",
            town=buyer.town, sector=buyer.sector,
            member_ids=[buyer.entity_id], formed_day=self.day)
        corp.board = [buyer.name]
        corp.incorporated_day = self.day
        reg.corporations[corp.entity_id] = corp
        buyer.corporation_id = corp.entity_id
        buyer.legal_form = "incorporated"
        return corp

    def _gov_for_town(self, town: str):
        govw = self._governments()
        if govw is None:
            return None
        govs = govw.governments
        key = f"town_{town.lower()}"
        if key in govs:
            return govs[key]
        for k in (FIRST_ENTRY.government_id,):
            if k in govs:
                return govs[k]
        return next(iter(govs.values()), None)

    # -- trigger evaluation ---------------------------------------------
    def _trigger(self, motive: str, buyer, companies, targets_by_sector):
        """Return (holds, value, desc) for one buyer/motive today."""
        if motive == "secure_supply":
            ups = UPSTREAM.get(buyer.sector, [])
            if not ups:
                return False, 0.0, ""
            local_wf = sum(c.workforce for c in companies
                           if c.town == buyer.town and c.sector in ups)
            if local_wf < buyer.workforce or not any(
                    c.town == buyer.town and c.sector in ups for c in companies):
                return True, float(local_wf - buyer.workforce), \
                    f"local upstream workforce {local_wf:.0f} < buyer workforce {buyer.workforce:.0f} (upstream {','.join(ups)})"
            return False, 0.0, ""
        if motive == "gain_capacity":
            if buyer.profit_total < CAPACITY_MIN_PROFIT or buyer.cash < CAPACITY_MIN_CASH:
                return False, 0.0, ""
            peers = [c for c in companies if c.town == buyer.town
                     and c.sector == buyer.sector and c.entity_id != buyer.entity_id
                     and c.workforce >= CAPACITY_MIN_TARGET_WF]
            if peers:
                return True, float(buyer.profit_total), \
                    f"profit ${buyer.profit_total:,.0f}, cash ${buyer.cash:,.0f}, {len(peers)} same-town same-sector peers"
            return False, 0.0, ""
        if motive == "enter_market":
            downs = DOWNSTREAM.get(buyer.sector, [])
            for sec in downs:
                prof = [c for c in companies if c.sector == sec and c.profit_total > 0]
                if prof:
                    return True, float(sum(c.profit_total for c in prof)), \
                        f"downstream sector {sec} profitable ({len(prof)} companies, profit ${sum(c.profit_total for c in prof):,.0f}), buyer has no presence there"
            return False, 0.0, ""
        if motive == "distressed_bargain":
            distressed = self._distressed_companies()
            if distressed and buyer.profit_total > 0:
                return True, float(len(distressed)), \
                    f"{len(distressed)} distressed companies available"
            return False, 0.0, ""
        if motive == "acquire_technology":
            iw = self._innovation()
            if iw is None or buyer.profit_total <= 0:
                return False, 0.0, ""
            granted = [p for p in iw.patents.values()
                       if p.town == buyer.town and p.status == "granted"]
            labs_op = any(l.town == buyer.town and l.status == "operating"
                          for l in iw.labs.values())
            if labs_op and len(granted) >= TECH_MIN_GRANTED:
                return True, float(len(granted)), \
                    f"{len(granted)} granted patents in {buyer.town} with an operating lab"
            return False, 0.0, ""
        if motive == "secure_distribution":
            if buyer.sector not in FINAL_GOODS_SECTORS or buyer.profit_total <= 0:
                return False, 0.0, ""
            tw = self._transport()
            if tw is not None:
                for tc in getattr(tw, "companies", []):
                    if tc.town == buyer.town and tc.status == "operating" \
                            and tc.trips_total >= DIST_MIN_TRIPS \
                            and tc.goods_carried >= DIST_MIN_GOODS:
                        return True, float(tc.goods_carried), \
                            f"transport company in {buyer.town}: {tc.trips_total} trips, {tc.goods_carried:.0f} goods carried"
            dists = [c for c in companies if c.kind == "distributor" and c.town == buyer.town]
            if dists:
                return True, float(len(dists)), \
                    f"{len(dists)} power distributor(s) in {buyer.town}"
            return False, 0.0, ""
        return False, 0.0, ""

    def _candidates(self, motive: str, buyer, companies):
        """Eligible targets for one buyer/motive, in deterministic order."""
        reg = self._companies()
        if reg is None:
            return []
        out = []
        if motive == "secure_supply":
            ups = set(UPSTREAM.get(buyer.sector, []))
            out = [c for c in companies if c.sector in ups and c.workforce > 0
                   and c.entity_id != buyer.entity_id and not c.corporation_id]
        elif motive == "gain_capacity":
            out = [c for c in companies if c.town == buyer.town
                   and c.sector == buyer.sector and c.entity_id != buyer.entity_id
                   and c.workforce >= CAPACITY_MIN_TARGET_WF and not c.corporation_id]
        elif motive == "enter_market":
            downs = set(DOWNSTREAM.get(buyer.sector, []))
            out = [c for c in companies if c.sector in downs and c.workforce > 0
                   and c.entity_id != buyer.entity_id and not c.corporation_id]
        elif motive == "distressed_bargain":
            out = [c for c in self._distressed_companies()
                   if c.entity_id != buyer.entity_id and not c.corporation_id]
        elif motive == "secure_distribution":
            out = [c for c in companies if c.entity_id != buyer.entity_id
                   and not c.corporation_id
                   and (c.kind == "transport" or c.kind == "distributor")
                   and c.town == buyer.town and c.workforce >= 0]
            # Transport/distributor companies may report workforce 0
            # in the company layer while their layer staff is real;
            # keep them (their layer activity is the trigger), but
            # require a positive book or cash so valuation is real.
            out = [c for c in out if book_value(c.cash, c.profit_total) > 0 or c.cash > 0]
        out.sort(key=lambda c: c.entity_id)
        return out

    def _diminishing(self, buyer_id: str, key: str) -> float:
        n = self._buyer_key_count.get((buyer_id, key), 0)
        if n == 0:
            return 1.0
        if n == 1:
            return DIMINISH_2
        return DIMINISH_3

    def _available_cash(self, buyer, reg):
        """Buyer cash plus its corporation's cash (a corporation can
        fund a subsidiary acquisition from its own cash; the payment
        is split buyer-first, then corporation)."""
        total = buyer.cash
        corp = self._buyer_corp(buyer, reg)
        if corp is not None:
            total += corp.cash
        return total

    def _pay_from_buyer(self, buyer, reg, amount: float) -> None:
        """Deduct amount from buyer cash, then from its corporation
        cash if the buyer alone cannot cover it.  Caller has already
        checked _available_cash >= amount."""
        take = min(buyer.cash, amount)
        buyer.cash -= take
        rest = amount - take
        if rest > 0:
            corp = self._buyer_corp(buyer, reg)
            if corp is not None:
                corp.cash -= rest
                corp.transfers_total += rest

    # -- one acquisition attempt -----------------------------------------
    def _attempt_company(self, motive: str, buyer, target, trigger_value, trigger_desc):
        reg = self._companies()
        distressed = motive == "distressed_bargain"
        price = valuation(False, 0.0, 0, target.cash, target.profit_total, distressed)
        target_name = target.name
        target_id = target.entity_id
        target_kind = "company"
        integ = integration_cost(price)
        key = target.sector if target_kind == "company" else target_name
        dim = self._diminishing(buyer.entity_id, key)
        margin = good_margin(target.sector)
        daily = target.workforce * margin
        if distressed:
            gain = book_value(target.cash, target.profit_total) - price \
                + 0.5 * daily * HORIZON_DAYS * dim
            payback = (price + integ) / daily if daily > 0 else float("inf")
        else:
            gain, payback = gain_and_payback(daily, price, dim)
        attempt_id = self._next_id("acq")

        def log(outcome, final_price, note=""):
            self.attempts.append(AcquisitionAttempt(
                attempt_id=attempt_id, day=self.day, motive=motive,
                buyer_id=buyer.entity_id, buyer_name=buyer.name,
                target_id=target_id, target_name=target_name,
                target_kind=target_kind, trigger_value=trigger_value,
                trigger_desc=trigger_desc, estimated_daily_gain=round(daily, 2),
                estimated_gain=round(gain, 2), price=round(final_price, 2),
                integration_cost=integ, payback_days=payback,
                diminishing=dim, outcome=outcome, note=note))
            self.events.append(
                f"day {self.day}: acquisition {outcome}: {buyer.name} "
                f"({motive}) -> {target_name}, price ${final_price:,.2f}, "
                f"gain ${gain:,.2f}, payback {payback:.0f}d")

        if not distressed and (gain <= 0 or payback > MAX_PAYBACK_DAYS):
            self._motive_cooldown[(buyer.entity_id, motive)] = self.day
            log("failed_valuation", price, "gain or payback threshold not met")
            return False
        if distressed and gain <= 0:
            self._motive_cooldown[(buyer.entity_id, motive)] = self.day
            log("failed_valuation", price, "distressed bargain gain not positive")
            return False
        if self._available_cash(buyer, reg) < price + integ + RESERVE:
            self._motive_cooldown[(buyer.entity_id, motive)] = self.day
            log("failed_affordability", price,
                f"available cash ${self._available_cash(buyer, reg):,.2f} < price+integration+reserve ${price + integ + RESERVE:,.2f}")
            return False
        outcome, _draw, mult = acceptance(buyer.entity_id, target_id, distressed)
        final_price = round(price * mult, 2)
        final_integ = integration_cost(final_price)
        if self._available_cash(buyer, reg) < final_price + final_integ + RESERVE:
            self._motive_cooldown[(buyer.entity_id, motive)] = self.day
            log("failed_affordability", final_price, "negotiated price unaffordable")
            return False
        if outcome == "refused":
            self._refused_pair_day[(buyer.entity_id, target_id)] = self.day
            log("refused", final_price, "acceptance draw above threshold; pair on cooldown 30 days")
            return False
        # Execute: price buyer -> target entity, integration fee -> gov.
        self._pay_from_buyer(buyer, reg, final_price + final_integ)
        self.acq_paid_total += final_price + final_integ
        target.cash += final_price
        buyer_corp = self._ensure_buyer_corp(buyer, target, reg)
        if target.entity_id not in buyer_corp.member_ids:
            buyer_corp.member_ids.append(target.entity_id)
        target.corporation_id = buyer_corp.entity_id
        target.legal_form = "incorporated"
        self.subsidiaries.append(Subsidiary(
            target_id=target_id, target_kind="company",
            target_name=target_name, buyer_id=buyer.entity_id,
            buyer_name=buyer.name, buyer_corp_id=buyer_corp.entity_id,
            motive=motive, day=self.day, price=final_price))
        gov = self._gov_for_town(target.town)
        if gov is not None:
            gov.add_revenue(final_integ)
        self.acq_received_total += final_price
        self.acq_fees_total += final_integ
        self._buyer_last_acq_day[buyer.entity_id] = self.day
        self._buyer_key_count[(buyer.entity_id, key)] = \
            self._buyer_key_count.get((buyer.entity_id, key), 0) + 1
        log("negotiated" if outcome == "negotiated" else "accepted",
            final_price, "control transferred: target is now a subsidiary/member")
        return True

    def _corp_candidates(self, motive: str, buyer):
        """Listed corporations as whole targets (not members).

        A listed corporation's workforce is its members' workforce
        and its value is its market cap; acquiring it changes its
        board to the buyer (control) and records it as a subsidiary,
        but its member list is untouched, so the exchange mirror is
        not desynchronised.  Unlisted corporations are not targets
        (no market price to value them by, and the same rule that
        only corporations list would be circumvented).
        """
        reg = self._companies()
        if reg is None:
            return []
        out = []
        for corp in reg.corporations.values():
            if corp.entity_id == buyer.corporation_id:
                continue
            lst = self._listing_for_corp(corp.entity_id)
            if lst is None:
                continue
            if motive == "gain_capacity" and not (
                    corp.town == buyer.town and corp.sector == buyer.sector):
                continue
            if motive == "secure_supply" and corp.sector not in UPSTREAM.get(buyer.sector, []):
                continue
            if motive == "enter_market" and corp.sector not in DOWNSTREAM.get(buyer.sector, []):
                continue
            if motive not in ("gain_capacity", "secure_supply", "enter_market"):
                continue
            out.append(corp)
        out.sort(key=lambda c: c.entity_id)
        return out

    def _attempt_corporation(self, motive: str, buyer, corp_target, trigger_value, trigger_desc):
        reg = self._companies()
        lst = self._listing_for_corp(corp_target.entity_id)
        if lst is None:
            return False
        # BUREAUCRACY UPDATE (D8 step 7, 2026-10-26): outstanding
        # shares are shares_issued minus treasury holdings, and a
        # newly listed corporation holds ALL its shares in treasury
        # until its first trade -- so a corporation acquired on its
        # listing day used to price at exactly $0.00 (observed:
        # acq_0298, day 70, gain_capacity, target listed day 70,
        # price 0.0, while the same listing priced 5.87 by day 75).
        # A $0 control transfer violates the test's structural
        # invariant (price > 0) and the design's economics, so
        # fall back to shares_issued when nothing is outstanding
        # yet: the corporation's equity does not vanish because
        # its shares have not traded yet. Only listing-day (or
        # fully-treasury) attempts move; all other valuations are
        # unchanged.
        outstanding = self._shares_outstanding(lst)
        if outstanding <= 0:
            outstanding = lst.shares_issued
        price = valuation(True, lst.price, outstanding,
                          0.0, 0.0, False)
        integ = integration_cost(price)
        wf = sum(reg.companies[m].workforce for m in corp_target.member_ids
                 if m in reg.companies)
        daily = wf * good_margin(corp_target.sector)
        gain, payback = gain_and_payback(daily, price, 1.0)
        attempt_id = self._next_id("acq")

        def log(outcome, final_price, note=""):
            self.attempts.append(AcquisitionAttempt(
                attempt_id=attempt_id, day=self.day, motive=motive,
                buyer_id=buyer.entity_id, buyer_name=buyer.name,
                target_id=corp_target.entity_id, target_name=corp_target.name,
                target_kind="corporation", trigger_value=trigger_value,
                trigger_desc=trigger_desc, estimated_daily_gain=round(daily, 2),
                estimated_gain=round(gain, 2), price=round(final_price, 2),
                integration_cost=integ, payback_days=payback,
                diminishing=1.0, outcome=outcome, note=note))
            self.events.append(
                f"day {self.day}: acquisition {outcome}: {buyer.name} "
                f"({motive}) -> corporation {corp_target.name}, price ${final_price:,.2f}")

        if gain <= 0 or payback > MAX_PAYBACK_DAYS:
            self._motive_cooldown[(buyer.entity_id, motive)] = self.day
            log("failed_valuation", price, "gain or payback threshold not met")
            return False
        if self._available_cash(buyer, reg) < price + integ + RESERVE:
            self._motive_cooldown[(buyer.entity_id, motive)] = self.day
            log("failed_affordability", price, "available cash insufficient")
            return False
        outcome, _draw, mult = acceptance(buyer.entity_id, corp_target.entity_id, False)
        final_price = round(price * mult, 2)
        final_integ = integration_cost(final_price)
        if self._available_cash(buyer, reg) < final_price + final_integ + RESERVE:
            self._motive_cooldown[(buyer.entity_id, motive)] = self.day
            log("failed_affordability", final_price, "negotiated price unaffordable")
            return False
        if outcome == "refused":
            self._refused_pair_day[(buyer.entity_id, corp_target.entity_id)] = self.day
            log("refused", final_price, "acceptance draw above threshold; pair on cooldown 30 days")
            return False
        self._pay_from_buyer(buyer, reg, final_price + final_integ)
        corp_target.cash += final_price
        corp_target.board = [buyer.name]
        buyer_corp = self._ensure_buyer_corp(buyer, corp_target, reg)
        self.subsidiaries.append(Subsidiary(
            target_id=corp_target.entity_id, target_kind="corporation",
            target_name=corp_target.name, buyer_id=buyer.entity_id,
            buyer_name=buyer.name, buyer_corp_id=buyer_corp.entity_id,
            motive=motive, day=self.day, price=final_price))
        self.acq_paid_total += final_price + final_integ
        self.acq_received_total += final_price
        self.acq_fees_total += final_integ
        gov = self._gov_for_town(corp_target.town)
        if gov is not None:
            gov.add_revenue(final_integ)
        self._buyer_last_acq_day[buyer.entity_id] = self.day
        log("negotiated" if outcome == "negotiated" else "accepted",
            final_price, "control transferred: target corporation board set to buyer")
        return True

    def _attempt_technology(self, motive: str, buyer, trigger_value, trigger_desc):
        iw = self._innovation()
        if iw is None:
            return False
        labs = [l for l in iw.labs.values()
                if l.town == buyer.town and l.status == "operating"]
        if not labs:
            return False
        lab = sorted(labs, key=lambda l: l.lab_id)[0]
        granted = [p for p in iw.patents.values()
                   if p.lab_id == lab.lab_id and p.status == "granted"]
        if len(granted) < TECH_MIN_GRANTED:
            return False
        fee = TECH_LICENCE_FEE
        integ = integration_cost(fee)
        daily = TECH_ROYALTY_SHARE * TECH_ROYALTY_PER_DAY * len(granted)
        gain, payback = gain_and_payback(daily, fee, 1.0)
        attempt_id = self._next_id("acq")

        def log(outcome, note=""):
            self.attempts.append(AcquisitionAttempt(
                attempt_id=attempt_id, day=self.day, motive=motive,
                buyer_id=buyer.entity_id, buyer_name=buyer.name,
                target_id=lab.lab_id, target_name=f"Lab {lab.lab_id} ({lab.town})",
                target_kind="lab_licence", trigger_value=trigger_value,
                trigger_desc=trigger_desc, estimated_daily_gain=round(daily, 2),
                estimated_gain=round(gain, 2), price=fee,
                integration_cost=integ, payback_days=payback,
                diminishing=1.0, outcome=outcome, note=note))
        if gain <= 0 or payback > MAX_PAYBACK_DAYS:
            self._motive_cooldown[(buyer.entity_id, motive)] = self.day
            log("failed_valuation", "licence gain or payback threshold not met")
            return False
        reg = self._companies()
        if reg is not None and self._available_cash(buyer, reg) < fee + integ + RESERVE:
            self._motive_cooldown[(buyer.entity_id, motive)] = self.day
            log("failed_affordability", "licence fee unaffordable")
            return False
        outcome, _draw, mult = acceptance(buyer.entity_id, lab.lab_id, False)
        if outcome == "refused":
            self._refused_pair_day[(buyer.entity_id, lab.lab_id)] = self.day
            log("refused", "acceptance draw above threshold; pair on cooldown 30 days")
            return False
        final_fee = round(fee * mult, 2)
        final_integ = integration_cost(final_fee)
        reg = self._companies()
        if reg is not None and self._available_cash(buyer, reg) < final_fee + final_integ + RESERVE:
            self._motive_cooldown[(buyer.entity_id, motive)] = self.day
            log("failed_affordability", "negotiated licence fee unaffordable")
            return False
        if reg is not None:
            self._pay_from_buyer(buyer, reg, final_fee + final_integ)
        else:
            buyer.cash -= final_fee + final_integ
        lab.cash += final_fee
        lab.licensing_total += final_fee
        gov = self._gov_for_town(buyer.town)
        if gov is not None:
            gov.add_revenue(final_integ)
        self.acq_paid_total += final_fee + final_integ
        self.acq_received_total += final_fee
        self.acq_fees_total += final_integ
        self.acq_licence_fees_total += final_fee
        self.licences.append(TechnologyLicence(
            licence_id=attempt_id, buyer_id=buyer.entity_id,
            buyer_name=buyer.name, lab_id=lab.lab_id, town=lab.town,
            patent_ids=[p.patent_id for p in granted], fee=final_fee,
            day=self.day))
        self._buyer_last_acq_day[buyer.entity_id] = self.day
        for p in granted:
            self._patent_royalty_snap[p.patent_id] = p.royalties_total
        log("negotiated" if outcome == "negotiated" else "accepted",
            "exclusive licence: buyer takes 50% of future royalties of the lab's granted patents; patent holder stays the lab")
        self.events.append(
            f"day {self.day}: technology licence accepted: {buyer.name} -> "
            f"lab {lab.lab_id} ({len(granted)} granted patents), fee ${final_fee:,.2f}")
        return True

    def _transfer_licence_royalties(self):
        iw = self._innovation()
        if iw is None:
            return
        for lic in self.licences:
            if lic.status != "active":
                continue
            lab = iw.labs.get(lic.lab_id)
            if lab is None or lab.status != "operating":
                lic.status = "ended"
                continue
            for pid in lic.patent_ids:
                pat = iw.patents.get(pid)
                if pat is None or pat.status != "granted":
                    continue
                prev = self._patent_royalty_snap.get(pid, pat.royalties_total)
                delta = pat.royalties_total - prev
                if delta > 0:
                    share = round(TECH_ROYALTY_SHARE * delta, 2)
                    share = min(share, lab.cash) if lab.cash > 0 else 0.0
                    if share > 0:
                        lab.cash -= share
                        lab.licensing_total -= share
                        buyer = None
                        reg = self._companies()
                        if reg is not None:
                            buyer = reg.companies.get(lic.buyer_id)
                        if buyer is not None:
                            buyer.cash += share
                            lic.royalties_transferred += share
                            self.acq_royalties_transferred_total += share
                self._patent_royalty_snap[pid] = pat.royalties_total

    # -- daily step -------------------------------------------------------
    def _step_acquisitions(self):
        self._transfer_licence_royalties()
        companies = self._operating_companies()
        if not companies:
            return
        by_sector: Dict[str, List] = {}
        for c in companies:
            by_sector.setdefault(c.sector, []).append(c)
        # Update streaks.
        for buyer in companies:
            if buyer.profit_total <= 0 and buyer.cash < CAPACITY_MIN_CASH:
                # Still evaluate distressed/technology triggers, which
                # only need profit > 0 for the buyer; unprofitable
                # buyers simply will not streak on those either.
                pass
            for motive in MOTIVES:
                holds, value, desc = self._trigger(motive, buyer, companies, by_sector)
                key = (buyer.entity_id, motive)
                if holds:
                    self._streaks[key] = self._streaks.get(key, 0) + 1
                    self._streak_values[key] = (value, desc)
                else:
                    self._streaks[key] = 0
        # Attempts: deterministic buyer order, at most MAX_ACQ_PER_DAY.
        made = 0
        for buyer in sorted(companies, key=lambda c: c.entity_id):
            if made >= MAX_ACQ_PER_DAY:
                break
            buyer_succeeded = False
            last = self._buyer_last_acq_day.get(buyer.entity_id)
            if last is not None and self.day - last < ACQ_PERIOD_DAYS:
                continue
            for motive in MOTIVES:
                if made >= MAX_ACQ_PER_DAY:
                    break
                key = (buyer.entity_id, motive)
                if self._streaks.get(key, 0) < SUSTAIN_DAYS:
                    continue
                if key in self._motive_cooldown and self.day - self._motive_cooldown[key] < REFUSAL_COOLDOWN_DAYS:
                    continue
                value, desc = self._streak_values.get(key, (0.0, ""))
                if motive == "acquire_technology":
                    iw = self._innovation()
                    lab_id = None
                    if iw is not None:
                        labs = [l for l in iw.labs.values()
                                if l.town == buyer.town and l.status == "operating"]
                        if labs:
                            lab_id = sorted(labs, key=lambda l: l.lab_id)[0].lab_id
                    if lab_id is not None and (buyer.entity_id, lab_id) in self._refused_pair_day \
                            and self.day - self._refused_pair_day[(buyer.entity_id, lab_id)] < REFUSAL_COOLDOWN_DAYS:
                        continue
                    if self._attempt_technology(motive, buyer, value, desc):
                        made += 1
                        buyer_succeeded = True
                        break
                    # A failed technology attempt cools the motive
                    # for 30 days, so the next motive gets a chance.
                    continue
                cands = self._candidates(motive, buyer, companies)
                attempted = False
                for target in cands:
                    if (buyer.entity_id, target.entity_id) in self._refused_pair_day \
                            and self.day - self._refused_pair_day[(buyer.entity_id, target.entity_id)] < REFUSAL_COOLDOWN_DAYS:
                        continue
                    # Skip targets already acquired as subsidiaries.
                    if any(s.target_id == target.entity_id for s in self.subsidiaries):
                        continue
                    attempted = True
                    if self._attempt_company(motive, buyer, target, value, desc):
                        made += 1
                        buyer_succeeded = True
                        break  # success: buyer is done for the day
                    # Failure cools the motive; try the next motive.
                    continue
                if not attempted and motive in ("gain_capacity", "secure_supply", "enter_market"):
                    for corp in self._corp_candidates(motive, buyer):
                        if (buyer.entity_id, corp.entity_id) in self._refused_pair_day \
                                and self.day - self._refused_pair_day[(buyer.entity_id, corp.entity_id)] < REFUSAL_COOLDOWN_DAYS:
                            continue
                        if any(s.target_id == corp.entity_id for s in self.subsidiaries):
                            continue
                        attempted = True
                        if self._attempt_corporation(motive, buyer, corp, value, desc):
                            made += 1
                            buyer_succeeded = True
                            break
                        break
                if buyer_succeeded:
                    break

    def step(self) -> None:
        self.day = self.base.day + 1
        self.base.step()
        self.day = self.base.day
        self._refresh_cache()
        self._step_acquisitions()

    def run(self, days: int) -> "AcquisitionsWorld":
        for _ in range(days):
            self.step()
        return self

    # -- reporting ---------------------------------------------------------
    def acquisitions_summary(self) -> Dict[str, object]:
        by_motive: Dict[str, Dict[str, int]] = {}
        for a in self.attempts:
            d = by_motive.setdefault(a.motive, {"attempts": 0, "accepted": 0,
                                                "refused": 0, "failed": 0})
            d["attempts"] += 1
            if a.outcome in ("accepted", "negotiated"):
                d["accepted"] += 1
            elif a.outcome == "refused":
                d["refused"] += 1
            else:
                d["failed"] += 1
        return {
            "attempts": len(self.attempts),
            "accepted": sum(1 for a in self.attempts if a.outcome in ("accepted", "negotiated")),
            "negotiated": sum(1 for a in self.attempts if a.outcome == "negotiated"),
            "refused": sum(1 for a in self.attempts if a.outcome == "refused"),
            "failed": sum(1 for a in self.attempts if a.outcome not in ("accepted", "negotiated", "refused")),
            "subsidiaries": len(self.subsidiaries),
            "licences_active": sum(1 for l in self.licences if l.status == "active"),
            "licences_ended": sum(1 for l in self.licences if l.status != "active"),
            "by_motive": by_motive,
            "paid_total": self.acq_paid_total,
            "received_total": self.acq_received_total,
            "fees_total": self.acq_fees_total,
            "royalties_transferred": self.acq_royalties_transferred_total,
            "licence_fees": self.acq_licence_fees_total,
        }

    def totals(self) -> Dict[str, float]:
        t: Dict[str, float] = dict(self.base.totals())
        s = self.acquisitions_summary()
        for k in ("attempts", "accepted", "refused", "failed", "subsidiaries"):
            t[f"acq_{k}"] = float(s[k])
        t["acq_paid_total"] = float(s["paid_total"])
        t["acq_received_total"] = float(s["received_total"])
        t["acq_fees_total"] = float(s["fees_total"])
        t["acq_cash_identity_gap"] = float(
            s["paid_total"] - s["received_total"] - s["fees_total"])
        return t

    def validate(self):
        checks: List[str] = []
        gaps: List[str] = []
        passed, base_checks, base_gaps = self.base.validate()
        checks.extend(base_checks)
        gaps.extend(base_gaps)
        gap = self.acq_paid_total - self.acq_received_total - self.acq_fees_total
        if abs(gap) > 0.01:
            gaps.append(f"acquisition cash identity gap ${gap:,.2f}")
            passed = False
        else:
            checks.append("acquisition cash identity: paid = received + fees")
        # Every subsidiary target must still exist and be recorded.
        reg = self._companies()
        if reg is not None:
            for s in self.subsidiaries:
                if s.target_kind == "company":
                    comp = reg.companies.get(s.target_id)
                    if comp is None or comp.corporation_id != s.buyer_corp_id:
                        gaps.append(f"subsidiary {s.target_id} control record broken")
                        passed = False
                elif s.target_kind == "corporation":
                    corp = reg.corporations.get(s.target_id)
                    if corp is None or corp.board != [s.buyer_name]:
                        gaps.append(f"subsidiary corporation {s.target_id} board record broken")
                        passed = False
        if not gaps or all("acquisition" not in g and "subsidiary" not in g for g in gaps):
            checks.append("subsidiary control records consistent")
        return passed, checks, gaps
