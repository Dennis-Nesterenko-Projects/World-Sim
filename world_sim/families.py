"""Families and dynasties for World-Sim, on top of the companies
backbone, plus communication and budgets layers.

FAMILIES — WHO GETS ONE FIRST
------------------------------
Families form first for important characters: the named
characters in the unified world (Chancellor, faction leaders,
mayors, plant/company directors, hospital/school heads) plus
the government office-holders (Governor, county executives).
A person is NOT a preset family list: the layer iterates over
the persons actually present in the backbone (unified
CHARACTERS + government holders, deduplicated by person id),
and a family forms when that person meets a threshold —
influence >= 0.60 for 2 proto days — with the family name
generated from the person's surname + town.  No family is
scripted for a specific person; the rule is the threshold,
and a person below it does not get a family in the run.

A POP CAN PRODUCE A FAMILY
---------------------------
A pop-produced family forms when an operating company in a
town meets documented wealth/power thresholds — cash >=
$5,000, cumulative profit >= $1,000, workforce >= 20 — and no
family already has that company as its home company, at most
one pop family per day across the world (to avoid an
explosion of families from one good day).  The founder is
generated from the company name + town, not from a preset
person.  This is the general mechanism: wealth + power
accumulation, not a specific business, produces a family.

FAMILY ENTITY
-------------
A family has: members (head + 3 other members, with a
relationship score to the head, generated deterministically
from the seed, 0.50–1.00, NOT scripted drama), wealth
(cash + bank deposits + shares at last price — shares are
held under the exchange holder key "FAM:<family_id>", so
dividends and trades in the exchange layer are real transfers
to/from the family account, via the hook in
world_sim/exchange.py), relationships (faction affiliation from
the founder's faction parent, if any, and a trust signal from
the latest DELIVERED communication signal for the family's
town — delayed signals only, so communication delay genuinely
affects family relationship drift), and control (see below).

CONTROL — CORPORATIONS AND OFFICES
----------------------------------
A family controls a corporation when it is the largest
shareholder of that corporation's listing AND holds >= 10%
of outstanding shares (issued - treasury).  10% is documented
here as the sim's control-stake threshold (a blocking/control
stake, not a claim that US law sets control at 10% — US law
sets control by voting power and board, and a majority stake
is the usual control case; 10% + largest holder is the sim's
documented proxy because a family cannot realistically buy
> 50% of 1,000 shares in 75 days at these prices, while
other holders typically hold ~50 shares each).  Board
decisions for a controlled corporation are recorded as
following the controlling family in Families.md.
A family member holding a government office is a dynasty
office-holder: the family's office field names that office,
and on succession the office passes (see below) and the
backbone government holder is updated to the heir, so the
succession is real in the backbone, not just a family note.

DYNASTIES — INHERITANCE / SUCCESSION
------------------------------------
Dynasties pass on ALL of wealth, shares, corporate control,
AND government office, depending on relationships between
named characters and factions.  Wealth and shares are held
at FAMILY level (cash, deposits, and the FAM share holdings),
so succession passes CONTROL of that wealth, not a cash
transfer between persons — the family account does not move
on succession, the head does.  Succession is triggered by
a documented departure, NOT by ageing (age cohorts are NOT
built, and this layer invents no ageing system):
  (a) the family's home company closed (bankruptcy);
  (b) a court role removal naming the family's home company.
On succession, the heir is the member with the highest
relationship to the outgoing head.  If the family holds an
office and the heir's relationship >= 0.60, the heir inherits
the office (backbone holder updated); if the heir's
relationship < 0.60, the office is recorded as LOST to the
family (the backbone holder is left unchanged and the
family's office field is cleared) — succession of wealth
still happens, office succession does not.  Faction
affiliation is the founder's faction; an heir with a
different faction affiliation is not modelled as a separate
person here (members share the family's faction, documented
simplification).

SEEDING AND CONSERVATION
------------------------
Family seed wealth is NOT created money: on formation,
$300 (important family) or $150 (pop family) is transferred
from a pop wealth pool in the family's town (elite tier
first, then high, then medium, then low, as available) to
the family: pop-pool cash falls by the seed, family cash
rises by the seed.  Half the seed is then deposited in an
operating bank in the town if one exists (bank cash and bank
deposits both rise by the deposit, family cash falls by the
deposit, family deposit rises by the deposit — the bank
balance sheet still reconciles); otherwise it stays as
family cash.  This is how pop investing moves from aggregate
pools toward family/household accounts where families exist:
pop-pool holdings and family holdings are reported
separately, and aggregate pools REMAIN for non-family pops
— individual investing is NOT claimed complete.

BUDGETS AND COMMUNICATION IN THIS WORLD
---------------------------------------
FamiliesWorld.step() each day: (1) compute the income factor
from spendable wealth (families + pop pools) and push it into
the services hook, (2) run the backbone (ExchangeWorld.step,
which includes exchange trading — families in
family_accounts trade there via the exchange hook),
(3) run the communication layer, (4) run the families layer
(formation, daily budgets via BudgetLayer, succession,
control, delayed-signal drift, trade accounting from the
exchange trades list).  Government budget plans and company
budget variance are computed for reporting at the end of
the run (BudgetLayer), not as a daily backbone change.

No real LLM call, no voting, no second country, no god-mode,
no rollback, no ageing, no hardcoded ethnic identities or
family names (names are generated from surnames/companies
+ towns).
"""

from __future__ import annotations
from world_sim.neutral_gen import (
    PRIMARY_COUNTRY_ID,
    TOWN_IRON,
)

import random
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from world_sim.budgets import BudgetLayer
from world_sim.communication import CommunicationLayer
from world_sim.exchange import ExchangeWorld
from world_sim.governments import OfficeHolder
from world_sim.services import TOWN_POPULATION, TOWNS
from world_sim.unified_world import CHARACTERS, NAMED_PLACES

IMPORTANT_SEED = 300.0
POP_SEED = 150.0
# DEMOGRAPHIC PACKAGE (rank 5): the 45-day headship metronome
# is REMOVED.  Succession triggers, in order, are:
#   1. home company closed (existing)
#   2. court role removal naming the home company (existing)
#   3. ageing retirement, driven by the demographic package
#      layer from elderly mortality pressure (package calls
#      _succeed directly; it is a retirement, NOT a death —
#      the outgoing head stays a member, and the
#      demographic death itself is already counted in the
#      cohort counts, so it is never double-counted)
#   4. retirement backstop: headship >= 180 days (half a sim
#      year) — a maximum tenure, not a metronome, and in
#      package runs ageing/home/court usually fire first
#   5. kin alienation: every non-head kin's relationship
#      < 0.50 (loss of confidence in the head)
# The old pending-ageing-death mechanism (trigger_ageing_death
# in demographics.py, consumed below) is KEPT for its test:
# it is an explicitly triggered mechanism, not a run rule,
# and package runs do not queue ageing deaths.
RETIREMENT_BACKSTOP_DAYS = 180
DRIFT_ALIENATION_THRESHOLD = 0.50
LEAVE_RELATIONSHIP_THRESHOLD = 0.30
JOIN_RELATIONSHIP = 0.60
MAX_MEMBERS_BEFORE_MERGE = 2
POP_CASH_THRESHOLD = 5000.0
POP_PROFIT_THRESHOLD = 1000.0
POP_WORKFORCE_THRESHOLD = 8.0
CONTROL_SHARE_THRESHOLD = 0.10


@dataclass
class Member:
    person_id: str
    name: str
    relationship: float  # to the family head, 0.50-1.00


@dataclass
class Family:
    entity_id: str
    name: str
    town: str
    founder_person_id: str
    founder_name: str
    tier: str  # elite | high | medium
    origin: str  # important | pop
    members: List[Member] = field(default_factory=list)
    head_person_id: str = ""
    head_name: str = ""
    head_since_day: int = 0
    office: str = ""  # government office title, if any
    office_gov_id: str = ""
    faction: str = ""
    formed_day: int = 0
    home_company_id: str = ""
    cash: float = 0.0
    cash_start: float = 0.0
    deposit: float = 0.0
    dividends_total: float = 0.0
    share_purchases: float = 0.0  # value + fees paid
    share_sales: float = 0.0  # value received
    # Family vehicles #7 (P-V3): vehicle cash totals, all 0.0 at
    # formation. purchase = delivery + resale buys; fuel = fuel
    # fund payments; maint/repair = own-account debits (no row);
    # sale = received from selling a vehicle (0.0 in this lane:
    # no family seller exists, book completeness only).
    vehicle_purchase_total: float = 0.0
    vehicle_fuel_total: float = 0.0
    vehicle_maint_total: float = 0.0
    vehicle_repair_total: float = 0.0
    vehicle_sale_total: float = 0.0
    succession_count: int = 0
    succession_history: List[str] = field(default_factory=list)
    controls: List[str] = field(default_factory=list)
    trust_signal: float = 0.0
    # GP17: latest delivered price signal for the family's town
    # (DelayedSignal kind "price"), stored by the scan like
    # trust_signal; None until the first price arrives. Read by
    # _family_trade for sizing only; cash debit stays live.
    latest_delivered_price: Optional[float] = None
    # Step 2 L4: promoted from a dynamic attribute written by
    # housing (_assign_rental / _free_rental / purchase paths).
    # "" | "renting" | "unhoused" | "owned". Readers keep
    # getattr(fam, "housing_status", "") because old pickles
    # lack the field on never-assigned families; no
    # FORMAT_VERSION bump.
    housing_status: str = ""
    # BA3 6429 assignment records (emergent, checkpoint-persisted).
    income_payer_id: str = ""
    spending_payee_id: str = ""
    spending_payee_by_kind: Dict[str, str] = field(default_factory=dict)
    deposit_bank_id: str = ""

    def wealth(self, share_value: float) -> float:
        return self.cash + self.deposit + share_value

    def shares_value(self, world) -> float:
        total = 0.0
        for listing in world.listings:
            held = world.holdings.get(listing.ticker, {})
            shares = held.get(f"FAM:{self.entity_id}", 0)
            total += shares * listing.price
        return total

    def holdings_detail(self, world) -> Dict[str, int]:
        out = {}
        for listing in world.listings:
            held = world.holdings.get(listing.ticker, {})
            shares = held.get(f"FAM:{self.entity_id}", 0)
            if shares:
                out[listing.ticker] = shares
        return out


def _surname(full_name: str) -> str:
    # Names are like "the industrial faction leader, the industrial faction Leader"
    # (surname is in the personal part before the comma),
    # "the Chancellor", or "Mayor the iron town mayor of
    # the iron town".  Taking the last token of the whole string
    # would give "Leader" for every faction leader and
    # "Director" for every director — collapsing distinct
    # families into one name, which also breaks trade
    # accounting by name.  So: personal part first, then the
    # last token of that part, skipping titles.
    personal = full_name.split(",")[0].strip()
    parts = personal.split()
    if "of" in parts:
        parts = parts[:parts.index("of")]
    titles = ("Chancellor", "Governor", "Mayor", "County",
              "Executive", "Dr.", "Principal")
    for token in reversed(parts):
        if token not in titles:
            return token
    return parts[-1] if parts else "Family"


def _town_name(town_id: str) -> str:
    for t in TOWNS:
        if town_id == f"town_{t.lower()}":
            return t
    return TOWN_IRON


class FamiliesWorld:
    """ExchangeWorld + communication + budgets + families."""

    def __init__(self, seed: int = 20261024, countries=None):
        self.seed = seed
        self.day = 0
        self.base = ExchangeWorld(seed=seed, countries=countries)
        self.base.family_accounts = {}  # exchange hook (FAM:)
        self.comp = self.base.comp
        self.cw = self.base.cw
        self.svc = self.base.svc
        self.gov = self.base.gov
        self.inst = self.base.inst
        self.trades = self.base.trades
        self.registry = self.base.registry
        self.listings = self.base.listings
        self.holdings = self.base.holdings
        self.rng = random.Random(seed + 41)
        self.comm = CommunicationLayer(self.base)
        self.budgets = BudgetLayer(self.base)
        self.families: Dict[str, Family] = {}
        self.events: List[str] = []
        self.family_trades_count = 0  # exchange-round appearances
        self.family_direct_trades = 0  # direct family trades
        # GP17 settling diagnostic (no behaviour): price signals
        # consumed by the scan (E3).
        self._price_signals_consumed = 0
        # DEMOGRAPHIC PACKAGE lifecycle counters.
        self.families_dissolved = 0
        self.families_merged = 0
        self.member_leaves = 0
        self.member_joins = 0
        self._counter = 0
        self._proto_days: Dict[str, int] = {}
        self._trades_seen = 0
        # PERFORMANCE (Tier A item 6, no rule change): cursor into
        # the communication layer's signals_delivered list for the
        # delayed-signal drift in step(). The list is append-only
        # (CommunicationLayer.step extends it with due signals,
        # all with day_delivered <= the delivery day), so entries
        # before the cursor — all delivered on earlier days, hence
        # with day_delivered < the day being scanned — cannot
        # match today's filter. _signals_cursor is the index just
        # past the last scanned entry, advanced at the end of each
        # step's scan; it therefore also sees entries appended
        # between steps (e.g. a test appending a signal directly),
        # which a "record len before comm.step()" cursor would
        # miss. _signals_cursor_start / _signals_cursor_day
        # remember where the current day's scan started, so a
        # repeat scan for the same day (not a run path —
        # base.step() advances the day) re-scans from the same
        # start, exactly as the old full scan did. Plain ints,
        # pickled with the world; pre-cursor checkpoints fall
        # back via getattr to 0 / None, which degrades to a full
        # scan for one step.
        self._signals_cursor = 0
        self._signals_cursor_start = 0
        self._signals_cursor_day = None
        self._persons = self._build_persons()

    # -- persons ------------------------------------------------------
    def _build_persons(self) -> List[Dict]:
        persons: Dict[str, Dict] = {}
        place_town = {}
        for pid, _kind, _name, parent in NAMED_PLACES:
            if parent.startswith("town_"):
                place_town[pid] = _town_name(parent)
        # Government holders first (they carry office titles).
        for gid, gov in self.gov.governments.items():
            h = gov.holder
            tier = "elite" if "Chancellor" in h.office or "Governor" in h.office else "high"
            persons[h.entity_id] = {
                "person_id": h.entity_id, "name": h.name,
                "office": h.office, "gov_id": gid,
                "town": gov.towns[0] if gov.towns else TOWN_IRON,
                "influence": h.influence, "tier": tier, "faction": ""}
        # Unified named characters.
        for pid, name, parent, influence, _approval in CHARACTERS:
            if pid in persons:
                continue
            if parent.startswith("town_"):
                town = _town_name(parent)
            elif parent in place_town:
                town = place_town[parent]
            else:
                town = TOWN_IRON  # country/faction-level: capital
            tier = "high"
            persons[pid] = {
                "person_id": pid, "name": name, "office": "",
                "gov_id": "", "town": town, "influence": influence,
                "tier": tier,
                "faction": parent if parent.startswith("faction_") else ""}
        return list(persons.values())

    # -- helpers ------------------------------------------------------
    def _next_id(self) -> str:
        self._counter += 1
        return f"family_{self._counter:04d}"

    def _deposit_half(self, family: Family) -> None:
        from world_sim.entity_purse import ba3_off, note_counter
        banks = [i for i in self.inst.institutions
                 if i.kind == "bank" and i.status == "operating"
                 and i.town == family.town]
        if ba3_off(self):
            bank = banks[0] if banks else None
        else:
            _bid = getattr(family, "deposit_bank_id", None)
            bank = next((i for i in banks
                         if _bid is not None
                         and i.entity_id == _bid), None)
            if bank is None and banks:
                note_counter(self, "deposit_bank_unresolved")
        if bank is not None and family.cash > 0:
            dep = 0.5 * family.cash
            family.cash -= dep
            family.deposit += dep
            bank.cash += dep
            bank.deposits += dep

    def _form_family(self, person: Dict, origin: str,
                     home_company_id: str = "") -> Optional[Family]:
        town = person["town"]
        # P2': the formation seed draw is DELETED (seeded from
        # already-seeded pop pools: invented wealth, no payer).
        # Families form with cash 0.0; cash arrives only through
        # traced flows (wages, trade, fund payments).
        transferred = 0.0
        fid = self._next_id()
        surname = _surname(person["name"])
        name = f"{surname} family — {town}"
        # Deduplicate family names within a town (pop families
        # from service companies can otherwise all collapse to
        # e.g. "Shortage family", which would also break trade
        # accounting by name in the run script layer).
        existing = {f.name for f in self.families.values()}
        if name in existing:
            for suffix in ("II", "III", "IV", "V", "VI"):
                candidate = f"{surname} family {suffix} — {town}"
                if candidate not in existing:
                    name = candidate
                    break
        members: List[Member] = []
        head_id = person["person_id"]
        members.append(Member(head_id, person["name"], 1.0))
        for i in range(3):
            rel = round(self.rng.uniform(0.50, 1.00), 2)
            members.append(Member(f"{head_id}_kin{i+1}",
                                  f"{surname} kin {i+1}", rel))
        fam = Family(
            entity_id=fid, name=name, town=town,
            founder_person_id=person["person_id"],
            founder_name=person["name"], tier=person["tier"],
            origin=origin, members=members,
            head_person_id=head_id, head_name=person["name"],
            head_since_day=self.day, office=person.get("office", ""),
            office_gov_id=person.get("gov_id", ""),
            faction=person.get("faction", ""), formed_day=self.day,
            home_company_id=home_company_id, cash=transferred,
            cash_start=transferred)
        self._deposit_half(fam)
        self.families[fid] = fam
        self.base.family_accounts[fid] = fam
        self.budgets.register_family(fid, town, fam.tier)
        self.events.append(
            f"day {self.day}: FAMILY formed: {name} ({origin}, "
            f"founder {person['name']}, tier {fam.tier}, seed "
            f"${transferred:,.2f} transferred from pop pools in "
            f"{town}" + (f", office {fam.office}" if fam.office else "")
            + (f", home company {home_company_id}" if home_company_id else "")
            + ")")
        return fam

    # -- one day ------------------------------------------------------
    def step(self) -> None:
        # 1. Income factor from yesterday's spendable wealth.
        self.budgets.compute_income_factor(
            list(self.families.values()))
        # 2. Backbone (includes exchange trading; families in
        # family_accounts trade there via the exchange hook).
        trades_before = len(self.base.trades_list)
        self.base.step()
        self.day = self.base.day
        # Account family trades from the exchange trades list.
        # Name -> families index (usually one family per name;
        # the list preserves the original behaviour if two
        # families ever shared a name, crediting both).
        _by_name = {}
        for _fam in self.families.values():
            _by_name.setdefault(_fam.name, []).append(_fam)
        for trade in self.base.trades_list[trades_before:]:
            for fam in _by_name.get(trade.buyer, ()):
                fam.share_purchases += trade.value + trade.fee
                self.family_trades_count += 1
            for fam in _by_name.get(trade.seller, ()):
                # ECONOMIC INTEGRITY: share_sales is cash
                # actually received, i.e. value NET of any
                # capital-gain tax withheld in _trade (0 for
                # exempt / no-gain trades, and for trades
                # recorded before this package).
                fam.share_sales += trade.value - getattr(trade, "gain_tax", 0.0)
                self.family_trades_count += 1
        # 3. Communication layer.
        self.comm.step(self.day)
        # 4. Families layer.
        self._step_families()
        # Delayed-signal drift: latest delivered faction signal
        # for the family's town moves member relationships a
        # little (documented: delayed signals only).
        # Today's delivered faction signal per town, indexed
        # once (the original scanned the whole ever-growing
        # signals_delivered list per family); iterating in list
        # order and overwriting keeps the LAST signal, as before.
        _today_faction = {}
        _today_price = {}
        # GP17: resume-compat init (mirrors the cursor getattr
        # pattern): pre-change checkpoints lack the counter.
        if not hasattr(self, "_price_signals_consumed"):
            self._price_signals_consumed = 0
        # CURSOR (Tier A item 6): scan only the slice appended
        # since the previous scan, not the whole ever-growing
        # list. Iterating in list order and overwriting keeps the
        # LAST signal, as before. Fallback: if any sliced entry
        # is dated after today (out-of-order delivery, never in a
        # run — the communication layer only delivers
        # day_delivered <= day), fall back to a full scan that day
        # and park the cursor at the first future-dated entry, so
        # a later day's slice still sees it.
        _sig_list = self.comm.signals_delivered
        _sig_cursor = getattr(self, "_signals_cursor", 0)
        if _sig_cursor > len(_sig_list):
            _sig_cursor = len(_sig_list)
        if getattr(self, "_signals_cursor_day", None) == self.day:
            _sig_start = getattr(self, "_signals_cursor_start", _sig_cursor)
        else:
            _sig_start = _sig_cursor
            self._signals_cursor_start = _sig_start
            self._signals_cursor_day = self.day
        if _sig_start > len(_sig_list):
            _sig_start = len(_sig_list)
        _sig_slice = _sig_list[_sig_start:]
        _sig_scan = _sig_slice
        _sig_future_at = None
        for _i, _sig in enumerate(_sig_slice):
            if _sig.day_delivered > self.day:
                _sig_future_at = _sig_start + _i
                break
        if _sig_future_at is not None:
            _sig_scan = _sig_list
        for _sig in _sig_scan:
            if _sig.kind == "faction" and _sig.day_delivered == self.day:
                _today_faction[_sig.to_town] = _sig.value
            if _sig.kind == "price" and _sig.day_delivered == self.day:
                _today_price[_sig.to_town] = _sig.value
                self._price_signals_consumed += 1
        if _sig_future_at is not None:
            self._signals_cursor = _sig_future_at
        else:
            self._signals_cursor = len(_sig_list)
        for fam in self.families.values():
            if fam.town in _today_faction:
                sig = _today_faction[fam.town]
                fam.trust_signal = sig
                # DEMOGRAPHIC PACKAGE: drift every member
                # except the CURRENT head (by person_id, not
                # by list position).  Old code drifted
                # members[1:], which permanently excluded
                # whoever sat at index 0 — usually the
                # founder, even after they stopped being
                # head.  The founder now drifts like any
                # other non-head member.
                for member in fam.members:
                    if member.person_id == fam.head_person_id:
                        continue
                    member.relationship = max(
                        0.0, min(1.0, member.relationship
                                 + (sig - 0.5) * 0.01))
        for fam in self.families.values():
            if fam.town in _today_price:
                fam.latest_delivered_price = _today_price[fam.town]
        # 5. Member churn, dissolution, and merger (package).
        self._member_churn()
        self._dissolve_and_merge()

    def _step_families(self) -> None:
        # PERFORMANCE (2026-10-25 refactor, no rule change):
        # founder and home-company sets, built once per call
        # instead of an any() scan over all families per person
        # and per company.  Families form during this call, so
        # the sets are refreshed after formation below (the
        # qualifying-company loop re-reads them via _home_ids).
        _founder_ids = {f.founder_person_id for f in self.families.values()}
        _home_ids = {f.home_company_id for f in self.families.values() if f.home_company_id}
        # Important-character families by threshold.
        for person in self._persons:
            if person["person_id"] in _founder_ids:
                continue
            if person["influence"] >= 0.60:
                self._proto_days[person["person_id"]] = \
                    self._proto_days.get(person["person_id"], 0) + 1
                if self._proto_days[person["person_id"]] >= 2:
                    self._form_family(person, "important")
        # Pop-produced families: at most one per day, first
        # qualifying company by cash (deterministic order).
        # Refresh the home-company set after important-family
        # formation above, so a company that just gained a
        # family is not also used for a pop family this day.
        _home_ids = {f.home_company_id for f in self.families.values() if f.home_company_id}
        qualifying = []
        for comp in self.registry.companies.values():
            if comp.status != "operating":
                continue
            # Lantern/generator/distributor companies are
            # excluded: lantern cash is pre-existing supply-chain
            # cash (not run-accumulated profit), and grid cash is
            # backbone grid cash.  Pop families must come from
            # run-built enterprises (construction, service,
            # utility, telecom, waste hauling).
            if comp.kind in ("lantern", "generator", "distributor"):
                continue
            if comp.town not in TOWNS:
                continue
            if comp.entity_id in _home_ids:
                continue
            if (comp.cash >= POP_CASH_THRESHOLD
                    and comp.profit_total >= POP_PROFIT_THRESHOLD
                    and comp.workforce >= POP_WORKFORCE_THRESHOLD):
                qualifying.append(comp)
        if qualifying:
            qualifying.sort(key=lambda c: -c.cash)
            comp = qualifying[0]
            person = {"person_id": f"pop_{comp.entity_id}",
                      "name": f"Founder — {comp.name}",
                      "office": "", "gov_id": "", "town": comp.town,
                      "influence": 0.60, "tier": "medium", "faction": ""}
            self._form_family(person, "pop", home_company_id=comp.entity_id)
        # HOOK (demographics layer): an ageing death queued by
        # DemographicsWorld.trigger_ageing_death(town) is
        # consumed here, on the next families step, by
        # succeeding the longest-serving head in that town
        # (smallest head_since_day, deterministic) with
        # trigger "ageing death (demographic layer)".  Absent
        # the hook (no pending deaths) this loop does nothing
        # and all earlier runs and tests are unchanged.  The
        # run script never queues a death from aggregate
        # population counts — that would invent an identity —
        # so run ageing-death successions are expected to be
        # 0; the mechanism is proved in tests, where a death
        # is explicitly triggered.
        pending = getattr(self, "pending_ageing_deaths", {}) or {}
        for town, count in list(pending.items()):
            if count <= 0:
                continue
            eligible = sorted(
                (f for f in self.families.values()
                 if f.town == town and len(f.members) > 1),
                key=lambda f: (f.head_since_day, f.entity_id))
            for fam in eligible[:count]:
                self._succeed(fam, "ageing death (demographic layer)")
            pending[town] = max(0, count - len(eligible[:count]))
        # Daily budgets + succession + control.
        _control_cache: Dict[str, tuple] = {}
        removed_entities = {r.entity for r in self.base.base.removed_roles}
        for fam in list(self.families.values()):
            self.budgets.family_day(fam, members=len(fam.members))
            self._family_trade(fam)
            # Control: largest holder + >= 10% of outstanding.
            # Top-two holders per ticker are cached at the
            # ticker's holdings version (see exchange
            # _holdings_version): a trade on one ticker does not
            # invalidate another ticker's cache, and the cache
            # is recomputed from the live holdings dict whenever
            # that ticker's version changed, so the result is
            # identical to scanning held.items() at this point
            # in the family loop (after this family's trade).
            # others = max shares among non-treasury holders
            # other than this family: if the family is a top
            # holder, that is the second-largest share count
            # (equal to the family's own count on a tie); if
            # not, it is the largest share count.  Only the
            # share VALUES matter for the comparison, so
            # tracking the two largest values is exact.
            fam.controls = []
            for listing in self.base.listings:
                if listing.status != "listed":
                    continue
                held = self.base.holdings.get(listing.ticker, {})
                fam_shares = held.get(f"FAM:{fam.entity_id}", 0)
                if fam_shares <= 0:
                    continue
                _ver = getattr(self.base, "_holdings_version", {}).get(listing.ticker, 0)
                _cached = _control_cache.get(listing.ticker)
                if _cached is None or _cached[0] != _ver:
                    _out = listing.shares_issued - held.get(
                        f"TREASURY:{listing.company_id}", 0)
                    _top1 = 0
                    _top2 = 0
                    for _k, _v in held.items():
                        if _k.startswith("TREASURY:"):
                            continue
                        if _v > _top1:
                            _top2 = _top1
                            _top1 = _v
                        elif _v > _top2:
                            _top2 = _v
                    _cached = (_ver, _out, _top1, _top2)
                    _control_cache[listing.ticker] = _cached
                _, outstanding, _top1, _top2 = _cached
                if outstanding <= 0:
                    continue
                others = _top2 if fam_shares >= _top1 else _top1
                if (fam_shares / outstanding >= CONTROL_SHARE_THRESHOLD
                        and fam_shares >= others):
                    fam.controls.append(
                        f"{listing.ticker} "
                        f"({fam_shares}/{outstanding} = "
                        f"{fam_shares / outstanding:.0%})")
            # Succession triggers (DEMOGRAPHIC PACKAGE):
            # home closure, court removal, retirement
            # backstop (180 days), kin alienation — in
            # that order.  NO 45-day term trigger: a
            # succession is now caused by an event or by
            # retirement/alienation, not by the calendar
            # alone.  Ageing retirement is triggered by
            # the demographic package layer (above this
            # layer, where elderly mortality is visible),
            # not here, because this layer cannot see
            # demographic cohorts.
            trigger = None
            if fam.home_company_id:
                home = self.registry.companies.get(fam.home_company_id)
                if home is not None and home.status == "closed":
                    trigger = "home company closed"
                elif home is not None and home.name in removed_entities:
                    trigger = "court role removal naming home company"
            if trigger is None and self.day - fam.head_since_day >= RETIREMENT_BACKSTOP_DAYS:
                trigger = f"retirement backstop ({RETIREMENT_BACKSTOP_DAYS} days headship)"
            if trigger is None and len(fam.members) > 1:
                kin = [m for m in fam.members
                       if m.person_id != fam.head_person_id]
                if kin and all(m.relationship < DRIFT_ALIENATION_THRESHOLD
                               for m in kin):
                    trigger = "kin alienation (all kin relationships below 0.50)"
            if trigger is not None and len(fam.members) > 1:
                self._succeed(fam, trigger)

    def _holdings_for(self, fam: Family) -> int:
        """Share holdings for a family, 0 if none."""
        try:
            held = self.base.holdings.get("", {})
            total = 0
            for listing in self.base.listings:
                held = self.base.holdings.get(listing.ticker, {})
                total += held.get(f"FAM:{fam.entity_id}", 0)
            return total
        except Exception:
            return 0

    def _member_churn(self) -> None:
        """Kin whose relationship to the head falls below
        0.30 leave the family.  A leaver joins another
        family in the same town with fewer than 6 members
        (fewest members first, deterministic), at
        relationship 0.60 — a new household, not a
        deletion from the sim.  If no recipient family
        exists in that town, the leaver is counted as
        left and is removed (the only case where total
        membership falls).  The head never leaves by
        churn; a head leaves only by succession.
        """
        for fam in list(self.families.values()):
            leavers = [m for m in fam.members
                       if m.person_id != fam.head_person_id
                       and m.relationship < LEAVE_RELATIONSHIP_THRESHOLD]
            for leaver in leavers:
                fam.members.remove(leaver)
                self.member_leaves += 1
                recipients = [g for g in self.families.values()
                              if g.entity_id != fam.entity_id
                              and g.town == fam.town
                              and len(g.members) < 6]
                if recipients:
                    recipients.sort(key=lambda g: (len(g.members), g.entity_id))
                    dest = recipients[0]
                    dest.members.append(Member(
                        leaver.person_id, leaver.name, JOIN_RELATIONSHIP))
                    self.member_joins += 1
                    self.events.append(
                        f"day {self.day}: MEMBER LEFT {fam.name}: "
                        f"{leaver.name} joined {dest.name} "
                        f"(relationship {leaver.relationship:.2f} < 0.30)")
                else:
                    self.events.append(
                        f"day {self.day}: MEMBER LEFT {fam.name}: "
                        f"{leaver.name} left with no recipient family "
                        f"in {fam.town} (relationship "
                        f"{leaver.relationship:.2f} < 0.30)")

    def _transfer_family_cash_to_family(self, source: Family, dest: Family) -> float:
        """P3: move a dissolving family's cash+deposit to a named
        surviving family (never back to a pool). Mirrors the
        deposit-withdrawal prologue of _transfer_family_cash."""
        if source.deposit > 0:
            bank = next((i for i in self.base.inst.institutions
                         if i.kind == "bank" and i.status == "operating"
                         and i.town == source.town), None)
            if bank is not None:
                bank.cash -= source.deposit
                bank.deposits -= source.deposit
            source.cash += source.deposit
            source.deposit = 0.0
        amount = float(source.cash)
        if amount <= 0:
            return 0.0
        dest.cash += amount
        source.cash = 0.0
        return amount

    def _dissolve_and_merge(self) -> None:
        """Dissolution and merger, only where they cannot
        strand a book or a share register:
        - Dissolve: <= 1 member, no office, no share
          holdings, no controls.  Cash+deposit go to a
          pop pool in town (budget spending_total is
          increased by the transfer, so the dissolved
          family's book reconciles to 0 before it is
          removed from families, family_accounts, and
          household budgets).
        - Merge: <= 2 members, no office, no holdings,
          no controls, same town, same non-empty
          faction as a larger family.  Members join the
          survivor at 0.60, cash+deposit transfer to the
          survivor (merged spending += transfer,
          survivor income += transfer, so both books
          reconcile), merged family is removed.
        Families that do not meet these conditions are
        NOT dissolved or merged — in particular, a
        family with share holdings or an office is
        never deleted, because that would strand the
        register or the government holder.  Such a
        family with <= 1 member simply has no
        succession (len > 1 is required) and is
        reported as dormant by the package layer.
        """
        # 6442 assignment identity: survivor assigned at
        # dissolve/merge eligibility from existing
        # same-town families, members desc, entity_id
        # tiebreak (parent rule); paired transfer below,
        # assignment recorded on the dissolving family.
        # No survivor and no town government -> dormant
        # retained purse + named unfilled row, never
        # pooled/deleted. Off: parent form exact.
        _ba3_on = not bool(getattr(getattr(self, "cw", None),
                                   "_ba3_off_flag", False))
        # Dissolution.
        for fam in list(self.families.values()):
            if len(fam.members) > 1 or fam.office:
                continue
            if self._holdings_for(fam) > 0 or fam.controls:
                continue
            transfer = fam.cash + fam.deposit
            same_town = [g for g in self.families.values()
                         if g.entity_id != fam.entity_id
                         and g.town == fam.town
                         and len(g.members) > 1]
            same_town.sort(key=lambda g: (-len(g.members), g.entity_id))
            dest = same_town[0] if same_town else None
            dest_label = "treasury"
            if dest is not None:
                if _ba3_on:
                    fam.dissolve_survivor_id = dest.entity_id
                moved = self._transfer_family_cash_to_family(fam, dest)
                budget_dst = self.budgets.household.get(dest.entity_id)
                if budget_dst is not None:
                    budget_dst.income_total += moved
                    if _ba3_on:
                        budget_dst.income_paid_total = float(
                            getattr(budget_dst, "income_paid_total", 0.0)) + moved
                dest_label = dest.name
            else:
                gov = self.gov.governments.get(f"town_{fam.town.lower()}")
                if gov is not None:
                    if fam.deposit > 0:
                        bank = next((i for i in self.base.inst.institutions
                                     if i.kind == "bank" and i.status == "operating"
                                     and i.town == fam.town), None)
                        if bank is not None:
                            bank.cash -= fam.deposit
                            bank.deposits -= fam.deposit
                        fam.cash += fam.deposit
                        fam.deposit = 0.0
                    gov.add_revenue(float(fam.cash))
                    fam.cash = 0.0
                else:
                    # No surviving family and no town government:
                    # the family stays dormant with its cash (never
                    # to a pool); the record is NOT popped.
                    if _ba3_on:
                        rows = getattr(self, "ba3_unfilled_rows", None)
                        if rows is None:
                            rows = self.ba3_unfilled_rows = []
                        rows.append({
                            "day": int(getattr(self, "day", 0)),
                            "town": str(getattr(fam, "town", "")),
                            "kind": "family_dissolve_survivor",
                            "family_id": str(fam.entity_id),
                            "amount": float(transfer),
                            "reason": "survivor_unresolved_frozen",
                            "source_leg_id": (
                                f"ba3:dissolve:{fam.entity_id}:"
                                f"{int(getattr(self, 'day', 0))}")})
                    self.events.append(
                        f"day {self.day}: FAMILY DORMANT: {fam.name} "
                        f"({fam.town}, 1 member, ${transfer:,.2f}, no destination)")
                    continue
            budget = self.budgets.household.get(fam.entity_id)
            if budget is not None:
                budget.spending_total += transfer
                if _ba3_on:
                    budget.spending_paid_total = float(
                        getattr(budget, "spending_paid_total", 0.0)) + transfer
            self.events.append(
                f"day {self.day}: FAMILY DISSOLVED: {fam.name} "
                f"({fam.town}, 1 member, ${transfer:,.2f} to {dest_label})")
            self.families.pop(fam.entity_id, None)
            self.base.family_accounts.pop(fam.entity_id, None)
            self.budgets.household.pop(fam.entity_id, None)
            self.families_dissolved += 1
        # Merger.
        for fam in list(self.families.values()):
            if len(fam.members) > MAX_MEMBERS_BEFORE_MERGE or fam.office:
                continue
            if self._holdings_for(fam) > 0 or fam.controls:
                continue
            if not fam.faction:
                continue
            survivors = [g for g in self.families.values()
                         if g.entity_id != fam.entity_id
                         and g.town == fam.town
                         and g.faction == fam.faction
                         and len(g.members) > len(fam.members)]
            if not survivors:
                continue
            survivors.sort(key=lambda g: (-len(g.members), g.entity_id))
            dest = survivors[0]
            if _ba3_on:
                fam.dissolve_survivor_id = dest.entity_id
            transfer = fam.cash + fam.deposit
            # Deposit withdrawal first (bank, if any).
            if fam.deposit > 0:
                bank = next((i for i in self.base.inst.institutions
                             if i.kind == "bank" and i.status == "operating"
                             and i.town == fam.town), None)
                if bank is not None:
                    bank.cash -= fam.deposit
                    bank.deposits -= fam.deposit
                fam.cash += fam.deposit
                fam.deposit = 0.0
            dest.cash += fam.cash
            fam.cash = 0.0
            budget_src = self.budgets.household.get(fam.entity_id)
            if budget_src is not None:
                budget_src.spending_total += transfer
                if _ba3_on:
                    budget_src.spending_paid_total = float(
                        getattr(budget_src, "spending_paid_total", 0.0)) + transfer
            budget_dst = self.budgets.household.get(dest.entity_id)
            if budget_dst is not None:
                budget_dst.income_total += transfer
                if _ba3_on:
                    budget_dst.income_paid_total = float(
                        getattr(budget_dst, "income_paid_total", 0.0)) + transfer
            for member in list(fam.members):
                if member.person_id == dest.head_person_id:
                    continue
                dest.members.append(Member(
                    member.person_id, member.name, JOIN_RELATIONSHIP))
            self.events.append(
                f"day {self.day}: FAMILY MERGED: {fam.name} into "
                f"{dest.name} ({fam.town}, faction {fam.faction}, "
                f"${transfer:,.2f} transferred)")
            self.families.pop(fam.entity_id, None)
            self.base.family_accounts.pop(fam.entity_id, None)
            self.budgets.household.pop(fam.entity_id, None)
            self.families_merged += 1

    def _family_trade(self, fam: Family) -> None:
        """One direct family trade per day, in addition to the
        exchange round.  The exchange round picks one buyer per
        listing per day from ~170 traders, so a family at the
        end of the buyer list is almost never picked; without a
        direct trade, families would (in practice) never hold
        shares at all, and dynasty control could never be
        proved.  This trade is a real transfer: family cash
        falls by value + 1% fee, the seller (treasury -> listed
        entity, or a pop pool) receives value, the fee goes to
        the exchange (or the listing town government before it
        operates), holdings move, and the price moves +0.2%.
        Recorded in the families layer, not in the exchange
        trades list, so exchange trade counts are not inflated
        by family trades — both counts are reported separately."""
        if fam.cash <= 100.0:
            return
        listings = [l for l in self.base.listings
                    if l.status == "listed"]
        if not listings:
            return
        # REGISTRY (phase 2): a family trades listings from its OWN
        # country only. The old fallback (any listing when no
        # same-town listing existed) would let an the second entry family
        # buy the first entry shares — cross-border principal with no
        # trade mechanism. first-entry-only: same-country is every
        # listing, so the fallback is unchanged.
        from world_sim.country_registry import get_registry
        _reg = get_registry(self.base.cw)
        _fc = _reg.country_of_town(fam.town) or PRIMARY_COUNTRY_ID
        town_listings = [l for l in listings if l.town == fam.town]
        same_country = [l for l in listings
                        if (_reg.country_of_town(l.town) or PRIMARY_COUNTRY_ID) == _fc]
        candidates = town_listings or same_country
        if not candidates:
            # No listing in this family's country yet (a young
            # the second entry market): no trade, not a cross-border one.
            return
        # Prefer a listing with treasury shares to sell, then
        # rotate by family and day so all families do not pile
        # onto the first ticker every day (which would push
        # that one price up mechanically, not by demand).
        candidates.sort(key=lambda l: (
            0 if self.base.holdings.get(l.ticker, {}).get(
                f"TREASURY:{l.company_id}", 0) > 0 else 1,
            l.ticker))
        try:
            fam_num = int(fam.entity_id.split("_")[1])
        except Exception:
            fam_num = 0
        listing = candidates[(self.day + fam_num) % len(candidates)]
        held = self.base.holdings.get(listing.ticker, {})
        treasury = held.get(f"TREASURY:{listing.company_id}", 0)
        seller_key = None
        if treasury > 0:
            seller_key = f"TREASURY:{listing.company_id}"
        else:
            # T3: no pop pools exist; no POP: seller can exist.
            return
        # GP17: size on the latest delivered price when one has
        # arrived and is positive; otherwise the live listing
        # price (parent behaviour — also the guard against a
        # divide by zero on no-listing days, when the delivered
        # price is 0.0). Cash debit below stays live.
        _sizing_price = getattr(
            fam, "latest_delivered_price", None)
        if _sizing_price is None or _sizing_price <= 0:
            _sizing_price = listing.price
        shares = min(10, int(fam.cash // (_sizing_price * 1.01)))
        if shares <= 0:
            return
        shares = min(shares, held.get(seller_key, 0))
        if shares <= 0:
            return
        value = shares * listing.price
        fee = 0.01 * value
        if fam.cash < value + fee:
            return
        fam.cash -= value + fee
        fam.share_purchases += value + fee
        if seller_key.startswith("TREASURY:"):
            self.base._entity_add_cash(listing, value)
        _fex = self.base._exchange_for_country(_fc)
        if _fex is not None \
                and _fex.status == "operating":
            _fex.cash += fee * 0.5
            _fex.fees_total += fee * 0.5
            gov = self.gov.governments.get(
                f"town_{_fex.town.lower()}")
            if gov is not None:
                gov.add_revenue(fee * 0.5)
        else:
            gov = self.gov.governments.get(
                f"town_{listing.town.lower()}")
            if gov is not None:
                gov.add_revenue(fee)
        held[seller_key] -= shares
        if held[seller_key] <= 0:
            del held[seller_key]
        held[f"FAM:{fam.entity_id}"] = held.get(
            f"FAM:{fam.entity_id}", 0) + shares
        _hv = getattr(self.base, "_holdings_version", None)
        if isinstance(_hv, dict):
            _hv[listing.ticker] = _hv.get(listing.ticker, 0) + 1
        # Small demand signal (+0.2%), not +1%: with ~17
        # families trading daily, +1% per trade compounded
        # mechanically into triple-digit prices in the first
        # version of this layer.
        listing.price = min(200.0, max(0.50, listing.price * 1.002))
        listing.price_history.append(listing.price)
        self.family_direct_trades += 1

    def _succeed(self, fam: Family, trigger: str) -> None:
        before_head = fam.head_name
        before_office = fam.office
        before_wealth = fam.cash + fam.deposit + fam.shares_value(self.base)
        candidates = [m for m in fam.members
                      if m.person_id != fam.head_person_id]
        if not candidates:
            return
        heir = max(candidates, key=lambda m: m.relationship)
        fam.head_person_id = heir.person_id
        fam.head_name = heir.name
        fam.head_since_day = self.day
        fam.succession_count += 1
        office_after = before_office
        if fam.office and heir.relationship >= 0.60:
            # Real succession in the backbone government holder.
            # DEMOGRAPHIC PACKAGE: approval is INHERITED,
            # not hard-reset to 0.60.  New approval blends
            # the outgoing holder's approval with the
            # heir's relationship: 0.5 * old + 0.5 * heir.
            # A popular outgoing holder does not become
            # exactly average overnight, and an unpopular
            # one does not get a free reset.
            gov = self.gov.governments.get(fam.office_gov_id)
            if gov is not None:
                old_approval = float(getattr(gov.holder, "approval", 0.60)) \
                    if getattr(gov, "holder", None) is not None else 0.60
                new_approval = max(0.0, min(1.0,
                    0.5 * old_approval + 0.5 * heir.relationship))
                gov.holder = OfficeHolder(
                    heir.person_id, heir.name, fam.office,
                    heir.relationship, new_approval)
        elif fam.office:
            office_after = ""
            fam.office = ""
            fam.office_gov_id = ""
        after_wealth = fam.cash + fam.deposit + fam.shares_value(self.base)
        record = (f"day {self.day}: SUCCESSION in {fam.name}: "
                  f"{before_head} -> {heir.name} "
                  f"(relationship {heir.relationship:.2f}, trigger: "
                  f"{trigger}); office {before_office or 'none'} -> "
                  f"{office_after or 'lost'}; family wealth "
                  f"${before_wealth:,.2f} -> ${after_wealth:,.2f} "
                  f"(wealth held at family level, control passes, "
                  f"cash does not move between persons)")
        fam.succession_history.append(record)
        self.events.append(record)

    def run(self, days: int) -> "FamiliesWorld":
        for _ in range(days):
            self.step()
        return self

    # -- passthroughs for the run script -------------------------------
    @property
    def exchange(self):
        return self.base.exchange

    @property
    def utilities(self):
        return self.base.utilities

    @property
    def waste_haulers(self):
        return self.base.waste_haulers

    @property
    def tax_by_bracket(self):
        return self.base.tax_by_bracket

    @property
    def tax_by_level(self):
        return self.base.tax_by_level

    @property
    def court_paid_from_company_total(self):
        return self.base.comp.court_paid_from_company_total

    def validate(self):
        checks: List[str] = []
        gaps: List[str] = []
        # Family book reconciliation: cash+deposit = seed + income
        # - spending - tax + dividends - purchases + sales
        # - vehicle payments (purchase/fuel/maint/repair) + vehicle
        # sales. The vehicle totals are charged by the vehicles
        # layer outside the budgets (P-V3); they must be counted
        # here or every vehicle-owning family fails this check.
        for fam in self.families.values():
            budget = self.budgets.household.get(fam.entity_id)
            if budget is None:
                gaps.append(f"{fam.name}: no household budget")
                continue
            from world_sim.entity_purse import ba3_off as _off
            _inc = budget.income_total if _off(self) else float(getattr(budget,"income_paid_total",0.0))
            _sp = budget.spending_total if _off(self) else float(getattr(budget,"spending_paid_total",0.0))
            _tax = budget.tax_total if _off(self) else float(getattr(budget,"tax_paid_total",0.0))
            expected = (fam.cash_start + _inc
                        - _sp - _tax
                        + fam.dividends_total - fam.share_purchases
                        + fam.share_sales
                        - fam.vehicle_purchase_total
                        - fam.vehicle_fuel_total
                        - fam.vehicle_maint_total
                        - fam.vehicle_repair_total
                        + fam.vehicle_sale_total)
            actual = fam.cash + fam.deposit
            if abs(expected - actual) > 1.0:
                gaps.append(
                    f"{fam.name}: book reconciliation off by "
                    f"${actual - expected:,.2f} (expected "
                    f"${expected:,.2f}, actual ${actual:,.2f})")
            else:
                checks.append(
                    f"{fam.name} ({fam.origin}, {fam.town}): cash "
                    f"${fam.cash:,.2f} + deposits ${fam.deposit:,.2f} "
                    f"+ shares ${fam.shares_value(self.base):,.2f} = "
                    f"wealth ${fam.wealth(fam.shares_value(self.base)):,.2f}; "
                    f"controls: {fam.controls or 'none'}; office: "
                    f"{fam.office or 'none'}; successions: "
                    f"{fam.succession_count}")
        # Share register still reconciles (exchange layer).
        for listing in self.base.listings:
            if listing.status == "listed" and not self.base._register_reconciles(listing):
                gaps.append(f"{listing.ticker}: register does not reconcile")
        comm_checks, comm_gaps = self.comm.validate()
        checks.extend(comm_checks)
        gaps.extend(comm_gaps)
        bud_checks, bud_gaps = self.budgets.validate()
        checks.extend(bud_checks)
        gaps.extend(bud_gaps)
        passed, base_checks, base_gaps = self.base.validate()
        checks.extend(base_checks)
        gaps.extend(base_gaps)
        return len(gaps) == 0, checks, gaps
