"""Media and information industry for Vespera, on top of the
transport backbone.

WHAT WAS MISSING, AND WHAT THIS ADDS
--------------------------------------
Communication infrastructure existed (telecoms, tech trees,
information delay), but there was no information *industry*:
no newspapers, broadcasters, or online outlets, no audience,
no advertising market, and no measured way for news to move
faction influence, grievance, or prices between towns.  This
layer adds media companies as general markets, not preset
lists:

  * Media companies — newspapers / broadcast / online outlets
    as general spec rows (medium, penetration, subscription
    price), forming organically when a town has enough
    operating enterprises, via proto days + sponsor seed
    capital + premises + staff from the town labour pool,
    exactly as transport companies, insurers, and property
    firms formed before them.  A media company is a Company
    with its own cash account, subscription and advertising
    revenue, wages, maintenance, corporate tax, and
    distress/closure (staff released).
  * Medium is tech-gated, not chosen by script: at formation
    the outlet takes the best medium its town's technology
    allows — online only once broadband_internet has
    unlocked, broadcast once a telecom operates in the town,
    print otherwise (print predates the 1995 baseline, so it
    needs no telecom).  An online outlet therefore cannot
    operate before the broadband tier unlocks; if broadband
    never unlocks in a run, online is proved in tests only.
  * Audience — aggregate readers/viewers/listeners by town
    (population x medium penetration), reported separately
    from resident population.  Audience members are NOT
    named individuals in this build; individual reader
    identities are not claimed.
  * Advertising — a reconciled transfer, not created money:
    up to 3 of the richest operating companies in the outlet's
    town pay $2/day each; advertiser cash falls by exactly
    that amount and media cash rises by it.  Advertisers are
    restricted to companies whose own layer does NOT
    balance-check their cash (construction, lantern, utility,
    telecom, and service companies): insurers, transport
    companies, accommodation, and property firms are excluded,
    because their layers track cash through backbone snapshots
    and a final-day ad deduction would land after their last
    snapshot and break their exact balance equations.  This
    is a documented accounting boundary, not a market claim
    that those businesses never advertise.  Subscription
    revenue is an external flow like service revenue (the
    audience pays out of town spending, documented here so
    it is not mistaken for a pop-pool deduction).

BINDING EFFECTS — WHY MEDIA MATTERS (THREE, MEASURED)
------------------------------------------------------
1. Faction influence amplification.  At formation, an outlet's
   stance is the faction whose supported sectors best match
   the town's operating construction enterprises (counted,
   not preset; if no faction's sectors match, the stance is
   the faction with the highest influence at formation).
   Each operating day, the outlet adds
   0.001 x credibility to its stance faction's influence
   (capped at 1.0), tracked separately as media-attributable
   delta per faction, so the run can show exactly how much
   of a faction's movement came from media.  This is
   amplification of an existing faction, not a vote: policy
   still changes only through faction influence thresholds
   in the governments layer, never through an election.
2. Grievance spread, with communication delay.  When an
   outlet's home town grievance (governments layer) is
   >= 0.50, the outlet files a news signal to every other
   town, delivered after the communication layer's delay for
   the source town (delay_days, 0-3 days, broadband/shortfall
   dependent).  On delivery, the destination town's
   construction applicant_grievance entry ("media_news_<source>")
   rises by min(0.30, source grievance x 0.20) — the same
   max-based, decaying grievance stock services use, so the
   effect is visible in town_grievance and then decays
   (0.90/day), not a permanent penalty.  Total spread
   events and total grievance points applied are reported.
3. Price discovery.  Each day, for each town with an
   operating outlet, listed share prices in that town move
   toward the country mean listed price by
   2% x credibility of the gap.  The adjustment is tracked
   in dollars, and the town-mean gap to the country mean is
   reported at first media day and at day 75.  Trades also
   move prices (+5% per trade day in the exchange layer),
   so the gap change is NOT claimed to be solely media —
   the cumulative media adjustment is the attributable
   figure, the gap change is the observed figure.

CREDIBILITY — A MOVING VALUE, NOT A LABEL
------------------------------------------
Credibility starts at 0.60.  On a day an outlet files a
high-grievance news story (a real backbone event, since
town grievance is computed from backbone state), credibility
rises by 0.01; on a day with no such story it falls by
0.005; clamped [0.30, 0.95].  Credibility scales both the
faction delta and the price-discovery adjustment, so a less
credible outlet genuinely moves less.

TAX, STAFF, FORMATION
----------------------
Media companies pay corporate tax (flat 21% on cumulative
profit, incremental, capped at cash, split 5/3/2/1, as with
transport and property firms).  Staff are hired from the
town pool via the services hire helper and released on
closure.  Formation thresholds, seeds, premises, and staff
counts are documented below, not preset company names:
names are generated from town + medium.

LIMITATIONS, STATED PLAINLY
----------------------------
- Audience is aggregate, not named readers.
- One media company per town at a time in this build (a
  replacement may form if the first closes), documented
  simplification, not a market claim.
- Subscription revenue is an external flow, like service
  revenue; advertising is a real transfer from advertisers.
- Price-gap change is observed, not solely attributable;
  the attributable figure is cumulative media adjustment.
- No real LLM call, no voting, no second country, no
  god-mode, no rollback, no ageing, no hardcoded ethnic
  identities, family names, company names, or outlet names.
  Deterministic offsets use hashlib.md5, never Python hash().
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from vespera.companies import Company, corporate_tax
from vespera.services import TOWNS, TOWN_POPULATION
from vespera.wage_service import published_blended_wage as _wage_for
from vespera.transport import TransportWorld

# Medium specs: general rows, not a preset outlet list.
# penetration: share of town population in the audience.
# sub_price: subscription revenue per audience member per day.
MEDIUM_SPECS: Dict[str, Dict[str, float]] = {
    "print": {"penetration": 0.08, "sub_price": 0.05},
    "broadcast": {"penetration": 0.20, "sub_price": 0.01},
    "online": {"penetration": 0.35, "sub_price": 0.04},
}

MEDIA_UNMET_OPS_MIN = 5
MEDIA_SEED = 500.0
MEDIA_STAFF = 5
MEDIA_SKILLED_SHARE = 0.30
PROTO_DAYS = 3
PREMISES_DAYS = 3
WAGE_PER_DAY = 2.0
MAINT_PER_DAY = 5.0
ADVERTISERS_MAX = 3
AD_PRICE = 2.0
# Kinds whose layers balance-check company cash exactly (see
# docstring): never chosen as advertisers, or a final-day
# deduction would land after their last backbone snapshot.
EXCLUDED_ADVERTISER_KINDS = frozenset({
    "insurance", "transport", "accommodation",
    "property_management", "real_estate_broker", "media",
})
DISTRESS_GRACE_DAYS = 10
GRIEVANCE_NEWS_MIN = 0.50
GRIEVANCE_SPREAD_FACTOR = 0.20
GRIEVANCE_SPREAD_CAP = 0.30
FACTION_DELTA_BASE = 0.001
# ECONOMIC INTEGRITY (ranks 6-8, 2026-10-25): media influence is a
# decaying stock, not a permanent ratchet.  Each media day the
# stock for a stance faction decays by 2% (half-life ~35 days)
# and then gains that day's outlet deltas; the stock is capped
# at 0.25, so media alone can never push a faction to 1.0 or
# permanently arm a privatisation trigger.  faction_delta_by_faction
# remains the cumulative GROSS media delta for reporting; the live
# stock is media_influence_stock_by_faction.
MEDIA_INFLUENCE_DECAY = 0.02
MEDIA_INFLUENCE_CAP = 0.25
PRICE_CONVERGE_RATE = 0.02
CREDIBILITY_START = 0.60
CREDIBILITY_UP = 0.01
CREDIBILITY_DOWN = 0.005
CREDIBILITY_MIN = 0.30
CREDIBILITY_MAX = 0.95


def clamp(x: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, x))


def md5_offset(key: str) -> int:
    return int(hashlib.md5(key.encode()).hexdigest(), 16)


@dataclass
class MediaCompany:
    company_id: str
    town: str
    medium: str = "print"
    stance_faction: str = ""
    status: str = "building"
    premises_days_remaining: int = PREMISES_DAYS
    formed_day: Optional[int] = None
    failed_day: Optional[int] = None
    seed_capital: float = 0.0
    staff_lab: float = 0.0
    staff_skilled: float = 0.0
    credibility: float = CREDIBILITY_START
    audience_total: float = 0.0
    sub_revenue_total: float = 0.0
    ad_revenue_total: float = 0.0
    wages_total: float = 0.0
    maint_total: float = 0.0
    taxes_total: float = 0.0
    backbone_in_total: float = 0.0
    backbone_out_total: float = 0.0
    distress_days: int = 0
    coverage_total: int = 0
    news_total: int = 0


@dataclass
class Coverage:
    day: int
    town: str
    medium: str
    topic: str  # high_grievance | general_news
    source_town: str
    audience: float


@dataclass
class NewsSignal:
    day_sent: int
    day_delivered: int
    from_town: str
    to_town: str
    grievance: float
    seq: int = 0
    # Emission sequence (Tier A item 10, media buckets): assigned by
    # _queue_news in append order. Delivery re-sorts due signals by
    # seq so bucket drainage reproduces the old scan's emission
    # order exactly (grievance-spread float accumulation depends on
    # it). _news_buckets_sync renumbers by list position on
    # rebuild, which is the same order for append-only queues.


class MediaWorld:
    """TransportWorld + media companies, audience, and the three
    measured information effects."""

    def __init__(self, seed: int = 20261024):
        self.seed = seed
        self.day = 0
        self.trans = TransportWorld(seed=seed)
        self.prop = self.trans.prop
        self.ins = self.trans.ins
        self.housing = self.trans.housing
        self.fam = self.trans.fam
        self.comp = self.trans.comp
        self.cw = self.trans.cw
        self.svc = self.trans.svc
        self.gov = self.trans.gov
        self.inst = self.trans.inst
        self.registry = self.trans.registry
        self.families = self.trans.families
        self.listings = self.fam.listings
        self.events: List[str] = []
        # GRIEVANCE-TRUTH AUDIT: fallback flag (see news emission).
        self.grievance_fallback_used: bool = False
        self.grievance_fallback_towns: List[str] = []
        self.companies: List[MediaCompany] = []
        self.coverage: List[Coverage] = []
        self.news_queued: List[NewsSignal] = []
        self.news_delivered: List[NewsSignal] = []
        # -- performance buckets (Tier A item 10, media part only) --
        # news_queued stays the canonical list (tests and validate()
        # read len() off it), and _news_buckets is a delivery-day
        # index into it: day_delivered -> signals in emission order.
        # Delivery drains buckets for days <= today and re-sorts the
        # due signals by seq, which reproduces the old
        # scan-in-list-order exactly. Buckets are drained at the
        # START of _step_media, exactly as the old delivery pass
        # ran before emission in the same step: a delay-0 signal
        # emitted today is therefore first deliverable tomorrow,
        # as before. (The think tank note's "drained after emission"
        # reading would change that timing and is NOT followed.)
        self._news_buckets: Dict[int, List[NewsSignal]] = {}
        self._news_seq = 0
        self._counter = 0
        self._proto: Dict[str, int] = {}
        self._first_events: set = set()
        # Measured effects, attributable to media only.
        self.faction_delta_by_faction: Dict[str, float] = {}
        # Live media-attributable influence stock (decaying, capped).
        self.media_influence_stock_by_faction: Dict[str, float] = {}
        # POPULATION TRAITS HOOK (2026-10-25): per-town multiplier
        # on the faction-influence delta, set by
        # vespera/population_traits.py before each wrapped step
        # from the previous day's trait state.  Absent (the default)
        # means multiplier 1.0: exactly the old rule.
        self.faction_delta_multiplier_by_town: Dict[str, float] = {}
        self.spread_events = 0
        self.spread_grievance_total = 0.0
        self.price_adjustment_total = 0.0
        self.price_gap_first: Optional[float] = None
        self.price_gap_end: Optional[float] = None
        self._gap_recorded = False

    def _next_id(self, prefix: str) -> str:
        self._counter += 1
        return f"{prefix}_{self._counter:04d}"

    def _event_once(self, key: str, text: str) -> None:
        if key not in self._first_events:
            self._first_events.add(key)
            self.events.append(text)

    # -- helpers ------------------------------------------------------
    def _media_for_town(self, town: str) -> Optional[MediaCompany]:
        # ECONOMIC INTEGRITY: return the BEST-medium operating outlet,
        # not the earliest.  The old earliest-first choice made the
        # wiring upgrade check re-fire every 3 days (print still
        # operating, broadcast still "better"), spawning a new
        # broadcast outlet every proto cycle -- 19 Ironbridge
        # broadcasts in a 75-day full-chain run.  Best-first means
        # at most one upgrade per medium step (print -> broadcast
        # -> online), which is what the wiring hook documents.
        _rank = {"print": 0, "broadcast": 1, "online": 2}
        best: Optional[MediaCompany] = None
        for m in self.companies:
            if m.town == town and m.status in ("operating", "distressed"):
                if best is None or _rank.get(m.medium, 0) > _rank.get(best.medium, 0):
                    best = m
        return best

    def _pay_tax(self, comp: Company, profit_day: float) -> float:
        if profit_day != 0:
            comp.profit_total += profit_day
        due = corporate_tax(comp.profit_total)
        pay = due - comp.tax_paid_total
        if pay > 0:
            pay = min(pay, max(0.0, comp.cash))
            if pay > 0:
                comp.cash -= pay
                comp.taxes_total += pay
                comp.tax_paid_total += pay
                try:
                    self.comp._pay_tax_to_governments(
                        comp.town, pay, bracket_key="corporate_flat_21pct")
                except Exception:
                    pass
                return pay
        return 0.0

    def _medium_for_town(self, town: str) -> str:
        """Best medium the town's technology allows at formation."""
        try:
            techs = self.fam.comm.technologies
            if techs["broadband_internet"].unlocked_day is not None:
                return "online"
        except Exception:
            pass
        try:
            nodes = self.fam.comm.nodes
            if any(n.town == town and n.status == "operating" for n in nodes):
                return "broadcast"
        except Exception:
            pass
        return "print"

    def _stance_for_town(self, town: str) -> str:
        """Faction whose supported sectors best match the town's
        operating construction enterprises (counted, not preset)."""
        sector_counts: Dict[str, float] = {}
        for e in self.cw.operations.values():
            if e.town == town:
                sector_counts[e.sector] = sector_counts.get(e.sector, 0.0) + 1.0
        best_faction = ""
        best_score = 0.0
        for fid, fac in self.gov.factions.items():
            score = sum(sector_counts.get(s, 0.0)
                        for s in fac.get("supported_sectors", ()))
            if score > best_score:
                best_score = score
                best_faction = fid
        if best_faction:
            return best_faction
        # No sector match: fall back to the currently most
        # influential faction, documented, not a preset stance.
        if self.gov.factions:
            return max(self.gov.factions.items(),
                       key=lambda kv: kv[1]["influence"])[0]
        return ""

    def _audience(self, town: str, medium: str) -> float:
        return TOWN_POPULATION[town] * MEDIUM_SPECS[medium]["penetration"]

    # -- formation ------------------------------------------------------
    def _try_form(self, town: str) -> None:
        # WIRING HOOK (vespera/wiring.py): when allow_medium_upgrade
        # is set, a town whose existing outlet uses an inferior
        # medium may form a second outlet in the better medium the
        # town's technology now allows (print -> broadcast once a
        # telecom operates, broadcast -> online once broadband
        # unlocks).  Default (flag absent/False) is exactly the old
        # behaviour: one outlet per town, so earlier runs and
        # tests are unchanged.
        _rank = {"print": 0, "broadcast": 1, "online": 2}
        _existing = self._media_for_town(town)
        if _existing is not None:
            if not getattr(self, "allow_medium_upgrade", False):
                return
            _new_medium = self._medium_for_town(town)
            if _rank.get(_new_medium, 0) <= _rank.get(_existing.medium, 0):
                return
            if any(m.town == town and m.status == "building"
                   and _rank.get(m.medium, 0) >= _rank.get(_new_medium, 0)
                   for m in self.companies):
                return
        elif any(m.town == town and m.status == "building"
                 for m in self.companies):
            return
        ops_here = sum(1 for e in self.cw.operations.values() if e.town == town)
        if ops_here < MEDIA_UNMET_OPS_MIN:
            return
        self._proto[town] = self._proto.get(town, 0) + 1
        if self._proto[town] < PROTO_DAYS:
            return
        cands = [c for c in self.registry.companies.values()
                 if c.town == town and c.status == "operating"
                 and c.kind != "insurance" and c.cash >= MEDIA_SEED]
        if not cands:
            return
        cands.sort(key=lambda c: (-c.cash, c.entity_id))
        sponsor = cands[0]
        sponsor.cash -= MEDIA_SEED
        medium = self._medium_for_town(town)
        name = f"{town} {medium.capitalize()} News"
        comp = Company(
            entity_id=self.registry._next_id("company"), name=name,
            town=town, kind="media", sector="media",
            cash=MEDIA_SEED, cash_start=MEDIA_SEED,
            formed_day=self.day)
        self.registry.add(comp)
        self.companies.append(MediaCompany(
            company_id=comp.entity_id, town=town, medium=medium,
            stance_faction=self._stance_for_town(town),
            status="building", seed_capital=MEDIA_SEED))
        self.events.append(
            f"day {self.day}: media premises building in {town}: "
            f"{name} (medium {medium}, sponsor {sponsor.name} "
            f"transferred ${MEDIA_SEED:,.2f} seed capital)")

    def _step_formation(self) -> None:
        for town in sorted(TOWNS):
            self._try_form(town)
        for m in list(self.companies):
            if m.status != "building":
                continue
            m.premises_days_remaining -= 1
            if m.premises_days_remaining > 0:
                continue
            comp = self.registry.companies[m.company_id]
            lab, sk = self.svc._hire_staff(m.town, MEDIA_STAFF, MEDIA_SKILLED_SHARE)
            m.staff_lab, m.staff_skilled = lab, sk
            comp.staff_lab, comp.staff_skilled = lab, sk
            comp.staff = lab + sk
            comp.workforce = comp.staff
            if comp.staff > 0:
                m.status = "operating"
                m.formed_day = self.day
                self.events.append(
                    f"day {self.day}: media operating in {m.town}: "
                    f"{comp.name} (medium {m.medium}, staff {comp.staff:.0f}, "
                    f"stance {self.gov.factions.get(m.stance_faction, {}).get('name', m.stance_faction)})")
            else:
                m.status = "closed"
                m.failed_day = self.day
                comp.status = "closed"

    def _close(self, m: MediaCompany) -> None:
        comp = self.registry.companies[m.company_id]
        try:
            self.svc._release_staff(m.town, m.staff_lab, m.staff_skilled)
        except Exception:
            pass
        comp.status = "closed"
        m.status = "closed"
        m.failed_day = self.day
        self.events.append(
            f"day {self.day}: media CLOSED in {m.town}: {comp.name}")

    # -- news queue buckets (Tier A item 10, media part) -----------
    def _news_buckets_sync(self) -> None:
        """Rebuild buckets from news_queued iff they are missing or
        their total length disagrees with the list (pre-bucket
        checkpoint unpickle, or a direct append bypassing
        _queue_news). In normal operation lengths always agree and
        this is a cheap O(#bucket-days) check. Rebuild preserves
        list (emission) order inside each bucket; signals lacking a
        seq (old pickles) get fresh ones after the existing maximum,
        in list order, and _news_seq advances past every seq."""
        buckets = getattr(self, "_news_buckets", None)
        queued = self.news_queued
        if (buckets is not None
                and sum(len(b) for b in buckets.values()) == len(queued)
                and getattr(self, "_news_seq", None) is not None):
            return
        # Rebuild: renumber by list position. This is always
        # correct because news_queued is append-only, so list order
        # IS emission order -- and it sidesteps a dataclass trap:
        # a signal unpickled from a pre-bucket checkpoint lacks seq
        # in its __dict__ but still reads the class default 0, so
        # "seq is None" cannot detect it. Position numbering needs
        # no detection. Delivered signals are never re-sorted, so
        # renumbering only the queued ones is safe.
        buckets = {}
        for i, sig in enumerate(queued):
            sig.seq = i
            buckets.setdefault(sig.day_delivered, []).append(sig)
        self._news_seq = len(queued)
        self._news_buckets = buckets

    def _queue_news(self, sig: NewsSignal) -> None:
        """Append a signal to the queue and its delivery-day bucket,
        in emission order. The ONLY append path for news_queued."""
        if getattr(self, "_news_buckets", None) is None \
                or getattr(self, "_news_seq", None) is None:
            self._news_buckets_sync()
        sig.seq = self._news_seq
        self._news_seq += 1
        self.news_queued.append(sig)
        self._news_buckets.setdefault(sig.day_delivered, []).append(sig)

    # -- one media day --------------------------------------------------
    def _step_media(self) -> None:
        self._media_delta_today: Dict[str, float] = {}
        # Record the price gap on the first day any outlet operates.
        operating = [m for m in self.companies if m.status in ("operating", "distressed")]
        if operating and not self._gap_recorded:
            self.price_gap_first = self._price_gap()
            self._gap_recorded = True
        # Deliver due news signals first: grievance spread.
        # Bucket drainage (Tier A item 10): pop every bucket for a
        # day <= today, then re-sort by emission seq so the delivery
        # order -- and therefore the float accumulation in the
        # grievance spread below -- is exactly the old scan's
        # list order. Drained here, before emission in this step,
        # exactly as the old pass ran: a delay-0 signal emitted
        # below is first deliverable tomorrow, as before.
        self._news_buckets_sync()
        due: List[NewsSignal] = []
        for _d in [d for d in self._news_buckets if d <= self.day]:
            due.extend(self._news_buckets.pop(_d))
        due.sort(key=lambda s: getattr(s, "seq", 0))
        _delivered_ids = set()
        for sig in due:
            _delivered_ids.add(id(sig))
            self.news_delivered.append(sig)
            key = (sig.to_town, f"media_news_{sig.from_town}")
            old_gr, old_res = self.cw.applicant_grievance.get(key, (0.0, 0.0))
            add = min(GRIEVANCE_SPREAD_CAP, sig.grievance * GRIEVANCE_SPREAD_FACTOR)
            self.cw.applicant_grievance[key] = (
                min(1.0, max(old_gr, add)), min(1.0, old_res + add * 0.5))
            self.spread_events += 1
            self.spread_grievance_total += add
        if _delivered_ids:
            # One filtering pass replaces the old per-signal
            # list.remove (O(n) each); order of the survivors is
            # unchanged, and the bucket index already dropped them.
            self.news_queued = [s for s in self.news_queued
                                if id(s) not in _delivered_ids]
        # Companies by town, once per media day (same objects as
        # the registry scan; cash/status are read live per outlet).
        _companies_by_town = {}
        for _c in self.registry.companies.values():
            _companies_by_town.setdefault(_c.town, []).append(_c)
        # Operate each outlet: coverage, revenue, costs, effects.
        for m in list(self.companies):
            if m.status not in ("operating", "distressed"):
                continue
            comp = self.registry.companies[m.company_id]
            audience = self._audience(m.town, m.medium)
            m.audience_total += audience
            # GRIEVANCE-TRUTH AUDIT (D8 step 4): this reader
            # already points at the audited single truth --
            # GovernmentsWorld.town_grievance -- so no source
            # change is needed here. Only the fallback is now
            # labelled. Media audience choice (D8 step 5) is a
            # separate build and is NOT built in this lane.
            home_grievance = 0.0
            try:
                home_grievance = self.gov.town_grievance(m.town)
            except Exception:
                self.grievance_fallback_used = True
                towns = getattr(self, "grievance_fallback_towns", None)
                if towns is None:
                    towns = []
                    self.grievance_fallback_towns = towns
                if m.town not in towns:
                    towns.append(m.town)
            is_news = home_grievance >= GRIEVANCE_NEWS_MIN
            topic = "high_grievance" if is_news else "general_news"
            self.coverage.append(Coverage(
                day=self.day, town=m.town, medium=m.medium,
                topic=topic, source_town=m.town, audience=audience))
            m.coverage_total += 1
            if is_news:
                m.news_total += 1
                m.credibility = clamp(m.credibility + CREDIBILITY_UP,
                                      CREDIBILITY_MIN, CREDIBILITY_MAX)
                # Queue the story to every other town, delivered
                # after the source town's communication delay.
                try:
                    delay = self.fam.comm.delay_days.get(m.town, 1)
                except Exception:
                    delay = 1
                for other in TOWNS:
                    if other == m.town:
                        continue
                    self._queue_news(NewsSignal(
                        day_sent=self.day, day_delivered=self.day + delay,
                        from_town=m.town, to_town=other,
                        grievance=home_grievance))
                self._event_once(
                    f"news_{m.town}",
                    f"day {self.day}: {comp.name} files high-grievance "
                    f"news from {m.town} (grievance {home_grievance:.2f}, "
                    f"delay {delay} days)")
            else:
                m.credibility = clamp(m.credibility - CREDIBILITY_DOWN,
                                      CREDIBILITY_MIN, CREDIBILITY_MAX)
            # Faction influence amplification (stance faction) --
            # ECONOMIC INTEGRITY: collected here, applied as a
            # decaying capped stock after the outlet loop (see
            # below), NOT added permanently per outlet per day.
            if m.stance_faction and m.stance_faction in self.gov.factions:
                # POPULATION TRAITS HOOK: multiplier 1.0 by default.
                _mult = float(self.faction_delta_multiplier_by_town.get(m.town, 1.0))
                delta = FACTION_DELTA_BASE * m.credibility * _mult
                self._media_delta_today = getattr(self, "_media_delta_today", {})
                self._media_delta_today[m.stance_faction] = (
                    self._media_delta_today.get(m.stance_faction, 0.0) + delta)
                self.faction_delta_by_faction[m.stance_faction] = (
                    self.faction_delta_by_faction.get(m.stance_faction, 0.0) + delta)
            # Revenue: subscriptions (external flow) + advertising
            # (real transfer from up to 3 richest operating companies
            # in town, excluding media companies themselves).
            sub_rev = audience * MEDIUM_SPECS[m.medium]["sub_price"]
            # PERFORMANCE (2026-10-25 refactor, no rule change):
            # advertisers are town-scoped by the original filter,
            # so scan only this town's companies (built once per
            # media day below, same objects, live cash/status
            # reads at this outlet's turn) instead of the whole
            # registry per outlet, then sort exactly as before.
            advertisers = [c for c in _companies_by_town.get(m.town, ())
                           if c.status == "operating"
                           and c.kind not in EXCLUDED_ADVERTISER_KINDS
                           and c.cash >= AD_PRICE]
            advertisers.sort(key=lambda c: (-c.cash, c.entity_id))
            ad_rev = 0.0
            for adv in advertisers[:ADVERTISERS_MAX]:
                pay = min(AD_PRICE, max(0.0, adv.cash))
                if pay > 0:
                    adv.cash -= pay
                    ad_rev += pay
            # Wage backbone: outlet town's operative wage.
            wages = comp.staff * _wage_for(self.cw, m.town)
            maint = MAINT_PER_DAY
            comp.cash += sub_rev + ad_rev - wages - maint
            comp.revenue_total += sub_rev + ad_rev
            m.sub_revenue_total += sub_rev
            m.ad_revenue_total += ad_rev
            m.wages_total += wages
            m.maint_total += maint
            profit_day = sub_rev + ad_rev - wages - maint
            tax = self._pay_tax(comp, profit_day)
            m.taxes_total += tax
            if comp.cash < 0:
                m.distress_days += 1
                m.status = "distressed"
                if m.distress_days >= DISTRESS_GRACE_DAYS:
                    self._close(m)
            else:
                m.distress_days = 0
                m.status = "operating"
        # ECONOMIC INTEGRITY: apply today's media deltas as a
        # decaying, capped stock.  Factions with a stock but no
        # outlet today still decay, so a closed outlet's media
        # effect fades instead of persisting forever.
        for _fid in set(self._media_delta_today) | set(self.media_influence_stock_by_faction):
            if _fid not in self.gov.factions:
                continue
            _before = self.media_influence_stock_by_faction.get(_fid, 0.0)
            _after = min(MEDIA_INFLUENCE_CAP,
                         _before * (1.0 - MEDIA_INFLUENCE_DECAY)
                         + self._media_delta_today.get(_fid, 0.0))
            _net = _after - _before
            if _net != 0.0:
                fac = self.gov.factions[_fid]
                fac["influence"] = clamp(fac["influence"] + _net, 0.0, 1.0)
            self.media_influence_stock_by_faction[_fid] = _after
        # Price discovery: towns with an operating outlet move
        # their listed prices toward the country mean.
        listed = [l for l in self.listings if l.status == "listed"]
        if listed and operating:
            country_mean = sum(l.price for l in listed) / len(listed)
            # Group once by town (same listings, same order per
            # town as the original per-outlet filter) instead of
            # re-scanning all listings per outlet.  country_mean
            # stays fixed for the whole loop, as before, so two
            # outlets in one town still apply convergence twice.
            _listed_by_town = {}
            for _l in listed:
                _listed_by_town.setdefault(_l.town, []).append(_l)
            for m in operating:
                town_listings = _listed_by_town.get(m.town)
                if not town_listings:
                    continue
                rate = PRICE_CONVERGE_RATE * m.credibility
                for l in town_listings:
                    adj = (country_mean - l.price) * rate
                    if adj != 0.0:
                        l.price = clamp(l.price + adj, 0.50, 200.0)
                        l.last_price = l.price
                        self.price_adjustment_total += abs(adj)
        if operating:
            self.price_gap_end = self._price_gap()

    def _price_gap(self) -> float:
        # Single pass: country mean and per-town sums in listed
        # order, so every sum adds in exactly the original order.
        listed = [l for l in self.listings if l.status == "listed"]
        if not listed:
            return 0.0
        country_mean = sum(l.price for l in listed) / len(listed)
        town_sums = {}
        town_counts = {}
        for l in listed:
            town_sums[l.town] = town_sums.get(l.town, 0.0) + l.price
            town_counts[l.town] = town_counts.get(l.town, 0) + 1
        town_means = [town_sums[t] / town_counts[t] for t in town_sums]
        if len(town_means) < 2:
            return 0.0
        return max(town_means) - min(town_means)

    # -- one day --------------------------------------------------------
    def step(self) -> None:
        cash_before: Dict[str, float] = {}
        for m in self.companies:
            comp = self.registry.companies.get(m.company_id)
            if comp is not None:
                cash_before[m.company_id] = comp.cash
        self.day = self.trans.day + 1
        self.trans.step()
        self.day = self.trans.day
        for m in self.companies:
            comp = self.registry.companies.get(m.company_id)
            if comp is None or m.company_id not in cash_before:
                continue
            delta = comp.cash - cash_before[m.company_id]
            if delta < 0:
                m.backbone_out_total += -delta
            elif delta > 0:
                m.backbone_in_total += delta
        self._step_formation()
        self._step_media()

    def run(self, days: int) -> "MediaWorld":
        for _ in range(days):
            self.step()
        return self

    # -- validation -----------------------------------------------------
    def validate(self):
        checks: List[str] = []
        gaps: List[str] = []
        passed, base_checks, base_gaps = self.trans.validate()
        checks.extend(base_checks)
        gaps.extend(base_gaps)
        # Media company balances.
        for m in self.companies:
            comp = self.registry.companies.get(m.company_id)
            if comp is None:
                gaps.append(f"media company {m.company_id}: company missing")
                continue
            expected = (m.seed_capital + m.sub_revenue_total + m.ad_revenue_total
                        - m.wages_total - m.maint_total - m.taxes_total
                        + m.backbone_in_total - m.backbone_out_total)
            if m.status != "closed" and abs(comp.cash - expected) > 1.0:
                gaps.append(f"{comp.name}: media balance off by "
                            f"${comp.cash - expected:,.2f} (cash ${comp.cash:,.2f}, "
                            f"expected ${expected:,.2f})")
            else:
                checks.append(f"{comp.name} ({m.town}, {m.medium}, {m.status}): cash "
                              f"${comp.cash:,.2f} = seed ${m.seed_capital:,.2f} + subs "
                              f"${m.sub_revenue_total:,.2f} + ads ${m.ad_revenue_total:,.2f} "
                              f"- wages ${m.wages_total:,.2f} - maint ${m.maint_total:,.2f} "
                              f"- taxes ${m.taxes_total:,.2f}")
            if m.status == "operating" and comp.staff <= 0:
                gaps.append(f"{comp.name}: operating with no staff")
        # News signals reconcile: queued + delivered = filed.
        filed = sum(m.news_total for m in self.companies) * (len(TOWNS) - 1)
        if filed != len(self.news_queued) + len(self.news_delivered):
            gaps.append(f"news signals do not reconcile: filed {filed}, "
                        f"queued {len(self.news_queued)}, delivered {len(self.news_delivered)}")
        else:
            checks.append(f"news signals reconcile: filed {filed} = queued "
                          f"{len(self.news_queued)} + delivered {len(self.news_delivered)}")
        # Price adjustments are tracked, never NaN.
        if self.price_adjustment_total != self.price_adjustment_total:
            gaps.append("price adjustment total is NaN")
        else:
            checks.append(f"price discovery: cumulative media adjustment "
                          f"${self.price_adjustment_total:,.2f}, gap first "
                          f"${self.price_gap_first if self.price_gap_first is not None else 0.0:,.2f}, "
                          f"gap end ${self.price_gap_end if self.price_gap_end is not None else 0.0:,.2f}")
        checks.append(f"media companies operating: "
                      f"{len([m for m in self.companies if m.status == 'operating'])}")
        checks.append(f"media faction delta total: "
                      f"{sum(self.faction_delta_by_faction.values()):.4f}")
        checks.append(f"media influence stock (decaying, capped): "
                      f"{self.media_influence_stock_by_faction}")
        checks.append(f"grievance spread events: {self.spread_events}, "
                      f"points applied: {self.spread_grievance_total:.3f}")
        return len(gaps) == 0, checks, gaps
