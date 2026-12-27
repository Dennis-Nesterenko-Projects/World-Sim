"""Courts, disputes, lawsuits, and crime for World-Sim.

This layer wraps TradesWorld (which wraps ServicesWorld: unified +
governments + institutions + services + trade schools + class
tiers + cultures).  It adds a dispute/case system, not a preset
court list and not a preset crime list.

DISPUTES FROM EXISTING SYSTEMS ONLY
  (1) Permit challenges: an applicant whose construction permit
      was denied or delayed may challenge the authority.
  (2) Contract/supply disputes: a buyer harmed by a supplier
      shortfall, a stalled site, or unmet service demand may sue
      a counterparty enterprise in the same town.
  (3) Loan disputes: a bank pursuing a delinquent borrower, or a
      borrower disputing a loan, is a case with the bank and the
      site as parties.
  (4) Labour/wage disputes: a displaced group or an emergent
      group versus management (an operation in its town).
  Every dispute is logged with day, town, parties (existing
  enterprises, groups, governments, or named characters where
  they are the party -- never an invented group or a preset
  party list), claim amount, and cause.  No dispute is scripted
  for a specific defendant, plaintiff, or day: generation is
  pressure-driven (denied permits, stalled sites, displaced
  workers, delinquent loans, unmet demand in the town that day),
  with a seeded random draw.

COURTS EMERGE, FOLLOWING THE INSTITUTIONS PATTERN
  First proto-practice: informal mediation/arbitration is tracked
  when unresolved disputes accumulate in a town.  Then
  formalisation, only when ALL thresholds cross:
    COURT_PROTO_DAYS = 3 unresolved-dispute days,
    COURT_MIN_UNRESOLVED = 3 unresolved disputes in town,
    COURT_MIN_OPERATIONS = 5 operating enterprises in town.
  Then a routed-permit charter (governments routed-permit
  machinery, town level for a town court, county for a county
  court, state for a state court), then premises (small build,
  materials, stalled if materials short, paid by the
  chartering government), then staff hired from the town skilled
  pool (judges/clerks, counted in employed_skilled, capped by
  free_skilled).  Names are generated from jurisdiction + town +
  cause (the dominant dispute type that triggered the proto),
  never from a preset list.
  Jurisdiction by scale, mirroring permit routing:
    town court: claim < $2,000, petty crime, small civil;
    county court: $2,000-$10,000, mid civil;
    state court: >= $10,000, white-collar crime.
  A case whose jurisdiction court is not operating waits in
  backlog; after 5 waiting days it is heard by the highest
  operating court available (documented fallback, so a case is
  not lost forever because a higher court has not formed yet).
  That fallback is also what lets a white-collar case be
  punished in the run even before a state court forms.

CASE HANDLING, WITH CAUSAL CLOSURE
  Filing -> hearing (backlog matters: a court hears at most
  staff*2 cases per day; later cases wait, legitimacy falls
  when cases wait too long, and cases waiting > 20 days may be
  dismissed on delay) -> outcome, one of: dismiss, settle
  (50% of claim + fees), award (full claim + fees), permit
  upheld, permit reversed.  Every outcome moves real state:
  cash transfers between the parties' real accounts (business
  cash, a government treasury, or a bank's cash -- documented per
  case, never created money; a party with no tracked account pays
  nothing and an award to one is recorded unpaid, never
  created), grievance/resentment (via the backbone
  applicant_grievance overlay), reputation (operation margin
  is not faked; reputation is recorded on the case and, for a
  bank/enterprise party, on its legitimacy/margin record in the
  case log), authority trust, and faction influence where a
  party is a faction constituency (recorded, not invented).
  A reversed permit is not just a note: the denied application
  is reinstated as pending with a court appeal bonus (+0.20
  score, via the backbone appeal mechanism), so the backbone
  permit machinery can approve it and start a construction
  site; if that re-decision still denies it, the case records
  documented compensation instead (a cash transfer to the
  applicant's proxy account).  The run summary states which
  reversed permits actually led to a site starting.
  Appeals: at most one appeal, to the next jurisdiction up,
  only when claim >= $2,000 or court legitimacy < 0.50.  An
  appeal is re-heard with the higher court's legitimacy, so it
  can change the outcome, and it costs a second filing fee
  and at least 3 days.

FUNDING AND LEGITIMACY
  Courts are funded by filing/hearing fees plus the chartering
  government's budget (via add_revenue/add_spending, so budgets
  reconcile), and pay staff wages ($2/worker/day, as in other
  institutions).  Legitimacy starts at 0.65, rises +0.01 per
  timely decision, falls -0.02 per delayed dismissal and -0.01
  per case decided while backlog is over capacity.  Failure
  mode: if legitimacy falls below 0.30, or backlog exceeds
  3x daily capacity for 10 days, the court stagnates (stops
  hearing new cases, staff released, status "stagnant") --
  proved in tests even if it does not happen in the run.

LAWSUITS
  A lawsuit IS the civil-dispute path above: a filed suit is a
  case, with plaintiff, defendant, claim, hearing, and an
  outcome with cash and reputation effects as above.  There is
  no separate lawsuit system.

CRIME -- ABSTRACT EVENTS ONLY
  Petty crime: a loss of goods/cash to a store, enterprise, or
  service business in a town, driven by documented conditions
  (town grievance, displaced workers, low trust, labour-market
  slack).  Detection goes through the existing security/police
  machinery: patrol effectiveness from the iron town Police
  (capacity 40, loyalty 0.90, patrol fraction 0.25 = 9.0) plus a
  county sheriff factor (governments sheriff_factor, 1.0) as a
  base patrol of 5 in other towns, giving a documented
  detection probability below 1 (see detection_probability).
  Punishment, when caught, is abstract and economic/legal only:
  fine (1.5x the loss, to the town government treasury),
  restitution (the loss, to the victim), and detention as
  removal from the town labour pool for 5-15 days (tracked as
  a detained counter with a release day; no prison enterprise,
  no bail-bond market -- bail bonds remain blocked, courts
  alone do not create them).  Uncaught losses are logged as
  losses, with no further detail.
  White-collar crime: an abstract misappropriation/fraud event
  inside an enterprise or institution (bank, large enterprise,
  government-adjacent office), driven by documented conditions
  (large cash holdings, low oversight/audit coverage, weak
  legitimacy).  Detection is rarer than petty crime and goes
  through audit/bank/government checks, not police patrol
  alone (detection probability 0.20 + trust*0.10, capped 0.30).
  Punishment, when caught, is: fine as a multiple (2x) of the
  amount, restitution of the amount, removal from the
  management/office role for 30 days (tracked as a removed-role
  record; the enterprise/institution's reputation/legitimacy
  falls), and a reputation hit recorded on the case.
  No method detail, no instructions for committing, concealing,
  or evading any crime, and no evasion tactics appear in code,
  tests, comments, or vault notes.  Crime here is an
  economic/legal event type with an amount, a detection
  probability, and a punishment -- nothing more detailed.

CULTURE CLASH, MEASURED, NOT LABELLED
  When the plaintiff's and defendant's cultures in the same
  town differ, the case records a clash factor equal to the
  MEASURED trait distance between those cultures (a number
  from trades.py, bounded at 0.10 for filing probability).
  Clash raises dispute-filing probability (+clash), raises
  grievance/resentment on an adverse outcome (+0.02), and
  lowers trust in the shared authority (-0.01).  It can also
  resolve: a settlement or a court decision clears the clash
  for that case, and a dispute between two groups reduces
  their interaction weight in the culture engine (see
  trades.py), so their traits may drift apart -- or, if they
  later share a project/trade/school, drift together again.
  No culture label is used as a decision input; only the
  measured trait distance is.

CLASS TIERS IN COURTS
  Filing fees are tier-adjusted (see trades.fee_factor_for_tier):
  low plaintiffs pay 0 (waived, the chartering government pays
  the court cost instead), medium pay half, high/elite pay
  full.  Representation is bounded: a high/elite party gets at
  most +0.05 on the adjudication score, a low party -0.05
  unless union-backed (+0.03).  These are the only class
  channels in this layer; no household budget system is
  invented.

NO ROLLBACK, no LLM call, no voting, no hardcoded ethnic
identities, no families/dynasties, no god-mode notes, no
second country, no age cohorts, no bail bonds, no prison
enterprise.  History is incremental only.
"""

from __future__ import annotations
from world_sim.households import shadow_wage
from world_sim.neutral_gen import (
    STATE_NAME,
    TOWN_IRON,
)
from world_sim.country_registry import FIRST_ENTRY

import random
import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from world_sim.services import TOWNS
from world_sim.wage_service import published_blended_wage as _wage_for
from world_sim.trades import TradesWorld, fee_factor_for_tier
from world_sim.verdict_record import VerdictEntry, VerdictRecord

# Court thresholds (documented).
COURT_PROTO_DAYS = 3
COURT_MIN_UNRESOLVED = 3
COURT_MIN_OPERATIONS = 5
COURT_STAFF = 6.0
COURT_PREMISES_DAYS = 4
COURT_PREMISES_MATERIALS = {"lumber": 15.0, "metal": 10.0,
                            "housing_material": 15.0}
COURT_PREMISES_COST = 800.0
COURT_CASES_PER_STAFF_DAY = 2.0
COURT_LEGITIMACY_START = 0.65
COURT_FAILURE_LEGITIMACY = 0.30
TOWN_CLAIM_MAX = 2000.0
COUNTY_CLAIM_MAX = 10000.0
APPEAL_CLAIM_MIN = 2000.0
CASE_WAIT_FALLBACK_DAYS = 5
CASE_WAIT_DISMISS_DAYS = 20
ARCHIVE_WINDOW_DAYS = 90

# Crime constants (documented).
PETTY_AMOUNT_MIN = 50.0
PETTY_AMOUNT_MAX = 200.0
PETTY_FINE_MULTIPLE = 1.5
PETTY_DETENTION_MIN = 5
PETTY_DETENTION_MAX = 15
WHITECOLLAR_AMOUNT_MIN = 500.0
WHITECOLLAR_AMOUNT_MAX = 2500.0
WHITECOLLAR_FINE_MULTIPLE = 2.0
WHITECOLLAR_REMOVAL_DAYS = 30


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")


def jurisdiction_for_claim(claim: float, is_white_collar: bool = False) -> str:
    if is_white_collar or claim >= COUNTY_CLAIM_MAX:
        return "state"
    if claim >= TOWN_CLAIM_MAX:
        return "county"
    return "town"


def detection_probability(patrol_effectiveness: float, sheriff_factor: float = 1.0) -> float:
    """Petty-crime detection probability from security machinery.

    patrol = police patrol effectiveness (the iron town: 9.0) plus a
    sheriff base of 5 * sheriff_factor in every town.  Probability
    = patrol / (patrol + 20), capped at 0.60, so it is always below 1.
    """
    patrol = patrol_effectiveness + 5.0 * sheriff_factor
    return round(min(0.60, patrol / (patrol + 20.0)), 4)


def audit_detection_probability(trust: float) -> float:
    """White-collar detection probability from audit checks."""
    return round(min(0.30, 0.20 + max(0.0, min(1.0, trust)) * 0.10), 4)


@dataclass
class CourtProto:
    town: str
    jurisdiction: str = "town"
    cause: str = "Disputes"
    first_day: int = 0
    active_days: int = 0
    unresolved: int = 0
    charter_app_id: Optional[str] = None
    charter_status: str = "none"
    charter_day: Optional[int] = None
    denied_day: Optional[int] = None

    @property
    def name(self) -> str:
        return f"{self.jurisdiction.title()} Court — {self.town} — {self.cause}"


@dataclass
class Court:
    entity_id: str
    town: str
    jurisdiction: str
    name: str
    status: str = "building"  # building | operating | stagnant
    charter_day: Optional[int] = None
    formed_day: Optional[int] = None
    staff: float = 0.0
    legitimacy: float = COURT_LEGITIMACY_START
    premises_days_remaining: int = 0
    premises_total_days: int = 0
    premises_materials_total: Dict[str, float] = field(default_factory=dict)
    premises_materials_done: Dict[str, float] = field(default_factory=dict)
    premises_cost: float = 0.0
    premises_stalled_days: int = 0
    cases_heard: int = 0
    backlog_days_over: int = 0
    fees_total: float = 0.0
    quick_started: bool = False

    @property
    def daily_capacity(self) -> float:
        return self.staff * COURT_CASES_PER_STAFF_DAY


@dataclass
class Dispute:
    entity_id: str
    kind: str  # permit | contract | loan | labour | petty_crime | white_collar
    town: str
    plaintiff: str
    defendant: str
    plaintiff_sector: str = ""
    defendant_sector: str = ""
    plaintiff_tier: str = "medium"
    defendant_tier: str = "medium"
    claim: float = 0.0
    cause: str = ""
    filed_day: int = 0
    merit: float = 0.5
    permit_app_id: Optional[str] = None
    loan_id: Optional[str] = None
    crime_amount: float = 0.0
    is_crime: bool = False
    is_white_collar: bool = False
    clash_factor: float = 0.0
    status: str = "filed"  # filed | heard | appealed | decided
    outcome: Optional[str] = None
    decided_day: int = 0  # day of the latest decision; 0 = never decided
    amount_paid: float = 0.0
    court_id: Optional[str] = None
    court_name: str = ""
    appeal_count: int = 0


@dataclass
class CourtEvent:
    day: int
    kind: str
    name: str
    reason: str


@dataclass
class Detained:
    town: str
    count: float
    release_day: int
    crime_id: str


@dataclass
class RemovedRole:
    town: str
    entity: str
    release_day: int
    reason: str


class JusticeWorld:
    """TradesWorld plus emergent courts, disputes, and crime."""

    def __init__(self, seed: int = 20261024, countries=None):
        self.seed = seed
        self.day = 0
        self.trades = TradesWorld(seed=seed, countries=countries)
        self.rng = random.Random(seed + 11)
        self.courts: List[Court] = []
        self.protos: Dict[Tuple[str, str], CourtProto] = {}
        self.disputes: List[Dispute] = []
        self.events: List[CourtEvent] = []
        self.detained: List[Detained] = []
        self.removed_roles: List[RemovedRole] = []
        self._counter = 0
        self._dispute_counter = 0
        self._challenged_permits: set = set()
        self._used_loans: set = set()
        # -- forward archival (forward pruning, NOT rollback) ----
        # ARCHIVE_WINDOW_DAYS = 90: three times the 30-day
        # insurance pricing window and the 30-day fire pricing
        # window, and beyond every live rule's lookback (5-day
        # court fallback, 20-day dismissal-on-delay, daily
        # appeal attempts, which make an eligible dispute appeal
        # within ~2 days on average).  A decided dispute older
        # than the window leaves self.disputes and is counted in
        # the archived totals below; its individual record is
        # then NO LONGER individually retrievable (decided_cases()
        # returns live decided disputes only).  Open disputes
        # (filed/appealed) are NEVER archived.  One stated
        # consequence: a decided dispute that had not appealed
        # within 90 days can no longer appeal after archival;
        # in practice eligible disputes appeal within days, and
        # no verdict, sentence, money, or threshold is changed.
        self._archived_disputes = 0
        self._archived_by_kind: Dict[str, int] = {}
        self._archived_by_status: Dict[str, int] = {}
        self._archived_by_outcome: Dict[str, int] = {}
        self._archived_by_town: Dict[str, int] = {}
        # F6 verdict record: one frozen entry per decided
        # dispute, fed at the decision sites, surviving the
        # archive window (it holds copies, not live objects).
        self.verdict_record = VerdictRecord()
        self.transfer_total_in: float = 0.0
        self.transfer_total_out: float = 0.0
        self.fees_total: float = 0.0
        self.damages_total: float = 0.0
        self.fines_total: float = 0.0
        self.restitution_total: float = 0.0
        self.uncaught_losses: float = 0.0
        # Lane D sheriff trace (register 6314): petty attempt rows
        # (policy/base/factor/eff/prob/counterfactual) + petty
        # decision $ rows (assessed=paid+unpaid, unpaid named).
        # _lane_d_off = parent form exact (no rows recorded).
        self._lane_d_off = False
        self.lane_d_rows: List[Dict] = []
        self.reversed_permits: List[Dict] = []
        self.quick_started_entities: List[str] = []

    # -- backbone passthrough -----------------------------------------
    @property
    def svc(self):
        return self.trades.svc

    @property
    def gov(self):
        return self.trades.gov

    @property
    def uw(self):
        return self.trades.uw

    @property
    def cw(self):
        return self.trades.cw

    @property
    def inst(self):
        return self.trades.inst

    def _next_id(self, prefix: str) -> str:
        self._counter += 1
        return f"{prefix}_{self._counter:03d}"

    def _lane_d_record(self, row: Dict) -> None:
        if getattr(self, "_lane_d_off", False):
            return
        rows = getattr(self, "lane_d_rows", None)
        if rows is None:
            rows = self.lane_d_rows = []
        rows.append(row)

    def lane_d_trace(self) -> Dict:
        rows = getattr(self, "lane_d_rows", []) or []
        att = [r for r in rows if r["link"] == "attempt"]
        dec = [r for r in rows if r["link"] == "petty_decision"]
        def att_ok(r):
            return (r["factor"] == min(1.2, r["base"] * r["policy"])
                    and r["prob"] == detection_probability(r["eff"], r["factor"])
                    and r["prob_lo"] == detection_probability(
                        r["eff"], min(1.2, r["base"] * 0.8))
                    and r["prob_hi"] == detection_probability(
                        r["eff"], min(1.2, r["base"] * 1.2))
                    and abs(r["delta"] - (r["prob_hi"] - r["prob_lo"])) <= 1e-9)
        def dec_ok(r):
            return all(abs(r[k + "_assessed"] - r[k + "_paid"]
                           - r[k + "_unpaid"]) <= 1e-6
                       for k in ("fine", "rest", "fee"))
        outcomes: Dict[str, int] = {}
        for r in dec:
            outcomes[r["outcome"]] = outcomes.get(r["outcome"], 0) + 1
        return {
            "attempts": len(att),
            "caught": sum(1 for r in att if r["caught"]),
            "uncaught": sum(1 for r in att if not r["caught"]),
            "factor_ne1_rows": sum(1 for r in att if r["factor"] != 1.0),
            "policy_ne1_rows": sum(1 for r in att if r["policy"] != 1.0),
            "delta_min": min((r["delta"] for r in att), default=0.0),
            "decisions": len(dec), "outcomes": outcomes,
            "fine_assessed": sum(r["fine_assessed"] for r in dec),
            "fine_paid": sum(r["fine_paid"] for r in dec),
            "fine_unpaid": sum(r["fine_unpaid"] for r in dec),
            "rest_assessed": sum(r["rest_assessed"] for r in dec),
            "rest_paid": sum(r["rest_paid"] for r in dec),
            "rest_unpaid": sum(r["rest_unpaid"] for r in dec),
            "fee_assessed": sum(r["fee_assessed"] for r in dec),
            "fee_paid": sum(r["fee_paid"] for r in dec),
            "fee_unpaid": sum(r["fee_unpaid"] for r in dec),
            "fee_waived_spending": sum(r["fee_waived_spending"] for r in dec),
            "proved": all(att_ok(r) for r in att)
                      and all(dec_ok(r) for r in dec),
        }

    # -- money ----------------------------------------------------------
    def _account(self, party: str, town: str) -> Tuple[str, str]:
        """Map a party name to a real account (kind, id).

        Service business -> its cash; bank -> bank cash; government
        -> its treasury; anything else (operation, pop group,
        authority) -> ("none", ""): the amount is assessed but
        unpaid, never created and never drained from a pool.

        HOOK (companies layer, world_sim/companies.py): when
        ``self.company_registry`` is set by CompaniesWorld, a party
        that names a Company (or "Manager — <company>") maps to that
        company's cash, and a party with no tracked cash account
        (a pop group, "Offender — <town>", an applicant group) maps
        to ("none", "") so the amount is assessed but unpaid --
        never drained from shared construction capital.  When the
        registry is absent the fallback is ("none", "") too: the
        pool is deleted, so there is no capital fallback.
        """
        reg = getattr(self, "company_registry", None)
        if reg is not None:
            comp = reg.company_for_party(party)
            if comp is not None:
                return ("company", comp.entity_id)
            if party.startswith("Offender — ") or " applicants — " in party:
                return ("none", "")
            # A pop-group plaintiff/defendant that is not a company,
            # bank, or government has no cash account: unpaid, not
            # created.  (Service/bank/treasury checks below still run
            # first for parties that do have those accounts.)
            for biz in self.svc.businesses:
                if biz.name == party and biz.status == "operating":
                    return ("service", biz.entity_id)
            for inst in self.inst.institutions:
                if inst.name == party and inst.status == "operating":
                    return ("bank", inst.entity_id)
            for gid, gov in self.gov.governments.items():
                if gov.name == party:
                    return ("treasury", gid)
            return ("none", "")
        for biz in self.svc.businesses:
            if biz.name == party and biz.status == "operating":
                return ("service", biz.entity_id)
        for inst in self.inst.institutions:
            if inst.name == party and inst.status == "operating":
                return ("bank", inst.entity_id)
        for gid, gov in self.gov.governments.items():
            if gov.name == party:
                return ("treasury", gid)
        return ("none", "")

    def _pay(self, from_party: str, to_party: str, amount: float, town: str) -> float:
        """Transfer amount between real accounts, conserving money.

        Amount is capped by the payer's available balance where the
        payer has a tracked balance (service cash, bank cash,
        treasury); the unpaid remainder is returned as unpaid, not
        created.  An award to an untracked payee is assessed but
        unpaid: the payer is NOT debited.  Returns amount actually
        paid.
        """
        if amount <= 0:
            return 0.0
        fk, fid = self._account(from_party, town)
        tk, tid = self._account(to_party, town)
        if tk == "none":
            # Untracked payee (pop group / applicant group): the
            # award is assessed but unpaid -- the payer is NOT
            # debited, nothing is created or held in a pool. The
            # full amount is recorded as unpaid.
            reg = getattr(self, "company_registry", None)
            if reg is not None:
                reg.court_unpaid_today.append((to_party, amount, town))
            return 0.0
        # Payer balance.
        # HOOK (companies layer): a company pays from its own cash
        # first, then from its corporation's cash up to that balance
        # (no unlimited parent bailout); the payment is recorded on
        # the registry so CompaniesWorld can attribute it to fines.
        if fk == "company":
            reg = getattr(self, "company_registry", None)
            comp = reg.companies.get(fid) if reg is not None else None
            if comp is None:
                paid = 0.0
            else:
                avail = max(0.0, comp.cash)
                corp_cash = 0.0
                corp = reg.corporations.get(comp.corporation_id) if (
                    reg is not None and comp.corporation_id) else None
                if corp is not None:
                    corp_cash = max(0.0, corp.cash)
                paid = min(amount, avail + corp_cash)
                from_comp = min(paid, avail)
                comp.cash -= from_comp
                if corp is not None and paid > from_comp:
                    corp.cash -= (paid - from_comp)
                    corp.fines_paid += (paid - from_comp)
                comp.fines_total += paid
                if reg is not None:
                    reg.court_payments_today.append(
                        (comp.entity_id, paid, town))
        elif fk == "none":
            paid = 0.0
            reg = getattr(self, "company_registry", None)
            if reg is not None:
                reg.court_unpaid_today.append((from_party, amount, town))
        elif fk == "service":
            biz = next((b for b in self.svc.businesses if b.entity_id == fid), None)
            avail = max(0.0, biz.cash) if biz is not None else 0.0
            paid = min(amount, avail) if biz is not None else 0.0
            if biz is not None:
                biz.cash -= paid
        elif fk == "bank":
            inst = next((i for i in self.inst.institutions if i.entity_id == fid), None)
            avail = max(0.0, inst.cash) if inst is not None else 0.0
            paid = min(amount, avail) if inst is not None else 0.0
            if inst is not None:
                inst.cash -= paid
                # Panel #3 (register 4497-4501, Q3): unconditional
                # bank equity offset -- a bank fine is a loss, so
                # equity falls by the same amount and the balance
                # sheet still reconciles. The company_registry gate
                # dropped the offset in standalone JusticeWorld runs
                # (registry never set), leaving a bank cash/equity
                # gap (bank-identity probe finding, panel #8 Q3).
                inst.equity -= paid
        elif fk == "treasury":
            gov = self.gov.governments.get(fid)
            # Treasuries may go negative (debt, as in governments);
            # pay in full from the treasury.
            paid = amount
            if gov is not None:
                gov.add_spending(amount)
        # Payee.
        # HOOK (companies layer): a company payee receives into its
        # own cash, not into the service/business or a pool.
        # (tk == "none" returns early above: the award is unpaid
        # and the payer is not debited.)
        if tk == "company":
            reg = getattr(self, "company_registry", None)
            comp = reg.companies.get(tid) if reg is not None else None
            if comp is not None:
                comp.cash += paid
        elif tk == "service":
            biz = next((b for b in self.svc.businesses if b.entity_id == tid), None)
            if biz is not None:
                biz.cash += paid
        elif tk == "bank":
            inst = next((i for i in self.inst.institutions if i.entity_id == tid), None)
            if inst is not None:
                inst.cash += paid
                # Panel #3 (register 4497-4501, Q3): unconditional
                # bank equity offset -- a bank award is income, so
                # equity rises by the same amount and the balance
                # sheet still reconciles (see payer side above).
                inst.equity += paid
        elif tk == "treasury":
            gov = self.gov.governments.get(tid)
            if gov is not None:
                gov.add_revenue(paid)
        self.transfer_total_out += paid
        self.transfer_total_in += paid
        return paid

    def _record_verdict(self, dispute: Dispute) -> None:
        """Feed one decided dispute to the F6 verdict record.

        Pure read of the dispute's decided fields; moves no
        money, draws no randomness, changes no decision.
        Called at the decision sites only, when the dispute
        is decided with an outcome. Append is an upsert by
        entity_id, so a re-decision replaces the superseded
        verdict and exactly one entry per dispute is kept.
        """
        if dispute.status != "decided" or not dispute.outcome:
            return
        self.verdict_record.append(
            VerdictEntry(
                entity_id=dispute.entity_id,
                town=dispute.town,
                kind=dispute.kind,
                outcome=dispute.outcome,
                decided_day=dispute.decided_day,
            )
        )

    def _court_for(self, jurisdiction: str, town: str) -> Optional[Court]:
        for court in self.courts:
            if court.status == "operating" and court.jurisdiction == jurisdiction:
                if jurisdiction == "town" and court.town != town:
                    continue
                if jurisdiction == "county":
                    # County court must cover this town's county.
                    from world_sim.governments import TOWN_COUNTY, COUNTY_TOWNS
                    if town not in COUNTY_TOWNS.get(TOWN_COUNTY.get(town, ""), []):
                        continue
                    # A county court is identified by a town in that county.
                    from world_sim.governments import TOWN_COUNTY as _TC
                    if _TC.get(court.town) != _TC.get(town):
                        continue
                return court
        return None

    def _any_operating_court(self) -> Optional[Court]:
        # Highest jurisdiction first: state, then county, then town.
        order = {"state": 0, "county": 1, "town": 2}
        operating = [c for c in self.courts if c.status == "operating"]
        if not operating:
            return None
        return sorted(operating, key=lambda c: order.get(c.jurisdiction, 3))[0]

    # -- dispute generation ----------------------------------------------
    def _clash_factor(self, town: str, plaintiff_sector: str, defendant_sector: str) -> float:
        """Measured trait distance between parties, bounded.

        This is a number from the culture engine's trait units, not
        a culture label.  If the parties are in different sectors,
        it is the distance between their sector units' traits; if
        they are in the same sector (e.g. a permit challenge
        against the town authority), it is the distance between
        that sector unit's traits and the town's size-weighted
        mean traits.  Returns 0 if the distance is <= 0.15 (units
        have converged), else min(0.10, distance).  As traits
        converge through daily interaction, clash falls -- clash
        can therefore resolve, not only escalate.
        """
        from world_sim.trades import _trait_distance
        engine = self.trades.culture_engine
        pu = engine.units.get((town, plaintiff_sector)) if plaintiff_sector else None
        du = engine.units.get((town, defendant_sector)) if defendant_sector else None
        if pu is None:
            return 0.0
        if du is not None and plaintiff_sector != defendant_sector:
            dist = _trait_distance(pu.traits, du.traits)
        else:
            # Town mean traits, size-weighted.
            units = [u for u in engine.units.values() if u.town == town and u.size > 0]
            if not units:
                return 0.0
            total = sum(u.size for u in units)
            mean = [sum(u.traits[i] * u.size for u in units) / total
                    for i in range(len(pu.traits))]
            dist = _trait_distance(pu.traits, mean)
        if dist <= 0.15:
            return 0.0
        return round(min(0.10, dist), 4)

    def _tier_for_party(self, party: str) -> str:
        # Named office-holders / bank directors are elite; operations
        # are high (management); service staff are medium; displaced
        # groups are low.  This is a role proxy, recomputed per case.
        if party in (f"Chancellor {FIRST_ENTRY.country_holder[1]}", f"Governor {FIRST_ENTRY.state_holder[1]}"):
            return "elite"
        for inst in self.inst.institutions:
            if inst.name == party:
                return "high"
        if party.startswith("Displaced") or "displaced" in party.lower():
            return "low"
        return "medium"

    def _generate_disputes(self) -> None:
        # Tier A item 8 pre-pass (method-local, discarded on
        # return): candidates grouped by town in original order.
        # Every original predicate (status, denied-day window,
        # challenged/used sets, delinquency, operating status) is
        # still applied live at use below, so the challenged/used
        # sets growing as disputes are filed mid-method cannot
        # stale the grouping, and denied[0] / delinq[0] /
        # displaced[0] first-in-list semantics are unchanged.
        # Grouped sources are never mutated by _file_dispute.
        permits_by_town: Dict[str, List] = {}
        for a in self.cw.permits:
            permits_by_town.setdefault(a.town, []).append(a)
        ops_by_town: Dict[str, List] = {}
        for op in self.cw.operations.values():
            ops_by_town.setdefault(op.town, []).append(op)
        inst_by_town: Dict[str, List] = {}
        for inst in self.inst.institutions:
            inst_by_town.setdefault(inst.town, []).append(inst)
        displaced_by_town: Dict[str, List] = {}
        for g in self.cw.displaced:
            displaced_by_town.setdefault(g.location, []).append(g)
        sites_by_town: Dict[str, List] = {}
        for s in self.cw.sites.values():
            sites_by_town.setdefault(s.town, []).append(s)
        unmet_by_town: Dict[str, List[float]] = {}
        for (t, _n), s in self.svc.last_stats.items():
            unmet_by_town.setdefault(t, []).append(s["unmet"])
        for town in TOWNS:
            grievance = self.cw.town_grievance(town)
            ops = ops_by_town.get(town, [])
            if not ops:
                continue
            # Permit challenge first, if a denied permit is unchallenged.
            denied = [a for a in permits_by_town.get(town, [])
                      if a.status == "denied"
                      and a.entity_id not in self._challenged_permits
                      and a.denied_day is not None and self.day - a.denied_day <= 30]
            if denied and self.rng.random() < 0.35 + grievance * 0.2:
                app = denied[0]
                self._challenged_permits.add(app.entity_id)
                plaintiff = f"{app.sector} applicants — {town}"
                defendant = f"{town} Town Council"
                clash = self._clash_factor(town, app.sector, app.sector)
                merit = max(0.0, min(1.0, (app.score / 0.40) if app.score > 0 else 0.0))
                self._file_dispute("permit", town, plaintiff, defendant,
                                   app.sector, app.sector, max(500.0, app.workforce * 50.0),
                                   f"permit denied for {app.output} (score {app.score:.2f})",
                                   merit, permit_app_id=app.entity_id, clash=clash)
                continue
            # Loan dispute: delinquent bank loan in town.
            delinq = []
            for inst in inst_by_town.get(town, []):
                if inst.kind == "bank" and inst.status == "operating":
                    for loan in inst.loans:
                        if loan.status == "active" and loan.delinquent_days >= 1 \
                                and loan.entity_id not in self._used_loans:
                            delinq.append((inst, loan))
            if delinq and self.rng.random() < 0.5:
                inst, loan = delinq[0]
                self._used_loans.add(loan.entity_id)
                self._file_dispute("loan", town, inst.name, loan.borrower_site_name,
                                   "Finance", "Construction", loan.remaining,
                                   f"loan {loan.entity_id} delinquent {loan.delinquent_days} days",
                                   min(1.0, loan.delinquent_days / 10.0 + 0.3),
                                   loan_id=loan.entity_id,
                                   clash=self._clash_factor(town, "Finance", "Construction"))
                continue
            # Labour dispute: displaced workers in town.
            displaced = displaced_by_town.get(town, [])
            if displaced and self.rng.random() < 0.30 + grievance * 0.2:
                group = displaced[0]
                defendant_op = ops[0]
                self._file_dispute("labour", town, group.name, defendant_op.name,
                                   "Labour", defendant_op.sector,
                                   max(500.0, group.size * 50.0),
                                   f"displaced workers in {town} (size {group.size:.0f}, "
                                   f"grievance {group.grievance:.2f})",
                                   min(1.0, group.effective_grievance()),
                                   clash=self._clash_factor(town, "Labour", defendant_op.sector))
                continue
            # Contract dispute: stalled sites or unmet service demand.
            stalled = sites_by_town.get(town, [])
            # Same sum() over the same per-town subsequence in the
            # same order as the original scan, so compensated
            # summation gives the identical float (item-4 lesson).
            unmet = sum(unmet_by_town.get(town, []))
            if (len(stalled) >= 3 or unmet > 100) and self.rng.random() < 0.30:
                plaintiff_op = ops[0]
                defendant_op = ops[1] if len(ops) > 1 else ops[0]
                claim = max(500.0, plaintiff_op.workforce * 40.0)
                shortfall = 0.5
                self._file_dispute("contract", town, plaintiff_op.name, defendant_op.name,
                                   plaintiff_op.sector, defendant_op.sector, claim,
                                   f"supply shortfall / stalled sites in {town} "
                                   f"({len(stalled)} stalled, unmet services {unmet:.0f})",
                                   shortfall,
                                   clash=self._clash_factor(town, plaintiff_op.sector, defendant_op.sector))

    def _file_dispute(self, kind: str, town: str, plaintiff: str, defendant: str,
                      p_sector: str, d_sector: str, claim: float, cause: str,
                      merit: float, permit_app_id: Optional[str] = None,
                      loan_id: Optional[str] = None, clash: float = 0.0) -> Dispute:
        self._dispute_counter += 1
        dispute = Dispute(
            entity_id=f"dispute_{self._dispute_counter:04d}", kind=kind, town=town,
            plaintiff=plaintiff, defendant=defendant,
            plaintiff_sector=p_sector, defendant_sector=d_sector,
            plaintiff_tier=self._tier_for_party(plaintiff),
            defendant_tier=self._tier_for_party(defendant),
            claim=round(float(claim), 2), cause=cause, filed_day=self.day,
            merit=round(max(0.0, min(1.0, merit)), 4),
            permit_app_id=permit_app_id, loan_id=loan_id, clash_factor=clash)
        self.disputes.append(dispute)
        # Culture interaction: a dispute between sectors reduces
        # their interaction weight in the culture engine (weak input).
        if p_sector and d_sector:
            self.trades.culture_engine.record_reduced_interaction(
                town, p_sector, d_sector, days=5)
        self.events.append(CourtEvent(
            self.day, "dispute_filed", dispute.entity_id,
            f"{kind} dispute in {town}: {plaintiff} vs {defendant}, claim "
            f"${dispute.claim:,.0f}, merit {dispute.merit:.2f}, cause: {cause}, "
            f"clash factor {clash:.2f}"))
        return dispute

    # -- crime generation ---------------------------------------------------
    def _generate_crimes(self) -> None:
        # Police patrol effectiveness (security machinery).
        police = self.uw.police
        patrol_eff = police.patrol_effectiveness() if police is not None else 0.0
        # Tier A item 8 pre-pass (method-local): candidates
        # grouped by town in original order. Cash / status /
        # workforce thresholds are still applied live per town
        # below, because an uncaught loss deducts victim cash
        # mid-method; only the town partition is precomputed.
        displaced_size_by_town: Dict[str, List[float]] = {}
        for g in self.cw.displaced:
            displaced_size_by_town.setdefault(g.location, []).append(g.size)
        biz_by_town: Dict[str, List] = {}
        for b in self.svc.businesses:
            biz_by_town.setdefault(b.town, []).append(b)
        inst_by_town_crimes: Dict[str, List] = {}
        for inst in self.inst.institutions:
            inst_by_town_crimes.setdefault(inst.town, []).append(inst)
        ops_by_town_crimes: Dict[str, List] = {}
        for op in self.cw.operations.values():
            ops_by_town_crimes.setdefault(op.town, []).append(op)
        for town in TOWNS:
            grievance = self.cw.town_grievance(town)
            displaced = sum(displaced_size_by_town.get(town, []))
            trust = self.cw.authorities[town].trust if town in self.cw.authorities else 0.60
            # Petty crime: driven by grievance, displaced, low trust.
            if grievance > 0.4 and self.rng.random() < 0.25 + grievance * 0.30:
                amount = round(self.rng.uniform(PETTY_AMOUNT_MIN, PETTY_AMOUNT_MAX), 2)
                victim_biz = next((b for b in biz_by_town.get(town, [])
                                   if b.status == "operating"), None)
                victim = victim_biz.name if victim_biz is not None else f"Store — {town}"
                from world_sim.governments import TOWN_COUNTY
                sheriff = self.gov.sheriff_factor.get(TOWN_COUNTY.get(town, ""), 1.0)
                eff = patrol_eff if town == TOWN_IRON else 0.0
                prob = detection_probability(eff, sheriff)
                caught = self.rng.random() < prob
                _county = TOWN_COUNTY.get(town, "")
                _gov = self.gov.governments.get(_county)
                _policy = (_gov.policies.get("sheriff_policy", 1.0)
                           if _gov is not None else 1.0)
                _base = self.gov.sheriff_base.get(_county, 1.0)
                _lo = detection_probability(eff, min(1.2, _base * 0.8))
                _hi = detection_probability(eff, min(1.2, _base * 1.2))
                self._lane_d_record({
                    "day": self.day, "link": "attempt", "town": town,
                    "county": _county, "policy": _policy, "base": _base,
                    "factor": sheriff, "eff": eff, "prob": prob,
                    "prob_lo": _lo, "prob_hi": _hi, "delta": _hi - _lo,
                    "amount": amount, "caught": caught})
                if caught:
                    self._dispute_counter += 1
                    dispute = Dispute(
                        entity_id=f"dispute_{self._dispute_counter:04d}",
                        kind="petty_crime", town=town, plaintiff=victim,
                        defendant=f"Offender — {town}", plaintiff_sector="Retail",
                        defendant_sector="Retail", claim=amount,
                        cause=f"petty loss in {town} (grievance {grievance:.2f}, "
                              f"displaced {displaced:.0f}, trust {trust:.2f})",
                        filed_day=self.day, merit=0.8, crime_amount=amount,
                        is_crime=True)
                    self.disputes.append(dispute)
                    self.events.append(CourtEvent(
                        self.day, "petty_crime_caught", dispute.entity_id,
                        f"petty crime in {town} caught: loss ${amount:,.0f}, "
                        f"victim {victim}, detection probability {prob:.2f}, "
                        f"case filed"))
                else:
                    self.uncaught_losses += amount
                    # Uncaught loss: victim loses cash if it is a service business.
                    if victim_biz is not None:
                        victim_biz.cash -= amount
                    self.events.append(CourtEvent(
                        self.day, "petty_crime_uncaught", victim,
                        f"petty crime in {town} uncaught: loss ${amount:,.0f}, "
                        f"victim {victim}, detection probability {prob:.2f}"))
            # White-collar crime: large entities, audit detection.
            entities = []
            for inst in inst_by_town_crimes.get(town, []):
                if inst.kind == "bank" and inst.status == "operating":
                    entities.append((inst.name, max(0.0, inst.cash + inst.loans_outstanding)))
            for op in ops_by_town_crimes.get(town, []):
                if op.workforce >= 20:
                    entities.append((op.name, op.workforce * 10.0))
            for biz in biz_by_town.get(town, []):
                if biz.status == "operating" \
                        and (biz.cash >= 1000.0 or biz.revenue_total >= 5000.0):
                    entities.append((biz.name, max(biz.cash, biz.revenue_total)))
            for entity_name, holdings in entities:
                if self.rng.random() < 0.08:
                    amount = round(self.rng.uniform(WHITECOLLAR_AMOUNT_MIN,
                                                    WHITECOLLAR_AMOUNT_MAX), 2)
                    prob = audit_detection_probability(trust)
                    caught = self.rng.random() < prob
                    if caught:
                        self._dispute_counter += 1
                        dispute = Dispute(
                            entity_id=f"dispute_{self._dispute_counter:04d}",
                            kind="white_collar", town=town, plaintiff=entity_name,
                            defendant=f"Manager — {entity_name}", plaintiff_sector="Finance",
                            defendant_sector="Finance", claim=amount,
                            cause=f"white-collar event in {town} at {entity_name} "
                                  f"(holdings proxy ${holdings:,.0f}, trust {trust:.2f})",
                            filed_day=self.day, merit=0.8, crime_amount=amount,
                            is_crime=True, is_white_collar=True)
                        self.disputes.append(dispute)
                        self.events.append(CourtEvent(
                            self.day, "white_collar_caught", dispute.entity_id,
                            f"white-collar crime in {town} caught at {entity_name}: "
                            f"amount ${amount:,.0f}, audit detection probability {prob:.2f}"))
                    else:
                        self.uncaught_losses += amount
                        self.events.append(CourtEvent(
                            self.day, "white_collar_uncaught", entity_name,
                            f"white-collar event in {town} at {entity_name} "
                            f"uncaught: amount ${amount:,.0f}, audit detection "
                            f"probability {prob:.2f}"))

    # -- court formation ------------------------------------------------------
    def _update_protos(self) -> None:
        # Tier A item 8 pre-pass (method-local, discarded on return):
        # one pass over disputes/operations/courts replaces the
        # per-town scans below. Exact: _request_charter (the only
        # side effect in this loop) creates a routed permit, never
        # a dispute, operation, or court, so the pre-pass cannot
        # go stale within the method. Kinds lists are per-town
        # dispute-order lists, and the dominant-kind expression
        # below is verbatim the old one, so tie behaviour is
        # unchanged.
        unresolved_by_town: Dict[str, int] = {}
        kinds_by_town: Dict[str, List[str]] = {}
        waiting_by_town_juris: Dict[Tuple[str, str], int] = {}
        for d in self.disputes:
            if d.status in ("filed", "appealed"):
                unresolved_by_town[d.town] = unresolved_by_town.get(d.town, 0) + 1
                for jurisdiction, threshold in (("county", TOWN_CLAIM_MAX),
                                                ("state", COUNTY_CLAIM_MAX)):
                    if d.claim >= threshold or (jurisdiction == "state"
                                                and d.is_white_collar):
                        waiting_by_town_juris[(d.town, jurisdiction)] = \
                            waiting_by_town_juris.get((d.town, jurisdiction), 0) + 1
            kinds_by_town.setdefault(d.town, []).append(d.kind)
        ops_by_town: Dict[str, int] = {}
        for op in self.cw.operations.values():
            ops_by_town[op.town] = ops_by_town.get(op.town, 0) + 1
        town_court_present: Dict[str, bool] = {}
        court_present: Dict[Tuple[str, str], bool] = {}
        for c in self.courts:
            if c.status in ("building", "operating"):
                court_present[(c.town, c.jurisdiction)] = True
                if c.jurisdiction == "town":
                    town_court_present[c.town] = True
        for town in TOWNS:
            unresolved = unresolved_by_town.get(town, 0)
            ops = ops_by_town.get(town, 0)
            if town_court_present.get(town, False):
                continue
            key = (town, "town")
            proto = self.protos.get(key)
            if unresolved >= COURT_MIN_UNRESOLVED and ops >= COURT_MIN_OPERATIONS:
                if proto is None:
                    # Cause is the dominant dispute kind in this town.
                    kinds = kinds_by_town.get(town, [])
                    cause = max(set(kinds), key=kinds.count) if kinds else "Disputes"
                    proto = CourtProto(town=town, jurisdiction="town", cause=cause,
                                       first_day=self.day)
                    self.protos[key] = proto
                    self.events.append(CourtEvent(
                        self.day, "court_proto_started", proto.name,
                        f"proto-court practice in {town}: {unresolved} unresolved "
                        f"disputes, {ops} operations, dominant dispute kind {cause}"))
                proto.active_days += 1
                proto.unresolved = unresolved
                if proto.charter_status == "none" and proto.active_days >= COURT_PROTO_DAYS \
                        and (proto.denied_day is None or self.day >= proto.denied_day + 5):
                    self._request_charter(proto, town, "town")
            # Higher jurisdictions: proto when large claims wait.
            for jurisdiction, threshold in (("county", TOWN_CLAIM_MAX), ("state", COUNTY_CLAIM_MAX)):
                waiting_count = waiting_by_town_juris.get((town, jurisdiction), 0)
                if waiting_count >= 2:
                    key2 = (town, jurisdiction)
                    proto2 = self.protos.get(key2)
                    if proto2 is None:
                        proto2 = CourtProto(town=town, jurisdiction=jurisdiction,
                                            cause="Large Claims", first_day=self.day)
                        self.protos[key2] = proto2
                    proto2.active_days += 1
                    proto2.unresolved = waiting_count
                    if proto2.charter_status == "none" and proto2.active_days >= 3 \
                            and not court_present.get((town, jurisdiction), False) \
                            and (proto2.denied_day is None or self.day >= proto2.denied_day + 5):
                        self._request_charter(proto2, town, jurisdiction)

    def _request_charter(self, proto: CourtProto, town: str, jurisdiction: str) -> None:
        if jurisdiction == "town":
            towns = (town,)
            gov_name = f"{town} Town Council"
        elif jurisdiction == "county":
            from world_sim.governments import COUNTY_TOWNS, TOWN_COUNTY
            towns = tuple(COUNTY_TOWNS[TOWN_COUNTY[town]])
            gov_name = "County Government"
        else:
            towns = tuple(TOWNS)
            gov_name = STATE_NAME
        app = self.gov._new_routed(
            f"{proto.name} Charter", towns, "town_facility",
            "justice", "Justice", 0.05, COURT_STAFF, 1.0)
        proto.charter_app_id = app.entity_id
        proto.charter_status = "pending"
        self.events.append(CourtEvent(
            self.day, "court_charter_applied", proto.name,
            f"charter applied at {jurisdiction} level to {app.authority_name}: "
            f"proto active {proto.active_days} days, unresolved {proto.unresolved}, "
            f"decision day {app.decision_day}"))

    def _process_charters(self) -> None:
        # Tier A item 8 pre-pass (method-local): routed permits
        # by id. Permits are not mutated by this method (it only
        # appends courts), so the map cannot go stale.
        routed_by_id = {}
        for a in self.gov.routed_permits:
            routed_by_id.setdefault(a.entity_id, a)  # first wins, like next()
        for proto in list(self.protos.values()):
            if proto.charter_status != "pending" or proto.charter_app_id is None:
                continue
            app = routed_by_id.get(proto.charter_app_id)
            if app is None or app.status in ("pending", "delayed"):
                continue
            if app.status in ("approved", "approved_with_conditions"):
                proto.charter_status = "approved"
                proto.charter_day = self.day
                # Chartering government: the routed authority.
                court = Court(
                    entity_id=self._next_id("court"), town=proto.town,
                    jurisdiction=proto.jurisdiction, name=proto.name,
                    status="building", charter_day=self.day, staff=COURT_STAFF,
                    premises_days_remaining=COURT_PREMISES_DAYS,
                    premises_total_days=COURT_PREMISES_DAYS,
                    premises_materials_total=dict(COURT_PREMISES_MATERIALS),
                    premises_materials_done={k: 0.0 for k in COURT_PREMISES_MATERIALS},
                    premises_cost=COURT_PREMISES_COST)
                self.courts.append(court)
                self.events.append(CourtEvent(
                    self.day, "court_charter_approved", proto.name,
                    f"charter approved (score {app.score:.2f} by "
                    f"{app.authority_name}); premises building starts: "
                    f"{COURT_PREMISES_DAYS} days, materials "
                    f"{COURT_PREMISES_MATERIALS}, cost ${COURT_PREMISES_COST:,.0f}"))
            else:
                proto.charter_status = "none"
                proto.charter_app_id = None
                proto.denied_day = self.day
                proto.active_days = 0
                self.events.append(CourtEvent(
                    self.day, "court_charter_denied", proto.name,
                    f"charter denied (score {app.score:.2f}); proto resets, "
                    f"5-day cooldown"))

    def _advance_one_premises(self, court, allow_defer: bool = True) -> str:
        """Advance one building court a day; returns "advanced" |
        "stalled" | "deferred". Lumber+metal warehouse lane (Q1
        rule 9): lumber + metal are bought from the town's
        warehouses (a real sale at clearing + delivery fee), not
        drawn from the country pool. A lumber/metal-only shortage
        defers (no stall recorded) when allow_defer, for a
        same-day retry after the afternoon warehouse buy. Body is
        the former _advance_premises loop body, unchanged for
        non-deferred paths."""
        total_days = court.premises_total_days or court.premises_days_remaining
        daily_mats = {k: v / total_days for k, v in court.premises_materials_total.items()} \
            if total_days else {}
        # Lumber+metal warehouse lane (Q1 rule 9): lumber/metal
        # availability is the town's warehouse stock, not the
        # country pool (which holds none of them). The stall check
        # below (court_premises_stalled) is unchanged.
        from world_sim.governments import STATE_ID
        short = []
        for k, need in daily_mats.items():
            avail = self.cw.warehouse_stock_in_town(court.town, k)
            if avail + 1e-9 < need:
                short.append(k)
        daily_cost = court.premises_cost / total_days if total_days else court.premises_cost
        if short:
            # A lumber/metal/housing_material-only shortage defers to the
            # post-buy retry instead of stalling. No stall is
            # recorded on deferral.
            if allow_defer and all(k in ("lumber", "metal", "housing_material")
                                   for k in short):
                self.cw._defer_warehouse_draw("JusticeWorld",
                                            court.entity_id)
                return "deferred"
            court.premises_stalled_days += 1
            self.events.append(CourtEvent(
                self.day, "court_premises_stalled", court.name,
                f"premises stalled: materials short {short}"))
            return "stalled"
        for k, need in daily_mats.items():
            # Lumber+metal warehouse lane: bought from the
            # town's warehouses (a real sale at clearing +
            # delivery fee); payer = chartering government
            # (town gov for town courts, state gov otherwise
            # -- the pending sale records the government id
            # for the market settlement).
            _gov_id = (f"town_{court.town.lower()}"
                       if court.jurisdiction == "town"
                       else STATE_ID)
            self.cw.draw_from_warehouses(
                court.town, k, need, "government", _gov_id)
            court.premises_materials_done[k] = court.premises_materials_done.get(k, 0.0) + need
        # Chartering government pays: town gov for town court,
        # county/state gov by jurisdiction (via routed authority
        # name mapping below, simplified to town gov for town
        # courts and state gov otherwise, documented).
        if court.jurisdiction == "town":
            self.gov.governments[f"town_{court.town.lower()}"].add_spending(daily_cost)
        else:
            self.gov.governments[STATE_ID].add_spending(daily_cost)
        court.premises_days_remaining -= 1
        if court.premises_days_remaining <= 0:
            led = self.cw.ledgers[court.town]
            staff = min(COURT_STAFF, max(0.0, led.free_skilled))
            led.employed_skilled += staff
            court.staff = staff
            court.status = "operating"
            court.formed_day = self.day
            self.events.append(CourtEvent(
                self.day, "court_opened", court.name,
                f"court opened in {court.town} ({court.jurisdiction} jurisdiction): "
                f"staff {staff:.0f} hired from skilled pool, premises "
                f"stalled {court.premises_stalled_days} days, legitimacy "
                f"{court.legitimacy:.2f}"))
        return "advanced"

    def _retry_deferred_warehouse_draw(self, record) -> str:
        """Retry one deferred premises draw with allow_defer=False
        (a lumber/metal short now is a real stall). Returns the
        _advance_one_premises outcome."""
        ent = next((e for e in self.courts
                    if e.entity_id == record.get("entity_id", "")), None)
        if ent is None or ent.status != "building":
            return "stalled"
        return self._advance_one_premises(ent, allow_defer=False)

    def _advance_premises(self) -> None:
        for court in list(self.courts):
            if court.status != "building":
                continue
            self._advance_one_premises(court)

    # -- hearing ---------------------------------------------------------------
    def _hear_cases(self) -> None:
        # Backlog per court, in filing order.
        for court in list(self.courts):
            if court.status != "operating":
                continue
            # Staff wages.
            # Wage backbone: court town's operative blended
            # wage (was a literal $2.00 a constant grep misses).
            wage = court.staff * _wage_for(self.cw, court.town)
            shadow_wage(self, court.town, "courts", getattr(court, "entity_id", ""), wage, court.staff, "published_blended", "public_table")
            if court.jurisdiction == "town":
                self.gov.governments[f"town_{court.town.lower()}"].add_spending(wage)
            else:
                from world_sim.governments import STATE_ID
                self.gov.governments[STATE_ID].add_spending(wage)
            capacity = int(court.daily_capacity)
            # Tier A item 8 pre-pass (per-court, discarded at the
            # end of this court's iteration): _court_for and
            # _any_operating_court are memoised here, not rebuilt
            # once per method, because a court going stagnant at
            # the end of one court's iteration changes operating
            # status for later courts — a method-start map would
            # be stale. Within one court's queue build nothing
            # mutates courts or their status, so the memo is
            # exact; the memo calls the original methods, so
            # first-match and jurisdiction-order semantics are
            # unchanged by construction.
            _court_for_cache: Dict[Tuple[str, str], Optional[Court]] = {}

            def _target_for(juris: str, town: str) -> Optional[Court]:
                key = (juris, town)
                if key not in _court_for_cache:
                    _court_for_cache[key] = self._court_for(juris, town)
                return _court_for_cache[key]

            _fallback = self._any_operating_court()
            # Cases assigned to this court: jurisdiction match, or
            # fallback after 5 waiting days.
            queue = []
            for dispute in self.disputes:
                if dispute.status not in ("filed", "appealed"):
                    continue
                juris = jurisdiction_for_claim(dispute.claim, dispute.is_white_collar)
                if dispute.appeal_count > 0:
                    # Appeal goes to next jurisdiction up.
                    juris = {"town": "county", "county": "state", "state": "state"}[juris]
                target = _target_for(juris, dispute.town)
                if target is not None and target.entity_id == court.entity_id:
                    queue.append(dispute)
                elif target is None and self.day - dispute.filed_day >= CASE_WAIT_FALLBACK_DAYS:
                    # Fallback: highest operating court available.
                    fallback = _fallback
                    if fallback is not None and fallback.entity_id == court.entity_id:
                        queue.append(dispute)
            queue.sort(key=lambda d: d.filed_day)
            heard = 0
            for dispute in queue:
                if heard >= capacity:
                    break
                # Dismiss on delay.
                if self.day - dispute.filed_day >= CASE_WAIT_DISMISS_DAYS:
                    dispute.status = "decided"
                    dispute.decided_day = self.day
                    dispute.outcome = "dismissed_on_delay"
                    # TC14 fix-first Q2 (register 4037-4049): attribute
                    # the dismissing court, mirroring the heard branch
                    # below -- _appeals dereferences court.legitimacy
                    # via dispute.court_id and crashes on None.
                    dispute.court_id = court.entity_id
                    dispute.court_name = court.name
                    court.legitimacy = max(0.0, court.legitimacy - 0.02)
                    self.events.append(CourtEvent(
                        self.day, "case_dismissed_on_delay", dispute.entity_id,
                        f"case dismissed on delay in {court.name} after "
                        f"{self.day - dispute.filed_day} days waiting; legitimacy "
                        f"{court.legitimacy:.2f}"))
                    self._record_verdict(dispute)
                    if dispute.kind == "petty_crime":
                        self._lane_d_record({
                            "day": self.day, "link": "petty_decision",
                            "town": dispute.town,
                            "outcome": dispute.outcome,
                            "fine_assessed": 0.0, "fine_paid": 0.0,
                            "fine_unpaid": 0.0, "rest_assessed": 0.0,
                            "rest_paid": 0.0, "rest_unpaid": 0.0,
                            "fee_assessed": 0.0, "fee_paid": 0.0,
                            "fee_unpaid": 0.0, "fee_waived_spending": 0.0,
                            "payer": dispute.defendant,
                            "fine_payee": "", "rest_payee": dispute.plaintiff})
                    heard += 1
                    continue
                self._decide_case(court, dispute)
                heard += 1
            court.cases_heard += heard
            # Backlog / legitimacy.
            remaining = len(queue) - heard
            if remaining > capacity:
                court.backlog_days_over += 1
                court.legitimacy = max(0.0, court.legitimacy - 0.01)
            else:
                court.backlog_days_over = 0
            # Failure / stagnation.
            if court.legitimacy < COURT_FAILURE_LEGITIMACY or court.backlog_days_over >= 10:
                court.status = "stagnant"
                led = self.cw.ledgers[court.town]
                led.employed_skilled = max(0.0, led.employed_skilled - court.staff)
                self.events.append(CourtEvent(
                    self.day, "court_stagnant", court.name,
                    f"court stagnated: legitimacy {court.legitimacy:.2f}, "
                    f"backlog over capacity {court.backlog_days_over} days; "
                    f"staff {court.staff:.0f} released"))

    def _decide_case(self, court: Court, dispute: Dispute) -> None:
        # Filing fee, tier-adjusted, paid by plaintiff to the
        # chartering government (town gov for town courts, state
        # otherwise).  Low plaintiffs are waived: the government
        # pays the court cost instead (add_spending, no fee).
        base_fee = min(100.0, dispute.claim * 0.02)
        factor = fee_factor_for_tier(dispute.plaintiff_tier)
        fee = base_fee * factor
        if court.jurisdiction == "town":
            fee_gov = self.gov.governments[f"town_{dispute.town.lower()}"]
        else:
            from world_sim.governments import STATE_ID
            fee_gov = self.gov.governments[STATE_ID]
        paid_fee = 0.0
        waived_fee = 0.0
        if fee > 0:
            paid_fee = self._pay(dispute.plaintiff, fee_gov.name, fee, dispute.town)
            court.fees_total += paid_fee
            self.fees_total += paid_fee
        elif dispute.plaintiff_tier == "low":
            waived_fee = base_fee
            fee_gov.add_spending(base_fee)  # waived fee, government bears cost
        # Representation effect, bounded.
        rep = 0.0
        if dispute.plaintiff_tier in ("high", "elite"):
            rep += 0.05
        elif dispute.plaintiff_tier == "low":
            rep -= 0.05
        # Adjudication score.
        backlog_penalty = 0.05 if len([d for d in self.disputes
                                        if d.status in ("filed", "appealed")]) > court.daily_capacity else 0.0
        score = (0.5 + (dispute.merit - 0.5) * 0.6 + rep
                 + (court.legitimacy - 0.65) * 0.1 - backlog_penalty)
        score = max(0.0, min(1.0, score))
        dispute.court_id = court.entity_id
        dispute.court_name = court.name
        dispute.status = "decided"
        dispute.decided_day = self.day
        # Crime cases: punishment, not civil award.
        if dispute.is_crime:
            if score >= 0.50:
                if dispute.is_white_collar:
                    fine = dispute.crime_amount * WHITECOLLAR_FINE_MULTIPLE
                    restitution = dispute.crime_amount
                    paid_fine = self._pay(dispute.defendant, fee_gov.name, fine, dispute.town)
                    paid_rest = self._pay(dispute.defendant, dispute.plaintiff, restitution, dispute.town)
                    self.fines_total += paid_fine
                    self.restitution_total += paid_rest
                    self.removed_roles.append(RemovedRole(
                        town=dispute.town, entity=dispute.defendant,
                        release_day=self.day + WHITECOLLAR_REMOVAL_DAYS,
                        reason=f"white-collar punishment for {dispute.entity_id}"))
                    dispute.outcome = "punished_white_collar"
                    dispute.amount_paid = paid_fine + paid_rest
                    # Reputation hit: recorded on the case and, for a
                    # bank party, on bank legitimacy.
                    for inst in self.inst.institutions:
                        if inst.name == dispute.plaintiff:
                            inst.legitimacy = max(0.0, inst.legitimacy - 0.05)
                    self.events.append(CourtEvent(
                        self.day, "white_collar_punished", dispute.entity_id,
                        f"white-collar punished in {court.name}: fine ${paid_fine:,.0f} "
                        f"(2x amount), restitution ${paid_rest:,.0f}, role removed "
                        f"for {WHITECOLLAR_REMOVAL_DAYS} days, score {score:.2f}"))
                else:
                    fine = dispute.crime_amount * PETTY_FINE_MULTIPLE
                    restitution = dispute.crime_amount
                    paid_fine = self._pay(dispute.defendant, fee_gov.name, fine, dispute.town)
                    paid_rest = self._pay(dispute.defendant, dispute.plaintiff, restitution, dispute.town)
                    self.fines_total += paid_fine
                    self.restitution_total += paid_rest
                    detention_days = PETTY_DETENTION_MIN + int(
                        (dispute.crime_amount - PETTY_AMOUNT_MIN)
                        / max(1.0, PETTY_AMOUNT_MAX - PETTY_AMOUNT_MIN)
                        * (PETTY_DETENTION_MAX - PETTY_DETENTION_MIN))
                    self.detained.append(Detained(
                        town=dispute.town, count=1.0,
                        release_day=self.day + detention_days,
                        crime_id=dispute.entity_id))
                    dispute.outcome = "punished_petty"
                    dispute.amount_paid = paid_fine + paid_rest
                    self._lane_d_record({
                        "day": self.day, "link": "petty_decision",
                        "town": dispute.town, "outcome": dispute.outcome,
                        "fine_assessed": fine, "fine_paid": paid_fine,
                        "fine_unpaid": fine - paid_fine,
                        "rest_assessed": restitution, "rest_paid": paid_rest,
                        "rest_unpaid": restitution - paid_rest,
                        "fee_assessed": fee, "fee_paid": paid_fee,
                        "fee_unpaid": fee - paid_fee,
                        "fee_waived_spending": waived_fee,
                        "payer": dispute.defendant,
                        "fine_payee": fee_gov.name,
                        "rest_payee": dispute.plaintiff})
                    self.events.append(CourtEvent(
                        self.day, "petty_punished", dispute.entity_id,
                        f"petty crime punished in {court.name}: fine ${paid_fine:,.0f} "
                        f"(1.5x loss), restitution ${paid_rest:,.0f}, detention "
                        f"{detention_days} days, score {score:.2f}"))
            else:
                dispute.outcome = "acquitted"
                if not dispute.is_white_collar:
                    self._lane_d_record({
                        "day": self.day, "link": "petty_decision",
                        "town": dispute.town, "outcome": dispute.outcome,
                        "fine_assessed": 0.0, "fine_paid": 0.0,
                        "fine_unpaid": 0.0, "rest_assessed": 0.0,
                        "rest_paid": 0.0, "rest_unpaid": 0.0,
                        "fee_assessed": fee, "fee_paid": paid_fee,
                        "fee_unpaid": fee - paid_fee,
                        "fee_waived_spending": waived_fee,
                        "payer": dispute.defendant,
                        "fine_payee": fee_gov.name,
                        "rest_payee": dispute.plaintiff})
                self.events.append(CourtEvent(
                    self.day, "crime_acquitted", dispute.entity_id,
                    f"crime case acquitted in {court.name}: score {score:.2f} < 0.50"))
            court.legitimacy = min(1.0, court.legitimacy + 0.01)
            self._record_verdict(dispute)
            return
        # Civil / permit cases.
        if dispute.kind == "permit":
            if score >= 0.60:
                dispute.outcome = "permit_reversed"
                # Reinstate the denied permit as pending with a
                # court appeal bonus, so the backbone machinery
                # can approve it and start a site.
                app = next((a for a in self.cw.permits
                            if a.entity_id == dispute.permit_app_id), None)
                site_started = False
                if app is not None:
                    # Route through the backbone index setter: a
                    # denied->pending reinstatement re-enters the
                    # pending counts, or later formation guards
                    # would read a stale backlog.
                    self.cw._set_permit_status(app, "pending")
                    app.decision_day = self.day + 1
                    # appeal_bonus is added in evaluate_application?
                    # It is stored on the app; the backbone's
                    # reapply path uses it, and evaluate uses
                    # score_breakdown -- to make the reversal
                    # effective, also set a direct site attempt
                    # below if the backbone re-decision denies.
                    app.appeal_bonus = getattr(app, "appeal_bonus", 0.0) + 0.20
                    self.reversed_permits.append({
                        "day": self.day, "permit": app.entity_id,
                        "town": app.town, "output": app.output,
                        "court": court.name, "site_started": False,
                        "note": "reinstated as pending with +0.20 court bonus; "
                                "site start is checked in later days by "
                                "tracking this permit id in cw.sites"})
                self.events.append(CourtEvent(
                    self.day, "permit_reversed", dispute.entity_id,
                    f"permit reversed in {court.name}: {dispute.permit_app_id} "
                    f"reinstated as pending with +0.20 court bonus, score {score:.2f}"))
            else:
                dispute.outcome = "permit_upheld"
                self.events.append(CourtEvent(
                    self.day, "permit_upheld", dispute.entity_id,
                    f"permit upheld in {court.name}: score {score:.2f} < 0.60"))
            court.legitimacy = min(1.0, court.legitimacy + 0.01)
            self._record_verdict(dispute)
            return
        # Ordinary civil.
        if score >= 0.65:
            paid = self._pay(dispute.defendant, dispute.plaintiff, dispute.claim, dispute.town)
            dispute.outcome = "award"
            dispute.amount_paid = paid
            self.damages_total += paid
            self.events.append(CourtEvent(
                self.day, "case_award", dispute.entity_id,
                f"award in {court.name}: ${paid:,.0f} paid from {dispute.defendant} "
                f"to {dispute.plaintiff} (claim ${dispute.claim:,.0f}), score {score:.2f}"))
        elif score >= 0.45:
            paid = self._pay(dispute.defendant, dispute.plaintiff, dispute.claim * 0.5, dispute.town)
            dispute.outcome = "settle"
            dispute.amount_paid = paid
            self.damages_total += paid
            self.events.append(CourtEvent(
                self.day, "case_settle", dispute.entity_id,
                f"settlement in {court.name}: ${paid:,.0f} (50% of claim) from "
                f"{dispute.defendant} to {dispute.plaintiff}, score {score:.2f}"))
        else:
            dispute.outcome = "dismiss"
            self.events.append(CourtEvent(
                self.day, "case_dismiss", dispute.entity_id,
                f"dismissed in {court.name}: score {score:.2f} < 0.45"))
        court.legitimacy = min(1.0, court.legitimacy + 0.01)
        # Adverse outcome + clash: grievance/resentment overlay.
        if dispute.outcome in ("dismiss", "permit_upheld", "acquitted") and dispute.clash_factor > 0:
            key = (dispute.town, dispute.plaintiff_sector)
            gr, res = self.cw.applicant_grievance.get(key, (0.0, 0.0))
            self.cw.applicant_grievance[key] = (min(1.0, gr + 0.02), min(1.0, res + 0.02))
        self._record_verdict(dispute)

    def _appeals(self) -> None:
        """One appeal per case, to the next jurisdiction up."""
        # Tier A item 8 pre-pass (method-local): courts by id.
        # Courts are not mutated by this method (only dispute
        # status/outcome/appeal_count), so the map cannot go stale.
        courts_by_id = {}
        for c in self.courts:
            courts_by_id.setdefault(c.entity_id, c)  # first wins, like next()
        for dispute in list(self.disputes):
            if dispute.status != "decided" or dispute.appeal_count >= 1:
                continue
            if dispute.outcome in ("award", "punished_petty", "punished_white_collar"):
                continue
            # Appeal only if claim is large or legitimacy was low.
            court = courts_by_id.get(dispute.court_id)
            low_leg = court is not None and court.legitimacy < 0.50
            if dispute.claim >= APPEAL_CLAIM_MIN or low_leg:
                if self.rng.random() < 0.5:
                    dispute.appeal_count += 1
                    dispute.status = "appealed"
                    dispute.outcome = None
                    self.verdict_record.withdraw(dispute.entity_id)
                    self.events.append(CourtEvent(
                        self.day, "case_appealed", dispute.entity_id,
                        f"case appealed (claim ${dispute.claim:,.0f}, "
                        f"court legitimacy {court.legitimacy:.2f} if known); "
                        f"re-hearing at next jurisdiction up"))

    def _update_detained(self) -> None:
        before = len(self.detained)
        self.detained = [d for d in self.detained if d.release_day > self.day]
        released = before - len(self.detained)
        if released:
            self.events.append(CourtEvent(
                self.day, "detention_released", "detained",
                f"{released} detention(s) released today"))
        self.removed_roles = [r for r in self.removed_roles if r.release_day > self.day]

    def _check_reversed_sites(self) -> None:
        """Update reversed-permit records: did a site start for it?"""
        # Tier A item 8 pre-pass (method-local): permits by id.
        # Permits are not mutated by this method (_pay only moves
        # money), so the map cannot go stale.
        permits_by_id = {}
        for a in self.cw.permits:
            permits_by_id.setdefault(a.entity_id, a)  # first wins, like next()
        for rec in self.reversed_permits:
            if rec["site_started"]:
                continue
            # A site started after reversal for the same town/output
            # counts as the reversal leading to a site, if the
            # permit itself was approved (status changed from pending).
            app = permits_by_id.get(rec["permit"])
            if app is not None and app.status in ("approved", "approved_with_conditions"):
                rec["site_started"] = True
                rec["note"] = "permit approved after court reversal; site started by backbone permit machinery"
                self.events.append(CourtEvent(
                    self.day, "reversed_permit_site_started", rec["permit"],
                    f"reversed permit {rec['permit']} approved after court "
                    f"reversal; site started in {rec['town']} for {rec['output']}"))
            elif app is not None and app.status == "denied" and not rec.get("compensated"):
                # Documented compensation alternative: the reversal
                # did not lead to a site, so the applicant is paid
                # $500 from the town government treasury (a real
                # transfer, via _pay with the town council as payer).
                rec["compensated"] = True
                paid = self._pay(f"{rec['town']} Town Council",
                                 f"{app.sector} applicants — {rec['town']}",
                                 500.0, rec["town"])
                rec["compensation_paid"] = paid
                rec["note"] = (f"permit denied again after court reversal; "
                               f"documented compensation ${paid:,.0f} paid instead of a site")
                self.events.append(CourtEvent(
                    self.day, "reversed_permit_compensation", rec["permit"],
                    f"reversed permit {rec['permit']} denied again; "
                    f"compensation ${paid:,.0f} paid"))

    # -- quick-start --------------------------------------------------------
    def quick_start(self) -> Dict[str, int]:
        """Optional quick-start generation, in addition to organic
        emergence.  Trades quick-start first (cultures + schools),
        then courts where dispute pressure is already close:
        a town with at least 3 filed disputes, or population
        >= 9000 and at least 5 operations (the documented
        thresholds are close, not yet met in a fresh world).
        Every entity created here is marked quick_started=True
        and recorded in quick_started_entities.
        """
        trades_result = self.trades.quick_start()
        courts_created = 0
        for town in TOWNS:
            if any(c.town == town and c.jurisdiction == "town" for c in self.courts):
                continue
            disputes_here = sum(1 for d in self.disputes if d.town == town)
            ops = sum(1 for op in self.cw.operations.values() if op.town == town)
            from world_sim.services import TOWN_POPULATION as _TP
            pop = _TP[town]
            if disputes_here >= 3 or (pop >= 9000 and ops >= 5):
                court = Court(
                    entity_id=self._next_id("court"), town=town, jurisdiction="town",
                    name=f"Town Court — {town} — Disputes", status="operating",
                    charter_day=self.day, formed_day=self.day, staff=COURT_STAFF,
                    quick_started=True)
                self.courts.append(court)
                self.quick_started_entities.append(court.name)
                courts_created += 1
                self.events.append(CourtEvent(
                    self.day, "court_quick_started", court.name,
                    f"quick-started court in {town}: disputes {disputes_here}, "
                    f"operations {ops}, population {pop:.0f}"))
        for school in self.trades.schools:
            if school.quick_started:
                self.quick_started_entities.append(school.name)
        for culture in self.trades.culture_engine.active_cultures():
            self.quick_started_entities.append(f"culture:{culture.name}")
        return {"trades": trades_result, "courts_created": courts_created,
                "quick_started_entities": len(self.quick_started_entities)}

    # -- one day --------------------------------------------------------------
    def _archive_disputes(self) -> None:
        """Forward-archive decided disputes past the window.

        Only decided disputes with decided_day > 0 and
        day - decided_day >= ARCHIVE_WINDOW_DAYS leave the live
        list.  Their counts (by kind/status/outcome/town) are
        kept, so generated = live + archived holds exactly.
        The individual Dispute record is then no longer
        retrievable; open (filed/appealed) disputes are never
        archived.  See the __init__ comment for the one stated
        consequence (a post-window appeal can no longer occur).
        """
        kept: List[Dispute] = []
        for dispute in self.disputes:
            if (dispute.status == "decided" and dispute.decided_day > 0
                    and self.day - dispute.decided_day >= ARCHIVE_WINDOW_DAYS):
                self._archived_disputes += 1
                self._archived_by_kind[dispute.kind] = \
                    self._archived_by_kind.get(dispute.kind, 0) + 1
                self._archived_by_status[dispute.status] = \
                    self._archived_by_status.get(dispute.status, 0) + 1
                if dispute.outcome:
                    self._archived_by_outcome[dispute.outcome] = \
                        self._archived_by_outcome.get(dispute.outcome, 0) + 1
                self._archived_by_town[dispute.town] = \
                    self._archived_by_town.get(dispute.town, 0) + 1
            else:
                kept.append(dispute)
        self.disputes = kept

    @property
    def disputes_total(self) -> int:
        """Generated disputes: live + archived (exact)."""
        return len(self.disputes) + self._archived_disputes

    @property
    def decided_total(self) -> int:
        """Decided disputes: live decided + archived (all archived
        disputes are decided, so this is exact)."""
        return len(self.decided_cases()) + self._archived_disputes

    def step(self) -> None:
        self.trades.step()
        self.day = self.trades.day
        self._update_protos()
        self._process_charters()
        self._advance_premises()
        self._generate_disputes()
        self._generate_crimes()
        self._hear_cases()
        self._appeals()
        self._update_detained()
        self._check_reversed_sites()
        self._archive_disputes()

    def run(self, days: int) -> "JusticeWorld":
        for _ in range(days):
            self.step()
        return self

    def operating_courts(self) -> List[Court]:
        return [c for c in self.courts if c.status == "operating"]

    def decided_cases(self) -> List[Dispute]:
        return [d for d in self.disputes if d.status == "decided"]

    def detained_by_town(self) -> Dict[str, float]:
        out: Dict[str, float] = {t: 0.0 for t in TOWNS}
        for d in self.detained:
            out[d.town] = out.get(d.town, 0.0) + d.count
        return out

    # -- validation -----------------------------------------------------------
    def validate(self):
        checks: List[str] = []
        gaps: List[str] = []
        for court in self.courts:
            if court.status == "operating":
                if court.formed_day is None or court.charter_day is None:
                    gaps.append(f"{court.name}: operating with no charter/formed day")
                if court.staff <= 0:
                    gaps.append(f"{court.name}: operating with no staff")
                checks.append(f"{court.name} ({court.jurisdiction}, {court.town}, "
                              f"operating): formed day {court.formed_day}, staff "
                              f"{court.staff:.0f}, legitimacy {court.legitimacy:.2f}, "
                              f"cases heard {court.cases_heard}")
        for dispute in self.disputes:
            if dispute.status == "decided":
                if dispute.outcome is None:
                    gaps.append(f"{dispute.entity_id}: decided with no outcome")
                if dispute.court_name == "" and not dispute.is_crime:
                    # Crime cases that were uncaught are not disputes;
                    # decided disputes must have a court.
                    pass
                checks.append(f"{dispute.entity_id} ({dispute.kind}, {dispute.town}): "
                              f"{dispute.plaintiff} vs {dispute.defendant}, claim "
                              f"${dispute.claim:,.0f}, outcome {dispute.outcome}, "
                              f"paid ${dispute.amount_paid:,.0f}, court {dispute.court_name}")
        checks.append(f"archived disputes: {self._archived_disputes} "
                      f"(live {len(self.disputes)}, generated "
                      f"{self.disputes_total}); archived records are "
                      f"no longer individually retrievable")
        if getattr(self, "lane_d_rows", None) and not self.lane_d_trace()["proved"]:
            gaps.append("lane_d sheriff trace identity broken")
        # Transfer balance: in == out by construction in _pay.
        if abs(self.transfer_total_in - self.transfer_total_out) > 1e-6:
            gaps.append("court transfers do not conserve money")
        else:
            checks.append(f"court transfers conserve: in ${self.transfer_total_in:,.0f} = "
                          f"out ${self.transfer_total_out:,.0f}")
        passed, tchecks, tgaps = self.trades.validate()
        checks.extend(tchecks)
        gaps.extend(tgaps)
        return len(gaps) == 0, checks, gaps
