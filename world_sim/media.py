"""Media and information industry for World-Sim, on top of the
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
  * Audience — aggregate readers/viewers/listeners by town,
    SPLIT BY CHOICE (D8 step 6): the town's readers choose
    among its outlets by credibility, stance fit, and price;
    the addressable audience (population x best penetration
    present) is split by weight, never one full penetration
    per outlet.  Audience members are NOT named individuals
    in this build; individual reader identities are not
    claimed, and shares are per town, not per population
    group (no town-population partition exists yet).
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
- Audience is aggregate, not named readers; shares are per
  town, not per population group (group extension is a
  follow-up once a town-population partition exists).
- One MAIN media company per town at a time, plus medium
  upgrades (print -> broadcast -> online) when the wiring
  flag allows, plus at most one niche outlet serving an
  unfilled stance.  A replacement may form if the first
  closes.  Settlements get no outlets: formation iterates
  the three backbone towns only, as before.
- Credibility is a newsworthiness proxy (covers real
  high-grievance stories -> up, quiet days -> down), not
  verified accuracy against story outcomes, which the
  engine does not record per story.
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

from world_sim.households import shadow_wage
from world_sim.companies import Company, corporate_tax
from world_sim.services import TOWNS, TOWN_POPULATION
from world_sim.wage_service import published_blended_wage as _wage_for
from world_sim.transport import TransportWorld
from world_sim.world_state import live_town_population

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
# MEDIA AUDIENCE CHOICE (D8 step 6, 2026-10-26): the people of a
# town choose among its outlets; the town does not pick a "best"
# outlet for them.  Shares are computed per town per day (see
# audience_split) from measured outlet attributes; the group
# extension (shares per population group) is a follow-up, because
# no population partition of a town's population exists yet to
# split by -- groups today are emergent trait groups, not a
# partition of TOWN_POPULATION.
AUDIENCE_CLOSURE_SHARE = 0.10
AUDIENCE_CLOSURE_GRACE_DAYS = 14
PRICE_ELASTICITY = 10.0
NICHE_AFFINITY_MIN = 0.25
DEMAND_MIN_SHARE = 0.05
STANCE_AFFINITY_FLOOR = 0.20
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




def price_factor(sub_price: float, wage: float) -> float:
    """Price drag on readership: 1.0 when free, falling as the
    subscription eats a larger share of a day's wage.  The
    0.50 floor keeps price a drag, never a veto: even the
    dearest medium keeps half its weight on price alone.
    PRICE_ELASTICITY is a chosen constant, not a measured
    elasticity -- stated, not hidden."""
    if wage <= 0:
        return 1.0
    return clamp(1.0 - min(0.50, PRICE_ELASTICITY * sub_price / wage),
                 0.0, 1.0)


def stance_affinity(sector_share: float, has_sector_data: bool) -> float:
    """How well an outlet's stance fits its town: the share of
    the town's operating enterprises in sectors its stance
    faction supports, floored at 0.20 (general-news readership:
    a mismatched outlet still finds some readers) and stretched
    to 1.0 at full sector match.  With no sector data at all
    (fresh world, nothing operating) there is nothing to
    contradict the stance, so affinity is 1.0 -- otherwise a
    single outlet in a fresh world would read zero audience,
    which would be an artefact of the test setup, not a
    readership fact."""
    if not has_sector_data:
        return 1.0
    return STANCE_AFFINITY_FLOOR + (1.0 - STANCE_AFFINITY_FLOOR) * clamp(
        sector_share, 0.0, 1.0)


def audience_split(addressable: float, weights: Dict[str, float]) -> Dict[str, float]:
    """Split an addressable audience among outlets by weight.
    Fractions sum to exactly 1.0 when any weight is positive
    (pure function, unit-tested); zero total weight splits
    nothing, it does not invent readers.  The identity the
    run must hold is: sum of outlet audiences == addressable
    whenever weights are positive, so no reader is created or
    lost by the split -- a closed outlet's audience returns
    to the pool and redistributes the next day."""
    total = sum(weights.values())
    if total <= 0:
        return {k: 0.0 for k in weights}
    return {k: addressable * w / total for k, w in weights.items()}


def audience_closure_due(fraction: float, low_days: int) -> bool:
    """Audience-loss closure predicate: share below threshold
    for the full grace period, consecutively."""
    return fraction < AUDIENCE_CLOSURE_SHARE and low_days >= AUDIENCE_CLOSURE_GRACE_DAYS


def unserved_niches(affinities: Dict[str, float], served: set,
                    min_affinity: float = NICHE_AFFINITY_MIN) -> list:
    """Stance niches with real local demand that no operating
    outlet serves, best affinity first.  Factions with no
    supported sectors (the fiscal faction, the labour faction
    in the first entry five) can never clear the sector bar --
    their niches are unmeasurable by this signal and are a
    stated follow-up, not silently scored zero and forgotten."""
    return sorted((fid for fid, aff in affinities.items()
                   if aff >= min_affinity and fid not in served),
                  key=lambda fid: -affinities[fid])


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
    # AUDIENCE CHOICE (D8 step 6): today's split audience and
    # share fraction (0.0 when the outlet holds no audience);
    # consecutive days below the closure share; why it closed
    # ("distress" | "audience" | "no_staff" | ""); whether this
    # outlet formed to serve an unfilled stance niche.
    audience_today: float = 0.0
    audience_share: float = 0.0
    low_share_days: int = 0
    close_reason: str = ""
    niche: bool = False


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
    # GP-A (GP18): sender actor (country of from_town), content
    # identifier (unique per signal), provenance (layer + origin +
    # day). Assigned by _queue_news, the only append path.
    sender_actor: str = ""
    content_id: str = ""
    provenance: str = ""
    # Emission sequence (Tier A item 10, media buckets): assigned by
    # _queue_news in append order. Delivery re-sorts due signals by
    # seq so bucket drainage reproduces the old scan's emission
    # order exactly (grievance-spread float accumulation depends on
    # it). _news_buckets_sync renumbers by list position on
    # rebuild, which is the same order for append-only queues.


class MediaWorld:
    """TransportWorld + media companies, audience, and the three
    measured information effects."""

    def __init__(self, seed: int = 20261024, countries=None):
        self.seed = seed
        self.day = 0
        self.trans = TransportWorld(seed=seed, countries=countries)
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
        self._niche_proto: Dict[str, int] = {}
        self._first_events: set = set()
        # Measured effects, attributable to media only.
        self.faction_delta_by_faction: Dict[str, float] = {}
        # Live media-attributable influence stock (decaying, capped).
        self.media_influence_stock_by_faction: Dict[str, float] = {}
        # POPULATION TRAITS HOOK (2026-10-25): per-town multiplier
        # on the faction-influence delta, set by
        # world_sim/population_traits.py before each wrapped step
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
    # AUDIENCE CHOICE (D8 step 6): the old best-outlet helper
    # is REMOVED, not demoted.  It was a system-level pick
    # presented as the town choosing, and formation gating now
    # scans operating outlets directly (see _try_form).  The
    # reporting-only ranking below is read by the run script
    # and vault only; no production rule calls it -- a test
    # greps this file to prove that.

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

    def _sector_counts(self, town: str) -> Dict[str, float]:
        """Operating construction enterprises per sector, town."""
        counts: Dict[str, float] = {}
        for e in self.cw.operations.values():
            if e.town == town:
                counts[e.sector] = counts.get(e.sector, 0.0) + 1.0
        return counts

    def _stance_affinities(self, town: str) -> Dict[str, float]:
        """Per-faction stance affinity for this town's readers:
        sector share of the town's operating enterprises in
        sectors the faction supports, floored (see
        stance_affinity).  This is the reader population's
        stance distribution as the engine can measure it --
        faction influences themselves are country-wide, not
        per-town, so there is no per-town faction-influence
        distribution to read instead."""
        counts = self._sector_counts(town)
        total = sum(counts.values())
        out: Dict[str, float] = {}
        for fid, fac in self.gov.factions.items():
            share = (sum(counts.get(s, 0.0)
                         for s in fac.get("supported_sectors", ())) / total
                     if total > 0 else 0.0)
            out[fid] = stance_affinity(share, total > 0)
        return out

    def _stance_for_town(self, town: str) -> str:
        """Faction whose supported sectors best match the town's
        operating construction enterprises (counted, not preset)."""
        sector_counts = self._sector_counts(town)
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


    def _outlet_weight(self, m: MediaCompany, affinities: Dict[str, float]) -> float:
        """One outlet's readership weight: credibility x stance
        affinity x price factor.  Credibility is the existing
        moving value (0.60 start, +0.01 on a high-grievance
        news day, -0.005 otherwise, [0.30, 0.95]) -- a stated
        proxy, not verified accuracy: the engine records no
        per-story outcome to score coverage against, so
        accuracy-vs-outcomes is a follow-up, not a claim made
        here.  A new outlet starts at CREDIBILITY_START, the
        same as every outlet before it; it earns or loses
        credibility by covering, not by being new."""
        try:
            wage = float(_wage_for(self.cw, m.town))
        except Exception:
            wage = WAGE_PER_DAY
        return (float(m.credibility)
                * affinities.get(m.stance_faction, 0.0)
                * price_factor(MEDIUM_SPECS[m.medium]["sub_price"], wage))

    def _audience_shares(self, town: str):
        """The day's audience split for one town.  Returns
        (addressable, {company_id: audience}, {company_id:
        share fraction}).  Addressable is the town's
        population x the best penetration among its operating
        outlets: readers choose AMONG outlets, so total reach
        is set by the best medium present, and the split sums
        to exactly that -- never to one full penetration per
        outlet, which was the old per-outlet accounting.  A
        lone outlet keeps its full flat audience (fraction
        1.0), so single-outlet towns are unchanged by the
        split itself; only multi-outlet towns move."""
        live = [m for m in self.companies
                if m.town == town and m.status in ("operating", "distressed")]
        if not live:
            return 0.0, {}, {}
        addressable = (live_town_population(
                           self.cw, town, "media", TOWN_POPULATION[town])
                       * max(MEDIUM_SPECS[m.medium]["penetration"] for m in live))
        affinities = self._stance_affinities(town)
        weights = {m.company_id: self._outlet_weight(m, affinities) for m in live}
        split = audience_split(addressable, weights)
        fractions = {cid: (aud / addressable if addressable > 0 else 0.0)
                     for cid, aud in split.items()}
        return addressable, split, fractions

    def _unserved_audience(self, town: str) -> float:
        """Audience no operating outlet reaches: town
        population minus current addressable reach.  The
        formation demand gate (see _try_form)."""
        live = [m for m in self.companies
                if m.town == town and m.status in ("operating", "distressed")]
        if not live:
            return float(live_town_population(
                self.cw, town, "media", TOWN_POPULATION[town]))
        reach = max(MEDIUM_SPECS[m.medium]["penetration"] for m in live)
        return float(live_town_population(
            self.cw, town, "media", TOWN_POPULATION[town])) * (1.0 - reach)

    # -- formation ------------------------------------------------------
    def _try_form(self, town: str) -> None:
        # WIRING HOOK (world_sim/wiring.py): when allow_medium_upgrade
        # is set, a town whose existing outlet uses an inferior
        # medium may form a second outlet in the better medium the
        # town's technology now allows (print -> broadcast once a
        # telecom operates, broadcast -> online once broadband
        # unlocks).  Default (flag absent/False) is exactly the old
        # behaviour: one outlet per town, so earlier runs and
        # tests are unchanged.
        _rank = {"print": 0, "broadcast": 1, "online": 2}
        # AUDIENCE CHOICE: formation gating scans operating
        # outlets directly -- no "best outlet" helper is read.
        _live = [m for m in self.companies
                 if m.town == town and m.status in ("operating", "distressed")]
        _existing = (max(_live, key=lambda m: _rank.get(m.medium, 0))
                     if _live else None)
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
        # FORMATION FROM DEMAND: no outlet forms into a
        # saturated town.  On the current three-medium ladder
        # this gate is always satisfied whenever formation is
        # otherwise allowed (best penetration 0.35 leaves
        # 0.65 of the town unserved), so it bites only if the
        # ladder extends or a duplicate is attempted -- it is
        # stated as an invariant and unit-tested, not sold as
        # a binding constraint in this run.
        # Gate site reads live too: population cancels against
        # _unserved_audience only if both sides swap together.
        if self._unserved_audience(town) < DEMAND_MIN_SHARE * live_town_population(
                self.cw, town, "media", TOWN_POPULATION[town]):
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
        from world_sim.entity_purse import ba3_off as _b3o
        if not _b3o(self):
            sponsor.sponsor_seed_outside_total = float(getattr(sponsor, "sponsor_seed_outside_total", 0.0)) + MEDIA_SEED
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

    def _try_niche_form(self, town: str) -> None:
        """FORMATION FROM DEMAND, stance niches: a town with
        an operating outlet may still gain one niche outlet
        when a faction with real local sector demand
        (affinity >= NICHE_AFFINITY_MIN) has no operating or
        building outlet serving it.  At most one niche outlet
        per town: a niche that finds no unfilled stance does
        not form, and a second niche does not stack.  Same
        sponsor / proto / premises mechanics as main
        formation, so a niche outlet is a real company, not a
        label.  This path is how formation stops being purely
        company-driven: the trigger is unserved reader demand
        for a stance, measured from town sectors."""
        _live = [m for m in self.companies
                 if m.town == town and m.status in ("operating", "distressed")]
        if not _live:
            return
        if any(m.town == town and m.niche and m.status in ("operating", "distressed", "building")
               for m in self.companies):
            return
        served = {m.stance_faction for m in self.companies
                  if m.town == town and m.status in ("operating", "distressed", "building")}
        niches = unserved_niches(self._stance_affinities(town), served)
        if not niches:
            return
        ops_here = sum(1 for e in self.cw.operations.values() if e.town == town)
        if ops_here < MEDIA_UNMET_OPS_MIN:
            return
        self._niche_proto[town] = self._niche_proto.get(town, 0) + 1
        if self._niche_proto[town] < PROTO_DAYS:
            return
        cands = [c for c in self.registry.companies.values()
                 if c.town == town and c.status == "operating"
                 and c.kind != "insurance" and c.cash >= MEDIA_SEED]
        if not cands:
            return
        cands.sort(key=lambda c: (-c.cash, c.entity_id))
        sponsor = cands[0]
        sponsor.cash -= MEDIA_SEED
        from world_sim.entity_purse import ba3_off as _b3o
        if not _b3o(self):
            sponsor.sponsor_seed_outside_total = float(getattr(sponsor, "sponsor_seed_outside_total", 0.0)) + MEDIA_SEED
        medium = self._medium_for_town(town)
        stance = niches[0]
        name = f"{town} {medium.capitalize()} News ({stance})"
        comp = Company(
            entity_id=self.registry._next_id("company"), name=name,
            town=town, kind="media", sector="media",
            cash=MEDIA_SEED, cash_start=MEDIA_SEED,
            formed_day=self.day)
        self.registry.add(comp)
        self.companies.append(MediaCompany(
            company_id=comp.entity_id, town=town, medium=medium,
            stance_faction=stance, status="building",
            seed_capital=MEDIA_SEED, niche=True))
        self.events.append(
            f"day {self.day}: niche media premises building in {town}: "
            f"{name} (stance niche {stance}, sponsor {sponsor.name} "
            f"transferred ${MEDIA_SEED:,.2f} seed capital)")

    def _step_formation(self) -> None:
        for town in sorted(TOWNS):
            self._try_form(town)
            self._try_niche_form(town)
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
                m.close_reason = "no_staff"
                comp.status = "closed"

    def _close(self, m: MediaCompany, reason: str = "distress") -> None:
        comp = self.registry.companies[m.company_id]
        try:
            self.svc._release_staff(m.town, m.staff_lab, m.staff_skilled)
        except Exception:
            pass
        comp.status = "closed"
        m.status = "closed"
        m.failed_day = self.day
        # AUDIENCE CHOICE: the reason is recorded, not just
        # the fact.  An audience closure frees its readers to
        # the surviving outlets the next day (the split
        # renormalises over survivors); it never vanishes
        # them, and it never pays or charges anything -- the
        # cash-distress path is the only one that touches
        # money, and it is unchanged.
        m.close_reason = reason
        self.events.append(
            f"day {self.day}: media CLOSED in {m.town}: {comp.name} ({reason})")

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
        # GP-A (GP18): attribution assigned here, the only append
        # path for news_queued. sender_actor is the country of the
        # sending town ("" when unresolvable); the content id is
        # unique per signal (seq is emission-order unique). The
        # CountryRegistry lives behind gov (self.registry is the
        # CompanyRegistry — it has no country_of_town).
        _gov = getattr(self, "gov", None)
        _reg = _gov._registry() if _gov is not None \
            and hasattr(_gov, "_registry") else None
        _cofn = getattr(_reg, "country_of_town", None) \
            if _reg is not None else None
        sig.sender_actor = (_cofn(sig.from_town) or "") if _cofn else ""
        sig.content_id = (f"news:{sig.day_sent}:{sig.from_town}:"
                          f"{sig.to_town}:{sig.seq}")
        sig.provenance = f"MediaWorld:{sig.from_town}:{sig.day_sent}"
        self.news_queued.append(sig)
        self._news_buckets.setdefault(sig.day_delivered, []).append(sig)

    # -- one media day --------------------------------------------------
    def _step_media(self) -> None:
        self._media_delta_today: Dict[str, float] = {}
        # Record the price gap on the first day any outlet operates.
        operating = [m for m in self.companies if m.status in ("operating", "distressed")]
        # AUDIENCE CHOICE: the day's split, computed ONCE per
        # town before the outlet loop, so revenue, coverage,
        # faction delta, and price convergence all read the
        # same shares -- no outlet reads a different split
        # from another.  Leaders (largest share per town) are
        # the only outlets that file inter-town news: a town's
        # voice abroad is its most-read outlet, not every
        # outlet shouting the same story (the old per-outlet
        # filing duplicated signals; the delivery stock is
        # max-based, so duplicates never stacked, but the
        # event counts overstated the town's voice).
        self._audience_day: Dict[str, Dict] = {}
        _leaders: Dict[str, str] = {}
        for _town in TOWNS:
            _addr, _split, _frac = self._audience_shares(_town)
            self._audience_day[_town] = {
                "addressable": _addr, "audience": _split, "fraction": _frac}
            if _frac:
                _leaders[_town] = max(_frac.items(), key=lambda kv: kv[1])[0]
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
            # AUDIENCE CHOICE: the split audience, not the
            # flat penetration audience.  A lone outlet keeps
            # fraction 1.0 and its old audience exactly.
            _day = self._audience_day.get(m.town, {})
            audience = _day.get("audience", {}).get(m.company_id, 0.0)
            m.audience_today = audience
            m.audience_share = _day.get("fraction", {}).get(m.company_id, 0.0)
            m.audience_total += audience
            # GRIEVANCE-TRUTH AUDIT (D8 step 4): this reader
            # already points at the audited single truth --
            # GovernmentsWorld.town_grievance -- so no source
            # change is needed here. Only the fallback is now
            # labelled. Audience choice (this build) does not
            # touch the grievance source: the spread term
            # reads the audited single grievance, as before.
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
                # Credibility moves on COVERAGE, not on filing:
                # every outlet that covers a real high-grievance
                # story gains, whether or not it is the town's
                # filing leader -- otherwise leadership would
                # entrench itself through credibility alone.
                m.credibility = clamp(m.credibility + CREDIBILITY_UP,
                                      CREDIBILITY_MIN, CREDIBILITY_MAX)
                # Filing is leader-only (see _step_media head).
                if _leaders.get(m.town) == m.company_id:
                    m.news_total += 1
                    # Queue the story to every other town,
                    # delivered after the source town's
                    # communication delay.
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
                # AUDIENCE CHOICE: the delta scales with the
                # outlet's actual audience share.  The old rule
                # added the full delta per outlet per day, so
                # two outlets in one town moved a faction twice
                # as far as one (logic-audit finding 2:
                # per-outlet, not per-town).  Now a town's
                # outlets together contribute at most one
                # outlet's worth, split by share; a lone outlet
                # keeps fraction 1.0 and its old delta exactly.
                _mult = float(self.faction_delta_multiplier_by_town.get(m.town, 1.0))
                delta = (FACTION_DELTA_BASE * m.credibility * _mult
                         * m.audience_share)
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
            shadow_wage(self, m.town, "media", getattr(comp, "entity_id", ""), wages, comp.staff, "published_blended")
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
        # Price discovery, AUDIENCE CHOICE: once per town, not
        # once per outlet (same logic-audit finding 2 as the
        # faction delta -- the old loop applied convergence
        # once per outlet, so two outlets moved prices twice
        # as far).  The town's rate uses its outlets'
        # audience-weighted mean credibility; a lone outlet
        # keeps its old rate exactly.
        listed = [l for l in self.listings if l.status == "listed"]
        if listed and operating:
            country_mean = sum(l.price for l in listed) / len(listed)
            _listed_by_town = {}
            for _l in listed:
                _listed_by_town.setdefault(_l.town, []).append(_l)
            for _town in TOWNS:
                town_listings = _listed_by_town.get(_town)
                if not town_listings:
                    continue
                _town_outlets = [m for m in operating if m.town == _town]
                if not _town_outlets:
                    continue
                _wsum = sum(m.audience_share for m in _town_outlets)
                if _wsum > 0:
                    _cred = sum(m.credibility * m.audience_share
                                for m in _town_outlets) / _wsum
                else:
                    _cred = sum(m.credibility for m in _town_outlets) / len(_town_outlets)
                rate = PRICE_CONVERGE_RATE * _cred
                for l in town_listings:
                    adj = (country_mean - l.price) * rate
                    if adj != 0.0:
                        l.price = clamp(l.price + adj, 0.50, 200.0)
                        l.last_price = l.price
                        self.price_adjustment_total += abs(adj)
        # AUDIENCE-LOSS CLOSURE, end of day: an outlet whose
        # share stays below threshold for the full grace
        # period closes for audience loss (not cash distress).
        # Its readers redistribute the next day, because the
        # split renormalises over the survivors -- closure
        # never deletes audience, it only removes a voice.
        for m in list(self.companies):
            if m.status not in ("operating", "distressed"):
                continue
            if m.audience_share < AUDIENCE_CLOSURE_SHARE:
                m.low_share_days += 1
            else:
                m.low_share_days = 0
            if audience_closure_due(m.audience_share, m.low_share_days):
                self._close(m, reason="audience")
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
        # AUDIENCE CHOICE identity: the last computed day's
        # split sums to its addressable audience per town
        # (fractions to 1.0), and close reasons are from the
        # known set.  Worlds that never stepped carry no
        # audience day and skip this check.
        for _town, _day in getattr(self, "_audience_day", {}).items():
            if not isinstance(_day, dict) or "fraction" not in _day:
                continue
            _fsum = sum(_day["fraction"].values())
            _asum = sum(_day["audience"].values())
            if abs(_fsum - 1.0) > 1e-9 and _day["audience"]:
                gaps.append(f"audience fractions in {_town} sum to {_fsum:.6f}, not 1.0")
            elif abs(_asum - _day["addressable"]) > 1e-6 and _day["audience"]:
                gaps.append(f"audience in {_town} sums to {_asum:.2f}, "
                            f"addressable {_day['addressable']:.2f}")
            else:
                checks.append(f"audience identity {_town}: shares sum to "
                              f"{_fsum:.4f}, audience {_asum:.1f} = "
                              f"addressable {_day['addressable']:.1f}")
        for m in self.companies:
            if m.close_reason not in ("", "distress", "audience", "no_staff"):
                gaps.append(f"{m.company_id}: unknown close reason {m.close_reason!r}")
        checks.append(f"media companies operating: "
                      f"{len([m for m in self.companies if m.status == 'operating'])}")
        checks.append(f"media faction delta total: "
                      f"{sum(self.faction_delta_by_faction.values()):.4f}")
        checks.append(f"media influence stock (decaying, capped): "
                      f"{self.media_influence_stock_by_faction}")
        checks.append(f"grievance spread events: {self.spread_events}, "
                      f"points applied: {self.spread_grievance_total:.3f}")
        return len(gaps) == 0, checks, gaps
